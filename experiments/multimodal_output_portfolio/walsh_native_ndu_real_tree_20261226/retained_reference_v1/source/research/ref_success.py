"""Outer-only success admission of the completed fixed reference study."""
import math
ROLES={"input_admission":1,"retained_table":4,"profile_replay":8,
    "scalar_c0":160,"action_ce":168,"context_ce":12,"moment_ce":4,
    "coefficient_gate":80,"original_numeric_comparison":4,"paired_diagnostic":4}
NATIVE={"HELLO":1,"LINEARIZE":160,"QUIT":1}

def validate(process,result,counts,source_sha,binding):
    if (process["status"]!="PASSED" or process["error"] is not None
        or process["finalization_errors"] or not process["study_returned_passed"]
        or result["schema"]!="ndu.retained-reference.result.v1" or result["passed"] is not True
        or result["source_manifest_sha256"]!=source_sha
        or result["original_menu_unchanged"]!=binding["original_menu"]
        or result["reference_coefficients"]!=[3/32,1/32,3/16]):
        raise ValueError("Complete successful fixed-source study")
    scope=result["scope"]
    if (scope["new_native_LINEARIZE"]!=160 or scope["new_cubic"]!=160
        or scope["new_CE_reductions"]!=184 or scope["new_coefficient_map_calls"]!=0
        or scope["new_encoder_QVI_head_codec_target_eval"]!=0
        or scope["new_VJP_FD_compile"]!=0 or scope["new_owner_or_policy_selection"]!=0
        or scope["automatic_adoption"] is not False or scope["authority"]!="DENY_ALL"):
        raise ValueError("No broadened numerical/model/selection scope")
    if process["actual_counts"]!=counts or counts["logging_errors"] or counts["open_call_ids"]:
        raise ValueError("Final ledger/PROCESS identity")
    if set(counts["calls"])!={"retained_reference:"+x for x in ROLES}:
        raise ValueError("Exact role membership")
    for role,n in ROLES.items():
        key="retained_reference:"+role;r=counts["calls"][key]
        if (any(r[k]!=n for k in ("requested","attempted","returned"))
            or r["failed"] or r["refused_before_call"]
            or counts["retained_by_role"].get(key)!=n):
            raise ValueError("Complete paid return/retention count: "+role)
    if counts["native_requested"]!=NATIVE or counts["native_returned"]!=NATIVE:
        raise ValueError("Native new work matrix")
    t=counts["native_terminal"]
    if (t["exit_code"]!=0 or t["terminated_on_failure"] or t["failed"]
        or t["stdout_tail_hex"] or t["commands"]!=162 or t["contexts"]!=160):
        raise ValueError("Actual original native zero terminal")
    if result["complete_counts"]["expected"]!=ROLES or not result["complete_counts"]["passed"]:
        raise ValueError("Inner/outer fixed matrix")
    repro=result["original_reproduction"];pairs=result["paired_results"]
    if len(repro)!=4 or len(pairs)!=4 or len(result["cross_endpoint_diagnostics"])!=4:
        raise ValueError("Four complete paired tables")
    expected=binding["baseline"]["expected"]+binding["endpoints"]["expected"]
    all_words=True;max_error=0.
    for a,b,e in zip(repro,pairs,expected):
        if (a["identities"]!=b["identities"] or b["identities"]["owner"]!=e["owner"]
            or b["identities"]["tree"]!=e["tree"] or b["identities"]["objective"]!=e["objective"]
            or not a["within_prefrozen_numeric_tolerance"] or len(a["checks"])!=109
            or a["number_of_comparisons"]!=109 or len(b["node_rows"])!=21):
            raise ValueError("Original four-table identity/reproduction")
        for c in a["checks"]:
            if (not c["passed"] or c["absolute_tolerance"]!=2e-12
                or not math.isfinite(c["max_absolute_error"])
                or c["max_absolute_error"]>2e-12):
                raise ValueError("Original numeric reproduction tolerance")
            max_error=max(max_error,c["max_absolute_error"])
            all_words=all_words and c["all_word_equal"]
        for k in ("original_recursive_ndu","reference_recursive_ndu"):
            if not math.isfinite(b[k]):raise ValueError("Finite returned reference roots")
        if sum(len(n["scalar_rows"]) for n in b["node_rows"])!=20:
            raise ValueError("Twenty saved-law scalar pairs")
    return {"passed":True,"new_native_LINEARIZE":160,"new_cubic":160,
        "new_CE_reductions":184,"actual_named_calls":sum(ROLES.values()),
        "original_maximum_absolute_error":max_error,"original_all_words_equal":all_words,
        "whole_box_monotonicity_is_a_separate_report_not_a_success_alias":True,
        "original_selection_retained":True,"new_hard_generation":0,"automatic_adoption":False}
