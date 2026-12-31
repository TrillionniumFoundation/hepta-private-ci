"""Finite real-input qualification with a fresh-process, fenced state-only resume."""
import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

REPO=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(REPO))

import torch

from experiments.multimodal_output_portfolio.forward_process_interface_20261229.shared_budget import BudgetOwner
from experiments.multimodal_output_portfolio.forward_process_interface_20261229.budget_types import Cost
from model_store import CHECKPOINTS, ModelStore, RESOURCE_PROFILE
from owner_bridge import OwnerProcess, physical_projection
from qualification_helpers import (GlobalMeter, MAIN_LIMITS, OBJECTIVE, OBJECTIVE_DIGEST,
    direct_reference, prefix, private_torch_save, reference_comparison, register_processes, suffix, write_json)
from qualification_negatives import before_resume, after_resume
from real_adapters import CAPABILITIES
from state_codec import clone_tree, tree_digest

MANIFEST_SHA256="b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998"
RAW_FILES=("text.tokens.u8","image.pixels.u8","speech.pcm.s16le","speech.valid.u32le")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def resume(args,store,output):
    request_raw=Path(args.resume_request).read_bytes()
    if len(request_raw)>65536 or sha(request_raw)!=args.resume_request_sha256:
        raise ValueError("frozen independent resume request")
    request=json.loads(request_raw)
    if (request["model_generation"]!=store.generation or request["objective_digest"]!=OBJECTIVE_DIGEST
            or request["run_id"]!="resumed" or set(request["snapshots"])!={"text","image","speech"}):
        raise ValueError("independent resume identities")
    absent={name:not (Path(args.private_inputs)/name).exists() for name in RAW_FILES}
    if not all(absent.values()):
        raise ValueError("independent resume directory must not contain raw inputs")
    owner=BudgetOwner(request["owner_path"])
    processes={}
    for kind in ("text","image","speech"):
        adapter,binding=store.adapter(kind,request["input_digests"][kind],OBJECTIVE_DIGEST)
        snap=request["snapshots"][kind]
        processes[kind]=OwnerProcess.restore(owner,adapter,binding,snap["path"],snap["sha256"])
    meter=GlobalMeter(store.models)
    records=suffix(processes)
    meter.close()
    payloads={kind:p.payload for kind,p in processes.items()}
    private_torch_save(output/"FINAL_PAYLOADS.pt",payloads)
    final_raw=(output/"FINAL_PAYLOADS.pt").read_bytes()
    result=dict(schema="hepta.real-forward-independent-resume.v1",passed=True,
        raw_inputs_absent=absent,raw_input_loader_invoked=False,checkpoint_sha256=CHECKPOINTS,
        model_generation=store.generation,parameter_digests=store.parameter_digests(),
        final_payloads=dict(bytes=len(final_raw),sha256=sha(final_raw),state_digests={k:tree_digest(v) for k,v in payloads.items()}),
        frontiers={k:asdict(p.frontier) for k,p in processes.items()},physical_records=records,
        measured_model_forwards=meter.rows,remaining=owner.inspect("resumed")["run"]["remaining"],
        external_delivery_acknowledged=False)
    return result


