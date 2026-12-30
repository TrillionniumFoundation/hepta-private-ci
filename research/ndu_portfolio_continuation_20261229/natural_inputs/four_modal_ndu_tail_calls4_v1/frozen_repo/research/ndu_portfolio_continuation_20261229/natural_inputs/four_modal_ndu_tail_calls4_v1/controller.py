"""Actual five-member owner control driven by one persisted complete NDU plan."""
from dataclasses import asdict
import hashlib

from durable_state_v1.budget_types import Cost
from four_modal_joint_v1 import four_contract as contract
from four_modal_joint_v1.four_registry import FourRegistry
from joint_real_forward_v1.joint_bridge import JointForward
from joint_state_v1.joint_owner import JointOwner
from state_codec import tree_digest

from . import portfolio
from .controller_state import audit_control, audit_owner, choose, encoded, need, require_tail_path
from .limited_contract import HARD_LIMITS
from .native import NativeIdentity, NativeRunner
from .qualified_tail_codec import decode, encode


class FourModalNduTailCalls4Joint:
    def __init__(self, joint, registry, native_identity):
        need(type(registry) is FourRegistry and type(native_identity) is NativeIdentity,
             "exact frozen registry and qualified-native identity required")
        self.objective, self.graph, self.ids, expected, adapters = portfolio.build(registry, native_identity)
        need(asdict(joint.binding) == asdict(expected) and set(joint.members) == set(adapters)
             and all(asdict(joint.members[k].binding) == asdict(b)
                     and joint.members[k].adapter.identity == a.identity
                     and joint.members[k].adapter.model is a.model for k, (a, b) in adapters.items()),
             "all actual adapters and coordinator must share the bound composition")
        self.joint, self.registry, self.native_identity = joint, registry, native_identity
        self.input_raw = encode(self.graph)
        self.input_digest = hashlib.sha256(self.input_raw).hexdigest()
        self.initial_digests = {k:tree_digest(a.initial_payload()) for k, (a, _) in adapters.items()}
        self._cache = None
        self.observe()

    @classmethod
    def create(cls, owner, run_id, registry, native_identity):
        need(type(owner) is JointOwner and type(registry) is FourRegistry
             and type(native_identity) is NativeIdentity, "unchanged typed owner and registry")
        _, graph, _, binding, adapters = portfolio.build(registry, native_identity)
        owner.create_run(run_id, Cost(**dict(zip(contract.AXES, HARD_LIMITS))),
            binding.objective_digest, maximum_operations=contract.MAXIMUM_OWNER_OPERATIONS,
            maximum_retained_bytes=contract.MAXIMUM_RETAINED_BYTES)
        state = dict(schema="hepta.joint-controller-state.v1", profile=portfolio.PROFILE,
            phase="NEW", slot=0, progress=[0, 0, 0, 0], tail_mode=False, tail_remaining=0,
            objective_digest=binding.objective_digest, model_generation=registry.generation,
            source_digest=contract.digest(registry.sources), resource_digest=registry.resource_digest,
            input_digest=hashlib.sha256(encode(graph)).hexdigest(), plan_tsv=None, plan_digest=None,
            setup_json=None, setup_fee_ticks=0, slot_fee_ticks=0, terminal_debit_ticks=0,
            slot_records=[], cleanup_json=None,
            model_state_digests={k:tree_digest(a.initial_payload()) for k, (a, _) in adapters.items()})
        return cls(JointForward.register(owner, run_id, binding, state, adapters), registry, native_identity)

    @classmethod
    def restore(cls, owner, run_id, registry, native_identity):
        need(type(owner) is JointOwner and type(registry) is FourRegistry
             and type(native_identity) is NativeIdentity, "same exact owner, registry and native pin")
        _, _, _, binding, adapters = portfolio.build(registry, native_identity)
        # Fence all four model members and the coordinator together. No native
        # runner or raw-input loader is involved in restoring the committed table.
        return cls(JointForward.restore(owner, run_id, binding, adapters), registry, native_identity)

    def _plan(self):
        text = self.joint.control["plan_tsv"]
        if text is None:
            return None
        need(type(text) is str, "persisted complete native TSV string")
        raw = text.encode("ascii")
        need(0 < len(raw) <= portfolio.MAX_PLAN_BYTES
             and hashlib.sha256(raw).hexdigest() == self.joint.control["plan_digest"], "persisted plan identity")
        if self._cache is None or self._cache[0] != text:
            result = decode(raw, self.graph, self.input_raw)
            need(result["precision"] and result["gap"] <= 1e-8, "fixed whole-policy numerical gate")
            require_tail_path(self.graph, self.ids, result)
            self._cache = (text, result)
        return self._cache[1]

    def observe(self):
        self.joint.verify_local()
        need(self.joint.control["input_digest"] == self.input_digest, "exact actual graph input")
        plan = self._plan()
        slot, progress, phase = audit_control(self.joint.control, self.registry, self.native_identity,
                                              self.graph, self.ids, plan, self.initial_digests)
        return audit_owner(self.joint, self.registry, self.graph, slot, progress, phase)

    def setup(self, runner, directory):
        self.observe()
        need(self.joint.control["phase"] == "NEW", "setup was already admitted or committed")
        need(type(runner) is NativeRunner and runner.identity == self.native_identity and runner.calls == 0,
             "one fresh runner for the bound qualified binary")
        def update(old, successors, records):
            need(not records, "setup has no physical model action")
            text, plan, receipt = runner.solve(self.graph, directory)
            require_tail_path(self.graph, self.ids, plan)
            return dict(old, phase="READY", plan_tsv=text, plan_digest=hashlib.sha256(text.encode("ascii")).hexdigest(),
                setup_json=encoded(receipt, 32768),
                setup_fee_ticks=contract.SETUP_TICKS+contract.NATIVE_WORK_PRICE_TICKS*plan["work"],
                model_state_digests=successors)
        result = self.joint.execute("four-calls4-ndu-setup", "setup", (), update)
        self.observe()
        return result

    def step(self, raw_input_for_kind=None):
        self.observe()
        old = self.joint.control
        need(old["phase"] == "READY" and old["slot"] < contract.NDU_HORIZON, "next admitted slot required")
        index, before = old["slot"], tuple(old["progress"])
        label, after, tail = choose(self.graph, self.ids, self._plan(), index, before, old["tail_mode"])
        actions = ()
        if label != "wait":
            kind, action = label.split(".")
            member = self.joint.members[kind]
            need(member.adapter.quote(action, member.payload) == dict(zip(contract.AXES, contract.NEXT_COST[label])),
                 "actual adapter quotation differs from bound planned service")
            loader = self.registry.raw_input if raw_input_for_kind is None else raw_input_for_kind
            actions = ((kind, action, loader(kind) if action == "initialize" else None),)
        fee = contract.slot_fee(before, label)
        def update(state, successors, records):
            row = dict(slot=index, action=label, progress_before=list(before), progress_after=list(after),
                tail_mode=tail, tail_remaining=contract.NDU_HORIZON-index-1 if tail else 0,
                fee_ticks=fee, physical_records=list(records))
            return dict(state, slot=index+1, progress=list(after), tail_mode=tail,
                tail_remaining=row["tail_remaining"], slot_fee_ticks=state["slot_fee_ticks"]+fee,
                slot_records=[*state["slot_records"], encoded(row)], model_state_digests=successors)
        result = self.joint.execute("four-calls4-ndu-slot-"+str(index).zfill(2),
                                    "wait" if label == "wait" else "dispatch", actions, update)
        self.observe()
        return result

    def cleanup(self):
        self.observe()
        state = self.joint.control
        need(state["phase"] == "READY" and state["slot"] == contract.NDU_HORIZON, "actual deadline required")
        p = tuple(state["progress"])
        unfinished = [k for k, x, m in zip(contract.KINDS, p, contract.MAX_PROGRESS) if x < m]
        need(bool(unfinished), "fixed H36 cannot contain all 44 service stages")
        for kind in unfinished:
            member = self.joint.members[kind]
            need(member.adapter.quote("stop", member.payload) == dict(zip(contract.AXES, (0, 0, 0, 0))),
                 "bound zero-resource actual stop")
        def update(old, successors, records):
            row = dict(progress=list(p), unfinished=unfinished, fee_ticks=len(unfinished)*contract.CLEANUP_TICKS,
                       physical_records=list(records))
            return dict(old, phase="CLEANED", cleanup_json=encoded(row),
                terminal_debit_ticks=contract.terminal_loss(p)-contract.CLEANUP_TICKS,
                model_state_digests=successors)
        result = self.joint.execute("four-calls4-ndu-cleanup", "cleanup",
                                    tuple((k, "stop", None) for k in unfinished), update)
        self.observe()
        return result

    def close(self):
        self.observe()
        need(self.joint.control["phase"] == "CLEANED", "whole deadline cleanup must commit before close")
        result = self.joint.execute("four-calls4-ndu-close", "close", (), lambda old, successors, records:
            dict(old, phase="TERMINAL", terminal_debit_ticks=old["terminal_debit_ticks"]+contract.CLEANUP_TICKS,
                 model_state_digests=successors))
        self.observe()
        return result
