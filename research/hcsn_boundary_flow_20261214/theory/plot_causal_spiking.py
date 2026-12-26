"""Render the fixed nonlinear evidence without selecting new cases."""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=ROOT/"theory/causal_spiking_v1")
    parser.add_argument("--output-prefix", type=Path, default=ROOT/"figures/causal_spiking_evidence")
    args = parser.parse_args()
    summary = json.loads((args.results/"summary.json").read_text())
    for name, expected in summary["files"].items():
        if hashlib.sha256((args.results/name).read_bytes()).hexdigest() != expected:
            raise ValueError("result identity changed: "+name)
    for suffix in (".png", ".svg"):
        if args.output_prefix.with_suffix(suffix).exists():
            raise FileExistsError("new figure paths required")
    def read(name):
        return json.loads((args.results/name).read_text())
    def trace(record):
        s = record["summary"]["trajectory_sample"]
        return np.array(s["times"]), np.array(s["states"])
    colors = {"below": "#2563eb", "above": "#d97706", "far": "#059669"}
    fig, axes = plt.subplots(3, 2, figsize=(13.6, 11.4), constrained_layout=True)
    for initial, style in (("local", "-"), ("large", "--")):
        t, y = trace(read(f"autonomous_below_{initial}.json"))
        axes[0, 0].plot(t, y[:, 0], style, lw=1.05, color=colors["below"] if initial == "local" else "#6b7280", label=initial+" initial state")
    axes[0, 0].set_title("A  Below crossing: quiet and spiking trajectories")
    axes[0, 0].set_xlabel("Model time")
    axes[0, 0].set_ylabel("Margin x")
    axes[0, 0].legend(loc="upper right", fontsize=8)
    record = read("autonomous_above_local.json")
    t, y = trace(record)
    axes[0, 1].plot(t, y[:, 0], lw=1.1, color=colors["above"])
    first = next(e["time"] for e in record["summary"]["events"]["spike_down"] if e["qualified_transverse"])
    axes[0, 1].axvline(first, color="#9ca3af", ls=":", lw=1)
    axes[0, 1].text(first+20, -.17, f"first downward crossing: {first:.2f}", fontsize=8)
    axes[0, 1].set_title("B  Above crossing: delayed growth from small perturbation")
    axes[0, 1].set_xlabel("Model time")
    axes[0, 1].set_ylabel("Margin x")
    for family in ("below", "above", "far"):
        t, y = trace(read(f"autonomous_{family}_large.json"))
        mask = t >= 1536
        axes[1, 0].plot(y[mask, 0], y[mask, 1], lw=1, color=colors[family], label=family)
    axes[1, 0].axvline(0, color="#111827", ls=":", lw=1)
    axes[1, 0].axvline(-.12, color="#9ca3af", ls="--", lw=.8)
    axes[1, 0].axvline(.2, color="#9ca3af", ls="--", lw=.8)
    axes[1, 0].set_title("C  Tail trajectories enter confinement strips")
    axes[1, 0].set_xlabel("Margin x")
    axes[1, 0].set_ylabel("Recovery h")
    axes[1, 0].legend(fontsize=8)
    for case, color, label in (("first_only", "#111827", "first pulse only"),
                              ("pair_4", "#7c3aed", "second onset 4"),
                              ("pair_64", "#dc2626", "second onset 64")):
        t, y = trace(read(f"pulse_below_{case}.json"))
        mask = t <= 160
        axes[1, 1].plot(t[mask], y[mask, 0], lw=1.1, color=color, label=label)
    axes[1, 1].set_title("D  Below crossing: pulses perturb an ongoing spike train")
    axes[1, 1].set_xlabel("Model time")
    axes[1, 1].set_ylabel("Margin x")
    axes[1, 1].legend(fontsize=8)
    for family in ("below", "above", "far"):
        rows = read(f"pulse_comparison_{family}.json")["comparisons"]
        delays = [r["second_onset"] for r in rows]
        response = [r["margin_response_relative_to_first_pulse"] for r in rows]
        advance = [r["first_event_advance_against_first_only"] for r in rows]
        axes[2, 0].plot(delays, response, "o-", ms=4, lw=1.2, color=colors[family], label=family)
        axes[2, 1].plot(delays, advance, "o-", ms=4, lw=1.2, color=colors[family], label=family)
    axes[2, 0].set_title("E  Incremental margin response is not monotone")
    axes[2, 0].set_ylabel("Pair-minus-single response / first response")
    axes[2, 1].set_title("F  Second pulse can advance or delay the next spike")
    axes[2, 1].set_ylabel("Next-spike advance against first-only baseline")
    for axis in axes[2]:
        axis.set_xlabel("Second pulse onset (model time)")
        axis.legend(fontsize=8)
    for axis in (axes[0, 0], axes[0, 1], axes[1, 1], axes[2, 1]):
        axis.axhline(0, color="#9ca3af", ls=":", lw=.8)
    for axis in axes.ravel():
        axis.grid(alpha=.18)
        axis.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Frozen four-state HCSN: finite nonlinear and paired-pulse evidence", fontsize=15)
    args.output_prefix.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output_prefix.with_suffix(".png"), dpi=180)
    fig.savefig(args.output_prefix.with_suffix(".svg"))
    plt.close(fig)
    print(str(args.output_prefix.with_suffix(".png")))


if __name__ == "__main__":
    main()
