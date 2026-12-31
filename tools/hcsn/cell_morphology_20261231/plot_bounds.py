"""Plot exact theoretical counterexamples, not measured agent performance."""
import argparse
import csv
from fractions import Fraction
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot(output):
    output.mkdir(parents=True, exist_ok=True)
    rows = [{"migration": k, "one_step_dwell": Fraction(3, 2) ** k,
             "two_step_dwell": Fraction(3, 4) ** k,
             "physical_error": Fraction(2) ** k,
             "norm_weight": Fraction(4) ** k,
             "weighted_error": Fraction(1, 2) ** k} for k in range(9)]
    with (output / "MORPHOLOGY_EXACT_COUNTEREXAMPLES.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    figure, axes = plt.subplots(1, 2, figsize=(11.5, 4.5))
    x = [row["migration"] for row in rows]
    for key, label, color in (("one_step_dwell", "1 step: p = 3/2", "#C84D3B"),
                              ("two_step_dwell", "2 steps: p = 3/4", "#216B99")):
        axes[0].plot(x, [float(row[key]) for row in rows], "o-", color=color,
                     linewidth=2.1, markersize=4, label=label)
    axes[0].set_title("Contraction inside each stage is insufficient", loc="left", pad=16)
    axes[0].set_ylabel("Error relative to initial value (log scale)")
    axes[0].set_xlabel("Migration index; q = 1/2, a = 3, zero residual")
    for key, label, color in (("physical_error", "Physical error: 2^k", "#C84D3B"),
                              ("weighted_error", "Weighted error: (1/2)^k", "#216B99")):
        axes[1].plot(x, [float(row[key]) for row in rows], "o-", color=color,
                     linewidth=2.1, markersize=4, label=label)
    axes[1].set_title("Changing the norm can hide physical growth", loc="left", pad=16)
    axes[1].set_xlabel("Version index; norm weight grows as 4^k")
    for axis in axes:
        axis.set_yscale("log")
        axis.set_xticks(x)
        axis.grid(which="major", alpha=0.18)
        axis.axhline(1, color="#8C939C", linewidth=0.8, linestyle="--")
        axis.legend(frameon=False, loc="best")
    figure.suptitle("Cell morphology: two exact comparison-system counterexamples",
                    fontsize=15, x=0.07, ha="left", y=1.02)
    figure.text(0.07, -0.045,
                "Analytic sequences, not training results. Different dwell lengths use different numbers of state updates.",
                fontsize=9, color="#59616A")
    figure.tight_layout(pad=1.4)
    figure.savefig(output / "MORPHOLOGY_COUNTEREXAMPLES.png", dpi=170, bbox_inches="tight")
    figure.savefig(output / "MORPHOLOGY_COUNTEREXAMPLES.svg", bbox_inches="tight")
    plt.close(figure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    plot(parser.parse_args().output)
