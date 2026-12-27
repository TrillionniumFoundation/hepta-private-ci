"""Plot every family result; the two panels use different frozen seeds."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
METHODS = ["recursive", "fixed_discount", "unit", "shared_broadcast"]
LABELS = ["Exact recursive", "Fixed discount", "Unit propagation", "Shared / tied"]
COLORS = ["#255FAD", "#B4781D", "#26846B", "#9467A3"]


def main():
    figure, axes = plt.subplots(1, 2, figsize=(12.8, 5.8), sharey=True)
    sources = {}
    for ax, phase, title in zip(axes, ["t4", "t5"], [
        "T4: common raw learning rate", "T5: fixed proposal radius"
    ]):
        path = ROOT / phase / "local" / "RESULT.json"
        record = json.loads(path.read_text())
        values = [[row["methods"][method]["gain_over_initial"]
                   for row in record["families"]] for method in METHODS]
        sources[phase] = {
            "path": str(path.relative_to(ROOT)),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "seed_order": [row["seed"] for row in record["families"]],
            "gains": dict(zip(METHODS, values)),
        }
        for index, (ys, color) in enumerate(zip(values, COLORS)):
            xs = [index + (i % 6 - 2.5) * 0.035 for i in range(len(ys))]
            ax.scatter(xs, ys, color=color, s=24, alpha=0.72,
                       linewidth=0.3, edgecolor="white")
            mean = sum(ys) / len(ys)
            ax.plot([index - 0.23, index + 0.23], [mean, mean],
                    color=color, linewidth=3)
        ax.axhline(0, color="#444444", linewidth=0.8, linestyle="--")
        ax.set_xticks(range(4), LABELS, rotation=22, ha="right")
        ax.set_title(title, fontsize=13, fontweight="bold")
        ax.grid(axis="y", alpha=0.18)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Assessment NDU gain over the zero policy")
    figure.suptitle("Finite-model NDU credit: all 24 families per arm", fontsize=16)
    figure.text(0.5, 0.02,
        "Dots: individual families. Bars: means. Different seeds across panels; "
        "cross-panel differences are not a causal effect estimate.\n"
        "9,216 HIA scalar updates per study; forward, gradients and assessment use Python.",
        ha="center", fontsize=9, color="#444444")
    figure.tight_layout(rect=[0, 0.13, 1, 0.94])
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    figure.savefig(out / "ndu_credit_comparison.png", dpi=180)
    figure.savefig(out / "ndu_credit_comparison.svg")
    svg = out / "ndu_credit_comparison.svg"
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    (out / "SOURCE_VALUES.json").write_text(
        json.dumps(sources, indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    main()
