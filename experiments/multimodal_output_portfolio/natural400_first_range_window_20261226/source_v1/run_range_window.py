"""Two explicit roles: private original CSV recovery, then one pinned Range window."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import resource
import shutil
import stat
import subprocess
import sys
import time
import traceback
import zipfile

IO_SHA="cea1eaa283138a7c9ab484730b1b1c0b71fdd79a48beb88e1dac6072dd272ca4"
RAW_CAP=192*1024*1024
ZIP_CAP=256*1024*1024

def desc(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def parse(raw):
    def pairs(xs):
        out={}
        for k,v in xs:
            if k in out:raise ValueError("Duplicate JSON key")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("Nonfinite JSON")))
def read(path,cap):
    p=Path(path)
    if not p.is_absolute() or any(x.is_symlink() for x in (p,*p.parents)):raise ValueError("Absolute nonsymlink original")
    with p.open("rb") as h:
        a=os.fstat(h.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError("Bounded regular file")
        raw=h.read(cap+1);b=os.fstat(h.fileno())
    token=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    if token(a)!=token(b) or len(raw)!=a.st_size:raise ValueError("Original file changed")
    return raw

def source_admission(args):
    root=Path(args.source)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError("Canonical frozen source")
    mf=read(root/"SOURCE_MANIFEST.json",65536)
    if desc(mf)["sha256"]!=args.source_manifest_sha256:raise ValueError("Source manifest pin")
    value=parse(mf)
    if value.get("schema")!="natural400.single-range-window-source.v1":raise ValueError("Source profile")
    members=value["members"]
    if not 10<=len(members)<=32 or set(p.name for p in root.iterdir())!=set(members)|{"SOURCE_MANIFEST.json"}:
        raise ValueError("Exact complete source directory")
    originals={}
    for name,pin in members.items():
        if not re.fullmatch(r"[A-Za-z0-9_]+[.][A-Za-z0-9_]+",name):raise ValueError("Frozen filename")
        raw=read(root/name,1024*1024)
        if desc(raw)!=pin:raise ValueError("Source differs: "+name)
        originals[name]=raw
    originals["SOURCE_MANIFEST.json"]=mf
    if sum(map(len,originals.values()))>2*1024*1024:raise ValueError("Small source closure")
    if desc(originals["fresh_io.py"])["sha256"]!=IO_SHA:raise ValueError("Original checked IO helper")
    if Path(__file__).resolve()!=root/"run_range_window.py":raise ValueError("Execute admitted entry")
    spec=importlib.util.spec_from_file_location("fresh_io",root/"fresh_io.py")
    io=importlib.util.module_from_spec(spec);sys.modules["fresh_io"]=io;spec.loader.exec_module(io)
    pub_raw=read(args.publication,262144)
    if desc(pub_raw)["sha256"]!=args.publication_sha256:raise ValueError("Actual source publication bytes")
    pub=parse(pub_raw)
    if (pub.get("schema")!="natural400.single-range-window-publication.v1"
        or pub.get("repository")!="TrillionniumFoundation/hepta-private-ci"
        or pub.get("commit")!=args.published_commit or not re.fullmatch("[0-9a-f]{40}",args.published_commit)
        or not re.fullmatch("[0-9a-f]{40}",pub.get("tree",""))
        or pub.get("source_manifest_sha256")!=args.source_manifest_sha256
        or pub.get("all_source_paths_verified") is not True
        or pub.get("source_files")!={k:desc(v) for k,v in originals.items()}):
        raise ValueError("Actual root publication provenance")
    binding_raw=read(args.input_binding,262144)
    if desc(binding_raw)["sha256"]!=args.input_binding_sha256:raise ValueError("Actual root input binding")
    return originals,io,pub_raw,pub,binding_raw

def child(args,originals,io,pub_raw,pub,binding_raw):
    if args.role=="annotations":return annotation_child(args,originals,io,pub_raw,pub,binding_raw)
    root=Path(args.output)
    root.mkdir(mode=0o700)
    primary=None;result=None;out=None
    sys.path.insert(0,args.source)
    try:
        io.write(root/"PUBLICATION.original.json",pub_raw)
        io.write(root/"INPUT_BINDING.original.json",binding_raw)
        from range_pure_cases import run as pure_run
        pure=pure_run(root/"pure8")
        io.write(root/"PURE_RESULT.json",canonical(pure))
        if pure.get("passed") is not True or len(pure["cases"])!=8 or pure["network_calls"]!=0:
            raise ValueError("All eight pure cases before original inputs/GET")
        out=io.Output(root/"window",360,RAW_CAP)
        out.json("SOURCE_ADMISSION.json",{"source_manifest_sha256":args.source_manifest_sha256,
            "files":{k:desc(v) for k,v in originals.items()},"publication":pub,
            "input_binding_sha256":args.input_binding_sha256,"pure8_passed":True})
        from range_runtime import input_binding,environment,checked,verify_files,verify_native
        binding=input_binding(binding_raw,args.input_binding_sha256)
        av,np,env=environment(binding,originals["CODEC_INSTALL_PLAN.json"],out)
        annotation_raws={}
        for split in ("train","validation"):
            out.check()
            raw=checked(binding["annotations"][split],10*1024*1024)
            # Original complete bytes are retained before the window selector sees them.
            out.put("private/annotations/"+split+".csv",raw)
            annotation_raws[split]=raw
        import neural_media_codecs as codec
        from range_window_once import run
        result=run(originals["SELECTED_METADATA.json"],originals["PRIOR_HEAD_original.json"],
                   annotation_raws,av=av,np=np,codec=codec,output=out,
                   producer_identity={"source_profile":"natural400.single-range-window-source.v1",
                       "source_manifest_sha256":args.source_manifest_sha256,"source_commit":args.published_commit,
                       "publication_sha256":args.publication_sha256,"input_binding_sha256":args.input_binding_sha256})
        if not result["complete"]:raise ValueError("Complete one-window return")
        after=verify_files(env["codec_environment"])
        native_after=verify_native(env["codec_environment"],out,"AFTER")
        out.json("ENVIRONMENT_AFTER.json",{"complete_same_inventory":after,"native_after":native_after,
            "actual_environment":env})
    except BaseException as exc:
        primary=exc
        try:io.write(root/"FAILURE.json",canonical({"class":type(exc).__name__,"message":str(exc),
            "traceback":traceback.format_exc(),"returned_complete_result":result is not None}))
        except BaseException as other:exc.add_note("Additional failure retention: "+repr(other))
    finally:
        try:
            after={name:desc(read(Path(args.source)/name,1024*1024)) for name in originals}
            same=after=={name:desc(raw) for name,raw in originals.items()}
            io.write(root/"SOURCE_AFTER.json",canonical({"same":same,"files":after}))
            if not same:raise ValueError("Source changed")
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional source after: "+repr(exc))
        if out is not None:
            try:out.finish("PASSED" if primary is None else "FAILED",
                           None if primary is None else {"class":type(primary).__name__,"message":str(primary)})
            except BaseException as exc:
                if primary is None:primary=exc
                else:primary.add_note("Additional output finalization: "+repr(exc))
        try:io.write(root/"CHILD_RESULT.json",canonical({"passed":primary is None,
            "complete_window_returned":result is not None,"pure8_path":"PURE_RESULT.json",
            "error":None if primary is None else {"class":type(primary).__name__,"message":str(primary)},
            "new_encoder_calls":0,"new_model_calls":0}))
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional child result: "+repr(exc))
    if primary is not None:raise primary
    print(json.dumps({"complete_window":True,"episode_id":"P25_05","GETs":len(result["cache"]["GET_attempts"]),
        "partial_source_bytes":result["cache"]["committed_bytes"],"full_media_MD5_verified":False},sort_keys=True))
    return 0

def child_limits(role):
    resource.setrlimit(resource.RLIMIT_CPU,(60,70) if role=="annotations" else (180,190))
    limit=512*1024**2 if role=="annotations" else 2*1024**3
    resource.setrlimit(resource.RLIMIT_AS,(limit,limit))
    resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024**2,64*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))

def validate(root,io,role):
    if role=="annotations":return validate_annotations(root,io)
    if (root/"FAILURE.json").exists():raise ValueError("Original child failed")
    child_result=io.parse(io.stable(root/"CHILD_RESULT.json",1024*1024))
    if child_result.get("passed") is not True or child_result.get("error") is not None:raise ValueError("Child complete result")
    pure=io.parse(io.stable(root/"PURE_RESULT.json",8*1024*1024))
    if pure.get("passed") is not True or len(pure["cases"])!=8 or pure["network_calls"]!=0 or pure["fake_GET_calls"]!=8:
        raise ValueError("Fixed complete pure eight")
    window=root/"window"
    result=io.parse(io.stable(window/"RESULT.json",8*1024*1024))
    process=io.parse(io.stable(window/"PROCESS.json",16*1024*1024))
    index=io.parse(io.stable(window/"OUTPUT_INDEX.json",16*1024*1024))
    prefix=io.parse(io.stable(window/"ACTUAL_PREFIX.json",8*1024*1024))
    if (result.get("schema")!="natural400.single-range-window-result.v1" or result.get("complete") is not True
        or result.get("episode_id")!="P25_05" or result.get("actual_media_windows_extracted")!=1
        or result.get("original_private_windows_returned")!=16
        or result.get("container_opens_attempted")!=2 or result.get("container_opens_returned")!=2
        or result.get("codec_decode_attempted")!=8 or result.get("codec_decode_returned")!=8
        or result.get("new_encoder_calls")!=0 or result.get("model_or_training_calls")!=0
        or result.get("whole_source_MD5_unverified") is not True):
        raise ValueError("Exact first-window scope and counts")
    if (prefix["error"] is not None or prefix["extract_returned"] is not True
        or process["status"]!="PASSED" or process["error"] is not None or process["pending"] is not None
        or process["finalization_errors"] or index["finalization_errors"]):
        raise ValueError("Preservation/close/finalization incomplete")
    cache=prefix["cache"]
    if (cache["failed"] is not None or not 1<=len(cache["GET_attempts"])<=64
        or len(cache["complete_blocks"])!=len(cache["GET_attempts"])
        or cache["committed_bytes"]>64*1024*1024 or cache["body_bytes_written"]!=cache["committed_bytes"]
        or cache["body_bytes_observed"]!=cache["committed_bytes"]):
        raise ValueError("Exact bounded complete Range prefix")
    if (cache["io_reads_attempted"]!=cache["io_reads_computed"] or cache["io_reads_computed"]!=cache["io_reads_retained"]
        or cache["io_seeks_attempted"]!=cache["io_seeks_retained"]):
        raise ValueError("All virtual IO returns retained")
    seen=set()
    for record in index["members"]:
        if record["name"] in seen:raise ValueError("Duplicate retained name")
        seen.add(record["name"]);io.checked(window,record,16*1024*1024)
    if index["process"]!=desc(io.stable(window/"PROCESS.json",16*1024*1024)):
        raise ValueError("Actual process binding")
    for block in cache["complete_blocks"]:
        raw=io.stable(io.relative(window,block["name"]),1024*1024)
        if desc(raw)!={k:block[k] for k in ("bytes","sha256")}:raise ValueError("Original partial source bytes")
    for kind in ("public_observations","private_targets"):
        record=result[kind]
        value=io.parse(io.checked(window,record,8*1024*1024))
        if kind=="public_observations":
            if (len(value["inputs"])!=4 or value["annotations_or_target_paths_in_manifest"] is not False
                or value["preparation_identity"]!=result["producer_identity"]):
                raise ValueError("Four observed-only payloads")
            for item in value["inputs"]:io.checked(window,item,1024*1024)
        else:
            if len(value["targets"])!=4:raise ValueError("Four complete private targets")
            for item in value["targets"]:io.checked(window,item,1024*1024)
    return {"complete":True,"episode_id":"P25_05","actual_GETs":len(cache["GET_attempts"]),
            "partial_source_bytes":cache["committed_bytes"],"pure_cases":8,"source_full_MD5_unverified":True,
            "window_result":desc(io.stable(window/"RESULT.json",8*1024*1024))}

def archive(root,io):
    members={}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():raise ValueError("No archive symlink")
        if path.is_file():members[path.relative_to(root).as_posix()]=desc(io.stable(path,64*1024*1024))
    if len(members)>40000 or sum(v["bytes"] for v in members.values())>240*1024*1024:
        raise ValueError("Bounded complete archival payload")
    mf=io.write(root/"FILE_MANIFEST.json",canonical({"schema":"natural400.single-range-archive.v1","members":members}))
    members["FILE_MANIFEST.json"]=mf
    target=Path(str(root)+".original.zip")
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(members):z.writestr(name,io.stable(io.relative(root,name),64*1024*1024))
    if target.stat().st_size>ZIP_CAP:raise ValueError("Frozen complete ZIP cap")
    with zipfile.ZipFile(target) as z:
        if len(z.infolist())!=len(members) or set(z.namelist())!=set(members):raise ValueError("Exact archive membership")
        for name,pin in members.items():
            if desc(z.read(name))!=pin:raise ValueError("Original ZIP SHA/CRC/EOF")
    h=hashlib.sha256();n=0
    with target.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1048576),b""):h.update(chunk);n+=len(chunk)
    return {"path":str(target),"bytes":n,"sha256":h.hexdigest(),"members":len(members),
            "all_member_SHA_CRC_EOF":True,"private_originals_included":True}

def outer(args,originals,io,pub_raw,pub,binding_raw):
    root=Path(args.output)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError("Canonical owned output")
    if shutil.disk_usage(root.parent).free<1024**3:raise ValueError("One GiB original-preservation space")
    root.mkdir(mode=0o700)
    primary=None;terminal=None;verified=None;arch=None
    try:
        (root/"source").mkdir(mode=0o700)
        for name,raw in originals.items():io.write(root/"source"/name,raw)
        io.write(root/"PUBLICATION.original.json",pub_raw)
        io.write(root/"INPUT_BINDING.original.json",binding_raw)
        command=[sys.executable,"-I","-B",str(root/"source"/"run_range_window.py"),"--child","--role",args.role,
                 "--source",str(root/"source"),"--source-manifest-sha256",args.source_manifest_sha256,
                 "--publication",str(root/"PUBLICATION.original.json"),"--publication-sha256",args.publication_sha256,
                 "--published-commit",args.published_commit,"--input-binding",str(root/"INPUT_BINDING.original.json"),
                 "--input-binding-sha256",args.input_binding_sha256,"--output",str(root/"science")]
        wait_seconds=240 if args.role=="annotations" else 420
        normal_seconds=300 if args.role=="annotations" else 480
        io.write(root/"REQUEST.json",canonical({"command":command,"role":args.role,"child_wait_seconds":wait_seconds,
            "normal_timeout_seconds":normal_seconds,"source_manifest_sha256":args.source_manifest_sha256,
            "input_binding_sha256":args.input_binding_sha256,"no_retry":True}))
        started=time.monotonic();killed=False
        with (root/"stdout.original").open("xb") as out,(root/"stderr.original").open("xb") as err:
            process=subprocess.Popen(command,cwd=root,stdin=subprocess.DEVNULL,stdout=out,stderr=err,
                                     preexec_fn=lambda:child_limits(args.role))
            try:code=process.wait(timeout=wait_seconds)
            except subprocess.TimeoutExpired:
                killed=True;process.kill();code=process.wait()
            out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
        terminal={"command":command,"exit_code":code,"timed_out":killed,
                  "wall_seconds":time.monotonic()-started,"stdout":desc(io.stable(root/"stdout.original",64*1024*1024)),
                  "stderr":desc(io.stable(root/"stderr.original",64*1024*1024)),
                  "normal_operator_complete_durable_exit0_separately_required":True}
        io.write(root/"PROCESS.json",canonical(terminal))
        if killed or code!=0:raise RuntimeError("Original first child did not complete")
        sys.path.insert(0,str(root/"source"))
        verified=validate(root/"science",io,args.role)
        io.write(root/"READBACK.json",canonical(verified))
    except BaseException as exc:
        primary=exc
        try:io.write(root/"OUTER_FAILURE.json",canonical({"class":type(exc).__name__,"message":str(exc),
            "traceback":traceback.format_exc(),"terminal":terminal}))
        except BaseException as other:exc.add_note("Additional outer failure capture: "+repr(other))
    finally:
        try:io.write(root/"OUTER_RESULT.json",canonical({"validation":verified,
             "error":None if primary is None else {"class":type(primary).__name__,"message":str(primary)},
             "archive_and_normal_terminal_still_required":True}))
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional outer-result finalization: "+repr(exc))
        try:
            arch=archive(root,io)
            io.write(root/"ARCHIVE_RECEIPT.json",canonical(arch))
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional archival failure: "+repr(exc))
            try:io.write(root/"FINALIZATION_FAILURE.json",canonical({"error":repr(exc)}))
            except BaseException:pass
    if primary is not None:raise primary
    print(json.dumps({"validation":verified,"archive":arch},sort_keys=True))
    return 0

def annotation_child(args,originals,io,pub_raw,pub,binding_raw):
    root=Path(args.output);root.mkdir(mode=0o700)
    primary=None;result=None;out=None
    sys.path.insert(0,args.source)
    try:
        io.write(root/"PUBLICATION.original.json",pub_raw)
        io.write(root/"INPUT_BINDING.original.json",binding_raw)
        plan=io.parse(originals["CODEC_INSTALL_PLAN.json"])
        actual=desc(io.stable(Path(sys.executable),32*1024*1024))
        if (sys.version_info[:3]!=(3,12,3) or sys.implementation.name!="cpython"
            or str(Path(sys.executable).resolve())!=plan["base_python"]["path"]
            or actual!={k:plan["base_python"][k] for k in ("bytes","sha256")}):
            raise ValueError("Exact base Python for private original recovery")
        out=io.Output(root/"annotations",180,32*1024*1024)
        out.json("SOURCE_ADMISSION.json",{"source_manifest_sha256":args.source_manifest_sha256,
            "files":{k:desc(v) for k,v in originals.items()},"publication":pub,
            "input_binding_sha256":args.input_binding_sha256,"actual_python":actual})
        from recover_annotations import recover
        result=recover(originals["ANNOTATION_RECOVERY_PLAN.json"],binding_raw,out)
        # recover retained its complete result before any outer assertion.
        if result.get("complete") is not True:raise ValueError("Two complete original CSV returns")
    except BaseException as exc:
        primary=exc
        try:io.write(root/"FAILURE.json",canonical({"class":type(exc).__name__,"message":str(exc),
            "traceback":traceback.format_exc(),"returned_complete_result":result is not None}))
        except BaseException as other:exc.add_note("Additional failure retention: "+repr(other))
    finally:
        try:
            after={name:desc(read(Path(args.source)/name,1024*1024)) for name in originals}
            same=after=={name:desc(raw) for name,raw in originals.items()}
            io.write(root/"SOURCE_AFTER.json",canonical({"same":same,"files":after}))
            if not same:raise ValueError("Source changed")
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional source after: "+repr(exc))
        if out is not None:
            try:out.finish("PASSED" if primary is None else "FAILED",
                           None if primary is None else {"class":type(primary).__name__,"message":str(primary)})
            except BaseException as exc:
                if primary is None:primary=exc
                else:primary.add_note("Additional output finalization: "+repr(exc))
        try:io.write(root/"CHILD_RESULT.json",canonical({"passed":primary is None,
            "role":"annotations","complete_originals_returned":result is not None,
            "error":None if primary is None else {"class":type(primary).__name__,"message":str(primary)},
            "new_media_GETs":0,"annotation_parse_calls":0,"new_encoder_calls":0,"new_model_calls":0}))
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional child result: "+repr(exc))
    if primary is not None:raise primary
    print(json.dumps({"original_private_CSVs":2,"GETs":2,"media_GETs":0,"CSV_parse_calls":0,
                      "private_bytes":sum(x["file"]["bytes"] for x in result["originals"])},sort_keys=True))
    return 0

def validate_annotations(root,io):
    from recover_annotations import FIXED,PREFIX,REVISION
    if (root/"FAILURE.json").exists():raise ValueError("Original annotation child failed")
    child_result=io.parse(io.stable(root/"CHILD_RESULT.json",1024*1024))
    if (child_result.get("passed") is not True or child_result.get("error") is not None
        or child_result.get("role")!="annotations"):raise ValueError("Complete private recovery child")
    folder=root/"annotations"
    result=io.parse(io.stable(folder/"RESULT.json",1024*1024))
    process=io.parse(io.stable(folder/"PROCESS.json",4*1024*1024))
    index=io.parse(io.stable(folder/"OUTPUT_INDEX.json",4*1024*1024))
    prefix=io.parse(io.stable(folder/"ACTUAL_PREFIX.json",1024*1024))
    count=result["actual_counts"]
    if (result.get("schema")!="natural400.original-private-annotations-result.v1"
        or result.get("complete") is not True or result.get("official_commit")!=REVISION
        or count.get("GETs_attempted")!=2 or count.get("header_returns")!=2
        or count.get("complete_originals")!=2 or count.get("body_read_returns",0)<2
        or result.get("new_media_GETs")!=0 or result.get("annotation_parse_calls")!=0
        or result.get("encoder_model_training_calls")!=0 or result.get("retries")!=0
        or prefix.get("error") is not None or prefix.get("actual_counts")!=count
        or prefix.get("completed")!=result.get("originals")
        or process["status"]!="PASSED" or process["error"] is not None or process["pending"] is not None
        or process["finalization_errors"] or index["finalization_errors"]):
        raise ValueError("Complete original private recovery and preservation")
    if [x["split"] for x in result["originals"]]!=["train","validation"]:
        raise ValueError("Original fixed two-file order")
    for returned in result["originals"]:
        pin=FIXED[returned["split"]]
        if returned["url"]!=PREFIX+pin["filename"] or returned["git_blob"]!=pin["git_blob"]:
            raise ValueError("Original private source identity")
        raw=io.checked(folder,returned["file"],10*1024*1024)
        if (desc(raw)!={k:pin[k] for k in ("bytes","sha256")}
            or hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=pin["git_blob"]):
            raise ValueError("Full original private CSV SHA256/Git identity")
    seen=set()
    for record in index["members"]:
        if record["name"] in seen:raise ValueError("Duplicate retained name")
        seen.add(record["name"]);io.checked(folder,record,10*1024*1024)
    if index["process"]!=desc(io.stable(folder/"PROCESS.json",4*1024*1024)):
        raise ValueError("Original process descriptor")
    return {"complete":True,"role":"annotations","GETs":2,"complete_originals":2,
            "private_annotation_bytes":9600870,"CSV_parse_calls":0,"media_GETs":0,
            "result":desc(io.stable(folder/"RESULT.json",1024*1024))}

def main():
    parser=argparse.ArgumentParser()
    for name in ("source","source-manifest-sha256","publication","publication-sha256",
                 "published-commit","input-binding","input-binding-sha256","output"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--child",action="store_true")
    parser.add_argument("--role",choices=("annotations","window"),required=True)
    args=parser.parse_args()
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        if os.environ.get(name)!="1":raise ValueError("Explicit single-thread operator environment")
    originals,io,pub_raw,pub,binding_raw=source_admission(args)
    return child(args,originals,io,pub_raw,pub,binding_raw) if args.child else outer(args,originals,io,pub_raw,pub,binding_raw)
if __name__=="__main__":raise SystemExit(main())
