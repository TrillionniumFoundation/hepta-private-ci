"""Separate offline replay; no migration of the original online controller."""
from dataclasses import asdict
import hashlib

from durable_state_v1.budget_types import Cost
from four_modal_joint_v1 import four_contract as old
from four_modal_joint_v1.four_registry import FourRegistry
from four_modal_ndu_joint_v1.controller import FourModalNduJoint
from four_modal_ndu_joint_v1.controller_state import audit_owner, encoded
from four_modal_ndu_joint_v1.native import NativeIdentity
from four_modal_ndu_joint_v1.qualified_tail_codec import encode
from joint_real_forward_v1.joint_bridge import JointForward
from joint_state_v1.joint_owner import JointOwner

from .quality_audit import audit_control
from .quality_contract import (PURPOSE, QualityEvidence, begin, failed, identifier,
    need, take, terminal_debit_ticks)
from .quality_graph import PROFILE, build


class OfflineContentController(FourModalNduJoint):
    """Original setup, step and close remain inherited; only create/restore are public constructors."""
    def __init__(self, *args, **kwargs):
        raise ValueError("USE_VERSIONED_OFFLINE_CREATE_OR_RESTORE")

    @classmethod
    def _attach(cls, joint, registry, native_identity, prepared, work, trace):
        value = object.__new__(cls)
        value.objective, value.graph, value.ids = prepared["objective"], prepared["graph"], prepared["ids"]
        value.objective_raw = old.canonical(value.objective)
        need(len(value.objective_raw) <= 65536, "OBJECTIVE_BYTES_CAP")
        value.joint, value.registry, value.native_identity = joint, registry, native_identity
        value.quality, value.generation = prepared["quality"], prepared["generation"]
        value.work, value.trace, value.observations = work, trace, []
        value.input_raw = encode(value.graph)
        value.input_digest = hashlib.sha256(value.input_raw).hexdigest()
        value.initial_digests, value._cache = prepared["initial_digests"], None
        need(type(joint) is JointForward and asdict(joint.binding) == asdict(prepared["binding"])
             and set(joint.members) == set(prepared["adapters"]), "NEW_COMPLETE_BINDING_SET")
        for kind, (adapter, binding) in prepared["adapters"].items():
            member = joint.members[kind]
            need(asdict(member.binding) == asdict(binding) and member.adapter is adapter
                 and member.adapter.model is adapter.model, "NEW_ACTUAL_MEMBER_BINDING")
        value.observe()
        return value

    @classmethod
    def create(cls, owner, run_id, registry, native_identity, quality, *, purpose, work, trace):
        begin(work, trace, (owner, run_id, registry, native_identity, quality, purpose))
        try:
            need(type(purpose) is str and purpose == PURPOSE and type(quality) is QualityEvidence, "OFFLINE_ONLY_NO_PREPAID_MODE")
            need(type(owner) is JointOwner and type(registry) is FourRegistry
                 and type(native_identity) is NativeIdentity, "ORIGINAL_OWNER_AND_MODELS")
            identifier(run_id)
            need(run_id != quality.document()["scope"]["source_run_id"], "FRESH_RUN_NO_MIGRATION")
            trace["build"], trace["adapter_calls"] = {}, []
            prepared = build(registry, native_identity, quality, work, trace["build"], trace["adapter_calls"])
            binding = prepared["binding"]
            state = dict(schema="hepta.joint-controller-state.v1", profile=PROFILE,
                phase="NEW", slot=0, progress=[0, 0, 0, 0], tail_mode=False, tail_remaining=0,
                objective_digest=binding.objective_digest, model_generation=registry.generation,
                source_digest=old.digest(registry.sources), resource_digest=registry.resource_digest,
                input_digest=hashlib.sha256(encode(prepared["graph"])).hexdigest(),
                plan_tsv=None, plan_digest=None, setup_json=None, setup_fee_ticks=0,
                slot_fee_ticks=0, terminal_debit_ticks=0, slot_records=[], cleanup_json=None,
                model_state_digests=prepared["initial_digests"], replay_purpose=PURPOSE,
                quality_source_generation=prepared["generation"],
                quality_evidence_json=prepared["quality"].raw.decode("ascii"))
            take(work, trace, "before_create_run")
            trace["owner_create_attempted"] = True
            owner.create_run(run_id, Cost(**dict(zip(old.AXES, old.FULL_PHYSICAL_COST))),
                binding.objective_digest, maximum_operations=old.MAXIMUM_OWNER_OPERATIONS,
                maximum_retained_bytes=old.MAXIMUM_RETAINED_BYTES)
            trace["owner_run_created"] = True
            trace["joint_registration_attempted"] = True
            joint = JointForward.register(owner, run_id, binding, state, prepared["adapters"])
            trace["joint_registered"] = True
            result = cls._attach(joint, registry, native_identity, prepared, work, trace)
            trace["provisional"] = dict(frontier=asdict(result.joint.frontier),
                binding=asdict(result.joint.binding), input_digest=result.input_digest)
            take(work, trace, "create_return")
            trace["returned"] = True
            return result
        except BaseException as error:
            failed(trace, error)
            raise

    @classmethod
    def restore(cls, owner, run_id, registry, native_identity, quality, *, purpose, work, trace):
        begin(work, trace, (owner, run_id, registry, native_identity, quality, purpose))
        try:
            need(type(purpose) is str and purpose == PURPOSE and type(quality) is QualityEvidence, "OFFLINE_ONLY_NO_PREPAID_MODE")
            need(type(owner) is JointOwner and type(registry) is FourRegistry
                 and type(native_identity) is NativeIdentity, "ORIGINAL_OWNER_AND_MODELS")
            identifier(run_id)
            need(run_id != quality.document()["scope"]["source_run_id"], "NO_OLD_RUN_REBIND")
            trace["build"], trace["adapter_calls"] = {}, []
            prepared = build(registry, native_identity, quality, work, trace["build"], trace["adapter_calls"])
            take(work, trace, "before_original_restore")
            trace["restore_attempted"] = True
            joint = JointForward.restore(owner, run_id, prepared["binding"], prepared["adapters"])
            trace["restore_returned"] = True
            result = cls._attach(joint, registry, native_identity, prepared, work, trace)
            trace["provisional"] = dict(frontier=asdict(result.joint.frontier),
                binding=asdict(result.joint.binding), input_digest=result.input_digest)
            take(work, trace, "restore_return")
            trace["returned"] = True
            return result
        except BaseException as error:
            failed(trace, error)
            raise

    def observe(self):
        need(len(self.observations) < 256, "READ_ONLY_OBSERVATION_TRACE_CAP")
        trace = {}; self.observations.append(trace)
        begin(self.work, trace, (self.joint.frontier, self.joint.control))
        try:
            take(self.work, trace, "verify_local")
            self.joint.verify_local()
            need(self.joint.control["input_digest"] == self.input_digest,
                 "EXACT_NEW_GRAPH_INPUT")
            take(self.work, trace, "observe_parameters")
            need(self.registry.parameter_digests() ==
                 self.quality.document()["scope"]["parameter_digests"], "RECORDED_PARAMETERS_CHANGED")
            take(self.work, trace, "decode_saved_plan")
            plan = self._plan()
            trace["control_audit"] = {}
            slot, progress, phase = audit_control(
                self.joint.control, self.registry, self.native_identity,
                self.graph, self.ids, plan, self.initial_digests, self.quality, self.generation,
                work=self.work, trace=trace["control_audit"])
            take(self.work, trace, "original_owner_audit")
            trace["owner_inspection_attempted"] = True
            view = audit_owner(self.joint, self.registry, self.graph, slot, progress, phase)
            trace["provisional"] = view
            take(self.work, trace, "observe_return")
            trace["returned"] = True
            return view
        except BaseException as error:
            failed(trace, error)
            raise

    def cleanup(self):
        self.observe()
        state = self.joint.control
        need(state["phase"] == "READY" and state["slot"] == old.NDU_HORIZON,
             "ACTUAL_DEADLINE_REQUIRED")
        progress = tuple(state["progress"])
        unfinished = [k for k, x, m in zip(old.KINDS, progress, old.MAX_PROGRESS) if x < m]
        need(bool(unfinished), "FIXED_H36_CANNOT_FINISH_44_STAGES")
        for kind in unfinished:
            member = self.joint.members[kind]
            need(member.adapter.quote("stop", member.payload) == dict(zip(old.AXES, (0, 0, 0, 0))),
                 "ORIGINAL_ZERO_RESOURCE_STOP")
        def update(state, successors, records):
            row = dict(progress=list(progress), unfinished=unfinished,
                fee_ticks=len(unfinished)*old.CLEANUP_TICKS, physical_records=list(records))
            return dict(state, phase="CLEANED", cleanup_json=encoded(row),
                terminal_debit_ticks=terminal_debit_ticks(progress, self.quality)-old.CLEANUP_TICKS,
                model_state_digests=successors)
        result = self.joint.execute("four-ndu-cleanup", "cleanup",
                                   tuple((kind, "stop", None) for kind in unfinished), update)
        self.observe()
        return result

    def complete_plan_record(self, *, trace):
        """Export the exact saved native table, not a P256 fixed-family conversion."""
        begin(self.work, trace, (self.joint.frontier, self.quality))
        try:
            self.observe()
            control = self.joint.control
            plan = self._plan()
            need(plan is not None and control["phase"] != "NEW", "COMMITTED_COMPLETE_PLAN_REQUIRED")
            before = dict(controller=asdict(self.joint.frontier),
                members={kind:asdict(member.frontier) for kind, member in self.joint.members.items()})
            take(self.work, trace, "complete_plan_copy")
            result = dict(schema="hepta.h36-is-offline-complete-native-plan.v1",
                purpose=PURPOSE, quality_record=self.quality.raw,
                quality_record_digest=self.quality.digest, source_generation=self.generation,
                objective_json=self.objective_raw, graph_bindings=tuple(self.graph["bindings"]),
                full_input_tsv=self.input_raw, full_output_tsv=control["plan_tsv"].encode("ascii"),
                setup_receipt_json=control["setup_json"], owner_frontiers=before,
                owner_binding=asdict(self.joint.binding), slot=control["slot"],
                progress=tuple(control["progress"]), tail_mode=control["tail_mode"],
                native_identity=asdict(self.native_identity),
                root_optimal_interval=tuple(plan["optimal"]), root_policy_interval=tuple(plan["policy"]),
                root_numerical_gap=plan["gap"], native_completed_work=plan["work"],
                encoding="ORIGINAL_BINARY64_CODEC_NOT_P256",
                continuation_family="complete original progress plus absorbing WAIT",
                initial_state_only_for_root_value=True, current_state_value=None,
                actual_conditioning="same frozen parameters and recorded I/S outputs; successful execution",
                terminal_rounding_gap_extra_strict_upper=(2, old.SCALE),
                p256_action_value_producer=False,
                action_intervals_are_optimal_child_backups_not_fixed_continuation=True,
                online_prepaid_supported=False, true_conditional_calibration=None,
                full_online_net_value=None, authority="DENY_ALL")
            trace["provisional"] = result
            self.observe()
            after = dict(controller=asdict(self.joint.frontier),
                members={kind:asdict(member.frontier) for kind, member in self.joint.members.items()})
            need(after == before and self.joint.control is control, "OWNER_CHANGED_DURING_EXPORT")
            take(self.work, trace, "complete_plan_return")
            trace["returned"] = True
            return result
        except BaseException as error:
            failed(trace, error)
            raise
