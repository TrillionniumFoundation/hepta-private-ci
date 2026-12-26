"""Post-fit local information from saved training prefixes; never train or select."""

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EXPERIMENT = "research/hcsn_boundary_only_20261219/qvi_unknown_state_v1"
TRAINING = "research/hcsn_boundary_only_20261219/qvi_dynamic_v1"
RELATIVE_CUTOFFS = (1e-6, 1e-9, 1e-12)
ABSOLUTE_CUTOFF = 1e-13


def serial(value):
    if isinstance(value, (np.ndarray, np.generic)):
        return serial(value.tolist())
    if isinstance(value, dict):
        return {name: serial(entry) for name, entry in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(entry) for entry in value]
    return value


def load_model(snapshot, commit):
    forbidden = ("run_training", "qvi_dynamic", "test_qvi_dynamic", "latent_fit")
    if any(name in sys.modules for name in forbidden):
        raise ValueError("Use a fresh analysis process without preloaded science")
    manifest = []
    for path in sorted(snapshot.rglob("*")):
        if not path.is_file():
            continue
        if path.is_symlink() or path.suffix not in (".py", ".json"):
            raise ValueError("Unexpected source snapshot entry")
        relative = path.relative_to(snapshot).as_posix()
        raw = path.read_bytes()
        frozen = subprocess.check_output(["git", "show", commit + ":" + relative], cwd=ROOT)
        if raw != frozen:
            raise ValueError("Source snapshot differs from recorded commit: " + relative)
        manifest.append({"path": relative, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    if len(manifest) != 12:
        raise ValueError("Expected twelve frozen source files")
    sys.path[:0] = [str(snapshot / TRAINING), str(snapshot / EXPERIMENT), str(HERE),
                   str(HERE.parent / "qvi_unknown_state_v1")]
    training = importlib.import_module("run_training")
    fitting = importlib.import_module("latent_fit")
    block = importlib.import_module("block_jacobian")
    information = importlib.import_module("latent_information")
    layer, core = training.model.modules()
    reference = layer.reference()
    admitted = {(snapshot / row["path"]).resolve() for row in manifest}
    modules = (training, fitting, training.model, sys.modules["test_qvi_dynamic"],
               layer, core, reference, reference.positive_reference)
    if any(Path(module.__file__).resolve() not in admitted for module in modules):
        raise ValueError("A model dependency did not come from the verified snapshot")
    diagnostics = []
    for module in (block, information):
        path = Path(module.__file__).resolve()
        diagnostics.append({"path": path.relative_to(ROOT).as_posix(),
                            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    return training, fitting, block, information, manifest, diagnostics


def analyze(case, snapshot, commit, output):
    started = time.perf_counter()
    if output.exists():
        raise FileExistsError("Analysis output must be new")
    candidate_path = case / "latent_before_forecast.json"
    candidate = json.loads(candidate_path.read_text())
    if candidate["status"] != "candidate":
        raise ValueError("No accepted latent candidate to diagnose")
    protocol = json.loads((snapshot / EXPERIMENT / "PROTOCOL.json").read_text())
    training, fitting, block, information, manifest, diagnostic_sources = load_model(snapshot, commit)
    template = training.configuration()
    sizes, width = fitting.geometry(training, template)
    prefix = protocol["train_prefix_steps"]
    with np.load(case / "observations.npz", allow_pickle=False) as stored:
        inputs = stored["train_u"][:, :prefix].copy()
        truth_states = stored["train_x0"].copy()
        truth_boundaries = stored["train_b0"].copy()
        clean = stored["train_target"][:, :prefix].copy()
        normalized_noise = stored["train_normalized_noise"].copy()
    result_path = case / "result.json"
    metadata = json.loads(result_path.read_text())
    noise = metadata["noise_std"]
    observed = clean + noise * normalized_noise
    selected = candidate["selected_attempt"]
    points = []
    for attempt_index, attempt in enumerate(candidate["attempts"]):
        if attempt["status"] != "candidate":
            continue
        vector = np.asarray(attempt["vector"], dtype=float)
        if vector.shape != (5 + len(inputs) * width,):
            raise ValueError("Saved latent vector has the wrong dimension")
        states = [fitting.decode_state(vector[5 + row * width:5 + (row + 1) * width], sizes)
                  for row in range(len(inputs))]
        local_bounds = np.asarray([protocol["logit_bounds"]] * (width - 2) + [protocol["boundary_bounds"]] * 2)
        bounds = np.vstack([protocol["bounds"], *([local_bounds] * len(inputs))])
        points.append({"name": "attempt" + str(attempt_index), "parameters": vector[:5], "states": states,
                       "selected": attempt_index == selected,
                       "active_bound_coordinates": np.flatnonzero(np.min(np.abs(vector[:, None] - bounds), axis=1) <= 1e-8),
                       "optimizer_success": attempt["optimizer_success"], "recorded_loss": attempt["train_loss"]})
    points.append({"name": "teacher_oracle_diagnostic", "parameters": np.asarray(protocol["teacher_parameters"]),
                   "states": list(zip(truth_states, truth_boundaries)), "selected": False,
                   "active_bound_coordinates": None, "optimizer_success": None, "recorded_loss": None})
    arrays, reports = {}, []
    counts = dict(training.counters(), local_tangent_steps=0, batched_cell_steps=0)
    for point in points:
        clock = time.perf_counter()
        shared_blocks, nuisance_blocks, predictions = [], [], []
        config = training.with_parameters(template, point["parameters"])
        for row_index, (input_row, (initial, boundary)) in enumerate(zip(inputs, point["states"])):
            trace = training.model.forward(config, input_row, initial, boundary)
            training.count_trace(counts, trace)
            tangent = block.event_jacobian(trace)
            for name, amount in tangent["counts"].items():
                counts[name] += amount
            shared_blocks.append(tangent["jacobian"][:, :5])
            nuisance_blocks.append(tangent["jacobian"][:, 5:])
            predictions.append(trace["e"][:, 1:])
            arrays[point["name"] + "_row" + str(row_index) + "_jacobian"] = tangent["jacobian"]
        prediction = np.stack(predictions)
        observed_loss = .5 * float(np.mean((prediction - observed) ** 2)) / protocol["loss_scale"] ** 2
        if point["recorded_loss"] is not None and not np.isclose(observed_loss, point["recorded_loss"], rtol=2e-10, atol=2e-14):
            raise ValueError("Replayed prefix loss disagrees with saved candidate")
        if point["selected"]:
            with np.load(case / "latent_train_forecast.npz", allow_pickle=False) as saved:
                if not np.allclose(prediction, saved["prediction"][:, :prefix], atol=3e-14, rtol=0.):
                    raise ValueError("Selected training prefix does not match the saved forecast")
        analyses = [information.project_information(shared_blocks, nuisance_blocks, relative_cutoff=cutoff,
                    absolute_cutoff=ABSOLUTE_CUTOFF, noise_std=noise if noise > 0 else None)
                    for cutoff in RELATIVE_CUTOFFS]
        arrays[point["name"] + "_prefix_prediction"] = prediction
        reports.append({name: value for name, value in point.items() if name != "states"} |
                       {"observed_prefix_loss": observed_loss, "information": analyses,
                        "analysis_seconds": time.perf_counter() - clock})
    report = {"schema": "hcsn.unknown-state.prefix-information.v1", "case": str(case),
              "model_source_commit": commit, "model_source_manifest": manifest, "diagnostic_sources": diagnostic_sources,
              "seed": metadata["seed"], "noise_std": noise, "prefix_steps": prefix, "train_rows": len(inputs),
              "candidate_sha256": hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
              "relative_cutoffs": RELATIVE_CUTOFFS, "absolute_cutoff": ABSOLUTE_CUTOFF,
              "points": reports, "counts": counts, "future_outputs_used": False,
              "optimization_or_candidate_selection_performed": False, "experimental_rng_calls": 0,
              "scope": "Post-fit local diagnostic only. Teacher point is an explicit oracle diagnostic. Raw parameter units, cutoff-sensitive numerical nuisance spans and active bounds prevent a global identifiability inference.",
              "wall_seconds_before_persistence": time.perf_counter() - started}
    output.mkdir(parents=True, exist_ok=False)
    with (output / "jacobians.npz").open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    with (output / "analysis.json").open("x") as stream:
        stream.write(json.dumps(serial(report), indent=2, allow_nan=False) + "\n")
    return {"output": str(output), "seed": metadata["seed"], "noise_std": noise,
            "points": [{"name": row["name"], "selected": row["selected"],
                        "effective_ranks": [entry["effective_numerical_rank"] for entry in row["information"]],
                        "effective_singular_values": row["information"][1]["effective_singular_values"]} for row in reports]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--model-source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    sys.dont_write_bytecode = True
    summary = analyze(arguments.case.resolve(), arguments.snapshot.resolve(), arguments.model_source_commit,
                      arguments.output.resolve())
    print(json.dumps(serial(summary), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
