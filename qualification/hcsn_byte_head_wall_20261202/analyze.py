"""Read every frozen cell, preserving failed, censored and unknown comparisons."""

import json
from pathlib import Path
import statistics
import sys


def read(path):
    return json.loads(path.read_text()) if path.exists() else None


def main(root):
    rows = []
    for seed in (25013, 25031, 25057):
        for directory in sorted((root / str(seed)).iterdir()):
            if not directory.is_dir():
                continue
            fit, scores, replay = (read(directory / name) for name in ("fit.json", "scores.json", "replay.json"))
            row = {"path": str(directory.relative_to(root)), "fit": fit, "scores": scores,
                   "replay": replay, "failure": read(directory / "failure.json"),
                   "score_failure": read(directory / "score_failure.json")}
            if fit and scores and replay and replay.get("result", {}).get("pass"):
                row["complete_measured_seconds"] = scores["service_with_scoring_seconds"] + replay["cold_process_seconds"]
                row["including_resident_bootstrap_seconds"] = scores["cold_with_scoring_seconds"] + replay["cold_process_seconds"]
            rows.append(row)
    for row in rows:
        fit = row["fit"]
        if not fit:
            continue
        reference = next((r for r in rows if r["fit"] and r["fit"]["seed"] == fit["seed"]
                          and r["fit"]["mode"] == fit["mode"] and r["fit"]["method"] == "lbfgs"
                          and r["fit"]["case"] == "quality"), None)
        valid_reference = bool(reference and reference["scores"] and reference["fit"].get("optimizer_success")
                               and reference["fit"]["selected"]["gradient_linf"] <= 1e-6
                               and reference.get("complete_measured_seconds") is not None)
        row["reference_valid"] = valid_reference
        if not valid_reference or not row["scores"]:
            row["original_joint_gate"] = None
            row["complete_measured_gate"] = None
            continue
        rf = reference["fit"]
        objective_gap = fit["selected"]["objective"] - rf["selected"]["objective"]
        test_gap = row["scores"]["test_bpc"]["candidate"] - reference["scores"]["test_bpc"]["candidate"]
        quality = objective_gap <= .0005 and abs(test_gap) <= .01 and fit["candidate_available"]
        row.update(training_objective_gap=objective_gap, test_bpc_gap=test_gap, quality_gate=quality,
                   optimizer_speed_gate=fit["fit_seconds"] < rf["fit_seconds"],
                   original_joint_gate=quality and fit["fit_seconds"] < rf["fit_seconds"])
        if row.get("complete_measured_seconds") is not None:
            ratio = reference["complete_measured_seconds"] / row["complete_measured_seconds"]
            row.update(complete_measured_ratio=ratio, complete_measured_gate=quality and ratio > 1)
        else:
            row["complete_measured_gate"] = None
    summary = []
    keys = sorted({(r["fit"]["mode"], r["fit"]["method"], r["fit"]["case"], r["fit"]["budget"])
                   for r in rows if r["fit"]})
    for mode, method, case, budget in keys:
        group = [r for r in rows if r["fit"] and (r["fit"]["mode"], r["fit"]["method"],
                 r["fit"]["case"], r["fit"]["budget"]) == (mode, method, case, budget)]
        summary.append({"mode": mode, "method": method, "case": case, "budget": budget,
                        "n": len(group), "quality_passes": sum(r.get("quality_gate") is True for r in group),
                        "original_joint_passes": sum(r.get("original_joint_gate") is True for r in group),
                        "complete_measured_passes": sum(r.get("complete_measured_gate") is True for r in group),
                        "certificate_passes": sum(r["fit"]["selected"]["gap_upper_bound"] <= .0005 for r in group),
                        "median_test_bpc": statistics.median(r["scores"]["test_bpc"]["candidate"] for r in group
                                                            if r["scores"]) if any(r["scores"] for r in group) else None})
    result = {"study": "development replication; not independent confirmation", "summary": summary, "rows": rows,
              "missing": [r["path"] for r in rows if not all((r["fit"], r["scores"], r["replay"]))]}
    (root / "analysis.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"summary": summary, "missing": result["missing"]}, allow_nan=False), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
