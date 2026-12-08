"""Collect all frozen-snapshot diagnostics, including actual media and gradients.

Core Gram matrices are independently reconstructed from saved raw tensors. For
the other parameter groups, the source-bound complete Gram receipts are retained;
the raw full vectors are not claimed to have been exported.
"""

import argparse
import json
from pathlib import Path
import time

import torch

from .sampled_branch_worker_v3 import verify_source
from .sampled_training_checkpoint_v3 import write_json
from .sampled_training_evaluation_plan_v3 import declaration
from .sampled_training_evaluation_v3 import _row
from .sampled_training_gradient_v3 import ESTIMATORS, GROUPS, _baseline, _cases
from .sampled_training_plan_v3 import identity, protocol
from .sampled_training_registry_v3 import pinned_json, read_registry, sha
from .sampled_training_worker_v3 import cpu, runtime_identity


def collect(
    collection_path,
    collection_sha256,
    registry_path,
    registry_sha256,
    source_manifest,
    source_sha256,
    output,
    *,
    qualification=False,
):
    started, started_cpu = time.perf_counter(), cpu()
    torch.set_num_threads(1)
    verify_source(source_manifest, source_sha256)
    registry = read_registry(
        registry_path,
        registry_sha256,
        qualification=qualification,
        require_execution_runtime=False,
    )
    batch_count = 1 if qualification else 16
    requests_each = batch_count * 5
    collection = pinned_json(collection_path, collection_sha256)
    allowed = [entry["model_id"] for entry in registry["models"]]
    entries = {entry["model_id"]: entry for entry in registry["models"]}
    snapshots, observed, returned = {}, [], 0
    for descriptor in collection["shards"]:
        root = Path(descriptor["root"]).resolve()
        report = pinned_json(root / "RESULTS.json", descriptor["results_sha256"])
        plan = json.loads((root / "PLAN.json").read_text())
        binding = report["binding"]
        if (
            report["status"] != "complete_assigned_shard"
            or binding != plan["binding"]
            or binding["source_sha256"] != source_sha256
            or binding["protocol_sha256"] != identity(protocol())
            or binding["evaluation_declaration_sha256"] != identity(declaration())
            or binding["registry_sha256"] != registry_sha256
            or binding["runtime"] != registry["runtime"]
            or binding["qualification"] is not qualification
            or report["assigned_model_ids"] != plan["assigned_model_ids"]
            or report["assigned_model_ids"]
            != [row["model_id"] for row in report["runs"]]
        ):
            raise ValueError(
                "A gradient shard is incomplete or has another source/model/execution binding"
            )
        for summary in report["runs"]:
            model_id = summary["model_id"]
            if model_id not in entries or model_id in snapshots:
                raise ValueError(
                    "An unknown or duplicate gradient snapshot entered collection"
                )
            entry = entries[model_id]
            directory = root / model_id
            result = json.loads((directory / "RESULTS.json").read_text())
            model_plan = json.loads((directory / "PLAN.json").read_text())
            expected_cases = [
                _cases(model_id, index, qualification) for index in range(batch_count)
            ]
            baseline = _baseline(entry["history"]).receipt()
            if (
                result != summary
                or result["status"] != "complete"
                or result["qualification"] is not qualification
                or any(
                    result[key] != requests_each
                    for key in (
                        "planned_requests",
                        "attempted_requests",
                        "returned_requests",
                        "sealed_rows",
                    )
                )
                or result["planned_batches"] != batch_count
                or result["complete_batches"] != batch_count
                or result["model_unchanged"] is not True
                or result["history_unchanged"] is not True
                or result["baseline"] != baseline
                or result["optimizer_updates"] != 0
                or result["gradient_clipping"] is not False
                or result["sample_dispersion_defined"] is not (batch_count > 1)
                or model_plan["model"] != entry
                or model_plan["cases"] != expected_cases
                or model_plan["baseline"] != baseline
                or len(result["batches"]) != batch_count
            ):
                raise ValueError(
                    "Gradient snapshot lost its complete frozen batch population"
                )
            packet_path = Path(registry_path).resolve().parent / entry["packet"]
            if sha(packet_path) != entry["packet_sha256"]:
                raise ValueError("Gradient model packet changed during collection")
            packet = torch.load(packet_path, weights_only=True, map_location="cpu")
            core_names = model_plan["parameter_groups"]["core"]
            if not core_names or any(
                not name.startswith("core.") or name not in packet["model"]
                for name in core_names
            ):
                raise ValueError("Raw core gradient coordinate inventory differs")
            raw_vectors = {estimator: [] for estimator in ESTIMATORS}
            batch_receipts = []
            for index, (batch_summary, cases) in enumerate(
                zip(result["batches"], expected_cases, strict=True)
            ):
                destination = directory / f"batch-{index:03d}"
                rows = json.loads((destination / "ROWS.json").read_text())
                receipt = json.loads((destination / "GRADIENTS.json").read_text())
                if (
                    batch_summary["batch"] != index
                    or batch_summary["status"] != "complete"
                    or batch_summary["returned"] != 5
                    or batch_summary["receipt"] != receipt
                    or json.loads((destination / "BASELINE.json").read_text())
                    != baseline
                    or json.loads((destination / "CASES.json").read_text()) != cases
                    or len(rows) != 5
                    or receipt["backward_count"] != 3
                    or receipt["gradient_clipping"] is not False
                    or receipt["optimizer_step"] is not False
                ):
                    raise ValueError(
                        "A complete gradient batch or its fixed baseline changed"
                    )
                for row, case in zip(rows, cases, strict=True):
                    if (
                        row["case"] != case
                        or row["case_id"] != identity(case)
                        or row["failure"] is not None
                    ):
                        raise ValueError(
                            "A gradient row is missing, replaced or failure-filtered"
                        )
                    episode_dir = destination / f"episode-{case['position']:02d}"
                    record = pinned_json(
                        episode_dir / "TRAJECTORY.json", row["trajectory_sha256"]
                    )
                    close = pinned_json(
                        episode_dir / "AUDIT_CLOSE.json", row["audit_close_sha256"]
                    )
                    record.update(
                        {
                            key: close[key]
                            for key in (
                                "audit_close_cpu_seconds",
                                "audit_close_wall_seconds",
                                "net_with_audit_close",
                            )
                        }
                    )
                    audit_case = {
                        "source_id": case["source_id"],
                        "seed": case["seed"],
                        "namespace": case["namespace"],
                        "budget": case["budget"],
                        "policy": "dynamic",
                        "candidate_index": None,
                    }
                    checked = _row(
                        audit_case, record, episode_dir, entry["model_sha256"]
                    )
                    if (
                        record["learning_baseline_receipt"] != baseline
                        or checked["service_only_return"] != row["service_only_return"]
                        or checked["net_with_audit_close"]
                        != row["net_with_audit_close"]
                    ):
                        raise ValueError(
                            "Actual gradient episode or baseline differs from its retained row"
                        )
                    returned += 1
                raw_path = destination / "RAW_CORE_GRADIENTS.pt"
                if sha(raw_path) != receipt["raw_core_gradients_sha256"]:
                    raise ValueError("Raw core gradient tensors changed")
                raw = torch.load(raw_path, weights_only=True, map_location="cpu")
                if set(raw) != set(ESTIMATORS) or any(
                    set(raw[key]) != set(core_names) for key in ESTIMATORS
                ):
                    raise ValueError(
                        "Raw estimator or core parameter inventory differs"
                    )
                for estimator in ESTIMATORS:
                    values = []
                    for name in core_names:
                        value = raw[estimator][name]
                        template = packet["model"][name]
                        if value is None:
                            if name not in receipt["unused_parameter_names"][estimator]:
                                raise ValueError(
                                    "A missing gradient lost its explicit unused marker"
                                )
                            value = torch.zeros_like(template)
                        elif (
                            value.shape != template.shape
                            or value.dtype != template.dtype
                            or not bool(torch.isfinite(value).all())
                        ):
                            raise ValueError(
                                "A raw core gradient shape/dtype/domain differs"
                            )
                        values.append(value.reshape(-1))
                    raw_vectors[estimator].append(torch.cat(values))
                batch_receipts.append(
                    {
                        "batch": index,
                        "raw_core_gradients_sha256": receipt[
                            "raw_core_gradients_sha256"
                        ],
                        "unused_parameter_names": receipt["unused_parameter_names"],
                    }
                )
            gram = pinned_json(directory / "GRAM.json", result["gram_sha256"])
            if set(gram) != set(GROUPS):
                raise ValueError(
                    "A parameter group is missing from the complete Gram export"
                )
            expected_order = [
                f"{estimator}:{index}"
                for estimator in ESTIMATORS
                for index in range(batch_count)
            ]
            for group, values in gram.items():
                matrix = torch.tensor(
                    values["complete_three_estimator_gram"], dtype=torch.float64
                )
                if (
                    values["batch_count"] != batch_count
                    or values["gram_order"] != expected_order
                    or matrix.shape != (3 * batch_count, 3 * batch_count)
                    or not bool(torch.isfinite(matrix).all())
                    or not torch.allclose(matrix, matrix.T, rtol=1e-10, atol=1e-10)
                ):
                    raise ValueError(
                        "A complete finite symmetric cross-estimator Gram matrix is required"
                    )
            vectors = torch.stack(
                [value for estimator in ESTIMATORS for value in raw_vectors[estimator]]
            )
            independent_core = vectors @ vectors.T
            recorded_core = torch.tensor(
                gram["core"]["complete_three_estimator_gram"], dtype=torch.float64
            )
            if not torch.allclose(
                independent_core, recorded_core, rtol=1e-10, atol=1e-9
            ):
                raise ValueError(
                    "Core Gram differs from independently retained actual gradient tensors"
                )
            snapshots[model_id] = {
                "model": entry,
                "baseline": baseline,
                "gram": gram,
                "core_gram_reconstructed_from_raw_tensors": True,
                "other_group_grams": "source-bound exports; raw full vectors not retained",
                "raw_core_batches": batch_receipts,
                "whole_gradient_process_wall_seconds": result[
                    "whole_process_wall_seconds"
                ],
                "whole_gradient_process_cpu_seconds": result[
                    "whole_process_cpu_seconds"
                ],
            }
            observed.append(model_id)
    if observed != allowed or returned != len(allowed) * requests_each:
        raise ValueError(
            "Every declared snapshot and actual request is required without replacement"
        )
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    result = {
        "schema": "hepta.sampled-service-training-gradient-analysis.v3",
        "source_sha256": source_sha256,
        "protocol_sha256": identity(protocol()),
        "evaluation_declaration_sha256": identity(declaration()),
        "registry_sha256": registry_sha256,
        "collection_sha256": collection_sha256,
        "models": snapshots,
        "actual_requests": returned,
        "snapshots": len(snapshots),
        "batches_each": batch_count,
        "qualification": qualification,
        "complete_formal_population": not qualification,
        "parameter_groups": list(GROUPS),
        "complete_population": True,
        "success_filter_used": False,
        "execution_runtime": registry["runtime"],
        "read_only_analysis_runtime": runtime_identity(),
        "whole_collection_wall_seconds": time.perf_counter() - started,
        "whole_collection_cpu_seconds": cpu() - started_cpu,
        "interpretation": "finite sampled dispersion of preregistered source/noise batches conditional on each frozen weight/history snapshot",
        "iid_or_unbiased_population_variance_claimed": False,
        "L2_theorem_or_performance_claimed": False,
        "optimizer_updates": 0,
        "auto_promotion": False,
    }
    write_json(output / "GRADIENT_ANALYSIS.json", result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--collection", required=True)
    parser.add_argument("--collection-sha256", required=True)
    parser.add_argument("--registry", required=True)
    parser.add_argument("--registry-sha256", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--qualification-mode", action="store_true")
    args = parser.parse_args()
    result = collect(
        args.collection,
        args.collection_sha256,
        args.registry,
        args.registry_sha256,
        args.source_manifest,
        args.source_sha256,
        args.output,
        qualification=args.qualification_mode,
    )
    print(
        json.dumps(
            {
                "snapshots": result["snapshots"],
                "actual_requests": result["actual_requests"],
                "result_sha256": sha(Path(args.output) / "GRADIENT_ANALYSIS.json"),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
