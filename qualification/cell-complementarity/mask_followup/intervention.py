"""Explicit task-specific encodings around unchanged original learned kernels."""

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from hepta_cells.bundle import Bundle
from hepta_cells.temporal_component import TemporalComponent
from hepta_pred1.models import Model, softmax
from models import (choose, fit_temporal, load_models, save_models, semantic,
                    structured_outcomes, temporal)
from task import SETTINGS, array_digest, digest, write_json


MODES = ("raw", "masked", "event")


def encode(history, mode):
    values = np.asarray(history, dtype=np.float64)
    if (mode not in MODES or values.ndim != 3 or values.shape[2] != 4
        or values.shape[1] < 2 or not np.isfinite(values).all()
        or not np.isin(values[:, :, 0], [-1., 1.]).all()
        or not np.isin(values[:, :, 2:], [0., 1.]).all()):
        raise ValueError("invalid raw observations or encoding profile")
    output = values.copy()
    if mode == "raw":
        return output
    output[:, :, 0] *= output[:, :, 2]
    if mode == "masked":
        return output
    if (np.any(values[:, 1:, 2]) or np.any(values[:, 0, 3])
        or np.any(values[:, :, 3].sum(axis=1) > 1)
        or np.any(values[:, :, 1][values[:, :, 2] == 0])):
        raise ValueError("event encoding requires the declared single-flip task")
    result = np.zeros((len(values), SETTINGS["train_length"], 4))
    result[:, 0] = output[:, 0]
    result[:, 1, 3] = values[:, :, 3].sum(axis=1)
    return result


def contract(mode):
    if mode not in MODES:
        raise ValueError("unknown encoding profile")
    return dict(mode=mode, source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                schema="hepta.cell.mask-followup.input.v1", dtype="float64",
                fixed_event_length=SETTINGS["train_length"] if mode == "event" else None)


def bound_parent(seed, mode):
    original = temporal(seed)
    declaration = contract(mode)
    fields = {**original.bundle.components,
              "encoder": digest(declaration),
              "normalizer": digest(["float64-without-rescaling", declaration]),
              "state_semantics": digest(["observed-encoded-history", declaration])}
    return TemporalComponent(original.kernel, Bundle("artifact:pred:" + mode + ":parent", 1, fields),
                             "train:0")


def predict(component, history, mode):
    declaration = contract(mode)
    if (component.bundle.components["encoder"] != digest(declaration)
        or component.bundle.components["normalizer"] != digest(["float64-without-rescaling", declaration])
        or component.bundle.components["state_semantics"] != digest(["observed-encoded-history", declaration])):
        raise ValueError("component is bound to another input encoding")
    inputs = encode(history, mode)
    return np.stack([softmax(component.kernel._model.forward(inputs,
                    np.full((len(inputs), 1), action))) for action in (-1., 1.)], axis=1)


def train_pair(data, seed, profile):
    wall, cpu = time.perf_counter(), time.process_time()
    models, receipt = {}, {}
    mem = semantic()
    candidate, record = mem.propose(list(data["cue"]), data["goal"],
        artifact_id="artifact:mem:mask-followup", evaluation_profile=profile,
        steps=SETTINGS["mem_steps"], learning_rate=SETTINGS["mem_lr"])
    models.update(mem_parent=mem, mem_candidate=candidate)
    receipt["mem"] = record.training_receipt
    flat = {}
    for mode in MODES:
        parent = bound_parent(seed, mode)
        original = (parent.identity.digest, parent.kernel.optimizer_sha256)
        inputs = {**data, "history": encode(data["history"], mode)}
        candidate, record = fit_temporal(parent, inputs, profile, "followup-" + mode)
        models["pred_" + mode + "_parent"] = parent
        models["pred_" + mode] = candidate
        record.update(encoded_history_sha256=array_digest({"history": inputs["history"]}),
                      encoding_contract=contract(mode))
        receipt[mode] = record
        if original != (parent.identity.digest, parent.kernel.optimizer_sha256):
            raise ValueError("training mutated its parent")
        if mode != "raw":
            flat_wall, flat_cpu = time.perf_counter(), time.process_time()
            baseline = Model(**asdict(parent.kernel.config))
            losses = []
            for _ in range(SETTINGS["pred_updates"]):
                losses.append(baseline.fit_step(inputs["history"], data["action"],
                    np.eye(2, dtype=bool)[data["outcome"]], lr=SETTINGS["pred_lr"],
                    clip=SETTINGS["pred_clip"]))
                del baseline._cache
            differences = []
            for name, value in candidate.kernel._model.params.items():
                if np.shares_memory(value, baseline.params[name]):
                    raise ValueError("flat control shares trained arrays")
                differences.append(float(np.max(np.abs(value-baseline.params[name]))))
            flat[mode] = baseline
            receipt["flat_" + mode] = dict(losses=losses, max_parameter_difference=max(differences),
                wall_seconds=time.perf_counter()-flat_wall, cpu_seconds=time.process_time()-flat_cpu,
                shared_parameter_arrays=False, updates=SETTINGS["pred_updates"])
    models["flat"] = flat
    receipt.update(raw_data_sha256=array_digest(data),
                   wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu,
                   pred_parameters=models["pred_raw"].kernel.parameter_count,
                   training_recurrent_steps_per_model=SETTINGS["pred_updates"] * len(data["cue"]) * SETTINGS["train_length"])
    return models, receipt


