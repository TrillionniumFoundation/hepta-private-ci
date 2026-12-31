"""Eight fixed derived-capture rounds using the unchanged joint transaction bridge."""
from dataclasses import asdict
import json

from durable_state_v1.budget_types import Binding, Cost, action_set_digest
from joint_real_forward_v1.joint_bridge import JointForward
from joint_state_v1.joint_owner import CONTROL_ACTIONS, JointOwner
from state_codec import tree_digest

from . import capture_contract as contract
from .shared_capture_registry import SharedCaptureRegistry

PROFILE = contract.PROFILE
FIELDS = {"schema", "profile", "phase", "round", "progress", "objective_digest",
          "model_generation", "source_digest", "resource_digest", "plan_json", "plan_digest",
          "model_state_digests", "round_records"}


def objective(registry):
    return dict(schema=PROFILE, model_generation=registry.generation,
        requests=registry.support(), resource_profile=registry.resources,
        hard_limits=dict(zip(contract.AXES, contract.FULL_PHYSICAL_COST)),
        required_capabilities=list(contract.KINDS), required_completions=list(contract.KINDS),
        plan=contract.functional_plan(), round_count=8, model_action_count=10,
        successful_owner_operations=20, maximum_owner_operations=20,
        shared_capture_derived_views=True, independent_sensor_pair=False, semantic_quality_claim=False,
        native_solver_used=False, ndu_optimality_claim=False,
        not_equivalent_to_single_model_action_ndu_slots=True,
        numerical_kernels_sequential_within_each_atomic_batch=True)


def bindings(registry):
    obj = contract.digest(objective(registry))
    control = Binding(registry.generation, obj, action_set_digest(CONTROL_ACTIONS),
        contract.digest(dict(requests=registry.support(), source_identity=registry.sources,
                             plan=contract.functional_plan())), registry.resource_digest)
    return control, registry.adapters(obj)


