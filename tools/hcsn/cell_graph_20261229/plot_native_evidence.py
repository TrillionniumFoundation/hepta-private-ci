"""Plot complete frozen numerical traces; does not run or train a model."""

import argparse
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["svg.hashsalt"] = "hepta-native-graph-20261229"
import matplotlib.pyplot as plt
import numpy as np


def plot(directory, output):
    raw_summary = (directory / "RESULT.json").read_bytes()
    summary = json.loads(raw_summary)
    if not summary["all_complete_traces_equal_reference"] or summary["runs"] != 32:
        raise ValueError("Expected complete 32-run native qualification")
    rows = summary["results"]
    fig, axes = plt.subplots(2, 2, figsize=(11.4, 8.5), sharex=True, sharey=True)
    inputs = {"RESULT.json": hashlib.sha256(raw_summary).hexdigest()}
    colors = {"synchronous": "#067A97", "round_robin": "#8752BA"}
    for ax, delay in zip(axes.flat, (0, 1, 3, 9)):
        for schedule in ("synchronous", "round_robin"):
            selected = [r for r in rows if r["max_delay"] == delay
                        and r["schedule"] == schedule]
            if sorted(r["seed"] for r in selected) != [0, 1, 17, 97]:
                raise ValueError("Seed coverage mismatch")
            trajectories, bounds = [], []
            for row in selected:
                packed = (directory / row["trace"]).read_bytes()
                raw = gzip.decompress(packed)
                if hashlib.sha256(raw).hexdigest() != row["trace_sha256"]:
                    raise ValueError("Trace identity mismatch")
                inputs[row["trace"]] = hashlib.sha256(packed).hexdigest()
                trace = json.loads(raw)
                values = [max(trace["initial_history"][-1])]
                values.extend(max(event[3]) for event in trace["events"])
                if len(values) != 421 or values[-1] != Fraction(row["check"]["final_normalized_error"]):
                    raise ValueError("Recorded state/error mismatch")
                trajectories.append(values)
                span = (1 if schedule == "synchronous" else 7) + delay
                initial_excess = Fraction(row["check"]["initial_excess"])
                bounds.append([float(36 + Fraction(3, 4) ** (t // span) * initial_excess)
                               for t in range(421)])
            data, envelope = np.array(trajectories), np.array(bounds)
            color = colors[schedule]
            label = "Synchronous" if schedule == "synchronous" else "Round robin"
            ax.fill_between(range(421), data.min(axis=0), data.max(axis=0),
                            color=color, alpha=0.16)
            ax.plot(data.max(axis=0), color=color, lw=1.7, label=label + " observed max")
            ax.plot(envelope.max(axis=0), color=color, lw=1.1, ls="--",
                    alpha=0.8, label=label + " finite bound")
        ax.axhline(36, color="#526070", lw=1, ls=":", label="Asymptotic radius = 36")
        ax.set_title(f"Maximum delay D = {delay}", loc="left", fontsize=12, weight="bold")
        ax.set_yscale("log")
        ax.set_ylim(8, 2e8)
        ax.set_xlim(0, 420)
        ax.grid(True, which="major", alpha=0.16)
        for edge in ("top", "right"):
            ax.spines[edge].set_visible(False)
    axes[1, 1].annotate("At step 420: maximum round-robin state = 284",
                        xy=(420, 284), xytext=(75, 2000), fontsize=8,
                        arrowprops={"arrowstyle": "->", "color": "#8752BA"})
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=2, fontsize=9,
               bbox_to_anchor=(0.5, 0.005), frameon=False)
    fig.suptitle("HIA native graph: observed trajectories and finite-time bounds",
                 x=0.08, ha="left", fontsize=15, weight="bold")
    fig.text(0.08, 0.925, "32 synthetic numerical graphs · 4 seeds · local and Colab traces match exactly",
             fontsize=10, color="#526070")
    fig.supxlabel("Completed graph transitions", y=0.11, fontsize=11)
    fig.supylabel("Maximum normalized comparison state (integer units)", x=0.015, fontsize=11)
    fig.subplots_adjust(left=0.09, right=0.98, top=0.88, bottom=0.18, hspace=0.25, wspace=0.13)
    output.mkdir(parents=True, exist_ok=True)
    for extension in ("png", "svg"):
        target = output / ("native_graph_bounds." + extension)
        options = {"metadata": {"Date": None}} if extension == "svg" else {}
        fig.savefig(target, dpi=180, facecolor="white", **options)
        if extension == "svg":
            target.write_text("\n".join(line.rstrip() for line in target.read_text().splitlines()) + "\n")
    plt.close(fig)
    record = {"schema": "hepta.cell.native-graph-plot.v1", "input_sha256": inputs,
              "plot_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "new_native_calls": 0, "trained_role_network": False,
              "scope": "Visualization of existing complete numerical traces and existing finite bounds"}
    (output / "PLOT_SOURCES.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    plot(args.directory, args.output)
