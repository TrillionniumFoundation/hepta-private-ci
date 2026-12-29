"""Eight fixed pure scalar cases; no real payload or owner is constructed."""
from fractions import Fraction as Q
import all_nine_selector as api

HALF = Q(1, 2)
OWNERS = ("a"*64, "a"*64, "a"*64, "b"*64, "b"*64,
          "c"*64, "c"*64, "d"*64, "d"*64)

def _report(index, ce, ndu):
    if Q.from_float(float(ce)) != ce or Q.from_float(float(ndu)) != ndu:
        raise AssertionError("Fixed dyadic fixture")
    role = api.ROLES[index]
    mode = "historical-static-N8" if index == 0 else role
    return {"scope": "actual_hard", "arithmetic": "reported_binary64_values",
            "comparison_contract": api.CONTRACT,
            "deployment_contract": api.PROFILE + ":" + mode,
            "generator_identity": OWNERS[index],
            "payload_manifest": "synthetic-fixture-not-real-payload-" + str(index),
            "kernel_source_id": "synthetic-fixed-kernel",
            "role": role, "ce": (ce, ce), "ndu": (ndu, ndu),
            "CE_f64_hex": float(ce).hex(), "NDU_f64_hex": float(ndu).hex(),
            "actual_emission_rows": 168 if role == "dynamic" else 8,
            "batch_size": 8 if index == 0 else 2,
            "fixture_scope": "Synthetic scalar schema only; no actual hard generation"}

def _fixture(dynamic, trials):
    pairs = [(HALF, HALF), (HALF, HALF), dynamic]
    pairs.extend(pair for modes in trials for pair in modes)
    return tuple(_report(i, *values) for i, values in enumerate(pairs))

UNCHANGED = ((HALF, HALF), (HALF, HALF))

def qualify(retain, check):
    cases = []
    counts = {"requested": 0, "returned": 0, "expected_refusals": 0}
    def call(name, reports, checkpoint, *, expected=None, owners=OWNERS, refusal=None, extra=None):
        check()
        before = tuple(dict(r) for r in reports)
        retain("REQUEST", {"case": name, "reports": reports,
                           "owners": owners, "training_checkpoint": checkpoint})
        counts["requested"] += 1
        try:
            result = api.select_all_nine(reports, owners, checkpoint)
        except (ValueError, TypeError) as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}
            retain("EXCEPTION_BEFORE_ASSERT", {"case": name, "error": error,
                                             "counts": dict(counts)})
            if refusal is None or str(exc) != refusal:
                raise
            counts["expected_refusals"] += 1
            case = {"name": name, "expected_refusal": error}
        else:
            counts["returned"] += 1
            retain("RETURN_BEFORE_ASSERT", {"case": name, "result": result,
                                          "counts": dict(counts)})
            if refusal is not None:
                raise AssertionError("Expected refusal: " + name)
            if (result["selected_index"] != expected[0]
                    or result["old_submenu_selected_index"] != expected[1]
                    or result["unchanged_training_checkpoint"] != checkpoint
                    or result["ndu_delta_from_old_submenu"] < 0
                    or not result["exact_reported_F64_CE_feasible"]
                    or reports != before
                    or (extra is not None and not extra(result))):
                raise AssertionError(name)
            case = {"name": name, "selected_index": result["selected_index"],
                    "old_index": result["old_submenu_selected_index"], "passed": True}
        retain("CASE_COMPLETE", case)
        cases.append(case)
        return None if refusal is not None else result

    r1 = _fixture((Q(3,8), Q(3,8)), (
        ((Q(9,16), Q(9,16)), (Q(5,8), Q(9,16))),
        ((Q(3,4), Q(3,4)), (HALF, HALF)),
        ((HALF, HALF), (HALF, HALF))))
    call("P01_nonfinal_static_wins", r1, (4, OWNERS[4]), expected=(5,3),
         extra=lambda r: r["selected_owner"] != r["unchanged_training_checkpoint"][1]
                   and r["ndu_delta_from_old_submenu"] == Q(3,16))

    r2 = _fixture((HALF, HALF), (
        ((Q(5,8), Q(9,16)), (Q(3,4), Q(5,8))), UNCHANGED, UNCHANGED))
    call("P02_both_modes_same_candidate_eligible", r2, (4,OWNERS[4]), expected=(4,4),
         extra=lambda r: 3 in r["eligible_indices"] and 4 in r["eligible_indices"])

    r3 = _fixture((Q(1,4), Q(1,4)), (
        ((HALF, HALF), (Q(7,16), Q(7,8))),
        ((HALF, HALF), (Q(1,4), Q(1,4))),
        ((HALF, HALF), (Q(1,4), Q(1,4)))))
    call("P03_high_NDU_below_B_not_deployable", r3, (4,OWNERS[4]), expected=(0,0),
         extra=lambda r: r["mode_gate_accepted"][4]
                   and not r["historical_feasible"][4]
                   and 4 not in r["eligible_indices"])

    r4 = _fixture((HALF, HALF), (
        ((Q(5,8), Q(5,8)), (HALF, HALF)),
        ((Q(5,8), Q(5,8)), (HALF, HALF)), UNCHANGED))
    call("P04_exact_tie_uses_original_earlier_order", r4, (3,OWNERS[3]), expected=(3,3))

    r5 = _fixture((HALF, HALF), (UNCHANGED, UNCHANGED, UNCHANGED))
    call("P05_B_fallback_when_no_trial_passes", r5, (2,OWNERS[2]), expected=(0,0),
         extra=lambda r: r["eligible_indices"] == (0,1,2))

    wrong_owners = list(OWNERS)
    wrong_owners[4] = OWNERS[5]
    wrong_pair = tuple({**r, "generator_identity": wrong_owners[i]} for i,r in enumerate(r1))
    call("R01_pair_owner_mismatch", wrong_pair, (4,wrong_owners[4]),
         owners=tuple(wrong_owners),
         refusal="Each static/dynamic pair must share its entire generator")

    wrong_contract = tuple({**r, "comparison_contract": api.CONTRACT+":eval"} if i==5 else dict(r)
                           for i,r in enumerate(r1))
    call("R02_eval_contract_refused", wrong_contract, (4,OWNERS[4]),
         refusal="Fixed training contract/mode/owner required")
    call("R03_checkpoint_may_not_follow_new_deployment", r1, (5,OWNERS[5]),
         refusal="Do not replace or reinterpret the original training checkpoint")

    result = {"schema": "natural400.all-nine-selector.pure-qualification.v1",
              "cases": tuple(cases), "counts": dict(counts),
              "expected_counts": {"requested":8,"returned":5,"expected_refusals":3},
              "case_count":8, "model_calls":0, "bank_reads":0, "new_metric_evaluations":0,
              "scope":"Synthetic finite scalar reports, not observed joint-training results"}
    retain("MATRIX_RETURN_BEFORE_ASSERT", result)
    if counts != result["expected_counts"] or len(cases) != 8:
        raise AssertionError("Fixed pure selector matrix")
    return result
