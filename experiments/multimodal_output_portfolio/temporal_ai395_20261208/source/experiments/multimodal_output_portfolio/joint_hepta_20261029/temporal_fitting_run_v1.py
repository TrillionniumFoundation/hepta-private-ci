"""Same-source qualification and complete checkpoint-bound training chunks."""

import argparse
import contextlib
import copy
import json
import math
import os
from pathlib import Path
import shutil
import sys
import time
import traceback
import unittest

import torch

from .contract import digest
from .model import tensor_digest
from .proper_fitting_run_v4 import (
    TEST_MODULES as INHERITED_TEST_MODULES,
    download_ancestors,
    load_inputs,
)
from .proper_fitting_worker_v4 import (
    completed_history,
    configure,
    initial_history,
    optimizer_for,
    sha,
    validate_model,
    write_json,
)
from .sampled_branch_worker_v3 import load_sampled_ancestor, verify_source
from .temporal_fitting_contract_v1 import (
    read_pinned,
    relative_file,
    require,
    seal_inventory,
    training_binding,
    valid_sha,
    validate_runtime,
    verify_inheritance,
    verify_inventory,
    verify_protocol,
)
from .temporal_fitting_evaluate_v1 import evaluate_cohort, verify_cohort
from .temporal_fitting_plan_v1 import (
    ANCESTORS,
    ANCESTOR_MANIFEST_SHA256,
    QUALIFICATION_REPLICATE,
    SCHEMA,
    all_runs,
    checkpoint_updates,
    identity,
    protocol,
    training_cases,
    validate_chunk,
)
from .temporal_fitting_worker_v1 import (
    restore_checkpoint,
    roundtrip,
    save_checkpoint,
    train_update,
)


QUALIFIED_SCHEMA = SCHEMA + ".qualification"
CHUNK_SCHEMA = SCHEMA + ".training-chunk"
TEST_MODULES = (
    *INHERITED_TEST_MODULES,
    "test_temporal_fitting_v1",
    "test_temporal_fitting_analysis_v1",
    "test_temporal_fitting_registry_v1",
    "test_temporal_logmass_v2",
)
EXPECTED_TESTS = 56
EXPECTED_COMPONENT_MEDIA = 88
SCIENCE_KEYS = ("model", "buffers", "execution", "optimizer", "history")


def source_admission(source_manifest, source_sha, inputs, protocol_path):
    require(valid_sha(source_sha), "Invalid source-manifest pin")
    verify_source(source_manifest, source_sha)
    verify_inheritance(Path(source_manifest).resolve().parent)
    load_inputs(inputs)
    return {
        "source_manifest_sha256": source_sha,
        **verify_protocol(protocol_path),
        "original_ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
        "public_sources_sha256": sha(Path(inputs) / "PUBLIC_SOURCES.json"),
    }


def new_output(output, source_manifest):
    root = Path(output).resolve()
    require(
        not root.is_relative_to(Path(source_manifest).resolve().parent),
        "Scientific output must be outside the immutable source snapshot",
    )
    root.mkdir(parents=True, exist_ok=False)
    return root


def make_checkpoint(model, optimizer, history, completed, path, *, bindings):
    receipt = save_checkpoint(
        model, optimizer, history, completed, path, bindings=bindings
    )
    scientific = {
        "model": model.state_dict(),
        "buffers": dict(model.named_buffers()),
        "execution": validate_model(model),
        "optimizer": optimizer.state_dict(),
        "history": history,
    }
    return {
        "path": Path(path).name,
        "receipt_path": Path(path).name + ".json",
        "receipt": receipt,
        "scientific_payload_sha256": tensor_digest(scientific),
        "scientific_component_sha256": {
            key: tensor_digest(scientific[key]) for key in SCIENCE_KEYS
        },
        "registered_checkpoint": completed in checkpoint_updates(bindings["condition"]),
    }


def retain_failure(
    root,
    error,
    *,
    bindings=None,
    model=None,
    optimizer=None,
    history=None,
    attempted_update=None,
    completed_receipts=0,
):
    root = Path(root)
    if (root / "FAILED.json").exists():
        return
    state = None
    if model is not None:
        failed = {
            "model": model.state_dict(),
            "buffers": dict(model.named_buffers()),
            "optimizer": None if optimizer is None else optimizer.state_dict(),
            "actual_gradients": {
                name: None
                if parameter.grad is None
                else parameter.grad.detach().clone()
                for name, parameter in model.named_parameters()
            },
            "history": copy.deepcopy(history),
            "config": model.config,
            "bindings": bindings,
            "normal_continuation_admitted": False,
        }
        with (root / "FAILED_STATE.pt").open("xb") as stream:
            torch.save(failed, stream)
        state = {
            "path": "FAILED_STATE.pt",
            "file_sha256": sha(root / "FAILED_STATE.pt"),
            "payload_sha256": tensor_digest(failed),
            "bytes": (root / "FAILED_STATE.pt").stat().st_size,
        }
    partial = (
        root / f"UPDATE-{attempted_update:03d}"
        if attempted_update is not None
        else None
    )
    started = (
        []
        if partial is None
        else sorted(p.name for p in partial.glob("STARTED-*.json"))
    )
    returned = (
        []
        if partial is None
        else sorted(p.name for p in partial.glob("FORWARD-*.json"))
    )
    sealed = (
        [] if partial is None else sorted(p.name for p in partial.glob("CASE-*.json"))
    )
    write_json(
        root / "FAILED.json",
        {
            "schema": SCHEMA + ".failed",
            "exception_type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
            "bindings": bindings,
            "attempted_update": attempted_update,
            "completed_update_receipts": completed_receipts,
            "partial_started_receipts": started,
            "partial_forward_receipts": returned,
            "partial_backward_case_receipts": sealed,
            "not_attempted_case_positions": [
                i for i in range(15) if f"STARTED-{i:02d}.json" not in started
            ]
            if partial
            else None,
            "attempted_without_forward_receipt": [
                i
                for i in range(15)
                if f"STARTED-{i:02d}.json" in started
                and f"FORWARD-{i:02d}.json" not in returned
            ]
            if partial
            else None,
            "forward_without_backward_case_receipt": [
                i
                for i in range(15)
                if f"FORWARD-{i:02d}.json" in returned
                and f"CASE-{i:02d}.json" not in sealed
            ]
            if partial
            else None,
            "failure_may_be_after_step_or_history_commit": True,
            "failed_state": state,
            "normal_continuation_admitted": False,
            "drop_resample_or_automatic_retry": False,
        },
    )


