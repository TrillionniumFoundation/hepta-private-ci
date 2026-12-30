"""Frozen bank collection entry. SOURCE_ONLY until a separately approved run."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

NATURAL=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(NATURAL))
from shared_capture_conditional_data_v1 import bank_contract as contract
from shared_capture_conditional_data_v1.bank_io import (identity,read_exact,verify_after,verify_freeze,write_json)
from shared_capture_conditional_data_v1.policy_inputs import PolicyInputs

def args_read():
    p=argparse.ArgumentParser()
    for name in ("repo","source-freeze","freeze-sha256","policy-inputs","policy-manifest-sha256","output"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args();a.repo=Path(a.repo).resolve(strict=True);a.output=Path(a.output).resolve()
    if Path(__file__).resolve().parents[4]!=a.repo:raise ValueError("fixed repository layout")
    return a

def resources():
    result=dict(per_process_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        affinity=sorted(os.sched_getaffinity(0)),aggregate_enforcement_established=False,
        route_and_requested_memory_are_external_run_contract_fields=True)
    try:
        rows=[x.split("::",1)[1] for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::")]
        if len(rows)==1:
            p=Path("/sys/fs/cgroup")/rows[0].lstrip("/")
            result["cgroup_observation"]=dict(memory_max=(p/"memory.max").read_text().strip(),
                own_pid_present=str(os.getpid()) in (p/"cgroup.procs").read_text().split())
    except (OSError,ValueError) as error:result["cgroup_observation_error"]=str(error)[:512]
    return result

def main():
    a=args_read();started=time.monotonic();deadline=started+180
    if a.output.exists():raise ValueError("new private collector output")
    os.umask(0o077);a.output.mkdir(parents=True,mode=0o700)
    live=dict(stage="source");completed=[];pool=bank=None;primary=None
    report=dict(schema="hepta.shared-conditional-collection.v1",passed=False,complete=False,
        completed=completed,training_updates=0,native_calls=0,scientific_internal_seconds=180,
        whole_scientific_tree_seconds=240,external_runtime_seconds=600)
    signal.signal(signal.SIGALRM,lambda signum,frame:(_ for _ in ()).throw(
        TimeoutError("fixed complete collector wall clock")))
    signal.alarm(180)
    try:
        freeze_pin,sources=verify_freeze(a.repo,a.source_freeze,a.freeze_sha256)
        report["source_freeze"]=freeze_pin
        write_json(a.output/"SOURCE_BEFORE.json",sources)
        if resource.getrlimit(resource.RLIMIT_AS)!=(16*1024**3,16*1024**3) or len(os.sched_getaffinity(0))!=1:
            raise ValueError("one observed CPU and inherited AS16GiB")
        bank=PolicyInputs(a.policy_inputs,a.policy_manifest_sha256,a.freeze_sha256)
        write_json(a.output/"POLICY_INPUT_BEFORE.json",bank.observed)
        for path in (a.repo,NATURAL,NATURAL/"forward_process_interface_v1",NATURAL/"video_forward_owner_v1"):
            sys.path.insert(0,str(path))
        import torch
        if (str(torch.__version__)!="2.9.1+cpu" or torch.version.cuda is not None
                or sys.version_info[:3]!=(3,12,3)):
            raise ValueError("same qualified CPU numerical environment")
        torch.set_num_threads(1);torch.set_num_interop_threads(1)
        rng_before=torch.get_rng_state().clone()
        from shared_capture_conditional_data_v1.capture_registry import ModelPool
        from shared_capture_conditional_data_v1.collect_one import collect_one
        live["stage"]="load_models";load_started=time.perf_counter()
        pool=ModelPool(a.repo,bank);load_seconds=time.perf_counter()-load_started
        for index,row in enumerate(contract.requests()):
            if time.monotonic()>deadline:raise TimeoutError("fixed collector deadline")
            live=dict(stage="capture",completed_captures=len(completed))
            name=str(index).zfill(2)+"-"+row["capture_id"]
            result=collect_one(pool,bank,row["request_id"],a.output/name,deadline,live)
            pin=identity(read_exact(a.output/name/"CAPTURE_RESULT.json"))
            completed.append(dict(request_id=row["request_id"],directory=name,capture_result=pin,
                model_family_generation=result["model_family_generation"],
                execution_bindings_sha256=result["execution_bindings_sha256"],
                trace=result["trace"],output=result["output"],physical=result["physical"],
                owner_operations=result["owner_operations"]))
            write_json(a.output/("PROGRESS_"+str(index).zfill(2)+".json"),dict(completed=list(completed)))
        live["stage"]="aggregate"
        physical={axis:sum(row["physical"][axis] for row in completed) for axis in contract.AXES[:3]}
        output_bytes=sum(row["output"]["bytes"] for row in completed)
        operations=sum(row["owner_operations"] for row in completed)
        if (len(completed)!=34 or physical!=dict(zip(contract.AXES[:3],contract.TOTAL_COST[:3]))
                or output_bytes!=contract.TOTAL_COST[3] or operations!=680
                or bank.feature_verifications!=34 or len(bank.read_log)!=68):
            raise ValueError("fixed complete bank counts")
        pool.verify_unchanged()
        if not torch.equal(rng_before,torch.get_rng_state()):raise ValueError("global Torch RNG changed")
        source_after=verify_after(sources)
        if identity(read_exact(a.source_freeze))!=freeze_pin:raise ValueError("source freeze changed")
        input_after=bank.verify_unchanged()
        write_json(a.output/"SOURCE_AFTER.json",source_after)
        write_json(a.output/"POLICY_INPUT_AFTER.json",input_after)
        write_json(a.output/"PAST_READ_LOG.json",dict(reads=bank.read_log,
            feature_verifications=bank.feature_verifications,
            feature_verification_seconds=bank.feature_verification_seconds,future_values_read=False))
        report.update(passed=True,complete=True,dataset_manifest=contract.BANK_MANIFEST,
            policy_manifest=bank.manifest_identity,model_family_generation=pool.generation,
            model_parameter_digests=pool.parameter_digests(),source_unchanged=True,inputs_unchanged=True,
            physical=physical,logical_output_bytes=output_bytes,owner_operations=operations,
            model_load_seconds=load_seconds,past_feature_verification_seconds=bank.feature_verification_seconds,
            past_verification_host_work_excluded_from_neural_MACs=True,
            rng_unchanged=True,captures=34,independent_sampling_unit="capture",
            policy_inputs_include_no_future_values=True,ndu_solver_used=False,
            path_selection="fixed complete prefixes",alternate_interleavings_measured=False,
            conditional_law_identified=False,quality_claim=False,
            torch=str(torch.__version__),torch_git=torch.version.git_version,torch_build=torch.__config__.show(),
            python=sys.version,threads=torch.get_num_threads(),interop=torch.get_num_interop_threads())
        write_json(a.output/"COLLECTION_SEAL.json",report)
        return 0
    except BaseException as error:
        primary=error
        failure=dict(stage=live.get("stage"),error_type=type(error).__name__,error=str(error)[:1024],
            traceback=traceback.format_exc(limit=8)[-4096:],completed=completed,
            model_load_completed=pool is not None,automatic_retry=False,hard_kill_work_recovery_claim=False)
        try:
            from shared_capture_conditional_data_v1.trace_files import failure_context
            failure["context"]=failure_context(live.get("stage"),error,live.get("registry"),
                live.get("controller"),live.get("meter"),dict(
                    completed_captures=len(completed),past_read_log=[] if bank is None else bank.read_log))
        except BaseException as inner:failure["context_error"]=type(inner).__name__+":"+str(inner)[:512]
        try:write_json(a.output/"FAILED.json",failure)
        except BaseException as inner:print("failure evidence write: "+type(inner).__name__,file=sys.stderr)
        traceback.print_exc();return 1
    finally:
        signal.alarm(0);report["elapsed_seconds"]=time.monotonic()-started
        report["resources"]=resources()
        try:write_json(a.output/"COLLECTOR_RECEIPT.json",report)
        except BaseException:
            if primary is None:raise

if __name__=="__main__":raise SystemExit(main())
