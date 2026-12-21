"""Post-observation descriptive time pricing; never trains or scores a model."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def run(args):
    expected = {"cost": "74655eb027e7cd3a40afd041aace547ba401884d63e4b44ec13275242d939a38",
                "quality": "c452a0a2931c8484c9facf75cbedba08cb1ecd63f1e02170162ebc111c45e2f2"}
    assert sha(args.cost) == expected["cost"] and sha(args.quality) == expected["quality"]
    cost, quality = read(args.cost), read(args.quality)
    comparisons = {(r["candidate"], r["baseline"]): r for r in cost["comparisons"]}
    same = comparisons[("hia_confidence", "confidence")]
    assert same["same_payload_observed"] and same["same_route_and_ledger_observed"]
    names = ("static", "original", "confidence", "hia_confidence")
    labels = ("Static T", "Original actor", "Confidence", "HIA bridge")
    keys = ("static_T", "original_greedy", "confidence_greedy", "confidence_greedy")
    rows = {}
    for name, label, key in zip(names, labels, keys):
        obs = cost["policies"][name]
        rows[name] = dict(label=label, quality=quality["aggregate"]["policies"][key]["G"],
                         seconds=obs["pooled_requests"]["wall_ns"]["mean"] / 1e9,
                         macs=obs["pooled_requests"]["macs"]["mean"])
    base = rows["static"]
    for row in rows.values():
        row["delta_quality"] = row["quality"] - base["quality"]
        row["delta_seconds"] = row["seconds"] - base["seconds"]
        row["mean_substitution_time_price_crossing"] = (
            row["delta_quality"] / row["delta_seconds"]
            if row["delta_quality"] > 0 and row["delta_seconds"] > 0 else None)
    pairs = {}
    for name in ("confidence", "hia_confidence"):
        pairs[name] = [r["wall_ns_mean_ratio"] for r in comparisons[(name, "static")]["paired"]]
    pairs["original"] = [a["wall_ns_mean_ratio"] / b["wall_ns_mean_ratio"] for a, b in
                         zip(comparisons[("confidence", "static")]["paired"],
                             comparisons[("confidence", "original")]["paired"])]
    nested, requests, worker_sources = Counter(), 0, {}
    run_manifest = read(args.run / "RUN.json")
    assert sha(args.run / "RUN.json") == cost["run_sha256"]
    for job in run_manifest["observed_jobs"]:
        if job["policy"] != "hia_confidence":
            continue
        path = args.run / job["directory"] / "result/summary.json"
        assert sha(path) == job["summary_sha256"]
        value = read(path)
        nested.update(value["hia_nested_time_ns"])
        requests += value["measured_paths"]
        worker_sources[job["directory"]] = sha(path)
    bridge = {k: v / requests / 1e6 for k, v in nested.items()}
    partition = dict(conversion=bridge["conversion_ns"], validated_ffi=bridge["selector_ffi_ns"],
        remaining_bridge=bridge["control_bridge_ns"] - bridge["conversion_ns"] - bridge["selector_ffi_ns"],
        remaining_request=rows["hia_confidence"]["seconds"] * 1000 - bridge["control_bridge_ns"])
    assert min(partition.values()) >= 0
    values = dict(schema="hepta.ndu.runtime-cost.interpretation.v1", post_observation_analysis=True,
                  inputs_sha256=expected, worker_summary_sha256=worker_sources,
                  rows=rows, paired_wall_ratios=pairs, nested_hia_ms=bridge, partition_hia_ms=partition,
                  time_price_units="quality utility per second", time_price_estimated_from_preferences=False,
                  frozen_policy_trained_for_measured_time=False, uncertainty_intervals=False,
                  same_hia_f64_payload=True, labels_or_evaluator_read=False)
    destination = args.output
    destination.mkdir(parents=True, exist_ok=True)
    write(destination / "PLOT_VALUES.json", values)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.titleweight": "bold", "axes.titlepad": 12,
                         "figure.facecolor": "white", "axes.facecolor": "white"})
    fig, axes = plt.subplots(2, 2, figsize=(13.2, 9.4))
    colors = {"static": "#334155", "original": "#d97706", "confidence": "#2563eb", "hia_confidence": "#0d9488"}
    ax = axes[0, 0]
    candidates = ("original", "confidence", "hia_confidence")
    x = np.arange(3)
    ax.bar(x - .18, [rows[n]["macs"] / base["macs"] for n in candidates], .32,
           color="#e9a23b", label="Linear MAC ratio")
    ax.bar(x + .18, [rows[n]["seconds"] / base["seconds"] for n in candidates], .32,
           color="#3b82f6", label="Pooled wall ratio")
    for i, name in enumerate(candidates):
        ax.scatter(i + .18 + np.linspace(-.09, .09, 12), pairs[name], s=17,
                   color="#172554", alpha=.67, zorder=4)
    ax.axhline(1, color="#64748b", linestyle="--", linewidth=1)
    ax.set(xticks=x, xticklabels=[rows[n]["label"] for n in candidates], ylabel="Ratio to static T",
           title="A  Less MAC does not imply less elapsed time")
    ax.legend(frameon=False, fontsize=9)
    ax.text(0, -.22, "Dots: all 12 model-seed × round comparisons; no confidence interval.",
            transform=ax.transAxes, fontsize=8.5, color="#475569")
    ax = axes[0, 1]
    for name in names:
        row = rows[name]
        ax.scatter(row["seconds"] * 1000, row["quality"], s=90, color=colors[name], zorder=4)
        offset = (5, -18) if name == "hia_confidence" else (5, 8)
        ax.annotate(row["label"], (row["seconds"] * 1000, row["quality"]),
                    xytext=offset, textcoords="offset points", fontsize=9)
    ax.plot([base["seconds"] * 1000, rows["confidence"]["seconds"] * 1000],
            [base["quality"], rows["confidence"]["quality"]], color="#94a3b8", linestyle="--")
    ax.set(xlabel="Observed mean request wall time (ms)", ylabel="Same-path terminal quality G",
           title="B  Quality and time form a tradeoff", xlim=(.28, .72), ylim=(.637, .653))
    ax = axes[1, 0]
    prices = np.linspace(0, 80, 321)
    for name in candidates:
        row = rows[name]
        ax.plot(prices, row["delta_quality"] - prices * row["delta_seconds"],
                color=colors[name], linewidth=2, label=row["label"])
        crossing = row["mean_substitution_time_price_crossing"]
        if crossing is not None:
            ax.scatter([crossing], [0], color=colors[name], s=35, zorder=4)
            ax.annotate(f"{crossing:.2f}", (crossing, 0), xytext=(3, 8), textcoords="offset points", fontsize=9)
    ax.axhline(0, color="#64748b", linestyle="--", linewidth=1)
    ax.set(xlabel="Assumed time price (utility / second)", ylabel="Δ(G − price × time) vs static T",
           title="C  Descriptive sensitivity of the frozen choices")
    ax.legend(frameon=False, fontsize=9, loc="lower left")
    ax = axes[1, 1]
    shades = ("#0d9488", "#2563eb", "#a78bfa", "#cbd5e1")
    left = 0
    for (name, value), color in zip(partition.items(), shades):
        ax.barh([0], [value], left=left, color=color, height=.45,
                label=f"{name.replace('_', ' ')}: {value:.4f} ms")
        left += value
    ax.set(xlabel="Mean HIA-bridge request wall time (ms)", yticks=[],
           title="D  Nested timing scopes, counted once", xlim=(0, .66), ylim=(-.6, .6))
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, -.5), fontsize=9, ncol=2)
    ax.text(0, .92, "Validated FFI includes packing and checks; bare native time is not isolated.",
            transform=ax.transAxes, fontsize=8.5, color="#475569")
    for ax in axes.flat:
        ax.grid(axis="y", alpha=.15)
        ax.set_axisbelow(True)
    fig.suptitle("Measured execution changes the cost picture", fontsize=19, fontweight="bold", y=.99)
    fig.text(.5, .955, "3,823 reused external inputs × 3 models × 4 fixed configurations × 4 repetitions",
             ha="center", fontsize=10.5, color="#475569")
    fig.text(.5, .018, "Instrumented batch-one CPU profile; fixed weights and output samples. All repetitions retained. "
             "No transport, durable commit, GPU, energy or population speed guarantee.", ha="center", fontsize=8.3, color="#475569")
    fig.tight_layout(rect=(0, .055, 1, .94), h_pad=4.2, w_pad=3)
    stem = destination / "Hepta_NDU_Actual_Cost_Tradeoff_20261221"
    for extension in ("png", "svg", "pdf"):
        fig.savefig(stem.with_suffix("." + extension), dpi=190, bbox_inches="tight")
    plt.close(fig)
    write(destination / "PLOT_PROVENANCE.json", dict(script_sha256=sha(__file__),
        values_sha256=sha(destination / "PLOT_VALUES.json"), inputs_sha256=expected,
        matplotlib_version=matplotlib.__version__, numpy_version=np.__version__,
        files={stem.with_suffix("." + e).name: sha(stem.with_suffix("." + e)) for e in ("png", "svg", "pdf")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cost", "quality", "run", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    run(parser.parse_args())