def component_profile_counters():
    """Read-only Python call/return events; return(None) is not a success claim."""
    watched = {
        ("sampled_model_v3.py", "SampledJointGeneratorV3.encode"),
        ("sampled_model_v3.py", "SampledJointGeneratorV3.advance"),
        ("sampled_hepta_core_v3.py", "SampledHeptaCore.step"),
        ("kernel_control_variate_v4.py", "registered_emission_particle"),
        ("kernel_control_variate_v4.py", "fixed_schedule_kernel_control_variate"),
        ("observable_likelihood_torch_v3.py", "fixed_schedule_particle_likelihood"),
        ("proper_fitting_worker_v4.py", "reconstruction_objective"),
        ("proper_fitting_worker_v4.py", "train_update"),
        ("temporal_fitting_worker_v1.py", "train_update"),
        ("proper_fitting_evaluate_v4.py", "evaluate_case"),
        ("temporal_fitting_evaluate_v1.py", "evaluate_case"),
        ("observable_codec_v3.py", "write_observation"),
        ("observable_codec_v3.py", "read_observation"),
        ("adam.py", "Adam.step"),
    }
    rows = {
        file + ":" + name: {"observed_call_events": 0, "observed_return_events": 0}
        for file, name in sorted(watched)
    }

    def observe(frame, event, arg):
        if event not in ("call", "return"):
            return
        code = frame.f_code
        key = (os.path.basename(code.co_filename), code.co_qualname)
        if key in watched:
            rows[key[0] + ":" + key[1]]["observed_" + event + "_events"] += 1

    return rows, observe


def qualify_tests(source_manifest, source_sha, inputs, protocol_path, output):
    started, cpu = time.perf_counter(), time.process_time()
    common = source_admission(source_manifest, source_sha, inputs, protocol_path)
    environment = validate_runtime()
    root = new_output(output, source_manifest)
    write_json(
        root / "PLAN.json",
        {
            "schema": SCHEMA + ".qualification-tests-plan",
            **common,
            "environment": environment,
            "expected_tests": EXPECTED_TESTS,
            "inherited_tests": 37,
            "new_tests": EXPECTED_TESTS - 37,
            "original_temporal_tests": 52,
            "added_logmass_integration_tests": 4,
            "expected_actual_component_media_files": EXPECTED_COMPONENT_MEDIA,
            "known_failed_TRAIN_scalar_numerical_fixture_used": True,
            "original_TRAIN_public_input_read": False,
            "TEST_opened": False,
            "formal_training_optimizer_updates": 0,
        },
    )
    variables = (
        ("HEPTA_CONDITIONAL_DATA_TEST_ARTIFACTS", "data"),
        ("HEPTA_KERNEL_SCORE_TEST_ARTIFACTS", "kernel"),
        ("HEPTA_KERNEL_CV_TEST_ARTIFACTS", "cv"),
        ("HEPTA_PROPER_FIT_TEST_ARTIFACTS", "fitting"),
        ("HEPTA_PROPER_EVAL_TEST_ARTIFACTS", "evaluation"),
        ("HEPTA_TEMPORAL_TEST_ARTIFACTS", "temporal"),
    )
    prior_env = {key: os.environ.get(key) for key, _ in variables}
    rows, observer = component_profile_counters()
    require(
        sys.getprofile() is None,
        "An existing Python profiler would confound component event counts",
    )
    try:
        for key, relative in variables:
            os.environ[key] = str(root / "tests" / relative)
        with (
            (root / "TEST_STDOUT.txt").open("x") as stdout,
            (root / "TEST_STDERR.txt").open("x") as stderr,
        ):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                suite = unittest.TestSuite(
                    unittest.defaultTestLoader.loadTestsFromName(
                        "experiments.multimodal_output_portfolio.joint_hepta_20261029."
                        + name
                    )
                    for name in TEST_MODULES
                )
                loaded = suite.countTestCases()
                sys.setprofile(observer)
                try:
                    actual = unittest.TextTestRunner(stream=stderr, verbosity=2).run(
                        suite
                    )
                finally:
                    sys.setprofile(None)
    finally:
        for key, value in prior_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    unit = {
        "loaded": loaded,
        "ran": actual.testsRun,
        "errors": len(actual.errors),
        "failures": len(actual.failures),
        "skipped": len(actual.skipped),
        "success": actual.wasSuccessful()
        and loaded == actual.testsRun == EXPECTED_TESTS
        and not actual.skipped,
        "inherited_tests": 37,
        "new_tests": EXPECTED_TESTS - 37,
        "original_temporal_tests": 52,
        "added_logmass_integration_tests": 4,
    }
    write_json(root / "TEST_RESULT.json", unit)
    media = sum(
        path.suffix in {".png", ".apng", ".wav", ".txt"}
        for path in (root / "tests").rglob("*")
        if path.is_file()
    )
    counts = {
        "python_function_events": rows,
        "actual_media_files": media,
        "events_are_not_summed_across_overlapping_API_layers": True,
        "return_event_does_not_imply_success_and_includes_exception_unwind": True,
        "successful_and_expected_failure_assertions_are_reported_by_unittest": True,
        "component_work_is_separate_from_the_120_plus_120_ancestor_cases": True,
        "Python_profile_changes_no_scientific_function_or_Torch_hook": True,
    }
    write_json(root / "COMPONENT_OPERATION_COUNTS.json", counts)
    require(
        unit["success"] and media == EXPECTED_COMPONENT_MEDIA,
        "New same-source component qualification or exact media population failed",
    )
    require(
        validate_runtime() == environment,
        "Component tests changed the qualified runtime profile",
    )
    verify_source(source_manifest, source_sha)
    inventory_sha = seal_inventory(root, "TESTS.json")
    result = {
        "schema": SCHEMA + ".qualification-tests",
        "status": "complete",
        **common,
        "environment": environment,
        "tests": unit,
        "component_operation_counts": counts,
        "all_files_sha256": inventory_sha,
        "plan_sha256": sha(root / "PLAN.json"),
        "known_failed_TRAIN_scalar_numerical_fixture_used": True,
        "original_TRAIN_public_input_read": False,
        "TEST_opened": False,
        "formal_training_optimizer_updates": 0,
        "cpu_seconds": time.process_time() - cpu,
        "wall_seconds_before_receipt": time.perf_counter() - started,
    }
    write_json(root / "TESTS.json", result)
    return result


