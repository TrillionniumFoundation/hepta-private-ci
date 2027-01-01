"""SOURCE-ONLY adapter to existing actual HIA owner and full-image routines.

No entry point. Do not import/call in offline qualification. Future execution
needs its own complete source/input/environment/lease/root admission. This
adapter neither issues that admission nor changes old stage/CAS/restore code.
"""
from __future__ import annotations
import hashlib
import json
import sys
from pathlib import Path
from always_restore_flow import drive_once, need
from lower_to_existing_stage import lower_ir, owner_wire

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def require_distinct_service_stores(parameter_service, norm_service, owner_db):
    """Future read-only SQL identity gate, before any new stage call.

    The unchanged fullnorm SQL comparer permits only its own two added leases
    and one artifact-root profile. It CANNOT share a store with the parameter
    transaction's two active leases. The outer authority must bind both full
    store closures and both audit allowlists; this helper grants neither.
    """
    need(parameter_service is not norm_service, "DISTINCT_ORIGINAL_SERVICE_OBJECTS")
    identities=[]
    for db in (parameter_service.store.db, norm_service.store.db, owner_db):
        rows=db.execute("PRAGMA database_list").fetchall()
        names=[r[2] for r in rows if r[1]=="main"]
        need(len(names)==1 and type(names[0]) is str and names[0],
             "ACTUAL_FILE_BACKED_SQL_MAIN_IDENTITY")
        original=Path(names[0])
        need(original.is_absolute() and not original.is_symlink(), "EXACT_SQL_PATH_WITHOUT_LEAF_SYMLINK")
        path=original.resolve(strict=True);info=path.stat()
        need(path==original and path.is_file(), "REGULAR_RETAINED_SQL_FILE")
        identities.append((str(path),info.st_dev,info.st_ino))
    need(len({v[0] for v in identities})==3
         and len({(v[1],v[2]) for v in identities})==3,
         "PARAMETER_NORM_AND_OWNER_SQL_ARE_DISJOINT")
    return identities

