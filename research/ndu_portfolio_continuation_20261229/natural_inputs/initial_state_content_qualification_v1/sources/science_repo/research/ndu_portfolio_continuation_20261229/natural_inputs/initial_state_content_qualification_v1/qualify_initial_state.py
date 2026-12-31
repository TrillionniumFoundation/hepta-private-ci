"""Fixed initial-state real-content qualification. No optimizer or native solver."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

AS_BYTES = 16*1024**3
EXPECTED_BACKWARDS = dict(implicit_attempts=4,implicit_completed=4,
    chain_attempts=4,chain_completed=4,local_attempts=6,local_completed=6)


def run_modality(kind, loaded, modules, types, evidence):
    import torch
    from model_data import batch,construct
    from initial_common import (MODES,INIT_SEEDS,DIRECTION_SEEDS,construct_adapters,
        exact_state,fixed_directions,flags,restore,same_tensor,snapshot)
    from initial_baselines import run_baselines
    from initial_gradients import run_mode
    from initial_negative_cases import run_negatives
    evidence.emit(kind+".construct_fixed_modules")
    model,metadata = construct(kind,loaded,modules,types)
    conditioners,adapters = construct_adapters(model,kind)
    source,target,lengths = batch(kind,loaded)
    model_state,model_flags = snapshot(model),flags(model)
    head_states = {role:snapshot(module) for role,module in conditioners.items()}
    head_flags = {role:flags(module) for role,module in conditioners.items()}
    source_before,target_before = source.detach().clone(),target.detach().clone()
    lengths_before = lengths.detach().clone() if lengths is not None else None
    directions = fixed_directions(conditioners["learned"],kind)
    record = dict(kind=kind,status="STARTED",original_model_metadata=metadata,
        initial_head_seed=INIT_SEEDS[kind],weight_direction_seed=DIRECTION_SEEDS[kind],
        deterministic_bias_direction="ones/sqrt128",initial_head_trained=False,
        original_parameter_count=sum(v.numel() for v in model.parameters()),
        original_active_parameter_count=sum(v.numel() for v in model.parameters() if v.requires_grad),
        learned_head_parameter_count=sum(v.numel() for v in conditioners["learned"].parameters()),
        legacy_head_parameter_count=sum(v.numel() for v in conditioners["legacy"].parameters()),
        original_parameter_flags=model_flags,head_parameter_flags=head_flags,
        modes=[],negative_interfaces=None,legacy_controls=None)
    evidence.live[kind+".modality"] = record
    try:
        evidence.save_tensors(kind+".ORIGINAL_MODEL.pt",model_state)
        for role,state in head_states.items():
            evidence.save_tensors(kind+"."+role+".ORIGINAL_HEAD.pt",state)
        evidence.save_tensors(kind+".DIRECTIONS.pt",directions)
        evidence.save_tensors(kind+".TRAIN_BATCH.pt",dict(source=source,target=target,lengths=lengths))
        evidence.meter.attach(kind,model,conditioners,list(adapters.values()))
        record["legacy_controls"] = run_baselines(model,adapters,kind,source,target,lengths,evidence)
        record["negative_interfaces"] = run_negatives(
            kind,model,conditioners["learned"],adapters["initial_only"],source,lengths,evidence)
        for mode in MODES:
            # Weak signals are completed diagnostic records, never adaptive retries.
            record["modes"].append(run_mode(
                adapters[mode],kind,source,target,lengths,directions,evidence,mode))
        record["status"] = "COMPLETED"
    finally:
        prior_error = sys.exc_info()[1]
        try:
            restore(model,model_state)
            for role,module in conditioners.items():
                restore(module,head_states[role])
            record["original_model_restored_exact"] = exact_state(model,model_state)
            record["all_heads_restored_exact"] = all(
                exact_state(module,head_states[role]) for role,module in conditioners.items())
            record["parameter_flags_unchanged"] = model_flags==flags(model) and all(
                head_flags[role]==flags(module) for role,module in conditioners.items())
            record["inputs_targets_lengths_unchanged"] = same_tensor(source,source_before) and same_tensor(target,target_before) and (
                lengths is None if lengths_before is None else same_tensor(lengths,lengths_before))
            record["all_parameter_grad_buffers_empty"] = all(
                value.grad is None for module in [model,*conditioners.values()] for value in module.parameters())
            record["leaf_input_grad_buffer_empty"] = source.grad is None
            evidence.save_tensors(kind+".RESTORED_MODEL.pt",model.state_dict())
            for role,module in conditioners.items():
                evidence.save_tensors(kind+"."+role+".FINAL_HEAD.pt",module.state_dict())
            if not all(record[k] for k in ("original_model_restored_exact","all_heads_restored_exact",
                    "parameter_flags_unchanged","inputs_targets_lengths_unchanged",
                    "all_parameter_grad_buffers_empty","leaf_input_grad_buffer_empty")):
                raise AssertionError("exact final original model/head/input/flags restoration")
        except BaseException as error:
            record["status"],record["passed"] = "RESTORE_FAILED",False
            evidence.retention_errors.append(dict(stage=kind+".final_restoration",
                type=type(error).__name__,error=str(error)[:512]))
            if prior_error is None:
                raise
        finally:
            evidence.meter.detach()
    record["passed"] = (record["legacy_controls"]["passed"] and record["negative_interfaces"]["passed"]
        and len(record["modes"])==2 and all(row["passed"] for row in record["modes"]))
    evidence.completed.append(kind)
    evidence.write_json(kind+".QUALIFICATION.json",record)
    evidence.emit(kind+".all_fixed_cases_complete",dict(passed=record["passed"]))
    return record

def execute(args):
    own = Path(__file__).resolve().parent
    old = own.parent/"content_ndu_gradient_v1"
    io_path = old/"qualification_io.py"
    if hashlib.sha256(io_path.read_bytes()).hexdigest()!="9a0b9609cba6a8ce93cade0d6c2b6e1e6734038a6eb1110ecffe0b40e9e80369":
        raise ValueError("exact original bounded evidence helper")
    sys.path.insert(1,str(old))
    from qualification_io import Evidence,source_snapshot
    evidence = Evidence(args.output)
    before_source = before_dependencies = loaded = initial_rng = torch = None
    guards, reports = {},[]
    evidence.live["modalities"] = reports
    try:
        try:
            evidence.emit("exact_sources_and_completed_prerequisites")
            before_source = source_snapshot(args.repo,args.source_freeze,args.freeze_sha256)
            if len(before_source)!=24 or Path(args.repo).resolve()!=own.parents[3]:
                raise ValueError("exact twenty-four-source canonical qualification tree")
            evidence.write_json("SOURCE_BEFORE.json",before_source)
            from actual_dependencies import CORE_SHA
            from initial_dependencies import INPUT_SHA,snapshot as dependency_snapshot
            before_dependencies = dependency_snapshot(args.dependency_inputs,args.dependency_inputs_sha256)
            evidence.write_json("ACTUAL_DEPENDENCIES_BEFORE.json",before_dependencies)
            if hashlib.sha256((old/"qualified_implicit_ndu.py").read_bytes()).hexdigest()!=CORE_SHA:
                raise ValueError("exact qualified scalar core")
            if args.input_manifest_sha256!=INPUT_SHA:
                raise ValueError("unchanged original training batch4 manifest")
            affinity = sorted(os.sched_getaffinity(0))
            as_limits = resource.getrlimit(resource.RLIMIT_AS)
            if len(affinity)!=1 or as_limits!=(AS_BYTES,AS_BYTES):
                raise ValueError("one CPU affinity and inherited AS16GiB required")
            import torch as torch_module
            torch = torch_module
            torch.set_num_threads(1)
            torch.set_num_interop_threads(1)
            if str(torch.__version__)!="2.9.1+cpu" or torch.version.cuda is not None:
                raise ValueError("frozen CPU Torch2.9.1 profile")
            initial_rng = torch.get_rng_state().clone()
            environment = dict(python=platform.python_version(),executable=sys.executable,
                torch=str(torch.__version__),torch_git_version=torch.version.git_version,
                torch_build_config=torch.__config__.show(),device="cpu",dtype="float64",
                torch_threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads(),
                affinity=affinity,per_process_rlimit_as=list(as_limits),
                internal_acceptance_seconds=180,whole_scientific_tree_seconds=240,
                external_H_timeout_seconds=600,requested_H_memory_bytes=2147483648,
                aggregate_memory_cap_not_inferred_from_AS_or_request=True,
                whole_tree_resource_enforcement_requires_external_actual_receipt=True)
            evidence.write_json("ENVIRONMENT.json",environment)
            from model_data import inputs,module_types,unchanged_inputs
            from qualified_implicit_ndu import Trace
            from initial_meter import InitialMeter,EXPECTED_COUNTS
            evidence.trace = Trace(maximum_calls=64)
            evidence.meter = InitialMeter(evidence)
            evidence.emit("exact_existing_train_only_batch4")
            loaded = inputs(args.inputs,args.input_manifest_sha256)
            evidence.input_files = loaded["before"]
            evidence.write_json("INPUT_BEFORE.json",loaded["before"])
            modules,types = module_types(args.repo)
            for kind in ("image","speech"):
                reports.append(run_modality(kind,loaded,modules,types,evidence))
            evidence.emit("all_fifty_four_fixed_forwards_finished")
        finally:
            prior_error = sys.exc_info()[1]
            if before_source is not None:
                try:
                    after = source_snapshot(args.repo,args.source_freeze,args.freeze_sha256)
                    guards["sources_unchanged"] = after==before_source
                    evidence.write_json("SOURCE_AFTER.json",after)
                except BaseException as error:
                    guards["sources_unchanged"] = False
                    evidence.retention_errors.append(dict(stage="source_after",type=type(error).__name__,error=str(error)[:512]))
            if before_dependencies is not None:
                try:
                    after = dependency_snapshot(args.dependency_inputs,args.dependency_inputs_sha256)
                    guards["prerequisites_unchanged"] = after==before_dependencies
                    evidence.write_json("ACTUAL_DEPENDENCIES_AFTER.json",after)
                except BaseException as error:
                    guards["prerequisites_unchanged"] = False
                    evidence.retention_errors.append(dict(stage="prerequisites_after",type=type(error).__name__,error=str(error)[:512]))
            if loaded is not None:
                try:
                    guards["inputs_unchanged"] = unchanged_inputs(loaded)
                    evidence.write_json("INPUT_AFTER.json",loaded["before"])
                except BaseException as error:
                    guards["inputs_unchanged"] = False
                    evidence.retention_errors.append(dict(stage="inputs_after",type=type(error).__name__,error=str(error)[:512]))
            if torch is not None and initial_rng is not None:
                try:
                    guards["global_rng_unchanged"] = torch.equal(initial_rng,torch.get_rng_state())
                except BaseException as error:
                    guards["global_rng_unchanged"] = False
                    evidence.retention_errors.append(dict(stage="rng_after",type=type(error).__name__,error=str(error)[:512]))
            if evidence.meter is not None:
                try:
                    evidence.meter.detach()
                    evidence.write_json("FORWARD_METER.json",evidence.meter.snapshot())
                except BaseException as error:
                    evidence.retention_errors.append(dict(stage="meter_preservation",type=type(error).__name__,error=str(error)[:512]))
            if evidence.trace is not None:
                try:
                    evidence.write_json("IMPLICIT_TRACE.json",dict(records=evidence.trace.records))
                except BaseException as error:
                    evidence.retention_errors.append(dict(stage="trace_preservation",type=type(error).__name__,error=str(error)[:512]))
            evidence.live["final_guards"] = guards
            if prior_error is None and (len(guards)!=4 or not all(guards.values()) or evidence.retention_errors):
                raise AssertionError("source/input/prerequisite/RNG restoration or preservation failed")
        trace = evidence.trace.records
        forward_records = [row for row in trace if row["phase"]=="forward"]
        backward_records = [row for row in trace if row["phase"]=="backward"]
        observed = evidence.meter.totals()
        modes = [mode for report in reports for mode in report["modes"]]
        backwards = {key:sum(row["backwards"][key] for row in modes) for key in EXPECTED_BACKWARDS}
        for report in reports:
            for field in ("attempts","completed"):
                backwards["local_"+field] += report["legacy_controls"]["local_backward_"+field]
        local_checks = [row for mode in modes for row in mode["local_direction_checks"]]
        terminal_checks = [row for mode in modes for row in mode["terminal_direction_checks"]]
        negative_checks = [row for report in reports for row in report["negative_interfaces"]["records"]]
        counts_match = (observed==EXPECTED_COUNTS and backwards==EXPECTED_BACKWARDS
            and len(forward_records)==54 and len(backward_records)==4 and len(trace)==58
            and all(row["status"]=="SUCCEEDED" for row in trace)
            and sum(row["scalar_iterations"] for row in forward_records)==4320
            and len(local_checks)==len(terminal_checks)==16 and len(negative_checks)==35)
        gates = dict(
            observed_work_matches_frozen_inventory=counts_match,
            legacy_controls=all(row["legacy_controls"]["passed"] for row in reports),
            negative_interfaces=len(negative_checks)==35 and all(row["passed"] for row in negative_checks),
            actual_interfaces_and_graphs=len(modes)==4 and all(row["interface_and_graph_passed"] for row in modes),
            explicit_ndu_chain=len(modes)==4 and all(row["chain_passed"] for row in modes),
            local_initializer_directions=len(local_checks)==16 and all(row["passed"] for row in local_checks),
            terminal_utility_directions=len(terminal_checks)==16 and all(row["passed"] for row in terminal_checks),
            exact_parameter_input_rng_source_preservation=all(guards.values()) and all(
                row["original_model_restored_exact"] and row["all_heads_restored_exact"] and
                row["parameter_flags_unchanged"] and row["inputs_targets_lengths_unchanged"] and
                row["all_parameter_grad_buffers_empty"] and row["leaf_input_grad_buffer_empty"] for row in reports))
        passed = all(gates.values()) and all(row["passed"] for row in reports)
        evidence.emit("all_fixed_gates",dict(passed=passed,gates=gates))
        report = dict(schema="hepta.real-initial-state-content-ndu-qualification.v1",
            passed=passed,status="PASSED" if passed else "COMPLETED_WITH_FAILED_GATES",gates=gates,
            all_fixed_positive_cases_completed=observed["full_forward_completed"]==54,
            reports=reports,model_forwards=observed["full_forward_completed"],
            actual_forward_counts=observed,expected_forward_counts=EXPECTED_COUNTS,counts_match=counts_match,
            backwards=backwards,autograd_grad_calls=sum(backwards[key] for key in
                ("implicit_completed","chain_completed","local_completed")),
            implicit_forward_calls=len(forward_records),implicit_backward_calls=len(backward_records),
            scalar_iterations=sum(row["scalar_iterations"] for row in forward_records),
            local_direction_checks=len(local_checks),terminal_direction_checks=len(terminal_checks),
            weak_local_checks=sum(row["status"]=="WEAK_SIGNAL_UNRESOLVED" for row in local_checks),
            weak_terminal_checks=sum(row["status"]=="WEAK_SIGNAL_UNRESOLVED" for row in terminal_checks),
            negative_interface_checks=len(negative_checks),
            phase_evidence_records=len(evidence.events),phase_evidence_limit=256,
            initializer_parameter_perturbations=32,original_model_parameter_perturbations=0,
            native_calls=0,training_updates=0,initial_head_training_updates=0,
            original_checkpoint_state_dict_tensors_per_model=22,
            initialization_seed_and_direction_selection_adapted=False,
            source_freeze_sha256=args.freeze_sha256,input_manifest_sha256=args.input_manifest_sha256,
            dependency_manifest_sha256=args.dependency_inputs_sha256,
            guards=guards,environment=environment,private_tensor_files=evidence.private_files,
            elapsed_seconds=time.monotonic()-evidence.started,
            shared_multimodal_context_claim=False,quality_advantage_claim=False,
            end_to_end_training_or_generalization_claim=False,
            terminal_resolution_is_separate_from_local_graph_connectivity=True,
            numerical_finite_difference_gates_are_not_outward_error_theorems=True,
            aggregate_memory_cap_requires_independent_external_receipt=True,
            limitations=[
                "Two separate fixed training batch4 laws; no paired cross-modal semantic context.",
                "The original decoder/HCSN checkpoints are fixed FP64 copies; the new initializer head is untrained.",
                "Initial-only zero queries and initial-and-stream are distinct declared conditions.",
                "Weak terminal differences remain failed terminal resolution gates, even when the local initializer derivative passes.",
                "The 8e-12 floor has utility-difference units. A derivative-equivalent floor divides it by 2h.",
                "The scalar floating residual diagnostic is not a rigorous real-arithmetic or rounding-error certificate.",
                "All ordinary failures preserve available evidence; arbitrary hard-kill work and restoration are not inferred.",
                "Existing adverse quality and wall-cost results remain unchanged."])
        evidence.write_json("QUALIFICATION.json",report)
        if not passed:
            raise AssertionError("fixed initial-state gates failed; all available weak/negative results retained")
        evidence.write_json("ENTRY_RECEIPT.json",dict(schema="hepta.initial-content-entry.v1",
            status="PASSED",elapsed_seconds=time.monotonic()-evidence.started,
            source_freeze_sha256=args.freeze_sha256,observed_forward_counts=observed,
            native_calls=0,training_updates=0,guards=guards))
        print(json.dumps(dict(passed=True,model_forwards=54,native_calls=0,training_updates=0,
                              output=str(evidence.output)),sort_keys=True))
        return report
    except BaseException as error:
        evidence.preserve_failure(error)
        try:
            if not (evidence.output/"ENTRY_RECEIPT.json").exists():
                evidence.write_json("ENTRY_RECEIPT.json",dict(schema="hepta.initial-content-entry.v1",
                    status="FAILED",error_type=type(error).__name__,
                    elapsed_seconds=time.monotonic()-evidence.started,
                    observed_forward_counts=evidence.meter.totals() if evidence.meter is not None else None,
                    native_calls=0,training_updates=0,guards=guards,
                    unknown_partial_kernel_work_not_zeroed=True))
        except BaseException:
            pass
        raise


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo",required=True)
    parser.add_argument("--inputs",required=True)
    parser.add_argument("--input-manifest-sha256",required=True)
    parser.add_argument("--source-freeze",required=True)
    parser.add_argument("--freeze-sha256",required=True)
    parser.add_argument("--dependency-inputs",required=True)
    parser.add_argument("--dependency-inputs-sha256",required=True)
    parser.add_argument("--output",required=True)
    execute(parser.parse_args())
