"""Read-only all-node residual review of the retained N128/N256 arrays."""
import hashlib
import json
import os
import platform
import resource
import sys
import time
from pathlib import Path

import numpy as np
import scipy

ROOT = Path("/tmp/hcsn-b963-local-n512-v2")
HERE = ROOT/"research/hcsn_audit_20261219"
sys.path[:0] = [str(HERE), str(ROOT)]
from coupled_renewal import boundary_at, controller, history_rhs

started = time.perf_counter()
contract = json.loads((HERE/"coupled_n512_completion_v1/completion_contract.json").read_text())
cfg = json.loads((HERE/"coupled_n512_completion_v1/protocol.json").read_text())
for item in contract["fixed_prior_files"]:
    raw = (ROOT/item["path"]).read_bytes()
    if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise ValueError("Saved input identity differs")
folder = ROOT/contract["prior_output_directory"]
p = cfg["parameters"]
results = []
for n in (128, 256):
    row = json.loads((folder/f"negative_flux_feedback_{n}.json").read_text())
    with np.load(folder/f"negative_flux_feedback_{n}.npz", allow_pickle=False) as saved:
        t, j, w = (saved[name].copy() for name in ("times", "flux_nodes", "velocity_nodes"))
    if len(row["nodes"]) != n or not all(np.isfinite(a).all() for a in (t, j, w)):
        raise ValueError("Invalid saved node data")
    nodes = []
    for k in range(1, n+1):
        knots, flux, velocity = t[:k+1], j[:k+1], w[:k+1]
        b = float(boundary_at(t[k], knots, velocity, p["b0"]))
        residual = np.array([j[k]-history_rhs(t[k], knots, flux, velocity, p, cfg["gauss_order"]),
                             w[k]-controller(t[k], b, j[k], p)])
        original = row["nodes"][k-1]
        difference = float(np.max(abs(residual-np.asarray(original["node_residual"]))))
        nodes.append({"node": k, "solver_success_flag": original["solver_success_flag"],
                      "stored_verified": original["verified"],
                      "recomputed_residual": residual.tolist(),
                      "stored_residual": original["node_residual"],
                      "maximum_difference": difference,
                      "equation_gate_passed": bool(np.isfinite(residual).all()
                          and np.max(abs(residual)) <= cfg["acceptance"]["node_equation_residual_absolute"])})
    flagged = [item for item in nodes if not item["solver_success_flag"]]
    results.append({"intervals": n, "nodes": nodes,
        "all_node_residuals_passed": all(item["equation_gate_passed"] for item in nodes),
        "all_stored_verified": all(item["stored_verified"] for item in nodes),
        "maximum_recomputed_residual": max(max(abs(value) for value in item["recomputed_residual"]) for item in nodes),
        "maximum_difference_from_stored": max(item["maximum_difference"] for item in nodes),
        "false_flag_nodes": [item["node"] for item in flagged],
        "false_flags_all_residuals_passed": all(item["equation_gate_passed"] for item in flagged),
        "false_flag_maximum_recomputed_residual": max((max(abs(value) for value in item["recomputed_residual"]) for item in flagged), default=0.0)})
report = {"schema": "hcsn.coupled.prior-grid-all-node-review.v2",
    "fixed_source_ref": "c39e61013e33c9b4ede12435366e42bb2353e34b",
    "source_manifest_sha256": "6709bfaf1a34a2fef4bfe783214fb7d4b776fe3400584ec707aa7779d4c7a416",
    "review_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
    "cpu_affinity": sorted(os.sched_getaffinity(0)),
    "address_space_limit_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
    "input_files": contract["fixed_prior_files"], "grids": results,
    "all_node_residuals_passed": all(row["all_node_residuals_passed"] for row in results),
    "nodes_recomputed": sum(row["intervals"] for row in results), "new_grid_solves": 0,
    "review_elapsed_seconds": time.perf_counter()-started,
    "limits": ["Reevaluates original Gauss24 node equations from saved arrays; no nonlinear solve is run.",
               "Local runtime differs from the original producer and is recorded explicitly.",
               "This is not interval arithmetic or a continuous-residual supremum validation.",
               "Original remote timeout and local V1 scientific failure remain unchanged."]}
target = HERE/"coupled_local_reviews/PRIOR_NODE_REVIEW_V2.json"
with target.open("x") as stream:
    json.dump(report, stream, indent=2, allow_nan=False)
    stream.write("\n")
print(json.dumps({"passed": report["all_node_residuals_passed"], "nodes_recomputed": report["nodes_recomputed"],
    "new_grid_solves": 0, "elapsed_seconds": report["review_elapsed_seconds"],
    "grids": [{key: row[key] for key in ("intervals", "maximum_recomputed_residual",
        "maximum_difference_from_stored", "false_flag_nodes",
        "false_flags_all_residuals_passed", "false_flag_maximum_recomputed_residual")} for row in results]}))
