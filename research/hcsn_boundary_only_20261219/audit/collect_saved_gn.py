"""Arithmetic admission of the frozen ac23 saved-data BP/GN evidence."""

import argparse
import ast
from functools import lru_cache
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import zipfile

import numpy as np


SOURCE_COMMIT = "ac23f69e62cc1876ae1a5665ff242c9bf6bca516"
SOURCE_TREE = "ef47693d6d0ca6852d49fbceb354826cedc6168b"
DIRECTORY = "research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1"
HELPER_SHA256 = "33722478b06b85750cf0773e474193ca6ba6408623f97db28dc522db6400b496"
HELPER_PATH = Path(__file__).with_name("collect_unknown_state.py")
if hashlib.sha256(HELPER_PATH.read_bytes()).hexdigest() != HELPER_SHA256:
    raise ValueError("Published pure-arithmetic helper identity differs")
SPECIFICATION = importlib.util.spec_from_file_location("_saved_gn_arithmetic", HELPER_PATH)
arithmetic = importlib.util.module_from_spec(SPECIFICATION)
SPECIFICATION.loader.exec_module(arithmetic)
require, numeric, scalar, close = arithmetic.require, arithmetic.numeric, arithmetic.scalar, arithmetic.close
GN_COUNTS = arithmetic.BASE_COUNTS + (
    "evaluation_requests", "cache_hits", "paired_evaluations", "forward_calls", "block_jacobian_calls",
    "block_jacobian_trajectories", "local_tangent_steps", "batched_cell_steps", "incomplete_work_calls", "optimizer_calls")
SCOPE = [
    "No optimizer, model, forward replay, derivative replay or experimental RNG is imported or executed.",
    "Selected normalized prefix losses, decoded initial states and future diagnostics are recomputed from saved arrays.",
    "Other endpoint losses and QA Jacobian products are retained measurements checked for internal consistency.",
    "Full QA residuals/Jacobians were not saved; full J.T@r and matrix digests cannot be independently reconstructed.",
    "Snapshot bytes are joined to local ac23 Git objects; publication, timestamps, execution order and absence of unrecorded access are not attested.",
    "ac23 reopened the input after hashing; saved observations and outputs establish consistency, not chronology or elimination of that TOCTOU concern.",
    "Unknown failed-call work, unallocated process time and excluded persistence costs are not replaced by zeros.",
    "This is already observed development, with different QA/optimizers/budgets; no qualification or pure-mode speed attribution follows."
]


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result, "duplicate JSON field: " + name)
        result[name] = value
    return result


def forbidden_constant(value):
    raise ValueError("nonfinite JSON constant: " + value)


