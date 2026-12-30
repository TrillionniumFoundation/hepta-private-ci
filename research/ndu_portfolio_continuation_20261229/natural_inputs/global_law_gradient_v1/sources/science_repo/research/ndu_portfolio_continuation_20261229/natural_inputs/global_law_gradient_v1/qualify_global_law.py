"""Fixed eight-forward qualification of one global law with chunked gradients."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time

EXPECTED=dict(full_forward_entries=8,full_forward_completed=8,stem_entries=8,
    decoder_entries=8,completed_block_events=1472,completed_dense_macs=9908224,
    completed_output_tensor_bytes=312320)


def environment(torch):
    affinity=sorted(os.sched_getaffinity(0));space=list(resource.getrlimit(resource.RLIMIT_AS))
    if len(affinity)!=1 or space!=[17179869184,17179869184]:
        raise ValueError("frozen single CPU affinity and per-process AS16GiB")
    if str(torch.__version__)!="2.9.1+cpu" or torch.version.cuda is not None:
        raise ValueError("frozen original CPU Torch2.9.1 profile")
    observation=None
    try:
        rows=Path("/proc/self/cgroup").read_text().splitlines()
        own=[row.split("::",1)[1] for row in rows if row.startswith("0::")]
        if len(own)==1:
            root=Path("/sys/fs/cgroup")/own[0].lstrip("/")
            observation=dict(path=str(root),memory_max=(root/"memory.max").read_text().strip(),
                cpu_max=(root/"cpu.max").read_text().strip(),
                own_pid_present=str(os.getpid()) in (root/"cgroup.procs").read_text().split())
    except (OSError,ValueError) as error:
        observation=dict(error_type=type(error).__name__,error=str(error)[:512])
    return dict(python=platform.python_version(),executable=sys.executable,
        torch=str(torch.__version__),torch_git=torch.version.git_version,
        torch_build=torch.__config__.show(),affinity=affinity,per_process_as_bytes=space,
        torch_threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads(),
        cgroup_observation=observation,requested_H_memory_max_bytes=2147483648,
        request_and_AS_are_not_aggregate_enforcement=True,internal_seconds=180,
        scientific_tree_seconds=240,external_H_seconds=600)


def execute(args):
    os.umask(0o077);began=time.monotonic()
    current=Path(__file__).resolve().parent
    legacy=current.parent/"content_ndu_gradient_v1"
    sys.path.insert(0,str(legacy));sys.path.insert(0,str(current))
    from qualification_io import Evidence,ForwardMeter,source_snapshot
    evidence=Evidence(args.output);evidence.started=began;evidence.deadline=began+180
    report=dict(schema="hepta.global-law-chunk-gradient-qualification.v1",
        passed=False,execution_complete=False,reports=[],model_forwards=None,
        training_updates=0,optimizer_steps=0,native_calls=0,
        first_order_only=True,separate_modality_laws=True,
        same_semantic_multimodal_claim=False,new_quality_or_generalization_claim=False,
        source_freeze_sha256=args.freeze_sha256,input_manifest_sha256=args.input_manifest_sha256,
        prior_manifest_sha256=args.prior_manifest_sha256)
    before=priors=loaded=torch=rng=None;guards={}
    signal.signal(signal.SIGALRM,lambda signum,frame:(_ for _ in ()).throw(
        TimeoutError("fixed global-law qualification deadline")))
    signal.alarm(180)
    try:
        evidence.emit("source_and_original_prerequisites")
        before=source_snapshot(args.repo,args.source_freeze,args.freeze_sha256)
        evidence.write_json("SOURCE_BEFORE.json",before)
        import torch as torch_module
        torch=torch_module;torch.set_num_threads(1);torch.set_num_interop_threads(1)
        report["environment"]=environment(torch);evidence.write_json("ENVIRONMENT.json",report["environment"])
        rng=torch.get_rng_state().clone()
        from global_law_state import prior_evidence
        from global_law_run import run_modality
        from model_data import inputs,module_types,construct,unchanged_inputs
        from qualified_implicit_ndu import Trace
        priors=prior_evidence(args.prior_inputs,args.prior_manifest_sha256)
        if priors["input_manifest_sha256"]!=args.input_manifest_sha256:
            raise ValueError("original complete-batch input identity")
        evidence.write_json("PRIOR_BEFORE.json",priors)
        loaded=inputs(args.inputs,args.input_manifest_sha256);evidence.input_files=loaded["before"]
        evidence.write_json("INPUT_BEFORE.json",loaded["before"])
        modules,types=module_types(args.repo)
        evidence.trace=Trace(maximum_calls=4);evidence.meter=ForwardMeter(evidence)
        for kind in ("image","speech"):
            evidence.emit(kind+".construct_original")
            model,metadata=construct(kind,loaded,modules,types)
            evidence.meter.attach(kind,model)
            try:
                report["reports"].append(run_modality(model,kind,loaded,args.prior_inputs,
                    priors,evidence,metadata,args.freeze_sha256))
            finally:
                evidence.meter.detach()
            del model
        trace=evidence.trace.records
        forwards=[row for row in trace if row["phase"]=="forward"]
        backwards=[row for row in trace if row["phase"]=="backward"]
        counts=evidence.meter.totals()
        report.update(execution_complete=True,actual_forward_counts=counts,expected_forward_counts=EXPECTED,
            model_forwards=counts["full_forward_completed"],implicit_forward_calls=len(forwards),
            implicit_backward_calls=len(backwards),scalar_iterations=sum(row["scalar_iterations"] for row in forwards),
            model_backward_attempts=sum(row["model_backward_attempts"] for row in report["reports"]),
            model_backward_completed=sum(row["model_backward_completed"] for row in report["reports"]),
            old_oracle_tensor_loads=4,first_pass_saved_tensor_loads=4,
            interface_rejection_cases=len(report["reports"][0]["interface_rejections"]["records"]),
            private_tensor_files=dict(evidence.private_files))
        report["counts_match"]=(counts==EXPECTED and len(forwards)==2 and len(backwards)==2
            and len(trace)==4 and all(row["status"]=="SUCCEEDED" for row in trace)
            and report["scalar_iterations"]==160
            and report["model_backward_attempts"]==report["model_backward_completed"]==4
            and report["interface_rejection_cases"]==6 and len(evidence.private_files)==14)
        report["private_artifact_size_gate"]=(sum(row["bytes"] for row in evidence.private_files.values())<=32*1024*1024
            and all(row["bytes"]<=4*1024*1024 for row in evidence.private_files.values()))
        report["passed"]=(report["counts_match"] and report["private_artifact_size_gate"]
                          and all(row["passed"] for row in report["reports"]))
    except BaseException as error:
        report.update(passed=False,error_type=type(error).__name__,error=str(error)[:1024])
        evidence.preserve_failure(error)
    finally:
        signal.alarm(0)
        checks=[]
        if before is not None:
            checks.append(("sources_unchanged",lambda:source_snapshot(args.repo,args.source_freeze,args.freeze_sha256)==before))
        if priors is not None:
            checks.append(("priors_unchanged",lambda:prior_evidence(args.prior_inputs,args.prior_manifest_sha256)==priors))
        if loaded is not None:
            checks.append(("inputs_unchanged",lambda:unchanged_inputs(loaded)))
        if torch is not None and rng is not None:
            checks.append(("global_rng_unchanged",lambda:torch.equal(rng,torch.get_rng_state())))
        for name,check in checks:
            try:guards[name]=bool(check())
            except BaseException as error:
                guards[name]=False;evidence.retention_errors.append(dict(stage=name,type=type(error).__name__,error=str(error)[:512]))
        if evidence.meter is not None:
            try:
                evidence.meter.detach();evidence.write_json("FORWARD_METER.json",evidence.meter.snapshot())
            except BaseException as error:
                evidence.retention_errors.append(dict(stage="meter",type=type(error).__name__,error=str(error)[:512]))
        if evidence.trace is not None:
            try:evidence.write_json("IMPLICIT_TRACE.json",dict(records=evidence.trace.records))
            except BaseException as error:
                evidence.retention_errors.append(dict(stage="trace",type=type(error).__name__,error=str(error)[:512]))
        report.update(guards=guards,elapsed_seconds=time.monotonic()-began,
            peak_self_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            private_tensor_files=dict(evidence.private_files),retention_errors=list(evidence.retention_errors),
            current_evidence=evidence.snapshot(),no_automatic_scientific_retry=True,
            memory_qualification_scope="One replay graph at a time; retained oracle and output evidence also use memory.",
            dense_MAC_excludes_backward_nonlinear_root_hashing_and_IO=True,
            missing_or_failed_work_is_not_assumed_zero=True)
        report["passed"]=report["passed"] and len(guards)==4 and all(guards.values()) and not evidence.retention_errors
        try:evidence.write_json("QUALIFICATION.json",report)
        except BaseException as error:
            report["passed"]=False;evidence.preserve_failure(error)
    print(json.dumps({key:report.get(key) for key in ("passed","execution_complete","counts_match",
        "model_forwards","implicit_forward_calls","implicit_backward_calls","model_backward_completed","error")},sort_keys=True))
    return 0 if report["passed"] else 1


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("repo","inputs","input-manifest-sha256","source-freeze","freeze-sha256",
                 "prior-inputs","prior-manifest-sha256","output"):
        parser.add_argument("--"+name,required=True)
    raise SystemExit(execute(parser.parse_args()))
