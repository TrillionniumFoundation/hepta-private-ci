"""One exact JSON boundary qualification; no optimizer/model/old scientific data."""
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
    p.add_argument("--role",choices=("serialization",),required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--source-manifest",required=True)
    p.add_argument("--source-commit",required=True)
    p.add_argument("--io-qualification-root",type=Path,required=True)
    p.add_argument("--io-qualification-manifest",required=True)
    a=p.parse_args()
    os.umask(0o077)
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    errors=[];failure=None;status="FAILED"
    try:
        hex_id(a.source_commit,40)
        root=Path(__file__).resolve().parent
        source=install(root,a.source_manifest)
        protocol=json.loads((root/"PROTOCOL.json").read_bytes())
        limits=protocol["roles"]["serialization"]["child_limits"]
        for name,pair in limits.items():
            resource.setrlimit(getattr(resource,"RLIMIT_"+name),tuple(pair))
        affinity=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{affinity[0]})
        actual={k:list(resource.getrlimit(getattr(resource,"RLIMIT_"+k))) for k in limits}
        from hq_identity import environment
        from gt_v3_gate import inherited_io
        env=environment()
        write_json(out/"ADMISSION.json",{"role":"serialization","source_commit":a.source_commit,
            "source_manifest":a.source_manifest,"source_files":source,"environment":env,
            "requested_limits":limits,"actual_limits":actual,"affinity":sorted(os.sched_getaffinity(0)),
            "inherited_IO_manifest":a.io_qualification_manifest,
            "qualified_old_data_reads":0,"QP_solves":0,"model_calls":0})
        if actual!=limits:
            raise ValueError("Actual serialization limits differ")
        inherited=inherited_io(a.io_qualification_root,a.io_qualification_manifest,env,root)
        write_json(out/"IO_ADMISSION.json",inherited)
        from gt_serialization_cases import run
        result=run(out/"data",root,ENTERED+protocol["roles"]["serialization"]["cooperative_seconds"])
        result.update(source_manifest=a.source_manifest,source_commit=a.source_commit,environment=env,
                      inherited_IO_manifest=a.io_qualification_manifest,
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
        try:write_json(out/"PROCESS.json",{"status":status,"role":"serialization",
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
    try:write_all(1,(json.dumps({"status":status,"role":"serialization","errors":errors,
        "wall_seconds":time.monotonic()-ENTERED},sort_keys=True)+"\n").encode())
    except BaseException as e:report_error(errors,"completion_stdout",e);status="FAILED"
    return 0 if status=="PASSED" and not errors else 1


if __name__=="__main__":
    sys.exit(main())