class OriginalSameImageRun:
    """Calls the original one-norm/three-return capture and 582-call consumer.

    b is the separately source-bound fullnorm Boundary with an already
    authorized real service and fresh scope. Existing parameter/control leases
    belong to the original owner. New page/merge leases belong to run_complete.
    A generic dictionary/IR PASS is never used as proof of quiescence.
    """
    def __init__(self, *, b, torch, context, oracle, plan, source_bindings):
        self.b, self.torch, self.context, self.oracle, self.plan = b, torch, context, oracle, plan
        self.source_bindings = json.loads(owner_wire(source_bindings))
        self.state = "NOT_ENTERED"
        self.result = None
        self.calls = {"original_norm_attempts":0, "numeric_run_entries":0}
        # Constructor itself performs no SDK/torch/owner call.

    def closed_for_restore(self):
        return self.state in ("NOT_ENTERED", "PRIVATE_RESTORED_NO_HIA_STARTED",
                              "ALL_NUMERIC_INVOCATIONS_RETURNED_AND_LEASES_RELEASED")

    def run(self, *, stage_context, native_container):
        from image_capture import capture_same_original_images, persist_capture
        from native_pages import run_complete
        from sql_custody import readonly_baseline
        from fullnorm_common import wire
        need(self.state == "NOT_ENTERED" and self.calls["numeric_run_entries"] == 0,
             "NUMERIC_SCOPE_MUST_BE_NEW")
        need(native_container == self.plan.selected_adapter,
             "ACTUAL_NATIVE_CONTAINER_EQUALS_FROZEN_SELECTED_BYTES")
        need(self.b.service is not None, "ROOT_BOUND_REAL_SERVICE_REQUIRED")
        need(not self.b.unknown and self.b.active_native is None,
             "NO_UNKNOWN_PRIOR_NATIVE_SCOPE")
        need(sys.getprofile() is None, "ORIGINAL_CAPTURE_PROFILE_EXCLUSIVE")
        self.calls["numeric_run_entries"] = 1
        self.state = "PRIVATE_CAPTURE_OR_RESTORE_NOT_YET_CONFIRMED"
        self.calls["original_norm_attempts"] = 1
        captured = capture_same_original_images(self.torch, self.context, self.oracle,
              self.plan, deadline=self.b.deadline_ns / 1e9, counters=self.b.capture_counts)
        # Original capture performed its own finally and verified all private
        # factors/base/bias/parents/pointer. It still accurately identifies its
        # A input as the saved selected bytes; the equality above is the NEW join.
        self.state = "PRIVATE_RESTORED_NO_HIA_STARTED"
        need(captured.plan_binding_json == self.plan.binding_json,
             "CAPTURE_FROM_EXACT_ORIGINAL_FIXED_PLAN")
        capture, descriptor = persist_capture(captured, self.b.out / "captured_images",
                                               deadline=self.b.deadline_ns / 1e9)
        prefix = {"schema":"hepta.target-word.same-image-fact.v1",
          "stage_context_sha256":sha(owner_wire(stage_context)),
          "native_complete_adapter_sha256":sha(native_container),
          "candidate_a_sha256":sha(self.plan.selected_a),
          "original_parent_snapshot_sha256":self.plan.binding["parent_snapshot_manifest_sha256"],
          "original_parent_effective_anchors":self.plan.binding["parent_effective_anchors"],
          "full_fixed_plan_binding_sha256":sha(self.plan.binding_json),
          "capture":descriptor, "source_bindings":self.source_bindings,
          "saved_selected_A_equals_actual_native_A":True,
          "capture_source_origin_label_rewritten":False,
          "numeric_fact_is_acceptance_authority":False, "production_adoption_count":0}
        if not capture["original_cpu_gate_accepted"]:
            self.result = dict(prefix, original_cpu_gate_pass=False,
                               exact_additional_gate_pass=None, new_norm_native_calls=0,
                               all_new_norm_leases_released=True)
            return self.result
        self.b.bound_open_guard.register_completed_capture(capture)
        before, before_custody = readonly_baseline(self.b)
        self.state = "NUMERIC_NATIVE_SCOPE_NOT_YET_CLOSED"
        sys.setprofile(self.b.profile)
        try:
            answer = run_complete(self.b, capture, before)
        except BaseException:
            # The original routine preserves unfinished leases/SQL. Do not
            # manufacture termination from a raised Python exception.
            self.state = "UNKNOWN_NUMERIC_NATIVE_OR_LEASE_SCOPE"
            raise
        finally:
            sys.setprofile(None)
        need(not self.b.unknown and self.b.active_native is None
             and not self.b.active_frames
             and self.b.counts["native_runner_entries"] == 582
             and self.b.counts["native_runner_terminal_returns"] == 582
             and self.b.counts["native_full_success_cases"] == 582,
             "CLOSED_ORIGINAL_NUMERIC_SCOPE")
        need(answer["native_page_calls"] == 578 and answer["native_merge_calls"] == 4
             and answer["all_new_leases_released"] is True
             and answer["full_original_F32_word_pairs"] == 591104,
             "EXACT_ORIGINAL_FULL_IMAGE_COUNTS")
        self.state = "ALL_NUMERIC_INVOCATIONS_RETURNED_AND_LEASES_RELEASED"
        self.result = dict(prefix, original_cpu_gate_pass=True,
             exact_additional_gate_pass=answer["exact_additional_gate_pass"],
             new_norm_native_calls=582, all_new_norm_leases_released=True,
             original_complete_result=answer, SQL_baseline_custody=before_custody)
        return self.result

