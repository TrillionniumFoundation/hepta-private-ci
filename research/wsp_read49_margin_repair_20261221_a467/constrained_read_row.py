"""Frozen 49-coordinate READ-row feasibility repair and dual-gradient controls.

The primary algorithm solves a convex minimum-norm parameter problem. Its
numerical optimizer uses analytic derivatives of that parameter problem; it is
not described as a derivative-free solver or a full-network training result.
All worlds are previously exposed. No live model is modified.
"""
from pathlib import Path
from fractions import Fraction as F
import argparse
import copy
import gzip
import hashlib
import json
import os
import sys
import time

import numpy as np
import scipy
from scipy.optimize import LinearConstraint, linprog, minimize, nnls


def pin(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    raw = Path(path).read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(path)


def dependencies(root):
    paths = [root / "margin_common.py", root / "../src/pinned_io.py", root / "../src/bounded_arithmetic.py"]
    paths += sorted((root / "pinned_source").rglob("*.py"))
    paths += [root / "INPUT_MANIFEST.json", root / "fit/CONSTRAINTS.json.gz",
              root / "fit/READ_PRESERVATION_CONSTRAINTS.json.gz", root / "fit/SEALED_PARAMETERS.json"]
    return {str(path.relative_to(root)): pin(path) for path in paths}


def freeze(root, output):
    protocol = {
        "schema": "hepta.read-row-minimum-norm.v1",
        "parent": "saved direct_joint196",
        "source_sha256": pin(__file__)["sha256"],
        "inputs": dependencies(root),
        "support": "Exactly the preceding frozen 362 WAIT and 88 preserve-READ development rows",
        "editable": "network.w2[1,:] and network.b2[1], exactly 49 READ coordinates",
        "frozen": "All other parameters and saved H48 representation",
        "problem": "minimize 0.5*dot(delta,delta), subject to A@delta<=b; admit only within incremental L2 radius rho",
        "radius": "same previous read_bias_radius, incremental around joint; not the old full196 norm ball",
        "A": "+[H48,1] for WAIT inequalities, -[H48,1] for preserve-READ inequalities",
        "b": "nextafter(float(exact_bound),-inf)-1e-8; all bounds derived before fit",
        "primary": {"feasibility": "HiGHS linprog c=0 with coordinate bounds [-rho,rho]", "solver": "SLSQP minimum norm", "ftol": 1e-14, "maxiter": 2000},
        "controls": {"algorithm": "projected gradient on the identical QP dual", "initial_multipliers": 0,
                     "step": "1/largest_eigenvalue(A.T@A)", "steps": [20, 500, 2000]},
        "comparison_scope": "Numerical QP versus dual-gradient convergence on the same parameter problem; not full-network BP training",
        "selection": "Retain every frozen arm; no evaluation-result selection or retry",
        "actual_forward_gate": "All 450 margins must hold after F64 serialization; frozen outputs must be byte-identical",
        "quality_gate": "Separate full305-world retrospective value/CVaR evaluation required; margin feasibility alone is insufficient",
        "previously_exposed_worlds": 305, "independent_holdout": False,
        "model_backpropagation_steps": 0, "production_write": False,
        "numpy": np.__version__, "scipy": scipy.__version__,
    }
    write(output / "PROTOCOL.json", protocol)
    print(json.dumps({"frozen": pin(output / "PROTOCOL.json")}), flush=True)


def run(root, archive, output, expected):
    started, cpu = time.monotonic(), time.process_time()
    protocol = read(output / "PROTOCOL.json")
    if pin(output / "PROTOCOL.json")["sha256"] != expected or protocol["source_sha256"] != pin(__file__)["sha256"]:
        raise ValueError("protocol/source changed")
    if protocol["inputs"] != dependencies(root):
        raise ValueError("pinned dependencies changed")
    sys.path.insert(0, str(root))
    import margin_common as mc
    manifest = read(root / "INPUT_MANIFEST.json")
    reader = mc.Reader(archive, manifest)
    model, theta, _, interfaces = mc.heads(reader)
    parent_network = mc.network(theta)
    wait = read(root / "fit/CONSTRAINTS.json.gz")
    keep = read(root / "fit/READ_PRESERVATION_CONSTRAINTS.json.gz")
    if (len(wait), len(keep)) != (362, 88):
        raise ValueError("frozen support count changed")
    rows = [{**row, "role": role} for role, source in (("WAIT", wait), ("READ", keep)) for row in source]
    cases = {case["output_name"]: case for case in manifest["cases"]}
    by_world = {}
    for index, row in enumerate(rows):
        by_world.setdefault(row["world"], []).append(index)
    h = np.empty((len(rows), 48), dtype=np.float64)
    for name, indices in by_world.items():
        case = cases[name]
        if not case["fit"] or case["group"] != "development177":
            raise ValueError("nondevelopment fitting row")
        reader.clear_world_cache()
        matrix = mc.array(reader, case["hidden"], (case["states"], 48))
        for i in indices:
            h[i] = matrix[rows[i]["state"]]
    features = np.c_[h, np.ones(len(rows))]
    signs = np.asarray([1 if row["role"] == "WAIT" else -1 for row in rows])
    a = features * signs[:, None]
    exact_b = [-F(row["v"]) if row["role"] == "WAIT" else -F(row["lower_bound"]) for row in rows]
    b = np.nextafter(np.asarray([float(value) for value in exact_b]), -np.inf) - 1e-8
    rho = read(root / "fit/SEALED_PARAMETERS.json")["read_bias_radius"]
    work = output / "fit"
    work.mkdir(exist_ok=False)
    write(work / "A.f64le", a.astype("<f8").tobytes())
    write(work / "b.f64le", b.astype("<f8").tobytes())
    write(work / "ROWS.json", rows)
    parent_outputs = [interfaces.cached_head(parent_network, x) for x in h]
    deltas, costs, qp_detail = {}, {}, {}
    begin = time.process_time()
    feasible = linprog(np.zeros(49), A_ub=a, b_ub=b, bounds=[(-rho, rho)] * 49, method="highs")
    qp_detail["linprog"] = {"success": bool(feasible.success), "status": int(feasible.status), "message": str(feasible.message)}
    if feasible.success:
        solved = minimize(lambda x: .5 * float(x @ x), feasible.x, jac=lambda x: x,
                          constraints=LinearConstraint(a, -np.inf, b), method="SLSQP",
                          options={"ftol": 1e-14, "maxiter": 2000})
        delta = np.asarray(solved.x)
        deltas["minimum_norm_qp49"] = delta
        qp_detail["slsqp"] = {"success": bool(solved.success), "message": str(solved.message),
                              "iterations": int(solved.nit), "maximum_constraint_residual": float(np.max(a @ delta - b)),
                              "l2": float(np.linalg.norm(delta))}
        active = np.abs(a @ delta - b) <= 1e-7
        try:
            lam, residual = nnls(a[active].T, -delta, maxiter=5000)
            dual_value = -.5 * float(np.linalg.norm(a[active].T @ lam) ** 2) - float(b[active] @ lam)
            qp_detail["kkt"] = {"active": int(active.sum()), "stationarity_l2": float(residual),
                                 "dual_value": dual_value, "primal_value": .5 * float(delta @ delta),
                                 "duality_gap": .5 * float(delta @ delta) - dual_value,
                                 "maximum_complementarity": float(np.max(np.abs(lam * (a[active] @ delta - b[active])))) if len(lam) else 0.}
        except Exception as error:
            qp_detail["kkt_unavailable"] = {"type": type(error).__name__, "message": str(error)}
    costs["minimum_norm_qp49"] = {"CPU_seconds": time.process_time() - begin, "model_gradient_steps": 0}
    gram = a.T @ a
    lipschitz = float(np.linalg.eigvalsh(gram)[-1])
    if lipschitz <= 0 or not np.isfinite(lipschitz):
        raise ValueError("invalid dual gradient step")
    multiplier = np.zeros(len(rows))
    begin = time.process_time()
    trajectory = []
    for step in range(1, 2001):
        gradient = b + a @ (a.T @ multiplier)
        multiplier = np.maximum(0., multiplier - gradient / lipschitz)
        if step in (20, 500, 2000):
            delta = -a.T @ multiplier
            arm = f"dual_gradient{step}_read49"
            deltas[arm] = delta.copy()
            costs[arm] = {"CPU_seconds_cumulative": time.process_time() - begin, "dual_gradient_steps": step,
                          "model_backpropagation_steps": 0}
            trajectory.append({"step": step, "maximum_constraint_residual": float(np.max(a @ delta-b)),
                               "l2": float(np.linalg.norm(delta)), "dual_value": -.5 * float(delta@delta)-float(b@multiplier)})
    sealed = {}
    for arm, delta in deltas.items():
        new = theta.copy()
        new[1] += delta
        actual_delta = new[1] - theta[1]
        net = mc.network(new)
        failures = {"WAIT": [], "READ": []}
        max_violation = F(0)
        frozen_output_differences = 0
        for i, (hidden, row) in enumerate(zip(h, rows)):
            out = interfaces.cached_head(net, hidden)
            frozen_output_differences += np.count_nonzero(out[[0, 2, 3]].view(np.uint64) != parent_outputs[i][[0, 2, 3]].view(np.uint64))
            residual = (F(float(out[1])) - F(row["wait_score"]) if row["role"] == "WAIT"
                        else F(row["max_other_score"]) - F(float(out[1]))) + F(row["margin"])
            max_violation = max(max_violation, residual)
            if residual > 0:
                failures[row["role"]].append(i)
        if np.any(new[[0, 2, 3]].view(np.uint64) != theta[[0, 2, 3]].view(np.uint64)):
            raise ValueError("edit escaped READ row")
        model_new = copy.deepcopy(model)
        model_new["network"]["w2"][1] = new[1, :48].tolist()
        model_new["network"]["b2"][1] = float(new[1, 48])
        parameters = write(work / arm / "THETA.f64le", new.astype("<f8").tobytes())
        model_pin = write(work / arm / "MODEL.json", model_new)
        info = {"parameters": parameters, "model": model_pin, "changed_parameter_words": int(np.count_nonzero(new.view(np.uint64) != theta.view(np.uint64))),
                "incremental_l2": float(np.linalg.norm(actual_delta)), "radius": rho,
                "WAIT_margin_violations": len(failures["WAIT"]), "READ_margin_violations": len(failures["READ"]),
                "maximum_actual_margin_violation": {"exact": str(max_violation), "display": float(max_violation)},
                "frozen_output_word_differences": int(frozen_output_differences),
                "parameter_feasible": not any(failures.values()) and frozen_output_differences == 0 and float(np.linalg.norm(actual_delta)) <= rho,
                "quality_admission": False, "full_world_evaluation_required": True}
        write(work / arm / "RESULT.json", info)
        write(work / arm / "VIOLATIONS.json", failures)
        sealed[arm] = info
    reader.assert_stable()
    write(work / "READ_INPUTS.json", sorted(reader.read_files))
    reader.close()
    result = {"protocol": pin(output / "PROTOCOL.json"), "rows": len(rows), "editable_coordinates": 49,
              "qp_detail": qp_detail, "dual_gradient_trajectory": trajectory, "lipschitz": lipschitz,
              "arms": sealed, "costs": costs, "cached_head_forward_calls": len(rows) * (1 + len(deltas)),
              "CPU_seconds": time.process_time()-cpu, "wall_seconds": time.monotonic()-started,
              "all_worlds_previously_exposed": True, "production_write": False}
    write(work / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("freeze", "run"))
    parser.add_argument("--dependency-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--archive")
    parser.add_argument("--protocol-sha256")
    args = parser.parse_args()
    if args.phase == "freeze":
        freeze(args.dependency_root.resolve(), args.output.resolve())
    else:
        run(args.dependency_root.resolve(), args.archive, args.output.resolve(), args.protocol_sha256)
