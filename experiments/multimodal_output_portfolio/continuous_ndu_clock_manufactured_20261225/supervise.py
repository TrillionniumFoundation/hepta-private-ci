"""Actual one-child process-group supervisor; no solver import or automatic retry."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback
import zipfile

WAIT_SECONDS = 120.
TRANSPORT_LIMIT = 32 << 20


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def write(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    return pin(raw)


def admitted_snapshot(source,destination,expected):
    source=source.resolve(strict=True)
    manifest_raw=(source/"SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(manifest_raw).hexdigest()!=expected:
        raise ValueError("Pre-import expected source manifest differs")
    manifest=json.loads(manifest_raw)
    names=set(manifest["files"])
    if set(p.name for p in source.iterdir())!=names|{"SOURCE_MANIFEST.json"}:
        raise ValueError("Source directory has missing or extra members")
    retained={}
    for name,row in manifest["files"].items():
        if Path(name).name!=name or name in (".",".."):
            raise ValueError("Only flat source members are admitted")
        path=source/name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Regular immutable source member required")
        raw=path.read_bytes()
        if pin(raw)!=row:
            raise ValueError("Pre-import source member differs: "+name)
        retained[name]=raw
    # All members are admitted before any scientific child is launched.
    destination.mkdir(exist_ok=False)
    retained["SOURCE_MANIFEST.json"]=manifest_raw
    for name,raw in retained.items():
        with (destination/name).open("xb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        if pin((destination/name).read_bytes())!=pin(raw):
            raise OSError("Source snapshot readback differs")
    return manifest


def archive(root):
    rows={}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Unexpected symlink in retained outputs")
        if path.is_file():
            rows[path.relative_to(root).as_posix()]=pin(path.read_bytes())
    write(root/"FILE_MANIFEST.json",{"files":rows,"members":len(rows)})
    target=root.parent/(root.name+".original.zip")
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                z.write(path,path.relative_to(root).as_posix())
    with target.open("rb") as f:
        os.fsync(f.fileno())
    raw=target.read_bytes()
    expected=rows|{"FILE_MANIFEST.json":pin((root/"FILE_MANIFEST.json").read_bytes())}
    with zipfile.ZipFile(target) as z:
        if set(z.namelist())!=set(expected) or z.testzip() is not None:
            raise OSError("Archive CRC or member set differs")
        for name,row in expected.items():
            if pin(z.read(name))!=row:
                raise OSError("Archive readback differs: "+name)
    return {"path":str(target),**pin(raw),"payload_members":len(rows),
            "archive_members":len(expected),"crc_and_sha_readback":True,
            "transport_limit_bytes":TRANSPORT_LIMIT,
            "transport_cap_passed":len(raw)<=TRANSPORT_LIMIT}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--manifest",required=True)
    p.add_argument("--commit",required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if len(args.commit)!=40 or any(x not in "0123456789abcdef" for x in args.commit):
        raise ValueError("Actual full published source commit required")
    if len(args.manifest)!=64 or any(x not in "0123456789abcdef" for x in args.manifest):
        raise ValueError("Expected SHA256 manifest required")
    os.umask(0o077)
    root=args.output
    root.mkdir(parents=False,exist_ok=False)
    started=time.monotonic()
    child=None;timed_out=False;exit_code=None;failure=None;launched=None
    try:
        snapshot=root/"source"
        manifest=admitted_snapshot(args.source,snapshot,args.manifest)
        argv=[sys.executable,"-I","-B",str(snapshot/"run_clock.py"),
              "--manifest",args.manifest,"--commit",args.commit,
              "--output",str(root/"science")]
        env=os.environ.copy()
        for name in ("PYTHONPATH","PYTHONHOME"):
            env.pop(name,None)
        env.update(PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="1",
                   OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",
                   NUMEXPR_NUM_THREADS="1",VECLIB_MAXIMUM_THREADS="1")
        write(root/"LAUNCH_PLAN.json",{
            "argv":argv,"cwd":str(root),"source_commit":args.commit,
            "source_manifest":args.manifest,"source_members":len(manifest["files"]),
            "wait_seconds_after_Popen":WAIT_SECONDS,"cooperative_seconds":100.,
            "child_cpu_soft_hard_seconds":[100,105],"child_address_space_bytes":768<<20,
            "child_file_size_bytes":16<<20,"threads_requested":1,"retry_count":0,
            "host_role":"actual authorized native CPU; not Colab or Kaggle",
            "supervisor_python":sys.version,"supervisor_executable":sys.executable})
        with (root/"stdout.original").open("xb") as out,(root/"stderr.original").open("xb") as err:
            child=subprocess.Popen(argv,cwd=root,env=env,stdout=out,stderr=err,
                                   stdin=subprocess.DEVNULL,start_new_session=True)
            launched=time.monotonic()
            try:
                exit_code=child.wait(timeout=WAIT_SECONDS)
            except subprocess.TimeoutExpired:
                timed_out=True
                os.killpg(child.pid,signal.SIGKILL)
                exit_code=child.wait()
            finally:
                out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
    except BaseException as error:
        failure={"type":type(error).__name__,"message":str(error),
                 "traceback":traceback.format_exc()}
        if child is not None and child.poll() is None:
            os.killpg(child.pid,signal.SIGKILL);exit_code=child.wait()
        write(root/"SUPERVISOR_FAILURE.json",failure)
    terminal={"source_commit":args.commit,"source_manifest":args.manifest,
        "child_started":child is not None,"exit_code":exit_code,"timeout":timed_out,
        "termination_confirmed":child is None or child.poll() is not None,
        "supervisor_seconds_before_archive":time.monotonic()-started,
        "child_seconds_after_launch":None if launched is None else time.monotonic()-launched,
        "retry_count":0,"failure":failure}
    write(root/"EXECUTION.json",terminal)
    try:
        original=archive(root)
    except BaseException as error:
        failure={"type":type(error).__name__,"message":str(error),
                 "traceback":traceback.format_exc()}
        write(root.parent/(root.name+".ARCHIVE_FAILURE.json"),
              {"execution":terminal,"archive_failure":failure,
               "retained_prefix":str(root),"retry_count":0})
        print(json.dumps({"execution":terminal,"archive_failure":failure}))
        return 2
    passed=(exit_code==0 and not timed_out and failure is None
            and original["transport_cap_passed"])
    receipt={"passed":passed,"execution":terminal,"original_archive":original,
             "native_total_seconds_through_archive":time.monotonic()-started,
             "transport_failure_does_not_erase_scientific_completion":True}
    write(root.parent/(root.name+".RECEIPT.json"),receipt)
    print(json.dumps(receipt,sort_keys=True))
    return 0 if passed else 1


if __name__=="__main__":
    raise SystemExit(main())
