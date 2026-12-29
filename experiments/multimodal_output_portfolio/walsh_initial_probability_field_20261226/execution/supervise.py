"""One published source snapshot; bounded child; preserve failure and archive."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import selectors
import shutil
import stat
import subprocess
import sys
import time
import traceback
import zipfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from walsh_io import save,write,sha,record,source_manifest,inventory

TOTAL_ORIGINAL=128<<20
ARCHIVE_CAP=128<<20
LOG_CAP=1<<20

def executor_identity(expected):
    raw=(HERE/"EXECUTOR_MANIFEST.json").read_bytes()
    if sha(raw)!=expected:raise ValueError("Exact executor manifest")
    rows=json.loads(raw)["files"]
    actual={p.relative_to(HERE).as_posix() for p in HERE.rglob("*") if p.is_file()}
    if actual!=set(rows)|{"EXECUTOR_MANIFEST.json"}:raise ValueError("Exact executor closure")
    for name,wanted in rows.items():
        p=Path(name)
        if p.is_absolute() or ".." in p.parts or p.as_posix()!=name:raise ValueError("Executor member path")
        if record(HERE/name,cap=1<<20)!=wanted:raise ValueError("Executor member differs")
    return rows

def bounded_child(command,cwd,stdout_path,stderr_path):
    started=time.monotonic();deadline=started+120
    fdout=os.open(stdout_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    fderr=os.open(stderr_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    child=None;sel=selectors.DefaultSelector();failure=None;timed_out=False
    sizes={"stdout":0,"stderr":0};descriptors={"stdout":fdout,"stderr":fderr}
    try:
        child=subprocess.Popen(command,cwd=cwd,stdin=subprocess.DEVNULL,
               stdout=subprocess.PIPE,stderr=subprocess.PIPE,close_fds=True)
        for stream,label in ((child.stdout,"stdout"),(child.stderr,"stderr")):
            os.set_blocking(stream.fileno(),False);sel.register(stream,selectors.EVENT_READ,label)
        while sel.get_map():
            remaining=deadline-time.monotonic()
            if remaining<=0:
                timed_out=True;failure="120 second child wait exceeded"
                child.kill();break
            for key,_ in sel.select(min(.2,remaining)):
                block=os.read(key.fileobj.fileno(),65536)
                if not block:
                    sel.unregister(key.fileobj);key.fileobj.close();continue
                label=key.data
                if sizes[label]+len(block)>LOG_CAP:
                    failure="Declared actual stream cap";child.kill();break
                at=0
                while at<len(block):
                    n=os.write(descriptors[label],memoryview(block)[at:])
                    if not 0<n<=len(block)-at:raise OSError("Stream write made no progress")
                    at+=n;sizes[label]+=n
            if failure:break
        if child is not None and child.poll() is None:
            remaining=max(.001,deadline-time.monotonic())
            try:child.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                timed_out=True;failure="120 second child wait exceeded";child.kill();child.wait()
        if failure and child is not None:
            child.wait()
            # Preserve the final bounded tail after kill. Never restart.
            for key in list(sel.get_map().values()):
                while True:
                    try:block=os.read(key.fileobj.fileno(),65536)
                    except BlockingIOError:break
                    if not block:break
                    keep=block[:max(0,LOG_CAP-sizes[key.data])]
                    at=0
                    while at<len(keep):
                        n=os.write(descriptors[key.data],memoryview(keep)[at:])
                        if not 0<n<=len(keep)-at:raise OSError("Tail write made no progress")
                        at+=n;sizes[key.data]+=n
                    if len(keep)!=len(block):failure+="; stream tail truncated by cap"
                sel.unregister(key.fileobj);key.fileobj.close()
    except BaseException:
        if child is not None and child.poll() is None:child.kill();child.wait()
        raise
    finally:
        sel.close()
        for fd in (fdout,fderr):
            try:os.fsync(fd)
            finally:os.close(fd)
    return {"pid":None if child is None else child.pid,
      "returncode":None if child is None else child.returncode,"timed_out":timed_out,
      "transport_or_stream_error":failure,"wall_seconds":time.monotonic()-started,
      "stdout":record(stdout_path,cap=LOG_CAP),"stderr":record(stderr_path,cap=LOG_CAP)}

def archive_output(output,archive):
    rows=inventory(output);total=sum(r["bytes"] for r in rows.values())
    if total>TOTAL_ORIGINAL:raise ValueError("128 MiB aggregate original-output gate")
    with archive.open("xb") as file:
        with zipfile.ZipFile(file,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name in sorted(rows):z.write(output/name,name)
        file.flush();os.fsync(file.fileno())
    result=record(archive,cap=ARCHIVE_CAP)
    with zipfile.ZipFile(archive) as z:
        if z.namelist()!=sorted(rows):raise ValueError("Archive member identity/order")
        for info in z.infolist():
            if info.is_dir() or info.file_size!=rows[info.filename]["bytes"]:
                raise ValueError("Archive member size")
            raw=z.read(info.filename)
            if sha(raw)!=rows[info.filename]["sha256"]:raise ValueError("Archive member SHA/CRC")
    return {"path":str(archive),**result,"members":len(rows),"original_bytes":total,
            "all_member_SHA_and_CRC_readback":True}

def main():
    parser=argparse.ArgumentParser()
    for name in ("source","source-manifest","executor-manifest","commit","publication","output"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    if re.fullmatch(r"[0-9a-f]{40}",args.commit) is None:raise ValueError("Actual immutable Git commit")
    source=Path(args.source).resolve(strict=True);output=Path(args.output)
    output.mkdir(parents=True,exist_ok=False)
    started=time.monotonic();status=1;error=None;final=[];execution=None;archive=None
    erows=srows=None
    try:
        if shutil.disk_usage(output.parent).free<512<<20:raise OSError("Predeclared free disk admission")
        resource.setrlimit(resource.RLIMIT_CPU,(150,155))
        resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
        resource.setrlimit(resource.RLIMIT_FSIZE,(128<<20,128<<20))
        erows=executor_identity(args.executor_manifest)
        srows=source_manifest(source,args.source_manifest)
        pubraw=Path(args.publication).read_bytes();publication=json.loads(pubraw)
        if (publication.get("commit")!=args.commit or
            publication.get("source_manifest_sha256")!=args.source_manifest or
            publication.get("executor_manifest_sha256")!=args.executor_manifest or
            publication.get("source_full_readback_passed") is not True or
            publication.get("authorize_once")!="walsh_initial_first_qualification"):
            raise ValueError("Actual source publication and once authorization")
        write(output/"PUBLICATION.original.json",pubraw)
        save(output/"OUTER_ADMISSION.json",{"schema":"hepta.walsh.outer-admission.v1",
          "argv":sys.argv,"runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
          "commit":args.commit,"source_manifest_sha256":args.source_manifest,
          "executor_manifest_sha256":args.executor_manifest,
          "resource_limits":{k:list(resource.getrlimit(v)) for k,v in
             (("CPU",resource.RLIMIT_CPU),("AS",resource.RLIMIT_AS),("FSIZE",resource.RLIMIT_FSIZE))},
          "actual_normal_limits_checked_separately":True,"automatic_retry":False})
        snapshot=output/"frozen_source";snapshot.mkdir()
        for name in sorted(srows):
            write(snapshot/name,(source/name).read_bytes())
        write(snapshot/"SOURCE_MANIFEST.json",(source/"SOURCE_MANIFEST.json").read_bytes())
        source_manifest(snapshot,args.source_manifest)
        copy=output/"execution";copy.mkdir()
        for name in sorted(erows):write(copy/name,(HERE/name).read_bytes())
        write(copy/"EXECUTOR_MANIFEST.json",(HERE/"EXECUTOR_MANIFEST.json").read_bytes())
        command=["/usr/bin/python3.14","-I","-S","-B",str(snapshot/"run_walsh.py"),
           "--source-manifest",args.source_manifest,
           "--publication",str(output/"PUBLICATION.original.json"),"--output",str(output/"science")]
        save(output/"SCIENCE_START_INTENT.json",{"command":command,"cwd":str(snapshot),
             "wait_seconds":120,"old_tests":0,"new_banks_targets_or_training":0})
        execution=bounded_child(command,str(snapshot),output/"science.stdout",output/"science.stderr")
        save(output/"SCIENCE_RETURN_BEFORE_ASSERT.json",execution)
        if execution["returncode"]!=0 or execution["timed_out"] or execution["transport_or_stream_error"] is not None:
            raise ValueError("Authoritative child did not complete successfully")
        process=json.loads((output/"science/PROCESS.json").read_bytes())
        gate=json.loads((output/"science/SUCCESS_GATE_RETURN.json").read_bytes())
        if process["status"]!="PASSED" or process["error"] is not None or process["finalization_errors"] or gate["passed"] is not True:
            raise ValueError("Successful child complete-finalization gate")
        source_manifest(snapshot,args.source_manifest)
        if source_manifest(source,args.source_manifest)!=srows or executor_identity(args.executor_manifest)!=erows:
            raise ValueError("Original source/executor changed")
        status=0
    except BaseException as exc:
        status=1;error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        try:save(output/"FAILURE.json",error)
        except BaseException as secondary:final.append({"stage":"failure","error":repr(secondary)})
    finally:
        try:save(output/"EXECUTION.json",{"status":"PASSED" if status==0 else "FAILED",
             "error":error,"child":execution,"wall_seconds":time.monotonic()-started,
             "finalization_errors":final,"automatic_retry":False})
        except BaseException as exc:status=1;final.append({"stage":"execution","error":repr(exc)})
        try:save(output/"FILE_MANIFEST.json",{"files":inventory(output),"finalization_errors":final})
        except BaseException as exc:status=1;final.append({"stage":"manifest","error":repr(exc)})
        try:archive=archive_output(output,Path(str(output)+".original.zip"))
        except BaseException as exc:status=1;final.append({"stage":"archive","error":repr(exc)})
        receipt={"schema":"hepta.walsh.outer-receipt.v1","passed":status==0,
          "actual_child":execution,"error":error,"finalization_errors":final,"archive":archive,
          "wall_seconds":time.monotonic()-started,"automatic_retry":False}
        try:save(Path(str(output)+".RECEIPT.json"),receipt)
        except BaseException:status=1
    try:print(json.dumps({"status":"PASSED" if status==0 else "FAILED","output":str(output),
                         "receipt":str(output)+".RECEIPT.json"},sort_keys=True),flush=True)
    except BaseException:status=1
    return status

if __name__=="__main__":raise SystemExit(main())
