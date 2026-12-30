"""One reused original A plus twenty-six actual fixed paths, then offline audits."""
import json
from pathlib import Path
import subprocess
import sys
import time

import torch

from four_modal_joint_v1 import four_contract as contract
from four_modal_joint_v1.four_registry import FourRegistry
from four_modal_ndu_joint_v1 import portfolio
from four_modal_ndu_joint_v1.controller_state import need
from four_modal_joint_v1.qualification_common import identity, models, totals, write_json
from video_forward_owner_v1.forward_meter import ForwardMeter

from .baseline_policy import BASELINES
from .original_a import load_original
from .prefix_checks import PrefixComparisons
from .problem_contract import verify_common
from .trajectory import audit_record


def child(args, index, policy, problem_digest):
    output = Path(args.output)/("baseline_"+str(index).zfill(2))
    command = [sys.executable,"-B",str(Path(__file__).with_name("evaluate_baselines.py")),
        "--mode","baseline","--repo",str(args.repo),"--three-inputs",str(args.three_inputs),
        "--video-inputs",str(args.video_inputs),"--output",str(output),"--policy",policy,
        "--problem-digest",problem_digest,"--source-freeze",str(args.source_freeze),
        "--freeze-sha256",args.freeze_sha256,"--actual-inputs",str(args.actual_inputs),
        "--actual-inputs-sha256",args.actual_inputs_sha256]
    limit = min(45.0,args.deadline-time.monotonic())
    if limit <= 0:
        raise TimeoutError("fixed whole-comparison internal deadline")
    began,error = time.monotonic(),None
    receipt = dict(policy=policy,command=command,timeout_seconds=limit,returncode=None,timed_out=False)
    try:
        with (Path(args.output)/(output.name+".stdout.log")).open("xb") as stdout,(Path(args.output)/(output.name+".stderr.log")).open("xb") as stderr:
            result = subprocess.run(command,stdout=stdout,stderr=stderr,timeout=limit,check=False)
        receipt["returncode"] = result.returncode
    except BaseException as exc:
        error = exc
        receipt.update(timed_out=isinstance(exc,subprocess.TimeoutExpired),
                       error=dict(type=type(exc).__name__,message=str(exc)[:1024]))
        raise
    finally:
        receipt["wall_seconds"] = time.monotonic()-began
        try:
            write_json(Path(args.output)/(output.name+".PROCESS_RECEIPT.json"),receipt)
        except BaseException as save_error:
            if error is None:
                raise
            print("process receipt also failed: "+type(save_error).__name__,file=sys.stderr)
    return output,receipt


