"""Export actual JSON comparisons as PNG/SVG; never execute a scientific probe."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


NAVY, TEAL, CORAL, GRAY = "#19324D", "#087F8C", "#CF694E", "#73849A"


def style(axis):
    axis.set_facecolor("white")
    axis.spines[["top", "right"]].set_visible(False)
    axis.spines[["left", "bottom"]].set_color("#C8D1DC")
    axis.tick_params(colors=NAVY, labelsize=9)
    axis.set_axisbelow(True)
    axis.grid(axis="y", color="#DDE4ED", linewidth=0.7, alpha=0.8)


def export(figure, out, basename):
    paths = []
    for extension in ["png", "svg"]:
        path = out / (basename + "." + extension)
        if path.exists():
            raise FileExistsError(path)
        options = {"dpi": 220} if extension == "png" else {"metadata": {"Date": None}}
        figure.savefig(path, facecolor=figure.get_facecolor(), **options)
        paths.append(path)
    plt.close(figure)
    return paths


def outcome_figure(data, out):
    rows = data["protection_rows"]
    x = np.arange(16)
    fig, axes = plt.subplots(2, 2, figsize=(14.6, 9.4), gridspec_kw={"width_ratios": [1, 1.25]})
    fig.set_facecolor("#F6F8FC")
    for axis in axes.ravel():
        style(axis)
    axis = axes[0, 0]
    for offset, key, color, label in [(-0.18, "old", CORAL, "V1: no protection equalities"),
                                      (0.18, "protected", TEAL, "New: 16 protection rows")]:
        values = [s["target_margin"] for s in data["target_steps"] if s["run"] == key]
        bars = axis.bar(np.arange(2) + offset, values, width=0.31, color=color, label=label)
        for bar, value in zip(bars, values):
            axis.text(bar.get_x() + bar.get_width() / 2, value + 0.045, f"{value:.7f}",
                      ha="center", va="bottom", fontsize=8, color=NAVY)
    axis.axhline(0.5, color=GRAY, linestyle="--", linewidth=1.2)
    axis.text(1.42, 0.52, "Required 0.5", ha="right", va="bottom", color=GRAY, fontsize=9)
    axis.set(xticks=[0, 1], xticklabels=["Token 285", "EOS 0"], ylim=(0, 1.42),
             ylabel="Target logit − largest competing logit", title="A   Both candidates generated the full target")
    axis.legend(loc="upper left", fontsize=8.5, frameon=False)
    axis.text(0.02, 0.81, "50,304-way actual greedy; the actual first token is appended.",
              transform=axis.transAxes, color=GRAY, fontsize=8)
    axis = axes[0, 1]
    axis.grid(False)
    for y, key, label in [(1, "old", "V1 unprotected"), (0, "protected", "Protected")]:
        changed = [r[key + "_top1_changed"] for r in rows]
        axis.scatter(x, [y] * 16, s=115, color=[CORAL if v else TEAL for v in changed], zorder=3)
        for index, value in enumerate(changed):
            if value:
                axis.text(index, y, "×", color="white", ha="center", va="center", fontsize=15, weight="bold")
        axis.text(16.1, y, f"{16 - sum(changed)}/16", va="center", color=NAVY, weight="bold", fontsize=12)
    axis.annotate("Row 12: 13 → 285", xy=(12, 1), xytext=(8.2, 1.63), color=CORAL,
                  arrowprops={"arrowstyle": "->", "color": CORAL}, fontsize=10)
    axis.set(xticks=x, yticks=[0, 1], yticklabels=["Protected", "V1 unprotected"],
             xlim=(-0.7, 17.4), ylim=(-0.65, 2.05), xlabel="Every registered protection row",
             title="B   All 16 original top-1 tokens were retained")
    axis.text(0.02, 0.06, "Green = unchanged top-1  •  Coral × = changed top-1", transform=axis.transAxes,
              fontsize=8.5, color=GRAY)
    axis = axes[1, 0]
    drift = np.array([r["protected_max_abs_logit_drift"] for r in rows]) * 1e6
    axis.bar(x, drift, color=TEAL, width=0.7)
    axis.axhline(10, color=GRAY, linestyle="--", linewidth=1.2)
    axis.text(15.2, 10.2, "Registered limit: 10 × 10⁻⁶", ha="right", va="bottom", fontsize=9, color=GRAY)
    maximum = int(np.argmax(drift))
    axis.annotate(f"Maximum {drift[maximum]:.6f} × 10⁻⁶", xy=(maximum, drift[maximum]),
                  xytext=(4.7, 5.7), arrowprops={"arrowstyle": "->", "color": TEAL}, fontsize=10, color=TEAL)
    axis.set(xticks=x, ylim=(0, 11.7), xlabel="Every registered protection row",
             ylabel="Largest absolute logit drift, ×10⁻⁶", title="C   All 804,864 logits were compared")
    axis.text(0.02, 0.93, "Protected run: each bar is max over the full vocabulary", transform=axis.transAxes,
              va="top", fontsize=8, color=GRAY)
    axis = axes[1, 1]
    axis.set_yscale("symlog", linthresh=1e-9, linscale=0.6)
    for offset, key, color, marker, label in [(-0.13, "old", CORAL, "o", "V1 unprotected"),
                                               (0.13, "protected", TEAL, "D", "Protected")]:
        axis.scatter(x + offset, [r[key + "_nll_change"] for r in rows], color=color, s=35,
                     marker=marker, label=label, zorder=4)
    axis.axhline(0, color=GRAY, linewidth=0.8)
    for limit in [-2e-5, 2e-5]:
        axis.axhline(limit, color=GRAY, linestyle="--", linewidth=1)
    axis.set(xticks=x, ylim=(-5e-5, 1), xlabel="Every registered protection row",
             ylabel="Signed NLL change (symlog; linear within ±10⁻⁹)",
             title="D   Protected NLL changes stayed within the gate")
    axis.legend(loc="upper left", frameon=False, fontsize=8.5)
    axis.text(0.02, 0.035, "Dashed lines: new protocol's ±2×10⁻⁵ consistency gate\n"
              f"Protected max |ΔNLL| = {max(abs(r['protected_nll_change']) for r in rows):.4e}",
              transform=axis.transAxes, fontsize=8.3, color=GRAY,
              bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.9, "pad": 3})
    fig.suptitle("A protected head update met the complete two-token boundary", x=0.055, y=0.976,
                 ha="left", color=NAVY, fontsize=19, weight="bold")
    fig.text(0.055, 0.935, "Fixed Pythia-14m parent  •  Two writable head rows  •  One fixed candidate per protocol  •  Parent fully restored",
             color=GRAY, fontsize=10.5)
    fig.text(0.055, 0.035, "Previously exposed calibration contexts; no fresh holdout or training-speed claim.  All 16 rows appear without selection.",
             color=GRAY, fontsize=9.5)
    fig.subplots_adjust(left=0.065, right=0.975, bottom=0.115, top=0.87, wspace=0.27, hspace=0.42)
    return export(fig, out, "protected_two_token_outcomes")


def numerical_figure(data, out):
    construction, install = data["protected_construction"], data["protected_installation"]
    fig, axes = plt.subplots(1, 3, figsize=(16.2, 5.9), gridspec_kw={"width_ratios": [1.25, 0.9, 1.2]})
    fig.set_facecolor("#F6F8FC")
    for axis in axes:
        style(axis)
    axis = axes[0]
    groups = [("All 18 rows", "equality_residual_norm", "effective_equality_residual_frobenius"),
              ("2 target rows", "target_equality_residual_norm", "effective_target_residual_frobenius"),
              ("16 protection rows", "protection_equality_residual_norm", "effective_protection_residual_frobenius")]
    axis.set_xscale("log")
    axis.set_xlim(1e-14, 8e-6)
    for y, (label, proposed, installed) in zip([2, 1, 0], groups):
        left, right = construction[proposed], install[installed]
        axis.hlines(y, left, right, color="#BBC8D4", linewidth=1.4)
        axis.scatter([left], [y], color=NAVY, s=50, label="F64 proposal" if y == 2 else None, zorder=4)
        axis.scatter([right], [y], color=TEAL, s=50, marker="D", label="Installed RN32 values" if y == 2 else None, zorder=4)
        axis.text(left, y + 0.17, f"{left:.3e}", ha="center", fontsize=8, color=NAVY)
        axis.text(right, y + 0.17, f"{right:.3e}", ha="center", fontsize=8, color=TEAL)
    axis.set(yticks=[2, 1, 0], yticklabels=[g[0] for g in groups], ylim=(-0.55, 2.9), xlim=(1e-14, 8e-6),
             xlabel="Frobenius equality residual (log scale)", title="A   Installed equality residuals are larger")
    axis.legend(loc="upper left", bbox_to_anchor=(0, 1.01), frameon=False, fontsize=8)
    axis.text(0.02, 0.025, "Actual greedy and protection gates independently passed.",
              transform=axis.transAxes, fontsize=8.1, color=GRAY)
    axis = axes[1]
    runs = data["runs"]
    bars = axis.bar([0, 1], [r["proposal_frobenius"] for r in runs], color=[CORAL, TEAL], width=0.56)
    for bar, run in zip(bars, runs):
        axis.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.009,
                  f"{run['proposal_frobenius']:.6f}", ha="center", fontsize=10, color=NAVY)
    axis.set(xticks=[0, 1], xticklabels=["V1: 2 rows", "Protected: 18 rows"], ylim=(0, 0.33),
             ylabel="F64 proposal ‖U‖F", title="B   Observed update norms")
    axis.text(0.04, 0.91, f"Gram condition\n{runs[0]['gram_condition']:.4f} → {runs[1]['gram_condition']:.4f}",
              transform=axis.transAxes, fontsize=9, color=GRAY, va="top")
    axis = axes[2]
    timings = [r for r in data["timing_scopes"] if r["run"] == "protected"]
    values = [r["wall_seconds"] for r in timings]
    y = np.arange(4)[::-1]
    bars = axis.barh(y, values, color=[NAVY, "#40627E", "#7491A7", TEAL], height=0.56)
    for bar, value in zip(bars, values):
        axis.text(value + 0.15, bar.get_y() + bar.get_height() / 2, f"{value:.3f}s", va="center", fontsize=9, color=NAVY)
    axis.set(yticks=y, yticklabels=["Outer", "Launcher", "Scientific main*", "Construction**"],
             xlim=(0, 15.7), ylim=(-0.8, 3.7), xlabel="Observed wall time, seconds", title="C   Timing scopes are nested")
    axis.text(0.02, 0.015, "* Before final main JSON serialization\n** F64 readout + Gram + direct solve; not solve-only",
              transform=axis.transAxes, fontsize=8, color=GRAY, va="bottom")
    fig.suptitle("Numerical gates passed after finite-precision installation", x=0.055, y=0.976,
                 ha="left", color=NAVY, fontsize=18, weight="bold")
    fig.text(0.055, 0.916, "One 18×18 solve with two right-hand sides  •  256 changed F32 words  •  Six ordinary forwards + two separate loader probes",
             fontsize=10, color=GRAY)
    fig.text(0.055, 0.035, "Concurrent physical v7 execution was recorded. Durations are not additive and do not establish a training speedup. No new solve was performed for this plot.",
             fontsize=9, color=GRAY)
    fig.subplots_adjust(left=0.105, right=0.975, bottom=0.2, top=0.81, wspace=0.45)
    return export(fig, out, "protected_two_token_numerics_and_cost")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter(), time.process_time()
    raw = (args.out / "PLOT_DATA.json").read_bytes()
    data = json.loads(raw)
    if data["scientific_model_executed_here"] or data["new_scientific_solve"]:
        raise ValueError("Expected JSON-only postprocessing data")
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.titleweight": "bold",
        "axes.titlesize": 11, "axes.titlepad": 16, "axes.labelcolor": NAVY, "text.color": NAVY,
        "svg.hashsalt": "pft-two-token-protected-v1", "savefig.facecolor": "#F6F8FC"})
    paths = outcome_figure(data, args.out) + numerical_figure(data, args.out)
    files = {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
             for p in sorted(args.out.iterdir()) if p.is_file()}
    manifest = {"schema": "pft.two-token-protected-boundary.actual-figures.v1", "files": files,
        "figure_files": [p.name for p in paths], "source_JSON_identities": data["sources"],
        "plot_data_sha256": hashlib.sha256(raw).hexdigest(),
        "plot_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "collector_script_sha256": hashlib.sha256(Path(__file__).with_name("collect_actual.py").read_bytes()).hexdigest(),
        "postprocessing_wall_seconds": time.perf_counter() - started, "postprocessing_cpu_seconds": time.process_time() - cpu,
        "scientific_model_executed": False, "new_scientific_solve": False, "all_16_protection_rows_plotted": True,
        "raw_array_review": "Separate independent reviewer; not asserted by this plot"}
    with (args.out / "FIGURE_MANIFEST.json").open("x") as stream:
        json.dump(manifest, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"figures": len(paths), "output": str(args.out), "wall_seconds": manifest["postprocessing_wall_seconds"]}))


if __name__ == "__main__":
    main()
