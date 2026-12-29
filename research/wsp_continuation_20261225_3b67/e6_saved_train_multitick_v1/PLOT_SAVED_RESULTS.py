"""Render already-saved exact reports; no world, model or selection evaluation."""
from fractions import Fraction
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
INPUTS = {
    "single": ROOT.parent / "e6_saved_train_antichain_v1/collected_q1/prepared_v1/train_q1/POOLED_REPORT.json",
    "combined": ROOT / "data_q1/POOLED_REPORT.json",
    "audit": ROOT / "ROOT_SAVED_POOLED_AUDIT.json",
}


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    before = {name: identity(path) for name, path in INPUTS.items()}
    data = {name: json.loads(path.read_text()) for name, path in INPUTS.items()}
    old, new, audit = data["single"], data["combined"], data["audit"]
    assert old["baseline"] == new["baseline"]
    assert audit["passed"] and not audit["policy_implemented_as_shared_weights"]
    assert [row["tick"] for row in old["plans"]] == list(range(7))
    rows = [("E6", old["baseline"])] + [("t" + str(row["tick"]), row["metrics"]) for row in old["plans"]]
    rows.append(("All 7", new["composite"]))
    out = ROOT / "figures"
    out.mkdir(exist_ok=False)
    exact = {label: {key: metrics[key] for key in ("mean", "risk", "calls", "J")} for label, metrics in rows}
    (out / "METRICS_EXACT.json").write_text(json.dumps(exact, indent=2) + "\n")
    with (out / "METRICS_DISPLAY.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["policy", "mean", "CVaR_95_loss", "expected_calls", "NDU"])
        for label, metrics in rows:
            writer.writerow([label] + [format(float(Fraction(metrics[key])), ".17g") for key in ("mean", "risk", "calls", "J")])
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "svg.fonttype": "none", "pdf.fonttype": 42,
                         "axes.titleweight": "bold", "figure.facecolor": "#f8fafc", "axes.facecolor": "#ffffff"})
    fig, axes = plt.subplots(2, 2, figsize=(12.8, 8.5))
    colors = ["#7c8798"] + ["#286ea6"] * 7 + ["#d17724"]
    panels = [("J", "NDU  ·  higher is better", (-0.15, 0.012)),
              ("mean", "Mean net outcome  ·  higher is better", (0.21, 0.30)),
              ("risk", "CVaR 95% loss  ·  lower is better", (1.18, 1.23)),
              ("calls", "Expected calls  ·  lower is better", (4.0, 7.0))]
    labels = [label for label, _metrics in rows]
    for ax, (key, title, ylim) in zip(axes.flat, panels):
        values = [float(Fraction(metrics[key])) for _label, metrics in rows]
        ax.axhline(values[0], color=colors[0], linestyle=(0, (4, 3)), linewidth=1.1, zorder=0)
        ax.plot(range(1, 8), values[1:8], color="#286ea6", alpha=0.35, linewidth=1.0)
        ax.scatter(range(9), values, s=[75] + [49] * 7 + [110], color=colors, edgecolors="white", linewidths=1.1, zorder=3)
        if key == "J":
            ax.axhline(0, color="#ab4444", linewidth=0.8, alpha=0.55)
            ax.text(0.03, 0.95, "All policies remain below zero NDU", transform=ax.transAxes, va="top", color="#8c3939", fontsize=10)
        for index in (0, 8):
            ax.annotate(f"{values[index]:.5f}" if key == "J" else f"{values[index]:.4f}",
                        (index, values[index]), xytext=(0, 11), textcoords="offset points",
                        ha="center", fontsize=10, color=colors[index], weight="bold")
        ax.set_title(title, loc="left", fontsize=13, pad=12)
        ax.set_xticks(range(9), labels)
        ax.set_xlim(-0.7, 8.7)
        ax.set_ylim(*ylim)
        ax.grid(axis="y", color="#e9edf2", linewidth=0.8)
        ax.tick_params(axis="both", length=0, pad=7)
    fig.suptitle("E6: composing saved TRAIN policy improvements", x=0.065, y=0.97,
                 ha="left", fontsize=20, weight="bold", color="#172b45")
    fig.text(0.065, 0.925, "128 equally weighted worlds  |  exact finite-DAG distributions  |  fixed policies, no new search",
             ha="left", fontsize=11, color="#526277")
    fig.text(0.065, 0.055, "t0–t6: one predeclared tick at a time. All 7: union of all 377 previously selected state actions.",
             fontsize=10, color="#526277")
    fig.text(0.065, 0.029, "Abstract world/fee-indexed policies; shared-weight realization, new-data quality and production adoption remain unverified.",
             fontsize=9.5, color="#526277")
    fig.subplots_adjust(left=0.075, right=0.97, top=0.85, bottom=0.13, hspace=0.40, wspace=0.23)
    for suffix in ("png", "pdf", "svg"):
        fig.savefig(out / ("E6_TRAIN_POLICY_COMPOSITION." + suffix), dpi=180)
    plt.close(fig)
    after = {name: identity(path) for name, path in INPUTS.items()}
    assert before == after
    files = {p.name: identity(p) for p in sorted(out.iterdir()) if p.is_file()}
    (out / "PLOT_PROVENANCE.json").write_text(json.dumps({
        "source_before": before, "source_after_equal": before == after, "files": files,
        "no_new_model_or_world_queries": True, "no_selection_pass": True,
        "drawing_only": True, "display_values": "binary64 conversion of saved exact rational values",
        "matplotlib": matplotlib.__version__, "script": identity(Path(__file__)),
    }, indent=2) + "\n")
    print(json.dumps({"files": files, "source_before_after_equal": True}, sort_keys=True))


if __name__ == "__main__":
    main()
