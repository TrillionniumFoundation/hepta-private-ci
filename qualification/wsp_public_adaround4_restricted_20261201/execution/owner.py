"""DRAFT one ordinary CUDA worker. No provider calls or input downloader."""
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

IDENTITY = "wsp-public-adaround4-20261201-4cbd-v1"
BASE = Path("/tmp/hepta_public_adaround4_20261201_v1")
SOURCE = BASE/"package"
INPUTS = BASE/"inputs"
OWNER = BASE/"owner"
OWNER_STATUS = "FROZEN_FOR_ONE_PUBLIC_ADAROUND4_CUDA_OWNER"
SCIENCE_STATUS = "FROZEN_FOR_ONE_PUBLIC_ADAROUND4_RESTRICTED_EXECUTION"
OWNER_FILES = ("execution/owner.py","execution/observer.py","execution/entry.py","execution/supervisor64.py","execution/closed_prefix.py")
LIMITS = {"science_cpu":[1800,1805],"science_wall":1800,"cleanup":5,
          "owner_CPU":1850,"owner_wall":1900,"whole_CPU":1860,"whole_wall":1920,
          "AS":"unlimited","FSIZE":67108864,"science_evidence_bytes":58720256,
          "control_evidence_bytes":4194304,"closed_evidence_bytes":62914560,
          "archive_bytes":65011712,"stream_bytes_each":1048576,"minimum_free_bytes":536870912}


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def raw_file(path,cap,expected=None):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size>cap or before.st_nlink!=1:
            raise ValueError("bounded regular original file")
        with os.fdopen(fd,"rb",closefd=False) as stream:
            raw=stream.read(cap+1)
        after=os.fstat(fd)
        if len(raw)!=before.st_size or any(getattr(before,k)!=getattr(after,k) for k in
                ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):
            raise ValueError("file identity changed")
        if expected is not None and pin(raw)!=expected:
            raise ValueError("whole original file pin: "+str(path.name))
        return raw
    finally:
        os.close(fd)


