"""Complete current-window prefix and typed readback; no codec or selector rerun."""
from hashlib import sha256
from fresh_io import parse,stable,checked,relative
from range_resumable import BLOCK,MAX_DISTINCT_BLOCKS,MAX_NEW_GETS,MAX_ATTEMPTS_PER_BLOCK,MAX_RECONNECTS,SOCKET_SECONDS,RETRY_DELAYS
from range_cohort_inputs import need
def desc(raw):return {"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
def validate(root,io,ordinal):
    child=parse(stable(root/"CHILD_RESULT.json",1024*1024))
    window=root/"window"
    from range_dns_cases import readback as dns_readback
    pure=dns_readback(window,ordinal)
    need(child["passed"] is True and child["error"] is None and child["complete_window_returned"] is True
         and child["new_pure_calls"]==(3 if ordinal==1 else 0)
         and child["pure_classification"]==pure["actual"],"Actual successful single-window child and pure-case boundary")
    result=parse(stable(window/"RESULT.json",8*1024*1024))
    process=parse(stable(window/"PROCESS.json",16*1024*1024))
    index=parse(stable(window/"OUTPUT_INDEX.json",16*1024*1024))
    prefix=parse(stable(window/"ACTUAL_PREFIX.json",8*1024*1024))
    gate=parse(stable(window/"SAVED_ADMISSION_GATE.json",4*1024*1024))
    need(result["schema"]=="natural400.remaining-range-window-result.v3" and result["complete"] is True
         and result["fixed_selection_index"]==ordinal and type(ordinal) is int and 1<=ordinal<=15
         and result["actual_media_windows_extracted"]==1 and result["retained_original_windows"]==16
         and result["new_window_selector_calls"]==0 and result["new_encoder_calls"]==0
         and result["model_or_training_calls"]==0 and result["whole_source_MD5_unverified"] is True
         and result["reselection"] is False,"One unchanged original remaining window")
    need(prefix["error"] is None and prefix["extract_returned"] is True
         and process["status"]=="PASSED" and process["error"] is None and process["pending"] is None
         and process["finalization_errors"]==[] and index["finalization_errors"]==[],
         "Complete returned result and preservation")
    for obj in (result,prefix):
        need(obj["container_opens_attempted"]==obj["container_opens_returned"]==2
             and obj["codec_decode_attempted"]==obj["codec_decode_returned"]==8,"Two containers and eight codec returns")
    recovery=parse(stable(window/"PRIOR_FAILED_WINDOW_ADMISSION.json",1024*1024))
    need(recovery==result["prior_failed_window_admission"]
         and recovery["schema"]=="natural400.remaining-range-recovery-admission.v2"
         and recovery["fixed_selection_index"]==ordinal,"Actual preserved prior-failure admission")
    seed_segments={str(v["index"]):v for v in recovery["segments"]}
    need(len(seed_segments)==len(recovery["segments"]),"One imported seed segment per block")
    if ordinal in (1,2):
        need(recovery["old_normal_and_child_remain_FAILED"] is True
             and recovery["all_original_archive_members_SHA_CRC_EOF_and_current_files"] is True
             and recovery["seed_identity"]["fixed_selection_index"]==ordinal
             and recovery["imported_complete_bytes"]==sum(v["bytes"] for v in seed_segments.values() if v["complete"])
             and recovery["imported_partial_bytes"]==sum(v["bytes"] for v in seed_segments.values() if not v["complete"]),
             "Exact failed originals and separately counted imported bytes")
    else:
        need(recovery["old_window_was_never_started"] is True and recovery["seed_identity"] is None
             and not seed_segments and recovery["imported_complete_bytes"]==recovery["imported_partial_bytes"]==0,
             "No invented history for unstarted indices")
    cache=prefix["cache"];source=cache["source"]
    need(cache==result["cache"] and source==prefix["source"]==result["source"]
         and source["selection_index"]==ordinal and source["episode_id"]==result["episode_id"]
         and cache["seed_identity"]==recovery["seed_identity"],"Same fixed source; only its own verified failed prefixes")
    need(cache["transport_revision"]=="bounded_resume_v4_dns" and cache["failed"] is None
         and cache["redirects"]==0 and cache["full_media_MD5_verified"] is False
         and cache["complete_media_SHA256_known"] is False,"Fragment-only transport scope")
    need(cache["limits"]=={"distinct_blocks":MAX_DISTINCT_BLOCKS,"new_GETs":MAX_NEW_GETS,
         "attempts_per_block":MAX_ATTEMPTS_PER_BLOCK,"reconnects":MAX_RECONNECTS,"socket_seconds":SOCKET_SECONDS,"retry_delays_seconds":list(RETRY_DELAYS)},
         "Explicit bounded recovery transport")
    attempts=cache["GET_attempts"];blocks=cache["complete_blocks"];parts=cache["block_parts"]
    need(0<=len(attempts)<=MAX_NEW_GETS and 1<=len(blocks)<=MAX_DISTINCT_BLOCKS
         and cache["imported_complete_bytes"]==recovery["imported_complete_bytes"]
         and cache["imported_partial_bytes"]==recovery["imported_partial_bytes"]
         and 0<=cache["retries"]<=MAX_RECONNECTS and cache["retry_decisions_retained"]==cache["retries"],
         "Actual imported counts and bounded new requests")
    need(cache["io_reads_attempted"]==cache["io_reads_computed"]==cache["io_reads_retained"]
         and cache["io_seeks_attempted"]==cache["io_seeks_retained"],
         "Every returned virtual IO result retained")
    seen=set();events={}
    for record in index["members"]:
        need(record["name"] not in seen,"Unique retained file")
        seen.add(record["name"])
        raw=checked(window,record,16*1024*1024)
        if record["name"].startswith("records/") and record["name"].endswith(".json"):
            events[record["name"]]=parse(raw)
    need(index["process"]==desc(stable(window/"PROCESS.json",16*1024*1024)),"Complete PROCESS identity")
    terminals=[v for k,v in sorted(events.items()) if k.endswith("_range_terminal.json")]
    decisions=[v for k,v in sorted(events.items()) if k.endswith("_range_resume_decision.json")]
    intents=[v for k,v in sorted(events.items()) if k.endswith("_range_intent.json")]
    headers=[v for k,v in sorted(events.items()) if k.endswith("_range_headers_return.json")]
    need(intents==attempts and len(terminals)==len(attempts)
         and len(decisions)==cache["retry_decisions_retained"],"Every request and actual terminal retained")
    per_block={};returned_parts={};normal=exception=read_errors=0;header_values=[]
    for call,(request,terminal) in enumerate(zip(attempts,terminals),1):
        need(terminal["request"]==request and request["call"]==call,
             "Ordered actual request/terminal identity")
        number=request["block"];key=str(number)
        per_block[key]=per_block.get(key,0)+1
        need(request["block_attempt"]==per_block[key] and request["block_attempt"]<=MAX_ATTEMPTS_PER_BLOCK
             and request["is_reconnect"] is (request["block_attempt"]>1)
             and request["socket_timeout_seconds"]==SOCKET_SECONDS
             and request["url"]==source["url"] and request["method"]=="GET"
             and request["source_total_bytes"]==source["bytes"] and request["redirects_allowed"] is False,
             "Single exact bounded representation")
        begin=number*BLOCK;end=min(source["bytes"],begin+BLOCK)-1
        need(begin<=request["start"]<=end and request["end_inclusive"]==end
             and request["already_retained_leading_bytes"]==request["start"]-begin
             and request["expected_bytes"]==end-request["start"]+1
             and request["headers"]=={"Range":f"bytes={request['start']}-{end}",
                 "If-Match":source["etag"],"Accept-Encoding":"identity",
                 "User-Agent":"hepta-frozen-range-window/2"},"Actual absolute offset and byte identity")
        header=terminal["original_headers_return"]
        need(terminal["headers_returned"] is (header is not None)
             and terminal["local_retention_or_close_failure"] is False,"Complete actual terminal, no local failure")
        if header is not None:
            header_values.append(header);h=header["headers"]
            need(header["request"]==request and header["status"]==206 and header["final_url"]==source["url"]
                 and h["Content-Range"]==[f"bytes {request['start']}-{end}/{source['bytes']}"]
                 and h["Content-Length"]==[str(request["expected_bytes"])]
                 and h["ETag"]==[source["etag"]] and h["Content-Type"]==["video/mp4"]
                 and h["Content-Encoding"] in ([],["identity"]) and not h["Transfer-Encoding"] and not h["Location"],
                 "Every returned header kept and admitted")
        rec=terminal["retained_prefix"];returned_parts[request["call"]]=rec
        count=0
        if rec is not None:
            raw=stable(relative(window,rec["name"]),BLOCK+1)
            need(desc(raw)=={k:rec[k] for k in ("bytes","sha256")}
                 and rec["start"]==request["start"] and rec["end_inclusive"]==rec["start"]+len(raw)-1
                 and rec["request_call"]==request["call"] and rec["imported"] is False,
                 "Durable response-prefix descriptor")
            count=len(raw)
        need(count==terminal["normal_returned_body_bytes_written"]+terminal["exception_partial_bytes_written"]
             and terminal["normal_returned_body_bytes_written"]==terminal["observed_body_bytes"]
             and terminal["exception_partial_bytes_written"]==terminal["exception_partial_bytes_observed"],
             "Observed bytes retained before continuation")
        normal+=terminal["normal_returned_body_bytes_written"];exception+=terminal["exception_partial_bytes_written"]
        if terminal["error"] is None:
            need(terminal["complete_HTTP_EOF_observed"] is True
                 and terminal["eligible_for_bounded_resume"] is False and count==request["expected_bytes"],
                 "Complete suffix requires actual EOF")
        else:
            need(terminal["eligible_for_bounded_resume"] is True and count<request["expected_bytes"]
                 and terminal["error_origin"] in ("open","body","short_eof"),
                 "Only retained transient prefixes can precede successful completion")
            read_errors+=1
            matching=[v for v in decisions if v["after_call"]==request["call"]]
            need(len(matching)==1 and matching[0]["block"]==number
                 and matching[0]["next_absolute_offset"]==request["start"]+count
                 and matching[0]["remaining_bytes"]==request["expected_bytes"]-count,
                 "Next request starts strictly after the actual durable prefix")
    backoff_intents=[v for k,v in sorted(events.items()) if k.endswith("_range_backoff_intent.json")]
    backoff_returns=[v for k,v in sorted(events.items()) if k.endswith("_range_backoff_return.json")]
    need(backoff_intents==cache["backoff_attempts"] and backoff_returns==cache["backoff_returns"]
         and len(backoff_returns)==cache["backoff_returns_retained"]==cache["retries"]
         and len(backoff_intents)==len(backoff_returns),"Every actual reconnect wait returned and retained")
    for intent,returned,decision in zip(backoff_intents,backoff_returns,decisions):
        call=intent["after_call"];next_request=attempts[call]
        need(set(intent)=={"after_call","block","next_block_attempt","requested_seconds"}
             and set(returned)==set(intent)|{"elapsed_seconds"}
             and {k:returned[k] for k in intent}==intent
             and type(returned["elapsed_seconds"]) in (int,float) and returned["elapsed_seconds"]>=0
             and intent["after_call"]==decision["after_call"]
             and next_request["block"]==intent["block"]==decision["block"]
             and next_request["block_attempt"]==intent["next_block_attempt"]
             and intent["requested_seconds"]==RETRY_DELAYS[next_request["block_attempt"]-2],
             "Fixed retained wait, then the same admitted continuation request")
    need(headers==header_values and per_block==cache["block_attempt_counts"]
         and sum(1 for v in attempts if v["is_reconnect"])==cache["retries"]
         and read_errors==len(cache["attempt_failures"])==cache["retries"],
         "Actual failure/reconnect/header counters")
    need(normal==cache["body_bytes_written"]==cache["body_bytes_observed"]
         and exception==cache["exception_partial_bytes_written"]==cache["exception_partial_bytes_observed"]
         and normal+exception==cache["new_network_bytes_retained"],"Separate normal and exception byte accounting")
    need(set(parts)==set(str(v) for v in cache["distinct_blocks"])
         and sorted(int(k) for k in parts)==cache["distinct_blocks"],"Exact canonical block-index inventory")
    actual_complete=0;imported_complete=0;imported_partial=0;calls_seen=set();seeds_seen=set()
    for block in blocks:
        number=block["start"]//BLOCK;key=str(number);cursor=block["start"];pieces=[]
        need(block["start"]==number*BLOCK and block["end_inclusive"]==min(source["bytes"],cursor+BLOCK)-1
             and block["etag"]==source["etag"] and block["url"]==source["url"]
             and block["source_total_bytes"]==source["bytes"],"Complete block representation")
        for part in parts[key]:
            raw=stable(relative(window,part["name"]),BLOCK+1)
            need(desc(raw)=={k:part[k] for k in ("bytes","sha256")}
                 and part["start"]==cursor and part["end_inclusive"]==cursor+len(raw)-1,"No prefix gap or overlap")
            cursor+=len(raw);pieces.append(raw)
            if part["imported"] is True:
                need(key in seed_segments and key not in seeds_seen and part["request_call"] is None,
                     "Only the admitted original seed, once")
                seed=seed_segments[key]
                need(desc(raw)=={k:seed[k] for k in ("bytes","sha256")}
                     and part["name"]=="ranges/imported_%08d.%s"%(number,"bin" if seed["complete"] else "prefix")
                     and part["start"]==number*BLOCK,"Exact imported path, prefix and original byte identity")
                if seed["complete"]:imported_complete+=len(raw)
                else:imported_partial+=len(raw)
                seeds_seen.add(key)
            else:
                need(part["imported"] is False and returned_parts.get(part["request_call"])==part
                     and part["request_call"] not in calls_seen,"Only new actual parts, consumed once")
                calls_seen.add(part["request_call"])
        body=stable(relative(window,block["name"]),BLOCK)
        need(body==b"".join(pieces) and desc(body)=={k:block[k] for k in ("bytes","sha256")}
             and cursor==block["end_inclusive"]+1,"Complete assembled bytes independently read back")
        actual_complete+=len(body)
    need(len(blocks)==len(parts) and seeds_seen==set(seed_segments)
         and imported_complete==recovery["imported_complete_bytes"]
         and imported_partial==recovery["imported_partial_bytes"]
         and actual_complete==cache["committed_bytes"]<=64*BLOCK
         and actual_complete==imported_complete+imported_partial+normal+exception,
         "Complete imported/new byte conservation")
    need(calls_seen=={call for call,part in returned_parts.items() if part is not None},
         "No omitted returned response part")
    for kind in ("public_observations","private_targets"):
        value=parse(checked(window,result[kind],8*1024*1024))
        if kind=="public_observations":
            need(value["schema"]=="natural400.single-ranged-observation.v3" and len(value["inputs"])==4
                 and value["annotations_or_target_paths_in_manifest"] is False
                 and value["preparation_identity"]==result["producer_identity"],"Four observed-only unchanged-codec payloads")
            for item in value["inputs"]:checked(window,item,1024*1024)
            need(value["private_target_commitment"]==result["private_targets"]["sha256"],
                 "Observed/private complete-return commitment")
        else:
            need(len(value["targets"])==4,"Four retained private targets")
            for item in value["targets"]:checked(window,item,1024*1024)
    env=parse(stable(window/"ENVIRONMENT_AFTER.json",8*1024*1024))
    need(env["native_after"]["all_bound_to_original_or_explicit_three"] is True
         and env["complete_same_inventory"]==env["actual_environment"]["verified_inventory"],
         "Complete unchanged codec inventory and exact separate native domain")
    from range_cohort_capture import validate as capture_readback
    captures=capture_readback(root)
    need(captures["complete_saved_captures"]==29,"All 29 current captures read back")
    return {"complete":True,"fixed_selection_index":ordinal,"episode_id":result["episode_id"],
            "actual_new_GETs":len(attempts),"actual_reconnects":cache["retries"],
            "new_response_bytes":normal,"exception_partial_bytes":exception,
            "complete_cached_fragment_bytes":actual_complete,"containers":2,"codec_calls":8,
            "imported_complete_bytes":imported_complete,"imported_partial_bytes":imported_partial,
            "old_paid_actual":recovery.get("old_paid_actual"),
            "ancestor_failed_provenance":recovery.get("ancestor_failed_provenance"),
            "old_failed_window_relabelled":False,"actual_backoffs":len(backoff_returns),
            "actual_backoff_seconds":sum(v["elapsed_seconds"] for v in backoff_returns),
            "complete_capture_readback":captures,"inherited_first_saved_gate":gate,
            "new_HEADs":0,"new_selectors":0,"new_pure_calls":child["new_pure_calls"],
            "pure_classification":pure,"new_models":0,
            "source_full_MD5_unverified":True,"window_result":desc(stable(window/"RESULT.json",8*1024*1024))}
