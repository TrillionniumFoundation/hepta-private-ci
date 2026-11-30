"""Cold-process engineering qualification of the retained tiny neural fixture.

All examples are authored development inputs. No user, held-out accuracy,
backbone training, network transport, reward or BP speed comparison is claimed.
"""

import argparse
from contextlib import closing
from dataclasses import asdict
import hashlib
import importlib.metadata
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

from cell_experiments import coding_sft, data, runtime_artifacts
from cell_experiments.online_v4 import circuit_bundle as circuit
from cell_experiments.online_v4 import circuit_bundle_merge, circuit_router
from cell_experiments.online_v4.test_circuit_bundle import training_task
from cell_experiments.online_v4.test_circuit_bundle_online import fixture_materials


def read(path):
    return json.loads(Path(path).read_bytes())


def materials_hash(root):
    return {
        path.relative_to(root).as_posix(): coding_sft.file_hash(path)
        for path in sorted(root.rglob("*")) if path.is_file()
    }


def prepare(root, runtime_root):
    root.mkdir(parents=True, exist_ok=False)
    models, graphs, budget = fixture_materials(root / "materials")
    roots = set()
    packages = {}
    for name in circuit.RUNTIME_PACKAGES:
        distribution = importlib.metadata.distribution(name)
        packages[name] = distribution.version
        base = Path(distribution.locate_file("")).resolve(strict=True)
        for entry in distribution.files:
            path = Path(distribution.locate_file(entry))
            if path.is_symlink():
                raise ValueError("symlink in declared installed distribution")
            path = path.resolve(strict=True)
            try:
                relative = path.relative_to(base)
                selected = base / relative.parts[0]
            except ValueError:
                selected = path
            roots.add(selected.relative_to(runtime_root).as_posix())
    manifest = runtime_artifacts.snapshot(runtime_root, sorted(roots))
    coding_sft.write_new(root / "RUNTIME.json", manifest)
    binding = circuit.bind_runtime(manifest, runtime_root, data.digest(manifest))
    plan = circuit_router.RouterPlan(circuit.execution_binding(binding), 8, 0.375, 0.125, 0.25)
    record = {
        "schema": "hepta.multicell-merge-neural-development-plan.v1",
        "scope": "authored retained 1224-parameter development fixture; three disclosed inputs, no holdout",
        "model_weights_updated": False,
        "stages": ["shard_a", "shard_b", "merge", "append", "predict_merge", "predict_append"],
        "models": models, "graphs": [asdict(graph) for graph in graphs],
        "budget": asdict(budget), "router_plan": asdict(plan),
        "tasks": [training_task(9301, "train"), training_task(9302, "keep"), training_task(9303, "later")],
        "runtime_manifest_digest": data.digest(manifest),
        "runtime_material_root": str(runtime_root), "packages": packages,
        "material_files_before": materials_hash(root / "materials"),
        "declared_runtime_closure_complete": False,
        "maximum_neural_generations": 24,
        "maximum_model_loads": 10,
        "planned_independent_merge_oracle": "augmented least squares on real recorded graph-search scores",
    }
    coding_sft.write_new(root / "PLAN.json", record)
    print(json.dumps({"prepared": str(root), "runtime_files": len(manifest["files"]), "runtime_bytes": manifest["total_bytes"], "plan_digest": data.digest(record)}))


