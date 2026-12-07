"""Audit stored fresh predictions and report all prespecified arms; no model calls."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import time

import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("fit", type=Path)
parser.add_argument("results", type=Path)
args = parser.parse_args()
started = time.perf_counter()
fresh = args.results / "fresh_attempt_01"
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
manifest = json.loads((fresh / "CANDIDATES.json").read_text())
assert len(manifest) == 255
for name, expected in manifest.items():
    assert sha(fresh / name) == expected, name
assert sha(args.fit / "CANDIDATES.json") == "eab70d3d9c75f661a7e13614b26047874300fe10188f1bf27723b0cac768061f"
evaluation = json.loads((fresh / "EVALUATION.json").read_text())
rows = evaluation["rows"]
assert evaluation["complete"] and len(rows) == 240 and not evaluation["fresh_used_for_selection"]
assert evaluation["counts"] == {"forward64": 0, "forward32": 240, "episodes64": 0,
                               "episodes32": 245760, "backward": 0, "head_fits": 0,
                               "reference_forward32": 0, "reference_episodes32": 0}
choices = {(r["seed"], r["stride"], r["method"]): r
           for r in json.loads((args.fit / "FIT.json").read_text())["selected"]}
for row in rows:
    arm = row["arm"]
    method = "frozen" if "frozen_head" in arm else arm.removeprefix("budget_")
    head_stride = 1 if arm == "stride1_frozen_head" else row["stride"]
    choice = choices[(row["seed"], head_stride, method)]
    assert row["selected_artifact"] == choice["selected_artifact"]
    assert row["selected_index"] == choice["selected_index"]
    assert row["head_calibration_stride"] == head_stride
    assert row["mass_error"] <= 1e-4 and row["minimum_state"] >= -1e-7
    with np.load(fresh / row["artifact"], allow_pickle=False) as z:
        assert z["prediction32"].dtype == np.float32 and z["prediction32"].shape == (1024,)
        squared = (z["prediction32"].astype(np.float64) - z["target64"]) ** 2
        for key, take in (("mse", np.ones(1024, dtype=bool)),
                          ("a_mse", z["query32"] == -1), ("b_mse", z["query32"] == 1)):
            assert float(squared[take].mean()) == row[key]
        if arm == "stride1_frozen_head" and row["stride"] == 1:
            other = next(r for r in rows if r["seed"] == row["seed"] and
                         r["distribution"] == row["distribution"] and r["stride"] == 1 and
                         r["arm"] == "budget_frozen_head")
            with np.load(fresh / other["artifact"], allow_pickle=False) as second:
                assert all(z[k].dtype == second[k].dtype and z[k].tobytes() == second[k].tobytes() for k in z.files)
arms = ("stride1_frozen_head", "budget_frozen_head", "budget_program16", "budget_random16", "budget_adjoint16")
groups = {}
table = []
for distribution in ("id", "ood"):
    for stride in (1, 2, 4, 8):
        for arm in arms:
            group = sorted((r for r in rows if (r["distribution"], r["stride"], r["arm"]) ==
                            (distribution, stride, arm)), key=lambda r: r["seed"])
            assert len(group) == 6
            groups[(distribution, stride, arm)] = group
            table.append({"distribution": distribution, "stride": stride, "arm": arm, "templates": 6,
                          "payload_bytes": 24 * ((40 + stride - 1) // stride),
                          **{key: float(np.mean([r[key] for r in group])) for key in ("mse", "a_mse", "b_mse")},
                          "minimum_template_mse": min(r["mse"] for r in group),
                          "maximum_template_mse": max(r["mse"] for r in group)})
contrasts = []
for (distribution, stride, arm), group in groups.items():
    comparisons = []
    if arm == "budget_frozen_head":
        comparisons.append((stride, "stride1_frozen_head", "head_matching"))
    if arm in arms[2:]:
        comparisons.append((stride, "budget_frozen_head", "cached_hidden_selection"))
    if stride > 1 and arm != "stride1_frozen_head":
        comparisons.append((1, arm, "communication_quality_vs_stride1"))
    for reference_stride, reference_arm, kind in comparisons:
        reference = groups[(distribution, reference_stride, reference_arm)]
        pairs = [{"seed": a["seed"], "mse_difference": a["mse"] - b["mse"],
                  "b_mse_difference": a["b_mse"] - b["b_mse"]} for a, b in zip(group, reference, strict=True)]
        contrasts.append({"distribution": distribution, "stride": stride, "arm": arm, "kind": kind,
                          "reference_stride": reference_stride, "reference_arm": reference_arm, "pairs": pairs,
                          "mean_mse_difference": float(np.mean([r["mse_difference"] for r in pairs])),
                          "ratio_of_mean_mse": sum(r["mse"] for r in group) / sum(r["mse"] for r in reference),
                          "mse_win_count": sum(r["mse_difference"] < 0 for r in pairs),
                          "b_regressions_above_0_005": sum(r["b_mse_difference"] > .005 for r in pairs)})
report = {"complete": True, "source_commit": "89266015a2a99bfd76ed90f2460b6abf0d71d344",
          "fit_commit": evaluation["fit_commit"], "replication_unit": "template seed, n=6",
          "descriptive_analysis_only": True, "rows": table, "contrasts": contrasts}
(args.results / "FRESH_ANALYSIS.json").write_text(json.dumps(report, indent=2) + "\n")
with (args.results / "FRESH_SUMMARY.csv").open("w") as f:
    writer = csv.DictWriter(f, fieldnames=list(table[0])); writer.writeheader(); writer.writerows(table)
verification = {"status": "passed", "files_verified": 255, "fresh_rows_verified": 240,
                "all_stored_prediction_metrics_exact": True, "all_frozen_choices_unchanged": True,
                "stride1_baseline_pairs_byte_identical": 12, "model_forwards": 0,
                "maximum_mass_error": max(r["mass_error"] for r in rows),
                "minimum_state": min(r["minimum_state"] for r in rows), "wall_seconds": time.perf_counter() - started}
(args.results / "FRESH_VERIFICATION.json").write_text(json.dumps(verification, indent=2) + "\n")
print(json.dumps({"verification": verification, "table": table}, indent=2))