class SharedCaptureJoint:
    def __init__(self, joint, registry):
        if not isinstance(registry, SharedCaptureRegistry):
            raise ValueError("frozen two-model shared-capture registry required")
        expected, adapters = bindings(registry)
        if (asdict(joint.binding) != asdict(expected) or set(joint.members) != set(adapters)
                or any(asdict(joint.members[k].binding) != asdict(binding)
                       or joint.members[k].adapter.identity != adapter.identity
                       or joint.members[k].adapter.model is not adapter.model
                       for k, (adapter, binding) in adapters.items())):
            raise ValueError("controller and every actual adapter must use the same frozen composition")
        self.joint, self.registry = joint, registry
        self.objective_digest = contract.digest(objective(registry))
        self.source_digest = contract.digest(registry.sources)
        self.observe()

    @classmethod
    def create(cls, owner, run_id, registry):
        if type(owner) is not JointOwner:
            raise ValueError("the unchanged joint owner is required")
        control, adapters = bindings(registry)
        owner.create_run(run_id, Cost(**dict(zip(contract.AXES, contract.FULL_PHYSICAL_COST))),
            control.objective_digest, maximum_operations=contract.MAXIMUM_OWNER_OPERATIONS,
            maximum_retained_bytes=contract.MAXIMUM_RETAINED_BYTES)
        state = dict(schema="hepta.joint-controller-state.v1", profile=PROFILE,
            phase="NEW", round=0, progress=[0, 0], objective_digest=control.objective_digest,
            model_generation=registry.generation, source_digest=contract.digest(registry.sources),
            resource_digest=registry.resource_digest, plan_json=None, plan_digest=None,
            model_state_digests={k: tree_digest(a.initial_payload()) for k, (a, _) in adapters.items()},
            round_records=[])
        return cls(JointForward.register(owner, run_id, control, state, adapters), registry)

    @classmethod
    def restore(cls, owner, run_id, registry):
        if type(owner) is not JointOwner:
            raise ValueError("the unchanged joint owner is required")
        control, adapters = bindings(registry)
        # All three members fence together. No raw input or native planner is used.
        return cls(JointForward.restore(owner, run_id, control, adapters), registry)

    def _control(self):
        state = self.joint.control
        if (type(state) is not dict or set(state) != FIELDS
                or state["schema"] != "hepta.joint-controller-state.v1"
                or state["profile"] != PROFILE or state["phase"] not in ("NEW", "READY", "TERMINAL")):
            raise ValueError("two-view functional controller schema")
        count = contract.integer(state["round"], 0, contract.FUNCTIONAL_ROUNDS, "committed round")
        p = contract.progress(state["progress"])
        if (p != contract.functional_progress(count)
                or state["objective_digest"] != self.objective_digest
                or state["model_generation"] != self.registry.generation
                or state["source_digest"] != self.source_digest
                or state["resource_digest"] != self.registry.resource_digest
                or type(state["round_records"]) is not list or len(state["round_records"]) != count
                or set(state["model_state_digests"]) != set(contract.KINDS)):
            raise ValueError("two-view committed cursor or immutable identity differs")
        if state["phase"] == "NEW":
            if count or state["plan_json"] is not None or state["plan_digest"] is not None:
                raise ValueError("new controller cannot contain a committed plan or progress")
        elif (state["plan_json"] != contract.canonical(contract.functional_plan()).decode()
              or state["plan_digest"] != contract.digest(contract.functional_plan())):
            raise ValueError("the exact fixed functional plan must be committed before generation")
        if state["phase"] == "TERMINAL" and count != contract.FUNCTIONAL_ROUNDS:
            raise ValueError("functional controller closed before all requests completed")
        for index, encoded in enumerate(state["round_records"]):
            if type(encoded) is not str or len(encoded.encode()) > 16_384:
                raise ValueError("bounded committed timing metadata must be a JSON string")
            row = json.loads(encoded)
            if (row["round"] != index or row["actions"] != list(contract.functional_actions(index))
                    or row["progress_before"] != list(contract.functional_progress(index))
                    or row["progress_after"] != list(contract.functional_progress(index + 1))):
                raise ValueError("persisted functional history differs from its round cursor")
        return count, p, state["phase"]

    def observe(self):
        joint = self.joint
        joint.verify_local()
        count, p, phase = self._control()
        view = joint.owner.inspect(joint.frontier.run_id)
        operations = 0 if phase == "NEW" else 1 + count + sum(p) + int(phase == "TERMINAL")
        expected_remaining = contract.remaining(p, contract.FULL_PHYSICAL_COST)
        if (view["run"]["objective"] != self.objective_digest
                or view["run"]["initial"] != dict(zip(contract.AXES, contract.FULL_PHYSICAL_COST))
                or view["run"]["remaining"] != dict(zip(contract.AXES, expected_remaining))
                or view["run"]["maximum_operations"] != contract.MAXIMUM_OWNER_OPERATIONS
                or view["run"]["used_operations"] != operations):
            raise ValueError("joint reservation or operation count differs from committed actual progress")
        rows = {row["process_id"]: row for row in view["processes"]}
        if set(rows) != {"controller", *contract.KINDS} or set(joint.members) != set(contract.KINDS):
            raise ValueError("both source views and one coordinator must exist")
        for kind, value in zip(contract.KINDS, p):
            member, row = joint.members[kind], rows[kind]
            expected_phase = contract.phase(kind, value)
            if (member.payload["phase"] != expected_phase or member.payload["action_index"] != value
                    or joint.control["model_state_digests"][kind] != member.frontier.state_digest
                    or row["binding"] != asdict(member.binding)
                    or {k: row[k] for k in asdict(member.frontier)} != asdict(member.frontier)
                    or row["status"] != ("stopped" if expected_phase == "TERMINAL" else "active")
                    or row["pending_operation"] is not None):
                raise ValueError("actual model state and shared committed progress disagree")
        row = rows["controller"]
        if (row["binding"] != asdict(joint.binding)
                or joint.binding.objective_digest != self.objective_digest
                or joint.binding.model_generation != self.registry.generation
                or joint.binding.resource_profile_digest != self.registry.resource_digest
                or {k: row[k] for k in asdict(joint.frontier)} != asdict(joint.frontier)
                or row["status"] != ("stopped" if phase == "TERMINAL" else "active")
                or row["pending_operation"] is not None):
            raise ValueError("controller frontier, identity or status mismatch")
        return view

    def setup(self):
        self.observe()
        if self.joint.control["phase"] != "NEW":
            raise ValueError("functional setup already committed")
        result = self.joint.execute("capture-setup", "setup", (), lambda old, successors, records:
            dict(old, phase="READY", plan_json=contract.canonical(contract.functional_plan()).decode(),
                 plan_digest=contract.digest(contract.functional_plan()), model_state_digests=successors))
        self.observe()
        return result

    def dispatch_round(self, raw_input_for_kind=None):
        self.observe()
        state = self.joint.control
        if state["phase"] != "READY" or state["round"] >= contract.FUNCTIONAL_ROUNDS:
            raise ValueError("no next functional round")
        index = state["round"]
        names = contract.functional_actions(index)
        raw_loader = self.registry.raw_input if raw_input_for_kind is None else raw_input_for_kind
        actions = []
        for name in names:
            kind, action = name.split(".")
            raw = raw_loader(kind) if action == "initialize" else None
            quote = self.joint.members[kind].adapter.quote(action, self.joint.members[kind].payload)
            if quote != dict(zip(contract.AXES, contract.NEXT_COST[name])):
                raise ValueError("actual adapter quotation differs from the new two-view contract")
            actions.append((kind, action, raw))
        def update(old, successors, records):
            row = dict(round=index, actions=list(names), progress_before=list(contract.functional_progress(index)),
                progress_after=list(contract.functional_progress(index + 1)), physical_records=records)
            # Finite timing floats remain inside this explicitly named JSON string.
            encoded = contract.canonical(row).decode()
            if len(encoded.encode()) > 16_384:
                raise ValueError("functional metadata exceeds its bound")
            return dict(old, round=index + 1, progress=list(contract.functional_progress(index + 1)),
                model_state_digests=successors, round_records=[*old["round_records"], encoded])
        result = self.joint.execute("capture-round-" + str(index).zfill(2), "dispatch", tuple(actions), update)
        self.observe()
        return result

    def close(self):
        self.observe()
        if self.joint.control["phase"] != "READY" or self.joint.control["round"] != contract.FUNCTIONAL_ROUNDS:
            raise ValueError("all fixed rounds must complete before close")
        result = self.joint.execute("capture-close", "close", (), lambda old, successors, records:
            dict(old, phase="TERMINAL", model_state_digests=successors))
        self.observe()
        return result
