"""Synthetic cloud validation; no model-quality or training-speedup claim."""

import argparse
from dataclasses import asdict
import hashlib
import io
import json
import pathlib
import platform
import time
import unittest

import numpy as np

from ce_ray import Ray, RayCell, RayObjective, minimize_ray


def run(output):
    started = time.perf_counter()
    directory = pathlib.Path(__file__).resolve().parent
    pins = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
            for name in ("ce_ray.py", "test_ce_ray.py", pathlib.Path(__file__).name)}
    log = io.StringIO()
    suite = unittest.defaultTestLoader.discover(str(directory), pattern="test_ce_ray.py")
    validation = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    if not validation.wasSuccessful():
        raise RuntimeError(log.getvalue())
    rng = np.random.default_rng(20261219)
    n, m, d, c, vocabulary = 257, 129, 128, 846, 50304
    h = rng.normal(size=(n, d)) / np.sqrt(d)
    protected = rng.normal(size=(m, d)) / np.sqrt(d)
    selected_parent = rng.normal(scale=0.2, size=(n, c))
    tail = np.log(vocabulary - c) + rng.normal(scale=0.1, size=n)
    labels = rng.integers(0, c, size=n)
    labels[::2] = rng.integers(c, vocabulary, size=len(labels[::2]))
    target_parent = rng.normal(scale=0.1, size=n)
    inside = labels < c
    target_parent[inside] = selected_parent[np.flatnonzero(inside), labels[inside]]
    mask = (labels[:, None] == np.arange(c)[None, :]).astype(float)
    parent_den = np.exp(selected_parent - tail[:, None]).sum(axis=1) + 1
    parent_probs = np.exp(selected_parent - tail[:, None]) / parent_den[:, None]
    direction = -20 * (h.T @ (parent_probs - mask)) / n
    base = rng.normal(scale=0.0001, size=(d, c))
    beta, ridge = 16.0, 0.001
    v = h @ direction
    pd = protected @ direction
    kappa = ridge * np.sum(direction * direction) + beta * np.sum(pd * pd) / m
    alphas = [0.0, 0.1, 0.25, 0.5, 0.75, 1.0]

    def dense_oracle(alpha):
        delta = base + alpha * direction
        change, preservation = h @ delta, protected @ delta
        selected = selected_parent + change
        peak = np.maximum(selected.max(axis=1), tail)
        weights, tail_weight = np.exp(selected - peak[:, None]), np.exp(tail - peak)
        denominator = weights.sum(axis=1) + tail_weight
        probabilities = weights / denominator[:, None]
        target = target_parent + (change * mask).sum(axis=1)
        value = np.mean(peak - target + np.log(denominator))
        value += beta * np.sum(preservation * preservation) / (2 * m)
        value += ridge * np.sum(delta * delta) / 2
        gradient = (h.T @ (probabilities - mask)) / n
        gradient += beta * (protected.T @ preservation) / m + ridge * delta
        mean = (probabilities * v).sum(axis=1)
        variance = (probabilities * (v - mean[:, None]) ** 2).sum(axis=1)
        variance += tail_weight / denominator * mean * mean
        return np.array([value, np.sum(gradient * direction), kappa + variance.mean()])

    oracle_started = time.perf_counter()
    oracle = np.stack([dense_oracle(a) for a in alphas])
    oracle_seconds = time.perf_counter() - oracle_started
    rows = []
    for owners in (1, 2, 4, 8):
        tick = time.perf_counter()
        ray = Ray(direction, np.arange(c), base=base)
        cells = []
        for training_rows, protection_rows in zip(np.array_split(np.arange(n), owners),
                                                  np.array_split(np.arange(m), owners)):
            cells.append(RayCell.from_compressed(ray, h[training_rows], selected_parent[training_rows],
                tail[training_rows], target_parent[training_rows], labels[training_rows],
                protected[protection_rows], vocabulary))
        objective = RayObjective(cells, beta=beta, ridge=ridge)
        setup_seconds = time.perf_counter() - tick
        tick = time.perf_counter()
        evaluations = [objective.evaluate(a) for a in alphas]
        evaluation_seconds = time.perf_counter() - tick
        values = np.array([[r.value, r.derivative, r.curvature] for r in evaluations])
        error = np.max(np.abs(values - oracle), axis=0)
        if not np.all(error <= 1e-10):
            raise AssertionError((owners, error.tolist()))
        tick = time.perf_counter()
        minimum = minimize_ray(objective, 0.0, 1.0, x_tolerance=1e-12,
                               gap_tolerance=1e-14, max_iterations=128)
        if not minimum.numerical_converged:
            raise AssertionError(asdict(minimum))
        rows.append({"logical_owners": owners, "rows": [x.n for x in cells],
            "protection_rows": [x.m for x in cells], "maximum_absolute_error": error.tolist(),
            "projection_setup_seconds": setup_seconds, "six_evaluations_seconds": evaluation_seconds,
            "minimization_seconds": time.perf_counter() - tick, "minimum": asdict(minimum)})
    difference = max(abs(r["minimum"]["alpha"] - rows[0]["minimum"]["alpha"]) for r in rows)
    if difference > 1e-10:
        raise AssertionError(difference)
    result = {"schema": "hepta.pft.cloud-projection-check.v1", "complete": True,
        "source_pins": pins, "seed": 20261219, "data": "synthetic compressed full-vocabulary observations",
        "dimensions": {"training_rows": n, "protection_rows": m, "features": d,
                       "writable_classes": c, "complete_vocabulary": vocabulary},
        "unit_tests": {"run": validation.testsRun, "failures": len(validation.failures),
                       "errors": len(validation.errors), "log": log.getvalue()},
        "partitions": rows, "partition_alpha_max_difference": difference,
        "independent_matrix_oracle_seconds": oracle_seconds,
        "wall_seconds_before_serialization": time.perf_counter() - started,
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "new_model_forwards": 0, "physical_multi_host_execution": False,
        "model_quality_measured": False, "training_speedup_established": False}
    pathlib.Path(output).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"complete": True, "unit_tests": validation.testsRun,
                      "partition_alpha_max_difference": difference, "output": str(output)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="CLOUD_PROJECTION_CHECK.json")
    run(parser.parse_args().out)
