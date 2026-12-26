"""One callable, paid static8 -> constant-code proposal -> static8 pilot.

No initializer, saved-Tree fabrication, target proxy, bank selection, retry,
dynamic evaluation or process launcher is provided here. The caller must first
admit the successful original C archive and the separately frozen CInitial.
"""
import sys
import natural400_bank as original_bank
from nobj_support import Meter, Patch
from nhp_enum_work import EnumerationWork
from nhp_contract import PROFILE, check_observations
from nhp_owner import preflight
from nhp_proposal import propose
from nhp_evaluate import generate, score, baseline_report, candidate_report
from nhp_counts import PHASE, report as count_report

def _error(error):
    return {"type": type(error).__name__, "message": str(error)}

def run_pilot(*, owner, kernel, baseline, bank_root, adapter, meter):
    """Return an adopted owner only after the complete actual cohort gate.

    Root's outer success/complete-archive gate remains necessary before later
    use. Public CInitial fields alone are not a successful-47 admission proof.
    """
    if type(meter) is not Meter or meter.target_read_enabled:
        raise TypeError("Fresh target-disabled original objective-bank Meter required")
    if any(key.startswith(PHASE+":") for key in meter.calls):
        raise ValueError("This Meter already contains a pilot attempt; no retry")
    meter.phase = PHASE; meter.case = "preflight"
    before_measured = dict(meter.measured)
    first_bank_event = len(meter.bank_events)
    work = EnumerationWork(meter)
    bank = None; primary = None; traceback = None; cleanup_errors = []
    outcome = None; post = None
    with Patch(meter, adapter) as patch:
        try:
            admitted = meter.call("direct_preflight", preflight, owner, kernel, baseline)
            meter.keep("restored_C_owner_admission", admitted)
            holder = {}
            def construct():
                value = original_bank.Bank(bank_root, retain=meter.bank_retainer())
                holder["bank"] = value
                return {"manifest": value.manifest, "root": str(value.root),
                        "target_reads": value.target_reads}
            meter.call("bank_construct", construct)
            bank = holder["bank"]; patch.bind_bank(bank)
            batch = bank.observations("train")
            meter.call("direct_observations_check", check_observations, batch, baseline)
            meter.case = "complete_initial_static8_before_targets"
            initial = generate(meter, "initial", owner, batch, kernel)
            early = [row for row in meter.bank_events[first_bank_event:]
                     if row.get("kind") == "reward-target"]
            meter.keep("before_first_training_target", {
                "actual_target_reads": bank.target_reads, "target_read_events": tuple(early),
                "tree_capture": initial["tree_capture"],
                "emission_capture": initial["emission_capture"],
                "tree_identity": initial["tree"].identity,
                "all_eight_actual_complete_returns": True})
            if bank.target_reads or early:
                raise AssertionError("Target access preceded complete actual static8 emission")
            meter.target_read_enabled = True
            try:
                targets = bank.reward_targets(batch, generation_tree=initial["tree"],
                                              emissions=initial["emissions"])
            finally:
                meter.target_read_enabled = False
            meter.keep("original_training_targets_after_complete_generation", targets)
            initial = score(meter, "initial", initial, targets, adapter)
            binding = meter.call("direct_baseline_check", baseline_report, initial, baseline)
            if not binding["passed"]:
                raise ValueError("Actual initial static8 differs from frozen C baseline")
            meter.case = "fixed_all8_image792_constant_code_enumeration"
            proposal = propose(meter, owner, initial, batch, targets, work)
            meter.keep("complete_constant_code_proposal", proposal)
            meter.case = "complete_candidate_static8"
            candidate = generate(meter, "candidate", proposal["candidate"], batch, kernel)
            candidate = score(meter, "candidate", candidate, targets, adapter)
            decision = meter.call("constant_candidate_checks", candidate_report,
                initial, candidate, baseline, targets, proposal["owner_change"],
                proposal["chosen_score"], proposal["selected_code"])
            if not decision["invariants_passed"]:
                raise AssertionError("Actual constant-head owner/feature/output invariant failed")
            meter.keep("complete_hard_cohort_decision", decision)
            outcome = {"schema": PROFILE, "accepted": decision["accepted"],
                "status": "accepted" if decision["accepted"] else "rejected",
                "selected_owner": proposal["candidate"] if decision["accepted"] else owner,
                "original_owner": owner, "proposal": proposal, "initial": initial,
                "candidate": candidate, "decision": decision,
                "baseline_binding_identity": baseline.identity(),
                "fixed_historical_baseline_f64le": baseline.external_ce_f64le,
                "initial_baseline_comparison": binding,
                "new_dynamic_or_generalization_claim": False}
        except BaseException as error:
            primary, traceback = error, sys.exc_info()[2]
        finally:
            meter.target_read_enabled = False
            if bank is not None:
                try:
                    post = bank.postcheck()
                    meter.keep("complete_used_training_bank_postcheck", post)
                except BaseException as error:
                    cleanup_errors.append({"stage": "bank_postcheck", **_error(error)})
                    if primary is None: primary, traceback = error, sys.exc_info()[2]
            try:
                meter.keep("complete_enumeration_arithmetic_prefix", work.record())
            except BaseException as error:
                cleanup_errors.append({"stage": "enumeration_arithmetic_accounting", **_error(error)})
                if primary is None: primary, traceback = error, sys.exc_info()[2]
            if primary is not None:
                try:
                    meter.store.event("pilot_failed_no_adoption", {
                        "primary": _error(primary), "cleanup_errors": cleanup_errors,
                        "actual_call_prefix": meter.record(),
                        "original_owner_identity": owner.identity,
                        "unchanged_original_is_the_only_permitted_fallback": True})
                except BaseException as error:
                    cleanup_errors.append({"stage": "failure_retention", **_error(error)})
        if primary is not None:
            for row in cleanup_errors:
                try: print("pilot cleanup failure: "+repr(row), file=sys.stderr, flush=True)
                except BaseException: pass
            raise primary.with_traceback(traceback)
        counts = count_report(meter, before_measured, post, outcome["proposal"], work)
        meter.keep("actual_complete_pilot_counts", counts)
        if not counts["passed"]:
            raise AssertionError("Actual pilot call membership or paid counts differ")
        outcome["counts"] = counts
        outcome["enumeration_arithmetic"] = work.record()
        outcome["complete_bank_postcheck"] = post
        meter.keep("complete_pilot_result_before_adoption", outcome)
        return outcome
