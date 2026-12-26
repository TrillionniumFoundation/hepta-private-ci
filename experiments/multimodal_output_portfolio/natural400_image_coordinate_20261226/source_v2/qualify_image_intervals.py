"""Fixed18-case pure integer qualification. Source-only until publication/admission.

Entry: run_fixed_cases(keep=durable_typed_callback, check=deadline, state=fresh_dict).
The caller must preserve the returned result and independent process/exit/archive.
"""
from qualification_support import Recorder, dyadic_prefixes, aggregates
from qualification_exp_cases import run_reference_cases, run_refusal_cases
from qualification_gate_cases import run_gate_cases
from qualification_failure_cases import run_failure_cases

EXPECTED = {
 "cases":18, "direct_exp_invocations":12, "direct_exp_returns":5,
 "gate_invocations":6, "gate_returns":4, "expected_error_cases":9,
 "reference_calls":5, "reference_returns":5,
 "dyadic_prefixes":138, "complete_math_answers_in_prefixes":136,
 "partial_math_prefixes":2, "aggregate_prefixes":6,
 "directed_divisions_attempted":9428, "directed_divisions_returned":9428,
 "series_stages_returned":4354,
 "nested_enclosures_requested":131, "nested_enclosures_returned":130,
 "all_enclosure_entries_derived":143, "all_enclosure_returns_derived":135,
 "keep_calls_before_summary":199, "keep_calls_after_final_assertion":201,
}

def run_fixed_cases(*, keep, check, state):
    if type(state) is not dict or state:
        raise ValueError("Fresh caller-owned state is required")
    if not callable(keep) or not callable(check):
        raise TypeError("Explicit bounded deadline and durable typed retention required")
    state.update({"schema":"natural400.image-interval.qualification-state.v1",
                  "keep_requested":0,"keep_returned":0,"passed":False})
    def saved(name,value):
        state["keep_requested"]+=1
        answer=keep(name,value)
        state["keep_returned"]+=1
        return answer
    saved("QUALIFICATION_FIXED_PLAN",{"expected":EXPECTED,
       "scope":"Exact integer/Fraction functions only; no bank/model/codec, no floating exp/log",
       "original_constant_v2_seven_cases_replayed":False,
       "outer_failure_never_authorizes_adoption":True})
    rec=Recorder(saved,check)
    state["case_calls"]=rec.calls
    state["retained_prefixes"]=rec.prefixes
    rows=[]
    rows.extend(run_reference_cases(rec))
    rows.extend(run_gate_cases(rec))
    rows.extend(run_refusal_cases(rec))
    rows.extend(run_failure_cases(rec))
    prefixes=tuple(v["value"] for v in rec.prefixes)
    dy,ag=dyadic_prefixes(prefixes),aggregates(prefixes)
    def count(kind,returned=None):
        return sum(v["kind"]==kind and (returned is None or v["returned"] is returned)
                   for v in rec.calls)
    actual={
      "cases":len(rows),
      "direct_exp_invocations":count("direct_exp"),"direct_exp_returns":count("direct_exp",True),
      "gate_invocations":count("gate"),"gate_returns":count("gate",True),
      "expected_error_cases":sum(not v["returned"] for v in rec.calls),
      "reference_calls":rec.reference_calls,"reference_returns":rec.reference_returns,
      "dyadic_prefixes":len(dy),
      "complete_math_answers_in_prefixes":sum(v["answer"] is not None for v in dy),
      "partial_math_prefixes":sum(v["answer"] is None for v in dy),
      "aggregate_prefixes":len(ag),
      "directed_divisions_attempted":sum(v["divisions_attempted"] for v in dy),
      "directed_divisions_returned":sum(v["divisions_returned"] for v in dy),
      "series_stages_returned":sum(len(v["stages"]) for v in dy),
      "nested_enclosures_requested":sum(v["requested"] for v in ag),
      "nested_enclosures_returned":sum(len(v["completed"]) for v in ag),
      "keep_calls_before_summary":state["keep_returned"],
    }
    actual["all_enclosure_entries_derived"]=actual["direct_exp_invocations"]+actual["nested_enclosures_requested"]
    actual["all_enclosure_returns_derived"]=actual["direct_exp_returns"]+actual["nested_enclosures_returned"]
    state["actual_counts"]=actual
    result={"schema":"natural400.image-interval.qualification-result.v1",
            "cases":rows,"actual":actual,"expected":EXPECTED,
            "expected_admission_errors":5,"expected_injected_callback_errors":4,
            "math_exp_calls":0,"math_log_calls":0,
            "model_calls":0,"bank_reads":0,"head_or_codec_calls":0,
            "adoption":False,
            "scope":"Runtime tests of frozen pure functions, not full natural runtime or real CE certification of a saved model",
            "reference64_calls_are_counted_but_not_all_Fraction_primitive_operations":True,
            "enclosure_entries_derived_from_direct_calls_and_retained_gate_requested_fields":True,
            "computed_math_prefix_does_not_imply_acknowledged_function_return":True}
    saved("QUALIFICATION_RESULT_BEFORE_ASSERT",result)
    checks={k:actual[k]==value for k,value in EXPECTED.items()
            if k!="keep_calls_after_final_assertion"}
    checks.update({"all18_case_assertions":len(rows)==18 and all(v["passed"] for v in rows),
                   "all_actual_keep_returns_before_final":state["keep_requested"]==state["keep_returned"]==200})
    saved("QUALIFICATION_FINAL_ASSERTION",{"checks":checks,"passed":all(checks.values())})
    if not all(checks.values()):
        raise AssertionError("Fixed pure qualification counts or case failed")
    if state["keep_requested"]!=EXPECTED["keep_calls_after_final_assertion"] or state["keep_returned"]!=201:
        raise AssertionError("Final qualification retention acknowledgement mismatch")
    state["passed"]=True
    return {**result, "passed":True,
            "final_keep_requested":state["keep_requested"],
            "final_keep_returned":state["keep_returned"]}
