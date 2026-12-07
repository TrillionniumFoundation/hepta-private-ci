"""Finite numerical LP search. Its outputs have no continuous-domain proof status."""
import argparse
import json
import platform
import resource
import time
import traceback
from pathlib import Path

import contract as C


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--tables", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    import numpy as np
    import scipy
    from scipy.optimize import linprog

    expected_runtime = json.loads((Path(__file__).resolve().parent / "PINS.json").read_text())["expected_numeric_runtime"]
    actual_runtime = {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}
    C.create_json(output / "NUMERIC_RUNTIME.json", {"expected": expected_runtime, "actual": actual_runtime})
    C.require(actual_runtime == expected_runtime, "numeric runtime differs from frozen versions")

    physical, force, reset, cells, dedup = C.read_inputs(args.tables)
    p = {k: float(v) for k, v in physical.items()}
    force = np.array([float(v) for v in force])
    reset = np.array([float(v) for v in reset])

    def bernoulli(z):
        small = np.abs(z) < 1e-4
        b, derivative = np.empty_like(z), np.empty_like(z)
        x = z[small]
        b[small] = 1 - x / 2 + x**2 / 12 - x**4 / 720 + x**6 / 30240
        derivative[small] = -.5 + x / 6 - x**3 / 180 + x**5 / 5040
        x = z[~small]
        em1 = np.expm1(x)
        b[~small] = x / em1
        derivative[~small] = (em1 - x * np.exp(x)) / em1**2
        return b, derivative

    def geometry(u):
        pe = (p["reference"] - p["diffusion"] / p["top"] * u - force) * p["dx"] / p["diffusion"]
        bu, bpu = bernoulli(-pe)
        bd, bpd = bernoulli(pe)
        scale = p["diffusion"] / p["dx"]**2
        kappa = p["diffusion"] / (p["dx"] * p["top"])
        up, down = scale * bu, scale * bd
        upp, downp = kappa * bpu, -kappa * bpd
        up[-1], upp[-1] = 0, 0
        q = -np.diag(up + down) + np.diag(up[:-1], -1) + np.diag(down[1:], 1)
        qp = -np.diag(upp + downp) + np.diag(upp[:-1], -1) + np.diag(downp[1:], 1)
        r = np.linalg.solve(np.eye(26) - p["dt"] * q, np.eye(26))
        rp = p["dt"] * (r @ qp @ r)
        a, ap = np.zeros((28, 28)), np.zeros((28, 28))
        a[:26, :26], a[:26, 26], a[26, 27] = r, reset, 1
        a[27, :26] = p["dt"] * down[0] * r[0]
        ap[:26, :26] = rp
        ap[27, :26] = p["dt"] * (downp[0] * r[0] + down[0] * rp[0])
        C.require(np.isfinite(a).all() and np.isfinite(ap).all(), "nonfinite numerical geometry")
        return a, ap, 1 - (u / 30)**2

    geometries = [geometry(float(u)) for u in C.ANCHORS]
    projected = []
    for order in C.PATHS:
        pairs = []
        for a, ap, gain in geometries:
            pa = np.cumsum(a[list(order)], axis=0)[:27]
            pap = np.cumsum(ap[list(order)], axis=0)[:27]
            pairs.append((pa[:, list(order[:-1])] - pa[:, list(order[1:])], pap, gain))
        projected.append(pairs)
    candidates, calls = [], 0
    with (output / "SEARCH.jsonl").open("x") as log:
        for cell in cells:
            c = np.array([float(v) for v in cell["c"]])
            for path_index, order in enumerate(C.PATHS):
                d = c[list(order[:-1])] - c[list(order[1:])]
                h = np.array([base[None, :, :] + gain * pap.T[:, :, None] * d[None, None, :]
                              for base, pap, gain in projected[path_index]])
                absolute = np.abs(h)
                rows = absolute.transpose(0, 1, 3, 2).reshape(-1, 27)
                columns = np.arange(len(rows)) % 27
                chosen, chosen_q, source = None, None, "uniform_fallback"
                for bits in C.LP_Q_BITS:
                    if time.monotonic() - started >= C.SEARCH_SECONDS:
                        C.log_line(log, {"cell": cell["id"], "path": path_index,
                                         "event": "search_wall_cap", "next_q_bits": bits})
                        break
                    matrix = rows.copy()
                    matrix[np.arange(len(rows)), columns] -= 1 - 2.0**-bits
                    then = time.monotonic()
                    calls += 1
                    receipt = {"cell": cell["id"], "path": path_index, "q_bits": bits,
                               "call_index": calls, "constraints": len(rows), "variables": 27}
                    try:
                        result = linprog(np.ones(27), A_ub=matrix, b_ub=np.zeros(len(rows)),
                                         bounds=[(1, C.WEIGHT_MAX)] * 27, method="highs-ds",
                                         options={"time_limit": C.LP_SECONDS, "maxiter": C.LP_MAX_ITER,
                                                  "primal_feasibility_tolerance": 1e-9,
                                                  "dual_feasibility_tolerance": 1e-9})
                        valid_x = result.x is not None and np.isfinite(result.x).all()
                        receipt.update(status=int(result.status), success=bool(result.success),
                                       message=str(result.message), nit=int(result.nit),
                                       raw_weights=result.x.tolist() if valid_x else None)
                        if result.success and valid_x and np.all(result.x >= 1 - 1e-5) and np.all(result.x <= C.WEIGHT_MAX + 1e-5):
                            chosen = [max(1 << C.WEIGHT_BITS, min(C.WEIGHT_MAX << C.WEIGHT_BITS,
                                      int(np.floor(v * (1 << C.WEIGHT_BITS) + .5)))) for v in result.x]
                            chosen_q, source = bits, "first_numerical_lp_success"
                    except Exception as error:
                        receipt.update(error=repr(error), traceback=traceback.format_exc())
                    receipt["wall_seconds"] = time.monotonic() - then
                    C.log_line(log, receipt)
                    if chosen is not None:
                        break
                if chosen is None:
                    chosen = [1 << C.WEIGHT_BITS] * 27
                weights = np.array(chosen, dtype=np.float64)
                norms = np.einsum("ukij,i->ukj", absolute, weights) / weights[None, None, :]
                witnesses = []
                for anchor_index in range(9):
                    flat_index = int(np.argmax(norms[anchor_index]))
                    vertex, column = divmod(flat_index, 27)
                    witnesses.append({"anchor_index": anchor_index, "vertex": vertex, "column": column,
                                      "ordinary_float_norm": float(norms[anchor_index, vertex, column])})
                candidates.append({"id": f"{cell['id']}_path{path_index}", "cell_id": cell["id"],
                                   "path_index": path_index, "order": list(order), "source": source,
                                   "selected_lp_q_bits": chosen_q, "weight_numerators": chosen,
                                   "weight_denominator": 1 << C.WEIGHT_BITS, "witnesses": witnesses,
                                   "sampled_max_norm_diagnostic": float(np.max(norms)),
                                   "sampled_pass_is_not_a_certificate": True})
    usage = resource.getrusage(resource.RUSAGE_SELF)
    C.create_json(output / "PROPOSALS.json", {"schema": "hepta.hcsn.signed-self-proposals.v1",
                  "tables_sha256": C.TABLE_SHA256, "parents": dedup, "unique_self_blocks": 48,
                  "paths": [list(x) for x in C.PATHS], "cert_q": C.ratio(C.CERT_Q),
                  "candidates": candidates, "lp_calls": calls, "numeric_geometry_evaluations": 9,
                  "numeric_vertex_path_matrices": 9 * 28 * len(candidates),
                  "wall_seconds_including_numeric_imports": time.monotonic() - started,
                  "cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
                  "numpy": np.__version__, "scipy": scipy.__version__,
                  "network_forwards": 0, "fits": 0, "fresh_episodes": 0})


if __name__ == "__main__":
    main()