def qualify_ancestor(
    source_manifest,
    source_sha,
    inputs,
    protocol_path,
    ancestor_index,
    output,
    *,
    ancestor_root=None,
):
    from .qualify_temporal_logmass_v2 import qualify_boundary
    started, cpu = time.perf_counter(), time.process_time()
    common = source_admission(source_manifest, source_sha, inputs, protocol_path)
    require(
        type(ancestor_index) is int and 0 <= ancestor_index < len(ANCESTORS),
        "Unknown qualification ancestor",
    )
    environment = validate_runtime()
    ancestor = ANCESTORS[ancestor_index][0]
    root = new_output(output, source_manifest)
    write_json(
        root / "PLAN.json",
        {
            "schema": SCHEMA + ".qualification-ancestor-plan",
            **common,
            "ancestor": ancestor,
            "ancestor_index": ancestor_index,
            "environment": environment,
            "conditions": ["H1-U24", "H3-U24"],
            "replicate": QUALIFICATION_REPLICATE,
            "training_cases_per_condition": 15,
            "evaluation_cases_per_condition": 15,
            "original_failed_train_case_regression": True,
            "original_train_data_read": True,
            "TEST_opened": False,
            "boundary_optimizer_updates": 0,
            "boundary_actual_media_files": 16,
        },
    )
    if ancestor_root is None:
        entries = download_ancestors(inputs, root / "ancestors", [ancestor])
        ancestor_directory = root / "ancestors"
    else:
        entries, _ = load_inputs(inputs)
        ancestor_directory = Path(ancestor_root)
    boundary_model, boundary_import = load_sampled_ancestor(ancestor_directory, entries[ancestor])
    configure(boundary_model)
    write_json(root / "BOUNDARY_IMPORT.json", boundary_import)
    boundary_binding = {**common, "ancestor": ancestor, "environment": environment}
    try:
        boundary = qualify_boundary(
            boundary_model, ancestor, inputs, root / "known-failed-TRAIN-regression",
            bindings=boundary_binding,
        )
    except BaseException as error:
        retain_failure(root / "known-failed-TRAIN-regression", error,
                       bindings=boundary_binding, model=boundary_model)
        raise
    del boundary_model
    cohorts = []
    for condition in ("H1-U24", "H3-U24"):
        target = root / condition
        target.mkdir()
        binding = training_binding(
            source_sha,
            {key: common[key] for key in ("protocol_sha256", "protocol_file_sha256")},
            None,
            ancestor,
            condition,
            QUALIFICATION_REPLICATE,
            qualification=True,
        )
        model, imported = load_sampled_ancestor(ancestor_directory, entries[ancestor])
        configure(model)
        write_json(target / "IMPORT.json", imported)
        optimizer, history = optimizer_for(model), initial_history()
        try:
            initial = make_checkpoint(
                model,
                optimizer,
                history,
                0,
                target / "CHECKPOINT-000.pt",
                bindings=binding,
            )
            model, optimizer, history, restored0 = roundtrip(
                model,
                optimizer,
                history,
                target / initial["path"],
                initial["receipt"],
                bindings=binding,
            )
            updated = train_update(
                model,
                optimizer,
                history,
                condition,
                QUALIFICATION_REPLICATE,
                0,
                target / "UPDATE-000",
                bindings=binding,
                qualification=True,
            )
            final = make_checkpoint(
                model,
                optimizer,
                history,
                1,
                target / "CHECKPOINT-001.pt",
                bindings=binding,
            )
            model, optimizer, history, restored1 = roundtrip(
                model,
                optimizer,
                history,
                target / final["path"],
                final["receipt"],
                bindings=binding,
            )
            horizon = 1 if condition == "H1-U24" else 3
            evaluated = evaluate_cohort(
                model,
                binding["run_id"],
                horizon,
                0,
                target / "evaluated",
                checkpoint_receipt=final["receipt"],
                bindings=binding,
                qualification=True,
            )
            row = {
                "ancestor": ancestor,
                "condition": condition,
                "horizon": horizon,
                "bindings": binding,
                "import_receipt_sha256": sha(target / "IMPORT.json"),
                "checkpoints": [initial, final],
                "roundtrips": [restored0, restored1],
                "update_receipt_sha256": sha(target / "UPDATE-000/UPDATE.json"),
                "evaluation_cohort_sha256": sha(target / "evaluated/COHORT.json"),
                "actual_training_tasks": updated["completed_masks"],
                "actual_training_particle_paths": updated[
                    "actual_latent_particle_paths"
                ],
                "actual_training_core_transitions": updated["actual_core_transitions"],
                "actual_evaluation_tasks": evaluated["complete_cases"],
                "actual_evaluation_particle_paths": evaluated["actual_latent_paths"],
                "actual_evaluation_core_transitions": evaluated[
                    "actual_core_transitions"
                ],
                "actual_evaluation_media_files": evaluated["actual_media_files"],
                "actual_None_preserved": updated["None_gradients_written_as_zero"]
                is False,
                "frozen_heads_unchanged": updated["actor_and_critics_unchanged"],
            }
            write_json(target / "QUALIFICATION_COHORT.json", row)
            cohorts.append(row)
        except BaseException as error:
            retain_failure(
                target,
                error,
                bindings=binding,
                model=model,
                optimizer=optimizer,
                history=history,
                attempted_update=0,
                completed_receipts=int(history["completed_updates"] == 1),
            )
            raise
    require(
        validate_runtime() == environment,
        "Ancestor qualification changed its runtime profile",
    )
    verify_source(source_manifest, source_sha)
    inventory_sha = seal_inventory(root, "ANCESTOR.json")
    result = {
        "schema": SCHEMA + ".qualification-ancestor",
        "status": "complete",
        **common,
        "ancestor": ancestor,
        "ancestor_index": ancestor_index,
        "environment": environment,
        "cohorts": cohorts,
        "boundary_regression": {
            "directory": "known-failed-TRAIN-regression",
            "result_sha256": sha(root / "known-failed-TRAIN-regression/BOUNDARY.json"),
            "actual_media_files": boundary["actual_media_files"],
            "original_failed_train_case_regression": True,
            "original_train_data_read": True,
            "TEST_opened": False,
            "optimizer_updates": 0,
        },
        "all_files_sha256": inventory_sha,
        "plan_sha256": sha(root / "PLAN.json"),
        "original_train_data_read": True,
        "original_failed_train_case_regression": True,
        "TEST_opened": False,
        "formal_training_optimizer_updates": 0,
        "separate_qualification_optimizer_updates": 2,
        "cpu_seconds": time.process_time() - cpu,
        "wall_seconds_before_receipt": time.perf_counter() - started,
    }
    write_json(root / "ANCESTOR.json", result)
    return result


