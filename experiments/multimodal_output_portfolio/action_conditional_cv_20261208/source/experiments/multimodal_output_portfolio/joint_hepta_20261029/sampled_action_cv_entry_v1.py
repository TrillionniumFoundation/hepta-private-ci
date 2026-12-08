"""Pinned entry for qualification, paired training, full export and fresh TEST."""

import argparse
import json
from pathlib import Path
import sys
import traceback

from .sampled_action_cv_analysis_v1 import analyze_test, select_static
from .sampled_action_cv_contract_v1 import (
    configure_and_validate_runtime,
    runtime_identity,
    sha,
    verify_source,
)
from .sampled_action_cv_evaluation_v1 import collect, run as evaluate
from .sampled_action_cv_plan_v1 import identity, protocol
from .sampled_action_cv_qualification_v1 import qualify
from .sampled_action_cv_registry_v1 import (
    COLLECTION_SCHEMA,
    build_registry,
    read_registry,
)
from .sampled_action_cv_worker_v1 import run_training, validate_training_qualification
from .sampled_training_checkpoint_v3 import write_json


def make_collection(
    roots,
    output,
    *,
    role,
    source_sha256,
    qualification_sha256,
    registry_sha256=None,
    selection_sha256=None,
):
    if role not in {"TRAIN", "SELECTION", "TEST"}:
        raise ValueError("Unknown complete collection role")
    resolved = [str(Path(root).resolve()) for root in roots]
    if not resolved or len(set(resolved)) != len(resolved):
        raise ValueError("Unique complete declared shard roots are required")
    value = {
        "schema": COLLECTION_SCHEMA
        if role == "TRAIN"
        else "hepta.complete-action-cv-evaluation-collection.v1",
        "source_sha256": source_sha256,
        "qualification_sha256": qualification_sha256,
        "role": role,
        "qualification": False,
        "registry_sha256": registry_sha256,
        "selection_sha256": selection_sha256,
        "shards": [
            {"root": root, "results_sha256": sha(Path(root) / "RESULTS.json")}
            for root in resolved
        ],
        "science_repeated": False,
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
):
    source = verify_source(source_manifest, source_sha256)
    registry = read_registry(registry_path, registry_sha256, source_sha256)
    rows = collect(
        collection_path,
        collection_sha256,
        registry_path=registry_path,
        registry_sha256=registry_sha256,
        source_sha256=source_sha256,
        role=role,
        selection_path=selection_path,
        selection_sha256=selection_sha256,
    )
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "COLLECTED_ROWS.json", rows)
    pins = {
        "source_sha256": source_sha256,
        "registry_sha256": registry_sha256,
        "rows_sha256": sha(output / "COLLECTED_ROWS.json"),
    }
    if role == "SELECTION":
        result = select_static(rows, registry["models"], **pins)
        result_path = output / "SELECTION.json"
    elif role == "TEST":
        if (
            selection_path is None
            or selection_sha256 is None
            or sha(selection_path) != selection_sha256
        ):
            raise ValueError("The exact complete frozen SELECTION is required")
        selection = json.loads(Path(selection_path).read_bytes())
        result = analyze_test(rows, registry["models"], selection, **pins)
        result_path = output / "TEST.json"
    else:
        raise ValueError("Only fresh SELECTION and TEST can be analyzed")
    write_json(result_path, result)
    receipt = {
        "schema": "hepta.action-cv-complete-evaluation-analysis.v1",
        "status": "complete",
        "role": role,
        "source": source,
        "source_sha256": source_sha256,
        "registry_sha256": registry_sha256,
        "collection_sha256": collection_sha256,
        "protocol_sha256": identity(protocol()),
        "selection_sha256": selection_sha256,
        "runtime": runtime_identity(),
        "rows_sha256": pins["rows_sha256"],
        "result_file": result_path.name,
        "result_sha256": sha(result_path),
        "actual_rows": len(rows),
        "failed_requests_retained": sum(row["failure"] is not None for row in rows),
        "complete_population": True,
        "dropped_failures": 0,
        "actual_media_core_and_ledger_verified": True,
        "new_scientific_requests": 0,
        "optimizer_updates": 0,
        "archive_member_retention_verified": "separate dispatcher receipt",
    }
    write_json(output / "RESULTS.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "operation",
        choices=("qualify", "train", "registry", "evaluate", "analyze", "collection"),
    )
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--numeric-qualification", required=True)
    parser.add_argument("--numeric-qualification-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--historical-registry")
    parser.add_argument("--checkpoint-manifest")
    parser.add_argument("--qualification")
    parser.add_argument("--qualification-sha256")
    parser.add_argument("--run-id", action="append", default=[])
    parser.add_argument("--registry")
    parser.add_argument("--registry-sha256")
    parser.add_argument("--selection")
    parser.add_argument("--selection-sha256")
    parser.add_argument("--collection")
    parser.add_argument("--collection-sha256")
    parser.add_argument("--role", choices=("TRAIN", "SELECTION", "TEST"))
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int)
    parser.add_argument("--shard-root", action="append", default=[])
    args = parser.parse_args()
    if not sys.dont_write_bytecode:
        raise ValueError(
            "Use python -B so the sealed source population cannot acquire pycache"
        )
    try:
        configure_and_validate_runtime(
            args.numeric_qualification, args.numeric_qualification_sha256
        )
        verify_source(args.source_manifest, args.source_sha256)
        if args.operation != "qualify":
            qualified = validate_training_qualification(
                args.qualification, args.qualification_sha256, args.source_sha256
            )
            if (
                qualified["numeric_qualification"]["receipt_sha256"]
                != args.numeric_qualification_sha256
            ):
                raise ValueError(
                    "The numerical qualification differs from the frozen 64-request qualification"
                )
        if args.operation == "qualify":
            result = qualify(
                args.historical_registry,
                args.checkpoint_manifest,
                args.numeric_qualification,
                args.numeric_qualification_sha256,
                args.source_manifest,
                args.source_sha256,
                args.output,
            )
            successful = result["status"] == "qualified"
        elif args.operation == "train":
            result = run_training(
                args.historical_registry,
                args.checkpoint_manifest,
                args.source_manifest,
                args.source_sha256,
                args.output,
                assigned_runs=args.run_id,
                qualification_path=args.qualification,
                qualification_sha256=args.qualification_sha256,
            )
            successful = result["status"] == "complete_assigned_runs"
        elif args.operation == "registry":
            result = build_registry(
                args.collection,
                args.collection_sha256,
                args.historical_registry,
                args.source_manifest,
                args.source_sha256,
                args.qualification,
                args.qualification_sha256,
                args.output,
            )
            successful = result["status"] == "complete"
        elif args.operation == "evaluate":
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
            successful = result["status"] == "complete_assigned_shard"
        elif args.operation == "analyze":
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
            successful = result["status"] == "complete"
        else:
            pin = make_collection(
                args.shard_root,
                args.output,
                role=args.role,
                source_sha256=args.source_sha256,
                qualification_sha256=args.qualification_sha256,
                registry_sha256=args.registry_sha256,
                selection_sha256=args.selection_sha256,
            )
            result, successful = (
                {
                    "status": "declared_collection",
                    "sha256": pin,
                    "complete_population_verified": False,
                },
                True,
            )
        print(
            json.dumps(
                {
                    "operation": args.operation,
                    "status": result["status"],
                    "output": args.output,
                    "source_sha256": args.source_sha256,
                }
            ),
            flush=True,
        )
    except Exception as exception:
        destination = Path(args.output)
        if args.operation == "collection":
            destination = destination.with_name(destination.name + ".failure")
        destination.mkdir(parents=True, exist_ok=True)
        failure = {
            "operation": args.operation,
            "exception": type(exception).__name__,
            "message": str(exception),
            "traceback": traceback.format_exc(),
            "source_sha256": args.source_sha256,
            "scientific_success": False,
            "retry_or_replacement_authorized": False,
        }
        write_json(destination / "ENTRY_FAILURE.json", failure)
        print(
            json.dumps(
                {
                    "status": "failed",
                    "operation": args.operation,
                    "exception": type(exception).__name__,
                }
            ),
            flush=True,
        )
        successful = False
    raise SystemExit(0 if successful else 1)


if __name__ == "__main__":
    main()
