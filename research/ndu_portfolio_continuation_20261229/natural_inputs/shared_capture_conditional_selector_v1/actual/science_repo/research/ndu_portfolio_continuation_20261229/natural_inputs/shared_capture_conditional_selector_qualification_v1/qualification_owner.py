"""Actual original owner/adapter construction; no alternative admission path."""
from dataclasses import asdict
from pathlib import Path
import time

from durable_state_v1.budget_types import Binding, Cost, action_set_digest
from joint_real_forward_v1.joint_bridge import JointForward
from joint_state_v1.joint_owner import JointOwner, CONTROL_ACTIONS
from shared_capture_conditional_data_v1 import bank_contract as data
from shared_capture_conditional_data_v1.capture_registry import CaptureRegistry
from shared_capture_conditional_selector_v1.conditional_selector import objective_manifest
from shared_capture_conditional_selector_v1.return_contract import digest
from shared_capture_conditional_selector_v1.portfolio_catalog import AXES, PRICE_SPEC, PROFILE_SPEC
from shared_capture_conditional_selector_v1.selector_factory import FrozenSelectorFactory
from shared_capture_conditional_selector_v1.paid_decision import PaidDecisionAdapter, strict_json
from shared_capture_conditional_selector_v1.known_image_copy import KnownImageCopyAdapter
from .qualification_inputs import SELECTOR_GENERATION

def model_flags(pool):
    return {kind:dict(training={name:module.training for name,module in model.named_modules()},
        requires_grad={name:p.requires_grad for name,p in model.named_parameters()})
        for kind,model in pool.models.items()}

def common_problem(registry):
    row = registry.request
    return dict(schema="hepta.conditional-selector-common-problem.v1",
        capture_id=row["capture_id"], past_sha256=row["past_sha256"],
        input_tensor_digests=row["input_tensor_digests"], model_family_generation=registry.generation,
        hard_limits=dict(zip(AXES, data.FULL_COST)), prices=PRICE_SPEC, dynamics=PROFILE_SPEC,
        terminal_score=data.score_rule(), future_targets_supplied=False,
        comparison_scope="fixed canonical prefix plans; copy is a separately legal known-past reference")

def bindings(registry, meta, key, factory=None):
    problem = common_problem(registry)
    if registry.generation != meta["model_family_generation"]: raise ValueError("actual model generation")
    if key == "ndu":
        obj = digest(objective_manifest(registry.generation, meta["bank_canonical_digest"], SELECTOR_GENERATION))
    else:
        obj = digest(dict(schema="hepta.conditional-selector-fixed-objective.v1",
            common_problem=problem, selector_source_generation=SELECTOR_GENERATION,
            fixed_policy=key, learned_critic=False, native_work=0))
    adapters = registry.adapters(obj)
    if key == "known_image_copy_and_video":
        b = Binding(registry.generation, obj, action_set_digest(KnownImageCopyAdapter.allowed_actions),
            digest(dict(request=registry.support(), actual_operation="known_frame3_copy",
                input_tensor_digest=registry.request["input_tensor_digests"]["image"])),
            digest(dict(original_resources=registry.resources, quote=[0,0,0,3136],
                host_copy_and_validation_are_not_zero_cpu=True)))
        adapters["image"] = (KnownImageCopyAdapter(b, registry.request["input_tensor_digests"]["image"]), b)
    if key == "ndu":
        b = Binding(registry.generation, obj, action_set_digest(PaidDecisionAdapter.allowed_actions),
            digest(dict(request=registry.support(), bank=meta["bank_canonical_digest"],
                source_generation=SELECTOR_GENERATION, information="past only")),
            digest(dict(physical_quote=[0,0,0,0], prices=PRICE_SPEC, native_work_separate=True)))
        past = None if factory is None else lambda: registry.bank.raw(registry.request["request_id"], "video")
        adapters["decision"] = (PaidDecisionAdapter(b, registry.request["capture_id"],
            registry.request["past_sha256"], registry.generation, SELECTOR_GENERATION, factory, past), b)
    control = Binding(registry.generation, obj, action_set_digest(CONTROL_ACTIONS),
        digest(dict(request=registry.support(), common_problem=problem, policy=key,
            selector_source_generation=SELECTOR_GENERATION, members=list(adapters))),
        digest(dict(resources=registry.resources, owner_operations=32, prices=PRICE_SPEC)))
    return control, adapters, problem

class Session:
    def __init__(self, pool, bank, request_id, directory, inputs, key="ndu", restore=False,
                 factory_override=None):
        self.directory = Path(directory); self.key = key
        self.registry = CaptureRegistry(pool, bank, request_id)
        self.factory = None
        if key == "ndu" and not restore:
            self.factory = FrozenSelectorFactory(**inputs.factory_arguments(self.directory/"native"))
            if factory_override is not None: self.factory = factory_override(self.factory)
        control, adapters, self.problem = bindings(self.registry, inputs.manifest, key, self.factory)
        self.owner = JointOwner(self.directory/"owner.sqlite3") if restore else JointOwner.create(
            self.directory/"owner.sqlite3")
        if restore:
            self.joint = JointForward.restore(self.owner, "conditional", control, adapters)
        else:
            self.owner.create_run("conditional", Cost(**dict(zip(AXES, data.FULL_COST))),
                control.objective_digest, maximum_operations=32, maximum_retained_bytes=4*1024*1024)
            state = dict(schema="hepta.joint-controller-state.v1", phase="NEW",
                profile="hepta.conditional-selector-real-qualification.v1", policy=key,
                objective_digest=control.objective_digest, common_problem_digest=digest(self.problem),
                source_generation=SELECTOR_GENERATION)
            self.joint = JointForward.register(self.owner, "conditional", control, state, adapters)
        if key == "ndu": self.joint.members["decision"].adapter.attach(self.joint)
        self.before_parameters = pool.parameter_digests()
        self.before_flags = model_flags(pool)
        self.bindings = dict(controller=asdict(control),
            members={k: asdict(m.binding) for k,m in self.joint.members.items()})

    def view(self):
        j = self.joint
        v = self.owner.inspect(j.frontier.run_id)
        return dict(owner=v, controller=dict(j.control), failed=j.failed, pending=j.pending is not None,
            frontiers=dict(controller=asdict(j.frontier), **{
                k:asdict(m.frontier) for k,m in j.members.items()}),
            members={k:dict(phase=m.payload["phase"], action_index=m.payload["action_index"],
                emissions=len(m.payload.get("history", []))) for k,m in j.members.items()},
            raw_attempts=dict(self.registry.raw_attempts), raw_returns=dict(self.registry.raw_returns))

    def value(self):
        member = self.joint.members.get("decision")
        if member is None or member.payload["value_json"] is None: return None
        return strict_json(member.payload["value_json"])

    def native_history(self):
        if self.key != "ndu": return []
        return self.joint.members["decision"].adapter.history

    def check_model_unchanged(self):
        self.registry.pool.verify_unchanged()
        if self.registry.parameter_digests() != self.before_parameters: raise ValueError("model parameters")
        if model_flags(self.registry.pool) != self.before_flags: raise ValueError("model mode/gradient flags")

    def setup(self):
        return self.joint.execute("conditional.setup", "setup", (),
            lambda control, successors, records: dict(control, phase="READY"))

    def projection(self):
        view = self.owner.inspect("conditional")
        return dict(used_operations=view["run"]["used_operations"], remaining=view["run"]["remaining"],
            progress=[self.joint.members[k].payload["action_index"] for k in ("image", "video")],
            phase=self.joint.control["phase"])
