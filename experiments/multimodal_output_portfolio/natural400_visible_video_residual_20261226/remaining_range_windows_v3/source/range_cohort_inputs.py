"""Fixed original source/selector bytes plus a successful separate saved-window producer."""
from hashlib import sha256
import io
from pathlib import Path
import re
import zipfile
from fresh_io import parse,stable
from range_cohort_runtime import terminal
SELECTED_SHA="7ac4267dbccc592657a3f93e8b77fca90a30f05eae28b03c2713921a160ad76b"
HEAD_SHA="eefa02865ecf5836e93c95e5a11bf3474803116e7884656e670bc21eb55a64ba"
SELECTOR_SHA="3c907ddcfa5acc30af4b267ea539a26f83f7180a4dca9b679af8f3347ccff10f"
READBACK_MF="ad479f93d1821ea40e3b88ffdfb532f54f675bd14e35370816c1bb213c69434b"
CODEC_INPUT_SHA="d4adf0398587b561b6cd8d18f4f15bf7d2d574463536cdba2e4e54231eed3a2a"
INDICES=tuple(range(1,16))
def need(ok,why):
    if not ok:raise ValueError(why)
def desc(raw):return {"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
def external(record,cap):
    need(type(record) is dict and set(record)=={"path","bytes","sha256"},"Exact external descriptor")
    raw=stable(Path(record["path"]),cap)
    need(desc(raw)=={k:record[k] for k in ("bytes","sha256")},"Exact root-bound original bytes")
    return raw
def tool_value(v):
    if "content" not in v:return v
    need(v.get("isError") is not True,"Original tool success")
    if v.get("structuredContent") is not None:return v["structuredContent"]
    texts=[x["text"] for x in v["content"] if x.get("type")=="text"]
    need(len(texts)==1,"Complete original tool text")
    return parse(texts[0])
def readback_gate(binding,out):
    gate=binding["saved_first_window_admission"]
    status=terminal(gate["normal_status_original"]);logs=tool_value(gate["normal_logs_original"])
    need(status["job_id"]==logs["job_id"]==gate["job_id"]
         and status["log_errors"]=={"stdout":None,"stderr":None},"Same successful saved-data operation")
    for name in ("stdout","stderr"):
        v=logs[name];raw=bytes.fromhex(v["bytes_hex"])
        need(v["offset"]==0 and v["eof"] is True and v["next_offset"]==v["size"]==len(raw)
             and raw.decode("utf8")==v["text"] and status["log_bytes"][name]=={"seen":len(raw),"stored":len(raw)}
             and status["log_synced"][name] is True,"Complete original normal streams")
    originals={}
    for name in ("result","process","source_after","file_manifest","archive_receipt"):
        raw=external(gate[name],4*1024*1024)
        out.put("prior_saved_admission/"+name+".original.json",raw);originals[name]=parse(raw)
    result=originals["result"];identity=result["source"];process=originals["process"]
    need(result["schema"]=="natural400.saved-range-window-admission-result.v1" and result["complete"] is True
         and identity["source_profile"]=="natural400.saved-range-window-source.v2"
         and identity["source_manifest_sha256"]==READBACK_MF
         and identity["source_commit"]==gate["source_commit"] and re.fullmatch("[0-9a-f]{40}",gate["source_commit"])
         and result["original_source_status"]=="FAILED" and result["original_qualification_relabelled"] is False
         and result["archive_readback"]["all_729_original_members_SHA_CRC_EOF_and_current_files"] is True
         and result["saved_captures"]["complete_saved_captures"]==31
         and result["saved_captures"]["actual_original_codec_returns_verified"]==8
         and result["new_environment_domain"]["new_source_extended_binding"] is True
         and result["new_environment_domain"]["other_original_files_unchanged"] is True
         and all(result[k]==0 for k in ("new_media_GETs","new_container_opens","new_codec_calls",
                                        "new_selector_calls","new_encoder_model_training_calls")),
         "Actual successful retained-window producer; no old failure relabelled")
    need(process["status"]=="PASSED" and process["error"] is None and process["pending"] is None
         and process["finalization_errors"]==[] and originals["source_after"]["same"] is True,
         "Complete prior preservation and unchanged source")
    receipt=originals["archive_receipt"];archive=gate["archive"]
    need({k:receipt[k] for k in ("path","bytes","sha256")}==archive and receipt["all_SHA_CRC_EOF"] is True,
         "Root-pinned saved-data archive")
    archive_raw=external(archive,40*1024*1024);members=originals["file_manifest"]["members"]
    expected={**members,"FILE_MANIFEST.json":{k:gate["file_manifest"][k] for k in ("bytes","sha256")}}
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
        need(len(z.infolist())==len(expected)==receipt["members"] and len(z.namelist())==len(set(z.namelist()))
             and set(z.namelist())==set(expected),"Complete inherited readback archive")
        for info in z.infolist():
            out.check()
            need(not info.is_dir() and not info.filename.startswith("/")
                 and all(x not in ("",".","..") for x in info.filename.split("/"))
                 and info.file_size==expected[info.filename]["bytes"]<=32*1024*1024,
                 "Canonical bounded inherited archive member")
            need(desc(z.read(info.filename))==expected[info.filename],"Inherited archive SHA/CRC/EOF")
    for name,key in (("RESULT.json","result"),("PROCESS.json","process"),("SOURCE_AFTER.json","source_after")):
        need(members[name]=={k:gate[key][k] for k in ("bytes","sha256")},"Successful records are archive members")
    need(members["source/SOURCE_MANIFEST.json"]["sha256"]==READBACK_MF,"Executed predecessor source")
    report={"job_id":gate["job_id"],"source":identity,"archive":archive,
            "all_saved_readback_archive_members_SHA_CRC_EOF":True,"old_range_operation_remains_FAILED":True,
            "old_729_archive_verification_inherited_from_successful_readback":True,
            "new_old_32MiB_archive_reads":0,"new_pure_or_codec_calls":0}
    out.json("SAVED_ADMISSION_GATE.json",report)
    return report

def typed_selector(raw):
    need(len(raw)==19895 and sha256(raw).hexdigest()==SELECTOR_SHA,"Exact already-paid complete selector return")
    event=parse(raw);nodes=[0]
    def decode(v,depth=0):
        nodes[0]+=1;need(nodes[0]<=10000 and depth<=16,"Bounded original selector graph")
        if v is None or type(v) in (bool,str):return v
        if type(v) is int:
            need(v.bit_length()<=64,"Original selector scalar range");return v
        need(type(v) is dict and set(v)=={"type","items"},"Only primitive selector sequences/mappings")
        if v["type"]=="dict":
            need(type(v["items"]) is dict and all(type(k) is str for k in v["items"]),"Original selector mapping")
            return {k:decode(x,depth+1) for k,x in v["items"].items()}
        need(v["type"] in ("list","tuple") and type(v["items"]) is list,"Original selector sequence")
        xs=[decode(x,depth+1) for x in v["items"]]
        return tuple(xs) if v["type"]=="tuple" else xs
    need(event["sequence"]==2 and event["name"]=="original_private_windows_return","Actual original selector capture")
    rows=decode(event["value"]);need(type(rows) is tuple and len(rows)==16,"Original tuple, no selector execution")
    return rows,nodes[0]

def admit(binding_raw,binding_sha,index,source,output):
    need(type(index) is int and index in INDICES,"Only original indices 1 through 15")
    need(sha256(binding_raw).hexdigest()==binding_sha,"Root cohort authorization bytes")
    binding=parse(binding_raw)
    need(binding["schema"]=="natural400.remaining-range-windows-input.v3"
         and binding["authorized_fixed_indices"]==list(INDICES)
         and binding["max_concurrent_jobs"]==1 and binding["first_known_failure_stops_new_starts"] is True
         and binding["media_GET_authorized_for_fixed_sources"] is True
         and binding["selected_sha256"]==SELECTED_SHA and binding["HEAD_result_sha256"]==HEAD_SHA
         and binding["saved_selector_sha256"]==SELECTOR_SHA
         and binding["prior_failure_pins_sha256"]==sha256(source["PRIOR_FAILURE_PINS.json"]).hexdigest()
         and binding["recover_only_original_failed_indices"]==[1,2],"Fixed original cohort and two immutable failed prefixes only")
    output.put("ROOT_INPUT_BINDING.original.json",binding_raw)
    gate=readback_gate(binding,output)
    selected_raw=source["SELECTED_METADATA.json"];heads_raw=source["HEAD_RESULT_original.json"]
    need(len(selected_raw)==8351 and sha256(selected_raw).hexdigest()==SELECTED_SHA
         and len(heads_raw)==26050 and sha256(heads_raw).hexdigest()==HEAD_SHA,"Source-owned original metadata")
    selected=parse(selected_raw)["selected"];head=parse(heads_raw)
    need(len(selected)==16 and head["schema"]=="natural400.remaining-head-metadata-result.v1"
         and head["complete_fixed_matrix"] is True and head["new_HEAD_attempts"]==15
         and head["new_GET_attempts"]==0 and head["new_index_zero_HEADs"]==0
         and head["selected_sha256"]==SELECTED_SHA and len(head["raw_observations"])==16,"Original paid HEAD observations")
    saved=external(binding["original_selector_capture"],65536)
    output.put("private/ORIGINAL_SELECTOR_CAPTURE.json",saved);rows,node_count=typed_selector(saved)
    for ordinal,(item,row) in enumerate(zip(selected,rows)):
        need(row["candidate_index"]==ordinal and row["id"]==item["episode_id"]
             and row["source_url"]==item["source_url"] and row["publisher_md5"]==item["publisher_md5"]
             and type(row["video_query_offsets_seconds"]) is tuple
             and row["video_query_offsets_seconds"]==("1/8","3/8","5/8","7/8")
             and row["image_query_offset_seconds"]=="1/2","All original row/source identities")
    item=selected[index];row=rows[index];h=head["raw_observations"][index];headers=h["headers"]
    need(h["index"]==index and h["episode_id"]==item["episode_id"] and h["status"]==200
         and h["url"]==h["final_url"]==item["source_url"]
         and len(headers["Content-Length"])==1 and re.fullmatch("[1-9][0-9]*",headers["Content-Length"][0])
         and len(headers["ETag"])==1 and re.fullmatch(r'"[^"\r\n]+"',headers["ETag"][0])
         and headers["Content-Type"]==["video/mp4"] and headers["Content-Encoding"] in ([],["identity"])
         and headers["Content-Range"]==[] and headers["Location"]==[],
         "Original length/strong ETag; every real GET must return exact 206")
    size=int(headers["Content-Length"][0]);need(0<size<2**63,"Virtual file offset domain")
    src={"selection_index":index,"episode_id":row["id"],"url":row["source_url"],"bytes":size,
         "etag":headers["ETag"][0],"publisher_md5":row["publisher_md5"],"selection_sha256":SELECTED_SHA,
         "HEAD_result_sha256":HEAD_SHA,"full_media_MD5_verified":False}
    codec_raw=source["CODEC_INPUT_original.json"]
    need(sha256(codec_raw).hexdigest()==CODEC_INPUT_SHA,"Original codec-only input binding")
    codec_binding=parse(codec_raw)["window_input"]
    report={"fixed_index":index,"episode_id":row["id"],"source":src,"saved_selector_nodes_read":node_count,
            "same_original_sixteen_windows":True,"new_selector_calls":0,"new_HEAD_calls":0,
            "original_first_window_saved_admission":gate}
    output.json("INPUT_ADMISSION.json",report)
    return src,row,codec_binding,report
