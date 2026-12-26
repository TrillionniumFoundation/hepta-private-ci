"""New saved-data admission; the original V2 child and outer remain FAILED."""
from hashlib import sha256
from pathlib import Path
from fresh_io import parse,stable,checked,relative
BLOCK=1048576
MAX_DISTINCT_BLOCKS=64
MAX_NEW_GETS=65
MAX_ATTEMPTS_PER_BLOCK=3
MAX_RECONNECTS=4
SOCKET_SECONDS=30
OLD_MF="deeebcadb62d9009af82e11f3e16ec932bede45458d5b6de14f79c0888d49ff1"
OLD_COMMIT="6a1745fecd9b44b43baa4b29d175f61155b7fa1e"
OLD_JOB="1a2b3159d52-d253-30f29"
ARCHIVE_SHA="5f24311f8c6349172d72aed4cd225a6d0aca3d02b74759d8e43be25bbf1dd537"
HANDOFF_SHA="d6d786bbef955c8431d180b584077e5abc930480e4d1d2feec76ef3c81c959e4"
OLD_INPUT_SHA="540048617e8dc256175511aa0bbeac78b85c6de9831c860eb63368d60461cf21"

def desc(raw):return {"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
def need(value,message):
    if not value:raise ValueError(message)

def validate(root,io,role):
    need(role=="window","Only the independently published continuation role")
    failure=parse(stable(root/"FAILURE.json",1024*1024))
    expected={"class":"ValueError","message":"Unbound actual system native file"}
    need(failure.get("class")==expected["class"] and failure.get("message")==expected["message"]
         and failure.get("returned_complete_result") is True,"Only the pinned post-return native-binding failure")
    child=parse(stable(root/"CHILD_RESULT.json",1024*1024))
    need(child.get("passed") is False and child.get("error")==expected
         and child.get("complete_window_returned") is True,"Original failed child with complete saved return")
    pure=parse(stable(root/"PURE_RESULT.json",8*1024*1024))
    need(pure.get("schema")=="natural400.range-resume-pure-ten.v2"
         and pure.get("passed") is True and len(pure["cases"])==10 and pure["subruns"]==15
         and pure["fake_GET_calls"]==27 and pure["network_calls"]==0 and pure["codec_calls"]==0
         and pure["annotation_reads"]==0 and pure["old_pure8_reexecuted"] is False
         and all(g["passed"] is True and all(v["passed"] is True for v in g["subruns"]) for g in pure["cases"]),
         "Ten complete new pure groups; no old eight rerun")
    window=root/"window"
    result=parse(stable(window/"RESULT.json",8*1024*1024))
    process=parse(stable(window/"PROCESS.json",16*1024*1024))
    index=parse(stable(window/"OUTPUT_INDEX.json",16*1024*1024))
    prefix=parse(stable(window/"ACTUAL_PREFIX.json",8*1024*1024))
    seed=parse(stable(window/"PRIOR_SEED_RESULT.json",1024*1024))
    need(result.get("schema")=="natural400.single-range-window-result.v2"
         and result.get("complete") is True and result.get("episode_id")=="P25_05"
         and result.get("actual_media_windows_extracted")==1 and result.get("original_private_windows_returned")==16
         and result.get("container_opens_attempted")==2 and result.get("container_opens_returned")==2
         and result.get("codec_decode_attempted")==8 and result.get("codec_decode_returned")==8
         and result.get("new_encoder_calls")==0 and result.get("model_or_training_calls")==0
         and result.get("whole_source_MD5_unverified") is True and result.get("reselection") is False,
         "One unchanged original window, two containers, eight actual decodes")
    need(prefix["error"] is None and prefix["extract_returned"] is True
         and process["status"]=="FAILED" and process["error"]==expected and process["pending"] is None
         and process["finalization_errors"]==[] and index["finalization_errors"]==[],
         "No incomplete preservation or close")
    need(prefix["container_opens_attempted"]==prefix["container_opens_returned"]==2
         and prefix["codec_decode_attempted"]==prefix["codec_decode_returned"]==8,
         "Complete codec and container prefix")
    cache=prefix["cache"];source=cache["source"];identity=cache["seed_identity"]
    need(cache==result["cache"] and source==seed["source"]==result["source"]==prefix["source"],
         "Same returned source/cache in result and final preserved prefix")
    need(identity==seed["identity"] and identity["old_source_manifest_sha256"]==OLD_MF
         and identity["old_commit"]==OLD_COMMIT and identity["old_job"]==OLD_JOB
         and identity["old_status"]=="FAILED" and identity["old_archive_sha256"]==ARCHIVE_SHA
         and identity["old_handoff_sha256"]==HANDOFF_SHA and identity["old_input_binding_sha256"]==OLD_INPUT_SHA
         and identity["prior_pure8_passed"] is True and identity["new_readback_members"]==175
         and seed["old_window_remains_failed"] is True and seed["new_network_calls"]==0
         and seed["old_pure_cases_replayed"]==0,"Exact failed predecessor and qualified component provenance")
    need(cache["transport_revision"]=="bounded_resume_v2" and cache["failed"] is None
         and cache["redirects"]==0 and cache["full_media_MD5_verified"] is False
         and cache["complete_media_SHA256_known"] is False,"Explicit fragment-only transport scope")
    need(cache["limits"]=={"distinct_blocks":MAX_DISTINCT_BLOCKS,"new_GETs":MAX_NEW_GETS,
         "attempts_per_block":MAX_ATTEMPTS_PER_BLOCK,"reconnects":MAX_RECONNECTS,"socket_seconds":SOCKET_SECONDS},
         "Actual unchanged declared limits")
    attempts=cache["GET_attempts"];blocks=cache["complete_blocks"];parts=cache["block_parts"]
    need(1<=len(attempts)<=MAX_NEW_GETS and 4<=len(blocks)<=MAX_DISTINCT_BLOCKS
         and cache["imported_complete_bytes"]==3145728 and cache["imported_partial_bytes"]==720896
         and 0<=cache["retries"]<=MAX_RECONNECTS and cache["retry_decisions_retained"]==cache["retries"],
         "Actual imported counts and bounded new requests")
    need(attempts[0]["block"]==5354 and attempts[0]["start"]==5614796800
         and attempts[0]["end_inclusive"]==5614967063 and attempts[0]["expected_bytes"]==170264,
         "First new GET is exactly the unpaid suffix")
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
    need(headers==header_values and per_block==cache["block_attempt_counts"]
         and sum(1 for v in attempts if v["is_reconnect"])==cache["retries"]
         and read_errors==len(cache["attempt_failures"])==cache["retries"],
         "Actual failure/reconnect/header counters")
    need(normal==cache["body_bytes_written"]==cache["body_bytes_observed"]
         and exception==cache["exception_partial_bytes_written"]==cache["exception_partial_bytes_observed"]
         and normal+exception==cache["new_network_bytes_retained"],"Separate normal and exception byte accounting")
    need(set(parts)==set(str(v) for v in cache["distinct_blocks"])
         and sorted(int(k) for k in parts)==cache["distinct_blocks"],"Exact canonical block-index inventory")
    actual_complete=0;imported_complete=0;imported_partial=0;calls_seen=set()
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
                need(part["request_call"] is None,"Imported part is not a new request")
                if number in (0,5352,5353):imported_complete+=len(raw)
                else:
                    need(number==5354 and len(raw)==720896,"Only original partial segment")
                    imported_partial+=len(raw)
            else:
                need(returned_parts.get(part["request_call"])==part and part["request_call"] not in calls_seen,
                     "Each actual response prefix consumed once")
                calls_seen.add(part["request_call"])
        body=stable(relative(window,block["name"]),BLOCK)
        need(body==b"".join(pieces) and desc(body)=={k:block[k] for k in ("bytes","sha256")}
             and cursor==block["end_inclusive"]+1,"Complete assembled bytes independently read back")
        actual_complete+=len(body)
    need(len(blocks)==len(parts) and imported_complete==3145728 and imported_partial==720896
         and actual_complete==cache["committed_bytes"]<=64*BLOCK
         and actual_complete==imported_complete+imported_partial+normal+exception,
         "Complete imported/new byte conservation")
    need(calls_seen=={call for call,part in returned_parts.items() if part is not None},
         "No omitted returned response part")
    for kind in ("public_observations","private_targets"):
        value=parse(checked(window,result[kind],8*1024*1024))
        if kind=="public_observations":
            need(value["schema"]=="natural400.single-ranged-observation.v2" and len(value["inputs"])==4
                 and value["annotations_or_target_paths_in_manifest"] is False
                 and value["preparation_identity"]==result["producer_identity"],"Four observed-only unchanged-codec payloads")
            for item in value["inputs"]:checked(window,item,1024*1024)
            need(value["private_target_commitment"]==result["private_targets"]["sha256"],
                 "Observed/private complete-return commitment")
        else:
            need(len(value["targets"])==4,"Four retained private targets")
            for item in value["targets"]:checked(window,item,1024*1024)
    return {"complete":True,"original_child_status":"FAILED","original_outer_validation":None,
        "new_saved_data_validation_only":True,"episode_id":"P25_05","actual_new_GETs":len(attempts),
        "actual_reconnects":cache["retries"],"old_GETs":4,"old_status":"FAILED",
        "imported_complete_bytes":3145728,"imported_partial_bytes":720896,
        "new_response_bytes":normal,"exception_partial_bytes":exception,
        "complete_cached_fragment_bytes":actual_complete,"pure_groups":10,"pure_subruns":15,"fake_GETs":27,
        "old_pure8_inherited_without_replay":True,"source_full_MD5_unverified":True,
        "window_result":desc(stable(window/"RESULT.json",8*1024*1024))}
