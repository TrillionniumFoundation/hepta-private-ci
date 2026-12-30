"""Independent fixed-policy executor; it never impersonates a native NDU table."""
from dataclasses import asdict
import hashlib
import time

from durable_state_v1.budget_types import Cost
from four_modal_joint_v1 import four_contract as contract
from four_modal_joint_v1.four_registry import FourRegistry
from four_modal_ndu_joint_v1.controller_state import audit_owner, encoded, need
from four_modal_ndu_joint_v1.native import NativeIdentity
from joint_real_forward_v1.joint_bridge import JointForward
from joint_state_v1.joint_owner import JointOwner
from state_codec import tree_digest

from . import baseline_policy, problem_contract
from .baseline_state import audit, next_choice


class FixedBaselineJoint:
    def __init__(self, joint, registry, pin, original_objective, policy):
        need(type(registry) is FourRegistry and type(pin) is NativeIdentity
             and policy in baseline_policy.BASELINES, "frozen actual inputs and fixed baseline rule")
        (self.objective,self.graph,self.ids,expected,adapters,self.problem_digest,
         self.correspondence) = problem_contract.build(registry,pin,original_objective,policy)
        need(asdict(joint.binding) == asdict(expected) and set(joint.members) == set(adapters)
             and all(asdict(joint.members[k].binding) == asdict(b)
                     and joint.members[k].adapter.identity == a.identity
                     and joint.members[k].adapter.model is a.model for k,(a,b) in adapters.items()),
             "all baseline members require their own complete consistent Binding")
        self.joint,self.registry,self.policy = joint,registry,policy
        self.initial_digests = {k:tree_digest(a.initial_payload()) for k,(a,_) in adapters.items()}
        self._cache,self.selector_calls = None,0
        self.observe()

    @classmethod
    def create(cls, owner, run_id, registry, pin, original_objective, policy):
        need(type(owner) is JointOwner and type(registry) is FourRegistry
             and type(pin) is NativeIdentity and policy in baseline_policy.BASELINES,
             "unchanged typed owner and actual fixed registry")
        _,graph,_,binding,adapters,problem_digest,_ = problem_contract.build(registry,pin,original_objective,policy)
        owner.create_run(run_id,Cost(**dict(zip(contract.AXES,contract.FULL_PHYSICAL_COST))),
            binding.objective_digest, maximum_operations=80,maximum_retained_bytes=67108864)
        state = dict(schema="hepta.joint-controller-state.v1",profile=problem_contract.PROFILE,
            phase="NEW",policy=policy,problem_digest=problem_digest,objective_digest=binding.objective_digest,
            model_generation=registry.generation,source_digest=contract.digest(registry.sources),
            resource_digest=registry.resource_digest,slot=0,progress=[0,0,0,0],tail_mode=False,tail_remaining=0,
            selector_table=None,table_digest=None,setup_json=None,setup_fee_ticks=0,slot_fee_ticks=0,
            terminal_debit_ticks=0,slot_records=[],cleanup_json=None,
            model_state_digests={k:tree_digest(a.initial_payload()) for k,(a,_) in adapters.items()})
        return cls(JointForward.register(owner,run_id,binding,state,adapters),
                   registry,pin,original_objective,policy)

    def _choices(self):
        text = self.joint.control["selector_table"]
        if text is None:
            return None
        need(type(text) is str and 0 < len(text.encode("ascii")) <= 262144
             and hashlib.sha256(text.encode("ascii")).hexdigest() == self.joint.control["table_digest"],
             "complete fixed table byte identity")
        if self._cache is None or self._cache[0] != text:
            table = baseline_policy.validate_table(text,self.problem_digest,self.graph,self.policy)
            self._cache = (text,table["choices"])
        return self._cache[1]

    def observe(self):
        self.joint.verify_local()
        slot,progress,phase = audit(self.joint.control,self.registry,self.graph,self.ids,self._choices(),
                                   self.problem_digest,self.policy,self.initial_digests)
        return audit_owner(self.joint,self.registry,self.graph,slot,progress,phase)

    def setup(self):
        self.observe()
        need(self.joint.control["phase"] == "NEW" and self.selector_calls == 0,
             "no free repeat of an admitted setup")
        def update(old,successors,records):
            need(not records, "baseline setup performs no model action")
            self.selector_calls += 1
            began = time.monotonic()
            text = baseline_policy.create_table(self.problem_digest,self.graph,self.policy)
            baseline_policy.validate_table(text,self.problem_digest,self.graph,self.policy)
            receipt = dict(selector_calls=self.selector_calls,native_launches=0,declared_native_work=0,
                table_sha256=hashlib.sha256(text.encode("ascii")).hexdigest(),table_bytes=len(text.encode("ascii")),
                table_build_seconds=time.monotonic()-began,common_problem_digest=self.problem_digest)
            return dict(old,phase="READY",selector_table=text,table_digest=receipt["table_sha256"],
                setup_json=encoded(receipt),setup_fee_ticks=10000000,model_state_digests=successors)
        result = self.joint.execute("four-baseline-setup","setup",(),update)
        self.observe()
        return result

    def step(self):
        self.observe()
        state = self.joint.control
        need(state["phase"] == "READY" and state["slot"] < 36, "next actual baseline slot")
        index,before = state["slot"],tuple(state["progress"])
        label,after,tail = next_choice(self.graph,self.ids,self._choices(),index,before,state["tail_mode"])
        actions = ()
        if label != "wait":
            kind,action = label.split("."); member = self.joint.members[kind]
            need(member.adapter.quote(action,member.payload) == dict(zip(contract.AXES,contract.NEXT_COST[label])),
                 "real baseline model quote differs from the common finite problem")
            actions = ((kind,action,self.registry.raw_input(kind) if action == "initialize" else None),)
        fee = contract.slot_fee(before,label)
        def update(old,successors,records):
            row = dict(slot=index,action=label,progress_before=list(before),progress_after=list(after),
                tail_mode=tail,tail_remaining=35-index if tail else 0,fee_ticks=fee,physical_records=list(records))
            return dict(old,slot=index+1,progress=list(after),tail_mode=tail,tail_remaining=row["tail_remaining"],
                slot_fee_ticks=old["slot_fee_ticks"]+fee,slot_records=[*old["slot_records"],encoded(row)],
                model_state_digests=successors)
        result = self.joint.execute("four-baseline-slot-"+str(index).zfill(2),
                                   "wait" if label == "wait" else "dispatch",actions,update)
        self.observe()
        return result

    def cleanup(self):
        self.observe()
        state = self.joint.control
        need(state["phase"] == "READY" and state["slot"] == 36, "all baseline slots must commit")
        p = tuple(state["progress"])
        unfinished = [k for k,x,m in zip(contract.KINDS,p,contract.MAX_PROGRESS) if x < m]
        need(bool(unfinished), "fixed deadline cannot finish all service phases")
        for kind in unfinished:
            member = self.joint.members[kind]
            need(member.adapter.quote("stop",member.payload) == dict(zip(contract.AXES,(0,0,0,0))),
                 "same zero-resource actual stop")
        def update(old,successors,records):
            row = dict(progress=list(p),unfinished=unfinished,fee_ticks=len(unfinished)*1000000,
                       physical_records=list(records))
            return dict(old,phase="CLEANED",cleanup_json=encoded(row),
                terminal_debit_ticks=contract.terminal_loss(p)-1000000,model_state_digests=successors)
        result = self.joint.execute("four-baseline-cleanup","cleanup",
                                   tuple((k,"stop",None) for k in unfinished),update)
        self.observe()
        return result

    def close(self):
        self.observe()
        need(self.joint.control["phase"] == "CLEANED", "whole unfinished portfolio first stopped")
        result = self.joint.execute("four-baseline-close","close",(),lambda old,successors,records:
            dict(old,phase="TERMINAL",terminal_debit_ticks=old["terminal_debit_ticks"]+1000000,
                 model_state_digests=successors))
        self.observe()
        return result
