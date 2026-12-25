"""Render saved CE timing observations without running a solver or sampling."""
import argparse
import hashlib
import json
import statistics
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

EXPECTED_ZIP_SHA256 = "d76dcbd2ce8d698a7e69885b18bfc5fedf62869aab53336f440842dd5f639f0a"
EXPECTED_RESULTS_SHA256 = "e2df99f9a1db362bf9ef214747c98197717110e5888ff1954f65b76d7abe6491"
MEMBER = "science/results_v1/results.json"
METHODS = ["gradient", "primal_dense", "primal_woodbury", "dual"]
LABELS = ["Gradient descent", "Dense Newton", "Woodbury Newton", "Dual edit"]
COLORS = ["#64748B", "#7196C3", "#5CAAA2", "#E17937"]
CASES = ["n1_eta0.5", "n1_eta1", "n8_eta0.5", "n8_eta1", "n64_eta0.5", "n64_eta1"]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    archive = args.archive.read_bytes()
    assert hashlib.sha256(archive).hexdigest() == EXPECTED_ZIP_SHA256
    with zipfile.ZipFile(args.archive) as bundle:
        raw = bundle.read(MEMBER)
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_RESULTS_SHA256
    results = json.loads(raw)
    fits = results["fits"]
    assert len(fits) == 264
    identities = {(fit["case"], fit["method"], fit["repeat"]) for fit in fits}
    assert identities == {(case, method, repeat) for case in CASES for method in METHODS for repeat in range(11)}
    assert all(fit["validated"] and fit["status"] == "converged" for fit in fits)
    lookup = {(fit["case"], fit["method"], fit["repeat"]): fit for fit in fits}
    medians = {}
    ratios = {}
    baselines = {}
    for case in CASES:
        medians[case] = {method: statistics.median(lookup[case, method, repeat]["wall_seconds"] for repeat in range(11)) for method in METHODS}
        baseline = min(("primal_dense", "primal_woodbury"), key=lambda method: medians[case][method])
        baselines[case] = baseline
        ratios[case] = [lookup[case, "dual", repeat]["wall_seconds"] / lookup[case, baseline, repeat]["wall_seconds"] for repeat in range(11)]
        original = results["summary"][case]
        assert baseline == original["pairwise"]["dual_over_faster_primal_wall_seconds"]["baseline"]
        assert ratios[case] == original["pairwise"]["dual_over_faster_primal_wall_seconds"]["all_repetition_ratios"]
        for method in METHODS:
            assert medians[case][method] == original["methods"][method]["wall_seconds"]["median"]
    args.output_directory.mkdir(parents=True, exist_ok=True)
    prefix = args.output_directory / "CE_DUAL_EDIT_TIMING_20261218"
    for suffix in (".png", ".svg", "_DATA.json", "_READBACK.json"):
        assert not Path(str(prefix) + suffix).exists(), "create-only figure output"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.titlesize": 12, "axes.labelsize": 10, "axes.spines.top": False, "axes.spines.right": False, "svg.hashsalt": "hepta-ndu-ce-timing-20261218"})
    fig, (left, right) = plt.subplots(1, 2, figsize=(12.6, 6.2), gridspec_kw={"width_ratios": [1.12, 1]})
    fig.subplots_adjust(top=0.77, bottom=0.23, left=0.07, right=0.98, wspace=0.36)
    fig.suptitle("Fixed-feature CE editing: the timing advantage depends on the comparator", fontsize=16, fontweight="bold", x=0.07, ha="left", y=0.97)
    fig.text(0.07, 0.91, "264 saved fits  |  65 parameters  |  6 fixed cases  |  11 timing repetitions per method and case", fontsize=10, color="#475569")
    x = np.arange(len(CASES))
    width = 0.19
    for index, (method, label, color) in enumerate(zip(METHODS, LABELS, COLORS)):
        values = [1000 * medians[case][method] for case in CASES]
        left.bar(x + (index - 1.5) * width, values, width, label=label, color=color)
    left.set_xticks(x, ["1 / 0.5", "1 / 1", "8 / 0.5", "8 / 1", "64 / 0.5", "64 / 1"])
    left.set_xlabel("Sample count N / risk parameter eta")
    left.set_ylabel("Median fit wall time (ms)")
    left.set_ylim(0, 11.3)
    left.set_title("A  All four solvers", loc="left", fontweight="bold", pad=14)
    left.grid(axis="y", alpha=0.15)
    left.set_axisbelow(True)
    left.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.015), ncol=2, fontsize=9)
    y = np.arange(len(CASES))
    right.axvspan(0, 1, color="#EAF5F1", zorder=0)
    right.axvline(1, color="#334155", linewidth=1.1, linestyle="--", zorder=1)
    offsets = np.linspace(-0.14, 0.14, 11)
    for index, case in enumerate(CASES):
        values = ratios[case]
        median = statistics.median(values)
        color = "#207E6B" if median < 1 else "#C66B2C"
        right.hlines(index, min(values), max(values), color=color, alpha=0.32, linewidth=1.5)
        right.scatter(values, index + offsets, s=20, color=color, alpha=0.65, edgecolors="none")
        right.scatter([median], [index], marker="D", s=51, color=color, edgecolors="white", linewidths=0.8, zorder=4)
        right.text(3.5, index, f"{median:.3f}", ha="right", va="center", fontsize=10, color=color, fontweight="bold")
    right.set_yticks(y, ["N=1, eta=0.5", "N=1, eta=1", "N=8, eta=0.5", "N=8, eta=1", "N=64, eta=0.5", "N=64, eta=1"])
    right.invert_yaxis()
    right.set_xlim(0.35, 3.6)
    right.set_xticks([0.5, 1, 1.5, 2, 2.5, 3])
    right.set_xlabel("Dual time / faster primal method time")
    right.set_title("B  Paired ratios; diamonds = medians", loc="left", fontweight="bold", pad=14)
    right.text(3.5, -0.67, "Median", ha="right", color="#475569", fontsize=9)
    right.grid(axis="x", alpha=0.12)
    right.set_axisbelow(True)
    fig.text(0.07, 0.13, "Comparator selection: faster primal method by its median across the same 11 repetitions, then pair by repetition.", fontsize=9, color="#475569")
    fig.text(0.07, 0.095, "All observed repetitions are shown; ranges are observed minima/maxima, not confidence intervals. These are repeated timings of fixed data.", fontsize=9, color="#475569")
    fig.text(0.07, 0.06, "Scope: CPU NumPy affine critic solver. Per-fit preparation is included; encoder/backbone training and full-model BP speed are not measured.", fontsize=9, color="#475569")
    fig.savefig(str(prefix) + ".png", dpi=190, facecolor="white")
    fig.savefig(str(prefix) + ".svg", facecolor="white", metadata={"Date": None})
    plt.close(fig)
    timing_rows = [{key: fit[key] for key in ("case", "method", "repeat", "wall_seconds")} for fit in fits]
    data = {"schema": "hepta.ndu.ce-timing-figure.saved-data.v1", "source_commit": "cbbf94e6bba3c47519a57044092e7d4fee0e388a", "archive_sha256": EXPECTED_ZIP_SHA256, "results_member": MEMBER, "results_sha256": EXPECTED_RESULTS_SHA256, "cases": CASES, "methods": METHODS, "fit_wall_seconds": timing_rows, "median_seconds": medians, "faster_primal_by_case_median": baselines, "paired_dual_over_selected_primal": ratios, "new_fits": 0, "new_samples": 0}
    data_path = Path(str(prefix) + "_DATA.json")
    data_path.write_text(json.dumps(data, indent=2) + "\n")
    outputs = []
    for suffix in (".png", ".svg", "_DATA.json"):
        path = Path(str(prefix) + suffix)
        contents = path.read_bytes()
        outputs.append({"file": path.name, "bytes": len(contents), "sha256": hashlib.sha256(contents).hexdigest()})
    receipt = {"schema": "hepta.ndu.ce-timing-figure.readback.v1", "all_264_source_identities_present": True, "all_six_medians_and_paired_ratios_match_original_summary": True, "both_source_sha256_verified": True, "fit_and_sampling_execution": False, "outputs": outputs}
    Path(str(prefix) + "_READBACK.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))
if __name__ == "__main__":
    main()
