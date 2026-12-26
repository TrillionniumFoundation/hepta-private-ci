"""Two paid coordinate tables with independent hard and exact-real acceptance."""
import sys
import natural400_bank as bank_module
from nobj_support import Meter, Patch
from nhp_enum_work import EnumerationWork
from nhp_evaluate import generate, score
from nhp_contract import word
from nci_contract import PROFILE, PHASE, preflight, observations
from nci_proposal import propose
from nci_report import initial_report, candidate_report, net_rewards
from nci_interval import IntervalWork
from nci_counts import report as count_report

def _error(error):
    return {"type": type(error).__name__, "message": str(error)}

def run(*, restored_C, selected_recovery, owner, bank_root, adapter, meter):
    if type(meter) is not Meter or meter.target_read_enabled:
        raise TypeError("Fresh target-disabled original objective-bank meter")
    if any(key.startswith(PHASE + ":") for key in meter.calls):
        raise ValueError("No retry on a used coordinate-pilot identity")
    baseline = restored_C["baseline"]; kernel = restored_C["kernel"]
    meter.phase = PHASE; meter.case = "preflight"
    before = dict(meter.measured); first_event = len(meter.bank_events)
    work = EnumerationWork(meter); integer = IntervalWork(meter)
    bank = None; post = None; primary = tb = None; cleanup = []
    outcome = None; steps = []
    current_owner = owner; current = None; current_real_feasible = False
    with Patch(meter, adapter) as patch:
        try:
            admitted = meter.call("coordinate_preflight", preflight,
                restored_C["owner"], owner, kernel, baseline, selected_recovery.binding["selected_owner"])
            meter.keep("coordinate_separate_initial_owners", admitted)
            holder = {}
            def construct():
                value = bank_module.Bank(bank_root, retain=meter.bank_retainer())
                holder["bank"] = value
                return {"manifest": value.manifest, "root": str(value.root), "target_reads": value.target_reads}
            meter.call("bank_construct", construct)
            bank = holder["bank"]; patch.bind_bank(bank)
            batch = bank.observations("train")
            meter.call("coordinate_observations_check", observations, batch, baseline)
            meter.case = "initial_current_static8_before_targets"
            current = generate(meter, "coordinate_initial", current_owner, batch, kernel)
            early = tuple(x for x in meter.bank_events[first_event:] if x.get("kind") == "reward-target")
            meter.keep("coordinate_before_first_target", {"target_reads": bank.target_reads,
                "target_events": early, "tree_capture": current["tree_capture"],
                "emission_capture": current["emission_capture"], "tree_identity": current["tree"].identity})
            if bank.target_reads or early:
                raise AssertionError("Training targets were accessed before all eight complete outputs")
            reference = meter.call("coordinate_selected_reference", selected_recovery.after_generated, current, batch)
            meter.target_read_enabled = True
            try:
                targets = bank.reward_targets(batch, generation_tree=current["tree"],
                                              emissions=current["emissions"])
            finally:
                meter.target_read_enabled = False
            meter.keep("coordinate_targets_after_all8_outputs", targets)
            current = score(meter, "coordinate_initial", current, targets, adapter)
            initial_check = meter.call("coordinate_initial_check", initial_report, current, restored_C, reference)
            if not initial_check["passed"]:
                raise ValueError("The newly generated starting owner differs from its original selected evidence")
            initial_certificate = integer.evaluate("initial_selected_real_status",
                restored_C["historical_net"], net_rewards(current), restored_C["historical_net"],
                baseline.external_ce_f64le)
            meter.keep("coordinate_initial_real_certificate", initial_certificate)
            current_real_feasible = initial_certificate["certified"]
            initial_state = current
            # Initial overlap is only unproven. It never suppresses either fixed round.
            for round_index in range(2):
                meter.case = "coordinate_round_%d" % round_index
                proposal = propose(meter, current_owner, current, batch, targets, baseline, work, round_index)
                proposal_capture = meter.keep("coordinate_round_%d_proposal" % round_index, proposal)
                previous = current_owner
                step = {"round": round_index, "selection": proposal["selection"],
                    "score_returns": proposal["score_returns"], "proposal_capture": proposal_capture,
                    "score_receipts": proposal["score_receipts"],
                    "input_owner": proposal["input_binding"]["state"].owner_identity,
                    "input_tree": proposal["input_binding"]["state"].actual_tree_identity,
                    "candidate_owner": None if proposal["candidate"] is None else proposal["candidate"].identity,
                    "starting_owner": previous.identity, "candidate_evaluated": proposal["candidate"] is not None,
                    "coordinate": proposal["selection"]["coordinate"],
                    "code": proposal["selection"]["entry"][1], "accepted": False,
                    "prior_current_real_feasible": current_real_feasible,
                    "hard_report": None, "real_certificate": None,
                    "candidate_tree_capture": None, "candidate_emission_capture": None}
                if proposal["candidate"] is not None:
                    meter.case = "coordinate_round_%d_actual_static8" % round_index
                    candidate = generate(meter, "coordinate_round_%d_candidate" % round_index,
                                         proposal["candidate"], batch, kernel)
                    candidate = score(meter, "coordinate_round_%d_candidate" % round_index,
                                      candidate, targets, adapter)
                    hard = meter.call("coordinate_hard_check", candidate_report, current, candidate,
                        baseline, targets, proposal["owner_change"], proposal["selected_score"],
                        proposal["selection"]["coordinate"], proposal["selection"]["entry"][1])
                    meter.keep("coordinate_round_%d_hard_report" % round_index, hard)
                    if not hard["invariants_passed"]:
                        raise AssertionError("Owner/state/readout/unselected-output invariant failed")
                    certificate = integer.evaluate("round_%d_candidate" % round_index,
                        net_rewards(current), net_rewards(candidate), restored_C["historical_net"],
                        baseline.external_ce_f64le)
                    accepted = hard["hard_passed"] and certificate["certified"]
                    step.update(hard_report=hard, real_certificate=certificate, accepted=accepted,
                        candidate_tree_capture=candidate["tree_capture"],
                        candidate_emission_capture=candidate["emission_capture"])
                    if accepted:
                        current_owner = proposal["candidate"]; current = candidate
                        current_real_feasible = True
                step.update(selected_owner=current_owner.identity, current_real_feasible=current_real_feasible,
                    ordinary_rejection_retains_previous=not step["accepted"],
                    current_CE_word=word(current["objective"].external_ce))
                meter.keep("coordinate_round_%d_decision_before_next_round" % round_index, step)
                steps.append(step)
            outcome = {"schema": PROFILE, "passed": True,
                "selected_owner": current_owner, "starting_owner": owner,
                "initial_check": initial_check, "initial_real_certificate": initial_certificate,
                "steps": tuple(steps), "accepted_any": any(x["accepted"] for x in steps),
                "accepted_rounds": sum(x["accepted"] for x in steps),
                "final_current_real_feasible": current_real_feasible,
                "historical_B_word": baseline.external_ce_f64le,
                "historical_real_net_rewards": restored_C["historical_net"],
                "final_actual_net_rewards": net_rewards(current),
                "initial_actual_tree_capture": initial_state["tree_capture"],
                "final_actual_tree_capture": current["tree_capture"],
                "final_actual_emission_capture": current["emission_capture"],
                "final_actual_static_objective": current["objective"],
                "baseline_binding_identity": baseline.identity(),
                "outer_success_required_before_selected_owner_use": True,
                "fatal_fallback_is_pre_run_owner_only": True,
                "dynamic_or_generalization_claimed": False}
        except BaseException as error:
            primary, tb = error, sys.exc_info()[2]
        finally:
            meter.target_read_enabled = False
            if bank is not None:
                try:
                    post = bank.postcheck()
                    meter.keep("coordinate_complete_bank_postcheck", post)
                except BaseException as error:
                    cleanup.append({"stage": "bank_postcheck", **_error(error)})
                    if primary is None: primary, tb = error, sys.exc_info()[2]
            for label, record in (("coordinate_complete_float_prefix", work.record),
                                  ("coordinate_complete_interval_prefix", integer.record)):
                try:
                    meter.keep(label, record())
                except BaseException as error:
                    cleanup.append({"stage": label, **_error(error)})
                    if primary is None: primary, tb = error, sys.exc_info()[2]
            if primary is not None:
                try:
                    meter.store.event("coordinate_fatal_no_new_owner", {
                        "primary": _error(primary), "cleanup": cleanup, "actual_prefix": meter.record(),
                        "pre_run_owner": owner.identity, "intermediate_acceptances_not_authorized": True})
                except BaseException as error:
                    cleanup.append({"stage": "fatal_retention", **_error(error)})
        if primary is not None:
            for row in cleanup:
                try: print("coordinate cleanup error: " + repr(row), file=sys.stderr, flush=True)
                except BaseException: pass
            raise primary.with_traceback(tb)
        counts = count_report(meter, before, post, steps, work, integer)
        meter.keep("coordinate_actual_counts_before_assert", counts)
        if not counts["passed"]:
            raise AssertionError("The complete fixed coordinate call/count contract differs")
        outcome["counts"] = counts
        outcome["bank_postcheck"] = post
        outcome["floating_work"] = work.record()
        meter.keep("coordinate_complete_result_before_outer_gate", outcome)
        return outcome
