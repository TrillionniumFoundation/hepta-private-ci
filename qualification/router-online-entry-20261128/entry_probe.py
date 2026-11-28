"""Cold-process exercise of fit_bundle append and its original blind Predictor.

The default provider is actual LocalCells. The explicitly selected scripted
provider verifies the engineering path only; it is never a neural speed result.
"""

import argparse
from contextlib import closing, contextmanager
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import patch

import numpy as np


REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY / "scripts"))

from cell_experiments import coding_sft, data
from cell_experiments.online_v4 import circuit_bundle as circuit, circuit_router
from cell_experiments.online_v4.test_circuit_bundle import training_task
from cell_experiments.online_v4.test_circuit_bundle_online import (
    ARCHIVE,
    ARCHIVE_SHA256,
    fixture_materials,
    scripted_provider,
)


def read(path):
    return data._parse(Path(path).read_bytes())


@contextmanager
def measured_provider(kind, models, materials):
    if kind == "scripted":
        with scripted_provider(models, materials) as provider:
            yield provider
        return
    if kind != "local_cells":
        raise ValueError("unsupported provider")
    original_loader = coding_sft.load_predictor

    class Counter:
        calls = []
        loads = []

        def load(self, model, materials):
            original = original_loader(model, materials)
            cell = next(key for key, value in models.items() if value == model)
            self.loads.append(cell)
            owner = self

            class Instrumented:
                tokenizer = original.tokenizer

                def predict(self, record, *, retain_encoding):
                    result = original.predict(record, retain_encoding=retain_encoding)
                    owner.calls.append(
                        {
                            "cell": cell,
                            "request": record["task"],
                            "scope": "actual_local_cells_generation",
                        }
                    )
                    return result

                def close(self):
                    original.close()

            return Instrumented()

    provider = Counter()
    with patch.object(coding_sft, "load_predictor", side_effect=provider.load):
        yield provider


def fit_child(request_path, expected_digest):
    request = read(request_path)
    if data.digest(request) != expected_digest:
        raise ValueError("independently pinned caller request changed")
    output = Path(request["output"])
    models, materials = request["models"], Path(request["materials"])
    graphs = [circuit._graph(row) for row in request["graphs"]]
    plan = circuit_router.RouterPlan(**request["plan"])
    options = dict(router_plan=plan, router_update=request["router_update"])
    if request.get("resume") is not None:
        options.update(request["resume"])
    with measured_provider(request["provider"], models, materials) as provider:
        tick, cpu = time.perf_counter(), time.process_time()
        bundle = circuit.fit_bundle(
            request["records"],
            models,
            graphs,
            circuit.Budget(**request["budget"]),
            materials,
            output,
            **options,
        )
        fit_wall, fit_cpu = time.perf_counter() - tick, time.process_time() - cpu
        fit_calls, fit_loads = len(provider.calls), len(provider.loads)
        # Read the on-disk cumulative model, not the batch/ROUTER artifact.
        retained_bundle = read(output / "BUNDLE.json")
        if data.digest(retained_bundle) != data.digest(bundle):
            raise ValueError("persisted bundle differs from returned fitted model")
        with closing(circuit.load_predictor(retained_bundle, materials)) as predictor:
            tokenizer = predictor.backend.predictors["source"].tokenizer
            predictions = []
            for record in request["probe_records"]:
                prediction = predictor.predict(record)
                circuit.check_prediction(retained_bundle, prediction, record, tokenizer)
                predictions.append(
                    {
                        "record_digest": data.digest(record),
                        "prediction": prediction,
                        "outcome": data.verify_answer(record, prediction["answer"]),
                    }
                )
        coding_sft.write_new(output / "PREDICTIONS.json", predictions)
        coding_sft.write_new(output / "CALLS.json", provider.calls)
        result = {
            "schema": "hepta.router-entry-probe-child.v1",
            "request_digest": expected_digest,
            "provider": request["provider"],
            "pid": os.getpid(),
            "ppid": os.getppid(),
            "router_update": request["router_update"],
            "bundle_digest": data.digest(bundle),
            "router_digest": bundle["router_sha256"],
            "fit_call_wall_seconds": fit_wall,
            "fit_call_cpu_seconds": fit_cpu,
            "fit_call_scope": "includes pinned state open/read/JSON decode, validation, model loads, new graph searches, solve and bundle/state serialization; excludes interpreter imports and post-fit prediction probes",
            "fit_provider_calls": fit_calls,
            "fit_model_loads": fit_loads,
            "prediction_provider_calls": len(provider.calls) - fit_calls,
            "fresh_neural_forwards": len(provider.calls)
            if request["provider"] == "local_cells"
            else 0,
            "cumulative_training_rows": len(bundle["router"]["training_task_ids"]),
            "scientific_qualification": False,
        }
        coding_sft.write_new(output / "CHILD_RESULT.json", result)


