"""Source-bound qualification, training, export, fresh evaluation and analysis."""

import argparse
import contextlib
import json
import os
from pathlib import Path
import time
import traceback
import unittest

import torch

from .model import tensor_digest
from .sampled_branch_worker_v3 import _verify_actual_record, verify_source
from .sampled_training_checkpoint_v3 import write_json
from .sampled_media_cv_training_analysis_v5 import analyze_test, select_static
from .sampled_media_cv_training_evaluation_v5 import collect, run as evaluate
from .sampled_media_cv_training_plan_v5 import CV_ANALYSIS_SHA256, identity, protocol
from .sampled_media_cv_training_registry_v5 import (
    build_registry,
    load_model,
    pinned_json,
    read_registry,
)
from .sampled_media_cv_training_worker_v5 import (
    cpu,
    run as train,
    runtime_identity,
    sha,
    validate_prior_cv,
)


SCHEMA = "hepta.sampled-service-media-cv-training-qualification.v5"
ANALYSIS_TESTS = __package__ + ".test_sampled_media_cv_training_analysis_v5"
CV_TESTS = __package__ + ".test_sampled_service_media_cv_v4"


def collection(
    shard_roots,
    output,
    *,
    source_sha256,
    registry_sha256,
    role,
    qualification=False,
    selection_sha256=None,
):
    value = {
        "schema": "hepta.complete-media-cv-training-evaluation-collection.v5",
        "source_sha256": source_sha256,
        "registry_sha256": registry_sha256,
        "role": role,
        "qualification": qualification,
        "selection_sha256": selection_sha256,
        "shards": [
            {
                "root": str(Path(root).resolve()),
                "results_sha256": sha(Path(root) / "RESULTS.json"),
            }
            for root in shard_roots
        ],
    }
    write_json(output, value)
    return sha(output)


def analyze(
    collection_path,
    collection_sha256,
    registry_path,
    registry_sha256,
    source_manifest,
    source_sha256,
    output,
    *,
    role,
    selection_path=None,
    selection_sha256=None,
    qualification=False,
):
    started, started_cpu = time.perf_counter(), cpu()
    source = verify_source(source_manifest, source_sha256)
    registry = read_registry(
        registry_path,
        registry_sha256,
        source_sha256,
        qualification=qualification,
        require_execution_runtime=False,
    )
    if role not in {"SELECTION", "TEST"}:
        raise ValueError("Unknown new-study analysis role")
    rows = collect(
        collection_path,
        collection_sha256,
        registry_path=registry_path,
        registry_sha256=registry_sha256,
        source_sha256=source_sha256,
        role=role,
        selection_path=selection_path,
        selection_sha256=selection_sha256,
        qualification=qualification,
    )
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "COLLECTED_ROWS.json", rows)
    pins = {
        "source_sha256": source_sha256,
        "registry_sha256": registry_sha256,
        "rows_sha256": sha(output / "COLLECTED_ROWS.json"),
        "qualification": qualification,
    }
    if role == "SELECTION":
        if selection_path is not None or selection_sha256 is not None:
            raise ValueError("New SELECTION cannot consume a later selected result")
        result = select_static(rows, registry["models"], **pins)
        name = "SELECTION.json"
    else:
        selected = pinned_json(selection_path, selection_sha256)
        result = analyze_test(rows, registry["models"], selected, **pins)
        name = "TEST.json"
    write_json(output / name, result)
    report = {
        "schema": "hepta.media-cv-training-complete-analysis-execution.v5",
        "role": role,
        "qualification": qualification,
        "source": source,
        "protocol_sha256": identity(protocol()),
        "collection_sha256": collection_sha256,
        "registry_sha256": registry_sha256,
        "selection_sha256": selection_sha256,
        "rows_sha256": pins["rows_sha256"],
        "result_file": name,
        "result_sha256": sha(output / name),
        "actual_rows": len(rows),
        "complete_population": True,
        "execution_runtime": registry["runtime"],
        "read_only_analysis_runtime": runtime_identity(),
        "observed_failure_rows_dropped": 0,
        "model_or_controller_executed_during_analysis": False,
        "whole_process_wall_seconds": time.perf_counter() - started,
        "whole_process_cpu_seconds": cpu() - started_cpu,
        "auto_promotion": False,
    }
    write_json(output / "RESULTS.json", report)
    return report


