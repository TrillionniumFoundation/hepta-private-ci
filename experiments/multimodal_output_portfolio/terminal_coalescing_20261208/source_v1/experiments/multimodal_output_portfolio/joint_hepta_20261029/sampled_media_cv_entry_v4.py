"""Same-source qualification and complete frozen-cohort CV replay entry."""

import argparse
import contextlib
import json
import os
from pathlib import Path
import time
import traceback
import unittest

import torch

from .contract import digest
from .mechanism_data import batch
from .media import read_bundle
from .predictable_baseline_v3 import HistoricalResidualBaseline
from .sampled_branch_worker_v3 import load_sampled_ancestor, verify_source
from .sampled_execution_contract_v3 import RestorationObserver, model_execution_snapshot
from .sampled_media_cv_diagnostic_v4 import gradients, gram_report, replay_snapshot
from .sampled_media_cv_plan_v4 import (
    INHERITED_SOURCE_SHA256,
    REGISTRY_SHA256,
    protocol,
    qualification_cases,
)
from .sampled_replay_v3 import replay_sampled
from .sampled_runtime_v3 import execute_sampled
from .sampled_training_checkpoint_v3 import save_torch, write_json
from .sampled_training_gradient_v3 import parameter_partition
from .sampled_training_plan_v3 import ANCESTORS, ANCESTOR_MANIFEST_SHA256, identity
from .sampled_training_registry_v3 import read_registry, sha
from .sampled_training_update_v3 import parameter_groups
from .sampled_training_worker_v3 import (
    append_record,
    cpu,
    runtime_identity as base_runtime_identity,
)


SCHEMA = "hepta.sampled-service-media-cv.execution.v4"
TEST_MODULE = "experiments.multimodal_output_portfolio.joint_hepta_20261029.test_sampled_service_media_cv_v4"


def runtime_identity():
    return {
        **base_runtime_identity(),
        "interop_threads": torch.get_num_interop_threads(),
        "default_dtype": str(torch.get_default_dtype()),
        "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
    }


def inventory(root):
    files = {
        path.relative_to(root).as_posix(): {
            "sha256": sha(path),
            "bytes": path.stat().st_size,
        }
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }
    write_json(root / "ALL_FILES.json", {"files": files, "before_final_result": True})
    return sha(root / "ALL_FILES.json")


