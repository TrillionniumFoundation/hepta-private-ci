"""All registered two-token/protection results; no model execution."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import time
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser()
    for key in ("result", "outer", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    wall, cpu = time.monotonic(), time.process_time()
    raw, outer_raw = args.result.read_bytes(), args.outer.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "fd76ec1c17592e268b122d643bb0c96ee18a8dd5dd8dfb0ab873495cd7ad32e2"
    assert hashlib.sha256(outer_raw).hexdigest() == "9ca3fa484ad0af0658862f6461fb310d194a69919a3043c7e110b1e0ba283e73"
    result, outer = json.loads(raw), json.loads(outer_raw)
    summary = result["summary"]
    parent, candidate = summary["parent_protection_metrics"]["rows"], summary["candidate_protection_metrics"]["rows"]
    assert len(parent) == len(candidate) == 16
    rows = []
    for index, (before, after) in enumerate(zip(parent, candidate)):
        assert before["row"] == after["row"] == index
        assert after["nll"] - before["nll"] == after["nll_change"]
        assert (before["top1"] != after["top1"]) == after["top1_changed"]
        rows.append({"row": index, "label": before["label"], "parent_top1": before["top1"],
            "candidate_top1": after["top1"], "top1_changed": after["top1_changed"],
            "parent_nll": before["nll"], "candidate_nll": after["nll"], "nll_change": after["nll_change"],
            "parent_old_winner_margin": before["old_winner_margin"],
            "candidate_old_winner_margin": after["old_winner_margin"],
            "parent_eos_top1": before["eos_top1"], "candidate_eos_top1": after["eos_top1"]})
    steps = summary["greedy_steps"]
    assert len(steps) == 2 and summary["generated_tokens"] == [285, 0]
    assert all(s["target_logit"] - s["maximum_competitor_logit"] == s["target_margin"] for s in steps)
    assert result["protocol_completed"] and result["target_boundary_solved"] and result["parent_restored"]
    assert not result["protected_top1_preserved"] and [r["row"] for r in rows if r["top1_changed"]] == [12]
    args.out.mkdir(parents=True, exist_ok=False)
    with (args.out / "protection_rows.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    data = {"source_sha256": hashlib.sha256(raw).hexdigest(), "outer_sha256": hashlib.sha256(outer_raw).hexdigest(),
        "greedy_steps": steps, "protection_rows": rows, "all_registered_rows_in_original_order": True,
        "fresh_holdout": False, "source_arrays_independently_recomputed_here": False,
        "nll_mean_change": sum(r["nll_change"] for r in rows) / 16,
        "source_mean_difference": summary["candidate_protection_metrics"]["mean_nll"] - summary["parent_protection_metrics"]["mean_nll"],
        "actual_ordinary_counts": result["counts"], "outer_wall_seconds": outer["wall_seconds"]}
    (args.out / "PLOT_DATA.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
        "axes.spines.right": False, "axes.titleweight": "bold", "svg.hashsalt": "pft-two-token-v1"})
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.4), gridspec_kw={"width_ratios": [0.85, 1.5, 1.5]})
    navy, teal, orange, red = "#20354F", "#168B8A", "#DA9447", "#B84342"
    ax = axes[0]
    bars = ax.bar([0, 1], [s["target_margin"] for s in steps], width=0.55, color=teal)
    ax.axhline(0.5, color=navy, linestyle="--", linewidth=1.2, label="Acceptance margin 0.5")
    for bar, step in zip(bars, steps):
        ax.text(bar.get_x() + bar.get_width() / 2, step["target_margin"] + 0.035,
                f"{step['target_margin']:.6f}", ha="center", fontsize=10)
    ax.set(xticks=[0, 1], xticklabels=["Token 285", "EOS 0"], ylim=(0, 1.32),
        ylabel="Target minus largest competing logit", title="A  Actual greedy boundary")
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    ax.text(0.02, 0.06, "Full vocabulary: 50,304\nSecond step uses actual first token", transform=ax.transAxes, fontsize=8)
    ax = axes[1]; indices = np.arange(16)
    ax.bar(indices, [r["nll_change"] for r in rows], color=[red if r["top1_changed"] else orange for r in rows], width=0.75)
    ax.axhline(0, color=navy, linewidth=0.9)
    ax.annotate("Row 12: top-1 13 → 285", xy=(12, rows[12]["nll_change"]), xytext=(3.0, 0.375),
        arrowprops={"arrowstyle": "->", "color": red}, color=red, fontsize=9)
    ax.set(xticks=indices, xlabel="Exposed protection row", ylabel="Candidate NLL − parent NLL",
        ylim=(-0.018, 0.405), title="B  Protection NLL changes")
    ax.text(0.03, 0.74, f"Mean increase: {data['nll_mean_change']:.6f}", transform=ax.transAxes, fontsize=9)
    ax = axes[2]
    before = np.array([r["parent_old_winner_margin"] for r in rows]); after = np.array([r["candidate_old_winner_margin"] for r in rows])
    ax.vlines(indices, np.minimum(before, after), np.maximum(before, after), color="#9DAAB6", linewidth=1.4)
    ax.scatter(indices, before, s=35, facecolors="white", edgecolors=navy, label="Parent", zorder=3)
    ax.scatter(indices, after, s=22, color=teal, label="Candidate", zorder=4)
    ax.scatter([12], [after[12]], s=42, color=red, zorder=5)
    ax.axhline(0, color=navy, linestyle="--", linewidth=1)
    ax.annotate("−0.5061", xy=(12, after[12]), xytext=(10.0, -1.02), color=red, fontsize=9)
    ax.set(xticks=indices, xlabel="Exposed protection row", ylabel="Original winner minus strongest rival",
        ylim=(-1.25, 7.1), title="C  Original-winner margins")
    ax.legend(loc="upper left", frameon=False, fontsize=8)
    for ax in axes:
        ax.grid(axis="y", alpha=0.18); ax.set_axisbelow(True); ax.tick_params(labelsize=8)
    fig.suptitle("One closed-form head update: two-token target met, protection changed", fontsize=16, color=navy, y=0.98)
    fig.text(0.5, 0.035, "One fixed candidate • 6 forwards / 36 prompts / 4,610 token visits • 16 previously exposed protection rows • parent restored", ha="center", fontsize=10, color=navy)
    fig.subplots_adjust(left=0.06, right=0.985, bottom=0.19, top=0.83, wspace=0.36)
    for extension in ("png", "svg"):
        kwargs = {"dpi": 220} if extension == "png" else {"metadata": {"Date": None}}
        fig.savefig(args.out / ("two_token_boundary_actual." + extension), **kwargs)
    plt.close(fig)
    cost = {"author_postprocessing_wall_seconds": time.monotonic() - wall, "author_postprocessing_cpu_seconds": time.process_time() - cpu,
        "scientific_model_executed": False, "new_candidate_selected": False}
    files = {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(args.out.iterdir()) if p.is_file()}
    manifest = {"schema": "pft.two-token.actual-figure.v1", "files": files, "cost": cost,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (args.out / "FIGURE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