def collect_qualification(
    source_manifest,
    source_sha,
    inputs,
    protocol_path,
    collection_path,
    collection_sha,
    output,
):
    from .temporal_fitting_registry_v1 import read_checkpoint
    from .qualify_temporal_logmass_v2 import verify_boundary

    common = source_admission(source_manifest, source_sha, inputs, protocol_path)
    collection = read_pinned(collection_path, collection_sha)
    require(
        collection.get("schema") == SCHEMA + ".qualification-collection",
        "Wrong qualification collection schema",
    )
    require(
        collection["source_manifest_sha256"] == source_sha
        and collection["protocol_sha256"] == common["protocol_sha256"],
        "Qualification collection binding changed",
    )
    tests_ref = collection["tests"]
    tests, _ = verify_inventory(
        tests_ref["directory"], "TESTS.json", tests_ref["result_sha256"]
    )
    require(
        tests["schema"] == SCHEMA + ".qualification-tests"
        and tests["status"] == "complete"
        and all(tests[key] == value for key, value in common.items())
        and tests["tests"]["success"] is True
        and tests["tests"]["ran"] == EXPECTED_TESTS
        and tests["tests"]["skipped"] == 0
        and tests["component_operation_counts"]["actual_media_files"]
        == EXPECTED_COMPONENT_MEDIA,
        "Complete new component qualification is missing",
    )
    require(
        len(collection["ancestors"]) == len(ANCESTORS),
        "Incomplete qualification ancestor population",
    )
    environment = tests["environment"]
    actual = []
    boundaries = []
    for index, (ref, (ancestor, _)) in enumerate(
        zip(collection["ancestors"], ANCESTORS, strict=True)
    ):
        require(
            ref["ancestor"] == ancestor,
            "Qualification ancestor order, duplicate or population changed",
        )
        result, _ = verify_inventory(
            ref["directory"], "ANCESTOR.json", ref["result_sha256"]
        )
        require(
            result["schema"] == SCHEMA + ".qualification-ancestor"
            and result["status"] == "complete"
            and result["ancestor"] == ancestor
            and result["ancestor_index"] == index
            and all(result[key] == value for key, value in common.items())
            and result["environment"] == environment
            and len(result["cohorts"]) == 2,
            "Ancestor qualification source/runtime or population differs",
        )
        boundary_ref = result["boundary_regression"]
        require(boundary_ref["directory"] == "known-failed-TRAIN-regression"
                and boundary_ref["actual_media_files"] == 16,
                "Missing whole-model log-complement regression")
        boundary = verify_boundary(
            Path(ref["directory"]) / boundary_ref["directory"],
            boundary_ref["result_sha256"], ancestor=ancestor,
            bindings={**common, "ancestor": ancestor, "environment": environment},
        )
        boundaries.append({"ancestor": ancestor, **boundary_ref,
                           "rare_log_complement_coordinates_in_trace_replay":
                               boundary["rare_log_complement_coordinates_in_trace_replay"]})
        for row, condition, horizon in zip(
            result["cohorts"], ("H1-U24", "H3-U24"), (1, 3), strict=True
        ):
            expected_binding = {
                "schema": SCHEMA + ".training-binding",
                "source_manifest_sha256": source_sha,
                **{
                    key: common[key]
                    for key in ("protocol_sha256", "protocol_file_sha256")
                },
                "qualification_sha256": None,
                "role": "QUALIFICATION_TRAIN",
                "original_ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
                "ancestor": ancestor,
                "ancestor_file_sha256": dict(ANCESTORS)[ancestor],
                "condition": condition,
                "replicate": QUALIFICATION_REPLICATE,
                "run_id": ancestor + "--qualification--" + condition.lower(),
                "total_updates": 1,
                "environment": environment,
                "runtime_payload_sha256": identity(environment),
            }
            require(
                row["condition"] == condition
                and row["ancestor"] == ancestor
                and row["horizon"] == horizon
                and row["bindings"] == expected_binding
                and row["actual_training_tasks"] == row["actual_evaluation_tasks"] == 15
                and row["actual_training_particle_paths"]
                == row["actual_evaluation_particle_paths"]
                == 60
                and row["actual_training_core_transitions"]
                == row["actual_evaluation_core_transitions"]
                == 60 * horizon
                and row["actual_evaluation_media_files"] == 240
                and row["actual_None_preserved"] is True
                and row["frozen_heads_unchanged"] is True
                and len(row["roundtrips"]) == 2
                and all(r["all_equal"] is True for r in row["roundtrips"]),
                "An actual complete ancestor H1/H3 qualification cohort failed",
            )
            path = Path(ref["directory"]) / condition
            require(
                json.loads(
                    relative_file(path, "QUALIFICATION_COHORT.json").read_bytes()
                )
                == row,
                "Ancestor cohort row differs from its original receipt",
            )
            update = read_pinned(
                path / "UPDATE-000/UPDATE.json", row["update_receipt_sha256"]
            )
            require(
                update["bindings"] == row["bindings"]
                and update["completed_masks"] == 15
                and update["actual_latent_particle_paths"] == 60
                and update["actual_core_transitions"] == 60 * horizon
                and update["None_gradients_written_as_zero"] is False,
                "Qualified actual update did not retain the complete temporal profile",
            )
            require(
                len(row["checkpoints"]) == 2
                and [
                    item["receipt"]["completed_updates"] for item in row["checkpoints"]
                ]
                == [0, 1],
                "Qualification did not retain both complete initial and nonempty-Adam checkpoints",
            )
            checked = [
                read_checkpoint(path, item, expected_binding)
                for item in row["checkpoints"]
            ]
            require(
                checked[0]["history"] == initial_history()
                and checked[1]["history"] == update["history_after"]
                and checked[1]["model_execution_sha256"] == update["model_after_sha256"]
                and checked[1]["optimizer_sha256"] == update["optimizer_after_sha256"]
                and checked[0]["frozen_heads_sha256"]
                == checked[1]["frozen_heads_sha256"],
                "Qualification checkpoint/history/Adam/frozen heads differ from the actual complete update",
            )
            actual_cases = []
            for position, case in enumerate(
                training_cases(
                    0, condition, QUALIFICATION_REPLICATE, qualification=True
                )
            ):
                actual_case = json.loads(
                    relative_file(
                        path, f"UPDATE-000/CASE-{position:02d}.json"
                    ).read_bytes()
                )
                require(
                    identity(actual_case["case"]) == identity(case)
                    and actual_case["case_id"] == identity(case)
                    and actual_case["full_backward_completed"] is True
                    and actual_case["actual_latent_particle_paths"] == 4
                    and actual_case["actual_core_transitions"] == 4 * horizon,
                    "A complete qualification mask/particle/gradient receipt is missing",
                )
                actual_cases.append(actual_case)
            require(
                update["history_after"]
                == completed_history(initial_history(), 0, actual_cases)
                and update["mean_objective"]
                == math.fsum(item["objective"] for item in actual_cases) / 15,
                "Qualified history/mean is not the complete fifteen-mask population",
            )
            for proof, item in zip(row["roundtrips"], row["checkpoints"], strict=True):
                require(
                    proof["source_runtime_binding"] == expected_binding
                    and proof["checkpoint_file_sha256"]
                    == item["receipt"]["file_sha256"]
                    and proof["comparisons"]
                    == {
                        "model": True,
                        "optimizer": True,
                        "history": True,
                        "buffers": True,
                    },
                    "Cold-restore proof is not bound to the actual complete checkpoint",
                )
            verify_cohort(
                path / "evaluated",
                row["evaluation_cohort_sha256"],
                model_id=row["bindings"]["run_id"],
                horizon=horizon,
                source_block=0,
                checkpoint_receipt=row["checkpoints"][-1]["receipt"],
                bindings=row["bindings"],
                qualification=True,
            )
        actual.append(
            {
                "ancestor": ancestor,
                "result_sha256": ref["result_sha256"],
                "cohorts": result["cohorts"],
            }
        )
    root = new_output(output, source_manifest)
    shutil.copyfile(collection_path, root / "COLLECTION.json")
    inventory_sha = seal_inventory(root, "QUALIFIED.json")
    result = {
        "schema": QUALIFIED_SCHEMA,
        "status": "qualified",
        **common,
        "environment": environment,
        "runtime_payload_sha256": identity(environment),
        "qualification_shards_complete": 5,
        "all_science_checks_passed": True,
        "component_tests": tests["tests"],
        "component_operation_counts": tests["component_operation_counts"],
        "actual_ancestors": actual,
        "known_failed_TRAIN_regressions": boundaries,
        "boundary_objective_particle_paths": 16,
        "boundary_additional_trace_replay_particle_paths": 16,
        "boundary_objective_core_transitions": 48,
        "boundary_additional_trace_replay_core_transitions": 48,
        "boundary_actual_media_files": 64,
        "ancestor_training_tasks": 120,
        "ancestor_training_particle_paths": 480,
        "ancestor_training_core_transitions": 960,
        "ancestor_evaluation_tasks": 120,
        "ancestor_evaluation_particle_paths": 480,
        "ancestor_evaluation_core_transitions": 960,
        "ancestor_actual_media_files": 1920,
        "component_actual_media_files": EXPECTED_COMPONENT_MEDIA,
        "total_actual_media_files": 1920 + EXPECTED_COMPONENT_MEDIA + 64,
        "component_API_events_not_added_to_scientific_case_denominators": True,
        "collection_file_sha256": collection_sha,
        "all_files_sha256": inventory_sha,
        "qualification_does_not_prove_fit_or_NDU_advantage": True,
        "original_train_data_read": True,
        "original_failed_train_case_regression": True,
        "TEST_opened": False,
        "formal_training_optimizer_updates": 0,
    }
    write_json(root / "QUALIFIED.json", result)
    return result


