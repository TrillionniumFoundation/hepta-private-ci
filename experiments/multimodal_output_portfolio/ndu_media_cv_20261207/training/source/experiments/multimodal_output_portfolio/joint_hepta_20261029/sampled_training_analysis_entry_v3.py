"""Read-only complete-population collection and analysis with explicit pins."""

import argparse
import json
from pathlib import Path
import time

from .sample_training_analysis import analyze_development, select_static
from .sampled_branch_worker_v3 import verify_source
from .sampled_training_checkpoint_v3 import write_json
from .sampled_training_evaluation_plan_v3 import BOOTSTRAP_SEED, declaration
from .sampled_training_evaluation_v3 import collect
from .sampled_training_plan_v3 import identity, protocol
from .sampled_training_registry_v3 import pinned_json, read_registry, sha
from .sampled_training_worker_v3 import cpu, runtime_identity


def run(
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
    started, started_cpu = time.perf_counter(), cpu()
    source = verify_source(source_manifest, source_sha256)
    registry = read_registry(
        registry_path, registry_sha256, require_execution_runtime=False
    )
    if role not in {"SELECTION", "DEV"}:
        raise ValueError("Only the frozen SELECTION and DEV analyses are registered")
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
        "protocol_sha256": identity(protocol()),
        "registry_sha256": registry_sha256,
        "rows_sha256": sha(output / "COLLECTED_ROWS.json"),
    }
    if role == "SELECTION":
        if selection_path is not None or selection_sha256 is not None:
            raise ValueError(
                "A SELECTION analysis cannot depend on a later selection result"
            )
        result = select_static(rows, registry["models"], protocol(), **pins)
        result_file = "SELECTION.json"
    else:
        selection = pinned_json(selection_path, selection_sha256)
        result = analyze_development(
            rows,
            registry["models"],
            protocol(),
            selection,
            bootstrap_seed=BOOTSTRAP_SEED,
            **pins,
        )
        result_file = "DEVELOPMENT.json"
    write_json(output / result_file, result)
    receipt = {
        "schema": "hepta.sampled-service-training-analysis-execution.v3",
        "role": role,
        "source": source,
        "evaluation_declaration_sha256": identity(declaration()),
        "collection_sha256": collection_sha256,
        "registry_sha256": registry_sha256,
        "selection_sha256": selection_sha256,
        "rows_sha256": pins["rows_sha256"],
        "result_file": result_file,
        "result_sha256": sha(output / result_file),
        "actual_rows": len(rows),
        "complete_population": True,
        "execution_runtime": registry["runtime"],
        "read_only_analysis_runtime": runtime_identity(),
        "whole_process_wall_seconds": time.perf_counter() - started,
        "whole_process_cpu_seconds": cpu() - started_cpu,
        "observed_failure_rows_dropped": 0,
        "model_or_controller_executed_during_analysis": False,
        "result_is_nominal_development_analysis": role == "DEV",
        "auto_promotion": False,
    }
    write_json(output / "RESULTS.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--collection", required=True)
    parser.add_argument("--collection-sha256", required=True)
    parser.add_argument("--registry", required=True)
    parser.add_argument("--registry-sha256", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--role", choices=("SELECTION", "DEV"), required=True)
    parser.add_argument("--selection")
    parser.add_argument("--selection-sha256")
    args = parser.parse_args()
    result = run(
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
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
