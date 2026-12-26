"""Verify official aggregate-table arithmetic and run a diagnostic fixture.

No model is loaded. No generated predictions or benchmark results are invented.
The fixture demonstrates metric behavior; it is not a model-quality experiment.
"""

import csv
import hashlib
import json
import re
from pathlib import Path

from hepta_cohort_metrics import compare_paired


ROOT = Path(__file__).resolve().parent
UPSTREAM = ROOT / "third_party/wsp_vs_grpo"


def verify_sources():
    manifest = json.loads((ROOT / "SOURCE_PROVENANCE.json").read_text())
    matches = []
    for entry in manifest["files"]:
        raw = (UPSTREAM / entry["path"]).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if blob != entry["sha"]:
            raise ValueError("upstream source differs from pinned Git blob: " + entry["path"])
        matches.append({"path": entry["path"], "bytes": len(raw), "git_blob": blob})
    return matches


def read_aggregate():
    text = (UPSTREAM / "docs/static/js/data.js").read_text()
    marker = "window.WSP_DATA = "
    if text.count(marker) != 1:
        raise ValueError("unexpected upstream data format")
    payload = text.split(marker, 1)[1].strip().removesuffix(";")
    # Only top-level JSON keys are unquoted; parse the literal, never execute JS.
    payload = re.sub(r"(?m)^(  )(n|benchmarks|models|settings):", r'\1"\2":', payload)
    result = json.loads(payload)
    if len(result["settings"]) != 20:
        raise ValueError("unexpected upstream setting count")
    return result


def aggregate_checks(data):
    comparisons = []
    for setting in data["settings"]:
        for index, method in enumerate(("grpo", "wsp")):
            residual = setting["gain"][index] - setting["len"][index] - setting["rec"][index]
            comparisons.append({"model": setting["model"], "benchmark": setting["bench"],
                                "method": method, "strict_gain_pp": setting["gain"][index],
                                "lenient_gain_pp": setting["len"][index],
                                "recoverable_term_pp": setting["rec"][index],
                                "identity_residual_pp": residual,
                                "base_valid_n": setting["sub"]["n"],
                                "base_valid_delta_pp": setting["sub"]["d"][index],
                                "reported_pvalue": setting["p"][index],
                                "reported_base_valid_pvalue": setting["sub"]["p"][index]})
    if any(abs(row["identity_residual_pp"]) > 0.0003 for row in comparisons):
        raise ValueError("published aggregate FCS values violate identity beyond rounding")
    counts = {}
    for method in ("grpo", "wsp"):
        selected = [r for r in comparisons if r["method"] == method]
        counts[method] = {
            "overall_positive_reported_p_lt_0_05": sum(r["strict_gain_pp"] > 0 and r["reported_pvalue"] < 0.05 for r in selected),
            "fixed_base_valid_positive_reported_p_lt_0_05": sum(r["base_valid_delta_pp"] > 0 and r["reported_base_valid_pvalue"] < 0.05 for r in selected),
        }
    return comparisons, counts


def diagnostic_fixture():
    rows = []
    # A deliberately constructed algebraic counterexample: aggregate utility
    # improves while every previously valid episode loses utility.
    for i in range(12):
        valid = i < 6
        rows.append({"sample_id": f"fixture_{i:02d}", "block_id": f"block_{i // 2}",
                     "base": {"valid": valid, "ndu": 1.0 if valid else -1.0},
                     "candidate": {"valid": True, "ndu": 0.8 if valid else 0.0}})
    return rows, compare_paired(rows, bootstrap_draws=2000, seed=20261222)


def main():
    sources = verify_sources()
    comparisons, counts = aggregate_checks(read_aggregate())
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    with (out / "official_aggregate_arithmetic.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(comparisons[0]))
        writer.writeheader()
        writer.writerows(comparisons)
    rows, fixture = diagnostic_fixture()
    (out / "synthetic_cohort_fixture.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    fixture["evidence_kind"] = "synthetic_counterexample_of_metric_selection"
    (out / "synthetic_cohort_result.json").write_text(json.dumps(fixture, indent=2, allow_nan=False) + "\n")
    report = {
        "schema": "hepta.wsp.fcs_reproduction.v1", "date": "2026-12-22",
        "source_commit": "a9cfdb72605d3ad4230113fa683582ed620ce9b9",
        "source_files_verified": sources,
        "evidence_level": "official_aggregate_arithmetic_and_metric_fixture_only",
        "official_settings": 20, "official_method_comparisons": len(comparisons),
        "max_aggregate_identity_residual_pp": max(abs(r["identity_residual_pp"]) for r in comparisons),
        "headline_counts_from_authors_reported_pvalues": counts,
        "raw_prediction_reproduction": "blocked: per-example predictions are absent from the pinned public tree and releases",
        "significance_recomputed_from_raw_pairs": False,
        "model_quality_reproduction": False,
        "new_model_inferences": 0, "new_gpu_hours": 0, "new_paid_api_calls": 0,
        "synthetic_counterexample": {"global_delta_ndu": fixture["global_ndu"]["mean"],
                                     "fixed_base_valid_delta_ndu": fixture["base_valid_ndu"]["mean"],
                                     "fixed_base_invalid_delta_ndu": fixture["base_invalid_ndu"]["mean"]},
    }
    (out / "reproduction_receipt.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"comparisons_checked": len(comparisons), "reported_headline_counts": counts,
                      "source_hashes_verified": len(sources), "model_quality_reproduction": False,
                      "synthetic_counterexample": report["synthetic_counterexample"]}))


if __name__ == "__main__":
    main()
