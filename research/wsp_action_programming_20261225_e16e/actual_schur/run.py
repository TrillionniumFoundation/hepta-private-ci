import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
from collections import Counter
import copy
from fractions import Fraction
import gzip
import hashlib
import io
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "ndu_ray_search"))
from reference_data import load_module, load_reference, pinned


def identity(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def save(path, value):
    content = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(content)
    return identity(content)


def load_saved(root, entry):
    relative = Path(entry["file"])
    assert not relative.is_absolute() and ".." not in relative.parts
    content = pinned(root / relative, entry)
    return json.loads(gzip.decompress(content) if content[:2] == b"\x1f\x8b" else content)


def interrupted(signum, frame):
    raise TimeoutError("fixed actual-Schur resource boundary")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--fresh", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=False)
    protocol_raw = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    source_paths = [ROOT / "run.py", ROOT / "PROTOCOL.json", ROOT.parent / "structural_methods" / "schur_core.py",
                    ROOT.parent / "ndu_ray_search" / "reference_data.py"]
    intent = {"protocol": protocol, "sources": {str(path.relative_to(ROOT.parent)): identity(path.read_bytes()) for path in source_paths},
              "input_descriptor": identity(options.inputs.read_bytes()), "before_calibration": True,
              "already_exposed_fresh2_aggregate_results": True}
    save(options.output / "INTENT.json", intent)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["CPU_soft_seconds"], protocol["CPU_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (protocol["address_space_bytes"], protocol["address_space_bytes"]))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(protocol["wall_seconds"])
    started, wall_started, counts = time.process_time(), time.monotonic(), Counter()
    result = {"completed": False, "production_adoption": False, "new_worlds": 0, "new_PMFS": 0, "new_gradient_steps": 0}
    phase = "pinned_inputs"
    try:
        descriptor = {name: Path(value) for name, value in json.loads(options.inputs.read_bytes()).items()}
        reference = load_reference(descriptor["reference"], json.loads((ROOT.parent / "ndu_ray_search" / "PROTOCOL.json").read_bytes()))
        model_raw = descriptor["model"].read_bytes()
        assert hashlib.sha256(model_raw).hexdigest() == protocol["base_model_sha256"]
        model = json.loads(gzip.decompress(model_raw))
        readout = np.asarray(model["network"]["w2"], dtype="<f8")
        assert readout.shape == (4, 48)
        hidden_rows, weights, cache_pins = [], [], []
        for case in reference["dataset"]["cases"]:
            hidden = np.load(io.BytesIO(pinned(reference["dataset_root"] / case["features"]["file"], case["features"])), allow_pickle=False)
            assert hidden.shape[1] == 49 and np.all(hidden[:, 48] == 1)
            hidden_rows.append(hidden[:, :48])
            weights.append(np.full(len(hidden), 1 / (177 * len(hidden))))
            cache_pins.append(case["features"])
        hidden_rows, weights = np.vstack(hidden_rows), np.concatenate(weights)
        assert hidden_rows.shape == (76984, 48) and abs(weights.sum() - 1) < 1e-14
        compressed = np.linalg.qr(np.sqrt(weights)[:, None] * hidden_rows, mode="r")
        gram = hidden_rows.T @ (weights[:, None] * hidden_rows)
        gram_error = float(np.max(np.abs(compressed.T @ compressed - gram)))
        assert gram_error <= 1e-12
        schur = load_module(ROOT.parent / "structural_methods" / "schur_core.py", "actual_schur_core")
        radius = Fraction(protocol["radius"])
        records, deltas = [], {}
        phase = "all48_readout_plans"
        for neuron in range(48):
            retained = np.array([index for index in range(48) if index != neuron])
            fit = schur.absorb_readout(np.sqrt(48) * compressed[:, retained], np.sqrt(48) * compressed[:, neuron:neuron + 1],
                                      readout[:, neuron:neuron + 1].T, np.full(48, 1 / 48), 1e-12)
            delta = np.zeros_like(readout)
            delta[:, retained] = fit["transfer"].T
            delta[:, neuron] = -readout[:, neuron]
            changed = readout + delta
            assert np.all(changed[:, neuron] == 0)
            realized_delta = changed - readout
            residual = hidden_rows @ realized_delta.T
            loss = float(np.sum(weights[:, None] * residual * residual))
            assert abs(loss - fit["observed_error"]) <= 1e-12 + 1e-8 * loss
            norm_squared = sum((Fraction(float(after)) - Fraction(float(before))) ** 2
                               for after, before in zip(changed.ravel(), readout.ravel(), strict=True))
            row = dict(neuron=neuron, weighted_four_logit_error=loss, maximum_logit_error=float(np.max(np.abs(residual))),
                       delta_norm=float(np.linalg.norm(realized_delta)), inside_numeric_radius=norm_squared <= radius * radius,
                       rank=fit["rank"], schur_prediction=fit["schur_prediction"],
                       normal_equation_residual=fit["normal_equation_residual"], lstsq_difference=fit["lstsq_transfer_discrepancy"],
                       exact_delta_norm_squared=str(norm_squared))
            content = changed.astype("<f8").tobytes()
            filename = "readout_%02d.f64le" % neuron
            (options.output / filename).write_bytes(content)
            row["readout"] = {"file": filename, **identity(content)}
            records.append(row)
            deltas[neuron] = realized_delta
        ordering = lambda row: (row["weighted_four_logit_error"], row["neuron"])
        selections = {"minimum_calibration_error": min(records, key=ordering)["neuron"]}
        feasible = [row for row in records if row["inside_numeric_radius"]]
        if feasible:
            selections["minimum_error_within_numeric_radius"] = min(feasible, key=ordering)["neuron"]
        saved_plans = {"plans": records, "selections": selections, "QR_gram_maximum_error": gram_error,
                       "cache_manifest": identity(json.dumps(cache_pins, sort_keys=True).encode()),
                       "full_hidden_numeric_singular_values": np.linalg.svd(compressed, compute_uv=False).tolist(),
                       "selection_before_shift_probe": True, "calibration_worlds": 177, "calibration_states": 76984,
                       "calibration_CPU_seconds": time.process_time() - started}
        result["plans"] = save(options.output / "PLANS_BEFORE_SHIFT.json", saved_plans)
        fresh_result = json.loads((options.fresh / "RESULT.json").read_bytes())
        assert fresh_result["completed"] and fresh_result["new_worlds"] == 512
        fresh_intent = json.loads((options.fresh / "INTENT.json").read_bytes())
        fresh_protocol = fresh_intent["protocol"]
        manifest_raw = pinned(options.fresh / "ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json", fresh_result["saved_manifests"]["ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json"])
        manifest = json.loads(manifest_raw)
        cases = [case for domain in ("iid", "ood") for case in [case for case in manifest["cases"] if case["split"] == domain][:16]]
        assert len(cases) == 32
        material = descriptor["materials"]
        pinned(material / "fresh_interfaces_4304.py", fresh_protocol["source_interface"])
        pinned(material / "source_closure" / "SOURCE_IDENTITY.json", fresh_protocol["original_source_identity"])
        wrapper = load_module(material / "fresh_interfaces_4304.py", "actual_schur_interfaces")
        interfaces = wrapper.load_interfaces(np, material / "source_closure")
        actors, labels = {}, {}
        original_actor = interfaces.Actor(model)
        for label, neuron in selections.items():
            retained = [index for index in range(48) if index != neuron]
            compensated = readout + deltas[neuron]
            removed = readout.copy()
            removed[:, neuron] = 0
            permuted = removed.copy()
            permuted[:, retained] += np.roll(deltas[neuron][:, retained], 1, axis=1)
            for variant, values in (("compensated", compensated), ("uncompensated", removed), ("permuted", permuted)):
                copy_model = copy.deepcopy(model)
                copy_model["network"]["w2"] = values.tolist()
                key = label + "__" + variant
                actors[key] = interfaces.Actor(copy_model)
                labels[key] = dict(neuron=neuron, action_changes=0, states=0, equal_world_logit_MSE=0.0, maximum_logit_error=0.0,
                                   changed_model_sha256=identity(json.dumps(copy_model, sort_keys=True).encode())["sha256"])
        save(options.output / "PROBE_INTENT.json", {"selected_plans": result["plans"], "cases": cases,
             "labels": list(actors), "fresh_manifest": identity(manifest_raw), "new_worlds": 0})
        phase = "fixed32_world_original_Actor_probe"
        for case in cases:
            world = load_saved(options.fresh, case["world"])
            actions = load_saved(options.fresh, case["action"])
            current_hidden, current_outputs = [], []
            world_errors = Counter()
            for state, mask in zip(world["states"], world["masks"], strict=True):
                mass, bank, public = original_actor.represent(world["public"], state)
                hidden = np.tanh(original_actor.network["w1"] @ np.r_[public, mass, bank] + original_actor.network["b1"])
                parent_output = original_actor.network["w2"] @ hidden + original_actor.network["b2"]
                current_hidden.append(np.r_[hidden, 1.0])
                current_outputs.append(parent_output)
                original_prediction = original_actor.predict(world["public"], state)
                baseline_action = int(np.argmax(np.where(mask, original_prediction["q"], -np.inf)))
                counts["original_Actor_predict_calls"] += 1
                for label, actor in actors.items():
                    prediction = actor.predict(world["public"], state)
                    candidate_action = int(np.argmax(np.where(mask, prediction["q"], -np.inf)))
                    output = actor.network["w2"] @ hidden + actor.network["b2"]
                    difference = output - parent_output
                    labels[label]["action_changes"] += candidate_action != baseline_action
                    labels[label]["states"] += 1
                    labels[label]["maximum_logit_error"] = max(labels[label]["maximum_logit_error"], float(np.max(np.abs(difference))))
                    world_errors[label] += float(difference @ difference)
                    counts["modified_Actor_predict_calls"] += 1
            assert hashlib.sha256(np.asarray(current_hidden, dtype="<f8").tobytes()).hexdigest() == actions["hidden49_sha256"]
            assert hashlib.sha256(np.asarray(current_outputs, dtype="<f8").tobytes()).hexdigest() == actions["parent_output_sha256"]
            for label in actors:
                labels[label]["equal_world_logit_MSE"] += world_errors[label] / (32 * len(world["states"]))
            counts["probe_worlds"] += 1
        result.update(completed=True, calibration=saved_plans, probe={"worlds": 32, "labels": labels,
                      "preexisting_fresh_manifest_identity": identity(manifest_raw), "outcomes_used_for_reselection": False},
                      exact_redundancy_proven=False, useful_new_behavior_written=False, freed_slot_production_admitted=False)
    except BaseException as error:
        result.update(error=repr(error), phase=phase, traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
    result.update(CPU_seconds=time.process_time() - started, wall_seconds=time.monotonic() - wall_started,
                  counts=dict(counts), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(options.output / "RESULT.private.json", result)
    print(json.dumps({name: result[name] for name in ("completed", "CPU_seconds", "wall_seconds", "counts")}))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
