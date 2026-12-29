"""Unique role attempt, independent failure/finalization preservation, no auto retry."""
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
from checked_io import report_error, write_all, write_json
from gt_identity import hex_id, install
from gt_v3_gate import inherited_io, serialization_qualified, new_assembly
from gt_retained import capture, identity


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--role",choices=("assembly","train"),required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--io-qualification-root",type=Path,required=True)
    parser.add_argument("--io-qualification-manifest",required=True)
    parser.add_argument("--serialization-root",type=Path,required=True)
    parser.add_argument("--serialization-manifest",required=True)
    parser.add_argument("--head-archive",type=Path,required=True)
    parser.add_argument("--gram-archive",type=Path,required=True)
    parser.add_argument("--qualification-root",type=Path)
    parser.add_argument("--qualification-manifest")
    args=parser.parse_args()
    os.umask(0o077)
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    status="FAILED";failure=None;errors=[];ledgers=[];store=None;qp=None
    try:
        hex_id(args.source_commit,40)
        root=Path(__file__).resolve().parent
        source_files=install(root,args.source_manifest)
        protocol=json.loads((root/"PROTOCOL.json").read_bytes())
        if args.role=="assembly":
            if args.qualification_root is not None or args.qualification_manifest is not None:
                raise ValueError("The first new assembly gate has no previous gate input")
        elif args.qualification_root is None or args.qualification_manifest is None:
            raise ValueError("Training requires this version's successful assembly originals")
        limits=protocol["roles"][args.role]["child_limits"]
        for key,pair in limits.items():
            resource.setrlimit(getattr(resource,"RLIMIT_"+key),tuple(pair))
        affinity=sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0,{affinity[0]})
        from hq_identity import environment
        runtime=environment()
        actual={k:list(resource.getrlimit(getattr(resource,"RLIMIT_"+k))) for k in limits}
        write_json(out/"ADMISSION.json",{"role":args.role,"source_commit":args.source_commit,
            "source_manifest":args.source_manifest,"source_files":source_files,"environment":runtime,
            "requested_limits":limits,"actual_limits":actual,"affinity":sorted(os.sched_getaffinity(0)),
            "no_cloud_claim":True,"confirmation517_access":False,
            "io_qualification_manifest":args.io_qualification_manifest,
            "serialization_qualification_manifest":args.serialization_manifest})
        if actual!=limits:
            raise ValueError("Actual child resources differ")
        io_gate=inherited_io(args.io_qualification_root,args.io_qualification_manifest,runtime,root)
        write_json(out/"IO_ADMISSION.json",io_gate)
        serialization=serialization_qualified(args.serialization_root,args.serialization_manifest,
            args.source_manifest,args.source_commit,runtime,args.io_qualification_manifest)
        write_json(out/"SERIALIZATION_ADMISSION.json",serialization)
        new_gate=None
        if args.role=="train":
            new_gate=new_assembly(args.qualification_root,args.qualification_manifest,
                args.source_manifest,args.source_commit,runtime,args.io_qualification_manifest,
                args.serialization_manifest)
            write_json(out/"NEW_ASSEMBLY_ADMISSION.json",new_gate)
        admitted=capture(args.head_archive,args.gram_archive,out/"retained",root,runtime)
        from hq_dependencies import Store
        from gt_qp_log import QPLog
        from gt_study import qualify,run,counts
        store=Store(out/"data")
        deadline=ENTERED+protocol["roles"][args.role]["cooperative_seconds"]
        qp=QPLog(out/"qp",deadline)
        store.event("before_new_science",role=args.role,old_graph_replays=0,
            old49_replays=0,anchor_derivations=0,same_two_exposed_contexts=True)
        started=time.monotonic()
        result=(qualify if args.role=="assembly" else run)(store,admitted,ledgers,qp)
        result.update(source_commit=args.source_commit,source_manifest=args.source_manifest,
            environment=runtime,scientific_wall_seconds=time.monotonic()-started,
            entry_to_result_seconds=time.monotonic()-ENTERED,
            new_assembly_manifest=None if new_gate is None else args.qualification_manifest,
            io_qualification_manifest=args.io_qualification_manifest,
            serialization_qualification_manifest=args.serialization_manifest)
        store.finish("RESULT.json",result)
        status="PASSED"
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc(),
            "ledgers":[{"entered":x.entered,"completed":x.completed,
                        "return_retention_failures":x.return_retention_failures} for x in ledgers],
            "qp":None if qp is None else qp.result()}
        try:write_json(out/"FAILURE.json",failure)
        except BaseException as e:report_error(errors,"failure_record",e)
        try:traceback.print_exc()
        except BaseException as e:report_error(errors,"failure_stderr",e)
    finally:
        if qp is not None:
            try:qp.close()
            except BaseException as e:report_error(errors,"qp_close",e)
            try:write_json(out/"QP_FINAL_COUNTERS.json",qp.result())
            except BaseException as e:report_error(errors,"qp_final_counts",e)
        if store is not None:
            try:store.close()
            except BaseException as e:report_error(errors,"physics_close",e)
        if errors:status="FAILED"
        try:
            write_json(out/"PROCESS.json",{"status":status,"role":args.role,
                "failure_type":None if failure is None else failure["type"],
                "usage":list(resource.getrusage(resource.RUSAGE_SELF)),
                "wall_seconds":time.monotonic()-ENTERED,"finalization_errors":list(errors),
                "actual_authoritative_exit_zero_required":True})
        except BaseException as e:report_error(errors,"process_record",e)
        members={}
        try:paths=[p for p in sorted(out.rglob("*")) if p.is_file()]
        except BaseException as e:
            report_error(errors,"inventory",e);paths=[]
        for path in paths:
            try:members[str(path.relative_to(out))]=identity(path.read_bytes())
            except BaseException as e:report_error(errors,"hash:"+str(path.relative_to(out)),e)
        try:write_json(out/"FILE_MANIFEST.json",{"files":members,"finalization_errors":list(errors)})
        except BaseException as e:report_error(errors,"manifest",e)
        if errors:
            status="FAILED"
            try:write_json(out/"FINALIZATION_ERRORS.json",{"errors":list(errors)})
            except BaseException as e:report_error(errors,"final_errors",e)
    try:write_all(1,(json.dumps({"status":status,"role":args.role,"errors":errors,
                                "wall_seconds":time.monotonic()-ENTERED},sort_keys=True)+"\n").encode())
    except BaseException as e:
        report_error(errors,"completion_stdout",e);status="FAILED"
    return 0 if status=="PASSED" and not errors else 1


if __name__=="__main__":
    sys.exit(main())
