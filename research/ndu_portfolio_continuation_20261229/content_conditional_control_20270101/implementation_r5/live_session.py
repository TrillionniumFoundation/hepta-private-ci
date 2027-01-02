"""Actual registry/owner composition for the empirical-response execution path."""
from dataclasses import asdict
from pathlib import Path
from durable_state_v1.budget_types import Binding, Cost, action_set_digest
from joint_real_forward_v1.joint_bridge import JointForward
from joint_state_v1.joint_owner import JointOwner, CONTROL_ACTIONS
from shared_capture_conditional_data_v1.capture_registry import CaptureRegistry
from shared_capture_conditional_data_v1 import bank_contract as data
from shared_capture_conditional_selector_v1.conditional_law import TRAIN_CAPTURES, DATASET_SHA
from shared_capture_conditional_selector_v1.joint_dispatch import cleanup_and_close
from shared_capture_conditional_selector_v1.paid_decision import strict_json
from shared_capture_conditional_selector_v1.portfolio_catalog import AXES, PRICE_SPEC
from shared_capture_conditional_selector_v1.return_contract import canonical, digest
from shared_capture_conditional_selector_qualification_v1.qualification_owner import model_flags
from shared_capture_critic_contract_v1.artifact_contract import LawBankManifest
from shared_capture_critic_contract_v1.query_contract import unpack_paid
from shared_capture_critic_contract_v1.task_contract import TaskPreferenceManifest, FEATURE_DIGEST
from dominance_predictor import DominancePredictor
from live_adapter import ContentDecisionAdapter
from response_contract import DominanceVersion, COST_RULE, objective, committed_policy, VALIDATION_TOTALS


