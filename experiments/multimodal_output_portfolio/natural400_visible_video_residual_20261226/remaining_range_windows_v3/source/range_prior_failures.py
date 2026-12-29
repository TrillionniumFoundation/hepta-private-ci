"""Admit the latest exact FAILED prefix per index, preserving earlier paid ancestry."""
from hashlib import sha256
import io
from pathlib import Path
import zipfile
from fresh_io import parse,stable,relative
from range_cohort_inputs import need,external,tool_value
from range_file import BLOCK

def desc(raw):return {"bytes":len(raw),"sha256":sha256(raw).hexdigest()}

def admit_seed(ordinal,source,originals,output):
    raw=originals["PRIOR_FAILURE_PINS.json"];pins=parse(raw)
    need(pins["schema"]=="natural400.remaining-range-failed-prefix-pins.v2"
         and set(pins["windows"])=={"1","2"},"Exactly the two actually failed predecessor operations")
    if ordinal not in (1,2):
        report={"schema":"natural400.remaining-range-recovery-admission.v2",
                "fixed_selection_index":ordinal,"prior_failed_window":None,"seed_identity":None,
                "imported_complete_bytes":0,"imported_partial_bytes":0,"segments":[],
                "old_window_was_never_started":True,"prior_failure_pins_sha256":sha256(raw).hexdigest()}
        output.json("PRIOR_FAILED_WINDOW_ADMISSION.json",report)
        return None,report
    gate=pins["windows"][str(ordinal)];root=Path(gate["root"])
    need(gate["source"]==source,"Same failed source URL, size, strong ETag, selected row and HEAD observation")
    bundle_raw=external(gate["normal_originals"],1024*1024)
    output.put("prior_failed/NORMAL_ORIGINALS.json",bundle_raw)
    bundle=parse(bundle_raw)
    need(bundle["schema"]=="natural400.remaining-window-first-failure-originals.v1"
         and bundle["index"]==ordinal and bundle["unchanged_failure"] is True
         and bundle["source_commit"]==gate["predecessor_commit"]
         and bundle["source_manifest_sha256"]==gate["predecessor_source_manifest_sha256"],
         "Complete actual failed-operation normal originals")
    request=bundle["request"];start=tool_value(bundle["start_original"])
    need(request["host"]=="desktop" and request["idempotency_key"]==gate["normal_key"]
         and request["args"][request["args"].index("--selection-index")+1]==str(ordinal)
         and request["args"][request["args"].index("--source-manifest-sha256")+1]==gate["predecessor_source_manifest_sha256"]
         and request["args"][request["args"].index("--published-commit")+1]==gate["predecessor_commit"]
         and request["args"][request["args"].index("--output")+1]==gate["root"]
         and start["job"]["id"]==gate["job_id"] and start["reused"] is False
         and start["job"]["args"]==request["args"] and start["job"]["executable"]==request["executable"]
         and start["job"]["host"]==request["host"] and start["job"]["idempotency_key"]==gate["normal_key"],"Original one-time request/start identity")
    statuses=[tool_value(v["raw"]) for v in bundle["status_originals"]]
    need(bool(statuses),"Actual retained normal observations")
    status=statuses[-1];logs=tool_value(bundle["normal_logs_original"])
    need(status["job_id"]==logs["job_id"]==gate["job_id"] and status["state"]=="failed"
         and status["exit_code"]==1 and status["timed_out"] is False and status["cancelled"] is False
         and status["automatic_retry"] is False and status["output_complete"] is True
         and status["output_durable"] is True and status["terminal_publication_confirmed"] is True
         and status["log_truncated"]=={"stdout":False,"stderr":False}
         and status["log_errors"]=={"stdout":None,"stderr":None},"Known terminal failure, never unknown or successful relabelling")
    for name in ("stdout","stderr"):
        stream=logs[name];body=bytes.fromhex(stream["bytes_hex"])
        need(stream["offset"]==0 and stream["eof"] is True
             and stream["next_offset"]==stream["size"]==len(body) and body.decode("utf8")==stream["text"]
             and status["log_bytes"][name]=={"seen":len(body),"stored":len(body)}
             and status["log_synced"][name] is True,"Complete actual normal streams")
    original_bytes={}
    for name,record in gate["originals"].items():
        value=external(record,32*1024*1024)
        need(Path(record["path"])==relative(root,name),"Fixed original relative path")
        original_bytes[name]=value
    for name in ("PROCESS.json","OUTER_RESULT.json","ARCHIVE_RECEIPT.json","science/FAILURE.json",
                 "science/CHILD_RESULT.json","science/SOURCE_AFTER.json",
                 "science/window/ACTUAL_PREFIX.json","science/window/PROCESS.json",
                 "science/window/OUTPUT_INDEX.json","FILE_MANIFEST.json"):
        output.put("prior_failed/"+name,original_bytes[name])
    receipt=parse(original_bytes["ARCHIVE_RECEIPT.json"])
    need({k:receipt[k] for k in ("path","bytes","sha256")}==gate["archive"]
         and receipt["all_member_SHA_CRC_EOF"] is True and receipt["private_originals_included"] is True
         and receipt["members"]==gate["archive_members"],"Complete original failure archive receipt")
    archive_raw=external(gate["archive"],32*1024*1024)
    manifest=parse(original_bytes["FILE_MANIFEST.json"])
    need(manifest["schema"]=="natural400.single-range-archive.v1","Original complete failure manifest")
    expected={**manifest["members"],"FILE_MANIFEST.json":desc(original_bytes["FILE_MANIFEST.json"])}
    need(len(expected)==gate["archive_members"] and sum(v["bytes"] for v in expected.values())<64*1024*1024,
         "Bounded exact predecessor archival closure")
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
        need(len(z.infolist())==len(expected) and len(z.namelist())==len(set(z.namelist()))
             and set(z.namelist())==set(expected),"Every original ZIP member, no omissions or additions")
        for item in z.infolist():
            output.check()
            name=item.filename
            need(not item.is_dir() and item.file_size==expected[name]["bytes"]<=32*1024*1024
                 and not name.startswith("/") and all(k not in ("",".","..") for k in name.split("/")),
                 "Canonical bounded predecessor member")
            saved=z.read(name)
            need(desc(saved)==expected[name] and stable(relative(root,name),32*1024*1024)==saved,
                 "Full original ZIP SHA/CRC/EOF and current retained bytes")
        old_mf_raw=z.read("source/SOURCE_MANIFEST.json");old_mf=parse(old_mf_raw)
        need(desc(old_mf_raw)["sha256"]==gate["predecessor_source_manifest_sha256"]
             and old_mf["schema"]==gate["predecessor_source_schema"],"Actual predecessor scientific source")
        old_source={**old_mf["members"],"SOURCE_MANIFEST.json":desc(old_mf_raw)}
        for name,pin in old_source.items():
            need(desc(z.read("source/"+name))==pin,"Every executed predecessor source byte")
        parent_pins_raw=(z.read("source/PRIOR_FAILURE_PINS.json")
                         if gate["parent_failed_admission"] is not None else None)
    process=parse(original_bytes["PROCESS.json"]);child=parse(original_bytes["science/CHILD_RESULT.json"])
    outer=parse(original_bytes["OUTER_RESULT.json"]);after=parse(original_bytes["science/SOURCE_AFTER.json"])
    proc=parse(original_bytes["science/window/PROCESS.json"])
    index=parse(original_bytes["science/window/OUTPUT_INDEX.json"])
    prefix=parse(original_bytes["science/window/ACTUAL_PREFIX.json"]);cache=prefix["cache"]
    need(process["exit_code"]==1 and process["timed_out"] is False
         and child["passed"] is False and child["complete_window_returned"] is False
         and outer["validation"] is None and outer["error"] is not None
         and after["same"] is True and after["files"]==old_source
         and proc["status"]=="FAILED" and proc["pending"] is None and proc["finalization_errors"]==[]
         and index["finalization_errors"]==[],"Actual failed computation with complete immutable preservation")
    parent=gate["parent_failed_admission"];ancestry=None
    if parent is None:
        need(cache["seed_identity"] is None and cache["imported_complete_bytes"]==0
             and cache["imported_partial_bytes"]==0,"No invented preceding imported history")
    else:
        need(ordinal==1 and desc(parent_pins_raw)["sha256"]==parent["previous_pins_sha256"],
             "Exact prior executed source's failure pins")
        old_pins=parse(parent_pins_raw);parent_gate=parent["previous_gate"]
        need(old_pins["schema"]=="natural400.remaining-range-failed-prefix-pins.v1"
             and old_pins["windows"]["1"]==parent_gate
             and old_pins["predecessor_commit"]==parent["seed_identity"]["original_source_commit"]
             and old_pins["predecessor_source_manifest_sha256"]==parent["seed_identity"]["original_source_manifest_sha256"],
             "Original v1 provenance is retained, not reset")
        parent_raw=original_bytes["science/window/PRIOR_FAILED_WINDOW_ADMISSION.json"]
        need(desc(parent_raw)=={k:parent["record"][k] for k in ("bytes","sha256")},
             "Actual v2 retained ancestor-admission return")
        parent_report=parse(parent_raw)
        need(parent_report==parent["original_report"]
             and parent_report["schema"]=="natural400.remaining-range-recovery-admission.v1"
             and parent_report["all_original_archive_members_SHA_CRC_EOF_and_current_files"] is True
             and parent_report["old_normal_and_child_remain_FAILED"] is True
             and parent_report["seed_identity"]==cache["seed_identity"]==parent["seed_identity"]
             and parent_report["old_paid_actual"]==parent_gate["actual"]
             and parent_report["imported_complete_bytes"]==cache["imported_complete_bytes"]==parent["imported_complete_bytes"]
             and parent_report["imported_partial_bytes"]==cache["imported_partial_bytes"]==parent["imported_partial_bytes"],
             "Actual previously executed full v1 validation and its paid work")
        output.put("prior_failed/ANCESTOR_ADMISSION.original.json",parent_raw)
        imported={v["start"]//BLOCK:v for v in cache["complete_blocks"]}
        for item in parent_gate["complete_blocks"]:
            same=imported.get(item["start"]//BLOCK)
            need(same is not None and all(same[k]==item[k] for k in
                 ("bytes","sha256","start","end_inclusive","etag","url","source_total_bytes")),
                 "Every v1 complete block survives with exactly its original bytes")
        ancestry={"seed_identity":parent["seed_identity"],"old_paid_actual":parent_gate["actual"],
                  "actual_executed_parent_admission":parent["record"],
                  "old_v1_archive_verification_inherited_from_actual_v2_admission":True,
                  "new_v1_archive_reads":0,"old_v1_remains_FAILED":True}
    need(cache["source"]==source==prefix["source"]
         and prefix["extract_returned"] is False and prefix["partial_decoder_packet_frame_counts_unknown"] is True
         and prefix["container_opens_attempted"]==prefix["container_opens_returned"]==1
         and prefix["codec_decode_attempted"]==prefix["codec_decode_returned"]==0,
         "Only the actual paid incomplete video extraction; no completed window invented")
    need(cache["complete_blocks"]==gate["complete_blocks"] and len(cache["GET_attempts"])==gate["actual"]["GET_attempts"]
         and cache["retries"]==gate["actual"]["reconnects"]
         and cache["new_network_bytes_retained"]==gate["actual"]["network_bytes"]
         and cache["committed_bytes"]==gate["actual"]["complete_bytes"]
         and cache["body_bytes_written"]==cache["body_bytes_observed"]==cache["new_network_bytes_retained"]
         and cache["exception_partial_bytes_written"]==cache["exception_partial_bytes_observed"]==0
         and gate["actual"]["complete_bytes"]+gate["actual"]["strict_partial_bytes"]
             ==cache["imported_complete_bytes"]+cache["imported_partial_bytes"]+cache["new_network_bytes_retained"],
         "Exact paid request, byte and complete-prefix counts")
    old_window=root/"science"/"window";events={}
    for item in index["members"]:
        raw_member=stable(relative(old_window,item["name"]),32*1024*1024)
        need(desc(raw_member)=={k:item[k] for k in ("bytes","sha256")}
             and expected["science/window/"+item["name"]]==desc(raw_member),"Every original retained event/file")
        if item["name"].startswith("records/") and item["name"].endswith(".json"):
            events[item["name"]]=parse(raw_member)
    intents=[v for k,v in sorted(events.items()) if k.endswith("_range_intent.json")]
    terminals=[v for k,v in sorted(events.items()) if k.endswith("_range_terminal.json")]
    headers=[v for k,v in sorted(events.items()) if k.endswith("_range_headers_return.json")]
    decisions=[v for k,v in sorted(events.items()) if k.endswith("_range_resume_decision.json")]
    need(intents==cache["GET_attempts"] and len(terminals)==gate["actual"]["GET_attempts"]
         and [t["request"] for t in terminals]==intents
         and headers==[t["original_headers_return"] for t in terminals if t["headers_returned"]]
         and len(decisions)==cache["retry_decisions_retained"]==cache["retries"],
         "All original intent/header/terminal and reconnect return identities")
    for t in terminals:
        q=t["request"];h=t["original_headers_return"]
        need(t["local_retention_or_close_failure"] is False,"No inherited local-preservation failure")
        if h is not None:
            hh=h["headers"]
            need(h["status"]==206 and h["final_url"]==source["url"]
                 and hh["ETag"]==[source["etag"]]
                 and hh["Content-Range"]==[f"bytes {q['start']}-{q['end_inclusive']}/{source['bytes']}"]
                 and hh["Content-Length"]==[str(q["expected_bytes"])],"Original returned representation")
    last=terminals[-1]
    need(last["error"]==cache["failed"]==prefix["error"] and last["error_origin"]=="open"
         and last["headers_returned"] is False and last["local_retention_or_close_failure"] is False,
         "Exact preserved last open failure")
    if gate["final_failure_kind"]=="old_per_block_cap":
        need(ordinal==2 and parent is None and last["eligible_for_bounded_resume"] is True
             and last["request"]["block_attempt"]==3,"Unmodified v1 index 2 failure at its actual old cap")
    else:
        need(gate["final_failure_kind"]=="temporary_dns_previously_unclassified" and ordinal==1
             and last==gate["final_terminal_original"] and last["eligible_for_bounded_resume"] is False
             and last["remote_effect_unknown"] is True and last["request"]["block_attempt"]==2
             and last["request"]["start"]==13041664 and last["request"]["expected_bytes"]==589824,
             "The v2 DNS refusal remains its original fatal, remote-effect-unknown return")
        backoff_intents=[v for k,v in sorted(events.items()) if k.endswith("_range_backoff_intent.json")]
        backoff_returns=[v for k,v in sorted(events.items()) if k.endswith("_range_backoff_return.json")]
        need(backoff_intents==cache["backoff_attempts"] and backoff_returns==cache["backoff_returns"]
             and len(backoff_intents)==len(backoff_returns)==cache["backoff_returns_retained"]==1,
             "The one actual v2 backoff and return remain paid")
        wait=backoff_intents[0];returned=backoff_returns[0]
        need(wait=={"after_call":2,"block":12,"next_block_attempt":2,"requested_seconds":2}
             and {k:returned[k] for k in wait}==wait
             and type(returned["elapsed_seconds"]) in (int,float) and returned["elapsed_seconds"]>=0,
             "Exact original backoff request and observed elapsed time")
    complete=[];segments=[]
    for item in gate["complete_blocks"]:
        data=stable(relative(old_window,item["name"]),BLOCK)
        number=item["start"]//BLOCK
        need(desc(data)=={k:item[k] for k in ("bytes","sha256")}
             and item["start"]==number*BLOCK and len(data)==min(BLOCK,source["bytes"]-item["start"])
             and item["end_inclusive"]==item["start"]+len(data)-1
             and item["url"]==source["url"] and item["etag"]==source["etag"],"Exact complete seed block")
        complete.append({"index":number,"raw":data,"sha256":item["sha256"]})
        segments.append({"complete":True,"index":number,**desc(data)})
    partial=None
    if gate["partial"] is not None:
        item=gate["partial"];number=item["start"]//BLOCK;data=stable(relative(old_window,item["name"]),BLOCK)
        need(cache["block_parts"][str(number)]==[item] and 0<len(data)<BLOCK
             and desc(data)=={k:item[k] for k in ("bytes","sha256")} and item["start"]==number*BLOCK
             and item["end_inclusive"]==item["start"]+len(data)-1,"One exact strictly leading retained partial")
        partial={"index":number,"raw":data,"sha256":item["sha256"]}
        segments.append({"complete":False,"index":number,**desc(data)})
    incomplete=set(cache["block_parts"])-{str(v["index"]) for v in complete}
    need(incomplete=={str(last["request"]["block"])}
         and (cache["block_parts"][next(iter(incomplete))]==[] if partial is None
              else cache["block_parts"][str(partial["index"])]==[gate["partial"]]),
         "No unaccounted original partial segment")
    identity={"schema":"natural400.remaining-range-failed-seed.v2","fixed_selection_index":ordinal,
              "original_job_id":gate["job_id"],"original_source_commit":gate["predecessor_commit"],
              "original_source_manifest_sha256":gate["predecessor_source_manifest_sha256"],
              "original_archive":gate["archive"],"original_file_manifest":gate["originals"]["FILE_MANIFEST.json"],
              "actual_prefix":gate["originals"]["science/window/ACTUAL_PREFIX.json"],
              "prior_failure_pins_sha256":sha256(raw).hexdigest()}
    report={"schema":"natural400.remaining-range-recovery-admission.v2",
            "fixed_selection_index":ordinal,"prior_failed_window":gate["root"],"seed_identity":identity,
            "all_original_archive_members_SHA_CRC_EOF_and_current_files":True,
            "old_normal_and_child_remain_FAILED":True,"all_old_source_members_verified":len(old_source),
            "old_paid_actual":gate["actual"],"ancestor_failed_provenance":ancestry,
             "imported_complete_bytes":sum(len(v["raw"]) for v in complete),
            "imported_partial_bytes":0 if partial is None else len(partial["raw"]),"segments":segments,
            "new_GETs":0,"new_codec_calls":0,"partial_decoder_packet_frame_counts":None}
    output.json("PRIOR_FAILED_WINDOW_ADMISSION.json",report)
    return {"source":source,"complete":complete,"partial":partial,"identity":identity},report
