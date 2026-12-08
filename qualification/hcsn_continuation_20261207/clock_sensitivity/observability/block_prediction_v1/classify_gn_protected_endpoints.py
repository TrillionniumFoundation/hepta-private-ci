"""Post-hoc finite-point descriptions; never rewrites adoption or run gates."""
import hashlib
import json
from pathlib import Path
import time


def main():
    began = time.perf_counter()
    root = Path(__file__).parent
    raw = (root / "GN_BCD_COLLECTION.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != "b8b834338e8a9aeed528c448a3cfd366c3ef7d39c04760f267221a246954dbd6":
        raise ValueError("the complete original sixteen endpoints must remain fixed")
    collection = json.loads(raw)
    rows = []
    for r in collection["all_sixteen_endpoints"]:
        before, after = r["initial"], r["final"]
        risks = []
        for view in range(2):
            for family in range(2):
                original = before["risk_per_view_family"][view][family]
                actual = after["risk_per_view_family"][view][family]
                risks.append({"view": view, "family": ["linear", "nonlinear"][family],
                    "bound": original, "actual": actual, "difference": actual - original,
                    "ratio": actual / original if original != 0 else None,
                    "raw_FP64_not_greater": actual <= original})
        j = after["J"] < before["J"]
        averaged = [a <= b for a, b in zip(after["risk_per_family"], before["risk_per_family"], strict=True)]
        per_view = all(x["raw_FP64_not_greater"] for x in risks)
        mesh = after["mesh"] <= before["mesh"]
        rows.append({"seed": r["seed"], "model": r["model"], "method": r["method"],
            "original_run_status_unchanged": r["status"], "strict_J_drop": j,
            "averaged_family_nonincrease": averaged, "all_four_view_family_nonincrease": per_view,
            "view_family_risks": risks, "mesh_bound": before["mesh"], "mesh_actual": after["mesh"],
            "mesh_ratio": after["mesh"] / before["mesh"], "mesh_nonincrease": mesh,
            "descriptive_J_and_average_family_condition": j and all(averaged),
            "descriptive_J_and_all_view_families_condition": j and per_view,
            "descriptive_J_all_view_families_and_mesh_condition": j and per_view and mesh,
            "worst_view_family_ratio": max(x["ratio"] for x in risks),
            "future_or_retention_or_CURRENT_inference": False})
    assert len(rows) == 16
    counts = {}
    for backend in ("hcsn", "ordinary_linear"):
        for method in ("GN", "BCD"):
            subset = [r for r in rows if r["model"].endswith("__" + backend) and r["method"] == method]
            counts[f"{backend}/{method}"] = {"endpoints": len(subset),
                "J_only": sum(r["strict_J_drop"] for r in subset),
                "J_and_average_family": sum(r["descriptive_J_and_average_family_condition"] for r in subset),
                "J_and_all_view_families": sum(r["descriptive_J_and_all_view_families_condition"] for r in subset),
                "J_all_view_families_and_mesh": sum(r["descriptive_J_all_view_families_and_mesh_condition"] for r in subset)}
    result = {"schema": "hepta.GN-BCD-posthoc-protected-finite-endpoints.v1",
        "status": "DESCRIPTIVE_POSTHOC_ONLY_NOT_PREREGISTERED_ADOPTION", "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "original_collection_sha256": digest, "original_collection_bytes": len(raw), "rows": rows, "counts": counts,
        "bound_rule": "Each endpoint's unchanged original K20 TRAIN risk for all four view-family pairs and original weighted mesh term",
        "numerical_comparison": "Raw stored FP64 values, zero allowance, no interval certificate; no result-dependent rounding or thresholds",
        "does_not_prove_no_other_feasible_direction_or_point": True,
        "old_run_acceptance_or_parameters_or_cost_unchanged": True, "no_candidate_selected_or_adopted": True,
        "risk_and_J_scalar_comparisons": 128, "new_numeric_array_decodes": 0, "new_fits": 0,
        "new_objective_or_forward_calls": 0, "new_teacher_or_future_calls": 0,
        "metadata_analysis_seconds_before_write": time.perf_counter() - began}
    output = (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()
    with (root / "GN_PROTECTED_ENDPOINTS_POSTHOC.json").open("xb") as out:
        out.write(output)
    receipt = {"output_sha256": hashlib.sha256(output).hexdigest(), "output_bytes": len(output),
        "seconds_including_encoding_and_write": time.perf_counter() - began, "new_numeric_steps": 0}
    with (root / "GN_PROTECTED_ENDPOINTS_POSTHOC_RECEIPT.json").open("x") as out:
        json.dump(receipt, out, indent=2); out.write("\n")
    print(json.dumps({"receipt": receipt, "counts": counts}))


if __name__ == "__main__":
    main()