class Session:
    def __init__(self, pool, bank, request_id, directory, spec, source, *, bank_path=None, restore=False):
        self.directory, self.key = Path(directory), "ndu"
        self.validation_start = dict(VALIDATION_TOTALS)
        self.registry = CaptureRegistry(pool, bank, request_id)
        self.read_log_start = len(bank.read_log)
        registry = self.registry
        if registry.generation != spec["model_family_generation"]:
            raise ValueError("actual original model generation")
        task = TaskPreferenceManifest.from_frozen_catalog(registry.resource_digest)
        pin = spec["files"]["train_bank.json"]
        law_bank = LawBankManifest(task.identity(), registry.generation, pin["sha256"], pin["bytes"],
            spec["bank_canonical_digest"], DATASET_SHA, TRAIN_CAPTURES, spec["data_source_sha256"],
            spec["data_source_sha256"], spec["collector_receipt_sha256"], spec["scorer_receipt_sha256"])
        obj = objective(task, law_bank, source)
        adapters = registry.adapters(obj)
        decision_binding = Binding(registry.generation, obj,
            action_set_digest(ContentDecisionAdapter.allowed_actions),
            digest(dict(request=registry.support(), bank=law_bank.generation(), source=source)),
            digest(dict(physical_quote=[0, 0, 0, 0], predictor_cost=COST_RULE,
                        model_resources=registry.resource_digest)))
        control = Binding(registry.generation, obj, action_set_digest(CONTROL_ACTIONS),
            digest(dict(request=registry.support(), source=source, members=["image", "video", "decision"])),
            digest(dict(resources=registry.resources, maximum_operations=32, predictor_cost=COST_RULE)))
        bindings = dict(controller=asdict(control), decision=asdict(decision_binding),
                        **{k: asdict(b) for k, (_, b) in adapters.items()})
        row = registry.request
        context = digest(dict(schema="hepta.critic-past-request-context.v1",
            capture_id=row["capture_id"], past_rgb_sha256=row["past_sha256"],
            feature_schema_digest=FEATURE_DIGEST, features=row["features"]))
        self.version = DominanceVersion(source, task, law_bank, obj, digest(bindings), context)
        self.predictor = None
        if not restore:
            prediction_dir = self.directory / "prediction"
            prediction_dir.mkdir(mode=0o700, parents=True)
            self.predictor = DominancePredictor(self.version, Path(bank_path), prediction_dir)
        past = None if restore else lambda: registry.bank.raw(row["request_id"], "video")
        adapter = ContentDecisionAdapter(decision_binding, row["capture_id"], row["past_sha256"],
                                         self.version, self.predictor, past)
        adapters["decision"] = adapter, decision_binding
        self.owner = JointOwner(self.directory / "owner.sqlite3") if restore else JointOwner.create(
            self.directory / "owner.sqlite3")
        if restore:
            self.joint = JointForward.restore(self.owner, "conditional", control, adapters)
        else:
            self.owner.create_run("conditional", Cost(**dict(zip(AXES, data.FULL_COST))), obj,
                                  maximum_operations=32, maximum_retained_bytes=4*1024*1024)
            state = dict(schema="hepta.joint-controller-state.v1", phase="NEW",
                         profile="hepta.content-dominance-execution.v1",
                         objective_digest=obj, source_generation=source, content_steps=[])
            self.joint = JointForward.register(self.owner, "conditional", control, state, adapters)
        adapter.attach(self.joint)
        self.before_parameters = pool.parameter_digests()
        self.before_flags = model_flags(pool)
        if restore:
            committed_policy(self.joint, self.version)

    def setup(self):
        return self.joint.execute("conditional.setup", "setup", (),
            lambda control, successors, records: dict(control, phase="READY"))

    def plan(self):
        joint = self.joint
        joint.verify_local()
        if joint.control["phase"] != "READY" or "conditional_slot" in joint.control:
            raise ValueError("fresh initial-content prediction only")
        def update(control, successors, records):
            row = joint.members["decision"].adapter.history[-1]
            if (len(records) != 1 or records[0]["process_id"] != "decision"
                    or records[0]["action"] != "plan" or row["completed"] is not True):
                raise ValueError("actual admitted response required")
            receipt = dict(version=self.version.identity(), query=row["query"],
                           response=row["response"], decision_batch="conditional.plan",
                           paid_work_digest=digest(row))
            return dict(control, conditional_slot=0, conditional_decision_state=successors["decision"],
                        content_response_receipt=receipt,
                        paid_work_receipt_json=canonical(row).decode("ascii"))
        result = joint.execute("conditional.plan", "dispatch", (("decision", "plan", None),), update)
        committed_policy(joint, self.version)
        return result

    def advance(self):
        joint = self.joint
        value, versions, view = committed_policy(joint, self.version)
        slot = joint.control.get("conditional_slot")
        decision = joint.members["decision"]
        if (joint.control["phase"] != "READY" or type(slot) is not int or not 0 <= slot < 8
                or decision.payload["phase"] != "READY"
                or joint.control["conditional_decision_state"] != decision.frontier.state_digest):
            raise ValueError("committed unchanged response and bounded next slot")
        plan = value["selected_plan"]
        paid = unpack_paid(value["query"]["paid_query_json"])
        previous = None if slot == 0 else plan["steps"][slot-1]
        expected_progress = (0, 0) if previous is None else tuple(previous["progress_after"])
        spent = (0, 0, 0, 0) if previous is None else tuple(previous["cumulative_physical"])
        operations = 0 if previous is None else previous["cumulative_owner_operations"]
        if (tuple(joint.members[k].payload["action_index"] for k in ("image", "video")) != expected_progress
                or tuple(view["run"]["remaining"][a] for a in AXES) != tuple(
                    a-b for a, b in zip(paid.remaining, spent))
                or view["run"]["used_operations"] != paid.used_operations_post_admit + operations):
            raise ValueError("actual progress, balance or paid operations differ")
        step = plan["steps"][slot]
        actions = tuple((kind, action, self.registry.raw_input(kind) if action == "initialize" else None)
                        for kind, action in step["actions"])
        def update(control, successors, records):
            observed = {a: sum(r["observed_cost"][a] for r in records) for a in AXES}
            if tuple(observed[a] for a in AXES) != tuple(step["physical_cost"]):
                raise ValueError("observed model cost differs from response plan")
            entry = dict(slot=slot, response=control["content_response_receipt"]["response"],
                selected_key=value["selected_key"], live_frontiers=[asdict(v) for v in versions],
                actions=step["actions"], observed_cost=observed, successors=successors,
                actual_generation_fee_ticks=sum(observed[a]*p for a,p in
                    zip(AXES, PRICE_SPEC["resource_ticks_per_unit"]))+(1+len(records))*100_000,
                physical_records_json=canonical(list(records)).decode("ascii"),
                generated_content_is_not_a_new_law_observation=True)
            return dict(control, conditional_slot=slot+1, conditional_members=successors,
                        content_steps=[*control["content_steps"], entry])
        return joint.execute("conditional.slot"+str(slot), "dispatch" if actions else "wait", actions, update)

    def close(self):
        committed_policy(self.joint, self.version)
        return cleanup_and_close(self.joint, "conditional")

    def value(self):
        raw = self.joint.members["decision"].payload["value_json"]
        return None if raw is None else strict_json(raw)

    def validation_work(self):
        return {k:VALIDATION_TOTALS[k]-self.validation_start[k] for k in VALIDATION_TOTALS}

    def check_model_unchanged(self):
        self.registry.pool.verify_unchanged()
        if (self.registry.parameter_digests() != self.before_parameters
                or model_flags(self.registry.pool) != self.before_flags):
            raise ValueError("model weights, flags or gradients changed")