def _tests(module, output, expected):
    output.mkdir(parents=True, exist_ok=False)
    with (
        (output / "STDOUT.log").open("x") as stdout,
        (output / "STDERR.log").open("x") as stderr,
    ):
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            suite = unittest.defaultTestLoader.loadTestsFromName(module)
            loaded = suite.countTestCases()
            result = unittest.TextTestRunner(stream=stderr, verbosity=2).run(suite)
    report = {
        "loaded": loaded,
        "run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "success": result.wasSuccessful()
        and loaded == result.testsRun == expected
        and not result.skipped,
    }
    write_json(output / "RESULTS.json", report)
    if not report["success"]:
        raise ValueError("Required complete component tests failed; retain all logs")
    return report


def _actual_inventory(root):
    trajectories = sorted(root.rglob("TRAJECTORY.json"))
    media = 0
    for path in trajectories:
        record = json.loads(path.read_bytes())
        _verify_actual_record(path.parent, record)
        if record["failure"] is not None or set(record["artifact_sha256"]) != {
            "text",
            "image",
            "audio",
            "video",
        }:
            raise ValueError(
                "Qualification retained a failed or incomplete four-modal request"
            )
        media += len(record["artifact_sha256"])
    return len(trajectories), media


def qualify(
    checkpoint_manifest,
    old_registry_path,
    prior_cv_analysis,
    source_manifest,
    source_sha256,
    output,
):
    torch.set_num_threads(1)
    started, started_cpu = time.perf_counter(), cpu()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": SCHEMA,
        "status": "failed_with_retained_population",
        "source_sha256": source_sha256,
        "protocol_sha256": identity(protocol()),
        "runtime": runtime_identity(),
        "prior_cv_analysis_sha256": CV_ANALYSIS_SHA256,
        "training_returned": 0,
        "selection_returned": 0,
        "TEST_returned": 0,
        "unit_actual_requests": 0,
        "actual_requests": 0,
        "all_model_packets_roundtrip_equal": False,
        "actual_collectors_passed": False,
        "all_science_checks_passed": False,
        "qualification_is_formal": False,
        "model_performance_or_optimality_claimed": False,
    }
    write_json(
        output / "PLAN.json",
        {
            "protocol": protocol(),
            "binding": report,
            "expected_actual_requests": 274,
            "expected_actual_media": 1096,
            "source_immutable": True,
            "no_automatic_resume": True,
        },
    )
    phase = "source_and_prior_CV_acceptance"
    try:
        verify_source(source_manifest, source_sha256)
        validate_prior_cv(prior_cv_analysis)
        phase = "new_pure_statistical_contract_tests"
        report["analysis_tests"] = _tests(ANALYSIS_TESTS, output / "analysis_tests", 5)
        phase = "inherited_CV_tests_with_six_actual_requests"
        prior_env = os.environ.get("HEPTA_MEDIA_CV_QUALIFICATION_ROOT")
        os.environ["HEPTA_MEDIA_CV_QUALIFICATION_ROOT"] = str(output / "cv_unit_actual")
        try:
            report["CV_tests"] = _tests(CV_TESTS, output / "cv_tests", 5)
        finally:
            if prior_env is None:
                os.environ.pop("HEPTA_MEDIA_CV_QUALIFICATION_ROOT", None)
            else:
                os.environ["HEPTA_MEDIA_CV_QUALIFICATION_ROOT"] = prior_env
        unit_requests, unit_media = _actual_inventory(output / "cv_unit_actual")
        if unit_requests != 6 or unit_media != 24:
            raise ValueError(
                "Inherited test request denominator differs from its fixed six actual cases"
            )
        report["unit_actual_requests"] = unit_requests
        phase = "all_four_actual_training_updates_and_strict_state_restore"
        training = train(
            checkpoint_manifest,
            source_manifest,
            source_sha256,
            output / "training",
            role="QUALIFICATION",
            prior_cv_analysis=prior_cv_analysis,
        )
        report["training_qualification"] = training
        report["training_qualification_sha256"] = sha(output / "training/RESULTS.json")
        report["training_returned"] = sum(
            row["returned_requests"] for row in training["runs"]
        )
        if training["status"] != "qualified" or report["training_returned"] != 40:
            raise ValueError(
                "All four actual CV update/restore qualifications are required"
            )
        phase = "four_actual_updated_model_packets"
        registry = build_registry(
            old_registry_path,
            source_manifest,
            source_sha256,
            output / "models",
            qualification_root=output / "training",
        )
        registry_path, registry_pin = (
            output / "models/MODEL_REGISTRY.json",
            sha(output / "models/MODEL_REGISTRY.json"),
        )
        roundtrips = []
        for entry in registry["models"]:
            model, history = load_model(
                registry_path, entry, source_sha256, qualification=True
            )
            roundtrips.append(
                tensor_digest(model.state_dict()) == entry["model_sha256"]
                and history == entry["history"]
            )
        report["all_model_packets_roundtrip_equal"] = len(roundtrips) == 4 and all(
            roundtrips
        )
        if not report["all_model_packets_roundtrip_equal"]:
            raise ValueError("New qualification packet restore differs")
        phase = "actual_fixed_selection_196"
        selected_execution = evaluate(
            registry_path,
            registry_pin,
            source_manifest,
            source_sha256,
            output / "SELECTION",
            role="SELECTION",
            qualification=True,
        )
        report["selection_returned"] = selected_execution["returned_requests"]
        if (
            selected_execution["status"] != "complete_assigned_shard"
            or report["selection_returned"] != 196
        ):
            raise ValueError("Complete actual fixed qualification population failed")
        phase = "actual_selection_collector_and_frozen_argmin"
        collection_path = output / "SELECTION_COLLECTION.json"
        collection_pin = collection(
            [output / "SELECTION"],
            collection_path,
            source_sha256=source_sha256,
            registry_sha256=registry_pin,
            role="SELECTION",
            qualification=True,
        )
        analyze(
            collection_path,
            collection_pin,
            registry_path,
            registry_pin,
            source_manifest,
            source_sha256,
            output / "SELECTION_analysis",
            role="SELECTION",
            qualification=True,
        )
        selected_path = output / "SELECTION_analysis/SELECTION.json"
        selected_pin = sha(selected_path)
        report["actual_qualification_selection_sha256"] = selected_pin
        phase = "actual_TEST_32_consumes_qualified_selection"
        tested_execution = evaluate(
            registry_path,
            registry_pin,
            source_manifest,
            source_sha256,
            output / "TEST",
            role="TEST",
            qualification=True,
            selection_path=selected_path,
            selection_sha256=selected_pin,
        )
        report["TEST_returned"] = tested_execution["returned_requests"]
        if (
            tested_execution["status"] != "complete_assigned_shard"
            or report["TEST_returned"] != 32
        ):
            raise ValueError("Complete actual qualification TEST dispatch failed")
        phase = "actual_TEST_collector_and_complete_arithmetic"
        collection_path = output / "TEST_COLLECTION.json"
        collection_pin = collection(
            [output / "TEST"],
            collection_path,
            source_sha256=source_sha256,
            registry_sha256=registry_pin,
            role="TEST",
            qualification=True,
            selection_sha256=selected_pin,
        )
        analyze(
            collection_path,
            collection_pin,
            registry_path,
            registry_pin,
            source_manifest,
            source_sha256,
            output / "TEST_analysis",
            role="TEST",
            selection_path=selected_path,
            selection_sha256=selected_pin,
            qualification=True,
        )
        report["actual_collectors_passed"] = True
        phase = "complete_274_actual_media_core_ledger_verification"
        actual, media = _actual_inventory(output)
        report["actual_requests"], report["actual_media_files"] = actual, media
        if (
            actual != 274
            or media != 1096
            or actual
            != report["unit_actual_requests"]
            + report["training_returned"]
            + report["selection_returned"]
            + report["TEST_returned"]
        ):
            raise ValueError(
                "Actual qualification requests or four-media inventory differs"
            )
        verify_source(source_manifest, source_sha256)
        report["actual_four_modal_media_core_ledger_verified"] = True
        report["all_science_checks_passed"] = True
        report["status"] = "qualified"
    except Exception as exc:
        report["failure"] = {
            "phase": phase,
            "exception": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(),
        }
        report["actual_requests"] = len(list(output.rglob("TRAJECTORY.json")))
    report["whole_process_wall_seconds"] = time.perf_counter() - started
    report["whole_process_cpu_seconds"] = cpu() - started_cpu
    files = {
        path.relative_to(output).as_posix(): {
            "sha256": sha(path),
            "bytes": path.stat().st_size,
        }
        for path in sorted(output.rglob("*"))
        if path.is_file()
    }
    write_json(
        output / "ALL_FILES.json",
        {"files": files, "before_final_qualification_receipt": True},
    )
    report["all_files_sha256"] = sha(output / "ALL_FILES.json")
    write_json(output / "QUALIFIED.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=("qualify", "train", "export", "evaluate", "analyze")
    )
    for name in ("source-manifest", "source-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    for name in (
        "checkpoint-manifest",
        "old-registry",
        "prior-cv-analysis",
        "qualification",
        "qualification-sha256",
        "training-collection",
        "training-collection-sha256",
        "registry",
        "registry-sha256",
        "selection",
        "selection-sha256",
        "collection",
        "collection-sha256",
    ):
        parser.add_argument("--" + name)
    parser.add_argument("--run-id", action="append", default=[])
    parser.add_argument("--role", choices=("SELECTION", "TEST"))
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int)
    args = parser.parse_args()
    if args.mode == "qualify":
        result = qualify(
            args.checkpoint_manifest,
            args.old_registry,
            args.prior_cv_analysis,
            args.source_manifest,
            args.source_sha256,
            args.output,
        )
    elif args.mode == "train":
        result = train(
            args.checkpoint_manifest,
            args.source_manifest,
            args.source_sha256,
            args.output,
            role="TRAIN",
            selected_runs=tuple(args.run_id),
            qualification_path=args.qualification,
            qualification_sha256=args.qualification_sha256,
            prior_cv_analysis=args.prior_cv_analysis,
        )
    elif args.mode == "export":
        result = build_registry(
            args.old_registry,
            args.source_manifest,
            args.source_sha256,
            args.output,
            collection_path=args.training_collection,
            collection_sha256=args.training_collection_sha256,
        )
    elif args.mode == "evaluate":
        result = evaluate(
            args.registry,
            args.registry_sha256,
            args.source_manifest,
            args.source_sha256,
            args.output,
            role=args.role,
            start=args.start,
            stop=args.stop,
            selection_path=args.selection,
            selection_sha256=args.selection_sha256,
            qualification_path=args.qualification,
            qualification_sha256=args.qualification_sha256,
        )
    else:
        result = analyze(
            args.collection,
            args.collection_sha256,
            args.registry,
            args.registry_sha256,
            args.source_manifest,
            args.source_sha256,
            args.output,
            role=args.role,
            selection_path=args.selection,
            selection_sha256=args.selection_sha256,
        )
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    if result.get("status") == "failed_with_retained_population":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