def admit_qualification(path, pin, common, *, require_same_runtime):
    result = read_pinned(path, pin)
    require(
        result.get("schema") == QUALIFIED_SCHEMA
        and result.get("status") == "qualified"
        and result.get("qualification_shards_complete") == 5
        and result.get("all_science_checks_passed") is True
        and all(result.get(key) == value for key, value in common.items())
        and result["component_tests"]["ran"] == EXPECTED_TESTS
        and result["component_tests"]["success"] is True
        and result["component_tests"]["skipped"] == 0
        and result["total_actual_media_files"] == 2072
        and result.get("boundary_actual_media_files") == 64
        and result.get("original_train_data_read") is True
        and result.get("original_failed_train_case_regression") is True
        and result.get("TEST_opened") is False
        and len(result.get("known_failed_TRAIN_regressions", [])) == 4
        and [row["ancestor"] for row in result["known_failed_TRAIN_regressions"]]
        == [name for name, _ in ANCESTORS]
        and len(result["actual_ancestors"]) == 4
        and [row["ancestor"] for row in result["actual_ancestors"]]
        == [name for name, _ in ANCESTORS]
        and result["runtime_payload_sha256"] == identity(result["environment"]),
        "Missing complete new same-source qualification",
    )
    if require_same_runtime:
        require(
            result["environment"] == validate_runtime(),
            "Actual runtime differs from the pinned new qualification",
        )
    return result


