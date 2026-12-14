#!/usr/bin/env python3
"""Describe heldout v2 gaps while retaining dependence from shared request draws."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from statistics import NormalDist

import numpy as np

RESULT = "457e990f38d91118b4a546a53080439dfe3d7fb6876c4c4484ec20a8494f7365"
MANIFEST = "e6aac12e0ef8afef95ed52dba046281960d365ed1b812d7c1e74b4a08a45187c"
NEW = ("text_open", "all_open", "text_feedback")
FAMILY = 24


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def summarize(folder):
    if sha(folder / "result.json") != RESULT or sha(folder / "artifact-manifest.json") != MANIFEST:
        raise AssertionError("frozen complete result identity mismatch")
    result = json.loads((folder / "result.json").read_text())
    if not result["complete"] or not result["test_evaluated"] or len(result["runs"]) != 12:
        raise AssertionError("expected completed and gate-opened twelve-run package")
    members = {v["path"]: v for v in json.loads((folder / "artifact-manifest.json").read_text())["files"]}
    cache, runs = {}, []
    for row in result["runs"]:
        identity = (row["seed"], row["mode"], row["arm"])
        retained = {"seed": row["seed"], "mode": row["mode"], "arm": row["arm"],
                    "fixed_path": row["fixed_path"], "selected_method": row["selected_method"],
                    "evaluation": {}}
        for split in ("gate", "test", "ood"):
            report = row["evaluation"][split]
            p = folder / report["evidence_file"]
            if p.name not in members or p.stat().st_size != members[p.name]["bytes"] or sha(p) != members[p.name]["sha256"]:
                raise AssertionError("evidence binding mismatch")
            with np.load(p, allow_pickle=False) as ev:
                vectors = {name: ev[name + "__net"].astype("float64") for name in ("none", "fixed", "old_causal") + NEW}
            if any(len(value) != 1024 for value in vectors.values()):
                raise AssertionError("heldout request coverage mismatch")
            cache[identity + (split,)] = vectors
            stats = {}
            for name, vector in vectors.items():
                if abs(float(vector.mean()) - report["methods"][name]["net"]) > 1e-12:
                    raise AssertionError("recorded net mean mismatch")
                stats[name] = {"net": float(vector.mean()),
                               "gap_vs_fixed": float((vector - vectors["fixed"]).mean()),
                               "gap_vs_stop": float((vector - vectors["none"]).mean()),
                               "gap_vs_old_causal": float((vector - vectors["old_causal"]).mean()),
                               "utility": report["methods"][name]["utility"],
                               "dense_macs": report["methods"][name]["dense_macs"],
                               "query_macs": report["methods"][name]["query_macs"],
                               "path_histogram": report["methods"][name]["path_histogram"]}
            retained["evaluation"][split] = stats
        runs.append(retained)
    groups, overall = [], []
    z = NormalDist().inv_cdf(1 - .05 / (2 * FAMILY))
    for split in ("test", "ood"):
        for name in NEW:
            for mode in ("hepta", "ordinary"):
                for arm in ("latest", "initial_only"):
                    chosen = sorted((r for r in runs if r["mode"] == mode and r["arm"] == arm), key=lambda r: r["seed"])
                    gaps = np.stack([cache[(r["seed"], mode, arm, split)][name] -
                                     cache[(r["seed"], mode, arm, split)]["fixed"] for r in chosen])
                    paired = gaps.mean(0)
                    mean = float(paired.mean())
                    se = float(paired.std(ddof=1) / np.sqrt(len(paired)))
                    groups.append({"split": split, "method": name, "mode": mode, "arm": arm,
                                   "training_seeds": [r["seed"] for r in chosen],
                                   "per_seed_mean_gap_vs_fixed": gaps.mean(1).tolist(),
                                   "positive_seed_count": int((gaps.mean(1) > 0).sum()),
                                   "mean_gap_vs_fixed": mean, "conditional_request_standard_error": se,
                                   "conditional_normal_95_bonferroni_family24_interval": [mean - z * se, mean + z * se],
                                   "n_independent_request_draws": len(paired),
                                   "conditioned_trained_model_count": 3})
        for name in ("old_causal",) + NEW + ("selected_deployment",):
            rows = []
            for r in runs:
                selected = r["selected_method"] if name == "selected_deployment" else name
                v = r["evaluation"][split][selected]
                rows.append(v)
            overall.append({"split": split, "method": name,
                            "mean_gap_vs_fixed_across12models": float(np.mean([r["gap_vs_fixed"] for r in rows])),
                            "positive_fixed_comparisons_of12": sum(r["gap_vs_fixed"] > 0 for r in rows),
                            "mean_gap_vs_stop_across12models": float(np.mean([r["gap_vs_stop"] for r in rows])),
                            "positive_stop_comparisons_of12": sum(r["gap_vs_stop"] > 0 for r in rows),
                            "mean_gap_vs_old_causal_across12models": float(np.mean([r["gap_vs_old_causal"] for r in rows])),
                            "mean_dense_macs_across12models": float(np.mean([r["dense_macs"] for r in rows]))})
    return {"schema": "control-v2-conditional-heldout-summary-v1", "complete": True,
            "result_sha256": RESULT, "manifest_sha256": MANIFEST, "analyzer_sha256": sha(__file__),
            "elapsed_gpu_job_seconds": result["elapsed_seconds"],
            "gate": result["controller_gate"], "gate_passed_group_count": sum(r["passed"] for r in result["controller_gate"]["groups"]),
            "policy_classes": {"text_open": "input-conditioned text-depth open-loop selection",
                               "all_open": "input-conditioned all21 complete-path open-loop selection",
                               "text_feedback": "two-stage text-only feedback; future selector frozen before root fitting"},
            "confidence_interval": {"family": FAMILY, "normal_bonferroni_quantile": z,
                 "unit": "One fresh synthetic request/noise draw; its paired gap is first averaged across the three fixed trained models.",
                 "scope": "Approximate normal intervals conditional on these twelve trained models. Shared requests across models are retained by within-request averaging. Bonferroni does not require groups to be independent.",
                 "excluded_uncertainty": "Training-seed population, unseen factor distributions, real multimodal semantics and deployment distribution shift.",
                 "data_support": "The predeclared60 IID or4 OOD clean factors with fresh noise; no claim of open-world coverage."},
            "groups": groups, "descriptive_overall": overall, "runs": runs,
            "limitations": ["Development engineering gate is not a significance test.",
                            "Only three training seeds per core/arm;12 model/arm rows are not twelve independent training seeds.",
                            "Open-loop adaptation gain must not be interpreted as feedback value.",
                            "Synthetic utility/loss does not establish semantic joint correctness.",
                            "No controller fitting, reselection or extra heldout execution was performed."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--result-directory", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    out = summarize(Path(args.result_directory))
    text = json.dumps(out, indent=2, allow_nan=False) + "\n"
    p = Path(args.output)
    p.write_text(text)
    p.with_suffix(".json.gz").write_bytes(gzip.compress(text.encode(), mtime=0))
    print(json.dumps({"complete": True, "gate_passed_group_count": out["gate_passed_group_count"],
                      "descriptive_overall": out["descriptive_overall"], "groups": out["groups"]}))
