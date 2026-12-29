"""One source-pinned read-only admission of a complete saved window from failed V2."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import resource
import stat
import sys
import time
import traceback
import zipfile

IO_SHA="cea1eaa283138a7c9ab484730b1b1c0b71fdd79a48beb88e1dac6072dd272ca4"
def desc(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def parse(raw):
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d:raise ValueError("Duplicate JSON key")
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("Nonfinite JSON")))
def need(ok,why):
    if not ok:raise ValueError(why)
def read(path,cap):
    p=Path(path)
    need(p.is_absolute() and not any(x.is_symlink() for x in (p,*p.parents)),"Absolute nonsymlink original")
    with p.open("rb") as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"Bounded original")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(token(a)==token(b) and len(raw)==a.st_size,"Unchanged complete original")
    return raw
def admission(args):
    root=Path(args.source);need(root.is_absolute() and root.resolve()==root,"Canonical source")
    mf=read(root/"SOURCE_MANIFEST.json",65536)
    need(desc(mf)["sha256"]==args.source_manifest_sha256,"Frozen source identity")
    value=parse(mf);need(value.get("schema")=="natural400.saved-range-window-source.v1","New read-only producer profile")
    members=value["members"]
    need(set(x.name for x in root.iterdir())==set(members)|{"SOURCE_MANIFEST.json"} and len(members)<=16,"Complete source closure")
    originals={}
    for name,pin in members.items():
        need(re.fullmatch(r"[A-Za-z0-9_]+[.][A-Za-z0-9_]+",name),"Frozen source filename")
        raw=read(root/name,1024*1024);need(desc(raw)==pin,"Source words differ")
        originals[name]=raw
    originals["SOURCE_MANIFEST.json"]=mf
    need(Path(__file__).resolve()==root/"run_saved_window.py" and desc(originals["fresh_io.py"])["sha256"]==IO_SHA,
         "Actual admitted runner and original IO")
    pub_raw=read(args.publication,262144);need(desc(pub_raw)["sha256"]==args.publication_sha256,"Publication bytes")
    pub=parse(pub_raw)
    need(pub.get("schema")=="natural400.saved-range-window-publication.v1"
         and pub.get("repository")=="TrillionniumFoundation/hepta-private-ci"
         and pub.get("commit")==args.published_commit and re.fullmatch("[0-9a-f]{40}",args.published_commit)
         and re.fullmatch("[0-9a-f]{40}",pub.get("tree",""))
         and pub.get("source_manifest_sha256")==args.source_manifest_sha256
         and pub.get("all_source_paths_verified") is True
         and pub.get("source_files")=={k:desc(v) for k,v in originals.items()},"Real complete new source publication")
    raw=read(args.input_binding,262144);need(desc(raw)["sha256"]==args.input_binding_sha256,"Root original-input authorization")
    inputs=parse(raw);need(inputs==parse(originals["FROZEN_INPUTS.json"]),"Exact fixed failed input; no path or pin substitution")
    py=inputs["postprocessor_base_python"]
    need(sys.version_info[:3]==(3,12,3) and sys.implementation.name=="cpython"
         and str(Path(sys.executable).resolve())==py["path"]
         and desc(read(py["path"],16*1024*1024))=={k:py[k] for k in ("bytes","sha256")},"Bounded stdlib postprocessor executable")
    spec=importlib.util.spec_from_file_location("fresh_io",root/"fresh_io.py")
    io=importlib.util.module_from_spec(spec);sys.modules["fresh_io"]=io;spec.loader.exec_module(io)
    return originals,io,pub_raw,raw,inputs
def audit(event,args):
    if event.startswith("socket.") or event.startswith("urllib.") or event in ("subprocess.Popen","os.system","os.posix_spawn","os.fork","ctypes.dlopen"):
        raise RuntimeError("No network, child process, codec or dynamic loader in saved readback")
    if event=="import" and args and str(args[0]).split(".")[0] in ("av","numpy","torch","transformers","neural_media_codecs","epic_media_windows","fresh_private_window"):
        raise RuntimeError("Saved readback never imports a codec, selector or model")
def tool_value(raw):
    if "content" not in raw:return raw
    need(raw.get("isError") is not True,"Original normal tool error")
    texts=[v["text"] for v in raw["content"] if v.get("type")=="text"]
    need(len(texts)==1,"One unabridged original tool payload")
    return parse(texts[0])
def normal_failed(handoff,expected):
    need(handoff["schema"]=="natural400.range-v2-failed-after-complete-window-handoff.v1"
         and handoff["original_status"]=="FAILED" and handoff["is_successful_qualification"] is False,
         "Keep original operation failed")
    terminal=tool_value(handoff["normal"]["terminal"]);logs=tool_value(handoff["normal"]["logs"])
    need(terminal["job_id"]==expected["original_job_id"]==logs["job_id"]
         and terminal["state"]=="failed" and terminal["exit_code"]==1
         and terminal["timed_out"] is False and terminal["cancelled"] is False
         and terminal["output_complete"] is True and terminal["output_durable"] is True
         and terminal["log_truncated"]=={"stdout":False,"stderr":False}
         and terminal["log_errors"]=={"stdout":None,"stderr":None},"Actual complete failed normal terminal")
    for name in ("stdout","stderr"):
        s=logs[name];raw=bytes.fromhex(s["bytes_hex"])
        need(s["offset"]==0 and s["eof"] is True and s["next_offset"]==s["size"]==len(raw)
             and raw.decode("utf8")==s["text"]
             and terminal["log_bytes"][name]=={"seen":len(raw),"stored":len(raw)}
             and terminal["log_synced"][name] is True,"Complete original normal byte streams")
    need(logs["stdout"]["size"]==0 and logs["stderr"]["size"]==1258,"Pinned original normal stream sizes")
    return {"original_job_id":terminal["job_id"],"state":"failed","exit_code":1,"complete":True,"durable":True}
def verify_archive(inputs,out,io):
    root=Path(inputs["original_root"]);archive=inputs["original_archive"]
    zip_raw=read(archive["path"],256*1024*1024)
    need(desc(zip_raw)=={k:archive[k] for k in ("bytes","sha256")},"Exact complete original failed ZIP")
    mf_raw=read(root/"FILE_MANIFEST.json",2*1024*1024)
    need(desc(mf_raw)==inputs["original_files"]["FILE_MANIFEST.json"],"Root-pinned original member manifest")
    mf=parse(mf_raw);members=mf["members"]
    need(mf["schema"]=="natural400.single-range-archive.v1" and len(members)==728
         and sum(v["bytes"] for v in members.values())<=240*1024*1024,"Complete bounded original archive membership")
    expected={**members,"FILE_MANIFEST.json":desc(mf_raw)}
    import io as stdio
    verified={}
    with zipfile.ZipFile(stdio.BytesIO(zip_raw)) as z:
        infos=z.infolist()
        need(len(infos)==729 and len({x.filename for x in infos})==729 and set(z.namelist())==set(expected),
             "No duplicate, added, missing or inferred ZIP members")
        for info in infos:
            out.check()
            name=info.filename;pin=expected[name]
            need(not name.startswith("/") and all(x not in ("",".","..") for x in name.split("/"))
                 and not info.is_dir() and not stat.S_ISLNK(info.external_attr>>16)
                 and info.file_size==pin["bytes"]<=64*1024*1024,"Canonical bounded ZIP member")
            data=z.read(name)
            need(desc(data)==pin and read(io.relative(root,name),64*1024*1024)==data,
                 "Original ZIP CRC/EOF/SHA and current retained file words")
            verified[name]=pin
    for name,pin in inputs["original_files"].items():
        out.check();need(desc(read(io.relative(root,name),64*1024*1024))==pin,"All root-pinned controls and result")
    receipt=parse(read(root/"ARCHIVE_RECEIPT.json",65536))
    need(receipt==archive and receipt["all_member_SHA_CRC_EOF"] is True,"Actual frozen outer archive receipt")
    source=root/"source";sraw=read(source/"SOURCE_MANIFEST.json",65536);sm=parse(sraw)
    need(desc(sraw)["sha256"]==inputs["original_source_manifest_sha256"]
         and sm["schema"]=="natural400.single-range-window-source.v2","Exact original source manifest")
    originals={}
    for name,pin in sm["members"].items():
        out.check();data=read(io.relative(source,name),1024*1024);need(desc(data)==pin,"Exact original frozen source")
        originals[name]=data
    originals["SOURCE_MANIFEST.json"]=sraw
    after=parse(read(root/"science"/"SOURCE_AFTER.json",65536))
    need(after["same"] is True and after["files"]=={k:desc(v) for k,v in originals.items()},"Original tested source still same")
    pub_raw=read(root/"PUBLICATION.original.json",262144);pub=parse(pub_raw)
    input_raw=read(root/"INPUT_BINDING.original.json",262144)
    need(desc(pub_raw)["sha256"]==inputs["original_publication_sha256"]
         and desc(input_raw)["sha256"]==inputs["original_input_binding_sha256"]
         and pub["commit"]==inputs["original_source_commit"]
         and pub["source_manifest_sha256"]==inputs["original_source_manifest_sha256"]
         and pub["all_source_paths_verified"] is True
         and pub["source_files"]=={k:desc(v) for k,v in originals.items()},"Original actual Git/input closure")
    process=parse(read(root/"PROCESS.json",262144));outer=parse(read(root/"OUTER_RESULT.json",65536))
    need(process["exit_code"]==1 and process["timed_out"] is False and outer["validation"] is None
         and outer["error"]=={"class":"RuntimeError","message":"Original first child did not complete"},
         "Original unexecuted validator and failed outer retained")
    for n in ("stdout","stderr"):
        need(desc(read(root/(n+".original"),2*1024*1024))==process[n],"Original child log identity")
    out.put("prior/FILE_MANIFEST.original.json",mf_raw)
    for name in ("PROCESS.json","OUTER_RESULT.json","ARCHIVE_RECEIPT.json","science/FAILURE.json",
                 "science/CHILD_RESULT.json","science/SOURCE_AFTER.json","science/window/RESULT.json",
                 "science/window/NATIVE_FILES_BEFORE.json","science/window/NATIVE_FILES_AFTER.json"):
        out.put("prior/"+name,read(io.relative(root,name),8*1024*1024))
    report={"original_archive":archive,"all_729_original_members_SHA_CRC_EOF_and_current_files":True,
            "original_source_members_including_manifest":len(originals),"original_source_commit":inputs["original_source_commit"],
            "original_outer_status":"FAILED","original_outer_validation":None,"new_models":0,"new_codecs":0}
    out.json("ARCHIVE_READBACK.json",report)
    return root,report
def export(science,result,source_identity,out,io):
    window=science/"window"
    observed_raw=io.checked(window,result["public_observations"],8*1024*1024)
    private_raw=io.checked(window,result["private_targets"],8*1024*1024)
    observed=parse(observed_raw);private=parse(private_raw)
    out.put("prior/OBSERVED_MANIFEST.original.json",observed_raw)
    for item in observed["inputs"]+private["targets"]:
        raw=io.checked(window,item,32768)
        record=out.put(item["name"],raw)
        need(record==item,"Original exact observed/private payload copy")
    private_record=out.put("private/TARGET_RETURN.original.json",private_raw)
    new={"schema":"natural400.saved-ranged-observation.v1","episode_id":"P25_05","inputs":observed["inputs"],
         "private_target_commitment":desc(private_raw)["sha256"],
         "preparation_identity":source_identity,"original_preparation_identity":observed["preparation_identity"],
         "original_observed_manifest":desc(observed_raw),"original_result":desc(io.stable(window/"RESULT.json",8*1024*1024)),
         "original_operation_status":"FAILED","new_saved_data_admission":True,
         "annotations_or_target_paths_in_manifest":False,
         "transport_scope":"Original HTTPS/strong ETag/206 fragments; whole publisher MP4 MD5 unverified",
         "source_selection_sha256":observed["source_selection_sha256"],"new_foundation_forwards":0}
    public_record=out.json("public/OBSERVED_MANIFEST.json",new)
    return {"public_observations":public_record,"private_original_target_return":private_record,
            "original_payload_bytes_unchanged":True,"new_producer_schema":new["schema"]}
def archive_output(out,io):
    root=out.root;members={}
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink(),"No output symlink")
        if path.is_file():members[path.relative_to(root).as_posix()]=desc(io.stable(path,64*1024*1024))
    need(len(members)<=256 and sum(v["bytes"] for v in members.values())<=32*1024*1024,"Small complete postprocessing archive")
    mf=io.write(root/"FILE_MANIFEST.json",canonical({"schema":"natural400.saved-range-admission-archive.v1","members":members}))
    members["FILE_MANIFEST.json"]=mf
    target=Path(str(root)+".original.zip")
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(members):z.writestr(name,io.stable(io.relative(root,name),64*1024*1024))
    need(target.stat().st_size<=40*1024*1024,"Frozen readback ZIP cap")
    with zipfile.ZipFile(target) as z:
        need(len(z.infolist())==len(members) and set(z.namelist())==set(members),"Complete new archive")
        for name,pin in members.items():need(desc(z.read(name))==pin,"New archive SHA/CRC/EOF")
    raw=io.stable(target,40*1024*1024)
    return {"path":str(target),**desc(raw),"members":len(members),"all_SHA_CRC_EOF":True,"original_V2_failed_unchanged":True}
def main():
    p=argparse.ArgumentParser()
    for name in ("source","source-manifest-sha256","publication","publication-sha256","published-commit",
                 "input-binding","input-binding-sha256","output"):p.add_argument("--"+name,required=True)
    args=p.parse_args();originals,io,pub_raw,input_raw,inputs=admission(args)
    resource.setrlimit(resource.RLIMIT_CPU,(120,130));resource.setrlimit(resource.RLIMIT_AS,(768*1024**2,768*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024**2,64*1024**2));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    sys.addaudithook(audit)
    out=io.Output(args.output,180,32*1024*1024)
    primary=None;result=None;arch=None
    try:
        for name,raw in originals.items():out.put("source/"+name,raw)
        out.put("PUBLICATION.original.json",pub_raw);out.put("INPUT_BINDING.original.json",input_raw)
        handoff_pin=inputs["failed_handoff"];handoff_raw=read(handoff_pin["path"],65536)
        need(desc(handoff_raw)=={k:handoff_pin[k] for k in ("bytes","sha256")},"Actual complete failed-operation handoff")
        out.put("PRIOR_FAILED_HANDOFF.original.json",handoff_raw)
        normal=normal_failed(parse(handoff_raw),inputs);out.json("ORIGINAL_NORMAL_TERMINAL_READBACK.json",normal)
        root,archive=verify_archive(inputs,out,io)
        sys.path.insert(0,args.source)
        from window_validation import validate
        from capture_validation import validate as validate_captures
        from environment_validation import verify
        window=validate(root/"science",io,"window");out.json("SAVED_WINDOW_READBACK.json",window)
        captures=validate_captures(root/"science");out.json("CAPTURE_READBACK.json",captures)
        environment=verify(root/"science",parse(originals["NATIVE_EXTENSION.json"]),out,out.check)
        identity={"source_profile":"natural400.saved-range-window-source.v1",
            "source_manifest_sha256":args.source_manifest_sha256,"source_commit":args.published_commit,
            "publication_sha256":args.publication_sha256,"input_binding_sha256":args.input_binding_sha256}
        original_result=parse(read(root/"science"/"window"/"RESULT.json",8*1024*1024))
        exported=export(root/"science",original_result,identity,out,io)
        result={"schema":"natural400.saved-range-window-admission-result.v1","complete":True,
            "source":identity,"original_source_status":"FAILED","original_qualification_relabelled":False,
            "original_normal":normal,"archive_readback":archive,"saved_window":window,"saved_captures":captures,
            "new_environment_domain":environment,"exported":exported,
            "new_media_GETs":0,"new_container_opens":0,"new_codec_calls":0,"new_selector_calls":0,
            "new_encoder_model_training_calls":0,"whole_original_MP4_MD5_verified":False}
        out.json("RESULT.json",result)
    except BaseException as exc:
        primary=exc
        try:out.json("FAILURE.json",{"class":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc(),
             "new_model_or_codec_calls":0,"original_operation_remains_failed":True})
        except BaseException as other:exc.add_note("Additional retained error: "+repr(other))
    finally:
        try:
            after={name:desc(read(Path(args.source)/name,1024*1024)) for name in originals}
            same=after=={name:desc(raw) for name,raw in originals.items()}
            out.json("SOURCE_AFTER.json",{"same":same,"members":after})
            need(same,"New source changed")
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Source-after failure: "+repr(exc))
        try:out.finish("PASSED" if primary is None else "FAILED",
                       None if primary is None else {"class":type(primary).__name__,"message":str(primary)})
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Final output failure: "+repr(exc))
        try:
            arch=archive_output(out,io);io.write(out.root/"ARCHIVE_RECEIPT.json",canonical(arch))
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Archive failure: "+repr(exc))
            try:io.write(out.root/"FINALIZATION_FAILURE.json",canonical({"error":repr(exc)}))
            except BaseException:pass
    if primary is not None:raise primary
    print(json.dumps({"complete_saved_window_admission":True,"original_V2_status":"FAILED","new_media_GETs":0,
          "new_codec_calls":0,"archive":arch},sort_keys=True))
if __name__=="__main__":main()