def qualify(source_manifest, source_sha256, ancestor_manifest, checkpoint_root, output):
    started, started_cpu = time.perf_counter(), cpu()
    verify_source(source_manifest, source_sha256)
    if sha(ancestor_manifest) != ANCESTOR_MANIFEST_SHA256:
        raise ValueError("Original four-ancestor manifest changed")
    original = json.loads(Path(ancestor_manifest).read_bytes())
    entries = {entry["label"]: entry for entry in original["checkpoints"]}
    if {label: entry["file_sha256"] for label, entry in entries.items()} != dict(
        ANCESTORS
    ):
        raise ValueError("Qualification must cover all four original ancestors")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    cases = qualification_cases()
    write_json(
        output / "PLAN.json",
        {
            "schema": SCHEMA,
            "mode": "qualification",
            "source_sha256": source_sha256,
            "protocol": protocol(),
            "protocol_sha256": identity(protocol()),
            "ancestor_manifest_sha256": ANCESTOR_MANIFEST_SHA256,
            "runtime": runtime_identity(),
            "cases": cases,
            "new_actual_requests_expected": 30,
            "formal_original_population_consumed": False,
        },
    )
    os.environ["HEPTA_MEDIA_CV_QUALIFICATION_ROOT"] = str(output / "tests" / "actual")
    (output / "tests").mkdir()
    with (
        (output / "tests" / "STDOUT.log").open("x") as stdout,
        (output / "tests" / "STDERR.log").open("x") as stderr,
    ):
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            suite = unittest.defaultTestLoader.loadTestsFromName(TEST_MODULE)
            loaded = suite.countTestCases()
            result = unittest.TextTestRunner(stream=stderr, verbosity=2).run(suite)
    tests = {
        "loaded": loaded,
        "run": result.testsRun,
        "errors": len(result.errors),
        "failures": len(result.failures),
        "skipped": len(result.skipped),
        "success": result.wasSuccessful()
        and loaded == result.testsRun == 5
        and not result.skipped,
    }
    write_json(output / "tests" / "RESULTS.json", tests)
    if not tests["success"]:
        raise ValueError(
            "New estimator qualification tests failed; retain all actual test outputs"
        )
    actual = []
    for label, _ in ANCESTORS:
        destination = output / "ancestors" / label
        destination.mkdir(parents=True, exist_ok=False)
        model, imported = load_sampled_ancestor(checkpoint_root, entries[label])
        parameter_groups(model)
        groups = parameter_partition(model)
        before = digest(model_execution_snapshot(model))
        history = HistoricalResidualBaseline(strength=1.0)
        baseline = history.begin_update(0, len(cases))
        save_torch(
            destination / "MODEL.pt",
            {"config": model.config, "model": model.state_dict()},
        )
        write_json(
            destination / "PLAN.json",
            {
                "ancestor": label,
                "import": imported,
                "model_execution_sha256": before,
                "cases": cases,
                "baseline": baseline.receipt(),
                "parameter_groups": {
                    group: [name for name, _ in values]
                    for group, values in groups.items()
                },
            },
        )
        requests, returned = [], []
        with (destination / "ATTEMPTS.jsonl").open("x") as attempts:
            for case in cases:
                episode_path = destination / f"episode-{case['position']:02d}"
                append_record(
                    attempts,
                    {
                        "event": "request_started",
                        "case": case,
                        "case_id": identity(case),
                    },
                )
                public, target = batch([case["source_id"]], case["namespace"])
                public = {
                    key: value if key == "tokens" else value.double()
                    for key, value in public.items()
                }
                save_torch(
                    destination / f"INPUT-{case['position']:02d}.pt",
                    {
                        "public": public,
                        "target": target,
                        "source_id": case["source_id"],
                        "namespace": case["namespace"],
                    },
                )
                observer = RestorationObserver(
                    target, namespace=case["namespace"], source_id=case["source_id"]
                )
                with torch.no_grad():
                    episode = execute_sampled(
                        model,
                        public,
                        observer,
                        episode_path,
                        seed=case["seed"],
                        source_id=case["source_id"],
                        initial_credits=case["budget"],
                        horizon=case["horizon"],
                        strategy=case["strategy"],
                        fixed_actions=tuple(case["fixed_actions"]),
                        resource_observation="logical_zero",
                        learning_baseline=baseline,
                    )
                row = {
                    "case": case,
                    "case_id": identity(case),
                    "failure": episode.record["failure"],
                    "trajectory_sha256": sha(episode_path / "TRAJECTORY.json"),
                    "audit_close_sha256": sha(episode_path / "AUDIT_CLOSE.json"),
                }
                append_record(attempts, {"event": "request_returned", **row})
                returned.append(row)
                requests.append((public, target, observer, episode_path))
        write_json(destination / "ROWS.json", returned)
        if len(returned) != len(cases) or any(
            row["failure"] is not None for row in returned
        ):
            raise ValueError(
                "The whole actual ancestor population must succeed before any gradient comparison"
            )
        replays = [
            replay_sampled(model, public, observer, path)
            for public, _, observer, path in requests
        ]
        vectors, receipt = gradients(
            model,
            groups,
            replays,
            [target for _, target, _, _ in requests],
            baseline,
            destination / "RAW_CORE_GRADIENTS.pt",
        )
        write_json(destination / "GRADIENTS.json", receipt)
        gram = gram_report([vectors])
        write_json(destination / "GRAM.json", gram)
        raw = torch.load(
            destination / "RAW_CORE_GRADIENTS.pt", map_location="cpu", weights_only=True
        )
        matrix = torch.stack(
            [
                torch.cat(
                    [
                        torch.zeros_like(parameter).reshape(-1)
                        if raw[estimator][name] is None
                        else raw[estimator][name].reshape(-1)
                        for name, parameter in groups["core"]
                    ]
                )
                for estimator in ("text_rb", "media_cv", "anchor")
            ]
        )
        if not torch.equal(
            matrix @ matrix.T,
            torch.tensor(
                gram["core"]["complete_three_estimator_gram"], dtype=torch.float64
            ),
        ):
            raise ValueError(
                "Actual qualification raw core gradients do not reconstruct the saved Gram"
            )
        if digest(model_execution_snapshot(model)) != before:
            raise ValueError("Qualification changed the model or execution flags")
        actual.append(
            {
                "ancestor": label,
                "model_execution_sha256": before,
                "requests": len(returned),
                "model_unchanged": True,
                "core_gram_reconstructed": True,
                "gradient_receipt_sha256": sha(destination / "GRADIENTS.json"),
                "gram_sha256": sha(destination / "GRAM.json"),
                "raw_core_sha256": sha(destination / "RAW_CORE_GRADIENTS.pt"),
            }
        )
    trajectories = sorted(output.rglob("TRAJECTORY.json"))
    if len(trajectories) != 30:
        raise ValueError("The exact 30-request qualification population changed")
    media_count = 0
    for path in trajectories:
        record = json.loads(path.read_bytes())
        _, hashes = read_bundle(path.parent / "outputs")
        if (
            record["failure"] is not None
            or set(hashes) != {"image", "audio", "video", "text"}
            or hashes != record["artifact_sha256"]
        ):
            raise ValueError(
                "Actual qualification four-modal files or population changed"
            )
        media_count += len(hashes)
    verify_source(source_manifest, source_sha256)
    all_files_sha = inventory(output)
    qualified = {
        "schema": SCHEMA + ".qualified",
        "status": "qualified",
        "source_sha256": source_sha256,
        "protocol_sha256": identity(protocol()),
        "runtime": runtime_identity(),
        "tests": tests,
        "actual_ancestors": actual,
        "actual_requests": len(trajectories),
        "actual_media_files": media_count,
        "actual_four_modal_sha_verified": True,
        "actual_raw_core_grams_reconstructed": True,
        "optimizer_updates": 0,
        "formal_original_population_consumed": False,
        "all_files_sha256": all_files_sha,
        "whole_process_wall_seconds": time.perf_counter() - started,
        "whole_process_cpu_seconds": cpu() - started_cpu,
        "variance_dominance_or_training_gain_claimed": False,
    }
    write_json(output / "QUALIFIED.json", qualified)
    return qualified


