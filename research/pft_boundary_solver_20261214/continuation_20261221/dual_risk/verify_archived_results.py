"""Check downloaded Colab results without importing the solver or its metrics."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def log_partition(values):
    maximum = np.max(values, axis=1)
    return maximum + np.log(np.sum(np.exp(values - maximum[:, None]), axis=1))


def panel_metrics(data, panel, update):
    hidden = data[panel + "_hidden"].astype(float)
    before = data[panel + "_writable_logits"].astype(float)
    frozen = data[panel + "_frozen_logsumexp"]
    delta = hidden @ update
    old_partition = log_partition(np.column_stack((before, frozen)))
    new_partition = log_partition(np.column_stack((before + delta, frozen)))
    index = {int(token): j for j, token in enumerate(data["writable"])}
    label_delta = np.array([delta[i, index[int(token)]] if int(token) in index else 0.
                            for i, token in enumerate(data[panel + "_labels"])])
    change = new_partition - old_partition - label_delta
    kl = new_partition - old_partition - np.sum(np.exp(before - old_partition[:, None]) * delta, axis=1)
    return dict(mean_nll_change=float(np.mean(change)), mean_forward_kl=float(np.mean(kl)))


def verify(inputs, run_directory, output):
    started = time.monotonic()
    inputs, run_directory, output = Path(inputs), Path(run_directory), Path(output)
    if output.exists():
        raise RuntimeError("new verification output required")
    receipt = json.loads((run_directory / "TASK_RECEIPT.json").read_text())
    result_path = run_directory / "RESULTS.json"
    candidates_path = run_directory / "CANDIDATES.npz"
    for name in ("RESULTS.json", "CANDIDATES.npz"):
        actual = run_directory / name
        expected = receipt["outputs"][name]
        if actual.stat().st_size != expected["bytes"] or sha(actual) != expected["sha256"]:
            raise ValueError("downloaded artifact identity mismatch: " + name)
    if sha(inputs) != receipt["frozen_source"]["inputs/INPUTS.npz"]["sha256"]:
        raise ValueError("input identity mismatch")
    with np.load(inputs, allow_pickle=False) as archive:
        data = {key: archive[key].copy() for key in archive.files}
    with np.load(candidates_path, allow_pickle=False) as archive:
        candidates = {key: archive[key].copy() for key in archive.files}
    results = json.loads(result_path.read_text())
    h, p = data["teacher_hidden"].astype(float), data["protection_hidden"].astype(float)
    endpoint = np.vstack((h, p))
    target = np.vstack((h @ data["archived_kappa0_update"], np.zeros((len(p), len(data["writable"])))))
    records = []
    for panel_name, panel in results["panels"].items():
        rows = data["calibration_hidden"].astype(float)
        if panel_name == "development96":
            rows = np.vstack((rows, data["transfer_hidden"]))
        covariance = rows.T @ rows / len(rows)
        for case_name, case in panel["cases"].items():
            diagnostic = case["diagnostics"]
            key = panel_name + "__" + case_name
            if not diagnostic["accepted"]:
                if key in candidates:
                    raise ValueError("rejected case exported an accepted candidate")
                records.append(dict(case=key, accepted=False, status=diagnostic["status"]))
                continue
            update = candidates[key]
            risk = .5 * float(np.sum((rows @ update) ** 2)) / len(rows)
            energy = .5 * float(np.sum(update ** 2))
            eta = diagnostic["risk_multiplier"]
            metric = np.eye(update.shape[0]) + eta * covariance
            full_kkt = np.block([[metric, endpoint.T],
                                 [endpoint, np.zeros((len(endpoint), len(endpoint)))]])
            rhs = np.vstack((np.zeros_like(update), target))
            solution = np.linalg.solve(full_kkt, rhs)
            independent_update, multiplier = solution[:len(update)], solution[len(update):]
            residual = metric @ update + endpoint.T @ multiplier
            dual = (energy + eta * (risk - diagnostic["budget"])
                    + np.sum(multiplier * (endpoint @ update - target))
                    - .5 * np.sum(residual * np.linalg.solve(metric, residual)))
            metric_difference = 0.
            for name in ("teacher", "protection", "calibration", "transfer"):
                independent = panel_metrics(data, name, update)
                for field, value in independent.items():
                    metric_difference = max(metric_difference, abs(value - case["metrics"][name][field]))
            record = dict(case=key, accepted=True, energy=energy, risk=risk,
                          risk_budget=diagnostic["budget"],
                          endpoint_absolute_max=float(np.max(np.abs(endpoint @ update - target))),
                          full_kkt_update_absolute_max=float(np.max(np.abs(update-independent_update))),
                          dual_lower_bound=float(dual), dual_gap=float(energy-dual),
                          metric_absolute_max_difference=metric_difference)
            tolerance = 1e-9 * (1 + energy)
            record["ok"] = bool(record["endpoint_absolute_max"] <= 1e-8
                and record["full_kkt_update_absolute_max"] <= 1e-8
                and abs(energy-diagnostic["energy"]) <= tolerance
                and abs(risk-diagnostic["risk"]) <= 1e-10 * (1 + risk)
                and risk <= diagnostic["budget"] + 1e-10 * (1 + risk)
                and -tolerance <= record["dual_gap"] <= tolerance and metric_difference <= 1e-11)
            records.append(record)
    # Independent full-vocabulary control, including non-writable true labels.
    rng = np.random.default_rng(951221)
    full, shift = rng.normal(size=(9, 7)), rng.normal(size=(9, 2))
    writable, labels = np.array([1, 4]), np.array([0, 1, 2, 3, 4, 5, 6, 0, 6])
    frozen = np.delete(full, writable, axis=1)
    final = full.copy()
    final[:, writable] += shift
    full_nll = log_partition(final) - log_partition(full) - (final-full)[np.arange(9), labels]
    compact_partition = log_partition(np.column_stack((full[:, writable]+shift, log_partition(frozen))))
    label_delta = np.array([shift[i, int(np.flatnonzero(writable == label)[0])]
                            if label in writable else 0. for i, label in enumerate(labels)])
    compact_nll = compact_partition - log_partition(full) - label_delta
    bucket_error = float(np.max(np.abs(compact_nll-full_nll)))
    checked = [r for r in records if r["accepted"]]
    output_data = dict(schema="hepta.pft.colab-independent-original-space-review.v1",
        input_sha256=sha(inputs), result_sha256=sha(result_path), candidates_sha256=sha(candidates_path),
        verifier_sha256=sha(Path(__file__)), source_commit=receipt["source_commit"],
        accepted_cases=len(checked), rejected_cases=len(records)-len(checked), cases=records,
        frozen_bucket_outside_label_control_max_error=bucket_error,
        ok=all(r["ok"] for r in checked) and bucket_error < 1e-12,
        model_calls=0, backprop_calls=0, candidate_refits=0,
        ordinary_float64_checks=True, interval_arithmetic_proof=False,
        wall_seconds=time.monotonic()-started)
    output.write_text(json.dumps(output_data, indent=2, allow_nan=False)+"\n")
    return output_data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--run-directory", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = verify(args.inputs, args.run_directory, args.output)
    print(json.dumps({k: v for k, v in result.items() if k != "cases"}, indent=2))
    raise SystemExit(0 if result["ok"] else 1)