def train_chunk(
    source_manifest,
    source_sha,
    inputs,
    protocol_path,
    qualification_path,
    qualification_sha,
    run_index,
    start,
    stop,
    output,
    *,
    predecessor_path=None,
    predecessor_sha=None,
    resume_checkpoint=None,
    ancestor_root=None,
):
    started, cpu = time.perf_counter(), time.process_time()
    common = source_admission(source_manifest, source_sha, inputs, protocol_path)
    admit_qualification(
        qualification_path, qualification_sha, common, require_same_runtime=True
    )
    require(
        type(run_index) is int and 0 <= run_index < len(all_runs()),
        "Unknown complete training run index",
    )
    run = all_runs()[run_index]
    updates_to_do = validate_chunk(run["condition"], start, stop)
    binding = training_binding(
        source_sha,
        {key: common[key] for key in ("protocol_sha256", "protocol_file_sha256")},
        qualification_sha,
        run["ancestor"],
        run["condition"],
        run["replicate"],
    )
    root = new_output(output, source_manifest)
    plan = {
        "schema": CHUNK_SCHEMA + ".plan",
        "bindings": binding,
        "run_index": run_index,
        "start_update": start,
        "stop_update": stop,
        "run": run,
        "full_run_case_sha256": protocol()["training_case_pins"][run["run_id"]],
        "cases": [
            case
            for u in updates_to_do
            for case in training_cases(u, run["condition"], run["replicate"])
        ],
        "checkpoint_updates": list(checkpoint_updates(run["condition"])),
        "predecessor_receipt_sha256": predecessor_sha,
        "new_TEST_consumed": False,
    }
    write_json(root / "PLAN.json", plan)
    predecessor, checkpoints = None, []
    if start == 0:
        require(
            predecessor_path is predecessor_sha is resume_checkpoint is None,
            "Initial chunks cannot import a continuation state",
        )
        if ancestor_root is None:
            entries = download_ancestors(inputs, root / "ancestors", [run["ancestor"]])
            ancestor_directory = root / "ancestors"
        else:
            entries, _ = load_inputs(inputs)
            ancestor_directory = Path(ancestor_root)
        model, imported = load_sampled_ancestor(
            ancestor_directory, entries[run["ancestor"]]
        )
        configure(model)
        write_json(root / "IMPORT.json", imported)
        optimizer, history = optimizer_for(model), initial_history()
        checkpoints.append(
            make_checkpoint(
                model,
                optimizer,
                history,
                0,
                root / "CHECKPOINT-000.pt",
                bindings=binding,
            )
        )
    else:
        require(
            predecessor_path is not None
            and predecessor_sha is not None
            and resume_checkpoint is not None,
            "A noninitial chunk requires its exact completed predecessor and full checkpoint",
        )
        previous = read_pinned(predecessor_path, predecessor_sha)
        require(
            previous["schema"] == CHUNK_SCHEMA
            and previous["status"] == "complete"
            and previous["bindings"] == binding
            and previous["run_index"] == run_index
            and previous["stop_update"] == start
            and 0 <= previous["start_update"] < start,
            "Continuation cannot skip, replace, repeat or change a completed prefix",
        )
        final = previous["final_checkpoint"]
        require(
            final == previous["checkpoints"][-1]
            and final["receipt"]["completed_updates"] == start,
            "Predecessor has no exact final complete checkpoint",
        )
        model, optimizer, history = restore_checkpoint(
            resume_checkpoint, final["receipt"], bindings=binding
        )
        scientific = {
            "model": model.state_dict(),
            "buffers": dict(model.named_buffers()),
            "execution": validate_model(model),
            "optimizer": optimizer.state_dict(),
            "history": history,
        }
        require(
            tensor_digest(scientific) == final["scientific_payload_sha256"]
            and {key: tensor_digest(scientific[key]) for key in SCIENCE_KEYS}
            == final["scientific_component_sha256"]
            and history == previous["history"]
            and digest(validate_model(model)) == previous["final_execution_sha256"]
            and tensor_digest(optimizer.state_dict())
            == previous["final_optimizer_sha256"]
            and tensor_digest(history) == previous["final_history_sha256"],
            "Restored continuation model, Adam or scientific history changed",
        )
        predecessor = {
            "receipt_sha256": predecessor_sha,
            "run_id": run["run_id"],
            "start_update": previous["start_update"],
            "stop_update": previous["stop_update"],
            "final_checkpoint_file_sha256": final["receipt"]["file_sha256"],
            "final_checkpoint_payload_sha256": final["receipt"]["payload_sha256"],
        }
        shutil.copyfile(predecessor_path, root / "PREDECESSOR.json")
        write_json(
            root / "RESUME.json",
            {
                "predecessor": predecessor,
                "bindings": binding,
                "restored_scientific_payload_sha256": tensor_digest(scientific),
                "complete_model_optimizer_history_buffers_execution_equal": True,
                "checkpoint_source_bytes_sha256": sha(resume_checkpoint),
            },
        )
    completed, attempted = [], start
    try:
        for attempted in updates_to_do:
            directory = f"UPDATE-{attempted:03d}"
            result = train_update(
                model,
                optimizer,
                history,
                run["condition"],
                run["replicate"],
                attempted,
                root / directory,
                bindings=binding,
            )
            completed.append(
                {
                    "update": attempted,
                    "directory": directory,
                    "result_sha256": sha(root / directory / "UPDATE.json"),
                    "mean_objective": result["mean_objective"],
                    "actual_tasks": result["completed_masks"],
                    "actual_latent_paths": result["actual_latent_particle_paths"],
                    "actual_core_transitions": result["actual_core_transitions"],
                    "model_after_sha256": result["model_after_sha256"],
                    "optimizer_after_sha256": result["optimizer_after_sha256"],
                    "history_payload_sha256": tensor_digest(result["history_after"]),
                }
            )
            done = attempted + 1
            if done in checkpoint_updates(run["condition"]) or done == stop:
                checkpoints.append(
                    make_checkpoint(
                        model,
                        optimizer,
                        history,
                        done,
                        root / f"CHECKPOINT-{done:03d}.pt",
                        bindings=binding,
                    )
                )
            print(
                f"temporal-fit {run['run_id']} completed={done} chunk_stop={stop}",
                flush=True,
            )
    except BaseException as error:
        retain_failure(
            root,
            error,
            bindings=binding,
            model=model,
            optimizer=optimizer,
            history=history,
            attempted_update=attempted,
            completed_receipts=len(completed),
        )
        raise
    require(
        history["completed_updates"] == stop and len(completed) == stop - start,
        "A partial scientific prefix cannot be sealed complete",
    )
    require(
        validate_runtime() == binding["environment"],
        "Training changed its qualified runtime",
    )
    verify_source(source_manifest, source_sha)
    inventory_sha = seal_inventory(root, "CHUNK.json")
    result = {
        "schema": CHUNK_SCHEMA,
        "status": "complete",
        "bindings": binding,
        "run_index": run_index,
        "run_id": run["run_id"],
        "ancestor": run["ancestor"],
        "condition": run["condition"],
        "replicate": run["replicate"],
        "qualification_sha256": qualification_sha,
        "start_update": start,
        "stop_update": stop,
        "predecessor": predecessor,
        "plan_sha256": sha(root / "PLAN.json"),
        "all_files_sha256": inventory_sha,
        "checkpoints": checkpoints,
        "final_checkpoint": checkpoints[-1],
        "updates": completed,
        "history": history,
        "final_execution_sha256": digest(validate_model(model)),
        "final_optimizer_sha256": tensor_digest(optimizer.state_dict()),
        "final_history_sha256": tensor_digest(history),
        "actual_optimizer_updates": len(completed),
        "data_task_evaluations": 15 * len(completed),
        "actual_latent_particle_paths": sum(
            row["actual_latent_paths"] for row in completed
        ),
        "actual_core_transitions": sum(
            row["actual_core_transitions"] for row in completed
        ),
        "import_receipt_path": "IMPORT.json" if start == 0 else None,
        "new_TEST_consumed": False,
        "failed_or_partial_prefix_admitted": False,
        "cpu_seconds": time.process_time() - cpu,
        "wall_seconds_before_receipt": time.perf_counter() - started,
    }
    write_json(root / "CHUNK.json", result)
    return result


