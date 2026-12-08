"""Actual post-codec SELECTION/DEV collection for frozen training endpoints."""

import argparse
import json
import math
from pathlib import Path
import time
import traceback

import torch

from .budget_v3 import UNIT
from .mechanism_data import batch
from .model import tensor_digest
from .sampled_branch_worker_v3 import _verify_actual_record, verify_source
from .sampled_execution_contract_v3 import RestorationObserver
from .sampled_runtime_v3 import execute_sampled
from .sampled_random_streams_v3 import stream_seeds
from .runtime import TARIFF
from .sample_training_analysis import _selection_binding, validate_registry
from .sampled_training_checkpoint_v3 import save_torch, write_json
from .sampled_training_evaluation_plan_v3 import declaration, evaluation_cases
from .sampled_training_plan_v3 import HORIZON, identity, protocol, static_library
from .sampled_training_registry_v3 import load_model, pinned_json, read_registry, sha
from .sampled_training_worker_v3 import append_record, cpu, runtime_identity


SCHEMA = "hepta.sampled-service-training-evaluation-worker.v3"


def selection_choices(path, pin, *, source_sha256, registry_sha256, models):
    receipt = pinned_json(path, pin)
    _selection_binding(
        receipt,
        validate_registry(models, protocol()),
        models,
        protocol(),
        source_sha256,
        identity(protocol()),
        registry_sha256,
    )
    return receipt["selected_candidate_indices"]


def require_qualification(path, pin, source_sha256):
    receipt = pinned_json(path, pin)
    if (
        receipt.get("schema")
        != "hepta.sampled-service-training-evaluation-qualification.v3"
        or receipt.get("status") != "qualified"
        or receipt.get("source_sha256") != source_sha256
        or receipt.get("protocol_sha256") != identity(protocol())
        or receipt.get("evaluation_declaration_sha256") != identity(declaration())
        or receipt.get("runtime") != runtime_identity()
        or receipt.get("selection_returned")
        != declaration()["qualification_selection_requests"]
        or receipt.get("dev_returned") != declaration()["qualification_dev_requests"]
        or receipt.get("gradient_returned") != 20
        or receipt.get("all_model_packets_roundtrip_equal") is not True
        or receipt.get("gradient_raw_core_gram_verified") is not True
        or receipt.get("all_science_checks_passed") is not True
    ):
        raise ValueError(
            "Complete same-source/runtime evaluation qualification is required"
        )
    return receipt


def _row(case, record, episode_dir, model_pin):
    _verify_actual_record(episode_dir, record)
    if record["failure"] is None and set(record["artifact_sha256"]) != {
        "image",
        "audio",
        "video",
        "text",
    }:
        raise ValueError(
            "A successful evaluation episode did not retain all four actual media"
        )
    if (
        record["source_id"] != case["source_id"]
        or record["parameter_snapshot_sha256"] != model_pin
        or record["seeds"] != stream_seeds(case["seed"])
        or record["observer_snapshot"]["namespace"] != case["namespace"]
        or record["strategy"]
        != ("fixed" if case["policy"] == "train_selected_fixed" else case["policy"])
        or record["profile"]["resource_observation"] != "logical_zero"
        or record["profile"]["horizon"] != HORIZON
        or record["emission_law"] != "stochastic"
        or record["declared_qualification_fault"] is not None
        or record["budget"]["initial_service_credits"] != case["budget"]
        or record["budget"]["phase"] != "delivered"
        or record["service_cost"] != record["budget"]["spent_service_credits"] * UNIT
        or record["service_only_return"]
        != record["observed_utility"] - record["service_cost"]
        or not all(
            record[key]
            for key in (
                "parameter_snapshot_unchanged",
                "auxiliary_snapshot_unchanged",
                "source_snapshot_unchanged",
                "model_execution_snapshot_unchanged",
                "observer_snapshot_unchanged",
            )
        )
    ):
        raise ValueError(
            "Actual evaluation episode changed its frozen identity or settlement"
        )
    values = [
        record[key]
        for key in ("observed_utility", "service_only_return", "net_with_audit_close")
    ]
    if (
        any(not math.isfinite(value) for value in values)
        or not -1.0 <= values[0] <= 1.0
    ):
        raise ValueError("Evaluation return is outside its declared finite domain")
    if (
        record["audit_close_cpu_seconds"] < 0
        or record["audit_close_wall_seconds"] < 0
        or record["net_with_audit_close"]
        != record["net_return"]
        - TARIFF["cpu_second"] * record["audit_close_cpu_seconds"]
        - TARIFF["wall_second"] * record["audit_close_wall_seconds"]
    ):
        raise ValueError("Actual audit-close physical settlement differs")
    actions = [row["selected_action"] for row in record["actions"]]
    expected = None
    if case["policy"] in {"fixed", "train_selected_fixed"}:
        expected = static_library()[case["candidate_index"]]["schedule"] + ["stop"]
        if (
            static_library()[case["candidate_index"]]["required_credits"]
            > case["budget"]
        ):
            raise ValueError(
                "An infeasible fixed candidate entered the predeclared population"
            )
    elif case["policy"] == "stop0":
        expected = ["stop"]
    if record["failure"] is None and expected is not None and actions != expected:
        raise ValueError("A fixed comparator silently changed its registered schedule")
    return {
        "case": case,
        "case_id": identity(case),
        "failure": record["failure"],
        "episode": str(episode_dir),
        "trajectory_sha256": sha(episode_dir / "TRAJECTORY.json"),
        "audit_close_sha256": sha(episode_dir / "AUDIT_CLOSE.json"),
        "observed_utility": record["observed_utility"],
        "service_only_return": record["service_only_return"],
        "net_with_audit_close": record["net_with_audit_close"],
        "actions": actions,
        "model_sha256": model_pin,
        "content_transitions": len(record["core_trace_files"]),
    }


