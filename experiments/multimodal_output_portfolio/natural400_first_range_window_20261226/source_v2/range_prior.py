"""Verify and retain the actual failed v1 archive; never reconstruct media bytes."""
from hashlib import sha256
import io
import stat
import zipfile
from fresh_io import parse,canonical,stable,relative
from range_runtime import input_binding as old_input_binding
from range_window_once import admit as original_source_admit

OLD_COMMIT="6a1745fecd9b44b43baa4b29d175f61155b7fa1e"
OLD_MF="deeebcadb62d9009af82e11f3e16ec932bede45458d5b6de14f79c0888d49ff1"
OLD_INPUT_SHA="540048617e8dc256175511aa0bbeac78b85c6de9831c860eb63368d60461cf21"
HANDOFF_BYTES=58197
HANDOFF_SHA="d6d786bbef955c8431d180b584077e5abc930480e4d1d2feec76ef3c81c959e4"
ARCHIVE_BYTES=7489410
ARCHIVE_SHA="5f24311f8c6349172d72aed4cd225a6d0aca3d02b74759d8e43be25bbf1dd537"
OLD_JOB="1a2b3159d52-d253-30f29"
BLOCK=1048576

def desc(raw):return {"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
def need(test,label):
    if not test:raise ValueError(label)
def payload(desc_value,cap):
    need(type(desc_value) is dict and set(desc_value)=={"path","bytes","sha256"},"Exact original descriptor")
    raw=stable(desc_value["path"],cap)
    need(desc(raw)=={k:desc_value[k] for k in ("bytes","sha256")},"Original bytes changed")
    return raw

def input_binding(raw,pin):
    need(type(raw) is bytes and sha256(raw).hexdigest()==pin,"Actual new root input bytes")
    value=parse(raw)
    need(type(value) is dict and set(value)=={"schema","window_input","prior_failure_handoff"}
         and value["schema"]=="natural400.resumed-range-window-input.v2","Exact new continuation input contract")
    old_raw=canonical(value["window_input"])
    old=old_input_binding(old_raw,sha256(old_raw).hexdigest())
    prior=value["prior_failure_handoff"]
    need(type(prior) is dict and set(prior)=={"path","bytes","sha256"}
         and prior["bytes"]==HANDOFF_BYTES and prior["sha256"]==HANDOFF_SHA,"One exact paid first-failure handoff")
    return old,prior

def recover(prior,window_input,selected_raw,first_head_raw,output):
    raw=payload(prior,65536)
    output.put("private/recovery/V1_HANDOFF.original.json",raw)
    need((len(raw),sha256(raw).hexdigest())==(HANDOFF_BYTES,HANDOFF_SHA),"Original complete handoff")
    h=parse(raw)
    need(h["schema"]=="natural400.single-range-first-failure-handoff.v1"
         and h["host"]=="desktop" and h["job_id"]==OLD_JOB,"Actual old host/job identity")
    need(h["source"]["commit"]==OLD_COMMIT and h["source"]["manifest_sha256"]==OLD_MF
         and h["source"]["input_binding_sha256"]==OLD_INPUT_SHA,"Actual old source/input identity")
    original=h["normal_originals"]["terminal"]
    need(original.get("isError") is False,"Actual normal status return")
    texts=[b["text"] for b in original["content"] if b.get("type")=="text"]
    need(len(texts)==1,"One full normal status original")
    terminal=parse(texts[0])
    need(terminal.get("job_id")==OLD_JOB and terminal.get("state")=="failed"
         and terminal.get("exit_code")==1 and terminal.get("timed_out") is False
         and terminal.get("cancelled") is False and terminal.get("output_complete") is True
         and terminal.get("output_durable") is True
         and terminal.get("log_truncated")=={"stdout":False,"stderr":False},"Old FAILED stays FAILED and is terminal")
    arc=h["actual_summary"]["archive"]
    need((arc["bytes"],arc["sha256"],arc["members"])==(ARCHIVE_BYTES,ARCHIVE_SHA,175)
         and arc["all_member_SHA_CRC_EOF"] is True,"Actual old archive descriptor")
    archive_raw=stable(arc["path"],8*1024*1024)
    output.put("private/recovery/V1_ORIGINAL_ARCHIVE.zip",archive_raw)
    need(desc(archive_raw)=={"bytes":ARCHIVE_BYTES,"sha256":ARCHIVE_SHA},"Complete original archive SHA")
    members={}
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
        infos=z.infolist();names=[v.filename for v in infos]
        need(len(names)==175 and len(set(names))==175 and "FILE_MANIFEST.json" in names,"Original exact archive members")
        for item in infos:
            name=item.filename
            need(not item.is_dir() and not name.startswith("/") and not any(v in ("",".","..") for v in name.split("/"))
                 and not stat.S_ISLNK(item.external_attr>>16) and 0<=item.file_size<=64*1024*1024,"Bounded regular archive member")
        mf_raw=z.read("FILE_MANIFEST.json");mf=parse(mf_raw)
        need(mf["schema"]=="natural400.single-range-archive.v1"
             and set(names)==set(mf["members"])|{"FILE_MANIFEST.json"},"Original manifest coverage")
        need(sum(v["bytes"] for v in mf["members"].values())<=240*1024*1024,"Original bounded payload")
        for name,pin in mf["members"].items():
            body=z.read(name)
            need(desc(body)==pin,"Original member SHA/CRC/EOF: "+name)
            members[name]=body
        members["FILE_MANIFEST.json"]=mf_raw
    output.json("PRIOR_ARCHIVE_READBACK.json",{"members":len(members),"archive":arc,
        "all_member_SHA_CRC_EOF":True,"opaque_and_decompressed_private_original_bytes_read":True,
        "CSV_parses_here":0,"media_GETs_here":0,"prior_status":"FAILED",
        "old_costs_not_reset":h["actual_summary"]})

    old_output=arc["path"][:-len(".original.zip")]
    need(arc["path"].endswith(".original.zip"),"Original archive suffix")
    for item in h["original_files"]:
        need(item["path"].startswith(old_output+"/"),"Original handoff member namespace")
        name=item["path"][len(old_output)+1:];body=item["content"].encode("utf8")
        need(desc(body)=={k:item[k] for k in ("bytes","sha256")},"Original handoff UTF8 identity")
        if name=="ARCHIVE_RECEIPT.json":need(parse(body)==arc,"Original archive receipt")
        else:need(members.get(name)==body,"Handoff/archive same original: "+name)
    need(sha256(members["source/SOURCE_MANIFEST.json"]).hexdigest()==OLD_MF,"Old frozen source manifest")
    old_source=parse(members["source/SOURCE_MANIFEST.json"])
    need(set(name for name in members if name.startswith("source/"))==
         {"source/"+name for name in old_source["members"]}|{"source/SOURCE_MANIFEST.json"},"Old source closure")
    for name,pin in old_source["members"].items():
        need(desc(members["source/"+name])==pin,"Original tested source identity")
    need(sha256(members["INPUT_BINDING.original.json"]).hexdigest()==OLD_INPUT_SHA
         and parse(members["INPUT_BINDING.original.json"])==window_input,"Same codec and CSV binding")
    source_after=parse(members["science/SOURCE_AFTER.json"])
    need(source_after["same"] is True,"Original source after execution")
    need(members["source/SELECTED_METADATA.json"]==selected_raw
         and members["source/PRIOR_HEAD_original.json"]==first_head_raw,"Unchanged selected video and first HEAD")
    source=original_source_admit(selected_raw,first_head_raw)
    pure=parse(members["science/PURE_RESULT.json"])
    need(pure.get("passed") is True and len(pure["cases"])==8 and pure["fake_GET_calls"]==8
         and pure["network_calls"]==0 and pure["codec_calls"]==0
         and all(x["passed"] is True for x in pure["cases"]),"Prior eight actually passed; not rerun")
    child=parse(members["science/CHILD_RESULT.json"]);failure=parse(members["science/FAILURE.json"])
    process=parse(members["PROCESS.json"]);prefix=parse(members["science/window/ACTUAL_PREFIX.json"])
    wprocess=parse(members["science/window/PROCESS.json"])
    need(child["passed"] is False and child["complete_window_returned"] is False
         and failure["class"]=="TimeoutError" and process["exit_code"]==1 and process["timed_out"] is False
         and wprocess["status"]=="FAILED" and wprocess["pending"] is None
         and wprocess["finalization_errors"]==[],"Actual first failure, not a successful window")
    need(prefix["source"]==source and prefix["extract_returned"] is False
         and prefix["container_opens_attempted"]==1 and prefix["container_opens_returned"]==0
         and prefix["codec_decode_attempted"]==0 and prefix["codec_decode_returned"]==0,
         "Original failed first open and no codec returns")
    cache=prefix["cache"]
    need(cache["body_bytes_written"]==3866624 and cache["body_bytes_observed"]==3866624
         and cache["committed_bytes"]==3145728 and cache["body_reads_attempted"]==63
         and cache["body_reads_returned"]==62 and len(cache["GET_attempts"])==4
         and cache["retries"]==0 and cache["redirects"]==0,"Complete original paid counters")
    terms=[parse(members["science/window/records/%s_range_terminal.json"%n])
           for n in ("000009","000014","000025","000051")]
    complete=[];partial=None
    for i,(term,index) in enumerate(zip(terms,(0,5352,5353,5354))):
        request=term["request"];header=term["original_headers_return"];values=header["headers"]
        begin=index*BLOCK;end=min(source["bytes"],begin+BLOCK)-1
        need(request==cache["GET_attempts"][i] and request["call"]==i+1
             and request["block"]==index and request["start"]==begin and request["end_inclusive"]==end,
             "Actual old request/counter identity")
        need(header["request"]==request and header["status"]==206
             and header["final_url"]==source["url"]
             and values["Content-Range"]==[f"bytes {begin}-{end}/{source['bytes']}"]
             and values["Content-Length"]==[str(end-begin+1)] and values["ETag"]==[source["etag"]]
             and values["Content-Type"]==["video/mp4"]
             and values["Content-Encoding"] in ([],["identity"]) and not values["Transfer-Encoding"]
             and not values["Location"],"Original 206 fixed representation")
        record=term["retained_prefix"]
        wanted="ranges/block_%08d.%s"%(index,"bin" if i<3 else "partial")
        need(record["name"]==wanted,"Original exact physical block member")
        body=members["science/window/"+wanted]
        need(desc(body)=={k:record[k] for k in ("bytes","sha256")},"Original block/prefix SHA")
        value={"index":index,"raw":body,"sha256":record["sha256"]}
        if i<3:
            need(term["error"] is None and len(body)==BLOCK,"Three complete original blocks")
            expected={**record,"start":begin,"end_inclusive":end,"etag":source["etag"],
                      "source_total_bytes":source["bytes"],"url":source["url"]}
            need(cache["complete_blocks"][i]==expected,"Original cache complete-block identity")
            complete.append(value)
        else:
            need(term["error"]["class"]=="TimeoutError" and len(body)==720896
                 and record["sha256"]=="ac1bf27e02ec671ab62d17621248774956205ed56283e666796997ada689952c"
                 and begin+len(body)==5614796800 and end-begin+1-len(body)==170264,
                 "Exact contiguous fourth-block suffix to resume")
            partial=value
    identity={"old_source_manifest_sha256":OLD_MF,"old_commit":OLD_COMMIT,"old_job":OLD_JOB,
        "old_status":"FAILED","old_archive_sha256":ARCHIVE_SHA,"old_handoff_sha256":HANDOFF_SHA,
        "old_input_binding_sha256":OLD_INPUT_SHA,"prior_pure8_passed":True,
        "old_GETs":4,"old_written_bytes":3866624,"new_readback_members":len(members),
        "next_partial_absolute_offset":5614796800,"partial_remaining_bytes":170264}
    output.json("PRIOR_SEED_RESULT.json",{"identity":identity,"source":source,
        "complete":[{"index":x["index"],**desc(x["raw"])} for x in complete],
        "partial":{"index":partial["index"],**desc(partial["raw"])},
        "old_window_remains_failed":True,"new_network_calls":0,"old_pure_cases_replayed":0})
    return {"source":source,"complete":complete,"partial":partial,"identity":identity}