def write(path,value):
    raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    with Path(path).open("xb") as stream:
        n=stream.write(raw)
        if n!=len(raw): raise OSError("short metadata write")
        stream.flush();os.fsync(stream.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return pin(raw)


def file_bytes(path,raw):
    with path.open("xb") as stream:
        n=stream.write(raw)
        if n!=len(raw):raise OSError("short original source write")
        stream.flush();os.fsync(stream.fileno())


def main():
    started=time.monotonic()
    request_path,request_sha=sys.argv[1:]
    if not sys.dont_write_bytecode:raise ValueError("Python -B")
    qraw=raw_file(Path(request_path),65536)
    if hashlib.sha256(qraw).hexdigest()!=request_sha:raise ValueError("exact request SHA")
    q=json.loads(qraw)
    fixed={"schema":"hepta.adaround.ordinary-request.v1","request_id":IDENTITY,
           "source_root":str(SOURCE),"input_root":str(INPUTS),"owner_root":str(OWNER),
           "archive_path":str(INPUTS/"cifar-10-python.tar.gz"),
           "scientific_protocol":q.get("scientific_protocol"),"owner_protocol":q.get("owner_protocol")}
    if q!=fixed:raise ValueError("fixed one request")
    science_raw=raw_file(SOURCE/"PROTOCOL.json",131072,q["scientific_protocol"])
    owner_raw=raw_file(SOURCE/"OWNER_PROTOCOL.json",131072,q["owner_protocol"])
    science,p=json.loads(science_raw),json.loads(owner_raw)
    if (science["status"]!=SCIENCE_STATUS or science["request_id"]!=IDENTITY or
        p["status"]!=OWNER_STATUS or p["request_id"]!=IDENTITY or p["limits"]!=LIMITS or
        p["scientific_protocol"]!=pin(science_raw) or set(p["source_files"])!=set(OWNER_FILES)):
        raise ValueError("DRAFT or different ordinary CUDA profile")
    original_sources={}
    for name,expected in {**science["source_files"],**p["source_files"]}.items():
        original_sources[name]=raw_file(SOURCE/name,1048576,expected)
    # Raw input authentication is performed exactly once by the worker before
    # any data decode. This owner does not repeat a 170 MB archive hash.
    for name,expected in science["original_inputs"].items():
        s=(INPUTS/name).lstat()
        if not stat.S_ISREG(s.st_mode) or s.st_size!=expected["bytes"]:
            raise ValueError("expected original small input extent")
    s=Path(q["archive_path"]).lstat()
    if not stat.S_ISREG(s.st_mode) or not 0<s.st_size<=268435456:
        raise ValueError("bounded pre-delivered public archive")
    free=os.statvfs(BASE)
    if free.f_bavail*free.f_frsize<LIMITS["minimum_free_bytes"]:
        raise ValueError("predeclared workspace gate")
    if resource.getrlimit(resource.RLIMIT_AS)!=(resource.RLIM_INFINITY,resource.RLIM_INFINITY):
        raise ValueError("CUDA requires unlimited inherited virtual address space")
    write(BASE/"SCIENCE_DISPATCH_CLAIM.json",{"request_id":IDENTITY,"request_sha256":request_sha,
         "status":"CLAIMED_BEFORE_DISPATCH","replay_allowed":False})
    if "ada_supervisor64" in sys.modules:raise ValueError("unreviewed preloaded supervisor")
    spec=importlib.util.spec_from_file_location("ada_supervisor64",SOURCE/"execution/supervisor64.py")
    supervisor=importlib.util.module_from_spec(spec);spec.loader.exec_module(supervisor)
    process=supervisor.supervise(
        [sys.executable,"-B",str(SOURCE/"source/run.py"),"--protocol",str(SOURCE/"PROTOCOL.json"),
         "--protocol-sha256",q["scientific_protocol"]["sha256"],"--inputs",str(INPUTS),
         "--archive",q["archive_path"],"--output",str(OWNER/"science")],
        OWNER,LIMITS["science_wall"],child_cpu=tuple(LIMITS["science_cpu"]),cleanup_seconds=LIMITS["cleanup"])
    final={"schema":"hepta.adaround.owner-final.v1","request_id":IDENTITY,"status":"FAILED",
           "request_sha256":request_sha,"process":process,"archive":None,
           "scientific_result":None,"collection_error":None,"quality_threshold":None}
    def budget():
        u=resource.getrusage(resource.RUSAGE_SELF)
        if (u.ru_utime+u.ru_stime+process["waited_cpu_prefix_seconds"]>LIMITS["owner_CPU"] or
            time.monotonic()-started>LIMITS["owner_wall"]):
            raise TimeoutError("owner total CPU/wall including archive")
    # No recursive read or archive of potentially live scientific writers.
    if process["cleanup_certain"]:
        try:
            for name,raw in (("REQUEST.original.json",qraw),("SCIENTIFIC_PROTOCOL.original.json",science_raw),
                             ("OWNER_PROTOCOL.original.json",owner_raw)):
                file_bytes(OWNER/name,raw)
            src=OWNER/"source";src.mkdir(exist_ok=False)
            for name,raw in original_sources.items():
                budget()
                target=src/name;target.parent.mkdir(parents=True,exist_ok=True)
                file_bytes(target,raw)
            paths=[]
            sd=OWNER/"science"
            if sd.exists():
                if sd.is_symlink() or not stat.S_ISDIR(sd.lstat().st_mode):
                    raise ValueError("fixed science directory")
                allowed={"arrays","EVENTS.jsonl","RETENTION_INDEX.json","RESULT.json"}
                if not {x.name for x in sd.iterdir()}<=allowed:raise ValueError("unexpected science name")
                arrays=sd/"arrays"
                if arrays.exists():
                    if arrays.is_symlink() or not stat.S_ISDIR(arrays.lstat().st_mode):
                        raise ValueError("fixed sidecar directory")
                    for path in sorted(arrays.iterdir()):
                        if not re.fullmatch(r"[0-9]{6}\.bin",path.name):
                            raise ValueError("fixed sidecar basename")
                        raw_file(path,16<<20);paths.append(path)
                for name in ("EVENTS.jsonl","RETENTION_INDEX.json","RESULT.json"):
                    path=sd/name
                    if path.exists():raw_file(path,3<<20);paths.append(path)
            for path in sorted(src.rglob("*")):
                if path.is_dir():
                    if path.is_symlink():raise ValueError("source directory link")
                else:
                    raw_file(path,1048576);paths.append(path)
            for name in ("STDOUT.log","STDERR.log","PROCESS_RESULT.json","REQUEST.original.json",
                         "SCIENTIFIC_PROTOCOL.original.json","OWNER_PROTOCOL.original.json"):
                path=OWNER/name;raw_file(path,1048576);paths.append(path)
            # Child handles are closed. Actual extents include journal/final
            # metadata, not only tensor payload estimates.
            science_size=sum(x.stat().st_size for x in paths if x.is_relative_to(sd))
            control_size=sum(x.stat().st_size for x in paths if not x.is_relative_to(sd))
            if (len(paths)>2300 or science_size>LIMITS["science_evidence_bytes"] or
                control_size>LIMITS["control_evidence_bytes"] or
                science_size+control_size>LIMITS["closed_evidence_bytes"]):
                raise ValueError("actual closed science/control evidence ceilings")
            members={}
            for path in paths:
                budget();members[str(path.relative_to(OWNER))]=pin(raw_file(path,16<<20 if path.suffix==".bin" else 3<<20))
            zpath=OWNER/"RESULTS.zip"
            member_raw=(json.dumps(members,sort_keys=True,separators=(",",":"))+"\n").encode()
            if len(member_raw)>1048576:raise ValueError("bounded archive member metadata")
            with zipfile.ZipFile(zpath,"x",compression=zipfile.ZIP_STORED) as z:
                for path in paths:
                    budget();z.write(path,str(path.relative_to(OWNER)))
                z.writestr("ARTIFACT_MEMBERS.json",member_raw)
            with zpath.open("rb") as stream:os.fsync(stream.fileno())
            directory_fd=os.open(OWNER,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(directory_fd)
            finally:os.close(directory_fd)
            if zpath.stat().st_size>LIMITS["archive_bytes"]:raise ValueError("archive size")
            with zipfile.ZipFile(zpath) as z:
                if (len(z.infolist())!=len(members)+1 or z.testzip() is not None or
                    set(z.namelist())!=set(members)|{"ARTIFACT_MEMBERS.json"}):
                    raise ValueError("archive CRC/inventory")
                for name,expected in members.items():
                    budget()
                    if pin(z.read(name))!=expected:raise ValueError("archive complete member identity")
            final["archive"]={**pin(raw_file(zpath,LIMITS["archive_bytes"])),"members":len(members)+1}
            rpath=sd/"RESULT.json"
            if rpath.exists():
                rraw=raw_file(rpath,1048576);result=json.loads(rraw)
                final["scientific_result"]=pin(rraw)
                final["scientific_status"]=result["status"]
                if result["status"]=="COMPLETE":
                    iraw=raw_file(sd/"RETENTION_INDEX.json",1048576);index=json.loads(iraw)
                    if index["journal"]!=pin(raw_file(sd/"EVENTS.jsonl",3<<20)):
                        raise ValueError("retention journal identity")
                    objects=index["objects"]
                    if (len({o["path"] for o in objects})!=len(objects) or
                        set(o["path"] for o in objects)!={str(x.relative_to(sd)) for x in (sd/"arrays").iterdir()} or
                        any(not o["complete"] or not o["durability_confirmed"] for o in objects)):
                        raise ValueError("complete retained inventory")
                    for o in objects:
                        if pin(raw_file(sd/o["path"],16<<20))!={"bytes":o["bytes"],"sha256":o["sha256"]}:
                            raise ValueError("complete retained tensor")
                    if (index["summary"]["writer_failed"] or
                        index["summary"]["calls_started"]!=index["summary"]["calls_complete"] or
                        result["training"]["counts"]["fixed_checkpoints_retained"]!=50 or
                        result["test"]["total"]!=10000 or
                        result["test"]["counts"]!={"forward_attempted":20,"forward_returned":20,
                                                  "conv_attempted":80,"conv_returned":80}):
                        raise ValueError("fixed completion retention/count gate")
            for name,raw in original_sources.items():
                if raw_file(SOURCE/name,1048576)!=raw:raise ValueError("source changed")
            budget()
        except BaseException:
            final["collection_error"]=traceback.format_exc(limit=12)
    else:
        final["status"]="UNKNOWN_WRITER_CLEANUP"
    u=resource.getrusage(resource.RUSAGE_SELF)
    final["owner_self_CPU_before_final_write"]=u.ru_utime+u.ru_stime
    final["whole_CPU_before_final_write"]=(u.ru_utime+u.ru_stime+process["scientific_cpu_seconds"]
        if process["scientific_cost_complete"] else None)
    final["wall_before_final_write"]=time.monotonic()-started
    final["cost_scope"]="Owner self plus waited science once. External observer covers final write and exit; no nested CPU double addition."
    if (process["cleanup_certain"] and not process["unexpected_descendants"] and not process["timed_out"] and
        process["child_exit_code"]==0 and final.get("scientific_status")=="COMPLETE" and
        final["collection_error"] is None and final["archive"] is not None and
        final["whole_CPU_before_final_write"]<=LIMITS["owner_CPU"] and
        final["wall_before_final_write"]<=LIMITS["owner_wall"]):
        final["status"]="SUCCEEDED"
    write(OWNER/"OWNER_FINAL.json",final)
    print(json.dumps({"status":final["status"],"archive":final["archive"]},sort_keys=True),flush=True)
    return 0 if final["status"]=="SUCCEEDED" else 1


if __name__=="__main__":
    raise SystemExit(main())