class _ExistingOwnerPorts:
    def __init__(self, owner, lowered, page_lease, decision_key, policy_ref, numerics, note):
        self.owner, self.lowered = owner, lowered
        self.page_lease = json.loads(owner_wire(page_lease))
        self.decision_key, self.policy_ref = decision_key, json.loads(owner_wire(policy_ref))
        self.numerics, self.note = numerics, note
        self.before = lowered["original_stage_arguments"]["expected"]
        self.stage_context = None
        self.last_decision = None

    def stage(self):
        a = self.lowered["original_stage_arguments"]
        return self.owner.stage(a["key"], a["expected"], self.page_lease, a["edits"],
                                candidate_sha256=a["candidate_sha256"], mode=a["mode"])

    def validate_stage(self, reply):
        expected = reply["head"]
        need(owner_wire(reply["parent"]) == owner_wire(self.before)
             and owner_wire(self.owner.inspect()) == owner_wire(expected),
             "FULL_CURRENT_ORIGINAL_STAGE_HEAD")
        need(expected["generation"] == self.before["generation"]
             and expected["epoch"] == self.before["epoch"] + 1
             and expected["state"] == "quality_pending"
             and expected["reservation"] is None
             and owner_wire(expected["artifact"]) == owner_wire(self.before["artifact"]),
             "PRIVATE_STAGE_RETAINS_ACTIVE_PARENT_AND_EXACT_COUNTERS")
        self.stage_context = self.owner.evidence_binding(self.decision_key, expected, self.policy_ref)
        need(self.stage_context["write_set_sha256"] ==
             self.lowered["binding_sidecar"]["owner_write_set_sha256"],
             "ORIGINAL_STAGE_REQUEST_AND_WRITE_SET_JOIN")

    def retain_and_check_candidate(self, expected):
        ref = self.owner.retain_full_candidate(expected)
        raw = self.owner.read(ref)
        need(raw == self.owner.plan.selected_adapter, "FULL_ORIGINAL_NATIVE_CONTAINER")
        return raw

    def numeric_fact(self, expected, native_container):
        need(owner_wire(self.owner.inspect()) == owner_wire(expected), "HEAD_BEFORE_NUMERICS")
        return self.numerics.run(stage_context=self.stage_context, native_container=native_container)

    def validate_fact_identity(self, expected, native_container, fact):
        need(type(fact) is dict and fact.get("numeric_fact_is_acceptance_authority") is False
             and fact.get("stage_context_sha256") == sha(owner_wire(self.stage_context))
             and fact.get("native_complete_adapter_sha256") == sha(native_container)
             and fact.get("candidate_a_sha256") == sha(self.owner.plan.selected_a)
             and fact.get("full_fixed_plan_binding_sha256") == sha(self.owner.plan.binding_json)
             and owner_wire(self.owner.inspect()) == owner_wire(expected),
             "FRESH_FACT_IDENTITY_AND_HEAD_JOIN_ONLY")

    def numeric_scope_closed_for_restore(self):
        return self.numerics.closed_for_restore()

    def always_restore(self, expected):
        reply = self.owner.decide(self.decision_key, expected, self.policy_ref)
        self.last_decision = reply
        return reply

    def retain_and_check_restoration(self, reply):
        ref = self.owner.retain_full_restoration(reply)
        need(self.owner.read(ref) == self.owner.plan.before_adapter, "ALL_ORIGINAL_CONTAINER_BYTES")
        after = self.owner.inspect()
        need(owner_wire(after) == owner_wire(reply["head"])
             and after["generation"] == self.before["generation"]
             and after["epoch"] == self.before["epoch"] + 2
             and after["state"] == "ready" and after["reservation"] is None
             and after["pending_stage"] is None and after["candidate_artifact"] is None
             and owner_wire(after["artifact"]) == owner_wire(self.before["artifact"]),
             "ORIGINAL_POST_RESTORE_TYPED_HEAD")

    def observe_original_commit(self):
        observed = self.owner.observe_control(self.decision_key)
        need(owner_wire(observed["observed_head"]) == owner_wire(self.last_decision["head"]),
             "REAL_POSTCOMMIT_OBSERVATION")

def run_with_existing_owner(*, owner, raw_ir, fresh_page_lease, decision_key,
                            negative_policy_ref, numeric_runner, note):
    """Future ROOT-admitted call; not an offline fixture or automatic permission."""
    from scorer3_a_owner import Scorer3AOwner, AlwaysRestoreIssuer, TransitionOnlyControl
    from leased_backend import LeasedBackend
    need(type(owner) is Scorer3AOwner and type(owner.issuer) is AlwaysRestoreIssuer
         and type(owner.control) is TransitionOnlyControl and owner.recovery_issuer is None,
         "EXACT_ORIGINAL_NEGATIVE_ONLY_OWNER")
    need(type(numeric_runner) is OriginalSameImageRun
         and numeric_runner.plan is owner.plan, "SAME_ORIGINAL_PLAN_NUMERIC_RECEIVER")
    need(type(owner.backend) is LeasedBackend and owner.backend.page_hook is None,
         "EXACT_ORIGINAL_PARAMETER_BACKEND_WITHOUT_CALL_INJECTION")
    need(numeric_runner.b.service is not None,
         "ROOT_ALREADY_BOUND_INDEPENDENT_NORM_SERVICE")
    require_distinct_service_stores(owner.backend.service,numeric_runner.b.service,owner.db)
    need(type(decision_key) is str and 1 <= len(decision_key) <= 200, "BOUNDED_NEW_DECISION_KEY")
    raw_policy = owner.read(negative_policy_ref)
    need(raw_policy == owner.issuer.policy_bytes()
         and sha(raw_policy) == negative_policy_ref["sha256"], "ORIGINAL_ALWAYS_RESTORE_POLICY")
    lowered = lower_ir(raw_ir, original_fixed_plan=owner.plan, observed_ready_head=owner.inspect())
    need(decision_key != lowered["original_stage_arguments"]["key"], "DISTINCT_ROOT_OPERATION_KEYS")
    keys=(lowered["original_stage_arguments"]["key"],decision_key)
    need(not owner.db.execute("SELECT request_key FROM operations WHERE request_key IN (?,?)",keys).fetchall(),
         "NEW_SCOPE_NO_COMPLETED_REPLAY_OR_UNKNOWN_REENTRY")
    ports = _ExistingOwnerPorts(owner, lowered, fresh_page_lease, decision_key,
                                negative_policy_ref, numeric_runner, note)
    return drive_once(ports)
