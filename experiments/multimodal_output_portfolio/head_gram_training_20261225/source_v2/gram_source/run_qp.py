"""The unique fixed pure-QP qualification. No training or retained-data entry point."""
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
from outer_support import checked_manifest,record
from qp_store import Store

PYTHON_SHA="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"


def limits():
    requested={"cpu":[100,105],"address_space":[768<<20,768<<20],
               "file_size":[32<<20,32<<20],"open_files":[64,64],"core":[0,0]}
    kinds={"cpu":resource.RLIMIT_CPU,"address_space":resource.RLIMIT_AS,
           "file_size":resource.RLIMIT_FSIZE,"open_files":resource.RLIMIT_NOFILE,
           "core":resource.RLIMIT_CORE}
    for name,kind in kinds.items():resource.setrlimit(kind,tuple(requested[name]))
    affinity=sorted(os.sched_getaffinity(0))
    if not affinity:raise RuntimeError("No actual CPU affinity")
    os.sched_setaffinity(0,{affinity[0]})
    return requested,{name:list(resource.getrlimit(kind)) for name,kind in kinds.items()},sorted(os.sched_getaffinity(0))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--published-commit",required=True)
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    store=None;work=None;success=False;error=None;final_errors=[]
    try:
        here=Path(__file__).resolve().parent
        checked_manifest(here,"SOURCE_MANIFEST.json",args.source_manifest)
        requested,actual,affinity=limits()
        admission={"role":"qualify","source_manifest":args.source_manifest,
            "published_commit":args.published_commit,"python":platform.python_version(),
            "implementation":platform.python_implementation(),
            "executable":str(Path(sys.executable).resolve()),
            "python_sha256":record(Path(sys.executable).resolve())["sha256"],
            "requested_limits":requested,"actual_limits":actual,"affinity":affinity,
            "thread_variables":{name:os.environ.get(name) for name in
                ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")},
            "new_model_calls":0,"retained_data_reads":0,"new_training_updates":0}
        write_json(out/"ADMISSION.json",admission)
        if (admission["python"]!="3.14.4" or admission["implementation"]!="CPython"
                or admission["python_sha256"]!=PYTHON_SHA or requested!=actual or len(affinity)!=1
                or set(admission["thread_variables"].values())!={"1"}):
            raise ValueError("Source, environment or actual resource contract differs")
        store=Store(out/"data")
        from qp_arithmetic import Work
        from qualify_qp import qualify
        work=Work(deadline=ENTERED+110,emit=store.event)
        result=qualify(work,store)
        result.update(role="qualify",source_manifest=args.source_manifest,
                      published_commit=args.published_commit,
                      elapsed_seconds=time.monotonic()-ENTERED)
        store.save("RESULT.json",result)
        write_all(1,(json.dumps({"passed":True,"fixed_cases":49,
            "work_counts":work.counts},sort_keys=True)+"\n").encode())
        success=True
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc(),
               "work_counts":None if work is None else dict(work.counts),
               "independent_reference_counts":dict(getattr(sys.modules.get("qp_face_reference"),"COUNTS",{}))}
        try:write_json(out/"FAILURE.json",error)
        except BaseException as e:report_error(final_errors,"failure_record",e)
        try:write_all(2,(error["traceback"]+"\n").encode())
        except BaseException:pass
    finally:
        if store is not None:
            try:store.close()
            except BaseException as e:report_error(final_errors,"journal_close",e)
        try:write_json(out/"PROCESS.json",{"status":"PASSED" if success and not final_errors else "FAILED",
            "role":"qualify","error":error,"finalization_errors":list(final_errors),
            "wall_seconds":time.monotonic()-ENTERED})
        except BaseException as e:report_error(final_errors,"process_record",e)
        try:
            members={str(path.relative_to(out)):record(path) for path in sorted(out.rglob("*")) if path.is_file()}
            write_json(out/"FILE_MANIFEST.json",{"files":members,"finalization_errors":list(final_errors)})
        except BaseException as e:report_error(final_errors,"manifest_record",e)
    return 0 if success and not final_errors else 1


if __name__=="__main__":
    sys.exit(main())