def run(output, provider):
    tick = time.perf_counter()
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    materials = output / "materials"
    models, graphs, budget = fixture_materials(materials)
    model_files_before = {
        str(path.relative_to(materials)): coding_sft.file_hash(path)
        for path in materials.rglob("*")
        if path.is_file()
    }
    records = [training_task(1101, "train"), training_task(1102, "keep")]
    plan = circuit_router.RouterPlan(circuit.execution_binding(), 8, 0.375, 0.125, 0.25)
    common = {
        "schema": "hepta.router-entry-probe-request.v1",
        "provider": provider,
        "models": models,
        "graphs": [asdict(graph) for graph in graphs],
        "budget": asdict(budget),
        "materials": str(materials),
        "plan": asdict(plan),
        "probe_records": records,
        "fixture_scope": "new authored engineering records; no archived record IDs rewritten; no user qualification",
    }
    children, resume = {}, None
    for label, selected, update in (
        ("append-1", records[:1], "append"),
        ("append-2", records[1:], "append"),
        ("batch-prefix-1", records[:1], "batch"),
        ("batch-prefix-2", records, "batch"),
    ):
        directory = output / label
        request = {
            **common,
            "records": selected,
            "router_update": update,
            "output": str(directory),
            "resume": resume if update == "append" else None,
        }
        request_path = output / "requests" / (label + ".json")
        coding_sft.write_new(request_path, request)
        command = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--child-request",
            str(request_path),
            "--expected-request-digest",
            data.digest(request),
        ]
        child_started = time.perf_counter()
        completed = subprocess.run(
            command,
            cwd=REPOSITORY,
            env={
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "HF_HUB_DISABLE_TELEMETRY": "1",
            },
            capture_output=True,
            text=True,
            timeout=120,
        )
        wall = time.perf_counter() - child_started
        (output / (label + ".stdout.log")).write_text(completed.stdout)
        (output / (label + ".stderr.log")).write_text(completed.stderr)
        coding_sft.write_new(
            output / (label + ".process.json"),
            {
                "argv": command,
                "exit_code": completed.returncode,
                "outer_wall_seconds": wall,
            },
        )
        if completed.returncode:
            raise RuntimeError("retained child attempt failed; no redispatch: " + label)
        child = read(directory / "CHILD_RESULT.json")
        if child["ppid"] != os.getpid():
            raise ValueError("child process provenance differs")
        children[label] = {**child, "outer_wall_seconds": wall}
        if update == "append":
            receipt = read(directory / "RESUME.json")
            # The caller retains this receipt from its just-completed child. The
            # next process receives the digest separately from the mutable state.
            resume = {
                "previous_state_path": str(directory / receipt["state_path"]),
                "expected_state_digest": receipt["state_digest"],
            }
            coding_sft.write_new(output / (label + ".caller-pin.json"), resume)
    if len({child["pid"] for child in children.values()}) != 4:
        raise ValueError("four separate child process identities required")
    model_files_after = {
        str(path.relative_to(materials)): coding_sft.file_hash(path)
        for path in materials.rglob("*")
        if path.is_file()
    }
    if model_files_before != model_files_after:
        raise ValueError("fixed Cell model artifacts changed during append")
    incremental, batch = (
        read(output / name / "BUNDLE.json") for name in ("append-2", "batch-prefix-2")
    )
    maximum_delta = float(
        np.max(
            np.abs(
                np.asarray(incremental["router"]["weights"])
                - np.asarray(batch["router"]["weights"])
            )
        )
    )
    if maximum_delta > 1e-12:
        raise ValueError("cumulative router differs from full-prefix batch objective")
    search = read(output / "batch-prefix-2/SEARCH.json")
    observations = {
        (row["task_id"], row["graph_id"]): row["utility"]
        for row in search["observations"]
    }
    x = np.asarray(
        [
            circuit_router.prompt_features(record, plan.feature_dimensions)[0]
            for record in records
        ]
    )
    y = np.asarray(
        [
            [observations[(record["task_id"], graph.graph_id)] for graph in graphs]
            for record in records
        ]
    )
    oracle = np.linalg.lstsq(
        np.vstack((x, np.sqrt(plan.ridge) * np.eye(x.shape[1]))),
        np.vstack((y, np.zeros((x.shape[1], len(graphs))))),
        rcond=None,
    )[0].T
    oracle_delta = float(
        np.max(np.abs(np.asarray(incremental["router"]["weights"]) - oracle))
    )
    if oracle_delta > 1e-12:
        raise ValueError(
            "cumulative router differs from independent augmented least squares"
        )
    predictions = {
        name: read(output / name / "PREDICTIONS.json")
        for name in ("append-2", "batch-prefix-2")
    }
    for left, right in zip(
        predictions["append-2"], predictions["batch-prefix-2"], strict=True
    ):
        a, b = left["prediction"], right["prediction"]
        if (
            a["answer"] != b["answer"]
            or a["circuit_trace"]["route"]["graph_id"]
            != b["circuit_trace"]["route"]["graph_id"]
        ):
            raise ValueError("original Predictor consumed a different route or answer")
    fit_calls = {
        profile: sum(
            child["fit_provider_calls"]
            for name, child in children.items()
            if name.startswith(profile)
        )
        for profile in ("append", "batch")
    }
    if fit_calls != {"append": 8, "batch": 12}:
        raise ValueError("unexpected historical graph regeneration")
    report = {
        "schema": "hepta.router-entry-probe.v1",
        "status": "COMPLETE",
        "provider": provider,
        "scope": "existing fit_bundle entry, separate-process caller-pinned restore, normal BUNDLE and original Predictor; curated engineering exercise only",
        "scientific_qualification": False,
        "neural_training_speedup_claimed": False,
        "archive": {"path": ARCHIVE, "sha256": ARCHIVE_SHA256},
        "record_digests": [data.digest(record) for record in records],
        "source_execution_binding": circuit.execution_binding(),
        "models_before": model_files_before,
        "models_after": model_files_after,
        "children": children,
        "fit_provider_calls": fit_calls,
        "fresh_neural_forwards": sum(
            child["fresh_neural_forwards"] for child in children.values()
        ),
        "max_coefficient_difference_from_batch": maximum_delta,
        "max_coefficient_difference_from_augmented_lstsq": oracle_delta,
        "restored_prior_rows_regenerated": read(output / "append-2/ONLINE_SEARCH.json")[
            "prior_rows_regenerated"
        ],
        "predictor_routes": {
            name: [
                row["prediction"]["circuit_trace"]["route"]["graph_id"] for row in rows
            ]
            for name, rows in predictions.items()
        },
        "whole_probe_wall_seconds": time.perf_counter() - tick,
        "timing_interpretation": "raw engineering timings only; scripted measurements are not neural-model training or RLS-versus-cached-batch speed evidence",
    }
    coding_sft.write_new(output / "RESULTS.json", report)
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--provider", choices=("local_cells", "scripted"), default="local_cells"
    )
    parser.add_argument("--child-request", type=Path)
    parser.add_argument("--expected-request-digest")
    args = parser.parse_args()
    if args.child_request is not None:
        if args.output is not None or args.expected_request_digest is None:
            parser.error("child mode requires only the request and independent digest")
        fit_child(args.child_request, args.expected_request_digest)
    else:
        if args.output is None or args.expected_request_digest is not None:
            parser.error("probe mode requires a new output directory")
        run(args.output, args.provider)


if __name__ == "__main__":
    main()