def configure_process(*, scientific=True):
    torch.set_num_threads(1)
    if torch.get_num_interop_threads() != 1:
        torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    if scientific:
        validate_runtime()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        required=True,
        choices=(
            "qualification-tests",
            "qualification-ancestor",
            "qualification-collect",
            "train",
            "registry",
            "evaluate",
            "collect",
        ),
    )
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--qualification")
    parser.add_argument("--qualification-sha256")
    parser.add_argument("--ancestor-index", type=int)
    parser.add_argument("--run-index", type=int)
    parser.add_argument("--ancestor-root")
    parser.add_argument("--start-update", type=int)
    parser.add_argument("--stop-update", type=int)
    parser.add_argument("--predecessor")
    parser.add_argument("--predecessor-sha256")
    parser.add_argument("--resume-checkpoint")
    parser.add_argument("--collection")
    parser.add_argument("--collection-sha256")
    parser.add_argument("--registry")
    parser.add_argument("--registry-sha256")
    parser.add_argument("--model-checkpoint")
    parser.add_argument("--model-index", type=int)
    parser.add_argument("--horizon", type=int, choices=(1, 3))
    parser.add_argument("--source-block", type=int, choices=range(4))
    args = parser.parse_args()
    configure_process(scientific=args.mode not in {"qualification-collect", "registry", "collect"})
    common_args = (args.source_manifest, args.source_sha256, args.inputs, args.protocol)
    try:
        if args.mode == "qualification-tests":
            result = qualify_tests(*common_args, args.output)
        elif args.mode == "qualification-ancestor":
            result = qualify_ancestor(
                *common_args,
                args.ancestor_index,
                args.output,
                ancestor_root=args.ancestor_root,
            )
        elif args.mode == "qualification-collect":
            require(
                args.collection is not None and args.collection_sha256 is not None,
                "Qualification collection pin required",
            )
            result = collect_qualification(
                *common_args, args.collection, args.collection_sha256, args.output
            )
        else:
            require(
                args.qualification is not None
                and args.qualification_sha256 is not None,
                "A pinned complete new qualification is required",
            )
            if args.mode == "train":
                result = train_chunk(
                    *common_args,
                    args.qualification,
                    args.qualification_sha256,
                    args.run_index,
                    args.start_update,
                    args.stop_update,
                    args.output,
                    predecessor_path=args.predecessor,
                    predecessor_sha=args.predecessor_sha256,
                    resume_checkpoint=args.resume_checkpoint,
                    ancestor_root=args.ancestor_root,
                )
            elif args.mode == "registry":
                from .temporal_fitting_registry_v1 import build_registry

                require(
                    args.collection is not None and args.collection_sha256 is not None,
                    "Training collection pin required",
                )
                common = source_admission(*common_args)
                admit_qualification(
                    args.qualification,
                    args.qualification_sha256,
                    common,
                    require_same_runtime=False,
                )
                result = build_registry(
                    args.collection,
                    args.collection_sha256,
                    args.output,
                    source_manifest_sha256=args.source_sha256,
                    protocol_pins={
                        key: common[key]
                        for key in ("protocol_sha256", "protocol_file_sha256")
                    },
                    qualification_path=args.qualification,
                    qualification_sha256=args.qualification_sha256,
                )
            else:
                from .temporal_fitting_collect_v1 import (
                    collect_evaluation,
                    run_evaluation,
                )

                require(
                    args.registry is not None and args.registry_sha256 is not None,
                    "Pinned complete 28-model registry required",
                )
                if args.mode == "evaluate":
                    result = run_evaluation(
                        *common_args,
                        args.qualification,
                        args.qualification_sha256,
                        args.registry,
                        args.registry_sha256,
                        args.model_index,
                        args.horizon,
                        args.source_block,
                        args.output,
                        checkpoint_override=args.model_checkpoint,
                    )
                else:
                    require(
                        args.collection is not None
                        and args.collection_sha256 is not None,
                        "Complete TEST collection pin required",
                    )
                    result = collect_evaluation(
                        *common_args,
                        args.qualification,
                        args.qualification_sha256,
                        args.registry,
                        args.registry_sha256,
                        args.collection,
                        args.collection_sha256,
                        args.output,
                    )
        print(
            json.dumps(
                {
                    "schema": result["schema"],
                    "status": result.get("status"),
                    "source_manifest_sha256": args.source_sha256,
                }
            ),
            flush=True,
        )
    except BaseException as error:
        root = Path(args.output)
        if root.is_dir():
            retain_failure(root, error)
        raise


if __name__ == "__main__":
    main()
