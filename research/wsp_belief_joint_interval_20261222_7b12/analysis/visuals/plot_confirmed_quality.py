"""Plot only complete saved confirmation results, without statistical CIs."""
import argparse
import csv
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, ScalarFormatter


LABELS = {
    "parent": "Parent E6",
    "old49": "Prior direct edit (old49)",
    "old_gradient49": "Prior gradient edit",
    "lp49": "New LP / 49 parameters",
    "adam49": "New Adam / 49 parameters",
    "brier_only": "Brier guard only",
    "stopping_only": "Stopping guard only",
    "joint_no_sign": "Joint guard, no sign test",
    "joint": "Joint guard",
    "joint_gradient": "Joint guard / prior gradient",
    "unknown_joint": "Unknown-law identity guard",
    "analytic_joint": "Analytic-bank joint guard",
}
TITLES = ("Mean canonical payoff change", "Pooled loss-CVaR95 change", "Root Brier change")
METRICS = ("mean_payoff", "pooled_loss_cvar95", "root_brier")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def color(arm):
    if arm == "parent":
        return "#333333"
    if arm in ("old49", "lp49"):
        return "#0072B2"
    if arm in ("old_gradient49", "adam49"):
        return "#D55E00"
    return "#009E73"


def display_rows(quality):
    need(quality["confirmation_worlds"] == 128, "exact 128-world confirmation required")
    need(len(quality["arms"]) == 12 and set(quality["arms"]) == set(LABELS), "all 12 declared arms required")
    need(quality["production_NDU_claimed"] is False, "do not relabel the research objective")
    rows = []
    for law in ("learned", "independent"):
        arms = quality["groups"][law]["all"]["arms"]
        base_brier = list(map(F, arms["parent"]["linear_means"]["brier"]))
        for arm in quality["arms"]:
            value = arms[arm]
            need(value["worlds"] == 128, "complete pooled world mixture required")
            brier = list(map(F, value["linear_means"]["brier"]))
            intervals = (
                list(map(F, value["vs_parent"]["mean_delta_interval"])),
                list(map(F, value["vs_parent"]["cvar95_delta_interval"])),
                [brier[0]-base_brier[1], brier[1]-base_brier[0]],
            )
            for metric, (lower, upper) in zip(METRICS, intervals):
                need(lower <= upper, "valid directed numerical interval")
                midpoint = (lower+upper)/2
                rows.append({"law": law, "arm": arm, "metric": metric,
                    "lower_exact": str(lower), "upper_exact": str(upper),
                    "display_midpoint": float(midpoint), "numerical_width": str(upper-lower),
                    "statistical_confidence_interval": False})
    return rows


