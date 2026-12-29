"""Stdlib-only interpretation of complete child output; no numerical module imports."""
import json
import math
from pathlib import Path
from outer_support import record

def validate(root,protocol,source_files,source_sha,commit,input_pin):
    root=Path(root)
    process=json.loads((root/"PROCESS.json").read_bytes())
    result=json.loads((root/"RESULT.json").read_bytes())
    source_after=json.loads((root/"SOURCE_AFTER.json").read_bytes())
    if (process.get("status")!="PASSED" or process.get("science_returned_passed") is not True
        or process.get("error") is not None or process.get("finalization_errors")!=[]
        or source_after!={"files":source_files,"unchanged":True}):
        raise ValueError("Complete original science/source/finalization gate")
    if (result.get("schema")!="hepta.initial-law.fulltree-linear-qualification.v2"
        or result.get("passed") is not True or result.get("source_manifest_sha256")!=source_sha
        or result.get("published_commit")!=commit or result.get("input_binding")!=input_pin
        or result.get("parameter_words")!=2056135 or result.get("parameter_blocks")!=22
        or result.get("dynamic_complete_trees")!=9 or result.get("static_complete_trees")!=1
        or result.get("complete_tree_VJPs")!=2 or result.get("finite_difference_comparisons")!=4
        or result.get("FD_names")!=protocol["FD_names"]
        or result.get("actual_call_totals")!=protocol["expected_actual_call_totals"]
        or len(result.get("readbacks",[]))!=16
        or result.get("negative_exact_input_type_guards")!=2
        or result.get("uncalibrated_tariff_rejections")!=4
        or result.get("new_C0_or_hard_score_calls")!=0
        or result.get("new_bank_or_private_target_reads")!=0
        or result.get("new_foundation_or_codec_calls")!=0
        or result.get("training_updates")!=0
        or result.get("no_new_tariff_or_NDU_quality_admission") is not True):
        raise ValueError("Exact fixed matrix, counts and limited claim")
    rows=result.get("fd_rows")
    if type(rows) is not list or [r.get("case") for r in rows]!=protocol["FD_names"]:
        raise ValueError("Complete ordered finite-direction originals")
    for row,case in zip(rows,protocol["FD_cases"]):
        ad=row["analytic"];h=row["h"];plus=row["plus"]["value"];minus=row["minus"]["value"]
        observed=(plus-minus)/(2*h);absolute=abs(observed-ad)
        tolerance=protocol["atol"]+protocol["rtol"]*max(abs(observed),abs(ad))
        if (h!=case["h"] or row.get("direction")!=case["direction"] or not all(math.isfinite(v) for v in (ad,plus,minus,observed))
            or row.get("passed") is not True or row["central_difference"]!=observed
            or row["absolute_error"]!=absolute or row["tolerance"]!=tolerance
            or absolute>tolerance):
            raise ValueError("Saved scalar finite-direction gate")
    counts=result["actual_counts"]
    if counts["logging_errors"] or counts["open_call_ids"]:
        raise ValueError("Actual ledger did not close")
    env_after=json.loads((root/"ENVIRONMENT_AFTER.json").read_bytes())
    if env_after.get("all_bound_to_original_or_explicit_three") is not True:
        raise ValueError("Actual final environment identity")
    return {"passed":True,"scope":"Recorded fixed continuous linear fulltree; no new forward/gradient",
            "source_manifest_sha256":source_sha,"published_commit":commit,
            "RESULT":record(root/"RESULT.json"),"PROCESS":record(root/"PROCESS.json"),
            "actual_call_totals":result["actual_call_totals"],"FD_rows_verified":len(rows),
            "max_absolute_FD_error":max(r["absolute_error"] for r in rows),
            "max_scaled_FD_error":max(r["scaled_error"] for r in rows),
            "linear_only_not_NDU_CE_tariff_or_quality":True}
