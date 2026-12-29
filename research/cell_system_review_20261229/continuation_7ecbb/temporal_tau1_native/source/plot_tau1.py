#!/usr/bin/env python3
"""Render already-qualified Rust traces; floating point is used only for plotting."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report_bytes = args.report.read_bytes()
    report = json.loads(report_bytes)
    if report["status"] != "accepted_functional_integer_and_codec_checks":
        raise ValueError("an accepted complete integer/codec report is required")
    if report["rows_checked"] != 13480 or len(report["scenarios"]) != 33:
        raise ValueError("unexpected scientific workload")
    if hashlib.sha256((args.traces / "MANIFEST.json").read_bytes()).hexdigest() != report["manifest_sha256"]:
        raise ValueError("manifest identity changed")
    traces = {}
    for record in report["scenarios"]:
        raw = (args.traces / (record["scenario"] + ".jsonl")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != record["raw_sha256"]:
            raise ValueError("trace identity changed")
        if record["kind"] != "main":
            continue
        values = []
        for line in raw.splitlines():
            row = json.loads(line)
            pair = row["state"] if row["type"] == "initial" else row["after"]
            # Subtract exact integers before conversion to display units.
            values.append(max(abs(int(a) - int(b)) for a, b in zip(pair[0]["q61"], pair[1]["q61"], strict=True)))
        traces[record["scenario"]] = (record, values)
    if len(traces) != 32:
        raise ValueError("missing main scenario")
    args.output.mkdir(exist_ok=False)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "pdf.fonttype": 42, "savefig.facecolor": "white"})
    figure, axes = plt.subplots(2, 4, figsize=(15, 7.2), sharex=True, sharey=True)
    event = np.arange(421)
    scale = 1 << 37
    colors = ("#146C94", "#A75D38")
    for row, schedule in enumerate(("sync", "rr")):
        for column, delay in enumerate((0, 1, 3, 9)):
            axis = axes[row, column]
            entries = [traces[f"seed{seed}-d{delay}-{schedule}"] for seed in (0, 1, 17, 97)]
            values = np.array([[value / scale for value in items] for _, items in entries])
            record = entries[0][0]
            bound = int(record["S_q61"]) / scale + np.power(0.75, event // (record["B"] + delay)) * (int(record["M0_q61"]) / scale)
            axis.fill_between(event, values.min(axis=0), values.max(axis=0), color=colors[row], alpha=0.18, label="Four-seed range")
            axis.plot(event, np.median(values, axis=0), color=colors[row], linewidth=1.7, label="Observed median")
            axis.plot(event, bound, color="#403D39", linestyle="--", linewidth=1.2, label="Frozen comparison bound")
            axis.axhline(int(record["S_q61"]) / scale, color="#8D99AE", linewidth=0.7, linestyle=":")
            axis.set_yscale("symlog", linthresh=1)
            axis.set_ylim(0, 5e8)
            axis.set_xlim(0, 420)
            axis.grid(alpha=0.18, which="major")
            axis.set_title(f"{'Synchronous' if schedule == 'sync' else 'Round robin'}: B={record['B']}, D={delay}")
            if row == 1:
                axis.set_xlabel("Global event index")
            if column == 0:
                axis.set_ylabel("Maximum paired error\n(Q24 integer LSB units)")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.052))
    figure.suptitle("TemporalTraceV2: exact Rust feedback trajectories and the frozen error envelope", fontsize=15, y=0.98)
    figure.text(0.5, 0.015, "32 fixed scenarios; 420 events each. Shading is the four-seed range, not a confidence interval.\nSynchronous events update 7 coordinates; round-robin events update 1. Event count is not matched compute cost.", ha="center", fontsize=9)
    figure.tight_layout(rect=(0.015, 0.12, 0.995, 0.94))
    for extension in ("png", "pdf"):
        figure.savefig(args.output / ("temporal_tau1_feedback." + extension), dpi=180, metadata={"Creator": "Hepta exact trace analysis"})
    plt.close(figure)
    (args.output / "PLOT_PROVENANCE.json").write_text(json.dumps({"schema": "hepta.temporal-feedback.plot.v1", "report_sha256": hashlib.sha256(report_bytes).hexdigest(), "manifest_sha256": report["manifest_sha256"], "main_scenarios_plotted": 32, "negative_control_plotted": False, "acceptance_uses_floating_point": False, "new_kernel_calls": 0}, indent=2) + "\n")


if __name__ == "__main__":
    main()