def save_fit(path, models):
    path = Path(path)
    records = save_models(path, {key: value for key, value in models.items() if key != "flat"})
    flat_records = {}
    for mode, model in models["flat"].items():
        file = path / ("flat_" + mode + ".npz")
        model.save(file)
        flat_records[mode] = dict(file=file.name, sha256=hashlib.sha256(file.read_bytes()).hexdigest())
    write_json(path / "FLAT.json", flat_records)
    return dict(components=records, flat=flat_records)


def load_fit(path):
    path = Path(path)
    models = load_models(path)
    models["flat"] = {}
    for mode, record in json.loads((path / "FLAT.json").read_text()).items():
        file = path / record["file"]
        if hashlib.sha256(file.read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError("flat checkpoint changed")
        models["flat"][mode] = Model.load(file)
    return models


def evaluate_pair(models, data):
    count = len(data["cue"])
    goal = softmax(models["mem_candidate"]._cell.head.predict(data["cue"]))
    factual = ((data["action"][:, 0]+1)/2).astype(int)
    predictions = {mode: predict(models["pred_" + mode], data["history"], mode) for mode in MODES}
    for mode, model in models["flat"].items():
        inputs = encode(data["history"], mode)
        predictions["flat_" + mode] = np.stack([softmax(model.forward(inputs,
                    np.full((count, 1), action))) for action in (-1., 1.)], axis=1)
    predictions["given_physics_filter"] = structured_outcomes(data["history"])
    actions = {mode: choose(goal, probabilities) for mode, probabilities in predictions.items()}
    actions["mem_erased"] = choose(np.full_like(goal, .5), predictions["event"])
    reset = models["pred_event"].kernel._model.initial_state(count)
    reset_probabilities = np.stack([softmax(models["pred_event"].kernel._model.predict_from_state(
        reset, np.full((count, 1), action))) for action in (-1., 1.)], axis=1)
    actions["pred_reset_event"] = choose(goal, reset_probabilities)
    arms = {name: dict(correct=int(np.sum(action == data["optimal_action"])), rows=count,
                       accuracy=float(np.mean(action == data["optimal_action"])))
            for name, action in actions.items()}
    metrics = {}
    for mode, probabilities in predictions.items():
        factual_positive = probabilities[np.arange(count), factual, 1]
        observed = probabilities[np.arange(count), factual, data["outcome"]]
        metrics[mode] = dict(nll=float(-np.mean(np.log(np.maximum(observed, 1e-300)))),
            brier=float(np.mean((factual_positive-data["outcome"])**2)),
            mean_confidence=float(np.mean(np.maximum(factual_positive, 1-factual_positive))))
    altered = data["history"].copy()
    altered[:, :, 0] *= np.where(altered[:, :, 2] == 0, -1, 1)
    nuisance = {}
    for mode in MODES:
        changed = predict(models["pred_" + mode], altered, mode)
        nuisance[mode] = dict(max_probability_difference=float(np.max(np.abs(changed-predictions[mode]))),
            action_mismatches=int(np.sum(choose(goal, changed) != actions[mode])))
    delayed = np.zeros((count, 2*data["history"].shape[1]-1, 4))
    delayed[:, :, 0] = -1.
    delayed[:, ::2] = data["history"]
    delay_probability_difference = float(np.max(np.abs(
        predict(models["pred_event"], delayed, "event")-predictions["event"])))
    checks = dict(nuisance=nuisance, event_idle_extension_probability_difference=delay_probability_difference,
        flat_probability_difference={mode: float(np.max(np.abs(predictions[mode]-predictions["flat_" + mode])))
                                     for mode in ("masked", "event")},
        order_mismatches={mode: int(np.sum(actions[mode] != choose(goal, predictions[mode][:, ::-1], (1, -1))))
                          for mode in MODES})
    raw = {**{"action_" + name: value for name, value in actions.items()},
           **{"probabilities_" + name: value for name, value in predictions.items()},
           "mem_probabilities": goal, "reset_event_probabilities": reset_probabilities}
    return dict(arms=arms, calibration=metrics, mechanism_checks=checks), raw
