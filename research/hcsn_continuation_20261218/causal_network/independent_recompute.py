"""Audit the saved causal-network experiment without importing its solver."""

import hashlib
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[1]
RESULTS = HERE / "results/run_v1"


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def maximum(value):
    return float(np.max(np.abs(value)))


def main():
    protocol = json.loads((HERE / "protocol_v1.json").read_text())
    summary = json.loads((RESULTS / "summary.json").read_text())
    records = {r["name"]: json.loads((RESULTS / r["file"]).read_text())
               for r in summary["records"]}
    audited, errors = [], {"cold_fd": [], "chain_forward": [], "chain_gradient": [], "permutation": []}
    components, checkpoint_details = 0, []
    for name, row in records.items():
        detail = {"name": name, "stored_passed": row["passed"]}
        if name.startswith("cold_fd_"):
            fd = (np.array(row["objective_plus"]) - row["objective_minus"]) / (2 * row["epsilon"])
            ad = np.array(row["analytic"])
            difference = abs(fd-ad)
            error = maximum(difference)
            allowed = protocol["gradient_absolute_tolerance"] + protocol["gradient_relative_tolerance"] * abs(fd)
            passed = bool(np.all(difference <= allowed) and np.array_equal(fd, row["numeric"]))
            passed = passed and error == row["maximum_error"]
            components += len(fd)
            detail.update(maximum_error=error, scalar_comparisons=len(fd))
            detail["group_maximum_errors"] = {group: maximum(difference[start:end]) for group, start, end in (
                ("boundary_weights", 0, 4), ("flux_weights", 4, 8), ("input_weights", 8, 12),
                ("bias", 12, 14), ("physical", 14, 22), ("initial_boundary", 22, 24), ("inputs", 24, len(fd)))}
            errors["cold_fd"].append(error)
        elif name.startswith("checkpoint_chain_"):
            steps = int(name.rsplit("_", 1)[1])
            forward = maximum(np.array(row["whole_intensity"]) - row["joined_intensity"])
            gradient = maximum(np.array(row["analytic"]) - row["split"])
            passed = forward <= protocol["forward_absolute_tolerance"] and gradient <= protocol["chain_absolute_tolerance"]
            passed = passed and forward == row["forward_error"] and gradient == row["gradient_error"]
            checkpoint = json.loads(row["checkpoint"])
            models = []
            profile = {k: protocol[k] for k in ("refractory", "nodes", "cutoff", "mass_tolerance")}
            profile.update(dt=protocol["horizon"]/steps, max_steps=64, array_budget_bytes=64*1024*1024)
            for values in protocol["physical"]:
                physics = dict(zip(("initial_margin", "reset_margin", "drift", "sigma"), values))
                models.append(digest({"schema": "hcsn.aggregate-stream.v1", "profile": profile, "physical": physics}))
            identity = {k: protocol[k] for k in ("boundary_weights", "flux_weights", "input_weights", "bias", "velocity", "anchors", "scales")}
            identity.update(models=models, schema="hcsn-causal-boundary-flux-v1",
                            forward_source=hashlib.sha256((HERE/"model.py").read_bytes()).hexdigest())
            controller_identity_matches = digest(identity) == checkpoint["network"]
            raw_j = np.vstack((np.zeros((1, len(models))), np.array(row["whole_intensity"])))
            cut = row["cut"]
            d = round(protocol["refractory"]/profile["dt"])
            original_b = records[f"permutation_{steps}"]["original_boundary"]
            cell_checks = []
            for i, encoded in enumerate(checkpoint["cells"]):
                payload = json.loads(encoded)
                state = payload["body"]["state"]
                q = np.array([raw_j[k, i] if k>=0 else 0. for k in range(cut-d, cut+1)])
                count = float(np.trapezoid(raw_j[:cut+1, i], dx=profile["dt"]))
                density = np.array(state["density"])
                cell_ok = (digest(payload["body"]) == payload["sha256"]
                           and payload["body"]["model_id"] == models[i]
                           and state["step"] == cut and len(density) == protocol["nodes"]
                           and np.isfinite(density).all() and np.all(density >= 0)
                           and maximum(np.array(state["queue"])-q) <= protocol["forward_absolute_tolerance"]
                           and abs(state["count"]-count) <= protocol["forward_absolute_tolerance"]
                           and state["boundary"] == original_b[cut-1][i])
                cell_checks.append(bool(cell_ok))
            passed = passed and controller_identity_matches and all(cell_checks)
            detail.update(forward_error=forward, gradient_error=gradient,
                          controller_identity_matches=controller_identity_matches,
                          checkpoint_cells_passed=cell_checks)
            checkpoint_details.append({"steps": steps, "cut": cut, "controller_identity_matches": controller_identity_matches,
                                       "cells_passed": cell_checks, "scope": "Density shape/positivity checked; no independent saved seam-density oracle."})
            errors["chain_forward"].append(forward)
            errors["chain_gradient"].append(gradient)
        elif name.startswith("detached_message_control_"):
            difference = maximum(np.array(row["analytic"])-row["detached"])
            passed = difference > protocol["control_minimum_difference"] and difference == row["maximum_difference"]
            detail["maximum_difference"] = difference
        elif name.startswith("permutation_"):
            order = np.array(row["order"])
            error = max(maximum(np.array(row["permuted_intensity"])-np.array(row["original_intensity"])[:, order]),
                        maximum(np.array(row["permuted_boundary"])-np.array(row["original_boundary"])[:, order]))
            passed = error <= protocol["forward_absolute_tolerance"] and error == row["maximum_error"]
            detail["maximum_error"] = error
            errors["permutation"].append(error)
        else:
            raise ValueError("Unreviewed record: " + name)
        detail["recomputed_passed"] = bool(passed)
        audited.append(detail)
    source_mismatches = [name for name, expected in summary["sources_before"].items()
                         if hashlib.sha256((RESEARCH/name).read_bytes()).hexdigest() != expected]
    oracles = []
    for steps in protocol["cases"]:
        path = RESULTS/f"oracle_{steps}.json"
        oracle = json.loads(path.read_text())
        reference = records[f"cold_fd_{steps}_{protocol['finite_difference_steps'][0]:g}"]
        permutation = records[f"permutation_{steps}"]
        same = (np.array_equal(oracle["vector"], reference["vector"])
                and np.array_equal(oracle["gradient"], reference["analytic"])
                and np.array_equal(oracle["intensity"], permutation["original_intensity"])
                and np.array_equal(oracle["boundary"], permutation["original_boundary"]))
        oracles.append({"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "matches_qualification": same})
    result = {"schema": "causal-network-independent-raw-review-v1",
              "scope": "Recomputed saved stencils, chains, permutations, controller/checkpoint identities and oracle copies; no solver rerun.",
              "source_file_count": len(summary["sources_before"]), "source_mismatches": source_mismatches,
              "sources_unchanged": summary["sources_before"] == summary["sources_after"],
              "protocol_bytes_match": (HERE/"protocol_v1.json").read_bytes() == (RESULTS/"protocol.json").read_bytes(),
              "record_count": len(audited), "scalar_derivative_comparisons": components,
              "maximum_errors": {k: max(v) for k, v in errors.items()}, "records": audited,
              "checkpoints": checkpoint_details, "oracles": oracles}
    result["passed"] = (not source_mismatches and result["sources_unchanged"] and result["protocol_bytes_match"]
                        and all(x["recomputed_passed"] and x["stored_passed"] for x in audited)
                        and all(x["matches_qualification"] for x in oracles) and summary["failure"] is None)
    (HERE/"RAW_REVIEW.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("records", "checkpoints")}, indent=2))


if __name__ == "__main__":
    main()