def full(args, paths, identities, parsed, evidence):
    output = Path(args.output)
    mark = time.monotonic()
    registry = FourRegistry.from_paths(args.repo,args.three_inputs,args.video_inputs)
    evidence.registry = registry
    host_times = dict(parent_registry_load_seconds=time.monotonic()-mark)
    parameters = registry.parameter_digests()
    meter = ForwardMeter(models(registry))
    try:
        evidence.stage = "reuse_original_A"
        mark = time.monotonic()
        pin,actual_a,a_document,a_metadata = load_original(paths,identities,parsed,registry)
        host_times["original_A_readonly_validation_seconds"] = time.monotonic()-mark
        a_path = output/"A_TRAJECTORY.json"; a_identity = write_json(a_path,a_document)
        write_json(output/"A_REUSE.json",a_metadata)
        mark = time.monotonic()
        original,graph,ids,_,_ = portfolio.build(registry,pin)
        common = verify_common(registry,original,graph,ids)
        common_digest = contract.digest(common)
        host_times["common_graph_and_formula_validation_seconds"] = time.monotonic()-mark
        write_json(output/"COMMON_PROBLEM.json",common)
        prefixes = PrefixComparisons(actual_a,registry)
        records = [audit_record(a_document,a_identity["sha256"])]
        sealed_files = {"ndu":dict(path=str(a_path),**a_identity)}
        summaries,receipts = [],[]
        for index,policy in enumerate(BASELINES):
            evidence.stage = "actual_baseline:"+policy
            folder,receipt = child(args,index,policy,common_digest)
            receipts.append(receipt); evidence.completed.append(dict(policy=policy,process_returncode=receipt["returncode"]))
            need(receipt["returncode"] == 0,"fixed baseline failed; no retry or synthetic completion")
            result_path = folder/"RESULT.json"
            need(result_path.is_file() and result_path.stat().st_size <= 16777216,"bounded complete baseline result")
            result = json.loads(result_path.read_bytes())
            need(result.get("schema") == "hepta.four-baseline-actual-path.v1" and result.get("passed") is True
                 and result.get("policy") == policy and result.get("common_problem_digest") == common_digest
                 and result.get("native_deployment_calls") == 0 and result.get("training_updates") == 0,
                 "actual fixed baseline identity and success")
            trajectory_path = folder/"TRAJECTORY.json"; trajectory_identity = identity(trajectory_path)
            need(trajectory_identity == result["trajectory_identity"],"actual baseline trajectory hash")
            trajectory = json.loads(trajectory_path.read_bytes())
            prefix_result = prefixes.consume(folder,result)
            write_json(folder/"PREFIX_COMPARISONS.json",prefix_result)
            need(prefix_result["passed"],"matching actual model numerical prefixes differ")
            records.append(audit_record(trajectory,trajectory_identity["sha256"]))
            sealed_files[policy] = dict(path=str(trajectory_path),**trajectory_identity)
            progress = trajectory["progress"]
            summaries.append(dict(policy=policy,result_identity=identity(result_path),
                trajectory_identity=trajectory_identity,physical_work=result["physical_work"],
                used_owner_operations=trajectory["used_owner_operations"],
                setup_fee_ticks=result["setup_fee_ticks"],declared_native_work=0,
                selected_modalities=[k for k,p in zip(contract.KINDS,progress) if p],
                completed_modalities=[k for k,p,m in zip(contract.KINDS,progress,contract.MAX_PROGRESS) if p==m],
                execution_wall_seconds=result["execution_wall_seconds"],prefix_comparisons_passed=True))
        need(len(records) == 27 and len(summaries) == 26, "all predeclared policies, without selection or omissions")
        fixed_path = output/"FIXED_AUDIT_RECORDS.json"
        fixed_identity = write_json(fixed_path,records)
        sealed_files["fixed_audit_records"] = dict(path=str(fixed_path),**fixed_identity)
        seal_path = output/"SEALED_TRAJECTORIES.json"
        seal_identity = write_json(seal_path,dict(schema="hepta.four-baseline-trajectories-sealed.v1",
            trajectory_count=27,all_actual_paths_complete=True,new_ndu_deployment_calls=0,
            common_problem_digest=common_digest,files=sealed_files,numerical_reference_opened=False))
        write_json(output/"ALL_PREFIX_COMPARISONS.json",prefixes.records)
        from .value_audit import evaluate
        values = evaluate(args,paths,records,common,a_metadata,seal_path,seal_identity["sha256"],evidence)
        need(registry.parameter_digests() == parameters and torch.equal(args.rng_before,torch.get_rng_state())
             and all(x == 0 for x in totals(meter.rows).values())
             and all(x == 0 for x in registry.raw_attempts.values()), "parent A reuse/audit must not execute new model paths")
        checked = [x for x in prefixes.records if not x["reference_seed"]]
        return dict(schema="hepta.four-baseline-complete-setup-evaluation.v1",passed=True,execution_complete=True,
            source_freeze_sha256=args.freeze_sha256,actual_inputs_sha256=args.actual_inputs_sha256,
            common_problem_digest=common_digest,original_A=a_metadata,original_A_rerun=False,
            new_actual_baseline_paths=26,policies=27,baseline_summaries=summaries,child_processes=receipts,
            actual_trajectory_seal=seal_identity,values=values,parent_model_hooks=meter.rows,host_observed_times=host_times,
            prefix_checks=dict(records=len(checked),all_passed=all(x["passed"] for x in checked),
                equal_state_prefix_comparisons=sum(x["actual_equal_state_prefix_available"] for x in checked),
                original_A_history_elements_checked_with_repetition=sum(x["original_A_output_prefix_count"] for x in checked),
                original_A_rng_comparisons=sum(x["original_A_rng_at_equal_readout_count_compared"] for x in checked),
                unavailable_A_intermediate_states_not_reconstructed=True,full_payload_identity_claim=False),
            native_deployment_calls=0,offline_native_calls=3,training_updates=0,
            host_and_audit_cost_separate_from_declared_native_setup=True,conditional_variance=0,
            same_semantic_multimodal_context_claim=False,natural_quality_or_new_holdout_claim=False,
            superiority_is_not_a_success_gate=True)
    finally:
        meter.close()