def worker(root, mode):
    start, cpu = time.perf_counter(), time.process_time()
    plan, manifest = read(root / "PLAN.json"), read(root / "RUNTIME.json")
    tasks, models = plan["tasks"], plan["models"]
    materials = root / "materials"
    calls, loads = [], []
    original = coding_sft.load_predictor

    def observed_load(model, model_materials):
        if mode == "merge":
            raise AssertionError("statistics merge attempted to load a model")
        actual = original(model, model_materials)
        prediction = actual.predict
        cell = next(name for name, value in models.items() if value == model)
        parameters = {
            name: {"elements": value.numel(), "sha256": hashlib.sha256(value.detach().cpu().numpy().tobytes()).hexdigest()}
            for name, value in actual.model.named_parameters()
        }
        loads.append({"cell": cell, "model_digest": data.digest(model), "parameters_before": parameters})

        def observed_predict(record, **options):
            result = prediction(record, **options)
            calls.append({"cell": cell, "record": record, "prediction": result})
            return result

        actual.predict = observed_predict
        return actual

    coding_sft.load_predictor = observed_load
    options = {
        "router_plan": circuit_router.RouterPlan(**plan["router_plan"]),
        "router_update": "append_runtime_bound",
        "runtime_artifacts_manifest": manifest,
        "runtime_artifacts_root": Path(plan["runtime_material_root"]),
        "expected_runtime_artifacts": plan["runtime_manifest_digest"],
    }
    if mode in ("shard_a", "shard_b", "append"):
        index = {"shard_a": 0, "shard_b": 1, "append": 2}[mode]
        if mode == "append":
            resume = read(root / "merge/RESUME.json")
            options.update(previous_state_path=root / "merge" / resume["state_path"], expected_state_digest=resume["state_digest"])
        bundle = circuit.fit_bundle(
            tasks[index:index + 1], models,
            [circuit._graph(row) for row in plan["graphs"]],
            circuit.Budget(**plan["budget"]), materials, root / mode, **options,
        )
        output = {"bundle_digest": data.digest(bundle)}
    elif mode == "merge":
        sources = [read(root / name / "RESUME.json") for name in ("shard_a", "shard_b")]
        bundle = circuit_bundle_merge.merge_bundle_states(
            [root / name / item["state_path"] for name, item in zip(("shard_a", "shard_b"), sources, strict=True)],
            [item["state_digest"] for item in sources],
            materials, root / mode, runtime_artifacts_root=Path(plan["runtime_material_root"]),
        )
        output = {"bundle_digest": data.digest(bundle)}
    elif mode in ("predict_merge", "predict_append"):
        bundle = read(root / mode.removeprefix("predict_") / "BUNDLE.json")
        predictions = []
        with closing(circuit.load_predictor(bundle, materials, runtime_artifacts_root=Path(plan["runtime_material_root"]))) as predictor:
            for record in tasks:
                result = predictor.predict(record)
                circuit.check_prediction(bundle, result, record)
                predictions.append({"task_id": record["task_id"], "prompt": record["task"]["input"], "prediction": result, "development_verification": data.verify_answer(record, result["answer"])})
        output = {"bundle_digest": data.digest(bundle), "predictions": predictions}
    else:
        raise ValueError("unknown stage")
    after = materials_hash(materials)
    if after != plan["material_files_before"]:
        raise AssertionError("model material bytes changed")
    result = {
        "stage": mode, "plan_digest": data.digest(plan), "output": output,
        "neural_generation_count": len(calls), "model_load_count": len(loads),
        "actual_generations": calls, "model_loads": loads,
        "model_material_bytes_unchanged": True,
        "body_wall_seconds": time.perf_counter() - start,
        "body_cpu_seconds": time.process_time() - cpu,
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "scope": "local runtime-byte-bound engineering development; no holdout, user transfer, network, reward or backbone learning",
    }
    coding_sft.write_new(root / (mode + ".json"), result)
    print(json.dumps({key: result[key] for key in ("stage", "neural_generation_count", "model_load_count", "body_wall_seconds", "body_cpu_seconds")}))


def run_all(root):
    started = time.perf_counter()
    records = []
    for stages in (("shard_a", "shard_b"), ("merge",), ("append", "predict_merge"), ("predict_append",)):
        pending = []
        for stage in stages:
            out = (root / (stage + ".stdout")).open("xb")
            err = (root / (stage + ".stderr")).open("xb")
            tick = time.perf_counter()
            process = subprocess.Popen([sys.executable, __file__, "worker", str(root), "--stage", stage], stdout=out, stderr=err)
            pending.append((stage, process, tick, out, err))
        for stage, process, tick, out, err in pending:
            code = process.wait(timeout=180)
            out.close()
            err.close()
            records.append({"stage": stage, "exit_code": code, "subprocess_wall_seconds_observed_on_join": time.perf_counter() - tick})
        if any(row["exit_code"] for row in records):
            break
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    coding_sft.write_new(root / "WRAPPER.json", {
        "stages": records, "total_wall_seconds": time.perf_counter() - started,
        "child_cpu_seconds": usage.ru_utime + usage.ru_stime,
        "timing_scope": "cold child process startups, imports, runtime verification, real model loads/generations, fitting, merge and prediction; excludes preparation, diagnostic run and later independent oracle",
        "scientific_qualification": False,
    })
    print(json.dumps({"stages": records, "wall_seconds": time.perf_counter() - started}))
    if any(row["exit_code"] for row in records):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "run", "worker"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--stage")
    parser.add_argument("--runtime-root", type=Path)
    arguments = parser.parse_args()
    root = arguments.root.resolve()
    if arguments.command == "prepare":
        prepare(root, arguments.runtime_root.resolve(strict=True))
    elif arguments.command == "worker":
        worker(root, arguments.stage)
    else:
        run_all(root)
