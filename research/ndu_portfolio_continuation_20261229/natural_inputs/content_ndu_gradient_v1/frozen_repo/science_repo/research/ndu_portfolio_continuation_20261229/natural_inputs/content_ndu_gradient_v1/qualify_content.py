"""Frozen batch4 real HCSN content-gradient qualification. No optimizer/native."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

from actual_dependencies import CORE_SHA, snapshot as dependency_snapshot
from qualification_io import Evidence, ForwardMeter, source_snapshot

AS_BYTES = 16 * 1024 ** 3
EXPECTED_COUNTS = dict(full_forward_entries=28, full_forward_completed=28,
    stem_entries=28, decoder_entries=28, completed_block_events=10304,
    completed_dense_macs=69357568, completed_output_tensor_bytes=2186240)


def execute(args):
    evidence = Evidence(args.output)
    before_source = before_dependencies = loaded = initial_rng = torch = None
    guards = {}
    try:
        try:
            evidence.emit("exact_source_and_prerequisites")
            before_source = source_snapshot(args.repo, args.source_freeze, args.freeze_sha256)
            evidence.write_json("SOURCE_BEFORE.json", before_source)
            before_dependencies = dependency_snapshot(args.dependency_inputs, args.dependency_inputs_sha256)
            evidence.write_json("ACTUAL_DEPENDENCIES_BEFORE.json", before_dependencies)
            core_path = Path(__file__).with_name("qualified_implicit_ndu.py")
            if hashlib.sha256(core_path.read_bytes()).hexdigest() != CORE_SHA:
                raise ValueError("exact qualified scalar core bytes")
            affinity = sorted(os.sched_getaffinity(0))
            as_limits = resource.getrlimit(resource.RLIMIT_AS)
            if len(affinity) != 1 or as_limits != (AS_BYTES, AS_BYTES):
                raise ValueError("one CPU affinity and inherited per-process AS16GiB required")
            import torch as torch_module
            torch = torch_module
            torch.set_num_threads(1)
            torch.set_num_interop_threads(1)
            if str(torch.__version__) != "2.9.1+cpu" or torch.version.cuda is not None:
                raise ValueError("frozen original CPU Torch2.9.1 profile required")
            initial_rng = torch.get_rng_state().clone()
            environment = dict(python=platform.python_version(), executable=sys.executable,
                torch=str(torch.__version__), torch_git_version=torch.version.git_version,
                torch_build_config=torch.__config__.show(), device="cpu", dtype="float64",
                torch_threads=torch.get_num_threads(), interop_threads=torch.get_num_interop_threads(),
                affinity=affinity, per_process_rlimit_as=list(as_limits),
                internal_acceptance_seconds=180, external_scientific_tree_seconds=240,
                external_H_timeout_seconds=600, requested_H_memory_bytes=2147483648,
                whole_tree_memory_cap_claim=False,
                whole_tree_resource_enforcement_requires_external_actual_receipt=True)
            evidence.write_json("ENVIRONMENT.json", environment)
            from model_data import construct, inputs, module_types, unchanged_inputs
            from gradient_checks import run_modality
            from qualified_implicit_ndu import Trace
            evidence.trace = Trace(maximum_calls=64)
            evidence.meter = ForwardMeter(evidence)
            evidence.emit("prepared_train_only_input_identities")
            loaded = inputs(args.inputs, args.input_manifest_sha256)
            evidence.input_files = loaded["before"]
            evidence.write_json("INPUT_BEFORE.json", loaded["before"])
            modules, types = module_types(args.repo)
            reports = []
            for kind in ("image", "speech"):
                evidence.emit(kind + ".construct_original_checkpoint")
                model, metadata = construct(kind, loaded, modules, types)
                evidence.meter.attach(kind, model)
                try:
                    reports.append(run_modality(model, kind, loaded, evidence, metadata))
                finally:
                    evidence.meter.detach()
                del model
            evidence.emit("all_fixed_model_checks_finished")
        finally:
            prior_error = sys.exc_info()[1]
            if before_source is not None:
                try:
                    after = source_snapshot(args.repo, args.source_freeze, args.freeze_sha256)
                    guards["sources_unchanged"] = after == before_source
                    evidence.write_json("SOURCE_AFTER.json", after)
                except BaseException as error:
                    guards["sources_unchanged"] = False
                    evidence.retention_errors.append(dict(stage="source_after", error_type=type(error).__name__,
                                                         error=str(error)[:512]))
            if before_dependencies is not None:
                try:
                    after = dependency_snapshot(args.dependency_inputs, args.dependency_inputs_sha256)
                    guards["prerequisites_unchanged"] = after == before_dependencies
                    evidence.write_json("ACTUAL_DEPENDENCIES_AFTER.json", after)
                except BaseException as error:
                    guards["prerequisites_unchanged"] = False
                    evidence.retention_errors.append(dict(stage="prerequisites_after", error_type=type(error).__name__,
                                                         error=str(error)[:512]))
            if loaded is not None:
                try:
                    guards["inputs_unchanged"] = unchanged_inputs(loaded)
                    evidence.write_json("INPUT_AFTER.json", loaded["before"])
                except BaseException as error:
                    guards["inputs_unchanged"] = False
                    evidence.retention_errors.append(dict(stage="inputs_after", error_type=type(error).__name__,
                                                         error=str(error)[:512]))
            if torch is not None and initial_rng is not None:
                try:
                    guards["global_rng_unchanged"] = torch.equal(initial_rng, torch.get_rng_state())
                except BaseException as error:
                    guards["global_rng_unchanged"] = False
                    evidence.retention_errors.append(dict(stage="rng_after", error_type=type(error).__name__,
                                                         error=str(error)[:512]))
            if evidence.meter is not None:
                try:
                    evidence.meter.detach()
                    evidence.write_json("FORWARD_METER.json", evidence.meter.snapshot())
                except BaseException as error:
                    evidence.retention_errors.append(dict(stage="meter_preservation", error_type=type(error).__name__,
                                                         error=str(error)[:512]))
            if evidence.trace is not None:
                try:
                    evidence.write_json("IMPLICIT_TRACE.json", dict(records=evidence.trace.records))
                except BaseException as error:
                    evidence.retention_errors.append(dict(stage="trace_preservation", error_type=type(error).__name__,
                                                         error=str(error)[:512]))
            evidence.live["final_guards"] = guards
            if prior_error is None and (len(guards) != 4 or not all(guards.values()) or evidence.retention_errors):
                raise AssertionError("source/input/RNG restoration or evidence preservation failed")
        trace = evidence.trace.records
        forward_records = [row for row in trace if row["phase"] == "forward"]
        backward_records = [row for row in trace if row["phase"] == "backward"]
        observed = evidence.meter.totals()
        backwards = {key: sum(report["backward_calls"][key] for report in reports)
                     for key in ("implicit_attempts", "implicit_completed", "chain_attempts", "chain_completed")}
        counts_match = (observed == EXPECTED_COUNTS and
            len(forward_records) == 28 and len(backward_records) == 2 and len(trace) == 30 and
            all(row["status"] == "SUCCEEDED" for row in trace) and
            sum(row["scalar_iterations"] for row in forward_records) == 2240 and
            all(value == 2 for value in backwards.values()) and
            sum(report["fixed_direction_checks"] for report in reports) == 12 and
            sum(len(report["fd_sides"]) for report in reports) == 24)
        passed = (counts_match and all(report["passed"] and report["exact_parameters_restored"] and
                   report["active_flags_unchanged"] for report in reports) and all(guards.values()))
        evidence.emit("final_fixed_gates", dict(passed=passed, counts_match=counts_match))
        report = dict(schema="hepta.real-content-implicit-ndu-gradient-qualification.v1",
            passed=passed, completed_modalities=["image", "speech"], reports=reports,
            original_checkpoint_state_dict_tensors_per_model=22,
            initial_state_is_fixed_point_five=True, learned_input_to_initial_state_claim=False,
            separate_modality_utility_units=True, batch4_atoms_are_training_examples=True,
            shared_multimodal_context_claim=False, model_forwards=observed["full_forward_completed"],
            neural_root_entries=observed["stem_entries"]+observed["decoder_entries"],
            dense_forward_cost_scope="actual completed Linear hooks; excludes backward/nonlinear/scalar/IO costs",
            actual_forward_counts=observed, expected_forward_counts=EXPECTED_COUNTS, counts_match=counts_match,
            backward_calls=backwards, implicit_forward_calls=len(forward_records),
            implicit_backward_calls=len(backward_records), scalar_iterations=2240 if counts_match else
                sum(row["scalar_iterations"] for row in forward_records),
            native_calls=0, training_updates=0, quality_advantage_claim=False,
            full_training_error_bound_claim=False, first_order_only=True,
            source_freeze_sha256=args.freeze_sha256, input_manifest_sha256=args.input_manifest_sha256,
            dependency_manifest_sha256=args.dependency_inputs_sha256,
            guards=guards, environment=environment,
            private_tensor_files=evidence.private_files, public_payload_contains_private_tensors=False,
            elapsed_seconds=time.monotonic()-evidence.started,
            limitations=["Two separate four-training-example diagnostic laws, not a joint semantic distribution.",
                         "Original held-out results remain unchanged; no new generalization experiment.",
                         "FP64 checkpoint copies with restored values; not bitwise old FP32 quality outputs.",
                         "Finite-difference agreement is local first-order evidence, not a global gradient-error theorem.",
                         "Ordinary exceptions preserve available evidence; arbitrary hard-kill physical work is not inferred."])
        evidence.write_json("QUALIFICATION.json", report)
        if not passed:
            raise AssertionError("fixed content-gradient numerical or functional gates failed")
        evidence.write_json("ENTRY_RECEIPT.json", dict(schema="hepta.content-gradient-entry.v1",
            status="PASSED", elapsed_seconds=time.monotonic()-evidence.started,
            source_freeze_sha256=args.freeze_sha256, model_forwards=observed["full_forward_completed"],
            native_calls=0, training_updates=0, guards=guards))
        print(json.dumps(dict(passed=True, model_forwards=28, native_calls=0, training_updates=0,
                              output=str(evidence.output)), sort_keys=True))
        return report
    except BaseException as error:
        evidence.preserve_failure(error)
        try:
            if not (evidence.output / "ENTRY_RECEIPT.json").exists():
                evidence.write_json("ENTRY_RECEIPT.json", dict(schema="hepta.content-gradient-entry.v1",
                    status="FAILED", error_type=type(error).__name__,
                    elapsed_seconds=time.monotonic()-evidence.started,
                    observed_forward_counts=evidence.meter.totals() if evidence.meter is not None else None,
                    native_calls=0, training_updates=0, guards=guards,
                    unknown_partial_kernel_work_not_zeroed=True))
        except BaseException:
            pass
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--input-manifest-sha256", required=True)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--dependency-inputs", required=True)
    parser.add_argument("--dependency-inputs-sha256", required=True)
    parser.add_argument("--output", required=True)
    execute(parser.parse_args())