def run_replay(args):
    verify_source(args.source_manifest, args.source_sha256)
    if sha(args.qualification) != args.qualification_sha256:
        raise ValueError("Independent source/runtime qualification receipt changed")
    qualified = json.loads(Path(args.qualification).read_bytes())
    if (
        qualified.get("schema") != SCHEMA + ".qualified"
        or qualified.get("status") != "qualified"
        or qualified["source_sha256"] != args.source_sha256
        or qualified["protocol_sha256"] != identity(protocol())
        or qualified["runtime"] != runtime_identity()
        or qualified["actual_requests"] != 30
        or qualified["actual_media_files"] != 120
        or qualified["tests"]["run"] != 5
        or qualified.get("actual_raw_core_grams_reconstructed") is not True
    ):
        raise ValueError(
            "A different source or runtime qualification cannot admit this replay"
        )
    registry = read_registry(args.registry, REGISTRY_SHA256, qualification=False)
    if sha(args.original_snapshots) != args.original_snapshots_sha256:
        raise ValueError("Original complete gradient population mapping changed")
    mapping = json.loads(Path(args.original_snapshots).read_bytes())
    allowed = [row["model_id"] for row in registry["models"]]
    if (
        mapping["registry_sha256"] != REGISTRY_SHA256
        or mapping["source_sha256"] != INHERITED_SOURCE_SHA256
        or [row["model_id"] for row in mapping["snapshots"]] != allowed
        or len(allowed) != 36
    ):
        raise ValueError("The original full 36-model population cannot be changed")
    selected = args.models.split(",") if args.models else allowed
    if len(set(selected)) != len(selected) or not set(selected).issubset(allowed):
        raise ValueError("Unknown or repeated assigned replay snapshot")
    entries = [row for row in registry["models"] if row["model_id"] in selected]
    locations = {row["model_id"]: row for row in mapping["snapshots"]}
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    write_json(
        output / "PLAN.json",
        {
            "schema": SCHEMA,
            "mode": "posthoc_replay",
            "source_sha256": args.source_sha256,
            "protocol_sha256": identity(protocol()),
            "qualification_sha256": args.qualification_sha256,
            "runtime": runtime_identity(),
            "original_snapshots_sha256": args.original_snapshots_sha256,
            "assigned_model_ids": [row["model_id"] for row in entries],
            "new_scientific_requests": 0,
            "optimizer_updates": 0,
        },
    )
    results = []
    for entry in entries:
        location = locations[entry["model_id"]]
        original = Path(location["directory"])
        if (
            sha(original / "RESULTS.json") != location["result_sha256"]
            or sha(original / "PLAN.json") != location["plan_sha256"]
        ):
            raise ValueError(
                "Original completed snapshot identity differs from its bound mapping"
            )
        target = output / entry["model_id"]
        result = replay_snapshot(args.registry, entry, original, target)
        results.append(
            {
                "model_id": entry["model_id"],
                "directory": str(target),
                "result_sha256": sha(target / "RESULTS.json"),
                "gram_sha256": result["gram_sha256"],
            }
        )
    verify_source(args.source_manifest, args.source_sha256)
    all_files = inventory(output)
    result = {
        "schema": SCHEMA,
        "status": "complete",
        "source_sha256": args.source_sha256,
        "assigned_model_ids": [row["model_id"] for row in entries],
        "completed_models": len(results),
        "rows": results,
        "new_scientific_requests": 0,
        "original_requests_replayed": len(results) * 80,
        "optimizer_updates": 0,
        "posthoc_comparison": True,
        "all_files_sha256": all_files,
    }
    write_json(output / "RESULTS.json", result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("qualify", "replay"))
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--ancestor-manifest")
    parser.add_argument("--checkpoint-root")
    parser.add_argument("--qualification")
    parser.add_argument("--qualification-sha256")
    parser.add_argument("--registry")
    parser.add_argument("--original-snapshots")
    parser.add_argument("--original-snapshots-sha256")
    parser.add_argument("--models", default="")
    args = parser.parse_args()
    torch.set_num_threads(1)
    try:
        if args.mode == "qualify":
            result = qualify(
                args.source_manifest,
                args.source_sha256,
                args.ancestor_manifest,
                args.checkpoint_root,
                args.output,
            )
        else:
            result = run_replay(args)
        print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    except BaseException as error:
        output = Path(args.output)
        if output.is_dir() and not (output / "FAILED.json").exists():
            write_json(
                output / "FAILED.json",
                {
                    "schema": SCHEMA + ".failed",
                    "type": type(error).__name__,
                    "message": str(error),
                    "traceback": traceback.format_exc(),
                    "complete_plan_and_partial_prefix_retained": True,
                    "missing_cases_not_dropped_or_replaced": True,
                },
            )
        raise


if __name__ == "__main__":
    main()
