"""One-shot bounded launcher. Publication admission precedes any numerical case."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import zipfile
from retention import raw_write, encode
from source_admission import admit, read_file, digest

def store(root,name,value):
    return raw_write(root/name,encode(value))

def archive_existing(root,maximum_bytes):
    members=[]
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("artifact symlink")
        if path.is_file():
            data=path.read_bytes()
            members.append({"path":path.relative_to(root).as_posix(),
                            "bytes":len(data),"sha256":digest(data)})
    manifest={"schema":"hepta-frozen-first-passage-complete-originals-v1",
              "payload_files":len(members),"files":members}
    manifest_raw=encode(manifest)
    raw_write(root/"ARCHIVE_MANIFEST.json",manifest_raw)
    archive=root/"first_qualification.original.private.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for row in members:
            z.write(root/row["path"],row["path"])
        z.writestr("ARCHIVE_MANIFEST.json",manifest_raw)
    with archive.open("rb") as stream:
        os.fsync(stream.fileno())
    with zipfile.ZipFile(archive) as z:
        expected={row["path"]:row for row in members}
        expected["ARCHIVE_MANIFEST.json"]={"bytes":len(manifest_raw),"sha256":digest(manifest_raw)}
        if set(z.namelist())!=set(expected) or len(z.namelist())!=len(expected) or z.testzip() is not None:
            raise ValueError("archive inventory or CRC mismatch")
        for name,row in expected.items():
            data=z.read(name)
            if len(data)!=row["bytes"] or digest(data)!=row["sha256"]:
                raise ValueError("archive retained bytes mismatch")
    raw=archive.read_bytes()
    result={"filename":archive.name,"bytes":len(raw),"sha256":digest(raw),
            "payload_files":len(members),"manifest_files":1,"total_members":len(members)+1,
            "all_member_SHA256_and_CRC_verified":True,"within_declared_cap":len(raw)<=maximum_bytes,
            "private_scope":"Original command paths and environment retained; not an automatically public archive"}
    store(root,"ARCHIVE_RESULT.json",result)
    if len(raw)>maximum_bytes:
        raise ValueError("complete archive exceeds cap; original kept without truncation")
    return result

def execute_child(command,root,env,seconds):
    launch={"command":command,"timeout_seconds":seconds,"retry":False,
            "started_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
            "started_monotonic_ns":time.monotonic_ns(),"environment_overrides":env}
    store(root,"CHILD_LAUNCH.json",launch)
    started=time.monotonic_ns()
    timed_out=False
    cleanup_due_to_error=False
    caught=None
    with (root/"stdout.original").open("xb") as stdout, (root/"stderr.original").open("xb") as stderr:
        proc=subprocess.Popen(command,stdout=stdout,stderr=stderr,env={**os.environ,**env},
                              start_new_session=True,close_fds=True)
        try:
            store(root,"CHILD_STARTED.json",{"pid":proc.pid,"monotonic_ns":time.monotonic_ns()})
            proc.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            timed_out=True
        except Exception as error:
            caught=error
            cleanup_due_to_error=True
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid,signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(proc.pid,signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait()
            stdout.flush();stderr.flush()
            os.fsync(stdout.fileno());os.fsync(stderr.fileno())
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt={"exit_code":proc.returncode,"timed_out":timed_out,"automatic_retry":False,
             "cleanup_due_to_orchestration_error":cleanup_due_to_error,
             "wall_ns":time.monotonic_ns()-started,
             "child_cpu_user_seconds":usage.ru_utime,"child_cpu_system_seconds":usage.ru_stime,
             "child_max_rss_KiB_on_Linux":usage.ru_maxrss}
    store(root,"CHILD_TERMINAL.json",receipt)
    if caught is not None:
        raise caught
    return receipt

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--publication",required=True)
    parser.add_argument("--source-manifest-sha256",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    root=Path(args.output)
    root.mkdir(parents=True,exist_ok=False)
    source=Path(__file__).resolve().parent
    started=time.monotonic_ns()
    store(root,"OUTER_INTENT.json",{"source":str(source),"publication":args.publication,
                                  "expected_source_manifest":args.source_manifest_sha256,
                                  "science_started":False,"automatic_retry":False})
    result={"status":"failed","science_started":False}
    cap=32*1024*1024
    try:
        protocol=json.loads(read_file(source/"PROTOCOL.json"))
        settings=protocol["resources"]
        for name,value in settings["thread_environment"].items():
            os.environ[name]=value
        os.sched_setaffinity(0,set(settings["affinity"]))
        admission=admit(source,Path(args.publication),args.source_manifest_sha256,require_affinity=True)
        store(root,"ADMISSION.json",admission)
        cap=settings["artifact_cap_bytes"]
        snapshot=root/"authority"/"source"
        snapshot.mkdir(parents=True,exist_ok=False)
        manifest=json.loads(read_file(source/"SOURCE_MANIFEST.json"))
        names=[row["path"] for row in manifest["files"]]+["SOURCE_MANIFEST.json"]
        for name in names:
            raw_write(snapshot/name,read_file(source/name))
        publication=root/"authority"/"PUBLICATION.original.json"
        raw_write(publication,read_file(args.publication))
        admit(snapshot,publication,args.source_manifest_sha256,require_affinity=True)
        deadline=time.monotonic_ns()+settings["soft_seconds"]*10**9
        command=[sys.executable,"-B",str(snapshot/"verify_first_passage_bridge.py"),
                 "--publication",str(publication),"--source-manifest-sha256",args.source_manifest_sha256,
                 "--output",str(root/"science"),"--deadline-ns",str(deadline)]
        result["science_launch_requested"]=True
        result["science_started"]=None
        terminal=execute_child(command,root,{"PYTHONDONTWRITEBYTECODE":"1",**settings["thread_environment"]},
                               settings["child_hard_seconds"])
        science_path=root/"science"/"RESULT.json"
        science=json.loads(read_file(science_path)) if science_path.exists() else None
        valid=(terminal["exit_code"]==0 and not terminal["timed_out"]
               and science is not None and science.get("status")=="passed")
        result={"status":"passed" if valid else "failed",
                "science_started":(bool(science.get("actual_named_call_counts")) if science is not None else None),
                "science_launch_requested":True,
                "source_commit":admission["source_commit"],
                "source_manifest_sha256":args.source_manifest_sha256,
                "terminal":terminal,"science_result":science,
                "actual_environment":admission["environment"],
                "automatic_retry":False}
    except Exception as error:
        store(root,"OUTER_FAILURE.json",{"error_type":type(error).__name__,"message":str(error),
                                        "state_before_failure":result})
        result.update({"status":"failed","error_type":type(error).__name__,
                       "error_message_preserved_in_original":True,"automatic_retry":False})
    result["outer_wall_ns_before_packaging"]=time.monotonic_ns()-started
    store(root,"OUTER_RESULT.json",result)
    try:
        archive=archive_existing(root,cap)
    except Exception as error:
        store(root,"ARCHIVE_FAILURE.json",{"error_type":type(error).__name__,"message":str(error),
                                         "no_retry_no_truncation":True})
        print(json.dumps({"status":"failed","reason":"archive_originals_retained"},sort_keys=True))
        return 2
    print(json.dumps({"status":result["status"],"archive":archive,
                      "new_HIA_native_model_calls":0},sort_keys=True))
    return 0 if result["status"]=="passed" else 2

if __name__=="__main__":
    raise SystemExit(main())
