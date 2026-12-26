"""Seven fixed pure fixtures before original-C restoration or any bank/model."""
import sys
from constant_image_proposal import evaluate_code, select_completed
from qualify_constant_image_proposal import qualify
from nhp_enum_work import EnumerationWork
from nobj_support import Meter

PHASE = "constant_code_qualification"
EXPECTED_CALLS = {
    "pure_qualification": {"requested": 1, "attempted": 1, "returned": 1, "failed": 0, "refused_before_call": 0},
    "qualification_score": {"requested": 520, "attempted": 520, "returned": 517, "failed": 3, "refused_before_call": 0},
    "qualification_select": {"requested": 3, "attempted": 3, "returned": 2, "failed": 1, "refused_before_call": 0}}
EXPECTED_ARITHMETIC = {"qualification_constant_exp_attempted": 4136,
    "qualification_constant_exp_returned": 4136, "qualification_constant_fsum_attempted": 517,
    "qualification_constant_fsum_returned": 517}
CASE_NAMES = ("P01_full3072_SSE_masks_endpoints_and_min_switch",
    "P02_global_constant_subclass_can_lose_to_incumbent",
    "P03_equal_adjacent_minima_choose_lower_code", "R01_no_seven_row_substitute",
    "R02_bool_is_not_integer_code", "R03_noninteger_full_SSE", "R04_no_partial_candidate_table")

def run(meter):
    if type(meter) is not Meter or meter.calls or meter.ops or meter.bank_events:
        raise ValueError("Fresh exact Meter before any actual C recovery or model")
    meter.phase = PHASE
    measured_before = dict(meter.measured)
    work = EnumerationWork(meter, arithmetic_prefix="qualification_constant")
    sequence = 0
    def actual_score(rows, code):
        return evaluate_code(rows, code, exp=work.exp, fsum=work.fsum)
    def score_call(rows, code):
        nonlocal sequence
        sequence += 1
        meter.case = "pure_score_%03d" % sequence
        work.current = {"qualification_score_request": sequence, "code": code}
        return meter.call("qualification_score", actual_score, rows, code)
    def select_call(table):
        meter.case = "pure_complete_table_selection"
        return meter.call("qualification_select", select_completed, table)
    def retain(label, value):
        meter.keep("pure_" + label, value)
    def actual():
        return qualify(score_call=score_call, select_call=select_call,
                       retain=retain, check=meter.store.gate)
    primary = traceback = returned = None
    try:
        meter.case = "seven_pure_fixtures"
        returned = meter.call("pure_qualification", actual)
    except BaseException as error:
        primary, traceback = error, sys.exc_info()[2]
    finally:
        try: meter.keep("pure_primitive_return_prefix", work.record())
        except BaseException as error:
            if primary is None: primary, traceback = error, sys.exc_info()[2]
            else:
                try: print("Pure fixture prefix retention failed: " + repr(error), file=sys.stderr, flush=True)
                except BaseException: pass
    if primary is not None: raise primary.with_traceback(traceback)
    calls = {key[len(PHASE)+1:]: dict(value) for key, value in meter.calls.items()
             if key.startswith(PHASE + ":")}
    retained = {key[len(PHASE)+1:]: value for key, value in meter.retained_by_role.items()
                if key.startswith(PHASE + ":")}
    prefix = work.record()
    checks = {"original_seven_returned": returned["status"] == "passed"
        and tuple(row["name"] for row in returned["cases"]) == CASE_NAMES
        and all(row["passed"] is True for row in returned["cases"]),
        "actual_calls_and_four_expected_failures": calls == EXPECTED_CALLS,
        "all_successful_returns_retained": retained == {k:v["returned"] for k,v in EXPECTED_CALLS.items()},
        "actual_primitive_counts": meter.ops == EXPECTED_ARITHMETIC,
        "actual_exp_return_prefix": len(prefix["exp_return_prefix"]) == 4136,
        "actual_fsum_return_prefix": len(prefix["fsum_return_prefix"]) == 517,
        "no_atanh_in_pure_fixtures": prefix["atanh_return_prefix"] == (),
        "all_primitives_retained_before_validation": prefix["all_primitive_return_captures_acknowledged"]
            and len(prefix["primitive_return_captures"]) == 4653,
        "no_new_bank_or_model": meter.bank_events == [] and meter.measured == measured_before,
        "no_logging_errors_or_open_calls": not meter.logging_errors and not meter.stack}
    result = {"schema": "natural400.constant-code.pure-phase.v1", "passed": all(checks.values()),
        "checks": checks, "original_matrix_result": returned, "actual_calls": calls,
        "arithmetic": dict(meter.ops), "expected_cases": 7, "actual_score_returns": 517,
        "actual_exp_returns": 4136, "actual_fsum_returns": 517, "actual_expected_refusals": 4,
        "new_bank_reads": 0, "new_models": 0, "new_codecs": 0, "new_C_recovery": 0,
        "qualification_is_not_actual_bank_evidence": True}
    meter.keep("pure_actual_counts_before_assert", result)
    if not result["passed"]:
        raise AssertionError("Complete fixed pure phase failed; no C recovery or actual pilot")
    return result
