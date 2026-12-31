"""Plot retained boxed/NDU qualification records; no model or native execution."""

from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "research/hcsn_free_boundary_flow_20261230"
SOURCE = RESEARCH / "cloud/colab_boxed_ndu/boxed_ndu_weight.json.gz"
RAW_SHA = "3fababd757b23a1aa5d9a1238fd6daee7bdb88242a1d5ef590ab9c7888e44a28"


def fraction(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def main():
    raw = gzip.decompress(SOURCE.read_bytes())
    if hashlib.sha256(raw).hexdigest() != RAW_SHA:
        raise ValueError("retained result identity mismatch")
    result = json.loads(raw)
    if not result["all_passed"] or result["failures"]:
        raise ValueError("figure requires the complete retained qualification")
    count, ndu = [], []
    for family in result["families"]:
        base = "a = 0" if family["family"] == "neutral" else "a = -1/4"
        for case in family["cases"]:
            proposal = case["proposal"]
            target = fraction(case["d"])
            if case["readout"] == "count":
                active = family["family"] == "constant_negative" and target > 0
                count.append((f"{base}; d = {float(target):+.3f}",
                              100*float(fraction(proposal["response_error_bound"])/abs(target)), active))
            else:
                ndu.append((f"{base}; dF = {float(target):+.4f}",
                            1000*float(fraction(proposal["gain_lower"]))))
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(13.4, 6.3), gridspec_kw={"width_ratios": [1.1, 1]})
    fig.patch.set_facecolor("#f8fafc")
    for ax in axes:
        ax.set_facecolor("#f8fafc")
        ax.grid(axis="x", color="#dbe3ec", linewidth=0.7, zorder=0)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", length=0, pad=7)
    ax = axes[0]
    colors = ["#d47b25" if row[2] else "#276899" for row in count]
    ax.barh(range(len(count)), [row[1] for row in count], color=colors, height=0.63, zorder=3)
    ax.set_yticks(range(len(count)), [row[0] for row in count])
    ax.invert_yaxis()
    ax.axvline(25, color="#637286", linestyle="--", linewidth=1.5)
    ax.set_xlim(0, 28)
    ax.set_xticks([0, 5, 10, 15, 20, 25])
    ax.set_xlabel("Proven response-error bound / |target| (%)", labelpad=10)
    ax.set_title("All eight original count targets", loc="left", fontweight="bold", pad=19)
    for i, (_, value, _) in enumerate(count):
        ax.text(value+0.35, i, f"{value:.2f}%", va="center", fontsize=9, color="#25364b")
    ax.text(25, -0.72, "25% gate", ha="center", va="bottom", color="#637286", fontsize=9)
    ax = axes[1]
    ax.barh(range(len(ndu)), [row[1] for row in ndu], color="#168a80", height=0.58, zorder=3)
    ax.set_yticks(range(len(ndu)), [row[0] for row in ndu])
    ax.invert_yaxis()
    ax.set_xlim(0, 2.7)
    ax.set_xlabel(r"Proven utility gain lower bound ($10^{-3}$)", labelpad=10)
    ax.set_title("Four synthetic Y = N/8 NDU targets", loc="left", fontweight="bold", pad=19)
    for i, (_, value) in enumerate(ndu):
        ax.text(value+0.035, i, f"{value:.4f}", va="center", fontsize=9, color="#25364b")
    fig.suptitle("Box-constrained analytic edits", x=0.055, y=0.975, ha="left",
                 fontsize=19, fontweight="bold", color="#17324d")
    fig.text(0.055, 0.919, "351 checks passed  |  12 accepted proposals  |  49 native calls  |  all 12 writes restored",
             fontsize=11, color="#4c6076")
    fig.subplots_adjust(left=0.19, right=0.975, bottom=0.23, top=0.81, wspace=0.73)
    fig.text(0.055, 0.117, "Orange: the two count targets previously rejected by the unconstrained parameter-box gate.",
             fontsize=9, color="#8b511d")
    fig.text(0.055, 0.076, "Bounds use actual Q32 bytes and retained strict base intervals. Edited-point values were not evaluated.",
             fontsize=9, color="#4c6076")
    fig.text(0.055, 0.039, "Single Colab qualification; synthetic buffers and payoff; no BP/GD or production checkpoint adoption.",
             fontsize=9, color="#4c6076")
    paths = [RESEARCH/"figures/boxed_ndu_bounds.png", RESEARCH/"figures/boxed_ndu_bounds.pdf"]
    for path in paths:
        if path.exists():
            raise FileExistsError(path)
    fig.savefig(paths[0], dpi=170, facecolor=fig.get_facecolor())
    fig.savefig(paths[1], facecolor=fig.get_facecolor(), metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)
    print(json.dumps({"source_raw_sha256": RAW_SHA, "count_rows": len(count), "ndu_rows": len(ndu),
        "outputs": [{"path": str(p.relative_to(ROOT)), "bytes": p.stat().st_size,
                     "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths],
        "model_or_native_execution": 0}))


if __name__ == "__main__":
    main()