def plot(evidence, output):
    summary = json.loads((evidence/"summary.json").read_bytes())
    need(summary["status"] == "completed", "failed or incomplete runs must not be plotted")
    quality = json.loads((evidence/"quality_summary.json").read_bytes())
    fit = json.loads((evidence/"development/fit.json").read_bytes())
    protocol = json.loads((evidence/"FROZEN_PROTOCOL.json").read_bytes())
    need(protocol["sampling"]["confirmation_worlds"] == 128, "frozen sample size")
    need(set(protocol["arms"]) == set(quality["arms"]), "frozen arm identity")
    rows = display_rows(quality)
    order = quality["arms"]
    values = {(r["law"], r["metric"], r["arm"]): r["display_midpoint"] for r in rows}
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
        "svg.fonttype": "none", "axes.spines.top": False, "axes.spines.right": False,
        "axes.spines.left": False, "axes.grid": False, "axes.titleweight": "bold"})
    fig, axes = plt.subplots(3, 2, figsize=(15, 15.5), sharey=True)
    for ri, (metric, title) in enumerate(zip(METRICS, TITLES)):
        magnitude = max(abs(values[law, metric, arm]) for law in ("learned", "independent") for arm in order)
        span = max(magnitude * 1.42, 1e-6)
        for ci, law in enumerate(("learned", "independent")):
            ax = axes[ri, ci]
            ax.axvline(0, color="#808080", linewidth=1.0, zorder=1)
            for i, arm in enumerate(order):
                value = values[law, metric, arm]
                ax.hlines(i, 0, value, color=color(arm), linewidth=1.8, alpha=.75, zorder=2)
                ax.scatter([value], [i], color=color(arm), s=43 if arm == "parent" else 34,
                           marker="D" if arm == "parent" else "o", zorder=3)
                direction = 1 if value >= 0 else -1
                label = "0" if value == 0 else f"{value:+.4g}"
                ax.text(value+direction*span*.025, i, label, va="center",
                        ha="left" if direction > 0 else "right", fontsize=8.6, color="#333333")
            ax.set_xlim(-span, span)
            ax.set_ylim(len(order)-.4, -.7)
            ax.set_yticks(range(len(order)), [LABELS[a] for a in order])
            ax.tick_params(axis="y", length=0, labelleft=ci == 0)
            ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
            formatter = ScalarFormatter(useMathText=True)
            formatter.set_powerlimits((-3, 3))
            ax.xaxis.set_major_formatter(formatter)
            ax.grid(axis="x", color="#dddddd", linewidth=.6, alpha=.7)
            ax.set_axisbelow(True)
            ax.set_title(title, fontsize=11, pad=14)
            ax.set_xlabel("Change vs parent; higher is better" if metric == "mean_payoff"
                          else "Change vs parent; lower is better", fontsize=9)
    fig.suptitle("E6 weight edits and online guards\n128 confirmation worlds · 12 arms · saved exact payoff evaluations",
                 fontsize=17, fontweight="bold", y=.985)
    fig.text(.40, .924, "Learned transition law", ha="center", fontsize=13, fontweight="bold")
    fig.text(.79, .924, "Independent transition law", ha="center", fontsize=13, fontweight="bold")
    legend = [
        Line2D([0], [0], marker="D", color="#333333", linestyle="", label="Parent reference"),
        Line2D([0], [0], marker="o", color="#0072B2", linestyle="", label="Direct parameter edits"),
        Line2D([0], [0], marker="o", color="#D55E00", linestyle="", label="Gradient parameter edits"),
        Line2D([0], [0], marker="o", color="#009E73", linestyle="", label="Online controllers"),
    ]
    fig.legend(handles=legend, ncol=4, loc="upper center", bbox_to_anchor=(.57, .952), frameon=False, fontsize=9)
    failed = [arm for arm in ("lp49", "adam49")
              if not fit["arms"][arm]["actual_producer_validation"]["passed"]]
    contract_note = ("Development weight contract failed: " + ", ".join(failed) + ". These proposals are not accepted repairs.\n") if failed else ""
    caption = (
        "All panels use the equal mixture of 64 IID and 64 original-domain OOD confirmation worlds.\n"
        "Points are display midpoints of directed numerical bounds; no statistical confidence intervals are plotted.\n"
        "CVaR is computed from the pooled payoff distribution, not averaged per-world CVaR. Root Brier is separate.\n"
        + contract_note +
        "Aggregate gains can coexist with per-world regressions; see the independent exact-CDF audit.\n"
        "This finite-world research evaluation is not production NDU, market return, or evidence of live-trading improvement."
    )
    fig.text(.02, .022, caption, ha="left", va="bottom", fontsize=9, linespacing=1.45, color="#444444")
    fig.subplots_adjust(left=.245, right=.985, top=.89, bottom=.12, wspace=.14, hspace=.37)
    output.mkdir(parents=True, exist_ok=True)
    png, svg = output/"e6_confirm128_quality.png", output/"e6_confirm128_quality.svg"
    fig.savefig(png, dpi=190, facecolor="white", metadata={"Software": "Matplotlib; saved Hepta confirmation evidence"})
    fig.savefig(svg, facecolor="white", metadata={"Creator": "Hepta independent analysis", "Date": "2026-12-22"})
    plt.close(fig)
    with (output/"display_values.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    provenance = {"schema": "hepta.wsp.confirm128.figure.v1", "caption": caption,
        "sources": {name: identity(evidence/name) for name in ("summary.json", "quality_summary.json", "FROZEN_PROTOCOL.json", "development/fit.json")},
        "plot_script": identity(Path(__file__)), "failed_development_weight_contracts": failed,
        "display_rows": len(rows), "all_arms": order, "directed_bounds_displayed_as_midpoints": True,
        "statistical_confidence_intervals_plotted": False, "production_NDU_claimed": False,
        "outputs": {p.name: identity(p) for p in (png, svg)}}
    (output/"figure_provenance.json").write_text(json.dumps(provenance, indent=2)+"\n")
    return provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_directory", type=Path)
    parser.add_argument("--output-directory", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    print(json.dumps(plot(args.evidence_directory, args.output_directory)))


if __name__ == "__main__":
    main()