def run(
    registry_path,
    registry_sha256,
    source_manifest,
    source_sha256,
    output,
    *,
    role,
    start=0,
    stop=None,
    selection_path=None,
    selection_sha256=None,
    qualification=False,
    qualification_path=None,
    qualification_sha256=None,
):
    started, started_cpu = time.perf_counter(), cpu()
    torch.set_num_threads(1)
    source = verify_source(source_manifest, source_sha256)
    registry = read_registry(
        registry_path, registry_sha256, qualification=qualification
    )
    if not qualification:
        if qualification_path is None or qualification_sha256 is None:
            raise ValueError("Formal evaluation requires its worker qualification")
        require_qualification(qualification_path, qualification_sha256, source_sha256)
    choices = None
    if role == "DEV" and not qualification:
        if selection_path is None or selection_sha256 is None:
            raise ValueError("DEV cannot access an unfrozen selected comparator")
        choices = selection_choices(
            selection_path,
            selection_sha256,
            source_sha256=source_sha256,
            registry_sha256=registry_sha256,
            models=registry["models"],
        )
    elif selection_path is not None or selection_sha256 is not None:
        raise ValueError(
            "Selection data cannot depend on a later or unrelated selection receipt"
        )
    complete = evaluation_cases(role, selection=choices, qualification=qualification)
    stop = len(complete) if stop is None else stop
    if (
        type(start) is not int
        or type(stop) is not int
        or not 0 <= start < stop <= len(complete)
    ):
        raise ValueError(
            "Preassign a nonempty contiguous interval of the exact case population"
        )
    cases = complete[start:stop]
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    binding = {
        "schema": SCHEMA,
        "source_sha256": source_sha256,
        "protocol_sha256": identity(protocol()),
        "evaluation_declaration_sha256": identity(declaration()),
        "registry_sha256": registry_sha256,
        "role": role,
        "qualification": qualification,
        "runtime": runtime_identity(),
        "selection_sha256": selection_sha256,
        "qualification_sha256": qualification_sha256,
    }
    plan = {
        "binding": binding,
        "source": source,
        "start": start,
        "stop": stop,
        "total_cases": len(complete),
        "complete_cases_sha256": identity(complete),
        "assigned_cases": cases,
        "assigned_cases_sha256": identity(cases),
        "success_filter_used": False,
        "replacement_permitted": False,
    }
    write_json(output / "PLAN.json", plan)
    (output / "episodes").mkdir()
    (output / "inputs").mkdir()
    models, data, rows, attempted, returned = {}, {}, [], [], []
    entries = {entry["model_id"]: entry for entry in registry["models"]}
    failure, phase = None, "setup"
    try:
        with (output / "ATTEMPTS.jsonl").open("x") as attempts:
            for offset, case in enumerate(cases, start=start):
                phase = "request_preflight"
                case_id = identity(case)
                episode_dir = output / "episodes" / f"episode-{offset:06d}"
                append_record(
                    attempts,
                    {
                        "event": "request_started",
                        "case": case,
                        "case_id": case_id,
                        "episode": str(episode_dir),
                    },
                )
                attempted.append(case_id)
                name = case["model_id"]
                if name not in models:
                    models[name] = load_model(registry_path, entries[name])[0]
                model = models[name]
                key = (case["namespace"], case["source_id"])
                if key not in data:
                    public, target = batch([case["source_id"]], case["namespace"])
                    public = {
                        name: value if name == "tokens" else value.double()
                        for name, value in public.items()
                    }
                    data[key] = (public, target)
                    input_path = (
                        output / "inputs" / f"source-{case['source_id']:03d}.pt"
                    )
                    pin = save_torch(
                        input_path,
                        {
                            "namespace": case["namespace"],
                            "source_id": case["source_id"],
                            "public": public,
                            "target": target,
                        },
                    )
                    write_json(
                        input_path.with_suffix(".json"),
                        {
                            "sha256": pin,
                            "public_sha256": tensor_digest(public),
                            "target_sha256": tensor_digest(target),
                        },
                    )
                public, target = data[key]
                observer = RestorationObserver(
                    target, namespace=case["namespace"], source_id=case["source_id"]
                )
                kwargs = {}
                strategy = case["policy"]
                if strategy in {"fixed", "train_selected_fixed"}:
                    strategy = "fixed"
                    kwargs["fixed_actions"] = tuple(
                        static_library()[case["candidate_index"]]["schedule"]
                    ) + ("stop",)
                phase = "actual_execution"
                with torch.no_grad():
                    episode = execute_sampled(
                        model,
                        public,
                        observer,
                        episode_dir,
                        seed=case["seed"],
                        source_id=case["source_id"],
                        initial_credits=case["budget"],
                        horizon=HORIZON,
                        strategy=strategy,
                        resource_observation="logical_zero",
                        **kwargs,
                    )
                returned.append(case_id)
                phase = "returned_record_validation"
                row = _row(
                    case, episode.record, episode_dir, entries[name]["model_sha256"]
                )
                rows.append(row)
                append_record(attempts, {"event": "request_returned", **row})
                if len(rows) % 100 == 0:
                    print(
                        json.dumps(
                            {
                                "event": "evaluation_progress",
                                "role": role,
                                "returned": len(rows),
                                "assigned": len(cases),
                            }
                        ),
                        flush=True,
                    )
        phase = "final_source_check"
        verify_source(source_manifest, source_sha256)
    except Exception as exc:
        failure = {
            "phase": phase,
            "exception": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(),
            "not_attempted_case_ids": [
                identity(case) for case in cases if identity(case) not in attempted
            ],
            "attempted_not_returned_case_ids": [
                value for value in attempted if value not in returned
            ],
            "returned_without_sealed_row_case_ids": [
                value
                for value in returned
                if value not in {row["case_id"] for row in rows}
            ],
        }
        write_json(output / "FAILURE.json", failure)
    write_json(output / "ROWS.json", rows)
    result = {
        "binding": binding,
        "status": "complete_assigned_shard"
        if failure is None and len(rows) == len(cases)
        else "failed_with_retained_population",
        "start": start,
        "stop": stop,
        "total_cases": len(complete),
        "planned_requests": len(cases),
        "attempted_requests": len(attempted),
        "returned_requests": len(returned),
        "sealed_rows": len(rows),
        "returned_episode_failures": sum(row["failure"] is not None for row in rows),
        "rows_sha256": sha(output / "ROWS.json"),
        "plan_sha256": sha(output / "PLAN.json"),
        "whole_process_wall_seconds": time.perf_counter() - started,
        "whole_process_cpu_seconds": cpu() - started_cpu,
        "failure": failure,
        "success_filter_used": False,
        "semantic_qualification": False,
        "complete_formal_role_population": not qualification
        and failure is None
        and start == 0
        and stop == len(complete),
    }
    write_json(output / "RESULTS.json", result)
    return result


