"""Independent outer checks of the finite completed endpoint menu."""
import json
import math
import struct
from finite_step_checks import compare_saved_returns

EXPECTED_PURE={"groups":16,"predicate_requests":20,"predicate_attempts":20,
               "predicate_returns":12,"expected_refusals":8}
STEPS=(2.**-7,2.**-8,2.**-9)

def _word(x):
    if type(x) not in (int,float) or not math.isfinite(x):raise ValueError("Finite saved root")
    return struct.pack(">d",float(x)).hex()

def validate(process,result,counts,source_sha):
    if (process.get("status")!="PASSED" or process.get("error") is not None
        or process.get("finalization_errors")!=[] or process.get("study_returned_passed") is not True):
        raise ValueError("Complete actual child success")
    if (result.get("schema")!="ndu.walsh-native-endpoint.result.v1" or result.get("passed") is not True
        or result["source_manifest_sha256"]!=source_sha or tuple(result["steps"])!=STEPS
        or result["saved_return_margin"]!=2.**-24):
        raise ValueError("Frozen endpoint result identity")
    pure=result["pure_scalar16"]
    if (pure["passed"] is not True or pure["actual"]!=EXPECTED_PURE
        or pure["expected"]!=EXPECTED_PURE or len(pure["groups"])!=16
        or any(r["passed"] is not True for r in pure["groups"])):
        raise ValueError("All sixteen actual pure groups before model input")
    scope=result["scope"]
    if (scope["parameter_words"]!=826119 or scope["parameter_blocks"]!=20
        or scope["new_dynamic_trees"]!=3 or scope["new_VJP"]!=0
        or scope["new_hard_codec_or_target_or_eval_calls"]!=0
        or scope["new_compile_runs"]!=0 or scope["training_updates_committed"]!=0
        or scope["production_adopted"] is not False or scope["authority"]!="DENY_ALL"):
        raise ValueError("Research-only fixed work scope")
    menu=result["menu"];rows=menu["all_three_paid_reports"]
    if len(rows)!=3 or tuple(r["step"] for r in rows)!=STEPS:
        raise ValueError("All three endpoints must complete")
    baseline=result["baseline"]
    best=0;value=baseline["recursive_ndu"];owner=baseline["owner"]
    for i,row in enumerate(rows,1):
        if not row["complete_finite_return"] or not row["fee_check_passed"]:
            raise ValueError("Incomplete endpoint")
        wanted=compare_saved_returns(_word(baseline["recursive_ndu"]),
                                    _word(row["recursive_ndu"]),_word(2.**-24))
        if json.dumps(wanted,sort_keys=True)!=json.dumps(row["saved_return_comparison"],sort_keys=True):
            raise ValueError("Independent exact completed-word comparison")
        eligible=wanted["strict_saved_return_improvement"]
        if row["eligible_research_checkpoint"] is not eligible:
            raise ValueError("Endpoint eligibility differs")
        if eligible and row["recursive_ndu"]>value:
            best=i;value=row["recursive_ndu"];owner=row["owner"]
        if row["actual_hard_CE_eligible"] or row["production_adopted"]:
            raise ValueError("No hard deployment claim")
    if (menu["selected_index"]!=best or _word(menu["selected_recursive_ndu"])!=_word(value)
        or menu["selected_owner"]!=owner or menu["automatic_adoption"] is not False):
        raise ValueError("Exact finite-menu selection differs")
    c=result["complete_counts"]
    if (c["passed"] is not True or c["total_expected"]!=1335 or c["total_returned"]!=1335
        or c["native_commands"]!={"HELLO":1,"LINEARIZE":60,"QUIT":1}):
        raise ValueError("Fixed new work matrix")
    if counts["open_call_ids"] or counts["logging_errors"]:raise ValueError("Closed actual ledger")
    total=0
    for name,row in counts["calls"].items():
        if (row["requested"]!=row["attempted"] or row["attempted"]!=row["returned"]
            or row["failed"] or row["refused_before_call"]
            or counts["retained_by_role"].get(name,0)!=row["returned"]):
            raise ValueError("Every outer operation must complete and retain: "+name)
        total+=row["returned"]
    if total!=1335 or len(counts["calls"])!=26:raise ValueError("Actual named-call count")
    return {"passed":True,"new_dynamic_trees":3,"new_VJP":0,
       "new_native_commands":62,"pure_groups":16,"pure_predicate_returns":12,
       "pure_expected_refusals":8,"actual_named_calls":total,"selected_index":best,
       "research_saved_return_improvement":best!=0,"actual_hard_quality_claimed":False,
       "production_adopted":False}
