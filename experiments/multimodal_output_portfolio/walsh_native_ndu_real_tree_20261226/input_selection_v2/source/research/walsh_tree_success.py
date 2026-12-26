"""Strict complete-return success; negative outcomes are never converted to passes."""
def validate(process,result,counts,source_sha):
    if (process.get("status")!="PASSED" or process.get("error") is not None
        or process.get("finalization_errors")!=[] or process.get("study_returned_passed") is not True):
        raise ValueError("Actual complete scientific process required")
    if (result.get("schema")!="ndu.walsh-native-real-tree.result.v1"
        or result.get("passed") is not True
        or result["scope"]["source_manifest_sha256"]!=source_sha
        or result["scope"]["parameter_words"]!=826119
        or len(result["scope"]["parameter_blocks"])!=20
        or result["scope"]["initial_parameter_words"]!=792):
        raise ValueError("Complete declared Walsh/NDU result")
    for key in ("exact_reference","single_chain","root_cost","complete_counts"):
        if result[key].get("passed") is not True:raise ValueError("Required result gate: "+key)
    if result["exact_reference"]["comparisons"]!=280:
        raise ValueError("New saved-value native law/VJP references")
    fd=result["full_NDU_fd"]
    if len(fd)!=2 or [x["h"] for x in fd]!=[2.**-13,2.**-14] or not all(x["passed"] for x in fd):
        raise ValueError("Two unchanged central-step gates")
    c=result["complete_counts"]
    if c["native_commands"]!={"HELLO":1,"LINEARIZE":100,"VJP":20,"QUIT":1}:
        raise ValueError("Exactly one native worker and the fixed new commands")
    if counts["open_call_ids"] or counts["logging_errors"]:
        raise ValueError("Complete call ledger")
    total=0
    for key,row in counts["calls"].items():
        if (row["requested"]!=row["attempted"] or row["attempted"]!=row["returned"]
            or row["failed"] or row["refused_before_call"]
            or counts["retained_by_role"].get(key,0)!=row["returned"]):
            raise ValueError("Every attempted operation must return and be retained: "+key)
        total+=row["returned"]
    if total!=2267 or total!=c["all_actual_named_calls"] or c["expected_total_actual_named_calls"]!=2267:
        raise ValueError("Function count is the sum of actual roles, not the serial identifier")
    return {"passed":True,"new_dynamic21node_trees":5,"whole_NDU_pullbacks":1,
            "parameter_words":826119,"actual_named_calls":total,
            "new_native_commands":122,"new_native_saved_word_comparisons":280,
            "old_tests_or_operator_qualification_replayed":0,
            "hard_quality_or_calibrated_tariff_claimed":False}
