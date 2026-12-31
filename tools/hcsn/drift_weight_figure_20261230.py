"""Plot retained exact response bounds; never re-evaluate an oracle or model."""

from fractions import Fraction
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


def ratio(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def main():
    root = Path(__file__).resolve().parents[2]
    base = root / "research/hcsn_free_boundary_flow_20261230"
    result = json.loads((base / "cloud/colab_drift_weight/drift_weight.json").read_bytes())
    rows = []
    for family in result["families"]:
        for case in family["cases"]:
            proposal = case["proposal"]
            rows.append((ratio(family["a"]), ratio(case["d"]),
                         ratio(proposal["response_error_bound"]), proposal["status"]))
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "axes.spines.top": False, "axes.spines.right": False})
    figure, axis = plt.subplots(figsize=(10.8, 7.8))
    figure.patch.set_facecolor("#f8fafc")
    axis.set_facecolor("#f8fafc")
    for index, (a, target, bound, status) in enumerate(rows):
        x, radius = float(target), float(bound)
        axis.plot([x - abs(x) / 4, x + abs(x) / 4], [index, index],
                  color="#dce3eb", linewidth=12, solid_capstyle="round", zorder=1)
        if status == "accepted":
            axis.errorbar(x, index, xerr=radius, fmt="o", markersize=4,
                          color="#176b87", ecolor="#176b87", elinewidth=3,
                          capsize=6, capthick=2, zorder=3)
            axis.annotate(f"{100 * float(bound / abs(target)):.2f}% bound",
                          (x + abs(x) / 4, index), xytext=(10, -4),
                          textcoords="offset points", fontsize=9, color="#164b60")
        else:
            axis.plot(x, index, marker="x", color="#b64141", markersize=8,
                      markeredgewidth=2, zorder=3)
            axis.annotate("parameter box rejected", (x + abs(x) / 4, index),
                          xytext=(10, -4), textcoords="offset points",
                          fontsize=9, color="#9b3030")
    axis.axvline(0, color="#9aa8b8", linewidth=1, linestyle="--", zorder=0)
    axis.axhline(3.5, color="#cbd5e1", linewidth=1)
    axis.set_yticks(range(len(rows)), [f"a = {a};  d = {float(d):+.3f}"
                                    for a, d, _, _ in rows])
    axis.invert_yaxis()
    axis.set_xlim(-0.039, 0.061)
    axis.set_xticks([-0.03, -0.02, -0.01, 0, 0.01, 0.02, 0.03])
    axis.set_xlabel("Continuous expected count change: M(new) - M(old)", labelpad=12)
    axis.grid(axis="x", color="#e2e8f0", linewidth=0.7)
    handles = [Line2D([0], [0], color="#dce3eb", linewidth=8,
                      label="Frozen acceptance band: target +/- 25%"),
               Line2D([0], [0], color="#176b87", linewidth=3, marker="o",
                      label="Strict response enclosure after actual Q32 rounding"),
               Line2D([0], [0], color="#b64141", marker="x", linestyle="none",
                      label="Rejected direction; no native write")]
    figure.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.025, 0.02),
                  frameon=False, fontsize=10)
    figure.suptitle("Continuous response bounds after quantized drift editing",
                     x=0.025, y=0.985, ha="left", fontsize=17, fontweight="bold", color="#163047")
    figure.text(0.025, 0.925,
                "6 accepted / 2 box rejected | 316 checks passed | 25 native calls | all 6 writes restored",
                fontsize=10.5, color="#475569")
    figure.text(0.025, 0.18,
                "Intervals follow from analytic derivatives and a global remainder bound.\n"
                "Edited-point forward values were not sampled; this is not a training or generalization benchmark.",
                fontsize=9, color="#475569")
    figure.subplots_adjust(left=0.225, right=0.98, top=0.875, bottom=0.32)
    target = base / "figures"
    target.mkdir(exist_ok=True)
    for suffix in ("png", "pdf"):
        path = target / ("drift_weight_bounds." + suffix)
        if path.exists():
            raise FileExistsError(path)
        figure.savefig(path, dpi=180, facecolor=figure.get_facecolor(), bbox_inches="tight")
    plt.close(figure)
    print(json.dumps({"source": "retained drift_weight.json", "rows": len(rows),
                      "new_scientific_evaluations": 0, "outputs": ["drift_weight_bounds.png", "drift_weight_bounds.pdf"]}))


if __name__ == "__main__":
    main()
