"""Strict complete-result schema; any malformed or partial terminal preserves unknown work."""
from contract import KEY,EXPECTED,counts_valid

def validate_terminals(entry,worker,protocol_pin):
    errors=[]
    def check(ok,message):
        if not ok:errors.append(message)
    if type(entry) is not dict or type(worker) is not dict:
        return {"passed":False,"errors":["entry and worker terminals must both be mappings"],"unknown_partial_work":True}
    check(entry.get("schema")=="wsp.n2-fixed177.worker-entry.v1","entry schema")
    check(entry.get("scientific_key")==worker.get("scientific_key")==KEY,"both original keys")
    check(entry.get("protocol")==worker.get("protocol")==protocol_pin,"both complete protocol pins")
    check(entry.get("status")=="WORKER_RETURNED" and entry.get("worker_invoked") is True
          and entry.get("scientific_completed") is True,"successful entry")
    check(worker.get("schema")=="wsp.n2-existing-stored.fixed177.partial-completion.v3","worker schema")
    check(worker.get("status")=="COMPLETE_N2_FIXED177_PRESERVED_PREFIX_PLUS_SUFFIX_DIAGNOSTIC"
          and worker.get("scientific_completed") is True and worker.get("finalization_complete") is True,"complete worker terminal")
    check(type(worker.get("completed_worlds")) is int and worker["completed_worlds"]==177,"all177 completed")
    check(type(worker.get("completed_cases")) is list and len(worker["completed_cases"])==177
          and all(type(x) is str for x in worker["completed_cases"]) and len(set(worker["completed_cases"]))==177,"complete unique case list")
    for name in ("errors","denied_events"):check(type(worker.get(name)) is list and worker[name]==[],"empty "+name)
    check(type(worker.get("partial_streams")) is dict and worker["partial_streams"]=={},"no partial stream")
    counts=worker.get("counts")
    try:counts_valid(counts)
    except BaseException as e:errors.append("count schema: "+repr(e))
    try:counts_valid(entry.get("worker_counts"))
    except BaseException as e:errors.append("entry count schema: "+repr(e))
    check(type(entry.get("worker_counts")) is dict and entry["worker_counts"]==counts,"entry/worker count equality")
    check(worker.get("new_deployment_admission") is False and worker.get("N2_exact_fullsafe_failure_retained") is True,
          "diagnostic completion preserves original rejection")
    check(worker.get("all_cases_already_exposed") is True and worker.get("Fresh6_read") is False,"exposure scope")
    check(worker.get("evaluation_law_claimed_candidate_own") is False and worker.get("automatic_retry") is False,"fixed law and no retry")
    bridge=worker.get("actual_full_safe_and_numeric_bridge")
    check(type(bridge) is dict and bridge.get("complete") is True and type(bridge.get("groups")) is int
          and bridge["groups"]==48139 and type(bridge.get("states")) is int and bridge["states"]==76984 and bridge.get("required_allowed_filter_retained") is True,"complete actual policy bridge")
    check(worker.get("old_v2_scientific_completed") is False and worker.get("old_v2_unknown_partial_unchanged") is True
          and worker.get("cached_v2_post_profile_available") is False and worker.get("new_run_before_after_profile_required") is True,"preserved old lifecycle gap")
    verify=worker.get("cache_byte_verification")
    check(type(verify) is dict and type(verify.get("verified_files_before")) is int and verify["verified_files_before"]==2489
          and type(verify.get("verified_files_after")) is int and verify["verified_files_after"]==2489,"complete cached bytes before and after")
    return {"passed":not errors,"errors":errors,"unknown_partial_work":bool(errors)}
