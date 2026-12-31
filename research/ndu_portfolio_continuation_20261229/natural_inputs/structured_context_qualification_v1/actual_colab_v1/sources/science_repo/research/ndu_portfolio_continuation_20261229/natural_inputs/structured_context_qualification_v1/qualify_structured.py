"""One fixed SOURCE_ONLY-until-admitted structured-context qualification entry."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

HERE = Path(__file__).resolve().parent

def configure_process():
    os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",
                      VECLIB_MAXIMUM_THREADS="1",NUMEXPR_NUM_THREADS="1",
                      PYTHONDONTWRITEBYTECODE="1")
    affinity_before = sorted(os.sched_getaffinity(0))
    if not affinity_before:
        raise ValueError("one available CPU required")
    os.sched_setaffinity(0,{affinity_before[0]})
    limit = 16*1024**3
    resource.setrlimit(resource.RLIMIT_AS,(limit,limit))
    return dict(affinity_before=affinity_before,affinity=sorted(os.sched_getaffinity(0)),
        address_space_limit_bytes=list(resource.getrlimit(resource.RLIMIT_AS)),
        aggregate_memory_cap_not_established_by_address_space_limit=True)

def cgroup_observation():
    records = {}
    for name in ("memory.max","memory.current","memory.peak"):
        path = Path("/sys/fs/cgroup")/name
        try:
            value = path.read_text()
            if len(value)>256:
                raise ValueError("bounded cgroup field")
            records[name] = value.strip()
        except BaseException as error:
            records[name] = dict(error_type=type(error).__name__,error=str(error)[:256])
    return dict(observed_files=records,
        process_membership_and_aggregate_enforcement_require_external_evidence=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo",required=True)
    parser.add_argument("--inputs",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--source-freeze",required=True)
    parser.add_argument("--freeze-sha256",required=True)
    parser.add_argument("--environment",required=True)
    parser.add_argument("--environment-sha256",required=True)
    args = parser.parse_args()
    resources = configure_process()
    sys.path.insert(0,str(HERE))
    import torch
    from model_data import inputs,unchanged_inputs,module_types
    from qualified_context_io import same_tensor,tensor_digest
    from structured_cases import INPUT_SHA256,EXPECTED,RESOURCE
    from structured_io import StructuredEvidence,read_json_exact,source_snapshot
    from structured_meter import StructuredMeter
    from structured_run import run_modality
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    ev = StructuredEvidence(args.output)
    loaded = None
    global_rng = torch.get_rng_state().clone()
    source_before = None
    try:
        ev.emit("source_and_environment_gate")
        source_before = source_snapshot(args.repo,args.source_freeze,args.freeze_sha256)
        ev.write_json("SOURCE_BEFORE.json",source_before)
        expected_env,environment_identity = read_json_exact(args.environment,args.environment_sha256)
        actual_environment = dict(python_version=platform.python_version(),torch_version=torch.__version__,
            torch_git_version=torch.version.git_version,cuda_version=torch.version.cuda,
            torch_config_sha256=hashlib.sha256(torch.__config__.show().encode()).hexdigest(),
            dtype="torch.float64",device="cpu")
        if (expected_env["schema"]!="hepta.structured-context-execution-environment.v1"
                or expected_env["source_freeze_sha256"]!=args.freeze_sha256
                or expected_env["environment"]!=actual_environment
                or actual_environment["cuda_version"] is not None):
            raise ValueError("exact execution environment must be bound after its prerequisite gate")
        ev.write_json("ENVIRONMENT.json",dict(actual=actual_environment,binding=environment_identity,
            prerequisite_binding=expected_env.get("prerequisite_binding"),
            resources=resources,torch_threads=torch.get_num_threads(),
            torch_interop_threads=torch.get_num_interop_threads(),cgroup=cgroup_observation()))
        loaded = inputs(args.inputs,INPUT_SHA256)
        ev.input_files = loaded["before"]
        ev.write_json("INPUT_BEFORE.json",loaded["before"])
        modules,types = module_types(args.repo)
        ev.meter = StructuredMeter(ev)
        reports = {}
        for kind in ("image","speech"):
            reports[kind] = run_modality(ev,kind,loaded,modules,types,args.freeze_sha256)
        ev.emit("all_fixed_cases_completed")
        after = source_snapshot(args.repo,args.source_freeze,args.freeze_sha256)
        input_unchanged = unchanged_inputs(loaded)
        environment_after,_ = read_json_exact(args.environment,args.environment_sha256)
        final_identity_passed = after==source_before and input_unchanged and environment_after==expected_env
        ev.write_json("SOURCE_AFTER.json",after)
        ev.write_json("INPUT_AFTER.json",loaded["before"])
        global_rng_unchanged = same_tensor(torch.get_rng_state(),global_rng)
        meter = ev.meter.snapshot()
        expected_total = {key:sum(EXPECTED[k][key] for k in EXPECTED) for key in EXPECTED["image"]}
        complete = (meter["counts"]==expected_total and not ev.private_live
                    and len(ev.private_files)==RESOURCE["private_files_on_success"])
        result = dict(schema="hepta.structured-context-qualification.v1",reports=reports,
            source_freeze_sha256=args.freeze_sha256,environment_identity=environment_identity,
            actual_meter=meter,actual_backward=ev.backward,episodes=ev.episodes,
            auxiliary=ev.auxiliary,private_files=ev.private_files,
            final_source_input_environment_unchanged=final_identity_passed,
            global_rng_unchanged=global_rng_unchanged,global_rng_sha256=tensor_digest(global_rng),
            expected_total_meter=expected_total,complete_fixed_work=complete,
            functional_identity_passed=all(r["functional_identity_passed"] for r in reports.values()),
            head_signal_and_fd_passed=all(r["head_signal_and_fd_passed"] for r in reports.values()),
            training_updates=0,scalar_root_calls=0,native_calls=0,
            fixed_samples_are_independent_train_examples=True,
            no_generalization_semantic_alignment_owner_or_production_restore_claim=True,
            elapsed_seconds=time.monotonic()-ev.started,
            peak_process_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            address_space_is_not_an_aggregate_memory_proof=True,
            retention_errors=ev.retention_errors)
        result["passed"] = (all(r["passed"] for r in reports.values()) and final_identity_passed
            and global_rng_unchanged and complete and not ev.retention_errors)
        result["status"] = "PASSED" if result["passed"] else "FAILED_FIXED_GATES"
        ev.emit("final_report_ready",dict(passed=result["passed"]))
        ev.write_json("QUALIFICATION.json",result)
        return 0 if result["passed"] else 1
    except BaseException as error:
        ev.preserve_failure(error)
        try:
            if loaded is not None:
                ev.write_json("FAILED_INPUT_AFTER.json",dict(unchanged=unchanged_inputs(loaded)))
            if source_before is not None:
                ev.write_json("FAILED_SOURCE_AFTER.json",source_snapshot(args.repo,args.source_freeze,args.freeze_sha256))
        except BaseException as after_error:
            ev.retention_errors.append(dict(type=type(after_error).__name__,error=str(after_error)[:512]))
        try:
            ev.write_json("FAILURE_POSTCHECKS.json",dict(retention_errors=ev.retention_errors,
                private_files=ev.private_files,observed_meter=ev.meter.snapshot() if ev.meter else None))
        except BaseException:
            pass
        raise
    finally:
        primary_exception_active = sys.exc_info()[0] is not None
        if ev.meter is not None:
            try:
                ev.meter.detach()
            except BaseException as detach_error:
                ev.retention_errors.append(dict(stage="detach",type=type(detach_error).__name__,
                                                error=str(detach_error)[:512]))
                if not primary_exception_active:
                    ev.preserve_failure(detach_error)
                    raise

if __name__=="__main__":
    raise SystemExit(main())
