"""One pure qualification or separately authorized retained-input assembly."""
import time
ENTERED=time.monotonic()
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checked_io import report_error,write_all,write_json
from outer_support import record
from assembly_identity import admit_qualification,exact_manifest,hex_id


def limits_for(policy):
    kinds={"CPU":resource.RLIMIT_CPU,"AS":resource.RLIMIT_AS,"FSIZE":resource.RLIMIT_FSIZE,
           "NOFILE":resource.RLIMIT_NOFILE,"CORE":resource.RLIMIT_CORE}
    wanted=policy["child_limits"]
    for key,kind in kinds.items():resource.setrlimit(kind,tuple(wanted[key]))
    affinity=sorted(os.sched_getaffinity(0))
    if not affinity:raise ValueError("No inherited CPU")
    os.sched_setaffinity(0,{affinity[0]})
    return wanted,{key:list(resource.getrlimit(kind)) for key,kind in kinds.items()},sorted(os.sched_getaffinity(0))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--role",choices=("qualify","diagnose"),required=True)
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--published-commit",required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--head-archive",type=Path)
    parser.add_argument("--oracle-archive",type=Path)
    parser.add_argument("--qualification-root",type=Path)
    parser.add_argument("--qualification-manifest")
    args=parser.parse_args()
    os.umask(0o077);out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    success=False;error=None;final_errors=[];store=None;work=None
    try:
        root=Path(__file__).resolve().parent
        hex_id(args.published_commit,40)
        source=exact_manifest(root,"SOURCE_MANIFEST.json",args.source_manifest)
        protocol=json.loads((root/"PROTOCOL.json").read_bytes())
        if args.role=="qualify":
            if any(x is not None for x in (args.head_archive,args.oracle_archive,
                                         args.qualification_root,args.qualification_manifest)):
                raise ValueError("Pure qualification cannot read original scientific data")
        elif any(x is None for x in (args.head_archive,args.oracle_archive,
                                    args.qualification_root,args.qualification_manifest)):
            raise ValueError("Diagnostic requires both original ZIPs and qualified full outer originals")
        policy=protocol["roles"][args.role]
        requested,actual,affinity=limits_for(policy)
        from assembly_coefficients import runtime_identity
        runtime=runtime_identity()
        threads={key:os.environ.get(key) for key in protocol["environment"]["thread_variables"]}
        admission={"role":args.role,"source_manifest":args.source_manifest,
            "published_commit":args.published_commit,"source_files":source,"runtime":runtime,
            "requested_limits":requested,"actual_limits":actual,"affinity":affinity,
            "thread_variables":threads,"old_model_or_oracle_replays":0,"entry_monotonic":ENTERED}
        write_json(out/"ADMISSION.json",admission)
        expected=protocol["environment"]
        if (runtime["python"]!=expected["python"] or runtime["implementation"]!="CPython"
                or runtime["executable"]["sha256"]!=expected["python_sha256"]
                or actual!=requested or len(affinity)!=1 or set(threads.values())!={"1"}):
            raise ValueError("Declared actual runtime/resources differ")
        from assembly_store import Store
        store=Store(out/"data")
        if args.role=="diagnose":
            prior=admit_qualification(args.qualification_root,args.qualification_manifest,admission,root,store)
        from assembly_arithmetic import AssemblyWork,Engine
        work=AssemblyWork(deadline=ENTERED+policy["cooperative_seconds"],emit=store.event,
                          limits=protocol["work_limits"])
        engine=Engine(work)
        if args.role=="qualify":
            from qualification_cases import run
            result=run(work,engine,store)
        else:
            from assembly_analysis import diagnose
            result=diagnose(args.head_archive,args.oracle_archive,root,engine,store)
            result["qualification_manifest"]=args.qualification_manifest
            result["qualified_source_members"]=len(prior["source_files"])
            store.save("DIAGNOSTIC_RETURN_BEFORE_COUNTER_ASSERT.json",result)
            if (work.counts["coefficient_calls"]!=2 or work.counts["probability_roundtrip_words"]!=22
                    or work.counts["qual_case_attempts"]!=0 or result["retained_terminal_results_reused"]!=18):
                raise AssertionError("Fixed two-context retained-input diagnostic")
        result.update(role=args.role,source_manifest=args.source_manifest,published_commit=args.published_commit,
                      elapsed_seconds=time.monotonic()-ENTERED,work_counts=dict(work.counts))
        store.save("RESULT.json",result)
        write_all(1,(json.dumps({"role":args.role,"passed":True,"counts":work.counts},sort_keys=True)+"\n").encode())
        success=True
    except BaseException as caught:
        success=False
        error={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc(),
               "work_counts":None if work is None else dict(work.counts)}
        try:write_json(out/"FAILURE.json",error)
        except BaseException as e:report_error(final_errors,"failure_record",e)
        try:write_all(2,(error["traceback"]+"\n").encode())
        except BaseException as e:report_error(final_errors,"failure_stderr",e)
    finally:
        if store is not None:
            try:store.close()
            except BaseException as e:report_error(final_errors,"journal_close",e)
        try:write_json(out/"PROCESS.json",{"status":"PASSED" if success and not final_errors else "FAILED",
            "role":args.role,"error":error,"finalization_errors":list(final_errors),
            "wall_seconds":time.monotonic()-ENTERED,"actual_exit_still_authoritative":True})
        except BaseException as e:report_error(final_errors,"process_record",e)
        members={}
        try:paths=[p for p in sorted(out.rglob("*")) if p.is_file()]
        except BaseException as e:report_error(final_errors,"inventory",e);paths=[]
        for path in paths:
            try:members[str(path.relative_to(out))]=record(path)
            except BaseException as e:report_error(final_errors,"hash:"+str(path.relative_to(out)),e)
        try:write_json(out/"FILE_MANIFEST.json",{"files":members,"finalization_errors":list(final_errors)})
        except BaseException as e:report_error(final_errors,"manifest_record",e)
        if final_errors:
            try:write_json(out/"FINALIZATION_ERRORS.json",{"errors":final_errors})
            except BaseException as e:report_error(final_errors,"final_errors",e)
    return 0 if success and not final_errors else 1


if __name__=="__main__":
    sys.exit(main())
