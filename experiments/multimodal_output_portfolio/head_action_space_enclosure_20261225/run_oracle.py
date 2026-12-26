"""Separate fixed qualification or retained-law analysis; zero model execution."""
import time
ENTERED=time.monotonic()
import argparse
import hashlib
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
from oracle_store import Store,plain

PYTHON_SHA="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
ROLE_LIMITS={"qualify":{"cpu":[100,105],"cooperative_seconds":110},
             "diagnose":{"cpu":[550,555],"cooperative_seconds":560}}


def apply_limits(role):
    requested={"cpu":ROLE_LIMITS[role]["cpu"],"address_space":[768<<20,768<<20],
        "file_size":[32<<20,32<<20],"open_files":[64,64],"core":[0,0]}
    kinds={"cpu":resource.RLIMIT_CPU,"address_space":resource.RLIMIT_AS,
        "file_size":resource.RLIMIT_FSIZE,"open_files":resource.RLIMIT_NOFILE,"core":resource.RLIMIT_CORE}
    for key,kind in kinds.items():resource.setrlimit(kind,tuple(requested[key]))
    before=sorted(os.sched_getaffinity(0))
    if not before:raise RuntimeError("No CPU affinity")
    os.sched_setaffinity(0,{before[0]})
    return requested,{k:list(resource.getrlimit(v)) for k,v in kinds.items()},sorted(os.sched_getaffinity(0))


def admit_qualification(root, manifest, current, store):
    members=checked_manifest(root,"FILE_MANIFEST.json",manifest)
    control={}
    for name in ("data/RESULT.json","PROCESS.json","ADMISSION.json"):
        if name not in members:raise ValueError("Qualification control missing from manifest")
        control[name]=json.loads((root/name).read_bytes())
    m=json.loads((root/"FILE_MANIFEST.json").read_bytes())
    store.save("QUALIFICATION_ADMISSION_CONTROLS.json",{"manifest":manifest,"controls":control,
                "manifest_finalization_errors":m.get("finalization_errors")})
    result,process,admission=(control[x] for x in ("data/RESULT.json","PROCESS.json","ADMISSION.json"))
    if (result.get("passed") is not True or result.get("role")!="qualify" or result.get("fixed_cases")!=45
            or process.get("status")!="PASSED" or process.get("error","missing") is not None
            or process.get("finalization_errors")!=[] or m.get("finalization_errors")!=[]
            or (root/"FAILURE.json").exists()):
        raise ValueError("Complete successful qualification records are required")
    for key in ("source_manifest","published_commit","python","implementation","executable","python_sha256","thread_variables"):
        if admission.get(key)!=current[key]:raise ValueError("Qualification environment/source differs")
    if result.get("source_manifest")!=current["source_manifest"] or result.get("published_commit")!=current["published_commit"]:
        raise ValueError("Qualification result source differs")
    expected={**current["requested_limits"],"cpu":ROLE_LIMITS["qualify"]["cpu"]}
    if admission.get("role")!="qualify" or admission.get("requested_limits")!=expected or admission.get("actual_limits")!=expected:
        raise ValueError("Qualification actual resource profile differs")
    affinity=admission.get("affinity")
    if not isinstance(affinity,list) or len(affinity)!=1 or type(affinity[0]) is not int or affinity[0]<0:
        raise ValueError("Qualification single actual CPU")
    store.event("qualification_admitted",outer_exit_and_archive_still_require_independent_root_review=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--role",choices=("qualify","diagnose"),required=True)
    parser.add_argument("--published-commit",required=True)
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--original-archive",type=Path)
    parser.add_argument("--qualification-root",type=Path)
    parser.add_argument("--qualification-manifest")
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    store=None;success=False;error=None;final_errors=[];work=None
    try:
        here=Path(__file__).resolve().parent
        checked_manifest(here,"SOURCE_MANIFEST.json",args.source_manifest)
        requested,actual,affinity=apply_limits(args.role)
        admission={"role":args.role,"source_manifest":args.source_manifest,"published_commit":args.published_commit,
            "python":platform.python_version(),"implementation":platform.python_implementation(),
            "executable":str(Path(sys.executable).resolve()),"python_sha256":record(Path(sys.executable).resolve())["sha256"],
            "requested_limits":requested,"actual_limits":actual,"affinity":affinity,
            "thread_variables":{k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")},
            "new_model_calls":0,"new_reverse_calls":0}
        write_json(out/"ADMISSION.json",admission)
        if (admission["python"]!="3.14.4" or admission["implementation"]!="CPython"
                or admission["python_sha256"]!=PYTHON_SHA or actual!=requested or len(affinity)!=1
                or set(admission["thread_variables"].values())!={"1"}):
            raise ValueError("Declared source/environment/resources")
        store=Store(out/"data")
        from exact_arithmetic import Engine,Work
        work=Work(deadline=ENTERED+ROLE_LIMITS[args.role]["cooperative_seconds"],emit=store.event)
        engine=Engine(work)
        if args.role=="qualify":
            if any(x is not None for x in (args.original_archive,args.qualification_root,args.qualification_manifest)):
                raise ValueError("Qualification must not read original retained data")
            from qualification_cases import qualify
            result=qualify(engine,store)
        else:
            if any(x is None for x in (args.original_archive,args.qualification_root,args.qualification_manifest)):
                raise ValueError("Prior successful qualification and exact original archive required")
            admit_qualification(args.qualification_root,args.qualification_manifest,admission,store)
            from enclosure_analysis import analyze
            result=analyze(args.original_archive.read_bytes(),engine,store)
        result.update(role=args.role,source_manifest=args.source_manifest,published_commit=args.published_commit,
                      elapsed_seconds=time.monotonic()-ENTERED)
        store.save("RESULT.json",result)
        write_all(1,(json.dumps({"role":args.role,"passed":True,"counts":work.counts},sort_keys=True)+"\n").encode())
        success=True
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc(),
               "work_counts":None if work is None else dict(work.counts),
               "reference_work_counts":dict(getattr(sys.modules.get("independent_reference"),"COUNTS",{}))}
        try:write_json(out/"FAILURE.json",error)
        except BaseException as e:report_error(final_errors,"failure_record",e)
        try:write_all(2,(error["traceback"]+"\n").encode())
        except BaseException:pass
    finally:
        if store is not None:
            try:store.close()
            except BaseException as e:report_error(final_errors,"journal_close",e)
        try:write_json(out/"PROCESS.json",{"status":"PASSED" if success and not final_errors else "FAILED",
            "role":args.role,"error":error,"finalization_errors":list(final_errors),"wall_seconds":time.monotonic()-ENTERED})
        except BaseException as e:report_error(final_errors,"process_record",e)
        try:
            files={str(x.relative_to(out)):record(x) for x in sorted(out.rglob("*")) if x.is_file()}
            write_json(out/"FILE_MANIFEST.json",{"files":files,"finalization_errors":list(final_errors)})
        except BaseException as e:report_error(final_errors,"manifest_record",e)
    return 0 if success and not final_errors else 1


if __name__=="__main__":
    sys.exit(main())
