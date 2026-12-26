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
from gt_v4_gate import inherited_v3,codec_qualified
from gt_frame_format import environment_identity
from gt_retained import capture, identity


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--role",choices=("train",),required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--prior-serialization-outer",type=Path,required=True)
    parser.add_argument("--prior-assembly-outer",type=Path,required=True)
    parser.add_argument("--codec-root",type=Path,required=True)
    parser.add_argument("--codec-manifest",required=True)
    parser.add_argument("--head-archive",type=Path,required=True)
    parser.add_argument("--gram-archive",type=Path,required=True)
    args=parser.parse_args()
    os.umask(0o077)
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    status="FAILED";failure=None;errors=[];ledgers=[];store=None;qp=None
    try:
        hex_id(args.source_commit,40)
        root=Path(__file__).resolve().parent
        source_files=install(root,args.source_manifest)
        protocol=json.loads((root/"PROTOCOL.json").read_bytes())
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
            "codec_qualification_manifest":args.codec_manifest,
            "codec_environment":environment_identity(),
            "prior_gate_contract":json.loads((root/"INHERITED_V3.json").read_bytes())})
        if actual!=limits:
            raise ValueError("Actual child resources differ")
        codec=codec_qualified(args.codec_root,args.codec_manifest,args.source_manifest,
            args.source_commit,runtime,root)
        write_json(out/"CODEC_ADMISSION.json",codec)
        inherited=inherited_v3(args.prior_serialization_outer,args.prior_assembly_outer,root,runtime)
        write_json(out/"INHERITED_V3_ADMISSION.json",inherited)
        admitted=capture(args.head_archive,args.gram_archive,out/"retained",root,runtime)
        from hq_dependencies import Store
        from gt_qp_log import QPLog
        from gt_study import run,counts
        store=Store(out/"data")
        deadline=ENTERED+protocol["roles"][args.role]["cooperative_seconds"]
        qp=QPLog(out/"qp",deadline)
        store.event("before_new_science",role=args.role,old_graph_replays=0,
            old49_replays=0,anchor_derivations=0,same_two_exposed_contexts=True)
        started=time.monotonic()
        result=run(store,admitted,ledgers,qp)
        result.update(source_commit=args.source_commit,source_manifest=args.source_manifest,
            environment=runtime,scientific_wall_seconds=time.monotonic()-started,
            entry_to_result_seconds=time.monotonic()-ENTERED,
            inherited_v3_evidence=inherited,
            codec_qualification_manifest=args.codec_manifest,
            codec_environment=environment_identity(),
            previous_qualification_replays=0,
            logical_storage_contract="new v4 logical1GiB, physical256MiB, record/request64MiB")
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