def collect(
    shard_collection,
    collection_sha256,
    *,
    registry_path,
    registry_sha256,
    source_sha256,
    role,
    selection_path=None,
    selection_sha256=None,
    qualification=False,
):
    """Validate exact coverage and retained trajectory pins before analysis."""
    collection = pinned_json(shard_collection, collection_sha256)
    registry = read_registry(
        registry_path,
        registry_sha256,
        qualification=qualification,
        require_execution_runtime=False,
    )
    choices = (
        None
        if role != "DEV" or qualification
        else selection_choices(
            selection_path,
            selection_sha256,
            source_sha256=source_sha256,
            registry_sha256=registry_sha256,
            models=registry["models"],
        )
    )
    expected = evaluation_cases(role, selection=choices, qualification=qualification)
    entries = {entry["model_id"]: entry for entry in registry["models"]}
    rows, next_index = [], 0
    for descriptor in collection["shards"]:
        root = Path(descriptor["root"]).resolve()
        report = pinned_json(root / "RESULTS.json", descriptor["results_sha256"])
        plan = pinned_json(root / "PLAN.json", report["plan_sha256"])
        local = pinned_json(root / "ROWS.json", report["rows_sha256"])
        binding = report["binding"]
        if (
            report["status"] != "complete_assigned_shard"
            or binding != plan["binding"]
            or binding["source_sha256"] != source_sha256
            or binding["registry_sha256"] != registry_sha256
            or binding["protocol_sha256"] != identity(protocol())
            or binding["evaluation_declaration_sha256"] != identity(declaration())
            or binding["runtime"] != registry["runtime"]
            or binding["role"] != role
            or binding["qualification"] is not qualification
            or binding["selection_sha256"] != selection_sha256
            or report["start"] != next_index
            or report["stop"] != next_index + len(local)
            or plan["start"] != next_index
            or plan["stop"] != report["stop"]
            or report["total_cases"] != len(expected)
            or plan["complete_cases_sha256"] != identity(expected)
            or any(
                report[key] != len(local)
                for key in (
                    "planned_requests",
                    "attempted_requests",
                    "returned_requests",
                    "sealed_rows",
                )
            )
            or plan["assigned_cases"] != expected[next_index : report["stop"]]
        ):
            raise ValueError(
                "Evaluation shards are incomplete, reordered, replaced or differently bound"
            )
        for row, case in zip(local, expected[next_index : report["stop"]], strict=True):
            if row["case"] != case or row["case_id"] != identity(case):
                raise ValueError("A returned row is outside its exact scheduled case")
            # Paths in archived row records may name the original execution
            # host. Locate immutable artifacts by their assigned ordinal.
            episode_dir = root / "episodes" / f"episode-{next_index:06d}"
            record = pinned_json(
                episode_dir / "TRAJECTORY.json", row["trajectory_sha256"]
            )
            close = pinned_json(
                episode_dir / "AUDIT_CLOSE.json", row["audit_close_sha256"]
            )
            if close["trajectory_sha256"] != row["trajectory_sha256"]:
                raise ValueError(
                    "The actual audit close no longer binds its trajectory"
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
            checked = _row(
                case, record, episode_dir, entries[case["model_id"]]["model_sha256"]
            )
            if any(
                row[key] != value for key, value in checked.items() if key != "episode"
            ):
                raise ValueError(
                    "Reported result differs from the retained actual episode"
                )
            rows.append(row)
            next_index += 1
    if next_index != len(expected):
        raise ValueError(
            "Missing evaluation cases; no success-only analysis is permitted"
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", required=True)
    parser.add_argument("--registry-sha256", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--role", choices=("SELECTION", "DEV"), required=True)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int)
    parser.add_argument("--selection")
    parser.add_argument("--selection-sha256")
    parser.add_argument("--qualification-mode", action="store_true")
    parser.add_argument("--qualification")
    parser.add_argument("--qualification-sha256")
    args = parser.parse_args()
    result = run(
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
        qualification=args.qualification_mode,
        qualification_path=args.qualification,
        qualification_sha256=args.qualification_sha256,
    )
    print(json.dumps(result, sort_keys=True), flush=True)
    if result["status"] != "complete_assigned_shard":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
