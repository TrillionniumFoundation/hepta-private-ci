"""Bounded floating nomination only: at most two common quadratic candidates."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time

INPUT_SHA = "1cb114688ecd71c7aa5a82cb795e251392f834b6ef50c56d3cffab6b86881860"
P_DENOMINATOR = 1 << 40
Q_DENOMINATOR = 1 << 32
MAX_DOUBLINGS = 20


def generate(path):
    started_cpu, started_wall = time.process_time(), time.perf_counter()
    import numpy as np

    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != INPUT_SHA:
        raise ValueError("frozen input artifact differs")
    document = json.loads(raw)
    scale = int(document["interval_denominator"])
    midpoint = lambda matrix: np.array([[(int(lo) + int(hi)) / (2 * scale)
                                        for lo, hi in row] for row in matrix])
    a = midpoint(document["passive_A_enclosure"])
    ap = midpoint(document["passive_A_prime_enclosure"])
    real = lambda value: int(value["numerator"]) / int(value["denominator"])
    state = np.array([real(value) for value in document["state"]])
    beta = ap @ state
    matrices, radii = [], []
    for cell in document["cells"]:
        c = np.array([real(value) for value in cell["c"]])
        j = a + np.outer(beta, c)
        reduced = j[:27, :27] - j[:27, 27, None]
        matrices.append(reduced)
        radii.append({"cell_id": cell["id"],
                      "radius_estimate": float(np.max(np.abs(np.linalg.eigvals(reduced))))})
    candidates = []
    gate = max(record["radius_estimate"] for record in radii) < 1
    centers = (("mean_of_48_points", np.mean(matrices, axis=0)),
               ("fixed_passive_A0", a[:27, :27] - a[:27, 27, None]))
    if gate:
        for label, center in centers:
            candidate_started_cpu, candidate_started_wall = time.process_time(), time.perf_counter()
            record = {"center": label, "q": None, "nominated": False,
                      "center_radius_estimate": float(np.max(np.abs(np.linalg.eigvals(center))))}
            if record["center_radius_estimate"] >= 1:
                record["reason"] = "floating_center_spectral_gate_not_passed"
                candidates.append(record)
                continue
            p, power, horizon = np.eye(27), center.copy(), 1
            for iteration in range(MAX_DOUBLINGS):
                p = p + power.T @ p @ power
                power = power @ power
                horizon *= 2
                residual = float(np.linalg.norm(p - center.T @ p @ center - np.eye(27), ord=np.inf))
                relative = residual / max(1.0, float(np.linalg.norm(p, ord=np.inf)))
                if relative <= 1e-12:
                    break
            p = (p + p.T) / 2
            record.update(doublings=iteration + 1, finite_gramian_horizon=horizon,
                          lyapunov_relative_residual_estimate=relative)
            p = p / float(np.max(np.diag(p)))
            integers = [[int(round(float(p[i, j]) * P_DENOMINATOR)) for j in range(27)]
                        for i in range(27)]
            record["P_numerators"] = integers
            record["P_denominator"] = P_DENOMINATOR
            quantized = np.array(integers, dtype=float) / P_DENOMINATOR
            record["P_eigenvalue_estimates"] = [float(value) for value in np.linalg.eigvalsh(quantized)]
            try:
                w = np.linalg.cholesky(quantized).T
                factors = []
                for cell, matrix in zip(document["cells"], matrices):
                    whitened = np.linalg.solve(w.T, (w @ matrix).T).T
                    factors.append({"cell_id": cell["id"],
                                    "factor_estimate": float(np.linalg.norm(whitened, ord=2))})
                maximum = max(item["factor_estimate"] for item in factors)
                record["factor_estimates"] = factors
                record["maximum_factor_estimate"] = maximum
                if maximum < 1:
                    q_numerator = math.ceil((1 + maximum) / 2 * Q_DENOMINATOR)
                    if q_numerator < Q_DENOMINATOR:
                        record.update(q={"numerator": str(q_numerator),
                                         "denominator": str(Q_DENOMINATOR)}, nominated=True,
                                      reason="floating_common_factor_below_one; exact_verification_required")
                    else:
                        record["reason"] = "fixed_q_quantization_has_no_strict_margin"
                else:
                    record["reason"] = "this_candidate_has_no_floating_common_contraction_nomination"
            except np.linalg.LinAlgError as error:
                record["reason"] = "floating_factorization_failed: " + str(error)
            record["cost"] = {"self_cpu_seconds": time.process_time() - candidate_started_cpu,
                              "wall_seconds": time.perf_counter() - candidate_started_wall}
            candidates.append(record)
            if record["nominated"]:
                break
    return {"schema": "hepta.cell-r12.hcsn-quadratic-nominations.v1",
            "input_sha256": INPUT_SHA,
            "nomination_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "coordinates": "B=[e0-e27,...,e26-e27], E=[I27,0], R=E J B on Z",
            "maximum_candidates": 2, "maximum_gramian_doublings": MAX_DOUBLINGS,
            "spectral_gate_passed": gate, "point_radius_estimates": radii,
            "candidates": candidates, "certificate_decision": False,
            "geometry_evaluations": 0, "network_forwards": 0, "fits": 0,
            "runtime": {"python": sys.version, "numpy": np.__version__},
            "cost": {"self_cpu_seconds": time.process_time() - started_cpu,
                     "wall_seconds": time.perf_counter() - started_wall,
                     "scope": "This nomination invocation including NumPy import and all finite candidates; no exact proof decision."}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("create-only nomination output already exists")
    result = generate(args.input)
    data = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with args.output.open("xb") as stream:
        stream.write(data)
    print(json.dumps({"sha256": hashlib.sha256(data).hexdigest(),
                      "spectral_radius_range": [min(x["radius_estimate"] for x in result["point_radius_estimates"]),
                                                max(x["radius_estimate"] for x in result["point_radius_estimates"])],
                      "candidates": [{key: value for key, value in candidate.items()
                                      if key in ("center", "nominated", "reason", "q", "maximum_factor_estimate")}
                                     for candidate in result["candidates"]], "cost": result["cost"]}))


if __name__ == "__main__":
    main()
