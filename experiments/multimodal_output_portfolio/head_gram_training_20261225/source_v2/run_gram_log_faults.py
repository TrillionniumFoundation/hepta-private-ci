"""Single first pure I/O/counter qualification; no optimizer/model/old data imports."""
import time
ENTERED=time.monotonic()
import argparse
import json
import os
from pathlib import Path
import platform
import resource
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import report_error,write_all,write_json
from gt_identity import hex_id,install
from gt_retained import identity


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--role",choices=("io",),required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--source-manifest",required=True)
    p.add_argument("--source-commit",required=True)
    a=p.parse_args()
    os.umask(0o077)
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    errors=[];failure=None;status="FAILED"
    try:
        hex_id(a.source_commit,40)
        root=Path(__file__).resolve().parent
        source=install(root,a.source_manifest)
        protocol=json.loads((root/"PROTOCOL.json").read_bytes())
        limits=protocol["roles"]["io"]["child_limits"]
        for name,pair in limits.items():
            resource.setrlimit(getattr(resource,"RLIMIT_"+name),tuple(pair))
        affinity=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{affinity[0]})
        actual={k:list(resource.getrlimit(getattr(resource,"RLIMIT_"+k))) for k in limits}
        executable=Path(sys.executable).resolve()
        env={"implementation":platform.python_implementation(),"python":platform.python_version(),
            "python_executable":str(executable),"python_sha256":identity(executable.read_bytes())["sha256"],
            "threads":{k:os.environ.get(k) for k in protocol["environment"]["threads"]},
            "dont_write_bytecode":sys.dont_write_bytecode}
        write_json(out/"ADMISSION.json",{"role":"io","source_commit":a.source_commit,
            "source_manifest":a.source_manifest,"source_files":source,"environment":env,
            "requested_limits":limits,"actual_limits":actual,"affinity":sorted(os.sched_getaffinity(0)),
            "qualified_old_data_reads":0,"QP_solves":0,"model_calls":0})
        expected=protocol["environment"]
        if (actual!=limits or env["implementation"]!="CPython"
                or env["python"]!=expected["python"]
                or env["python_sha256"]!=expected["executable_sha256"]
                or env["python_executable"]!=expected["executable"]
                or env["threads"]!=expected["threads"] or not env["dont_write_bytecode"]):
            raise ValueError("Actual pure I/O qualification environment or limits differ")
        from gt_log_faults import run
        result=run(out/"data",ENTERED+protocol["roles"]["io"]["cooperative_seconds"])
        result.update(source_manifest=a.source_manifest,source_commit=a.source_commit,environment=env,
                      wall_seconds=time.monotonic()-ENTERED)
        write_json(out/"data/RESULT.json",result)
        status="PASSED"
    except BaseException as error:
        failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
        try:write_json(out/"FAILURE.json",failure)
        except BaseException as e:report_error(errors,"failure_record",e)
        try:traceback.print_exc()
        except BaseException as e:report_error(errors,"failure_stderr",e)
    finally:
        if errors:status="FAILED"
        try:write_json(out/"PROCESS.json",{"status":status,"role":"io",
            "failure_type":None if failure is None else failure["type"],"finalization_errors":list(errors),
            "usage":list(resource.getrusage(resource.RUSAGE_SELF)),"wall_seconds":time.monotonic()-ENTERED,
            "actual_authoritative_exit_zero_required":True})
        except BaseException as e:report_error(errors,"process_record",e)
        members={}
        try:paths=[p for p in sorted(out.rglob("*")) if p.is_file()]
        except BaseException as e:report_error(errors,"inventory",e);paths=[]
        for path in paths:
            try:members[str(path.relative_to(out))]=identity(path.read_bytes())
            except BaseException as e:report_error(errors,"hash:"+str(path.relative_to(out)),e)
        try:write_json(out/"FILE_MANIFEST.json",{"files":members,"finalization_errors":list(errors)})
        except BaseException as e:report_error(errors,"manifest",e)
        if errors:
            status="FAILED"
            try:write_json(out/"FINALIZATION_ERRORS.json",{"errors":list(errors)})
            except BaseException as e:report_error(errors,"final_errors",e)
    try:write_all(1,(json.dumps({"status":status,"role":"io","errors":errors,
        "wall_seconds":time.monotonic()-ENTERED},sort_keys=True)+"\n").encode())
    except BaseException as e:report_error(errors,"completion_stdout",e);status="FAILED"
    return 0 if status=="PASSED" and not errors else 1


if __name__=="__main__":
    sys.exit(main())
