"""Saved originals only; actual normal success and both ZIPs remain conjuncts."""
import json
import math
from pathlib import Path
from outer_support import record

def validate(root,protocol,source_files,source_sha,commit,input_pin):
    root=Path(root)
    def read(name):return json.loads((root/name).read_bytes())
    p,r=read("PROCESS.json"),read("RESULT.json")
    index=read("FINAL_CALL_INDEX.original.json");final=read("ACTUAL_COUNTS.json")["counts"]
    close=read("records/GROUP_CLOSE.json");back=read("TYPED_READBACK.original.json")
    if (p.get("status")!="PASSED" or p.get("science_returned_passed") is not True
        or p.get("complete_qualification_verified") is not True or p.get("error") is not None
        or p.get("finalization_errors")!=[] or read("SOURCE_AFTER.json")!={"files":source_files,"unchanged":True}):
        raise ValueError("Complete science/source/finalization success")
    if (r.get("schema")!="ndu.isolated-readout-native.complete.v1" or r.get("passed") is not True
        or r["source_manifest_sha256"]!=source_sha or r["published_commit"]!=commit
        or r["input_binding"]!=input_pin or r["recording_profile"]!="pure_research_group_commit_v4"
        or r["old_per_native_or_tick_durable_semantics_inherited"] is not False
        or r["old_baseline_forward_calls"]!=0 or r["new_compile_runs"]!=0
        or r["new_hard_score_or_target_calls"]!=0 or r["no_quality_or_training_adoption"] is not True
        or r["uncalibrated_tariff_remains_explicit"] is not True
        or r["work_wall_seconds"]>=protocol["resources"]["work_seconds"]):
        raise ValueError("Finite qualification scope and source/input identity")
    k=r["kernel"];s=k["scope"];m=k["complete_counts"]
    if (k["passed"] is not True or k["old_baseline_recomputed"] is not False
        or s["parameter_words"]!=829263 or len(s["parameter_names"])!=22
        or s["readout_words"]!=3144 or s["walsh_initial_words"]!=792
        or any(s[n] is not False for n in ("external_CE_gradient_qualified","cost_calibrated",
                                           "hard_codec_gradient_claimed","training_or_adoption"))
        or m["passed"] is not True or m["expected_totals"]!=protocol["expected_calls"]
        or m["native_commands"]!=protocol["native_commands"] or m["readout_work"]!=protocol["readout_work"]
        or m["native_callback_count"]!=807 or m["c0_callback_count"]!=200):
        raise ValueError("Fixed22-block matrix, native and work counts")
    for name in ("exact_reference","single_chain","root_cost"):
        if k[name]["passed"] is not True:raise ValueError("Original check failed: "+name)
    if k["exact_reference"]["comparisons"]!=280:raise ValueError("Exactly280 saved-word comparisons")
    fds=k["full_NDU_fd"]
    fixed=[(block,h) for block in ("readout_mix","readout_potentials") for h in (2.**-4,2.**-5)]
    if len(fds)!=4:raise ValueError("Exactly four single-block differences")
    if len(k["frozen_graph_checks"])!=8 or any(x["passed"] is not True for x in k["frozen_graph_checks"]):
        raise ValueError("Every perturbation must preserve all non-readout physical words")
    if (s["fresh_physical_trees"]!=9 or s["fresh_native_objectives"]!=9
        or s["cached_native_handles_used"] is not False or s["fixed_other_blocks"]!=20):
        raise ValueError("Fresh physical/native base and eight perturbations")
    for row,(block,h) in zip(fds,fixed):
        derivative=(row["plus"]-row["minus"])/(2*h)
        bound=2e-13+1e-4*max(abs(derivative),abs(row["analytic"]))
        error=abs(derivative-row["analytic"])
        resolved=abs(row["analytic"])>=100*bound and abs(derivative)>=100*bound
        if (row["block"]!=block or row["h"]!=h or row["passed"] is not True
            or row["central"]!=derivative or row["bound"]!=bound or row["absolute_error"]!=error
            or error>bound or row["signal_resolved"] is not True or not resolved
            or row["minimum_signal_ratio"]!=100
            or not all(math.isfinite(v) for v in (derivative,bound,error,row["analytic"]))):
            raise ValueError("Resolved isolated finite-difference scalar gate")
    wanted=protocol["recording_counts"];total=wanted["actual_named_calls"]
    if r["actual_counts"]!=final or p["actual_counts"]!=final or index["counts"]!=final:
        raise ValueError("Identical original final counters")
    if (any(final[n] for n in ("pending_return_ids","actual_returned_without_complete_capture_ids",
                               "logging_errors","open_call_ids"))
        or any(final[n]!=total for n in ("actual_returned_calls","recorded_return_calls","durable_return_calls"))
        or index["actual_returned_ids"]!=index["recorded_ids"]
        or index["actual_returned_ids"]!=index["durable_ids"] or len(index["calls"])!=total):
        raise ValueError("Actual/recorded/durable equality without unknown prefix")
    totals={}
    for key,row in final["calls"].items():
        role=key.split(":",1)[1];dest=totals.setdefault(role,{n:0 for n in row})
        for n,v in row.items():dest[n]+=v
        if final["recorded_by_role"].get(key)!=row["returned"] or final["retained_by_role"].get(key)!=row["returned"]:
            raise ValueError("Each returned role retained")
    if set(totals)!=set(protocol["expected_calls"]):raise ValueError("Exact actual role membership")
    for role,n in protocol["expected_calls"].items():
        row=totals[role]
        if any(row[key]!=n for key in ("requested","attempted","returned")) or row["failed"] or row["refused_before_call"]:
            raise ValueError("Every fixed call actually returned")
    fp=record(root/"records/RETURNS.frames");front=close["frontier"]
    if (close.get("schema")!="hepta.pure-group-close.v4" or close.get("status")!="ACKNOWLEDGED_COMPLETE"
        or close.get("storage_failed") is not False or close.get("error") is not None
        or close.get("file")!={"name":"RETURNS.frames",**fp}
        or front["closed"] is not True or front["poisoned"] or front["open_frame"] is not None
        or front["pending_complete_frames"] or front["completed_frames"]!=wanted["frames"]
        or front["durable_frames"]!=wanted["frames"]
        or any(close[n]!=wanted["captures"] for n in ("captures_recorded","captures_durable"))
        or any(close[n]!=wanted["events"] for n in ("events_recorded","events_durable"))
        or close["pending_content_records"] or close["pending_array_cache_entries"] or close["pending_capture_names"]
        or (root/"records/STORAGE_FAILURE.json").exists() or any((root/"records").glob(".*.pending"))):
        raise ValueError("Matching complete data and final metadata ACK")
    record(root/"records/GROUP_CLOSE.json")
    if (back.get("passed") is not True or back.get("error") is not None
        or back["captures_read"]!=wanted["captures"] or back["all_actual_call_returns_read"]!=total
        or back["new_model_or_qualification_calls"]!=0 or back["whole_journal_scans"]!=1
        or back["original_result_words_equal"] is not True
        or r["readback_file"]!=record(root/"TYPED_READBACK.original.json")
        or r["all_typed_captures_read"]!=wanted["captures"]
        or read("ENVIRONMENT_AFTER.json").get("all_before_files_unchanged") is not True):
        raise ValueError("All typed originals and final environment")
    return {"passed":True,"source_manifest_sha256":source_sha,"published_commit":commit,
        "RESULT":record(root/"RESULT.json"),"PROCESS":record(root/"PROCESS.json"),
        "GROUP_CLOSE":record(root/"records/GROUP_CLOSE.json"),"journal":fp,
        "actual_counts":wanted,"FDs":4,"maximum_FD_absolute_error":max(x["absolute_error"] for x in fds),
        "scope":"Two isolated readout directions on retainedN2 continuous leaf extension, fresh full native recursive NDU; no hard gain or tariff calibration.",
        "normal_complete_success_and_two_archives_separately_required":True}