class Bundle:
    """Capture each consumed file once; overrides are only for in-memory controls."""

    def __init__(self, directory, overrides=None):
        self.directory, self.overrides = Path(directory), dict(overrides or {})
        self.payloads, self.documents = {}, {}

    def exists(self, name):
        return self.overrides[name] is not None if name in self.overrides else (self.directory / name).is_file()

    def payload(self, name):
        require(not Path(name).is_absolute() and ".." not in Path(name).parts, "unsafe evidence path")
        if name not in self.payloads:
            value = self.overrides[name] if name in self.overrides else (self.directory / name).read_bytes()
            if value is None:
                raise FileNotFoundError("Missing evidence: " + name)
            self.payloads[name] = value
        return self.payloads[name]

    def document(self, name):
        if name not in self.documents:
            self.documents[name] = json.loads(self.payload(name), object_pairs_hook=unique_object,
                                              parse_constant=forbidden_constant)
        return self.documents[name]

    def arrays(self, name):
        with np.load(io.BytesIO(self.payload(name)), allow_pickle=False) as packed:
            require(len(packed.files) == len(set(packed.files)), "duplicate NPZ fields")
            return {field: numeric(packed[field]) for field in packed.files}

    def inventory(self):
        return [{"path": name, "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
                for name, payload in sorted(self.payloads.items())]


@lru_cache(maxsize=32)
def committed(repository, relative):
    return subprocess.check_output(["git", "show", SOURCE_COMMIT + ":" + relative], cwd=repository,
                                   stderr=subprocess.PIPE)


def same_bytes(actual, expected, label):
    expected = numeric(expected)
    require(numeric(actual, expected.shape).astype("<f8").tobytes() == expected.astype("<f8").tobytes(), label)


def loss_close(actual, expected, label):
    require(np.isclose(scalar(actual), scalar(expected), rtol=2e-12, atol=1e-25), label)


def sum_counts(records):
    names = set().union(*(record.keys() for record in records))
    return {name: sum(record.get(name, 0) for record in records) for name in sorted(names)}


def verify_source(bundle, repository):
    receipt = bundle.document("receipt.json")
    require(receipt["source_commit"] == SOURCE_COMMIT, "source commit differs from ac23")
    tree = subprocess.check_output(["git", "show", "-s", "--format=%T", SOURCE_COMMIT], cwd=repository).decode().strip()
    require(tree == SOURCE_TREE, "source tree identity differs")
    published = receipt["published_tip"]
    require(isinstance(published, str) and len(published) == 40 and
            all(character in "0123456789abcdef" for character in published), "invalid recorded publication tip")
    subprocess.run(["git", "merge-base", "--is-ancestor", SOURCE_COMMIT, published], cwd=repository,
                   check=True, capture_output=True)
    parsed = ast.parse(committed(str(repository), DIRECTORY + "/run_saved_development.py"))
    expected = next(ast.literal_eval(node.value) for node in parsed.body if isinstance(node, ast.Assign) and
                    any(isinstance(target, ast.Name) and target.id == "SOURCE_PATHS" for target in node.targets))
    manifest = receipt["source_manifest"]
    require(len(manifest) == len(expected) and {entry["path"] for entry in manifest} == set(expected),
            "snapshot manifest coverage differs")
    for entry in manifest:
        payload = bundle.payload("source_snapshot/" + entry["path"])
        require(payload == committed(str(repository), entry["path"]), "snapshot differs from ac23: " + entry["path"])
        require(type(entry["bytes"]) is int and entry["bytes"] == len(payload) and
                entry["sha256"] == hashlib.sha256(payload).hexdigest(), "snapshot hash/size differs")
    protocol = json.loads(committed(str(repository), DIRECTORY + "/DEVELOPMENT_PROTOCOL.json"))
    require(receipt["protocol"] == protocol and receipt["experimental_rng_calls"] == 0 and
            type(receipt["experimental_rng_calls"]) is int and receipt["new_qualification"] is False,
            "receipt protocol/development declaration differs")
    payload = bundle.payload("observations.npz")
    require(len(payload) == protocol["observations_bytes"] and
            hashlib.sha256(payload).hexdigest() == protocol["observations_sha256"], "saved observations hash/size differs")
    return receipt, protocol


def bounds_and_starts(protocol, number, frozen):
    shared = 5 if frozen is None else 0
    bounds = numeric((protocol["bounds"] if shared else []) +
                     ([protocol["logit_bounds"]] * 18 + [protocol["boundary_bounds"]] * 2) * number)
    starts = []
    for index, initialization in enumerate(protocol["state_initializations"]):
        local = [initialization["logit"]] * 18 + [initialization["boundary"]] * 2
        starts.append(np.asarray((protocol["initial_parameters"][index] if shared else []) + local * number))
    return bounds, starts


def bounded(value, bounds):
    vector = numeric(value, (len(bounds),))
    require(np.all(vector >= bounds[:, 0]) and np.all(vector <= bounds[:, 1]), "fit vector outside bounds")
    return vector


def gn_counts(record, steps, local_width):
    require(set(record) == set(GN_COUNTS) and all(type(value) is int and value >= 0 for value in record.values()),
            "GN counter schema/value differs")
    require(record["reverse_trajectories"] == record["local_adjoint_steps"] == 0, "GN charged reverse work")
    require(record["scalar_qvi_solves"] == record["finite_cell_steps"] == 3 * steps * record["forward_trajectories"],
            "GN completed forward work differs")
    require(record["batched_cell_steps"] == 3 * steps * record["block_jacobian_trajectories"] and
            record["local_tangent_steps"] == local_width * record["batched_cell_steps"], "GN tangent work differs")
    require(record["forward_calls"] >= record["forward_trajectories"] >= record["block_jacobian_calls"] >=
            record["block_jacobian_trajectories"], "GN call/completion counts differ")
    require(record["incomplete_work_calls"] == record["forward_calls"] - record["forward_trajectories"] +
            record["block_jacobian_calls"] - record["block_jacobian_trajectories"], "GN unknown work flag differs")
    require(record["evaluation_requests"] >= record["cache_hits"] + record["paired_evaluations"],
            "GN request/cache counts differ")


def gn_history(stage, bounds, number, steps, optimizer_calls):
    history, cache = stage["history"], None
    local_width = 25 if len(bounds) == 5 + 20 * number else 20
    gn_counts(stage["counts"], steps, local_width)
    for entry_index, entry in enumerate(history):
        counts = entry["counts"]
        gn_counts(counts, steps, local_width)
        require(scalar(entry["wall_seconds"]) >= 0 and "jacobian" not in entry and "residual" not in entry,
                "invalid history time or full matrix serialization")
        expected = dict.fromkeys(GN_COUNTS, 0)
        expected["evaluation_requests"] = 1
        status = entry["status"]
        require(status in ("evaluated", "cached", "rejected"), "unknown GN evaluation status")
        if status == "cached":
            require(cache is not None and "rows" not in entry, "cache hit without last exact point")
            for field in ("vector", "gradient", "loss"):
                same_bytes(entry[field], cache[field], "cached metadata/last point differs: " + field)
            require(entry["jacobian_sha256"] == cache["jacobian_sha256"] and
                    entry["jacobian_shape"] == cache["jacobian_shape"], "cached Jacobian identity differs")
            expected["cache_hits"] = 1
        else:
            cache = None
            require(counts["paired_evaluations"] in (0, 1), "invalid paired-evaluation delta")
            expected["paired_evaluations"] = counts["paired_evaluations"]
            if not expected["paired_evaluations"]:
                try:
                    vector = numeric(entry["vector"])
                    invalid_input = vector.ndim != 1
                except (ValueError, TypeError):
                    invalid_input = True
                require(status == "rejected" and invalid_input, "valid noncached input lacks paired evaluation")
            rows = entry.get("rows", [])
            require(len(rows) <= number and (not rows or expected["paired_evaluations"] == 1), "invalid row coverage")
            for row_index, row in enumerate(rows):
                require(type(row["row"]) is int and row["row"] == row_index, "row order differs")
                phase = row["phase"]
                require(phase in ("complete", "forward", "block_jacobian", "assembly"), "unknown row failure phase")
                require(phase == "complete" or (status == "rejected" and row_index == len(rows) - 1 and
                        isinstance(row.get("error"), str)), "unexplained or nonterminal row failure")
                expected["forward_calls"] += 1
                if phase == "forward":
                    require("forward_counts" not in row and "tangent_counts" not in row, "failed forward has completed trace")
                    expected["incomplete_work_calls"] += 1
                    continue
                forward = row["forward_counts"]
                require(set(forward) == {"scalar_qvi_solves", "scalar_root_iterations", "finite_cell_steps"} and
                        all(type(value) is int and value >= 0 for value in forward.values()) and
                        forward["scalar_qvi_solves"] == forward["finite_cell_steps"] == 3 * steps, "row forward counts differ")
                expected["forward_trajectories"] += 1
                expected["block_jacobian_calls"] += 1
                for name, value in forward.items():
                    expected[name] += value
                if phase == "block_jacobian":
                    require("tangent_counts" not in row, "failed block derivative has completed tangent")
                    expected["incomplete_work_calls"] += 1
                    continue
                tangent = {"scalar_qvi_solves": 0, "scalar_root_iterations": 0,
                           "local_tangent_steps": 3 * steps * local_width, "batched_cell_steps": 3 * steps}
                require(row["tangent_counts"] == tangent, "row tangent counts differ")
                expected["block_jacobian_trajectories"] += 1
                for name, value in tangent.items():
                    expected[name] += value
            if status == "evaluated":
                require(len(rows) == number and all(row["phase"] == "complete" for row in rows) and
                        expected["paired_evaluations"] == 1, "evaluated point lacks completed rows")
                cache = entry
            else:
                require(entry_index == len(history) - 1 and isinstance(entry.get("error"), str),
                        "unexplained or nonterminal evaluation failure")
        require(counts == expected, "GN per-request counts differ from rows/cache")
        if status != "rejected":
            bounded(entry["vector"], bounds)
            numeric(entry["gradient"], (len(bounds),))
            require(scalar(entry["loss"]) >= 0 and entry["jacobian_shape"] == [2 * steps * number, len(bounds)],
                    "GN loss/Jacobian shape differs")
            digest = entry["jacobian_sha256"]
            require(isinstance(digest, str) and len(digest) == 64 and
                    all(character in "0123456789abcdef" for character in digest), "invalid Jacobian digest")
    expected = dict.fromkeys(GN_COUNTS, 0)
    expected.update(sum_counts([entry["counts"] for entry in history]))
    expected["optimizer_calls"] = optimizer_calls
    require(stage["counts"] == expected, "GN stage counters do not sum history")
    require(scalar(stage["wall_seconds"]) + 1e-9 >= sum(entry["wall_seconds"] for entry in history),
            "GN stage time omits requests")


def gn_quality(quality, protocol, bounds, start, number, steps):
    gn_history(quality, bounds, number, steps, 0)
    history, probes = quality["history"], quality["probes"]
    require(quality["status"] in ("passed", "rejected") and len(probes) <= protocol["gradient_qa_directions"],
            "invalid GN QA status/count")
    difference_step = protocol["gradient_difference_step"]
    for entry_index, entry in enumerate(history):
        if entry_index == 0:
            expected, request = start, "qa_base"
        else:
            direction = np.cos((np.arange(len(start)) + 1) * ((entry_index - 1) // 2 + 1))
            direction /= np.linalg.norm(direction)
            expected, request = start + (1 if entry_index % 2 else -1) * difference_step * direction, "qa_probe"
        same_bytes(entry["vector"], expected, "QA evaluation vector differs")
        require(entry["request"] == request, "QA request phase differs")
    errors, directional_errors = [], []
    for probe_index, probe in enumerate(probes):
        direction = np.cos((np.arange(len(start)) + 1) * (probe_index + 1))
        direction /= np.linalg.norm(direction)
        close(probe["direction"], direction, "QA direction differs")
        analytic = numeric(probe["analytic"], (2 * number * steps,))
        numerical = numeric(probe["central_difference"], analytic.shape)
        error = float(np.max(np.abs(analytic - numerical)))
        close(probe["maximum_error"], error, "QA residual maximum differs")
        errors.append(error)
        plus, minus = history[2 * probe_index + 1:2 * probe_index + 3]
        derivative = float(numeric(history[0]["gradient"]) @ direction)
        finite_difference = (scalar(plus["loss"]) - scalar(minus["loss"])) / (2 * difference_step)
        directional_errors.append(abs(derivative - finite_difference))
    if "maximum_error" in quality:
        require(len(probes) == protocol["gradient_qa_directions"] and len(history) == 1 + 2 * len(probes) and
                all(entry["status"] != "rejected" for entry in history), "complete QA lacks probes/history")
        close(quality["maximum_error"], max(errors), "QA global maximum differs")
        loss_close(quality["loss"], history[0]["loss"], "QA base loss differs")
        require((quality["status"] == "passed") == (max(errors) <= protocol["gradient_absolute_tolerance"]),
                "QA declared gate differs")
    else:
        require(quality["status"] == "rejected" and isinstance(quality.get("error"), str), "unexplained QA failure")
    if quality["status"] == "passed":
        require(max(directional_errors) <= protocol["gradient_absolute_tolerance"],
                "saved JTr fails scalar loss directional consistency")
    return {"residual_direction_maximum_error": max(errors, default=None),
            "scalar_loss_direction_maximum_error": max(directional_errors, default=None),
            "full_matrix_reconstruction": False}


def check_fit(record, protocol, arm, number, steps, frozen=None):
    bounds, starts = bounds_and_starts(protocol, number, frozen)
    require(record["mode"] == "latent" and record["gradient_free"] is False and
            record["teacher_initial_state_access"] is False, "learner access/mode metadata differs")
    if frozen is None:
        require(record["fixed_parameters"] is None, "joint fit has frozen weights")
    else:
        same_bytes(record["fixed_parameters"], frozen, "fixed five weights differ in binary64 bytes")
    attempts, quality = record["attempts"], record["gradient_qa"]
    require(len(attempts) == 2, "both starts are required")
    if arm == "latent_bp":
        arithmetic.check_fit(record, dict(protocol, optimizer=protocol["optimizers"][arm]), "latent", number, steps, frozen)
        if quality["status"] == "passed":
            gradient = numeric(attempts[0]["history"][0]["gradient"], (len(bounds),))
            for probe_index, probe in enumerate(quality["probes"]):
                direction = np.cos((np.arange(len(bounds)) + 1) * (probe_index + 1))
                direction /= np.linalg.norm(direction)
                close(probe["analytic"], float(gradient @ direction), "BP QA/start gradient direction differs")
        return {"qa_contract": "scalar_objective", "primitive_work_complete": all(
            entry["status"] != "rejected" for entry in attempts) and quality["status"] == "passed"}
    require(record["derivative_mode"] == "batched_forward", "GN derivative mode differs")
    diagnostics = gn_quality(quality, protocol, bounds, starts[0], number, steps)
    for attempt_index, attempt in enumerate(attempts):
        same_bytes(bounded(attempt["initial_vector"], bounds), starts[attempt_index], "declared start differs")
        status = attempt["status"]
        require(status in ("candidate", "rejected", "not_run") and
                (status == "not_run") == (quality["status"] == "rejected"), "GN attempt/QA status differs")
        gn_history(attempt, bounds, number, steps, 0 if status == "not_run" else 1)
        history = attempt["history"]
        if history:
            same_bytes(history[0]["vector"], starts[attempt_index], "first optimizer evaluation differs from start")
            require(all(entry["request"] in ("residual", "jacobian", "endpoint") for entry in history),
                    "optimizer request phase differs")
        if status == "not_run":
            require(not history and not any(attempt["counts"].values()), "unrun attempt charged work")
        elif status == "rejected":
            require(isinstance(attempt.get("error"), str), "unexplained optimizer failure")
        else:
            endpoint = bounded(attempt["vector"], bounds)
            same_bytes(attempt["returned_vector"], endpoint, "optimizer endpoint changed")
            require(type(attempt["optimizer_success"]) is bool and type(attempt["optimizer_status"]) is int and
                    attempt["optimizer_status"] in (0, 1, 2, 3, 4) and
                    attempt["optimizer_success"] is (attempt["optimizer_status"] > 0), "TRF termination metadata differs")
            require(type(attempt["nfev"]) is int and type(attempt["njev"]) is int and
                    1 <= attempt["nfev"] <= protocol["optimizers"][arm]["max_nfev"] and
                    attempt["nfev"] == sum(entry["request"] == "residual" for entry in history) and
                    attempt["njev"] == sum(entry["request"] == "jacobian" for entry in history),
                    "TRF callback counts differ")
            require(history[-1]["request"] == "endpoint" and history[-1]["status"] != "rejected" and
                    sum(entry["request"] == "endpoint" for entry in history) == 1, "endpoint evaluation missing")
            same_bytes(history[-1]["vector"], endpoint, "endpoint/history vector differs")
            loss_close(attempt["train_loss"], history[-1]["loss"], "endpoint/history loss differs")
    expected = sum_counts([quality["counts"], *[attempt["counts"] for attempt in attempts]])
    gn_counts(record["counts"], steps, 25 if frozen is None else 20)
    require(record["counts"] == expected and record["primitive_work_complete"] is (expected["incomplete_work_calls"] == 0),
            "GN aggregate counters/completeness differs")
    require(scalar(record["wall_seconds"]) + 1e-9 >= quality["wall_seconds"] +
            sum(attempt["wall_seconds"] for attempt in attempts), "fit time omits QA/attempts")
    candidates = [index for index, attempt in enumerate(attempts) if attempt["status"] == "candidate"]
    if candidates:
        selected = min(candidates, key=lambda index: attempts[index]["train_loss"])
        require(record["status"] == "candidate" and type(record["selected_attempt"]) is int and
                record["selected_attempt"] == selected, "minimum endpoint was not selected")
        same_bytes(bounded(record["vector"], bounds), attempts[selected]["vector"], "selected vector changed")
        loss_close(record["train_loss"], attempts[selected]["train_loss"], "selected loss changed")
    else:
        require(record["status"] == "rejected" and record["vector"] is None and
                "selected_attempt" not in record, "rejected fit selected a vector")
    return dict(diagnostics, qa_contract="normalized_residual", primitive_work_complete=record["primitive_work_complete"])


def observations(bundle, protocol):
    arrays, expected = bundle.arrays("observations.npz"), set()
    for split in ("train", "new"):
        number = protocol[split + "_trajectories"]
        prefix = protocol["train_prefix_steps" if split == "train" else "calibration_steps"]
        total = prefix + protocol[split + "_forecast_steps"]
        shapes = {"u": (number, total, 3), "x0": (number, 21), "b0": (number, 3), "target": (number, total, 2),
                  "teacher_x": (number, total + 1, 21), "teacher_b": (number, total + 1, 3),
                  "teacher_e": (number, total, 3), "normalized_noise": (number, prefix, 2)}
        for name, shape in shapes.items():
            numeric(arrays[split + "_" + name], shape)
            expected.add(split + "_" + name)
        same_bytes(arrays[split + "_target"], arrays[split + "_teacher_e"][:, :, 1:], "teacher event/target differs")
        same_bytes(arrays[split + "_x0"], arrays[split + "_teacher_x"][:, 0], "teacher initial state differs")
        same_bytes(arrays[split + "_b0"], arrays[split + "_teacher_b"][:, 0], "teacher initial boundary differs")
        require(np.all(arrays[split + "_teacher_x"] >= 0) and np.all(arrays[split + "_teacher_e"] >= 0),
                "negative saved teacher mass")
        for start, stop in ((0, 6), (6, 13), (13, 21)):
            close(arrays[split + "_teacher_x"][:, :, start:stop].sum(axis=2), np.ones((number, total + 1)),
                  "teacher cell mass differs")
    require(set(arrays) == expected, "observation fields differ")
    return arrays


def forecast(bundle, arm, split, report, arrays, protocol, vectors, noise):
    saved = bundle.arrays(arm + "_" + split + "_forecast.npz")
    require(set(saved) == {"prediction", "mass", "x0", "b0"}, "forecast fields differ")
    target = arrays[split + "_target"]
    number, total, channels = target.shape
    prediction = numeric(saved["prediction"], target.shape)
    masses = numeric(saved["mass"], (number, total + 1, 3))
    decoded = [arithmetic.decode_initial(vector) for vector in vectors]
    states, boundaries = np.stack([entry[0] for entry in decoded]), np.stack([entry[1] for entry in decoded])
    close(saved["x0"], states, "saved initial state differs from selected latent decode")
    same_bytes(saved["b0"], boundaries, "saved initial boundaries differ from selected latent decode")
    require(np.all(prediction >= 0) and np.all(masses >= 0) and np.all(states > 0), "negative prediction/mass")
    close(masses[:, 0], np.stack([states[:, start:stop].sum(axis=1) for start, stop in ((0, 6), (6, 13), (13, 21))], axis=1),
          "initial mass differs")
    prefix = protocol["train_prefix_steps" if split == "train" else "calibration_steps"]
    metrics = {"forecast_rmse": float(np.sqrt(np.mean((prediction[:, prefix:] - target[:, prefix:]) ** 2))),
               "clean_prefix_rmse": float(np.sqrt(np.mean((prediction[:, :prefix] - target[:, :prefix]) ** 2))),
               "mass_error": float(np.max(np.abs(masses - 1.))),
               "initial_state_mean_l1_error": float(np.mean(np.sum(np.abs(states - arrays[split + "_x0"]), axis=1)))}
    for name, value in metrics.items():
        close(report[name], value, "saved forecast metric differs: " + name)
    arithmetic.check_work(report["counts"], total, forward=number)
    observed = target[:, :prefix] + noise * arrays[split + "_normalized_noise"]
    errors = prediction[:, :prefix] - observed
    residual = errors.ravel() / (protocol["loss_scale"] * np.sqrt(errors.size))
    metrics["normalized_prefix_loss"] = .5 * float(residual @ residual)
    losses = .5 * np.mean(errors ** 2, axis=(1, 2)) / protocol["loss_scale"] ** 2
    loss_close(metrics["normalized_prefix_loss"], losses.mean(), "GN residual normalization differs from mean loss")
    return metrics, losses


def inspect_arm(bundle, arm, report, arrays, protocol, noise):
    require(report["status"] in ("candidate", "rejected") and type(report["endpoint_pass"]) is bool, "invalid arm status")
    fitted = bundle.document(arm + "_before_forecast.json")
    diagnostics = [check_fit(fitted, protocol, arm, protocol["train_trajectories"], protocol["train_prefix_steps"])]
    fits = [fitted]
    require(report["fit_counts"] == fitted["counts"], "reported fitting counts differ")
    close(report["fit_seconds"], fitted["wall_seconds"], "reported fitting time differs")
    result = {"fits": diagnostics, "scientific_decision_complete": True, "raw_prefix_loss_checked": False}

    def rejection(phase):
        require(report["status"] == "rejected" and report["endpoint_pass"] is False and
                isinstance(report.get("error"), str), "scientific rejection lacks retained error")
        require(not any(bundle.exists(arm + "_" + split + "_forecast.npz") or split + "_future" in report
                        for split in ("train", "new")), "fit/calibration rejection has later forecast")
        require(scalar(report["exclusive_seconds"]) + 1e-9 >= sum(entry["wall_seconds"] for entry in fits),
                "rejection time omits completed fits")
        return dict(result, scientific_gate_pass=False, failure_phase=phase, prediction_coverage="not_produced",
                    counts=sum_counts([entry["counts"] for entry in fits]))

    if fitted["status"] == "rejected":
        require("parameters" not in report and not report.get("calibrations") and
                not any(bundle.exists(arm + f"_calibration{index}_before_forecast.json")
                        for index in range(protocol["new_trajectories"])), "rejected training has later calibration")
        return rejection("fit")
    parameters = numeric(fitted["vector"], (65,))[:5]
    same_bytes(report["parameters"], parameters, "selected five weights changed")
    calibrations = []
    for index in range(protocol["new_trajectories"]):
        calibrated = bundle.document(arm + f"_calibration{index}_before_forecast.json")
        diagnostics.append(check_fit(calibrated, protocol, arm, 1, protocol["calibration_steps"], parameters))
        calibrations.append(calibrated)
        fits.append(calibrated)
        item = report["calibrations"][index]
        require(type(item["trajectory"]) is int and item["trajectory"] == index and
                item["status"] == calibrated["status"] and item["counts"] == calibrated["counts"],
                "per-row calibration report differs")
        close(item["wall_seconds"], calibrated["wall_seconds"], "calibration time differs")
        if calibrated["status"] == "rejected":
            require(len(report["calibrations"]) == index + 1 and
                    not any(bundle.exists(arm + f"_calibration{later}_before_forecast.json")
                            for later in range(index + 1, protocol["new_trajectories"])), "calibration did not stop at rejection")
            return rejection("calibration[" + str(index) + "]")
    require(len(report["calibrations"]) == len(calibrations), "extra calibration reports")
    close(report["calibration_seconds"], sum(entry["wall_seconds"] for entry in calibrations), "calibration cost sum differs")
    metrics, future_counts = {}, []
    for split in ("train", "new"):
        current = report[split + "_future"]
        total = arrays[split + "_target"].shape[1]
        if report["status"] == "rejected" and "forecast_rmse" not in current:
            require(isinstance(report.get("error"), str) and report["endpoint_pass"] is False, "unexplained forecast failure")
            arithmetic.check_work(current["counts"], total)
            require(current["counts"]["forward_trajectories"] <= protocol[split + "_trajectories"] and
                    current["counts"]["reverse_trajectories"] == 0 and
                    all(current["counts"][name] == 0 for name in arithmetic.COUNT_NAMES[6:]), "failed forecast counts differ")
            require(not bundle.exists(arm + "_" + split + "_forecast.npz") and
                    (split == "new" or ("new_future" not in report and not bundle.exists(arm + "_new_forecast.npz"))),
                    "failed forecast has unexplained saved output")
            return dict(result, scientific_gate_pass=False, failure_phase=split + "_forecast",
                        prediction_coverage="partial", metrics=metrics, primitive_work_complete=False,
                        counts=sum_counts([entry["counts"] for entry in fits] + future_counts + [current["counts"]]))
        vectors = ([fitted["vector"][5 + 20 * index:25 + 20 * index] for index in range(protocol["train_trajectories"])]
                   if split == "train" else [entry["vector"] for entry in calibrations])
        metrics[split], losses = forecast(bundle, arm, split, current, arrays, protocol, vectors, noise)
        future_counts.append(current["counts"])
        if split == "train":
            loss_close(fitted["train_loss"], metrics[split]["normalized_prefix_loss"], "selected loss differs from raw training prefix")
        else:
            for index, calibrated in enumerate(calibrations):
                loss_close(calibrated["train_loss"], losses[index], "selected loss differs from raw calibration prefix")
    ceiling = max(protocol["forecast_rmse_floor"], protocol["forecast_rmse_noise_multiplier"] * noise)
    passed = all(entry["forecast_rmse"] <= ceiling and entry["mass_error"] <= protocol["mass_tolerance"] for entry in metrics.values())
    require(report["status"] == "candidate" and report["endpoint_pass"] is passed, "raw scientific gate differs")
    close(report["rmse_ceiling"], ceiling, "forecast ceiling differs")
    close(report["parameter_max_error"], float(np.max(np.abs(parameters - protocol["teacher_parameters"]))), "parameter error differs")
    require(scalar(report["exclusive_seconds"]) + 1e-9 >= sum(entry["wall_seconds"] for entry in fits), "arm time omits fits")
    return dict(result, scientific_gate_pass=passed, prediction_coverage="complete", raw_prefix_loss_checked=True,
                metrics=metrics, primitive_work_complete=all(entry["primitive_work_complete"] for entry in diagnostics),
                counter_scope="Shared trace counters cover fits and forecasts; GN-only call/cache counters cover GN fits only. Forecasts use the legacy wrapper.",
                selected_attempts=[entry["selected_attempt"] for entry in fits],
                optimizer_successes=[[attempt["optimizer_success"] for attempt in entry["attempts"] if attempt["status"] == "candidate"]
                                     for entry in fits],
                counts=sum_counts([entry["counts"] for entry in fits] + future_counts))


def inspect_case(directory, repository=None, bundle=None):
    repository = Path(repository or Path(__file__).resolve().parents[3]).resolve()
    bundle = bundle or Bundle(directory)
    analysis = {"case_dir": str(directory), "evidence_status": "valid", "arms": {}, "issues": [], "scope": SCOPE}
    try:
        receipt, protocol = verify_source(bundle, repository)
        case, arrays = bundle.document("result.json"), observations(bundle, protocol)
        level = receipt["level"]
        require(type(level) is int and level in protocol["levels"] and case["level"] == level and
                type(case["seed"]) is int and case["seed"] == protocol["seed"], "case development identity differs")
        noise = protocol["noise_standard_deviations"][level]
        close(case["noise_std"], noise, "noise level differs")
        offset = (protocol["seed"] + level) % len(protocol["arms"])
        require(case["arm_order"] == protocol["arms"][offset:] + protocol["arms"][:offset] and
                set(case["methods"]) == set(protocol["arms"]), "paired arm set/order differs")
        common = scalar(case["common_seconds_per_arm"])
        require(common >= 0, "negative common cost")
        analysis.update(seed=case["seed"], level=level, noise_std=noise,
                        source_identity={"status": "verified_against_local_git", "commit": SOURCE_COMMIT, "tree": SOURCE_TREE,
                                         "saved_observations_sha256": protocol["observations_sha256"], "helper_sha256": HELPER_SHA256})
        for arm in protocol["arms"]:
            report = case["methods"][arm]
            require(bundle.document(arm + "_report.json") == report, "arm report differs from aggregate result")
            close(report["inclusive_seconds"], scalar(report["exclusive_seconds"]) + common, "reported inclusive addition differs")
            require(scalar(report["exclusive_seconds"]) >= 0, "negative arm cost")
            analysis["arms"][arm] = inspect_arm(bundle, arm, report, arrays, protocol, noise)
            analysis["arms"][arm].update(reported_exclusive_seconds=report["exclusive_seconds"],
                                         reported_inclusive_seconds=report["inclusive_seconds"])
        bp_fit, gn_fit = (bundle.document(arm + "_before_forecast.json") for arm in ("latent_bp", "latent_gn"))
        compared = 0
        for bp_attempt, gn_attempt in zip(bp_fit["attempts"], gn_fit["attempts"]):
            if bp_attempt["history"] and gn_attempt["history"] and "loss" in bp_attempt["history"][0] and "loss" in gn_attempt["history"][0]:
                bp_start, gn_start = bp_attempt["history"][0], gn_attempt["history"][0]
                same_bytes(bp_start["vector"], gn_start["vector"], "paired cold starts differ")
                loss_close(bp_start["loss"], gn_start["loss"], "paired cold-start objectives differ")
                close(bp_start["gradient"], gn_start["gradient"], "paired cold-start gradient/JTr differs")
                compared += 1
        analysis["paired_start_gradient_comparisons"] = compared
        stage_seconds = common + sum(case["methods"][arm]["exclusive_seconds"] for arm in protocol["arms"])
        process_seconds = scalar(case["process_wall_seconds_before_final_save"])
        unallocated = process_seconds - stage_seconds
        require(unallocated >= -1e-9, "process time is smaller than disjoint reported stages")
        analysis["costs"] = {"reported_common_seconds": common, "reported_stage_seconds_once": stage_seconds,
                             "process_wall_seconds_before_final_save": process_seconds, "unallocated_process_seconds": unallocated,
                             "template_seconds": None, "template_qvi_solves_not_in_stage_counts": 3,
                             "template_root_iterations": None, "arm_report_write_seconds": None, "final_save_seconds": None,
                             "full_standalone_cost_known": False,
                             "unallocated_scope": "Includes template construction, arm-report persistence and other gaps; no component runtime is inferred.",
                             "process_scope": "Includes template and arm reports, excludes final result save; recorded clocks are not independently timed."}
        analysis["counted_stage_work"] = sum_counts([entry["counts"] for entry in analysis["arms"].values()])
        analysis["counted_stage_work_scope"] = "Sum of recorded stages only; template solves excluded. GN-only counters do not count BP or legacy forecast calls."
    except (FileNotFoundError, KeyError) as error:
        analysis.update(evidence_status="incomplete", issues=[str(error)])
    except subprocess.CalledProcessError as error:
        analysis.update(evidence_status="incomplete", issues=["Local Git provenance unavailable or ancestry not verified: " + str(error)])
    except (ValueError, TypeError, IndexError, OSError, EOFError, zipfile.BadZipFile, SyntaxError, StopIteration) as error:
        analysis.update(evidence_status="invalid", issues=[str(error)])
    analysis["consumed_files"] = bundle.inventory()
    return analysis


def inspect_cases(directories, repository=None):
    cases = [inspect_case(directory, repository) for directory in directories]
    seen = set()
    for case in cases:
        if case["evidence_status"] == "valid":
            identity = case["seed"], case["level"]
            if identity in seen:
                case.update(evidence_status="invalid", issues=["Duplicate supplied development case"])
            seen.add(identity)
    status = "invalid" if any(case["evidence_status"] == "invalid" for case in cases) else (
        "incomplete" if not cases or any(case["evidence_status"] == "incomplete" for case in cases) else "valid")
    return {"schema": "hcsn.saved-gn.arithmetic-evidence.v1", "evidence_status": status, "cases": cases, "scope": SCOPE,
            "collector_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "collection_runtime_seconds": None}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-dirs", nargs="+", type=Path, required=True)
    parser.add_argument("--source-repository", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args(argv)
    analysis = inspect_cases(arguments.case_dirs, arguments.source_repository)
    serialized = json.dumps(analysis, indent=2, allow_nan=False) + "\n"
    if arguments.output:
        with arguments.output.open("x") as stream:
            stream.write(serialized)
    else:
        print(serialized, end="")
    return 0 if analysis["evidence_status"] == "valid" else 2


if __name__ == "__main__":
    raise SystemExit(main())
