"""Qualify the independent evaluation runner before any formal evaluation."""

import argparse
import io
import json
from pathlib import Path
import time
import traceback
import unittest

import torch

from .model import tensor_digest
from .sampled_branch_worker_v3 import verify_source
from .sampled_training_checkpoint_v3 import write_json
from .sampled_training_evaluation_plan_v3 import declaration
from .sampled_training_evaluation_v3 import collect, run as evaluate
from .sampled_training_gradient_v3 import run as diagnose
from .sampled_training_gradient_collection_v3 import collect as collect_gradients
from .sampled_training_plan_v3 import identity, protocol
from .sampled_training_registry_v3 import build_registry, load_model, sha
from .sampled_training_worker_v3 import cpu, runtime_identity


SCHEMA = "hepta.sampled-service-training-evaluation-qualification.v3"


def run(checkpoint_manifest, source_manifest, source_sha256, output):
    started, started_cpu = time.perf_counter(), cpu()
    torch.set_num_threads(1)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": SCHEMA,
        "status": "failed_with_retained_population",
        "source_sha256": source_sha256,
        "protocol_sha256": identity(protocol()),
        "evaluation_declaration_sha256": identity(declaration()),
        "runtime": runtime_identity(),
        "selection_returned": 0,
        "dev_returned": 0,
        "gradient_returned": 0,
        "all_model_packets_roundtrip_equal": False,
        "all_science_checks_passed": False,
        "gradient_raw_core_gram_verified": False,
        "qualification_episodes_enter_formal_population": False,
        "semantic_qualification": False,
        "foundation_model_quality_claimed": False,
    }
    write_json(
        output / "PLAN.json",
        {
            "binding": report,
            "declaration": declaration(),
            "actual_requests": 248,
            "analysis_contract_tests_expected": 6,
        },
    )
    phase = "source_verification"
    try:
        verify_source(source_manifest, source_sha256)
        phase = "analysis_contract_tests"
        module = __package__ + ".test_sample_training_analysis"
        log = io.StringIO()
        tests = unittest.TextTestRunner(stream=log, verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromName(module)
        )
        (output / "ANALYSIS_TESTS.log").write_text(log.getvalue())
        report["analysis_tests"] = {
            "run": tests.testsRun,
            "failures": len(tests.failures),
            "errors": len(tests.errors),
            "skipped": len(tests.skipped),
            "synthetic_contract_fixtures_not_model_results": True,
        }
        if not tests.wasSuccessful() or tests.testsRun != 6 or tests.skipped:
            raise ValueError(
                "Evaluation analysis contract tests did not pass completely"
            )
        phase = "four_ancestor_registry_and_model_packet_roundtrip"
        registry = build_registry(
            checkpoint_manifest, output / "models", qualification=True
        )
        registry_path = output / "models/MODEL_REGISTRY.json"
        registry_pin = sha(registry_path)
        equal = []
        for entry in registry["models"]:
            model, history = load_model(registry_path, entry)
            equal.append(
                tensor_digest(model.state_dict()) == entry["model_sha256"]
                and history == entry["history"]
            )
        report["model_registry_sha256"] = registry_pin
        report["all_model_packets_roundtrip_equal"] = len(equal) == 4 and all(equal)
        if not report["all_model_packets_roundtrip_equal"]:
            raise ValueError("An actual sampled model packet failed safe restoration")
        reports = {}
        for role in ("SELECTION", "DEV"):
            phase = "actual_" + role.lower() + "_qualification"
            result = evaluate(
                registry_path,
                registry_pin,
                source_manifest,
                source_sha256,
                output / role,
                role=role,
                qualification=True,
            )
            reports[role] = result
            report[role.lower() + "_returned"] = result["returned_requests"]
            if (
                result["status"] != "complete_assigned_shard"
                or result["returned_episode_failures"]
            ):
                raise ValueError(
                    "Actual evaluation qualification has missing or failed episodes"
                )
            phase = "retained_" + role.lower() + "_trajectory_and_close_collection"
            collection = {
                "schema": "hepta.sampled-service-evaluation-shard-collection.v3",
                "shards": [
                    {
                        "root": str((output / role).resolve()),
                        "results_sha256": sha(output / role / "RESULTS.json"),
                    }
                ],
            }
            collection_path = output / (role + "_COLLECTION.json")
            write_json(collection_path, collection)
            rows = collect(
                collection_path,
                sha(collection_path),
                registry_path=registry_path,
                registry_sha256=registry_pin,
                source_sha256=source_sha256,
                role=role,
                qualification=True,
            )
            if len(rows) != result["returned_requests"]:
                raise ValueError("Actual episode collection lost requests")
        phase = "actual_gradient_replay_and_three_backward_qualification"
        gradients = diagnose(
            registry_path,
            registry_pin,
            source_manifest,
            source_sha256,
            output / "GRADIENT",
            qualification=True,
        )
        report["gradient_returned"] = sum(
            row.get("returned_requests") or 0 for row in gradients["runs"]
        )
        if (
            gradients["status"] != "complete_assigned_shard"
            or len(gradients["runs"]) != 4
            or any(
                row.get("model_unchanged") is not True
                or row.get("history_unchanged") is not True
                or row.get("complete_batches") != 1
                or row.get("returned_requests") != 5
                or row.get("optimizer_updates") != 0
                for row in gradients["runs"]
            )
        ):
            raise ValueError(
                "Actual gradient diagnostic qualification did not complete"
            )
        phase = "actual_gradient_artifact_and_raw_core_gram_collection"
        collection = {
            "schema": "hepta.sampled-service-gradient-shard-collection.v3",
            "shards": [
                {
                    "root": str((output / "GRADIENT").resolve()),
                    "results_sha256": sha(output / "GRADIENT/RESULTS.json"),
                }
            ],
        }
        collection_path = output / "GRADIENT_COLLECTION.json"
        write_json(collection_path, collection)
        checked = collect_gradients(
            collection_path,
            sha(collection_path),
            registry_path,
            registry_pin,
            source_manifest,
            source_sha256,
            output / "GRADIENT_COLLECTED",
            qualification=True,
        )
        if (
            checked["actual_requests"] != 20
            or checked["snapshots"] != 4
            or checked["complete_formal_population"] is not False
            or any(
                row["core_gram_reconstructed_from_raw_tensors"] is not True
                for row in checked["models"].values()
            )
        ):
            raise ValueError(
                "Gradient collector did not validate every actual qualification artifact"
            )
        report["gradient_raw_core_gram_verified"] = True
        phase = "final_population_and_source_validation"
        verify_source(source_manifest, source_sha256)
        if (
            report["selection_returned"]
            != declaration()["qualification_selection_requests"]
            or report["dev_returned"] != declaration()["qualification_dev_requests"]
            or report["gradient_returned"] != 20
        ):
            raise ValueError("Evaluation qualification denominator differs")
        report.update(
            status="qualified",
            all_science_checks_passed=True,
            execution_results={
                role: sha(output / role / "RESULTS.json")
                for role in ("SELECTION", "DEV", "GRADIENT")
            },
        )
    except Exception as exc:
        report["failure"] = {
            "phase": phase,
            "exception": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(),
        }
        write_json(output / "FAILURE.json", report["failure"])
    report["whole_process_wall_seconds"] = time.perf_counter() - started
    report["whole_process_cpu_seconds"] = cpu() - started_cpu
    write_json(output / "RESULTS.json", report)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint-manifest", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run(
        args.checkpoint_manifest, args.source_manifest, args.source_sha256, args.output
    )
    print(json.dumps(result, sort_keys=True), flush=True)
    if result["status"] != "qualified":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