def run_child(args,store,output,owner_path,input_digests,snapshots):
    inputs=output/"resume_weights_only"
    inputs.mkdir(mode=0o700)
    names=["INPUT_MANIFEST.json","text.pt","image.pt","speech.pt","image.config.json","speech.config.json"]
    for name in names:
        raw=(Path(args.private_inputs)/name).read_bytes()
        with os.fdopen(os.open(inputs/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:
            f.write(raw)
    request=dict(schema="hepta.real-forward-resume-request.v1",owner_path=str(owner_path),run_id="resumed",
        input_digests=input_digests,snapshots=snapshots,model_generation=store.generation,objective_digest=OBJECTIVE_DIGEST)
    request_raw=write_json(output/"RESUME_REQUEST.json",request)
    child_output=output/"resume_child"
    command=[sys.executable,"-B",str(Path(__file__).resolve()),"--mode","resume","--repo",str(REPO),
        "--private-inputs",str(inputs),"--manifest-sha256",args.manifest_sha256,"--output",str(child_output),
        "--resume-request",str(output/"RESUME_REQUEST.json"),"--resume-request-sha256",sha(request_raw)]
    started=time.monotonic()
    timed_out=False
    out_path,err_path=output/"resume.stdout.log",output/"resume.stderr.log"
    with out_path.open("xb") as out,err_path.open("xb") as err:
        child=subprocess.Popen(command,stdout=out,stderr=err)
        try:
            code=child.wait(timeout=60)
        except subprocess.TimeoutExpired:
            timed_out=True
            try:
                child.kill()
            except ProcessLookupError:
                pass
            code=child.wait(timeout=3)
    child_receipt=dict(command=command,exit_code=code,timed_out=timed_out,wall_seconds=time.monotonic()-started,
        stdout_sha256=sha(out_path.read_bytes()),stderr_sha256=sha(err_path.read_bytes()))
    write_json(output/"RESUME_PROCESS_RECEIPT.json",child_receipt)
    if code!=0 or timed_out:
        raise RuntimeError("independent resume child failed; original stdout/stderr retained")
    report_raw=(child_output/"QUALIFICATION.json").read_bytes()
    report=json.loads(report_raw)
    payload_raw=(child_output/"FINAL_PAYLOADS.pt").read_bytes()
    if len(payload_raw)!=report["final_payloads"]["bytes"] or sha(payload_raw)!=report["final_payloads"]["sha256"]:
        raise ValueError("independent resume final payload identity")
    import io
    payloads=torch.load(io.BytesIO(payload_raw),weights_only=True,map_location="cpu")
    return report,payloads,dict(child_receipt,report_sha256=sha(report_raw))


def full(args,store,output):
    inputs=store.raw_inputs()
    input_digests={kind:tree_digest(value) for kind,value in inputs.items()}
    original_parameters=store.parameter_digests()
    meter=GlobalMeter(store.models)
    reference=direct_reference(store,inputs)
    private_torch_save(output/"DIRECT_REFERENCE.pt",reference)
    owner_path=output/"shared_budget.sqlite"
    owner=BudgetOwner.create(owner_path)
    baseline=register_processes(owner,"uninterrupted",store,input_digests)
    baseline_records,initial=prefix(baseline,inputs)
    after_five=clone_tree(baseline["text"].payload)
    baseline_records+=suffix(baseline)
    comparison=reference_comparison(reference,initial,baseline,after_five)
    private_torch_save(output/"UNINTERRUPTED_PAYLOADS.pt",{k:p.payload for k,p in baseline.items()})
    interrupted=register_processes(owner,"resumed",store,input_digests)
    before_records,interrupted_initial=prefix(interrupted,inputs)
    initial_equal={k:tree_digest(initial[k])==tree_digest(interrupted_initial[k]) for k in initial}
    snapshots={}
    for kind,p in interrupted.items():
        path=output/(kind+".snapshot.pt")
        snapshots[kind]=dict(p.snapshot(path),path=str(path))
    negatives=before_resume(owner,store,inputs,input_digests,interrupted,snapshots)
    write_json(output/"BEFORE_RESUME.json",dict(initial_equal=initial_equal,
        input_digests=input_digests,snapshots=snapshots,negative_probes=negatives,
        budget_observation=owner.inspect("resumed")))
    child,payloads,child_receipt=run_child(args,store,output,owner_path,input_digests,snapshots)
    final_equal={k:tree_digest(baseline[k].payload)==tree_digest(payloads[k]) for k in baseline}
    resumed_records=before_records+child["physical_records"]
    causal_equal=physical_projection(baseline_records)==physical_projection(resumed_records)
    reservations_equal=owner.reservation_projection("uninterrupted")==owner.reservation_projection("resumed")
    negatives.update(after_resume(owner,store,inputs,input_digests,baseline,interrupted,snapshots))
    final_parameters=store.parameter_digests()
    meter.close()
    main_runs={name:owner.inspect(name) for name in ("uninterrupted","resumed")}
    observed={axis:sum(row["observed_cost"][axis] for row in baseline_records) for axis in asdict(MAIN_LIMITS)}
    gates=dict(direct_historical_forward_fidelity=comparison["passed"],initial_states_identical=all(initial_equal.values()),
        independent_child_passed=child["passed"],fresh_reload_parameters_identical=child["parameter_digests"]==original_parameters,
        final_state_rng_history_identical=all(final_equal.values()),causal_physical_action_trace_identical=causal_equal,
        unordered_reservation_projection_identical=reservations_equal,
        successful_physical_cost_equals_frozen_limit=observed==asdict(MAIN_LIMITS),
        both_completed_run_budgets_exactly_zero=all(row["run"]["remaining"]==asdict(Cost()) for row in main_runs.values()),
        all_three_fenced_epochs_advanced=all(value["epoch"]==1 for value in child["frontiers"].values()),
        no_parameter_updates=original_parameters==final_parameters,all_negative_probes=all(row["passed"] for row in negatives.values()),
        only_three_real_modalities_required=OBJECTIVE["required_modalities"]==["text","image","speech"],
        video_is_unavailable=CAPABILITIES["video"]["available"] is False,
        independent_resume_has_no_raw_inputs=all(child["raw_inputs_absent"].values()),
        compact_snapshot_storages=all(t["logical_bytes"]==t["storage_bytes"] for s in snapshots.values() for t in s["tensors"]))
    return dict(schema="hepta.real-forward-qualified-three-request-profile.v1",passed=all(gates.values()),gates=gates,
        objective=OBJECTIVE,objective_digest=OBJECTIVE_DIGEST,capabilities=CAPABILITIES,
        input_manifest_sha256=args.manifest_sha256,input_provenance=store.manifest["selection"],input_digests=input_digests,
        selected_checkpoint_sha256=CHECKPOINTS,model_generation=store.generation,resource_profile=RESOURCE_PROFILE,
        direct_reference=comparison,initial_state_equalities=initial_equal,final_state_equalities=final_equal,
        successful_run_limits=asdict(MAIN_LIMITS),successful_observed_cost=observed,negative_probes=negatives,
        child_receipt=child_receipt,child_report=child,snapshots=snapshots,main_budget_observations=main_runs,
        uninterrupted_physical_records=baseline_records,resumed_physical_records=resumed_records,
        all_parent_measured_model_forwards=meter.rows,all_child_measured_model_forwards=child["measured_model_forwards"],
        reservation_projection_is_causally_ordered=False,external_delivery_acknowledged=False,
        qualification_reference_and_negative_probe_compute_is_outside_main_run_limits=True,
        original_models_retrained=False,teacher_forced_or_future_target_generation_inputs=False,
        missing_required_video_can_be_replaced_by_dummy_or_zero_score=False,
        limits=["Three unrelated real TRAIN inputs; no same-context multimodal claim.",
                "Functional and resource qualification only; existing unfavorable quality baselines remain.",
                "No new NDU value calibration, scheduler optimality or native MP1 four-output acceptance.",
                "Output bytes describe committed returned tensors; external delivery acknowledgement is unproved.",
                "A process can stop without output; that does not satisfy a required-modality completion.",
                "Owner reservation may survive a crash before Torch; reservation alone is not observed physical work."])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=("full","resume"),default="full")
    parser.add_argument("--repo",required=True)
    parser.add_argument("--private-inputs",required=True)
    parser.add_argument("--manifest-sha256",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--resume-request")
    parser.add_argument("--resume-request-sha256")
    args=parser.parse_args()
    if Path(args.repo).resolve()!=REPO or args.manifest_sha256!=MANIFEST_SHA256:
        raise ValueError("canonical source tree or frozen original inputs mismatch")
    if args.mode=="resume" and (not args.resume_request or not args.resume_request_sha256):
        raise ValueError("fresh resume requires an exact request identity")
    if args.mode=="full" and (args.resume_request is not None or args.resume_request_sha256 is not None):
        raise ValueError("full qualification does not accept a resume request")
    output=Path(args.output).resolve()
    if output.exists() or output==REPO or REPO in output.parents:
        raise ValueError("new private output directory outside the repository required")
    output.mkdir(mode=0o700,parents=True)
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    ambient_before=torch.get_rng_state().clone()
    started=time.monotonic()
    store=ModelStore(REPO,args.private_inputs,args.manifest_sha256)
    loader_rng_preserved=torch.equal(ambient_before,torch.get_rng_state())
    result=full(args,store,output) if args.mode=="full" else resume(args,store,output)
    ambient_preserved=torch.equal(ambient_before,torch.get_rng_state())
    limits=resource.getrlimit(resource.RLIMIT_AS)
    result.update(elapsed_seconds=time.monotonic()-started,
        global_rng_preserved_during_load=loader_rng_preserved,global_rng_preserved_through_execution=ambient_preserved,
        environment=dict(python=sys.version,torch=torch.__version__,torch_threads=torch.get_num_threads(),
            torch_interop_threads=torch.get_num_interop_threads(),affinity=sorted(os.sched_getaffinity(0)),
            rlimit_as_soft_bytes=limits[0],rlimit_as_hard_bytes=limits[1],
            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            child_max_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))
    resource_observed=limits==(2147483648,2147483648) and 1<=len(os.sched_getaffinity(0))<=2
    result["gates"]=dict(result.get("gates",{}),ambient_rng_preserved=ambient_preserved,
        loading_preserves_ambient_rng=loader_rng_preserved,bounded_actual_as_and_affinity=resource_observed)
    result["passed"]=result["passed"] and all(result["gates"].values())
    raw=write_json(output/"QUALIFICATION.json",result)
    print(json.dumps(dict(passed=result["passed"],mode=args.mode,report_bytes=len(raw),report_sha256=sha(raw))))
    return 0 if result["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
