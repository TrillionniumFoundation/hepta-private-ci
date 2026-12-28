"""Render the frozen observed trajectories; never runs a model or selects a best point."""

import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

SOURCES = {
    "FROZEN_J_CORRECTION_RESULT.json": (74340, "fcb775933a6baaa2a8aa6201c189c5a874f2d4828b541b0d448ccc8169984eb5"),
    "FROZEN_J_CORRECTION_OUTER_RESULT.json": (12315, "a29b8fad67a2689aa69709d043d562b6aa16ee21598d9b1f374a06e7df7774d7"),
    "FULL_PARAMETER_INVERSE_RESULT.json": (1338443, "ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d"),
}
ARMS = (("epsilon_1e-3__inverse", 0.001), ("epsilon_1e-2__inverse", 0.01), ("epsilon_5e-2__inverse", 0.05))
THRESHOLD = 1e-6
Y_LIMITS = (5e-7, 1e-3)
PRODUCTS = ("FROZEN_J_RESIDUAL_TRAJECTORIES.png", "FROZEN_J_RESIDUAL_TRAJECTORIES.svg", "PLOT_DATA.json", "CAPTION_ZH.md")


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def save_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def load_sources(audit):
    values, identities = {}, {}
    for name, (size, digest) in SOURCES.items():
        raw = (audit / name).read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        if len(raw) != size or actual != digest:
            raise ValueError("Frozen source identity differs: " + name)
        values[name] = json.loads(raw)
        identities[name] = {"bytes": size, "sha256": digest}
    return values, identities


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    out = args.out_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any((out / name).exists() for name in PRODUCTS):
        raise FileExistsError("Use a fresh output directory; published figures are not overwritten.")
    values, identities = load_sources(args.audit_dir)
    result = values["FROZEN_J_CORRECTION_RESULT.json"]
    outer = values["FROZEN_J_CORRECTION_OUTER_RESULT.json"]
    original = values["FULL_PARAMETER_INVERSE_RESULT.json"]["experiment"]
    if not (result["protocol_completed"] and not result["all_targets_solved"] and not result["complete"]):
        raise ValueError("Unexpected registered outcome")
    if outer["result_sha256"] != identities["FROZEN_J_CORRECTION_RESULT.json"]["sha256"]:
        raise ValueError("Outer result does not bind the plotted result")
    panels = []
    for name, epsilon in ARMS:
        arm = result["summary"]["arms"][name]
        points = arm["points"]
        target = [value + epsilon for value in original["parent_log_probs"]]
        if len(points) != 12 or arm["status"] != "point_limit" or arm["solved"] or arm["target_log_probs"] != target:
            raise ValueError("Unexpected arm extent, status or target")
        old = original["arms"][name]
        if not (points[0]["actual_log_probs"] == old["actual_log_probs"]
                and points[0]["dual_coefficients"] == old["coefficients"]
                and points[0]["installed_parameter_buffer_sha256"] == old["installation"]["installed_parameter_buffer_sha256"]):
            raise ValueError("First point no longer matches original inverse")
        plotted, rows = [], []
        for index, point in enumerate(points):
            delta = [target[j] - point["actual_log_probs"][j] for j in range(2)]
            norm = math.sqrt(sum(value * value for value in delta))
            recorded = point["residual_l2"]
            if not (point["index"] == index and point["threshold"] == THRESHOLD
                    and math.isclose(norm, recorded, rel_tol=1e-14, abs_tol=1e-18)
                    and math.isfinite(recorded) and THRESHOLD < recorded < Y_LIMITS[1]):
                raise ValueError("Point identity or residual mismatch")
            plotted.append(recorded)
            rows.append({"index": index, "residual_l2": recorded, "independent_recomputed_l2": norm,
                         "section_z": point["section_z"], "section_norm": point["section_norm"],
                         "actual_log_probs": point["actual_log_probs"], "target_minus_actual": delta,
                         "installed_parameter_buffer_sha256": point["installed_parameter_buffer_sha256"]})
        panels.append({"arm": name, "epsilon": epsilon, "point_indices": list(range(12)),
                       "plotted_residual_l2": plotted, "target_log_probs": target, "points": rows,
                       "initial_index": 0, "initial_matches_original_inverse": True,
                       "final_index": 11, "final_residual_l2": plotted[-1],
                       "final_residual_over_threshold": plotted[-1] / THRESHOLD,
                       "termination": "point_limit", "solved": False, "best_point_selected": False})
    with tempfile.TemporaryDirectory(prefix="pft_frozen_j_mpl_") as cache:
        os.environ["MPLCONFIGDIR"] = cache
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.lines import Line2D
        from matplotlib.ticker import LogLocator, NullFormatter
        matplotlib.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
            "svg.fonttype": "none", "svg.hashsalt": "pft-frozen-j-20261219-v1",
            "axes.unicode_minus": True, "axes.titleweight": "semibold"})
        fig, axes = plt.subplots(1, 3, figsize=(12, 4.8), sharex=True, sharey=True)
        fig.subplots_adjust(left=0.075, right=0.99, bottom=0.26, top=0.76, wspace=0.13)
        colors = ("#0072B2", "#009E73", "#D55E00")
        labels = (r"$\varepsilon=10^{-3}$", r"$\varepsilon=10^{-2}$", r"$\varepsilon=5\times10^{-2}$")
        for ax, panel, color, label in zip(axes, panels, colors, labels):
            xs, ys = panel["point_indices"], panel["plotted_residual_l2"]
            ax.set_yscale("log")
            ax.set_ylim(*Y_LIMITS)
            ax.set_xlim(-0.35, 11.35)
            ax.set_axisbelow(True)
            ax.yaxis.set_major_locator(LogLocator(base=10))
            ax.yaxis.set_minor_locator(LogLocator(base=10, subs=(2, 5)))
            ax.yaxis.set_minor_formatter(NullFormatter())
            ax.grid(axis="y", which="major", color="#D1D5DB", linewidth=0.7)
            ax.grid(axis="y", which="minor", color="#E5E7EB", linewidth=0.45, alpha=0.7)
            ax.axhline(THRESHOLD, color="#374151", linewidth=1.2, linestyle=(0, (4, 3)), zorder=2)
            ax.plot(xs, ys, color=color, linewidth=1.75, marker="o", markersize=4.2, zorder=3)
            ax.plot([0], [ys[0]], marker="o", markersize=8.5, markerfacecolor="white",
                    markeredgecolor="#111827", markeredgewidth=1.3, linestyle="none", zorder=4)
            ax.plot([11], [ys[-1]], marker="s", markersize=7.0, markerfacecolor=color,
                    markeredgecolor="#111827", markeredgewidth=1.0, linestyle="none", zorder=4)
            ax.set_xticks((0, 3, 6, 9, 11))
            ax.set_xticks(range(12), minor=True)
            ax.set_xlabel("Evaluated point index", labelpad=7)
            ax.set_title(label + "   |   12/12 points", fontsize=12, pad=12)
            ax.text(0.045, 0.34, "Final (index 11)\n" + f"{ys[-1]:.4g}  =  {ys[-1]/THRESHOLD:.2f} × threshold",
                    transform=ax.transAxes, fontsize=9.6, color="#111827", va="top",
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.95, "pad": 3})
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
            for side in ("bottom", "left"):
                ax.spines[side].set_color("#9CA3AF")
            ax.tick_params(axis="both", labelsize=10)
        axes[0].set_ylabel("Target residual (L2)", labelpad=8)
        fig.suptitle("Fixed-J correction: all registered targets remained unsolved", y=0.965, fontsize=15, fontweight="semibold")
        fig.text(0.5, 0.875, "Common logarithmic y-axis  •  Fixed targets and threshold  •  Every evaluated point retained",
                 ha="center", fontsize=10.5, color="#4B5563")
        handles = [
            Line2D([0], [0], color="#374151", marker="o", markersize=4, linewidth=1.5, label="All evaluated points"),
            Line2D([0], [0], color="#111827", marker="o", markerfacecolor="white", markersize=7, linestyle="none", label="Initial = original inverse"),
            Line2D([0], [0], color="#111827", marker="s", markersize=6, linestyle="none", label="Final = point limit"),
            Line2D([0], [0], color="#374151", linewidth=1.2, linestyle=(0, (4, 3)), label=r"Fixed threshold $10^{-6}$"),
        ]
        fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.075), ncol=4,
                   frameon=False, fontsize=9.4, handlelength=2.1, columnspacing=1.5)
        fig.text(0.075, 0.018, "Frozen RESULT SHA-256: fcb775933a6b…   |   Final is always index 11; no best-point selection.",
                 fontsize=8.3, color="#6B7280")
        with (out / PRODUCTS[0]).open("xb") as stream:
            fig.savefig(stream, format="png", dpi=300, facecolor="white", metadata={"Software": "matplotlib; frozen-result rendering only"})
        with (out / PRODUCTS[1]).open("xb") as stream:
            fig.savefig(stream, format="svg", facecolor="white", metadata={"Date": "2026-12-19", "Creator": "matplotlib; frozen-result rendering only"})
        plt.close(fig)
        plot = {"schema": "pft.frozen-j.three-panel-plot-data.v1", "sources": identities,
                "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "matplotlib": matplotlib.__version__, "panels": panels,
                "plot_design": {"common_y_scale": "log10", "common_y_limits": list(Y_LIMITS),
                    "threshold": THRESHOLD, "initial_index": 0, "final_index": 11,
                    "final_is_protocol_stop_not_best": True, "figure_inches": [12, 4.8], "png_dpi": 300,
                    "png_pixels": [3600, 1440], "svg_text_editable": True},
                "registered_counts": result["counts"], "loader": result["loader"],
                "parent_state_report": result["parent_state"],
                "status": {"protocol_completed": True, "all_targets_solved": False, "complete": False,
                           "child_returncode": outer["execution"]["returncode"]},
                "interpretation": "Observed residual trajectories only; no model rerun, Hessian bound, unreachability or speedup inference."}
        save_new(out / PRODUCTS[2], canonical(plot))
    caption = """# 图注：固定 J 纠正的三条真实残差轨迹

图中三面板分别对应预先登记的 ε=0.001、0.01、0.05，展示全部 12 个实际评估点；纵轴采用相同范围的对数尺度。虚线为固定成功门限 10⁻⁶。空心圆标出 index=0，该点的系数、完整安装态摘要及实际两维 log-prob 与原 inverse arm 精确一致；方块标出按协议停止的 index=11。没有依据残差选择“最佳点”替代最终结果。

三条轨迹最终残差依次为 7.791583737241861e−5、2.3241938577191472e−4、9.616672309203367e−5，分别是门限的 77.92、232.42、96.17 倍。所有 36 个评估点均未达标，三个 arm 都以 point_limit 停止。相邻残差的多次增长只说明本次有界离散轨迹没有呈现逐步收缩，不构成统一 Hessian/Jacobian 界、一般参数场不可达或训练速度结论。

来源为精确冻结的 FROZEN_J_CORRECTION_RESULT.json（SHA-256 fcb775933a6baaa2a8aa6201c189c5a874f2d4828b541b0d448ccc8169984eb5），并交叉核对 outer 及原全参数结果。PLOT_DATA.json 保存全部逐点原值、独立复算值与输入身份。绘图没有运行模型、模拟或新科学实验。38 ordinary forward calls、76 prompts、9,728 token visits 包含 36 个候选和两个父控制；loader 的 2 次 probe、32 token visits 另列。
"""
    save_new(out / PRODUCTS[3], caption.encode())
    print(json.dumps({"status": "rendered_from_frozen_results", "model_calls": 0,
                      "files": [{"name": name, "bytes": (out/name).stat().st_size,
                                 "sha256": hashlib.sha256((out/name).read_bytes()).hexdigest()} for name in PRODUCTS]}))


if __name__ == "__main__":
    main()
