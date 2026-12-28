"""Recompute saved qualification evidence without importing the tested solver.

This is an audit of stored stencils, arrays and receipts. It does not rerun a
trajectory or turn the nine stored rejection receipts into independent runs.
"""

import hashlib
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RESULTS = HERE / "results/run_v1"


def maximum(values):
    return float(np.max(np.abs(np.asarray(values))))


def main():
    protocol = json.loads((HERE / "protocol_v1.json").read_text())
    summary = json.loads((RESULTS / "summary.json").read_text())
    records = {row["name"]: json.loads((RESULTS / row["file"]).read_text())
               for row in summary["records"]}
    cases = {c["name"]: c for c in protocol["cases"]}
    atol = protocol["forward_absolute_tolerance"]
    gatol = protocol["gradient_absolute_tolerance"]
    grtol = protocol["gradient_relative_tolerance"]
    catol = protocol["chunk_gradient_absolute_tolerance"]
    negative = protocol["negative_control_minimum_difference"]
    audited = []
    errors = {"cold_fd": [], "warm_fd": [], "chunk": [], "parent_vjp": [],
              "parent_forward": [], "checkpoint": []}
    cold_components = 0

    for name, row in records.items():
        detail = {"name": name, "stored_passed": row["passed"]}
        if name.startswith("parent_vjp_"):
            error = maximum(np.array(row["parent"]) - row["stream"])
            passed = error <= catol and error == row["maximum_error"]
            errors["parent_vjp"].append(error)
        elif name.startswith("parent_"):
            case = cases[name.removeprefix("parent_")]
            dt = protocol["horizon"] / case["steps"]
            d = round(case["refractory"] / dt)
            j = np.array(row["parent_J"])
            error = max(maximum(j[1:] - row["stream_J"]),
                        maximum(np.array(row["parent_density"]) - row["stream_density"]),
                        abs(float(np.trapezoid(j, dx=dt)) - row["count"]))
            passed = error <= atol and row["state_array_bytes"] == 8 * (protocol["nodes"] + d + 1)
            errors["parent_forward"].append(error)
        elif name.startswith("checkpoint_"):
            case_name, cut_text = name.removeprefix("checkpoint_").rsplit("_", 1)
            cut, case = int(cut_text), cases[case_name]
            parent = records["parent_" + case_name]
            dt = protocol["horizon"] / case["steps"]
            d = round(case["refractory"] / dt)
            j = np.array(parent["parent_J"])
            saved = row["checkpoint"]["body"]["state"]
            expected_queue = np.array([j[i] if i >= 0 else 0. for i in range(cut-d, cut+1)])
            observed = [maximum(np.array(saved["density"]) - parent["parent_density"][cut]),
                        maximum(np.array(saved["queue"]) - expected_queue),
                        abs(saved["count"] - float(np.trapezoid(j[:cut+1], dx=dt))),
                        abs(saved["boundary"] - parent["boundary"][cut]),
                        maximum(np.array(row["joined_J"]) - parent["stream_J"]),
                        abs(row["final_count"] - parent["count"])]
            encoded = json.dumps(row["checkpoint"]["body"], sort_keys=True,
                                 separators=(",", ":"), allow_nan=False).encode()
            digest_matches = hashlib.sha256(encoded).hexdigest() == row["checkpoint"]["sha256"]
            roundtrip = json.loads(json.dumps(saved, allow_nan=False))
            source_bits = np.array(saved["density"] + saved["queue"] +
                                   [saved["boundary"], saved["count"]], dtype=np.float64).view(np.uint64)
            restored_bits = np.array(roundtrip["density"] + roundtrip["queue"] +
                                     [roundtrip["boundary"], roundtrip["count"]], dtype=np.float64).view(np.uint64)
            binary_roundtrip = bool(np.array_equal(source_bits, restored_bits))
            error = max(observed)
            passed = (error <= atol and saved["step"] == cut and digest_matches
                      and binary_roundtrip and row["roundtrip_bitwise"]
                      and max(row["errors"].values()) <= atol)
            detail["content_digest_matches"] = digest_matches
            detail["saved_state_binary64_json_roundtrip"] = binary_roundtrip
            detail["scope"] = "Raw saved seam state and joined outputs checked; restored-final density/queue rely on stored errors."
            errors["checkpoint"].append(error)
        elif name.startswith("cold_fd_") or name.startswith("warm_direction_"):
            fd = (np.array(row["plus"]) - row["minus"]) / (2 * row["epsilon"])
            ad = np.array(row["analytic"])
            error = maximum(fd - ad)
            passed = bool(np.all(abs(fd-ad) <= gatol+grtol*abs(fd)))
            passed = passed and np.array_equal(fd, row["finite_difference"])
            key = "cold_fd" if name.startswith("cold_fd_") else "warm_fd"
            errors[key].append(error)
            cold_components += int(fd.size) if key == "cold_fd" else 0
            detail["maximum_error"] = error
        elif name.startswith("chain_"):
            error = maximum(np.array(row["full"]) - row["chained"])
            passed = error <= catol and error == row["maximum_error"]
            errors["chunk"].append(error)
        elif name.startswith("identities_"):
            case_name = name.removeprefix("identities_")
            n = cases[case_name]["steps"]
            ad = np.array(records[f"cold_fd_{case_name}_{protocol['finite_difference_steps'][0]}"]["analytic"])
            tsum = float(np.sum(ad[:n+1]))
            compensation = float(ad[:n+1] @ np.linspace(0, protocol["horizon"], n+1) + ad[-2])
            passed = abs(tsum-row["expected"]) <= catol and abs(compensation-row["expected"]*protocol["horizon"]) <= catol
            passed = passed and tsum == row["boundary_sum"] and compensation == row["drift_slope_compensation"]
        elif name == "erased_queue_control":
            difference = abs(row["good_count"] - row["bad_count"])
            passed = difference > negative and difference == row["difference"]
            detail["difference"] = difference
        elif name.startswith("missing_"):
            difference = maximum(np.array(row["correct"]) - row["wrong"])
            passed = difference > negative and difference == row["maximum_difference"]
            detail["difference"] = difference
        elif name.startswith("reject_"):
            passed = row["passed"] and row["error_type"] in ("ValueError", "TypeError", "MemoryError") and bool(row["message"])
            detail["scope"] = "Exception receipt checked against reviewed test source; not independently re-executed."
        else:
            raise ValueError("Unreviewed record family: " + name)
        detail["recomputed_passed"] = bool(passed)
        audited.append(detail)

    mismatches = [name for name, expected in summary["sources_before"].items()
                  if hashlib.sha256((REPO / name).read_bytes()).hexdigest() != expected]
    result = {
        "schema": "streaming-renewal-independent-numerical-review-v1",
        "scope": "Independent arithmetic on saved arrays/stencils and source review; no scientific rerun or imported tested solver.",
        "record_count": len(audited),
        "numeric_record_count": sum(not r["name"].startswith("reject_") for r in audited),
        "rejection_receipt_count": sum(r["name"].startswith("reject_") for r in audited),
        "cold_scalar_derivative_comparisons": cold_components,
        "warm_directional_comparisons": len(errors["warm_fd"]),
        "source_mismatches": mismatches,
        "sources_before_after_equal": summary["sources_before"] == summary["sources_after"],
        "saved_protocol_matches": (HERE / "protocol_v1.json").read_bytes() == (RESULTS / "protocol.json").read_bytes(),
        "maximum_errors": {name: max(values) for name, values in errors.items()},
        "records": audited,
    }
    result["passed"] = (all(row["recomputed_passed"] and row["stored_passed"] for row in audited)
                        and not mismatches and result["sources_before_after_equal"]
                        and result["saved_protocol_matches"] and summary["failure"] is None)
    destination = HERE / "INDEPENDENT_NUMERICAL_REVIEW.json"
    destination.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "records"}, indent=2))


if __name__ == "__main__":
    main()
