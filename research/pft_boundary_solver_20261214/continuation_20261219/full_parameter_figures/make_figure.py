#!/usr/bin/env python3
"""Render the pinned, already observed six-arm full-parameter experiment.

No model, private input, or remote runtime is loaded. Output is create-only.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

os.environ.setdefault("MPLCONFIGDIR", "/tmp/pft_full_parameter_matplotlib_53fa14228509")
tempfile.tempdir = "/tmp"
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

RESULT_SHA256 = "ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d"
RESULT_BYTES = 1338443
SCIENCE_MANIFEST_SHA256 = "73b9b18072c755c39c5ec501aaadbccf1f1c88953821c4dbc9e567dbcaa33f9f"
EPSILONS = (0.001, 0.01, 0.05)
METHODS = ("inverse", "gradient_ray")
STEM = "full_parameter_six_arm_residuals_and_cost"
BLUE, ORANGE, GOLD, PURPLE, GREY = "#1764AB", "#CB5A22", "#B07B05", "#7B4495", "#646E79"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dump(path, obj):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(obj, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def load_rows(path):
    require(path.is_absolute() and path.is_file() and not path.is_symlink(), "result must be an absolute regular non-symlink file")
    data = path.read_bytes()
    require(len(data) == RESULT_BYTES and sha(data) == RESULT_SHA256, "pinned result bytes/SHA mismatch")
    result = json.loads(data)
    exp = result["experiment"]
    require(result["source_manifest_sha256"] == SCIENCE_MANIFEST_SHA256, "science manifest changed")
    require(result["complete"] and exp["complete"] and exp["all_registered_arms_evaluated"], "experiment incomplete")
    require(result["parent_parameters_and_buffers_restored"] and exp["full_parent_state_restored"], "restoration unconfirmed")
    require(not result["final_data_loaded"] and not result["fresh_holdout_claim"], "unexpected data/claim scope")
    stages = exp["counts"]["forward_stages"]
    require(stages["full_parameter_jacobian"]["autograd_graph"], "parent graph mode mismatch")
    rows = []
    metric_keys = ("actual_target_residual", "linear_fit_error", "installation_linear_error",
                   "measured_remainder_after_effective_linear_prediction")
    for name, arm in exp["arms"].items():
        require(arm["evaluated"] and arm["status"] == "evaluated" and arm["parent_restoration_verified"], "arm incomplete")
        require(not stages[name + "/observation_forward"]["autograd_graph"], "candidate forward mode changed")
        dg = arm["diagnostics"]
        request = np.asarray(arm["requested_change"], dtype=np.float64)
        require(np.array_equal(request, np.full(2, arm["epsilon"])), "unexpected request")
        denominator = float(np.linalg.norm(request))
        norms = {}
        for key in metric_keys:
            vector = np.asarray(dg[key], dtype=np.float64)
            require(vector.shape == (2,) and np.isfinite(vector).all(), "invalid diagnostic vector")
            value = float(np.linalg.norm(vector))
            require(np.isclose(value, dg["norms"][key], rtol=2e-13, atol=1e-30), "recorded vector norm mismatch")
            norms[key] = value / denominator
        actual = np.asarray(arm["actual_log_probs"]) - np.asarray(arm["parent_log_probs"]) - request
        require(np.allclose(actual, dg["actual_target_residual"], rtol=0, atol=2e-15), "actual residual identity mismatch")
        vector_sum = sum((np.asarray(dg[key]) for key in metric_keys[1:]), np.zeros(2))
        require(np.linalg.norm(vector_sum - actual) <= 1e-14, "decomposition identity mismatch")
        install = arm["installation"]["summary"]
        rows.append({
            "name": name, "epsilon": arm["epsilon"], "method": arm["method"],
            "json_pointer": "/experiment/arms/" + name,
            "request_norm": denominator,
            "actual_relative_residual": norms[metric_keys[0]],
            "ideal_linear_fit_relative_residual": norms[metric_keys[1]],
            "projected_installation_relative_term": norms[metric_keys[2]],
            "observed_forward_remainder_relative": norms[metric_keys[3]],
            "wall_seconds": arm["wall_seconds"], "cpu_seconds": arm["cpu_seconds"],
            "coefficient_wall_seconds": arm["coefficient_cost"]["wall_seconds"],
            "effective_parameter_norm": install["effective_norm"],
            "parameter_installation_error_norm": install["installation_error_norm"],
            "changed_storage_words": install["changed_storage_words"],
            "backbone_changed_storage_words": install["backbone_changed_storage_words"],
            "head_changed_storage_words": install["head_changed_storage_words"],
            "protection_rows": arm["protection"]["rows"],
            "protection_top1_changes": arm["protection"]["top1_changes"],
        })
    require(len(rows) == 6 and {(r["epsilon"], r["method"]) for r in rows} ==
            {(e, m) for e in EPSILONS for m in METHODS}, "six registered arms mismatch")
    rows.sort(key=lambda r: (r["epsilon"], METHODS.index(r["method"])))
    return result, rows

def caption(result, rows):
    exp = result["experiment"]
    identity = exp["state_identity"]
    shared = exp["counts"]["autograd"]["wall_seconds"] + exp["counts"]["forward_stages"]["full_parameter_jacobian"]["wall_seconds"]
    lines = [
        "# 全参数局部逆问题：六臂实测图说明", "",
        "本图只重绘已完成实验的原始结果，没有运行新实验，也没有加载模型或训练、校准及旧 final 数据。",
        f"输入：FULL_PARAMETER_INVERSE_RESULT.json，{RESULT_BYTES:,} bytes；SHA256：{RESULT_SHA256}。",
        f"科学源码冻结清单 SHA256：{SCIENCE_MANIFEST_SHA256}。所有点均可由 PLOT_DATA.json 的 JSON pointer 回溯至原文件。", "",
        "## 问题、方法与图 A", "",
        f"父模型共有 {identity['canonical_parameter_elements']:,} 个规范参数，分布于 {identity['canonical_parameter_tensors']} 个张量；本次边界只包含两个已暴露校准观察行的标签 log probability。参数度量是全规范参数上的单位矩阵。",
        "令父参数为 θ₀，两个输出组成 F(θ)，请求改变量 r=(ε,ε)。原实验在父模型处求完整参数 Jacobian J，并以 K=JJᵀ 构造 inverse：δ=JᵀK⁻¹r。对照 gradient_ray 采用 δ=sJᵀr，s=(rᵀKr)/‖Kr‖²，只在这条梯度射线上最小化线性残差。二者共享本次 J，没有与常规多步 BP 训练做计时比较。",
        "图 A 的相对终端残差定义为 ‖F_obs(θ_installed)−F_parent−r‖₂/‖r‖₂；连线只连接三个注册 ε 的实测点，没有插值实验、误差带或额外扫描。", "",
        "| ε | 方法 | 实际相对残差 |",
        "|---:|:---|---:|",
    ]
    for row in rows:
        lines.append(f"| {row['epsilon']:g} | {row['method']} | {100 * row['actual_relative_residual']:.6f}% |")
    lines += [
        "", "## 图 B / C：安装项与观测余项", "",
        "设实际 F32 安装读回改变量为 δ_eff，安装规则为先以 F64 计算 parent_F32+δ_F64，再一次转换到 F32 存储。原始记录满足如下向量恒等式（实际计算有记录的浮点舍入余量）：",
        "", "actual residual = (Jδ−r) + J(δ_eff−δ) + [F_obs(θ_installed)−F_parent−Jδ_eff]。", "",
        "图中分别绘制各向量的二范数除以 ‖r‖₂。金色为安装误差经 J 投影后的相对项，不是参数空间安装误差本身；紫色为 observed forward remainder，即观测输出减去有效线性预测。向量可以相互抵消，因此这些范数不能相加，余项范数也可以大于实际总残差。",
        "**模式与精度边界：**原实验的 parent 输出来自 with_grad=True 的建图前向，候选来自 with_grad=False / torch.inference_mode。原结果没有记录相同父参数、相同观察行的 inference 零步基线。本图不构造、不猜测、不扣除该基线。观测余项可能同时含前向模式差异、有限精度、Jacobian 数值误差与非线性效应，不能称为纯 Taylor 曲率或纯非线性余项，也不能用它推出统一 Hessian 界。后续诊断应独立列出，不能回写本图的原始数据。",
        "inverse 的理想线性拟合相对误差约为 8×10⁻¹⁵，低于图 B 显示范围，准确范围在图中文字注明；没有人为抬高零值或设置数据地板。gradient_ray 的线性拟合残差约为 0.607，表明该固定梯度方向并不满足这两个线性边界。", "",
        "| ε | 方法 | 理想线性拟合相对误差 | 安装投影相对项 | 观测前向余项相对范数 |",
        "|---:|:---|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(f"| {row['epsilon']:g} | {row['method']} | {row['ideal_linear_fit_relative_residual']:.9g} | {row['projected_installation_relative_term']:.9g} | {row['observed_forward_remainder_relative']:.9g} |")
    lines += [
        "", "## 图 D：实际成本与口径", "",
        "每个柱为原 JSON 的 arm.wall_seconds；包括该臂安装、观察/保护前向、恢复与该臂产物等已记录范围，共享 J 的构造另计。每臂仅观测一次，执行顺序固定，未随机化或重复；柱高不能证明训练速度优势，不能把后执行臂较快解释为 ε 的性能规律。系数求解时间只是完整成本的一小部分。", "",
        "| ε | 方法 | 臂 wall (s) | 臂 CPU (s) | 系数 wall (s) |",
        "|---:|:---|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(f"| {row['epsilon']:g} | {row['method']} | {row['wall_seconds']:.9f} | {row['cpu_seconds']:.9f} | {row['coefficient_wall_seconds']:.9g} |")
    lines += [
        "",
        f"共享建图前向与两次反向调用各自记录的 wall 时间之和为 {shared:.9f} s；这一和不含 Gram 构造、J 文件 I/O 或所有恢复工作，不能称完整共享成本。保存的 F64 J 有 {exp['F64_jacobian_bytes']:,} bytes（{exp['F64_jacobian_bytes'] / 2**20:.3f} MiB）。",
        f"probe 记录 wall={exp['wall_seconds']:.9f} s、CPU={exp['cpu_seconds']:.9f} s；子进程结果内记录 wall={result['cost']['wall_seconds']:.9f} s、CPU={result['cost']['cpu_seconds']:.9f} s。后者在最终结果序列化之前取值，外层完整端到端时间需另看 launcher/supervisor 记录，不能由这些计时倒推。",
        f"子进程在完成时的进程生命周期峰值 RSS 为 {result['cost']['peak_rss_at_completion']['bytes']:,} bytes。环境为 CPU、{result['model']['dtype']}，Torch {result['model']['torch']}，NumPy {result['model']['numpy']}，线程数 {result['model']['threads']}；历史 ROCm qualification 未转移。", "",
        "## 可以与不能从本图得出的结论", "",
        "本次三个 ε 下，inverse 在这两个输出约束上的实际残差均小于固定 gradient_ray。inverse 实际相对残差从 6.1884% 到 0.8437% 的变化是这次观测，不能在缺少同模式零步基线时解释成已证实的渐近曲率规律。",
        "六臂均实际改变了 backbone 和 head 的部分 F32 参数存储字，随后核验恢复父参数与 buffer；它们不是只调整输出 head 的缓存实验。原结果中，每臂在 16 个此前已暴露的 protection calibration 行上 top-1 变化均为 0；这不是新留出收益，也不是全分布或全部输入的保护保证。",
        "该实验没有恢复未知历史权重，没有确定整个 14M 模型的全局最优权重，没有证明一般非线性边界可一次求解，没有证明训练加速、泛化或去中心化效率。两输出边界不唯一确定数百万参数；inverse 仅给出当前局部线性模型在指定单位度量下的最小范数改变量。",
        "", "## 复现", "",
        "在包含 NumPy 和 Matplotlib 的 Python 环境中运行研究目录 make_figure.py，传入固定结果文件的绝对路径与一个尚不存在的输出目录。程序先检查完整输入 SHA256、六臂身份、恢复状态及向量/范数一致性，再写 PNG、SVG、小型数据表、此图注与文件清单。它不会执行模型、联网或替换旧图。",
    ]
    return "\n".join(lines) + "\n"

def make_figure(result, rows, out):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10, "axes.titlesize": 12,
        "axes.labelsize": 10, "axes.spines.top": False, "axes.spines.right": False,
        "svg.fonttype": "none", "svg.hashsalt": RESULT_SHA256, "savefig.facecolor": "white",
    })
    fig, axes = plt.subplots(2, 2, figsize=(13.2, 10.5))
    fig.subplots_adjust(left=.085, right=.973, bottom=.19, top=.865, hspace=.49, wspace=.27)
    fig.suptitle("Full-parameter boundary probe: six observed arms", x=.085, ha="left", y=.972, fontsize=19, weight="bold")
    count = result["experiment"]["state_identity"]["canonical_parameter_elements"]
    observations = len(result["experiment"]["observation_rows"])
    fig.text(.085, .934, f"{count:,} parameters  |  {observations} output constraints  |  one shared Jacobian  |  CPU / F32 installation", fontsize=11, color="#404A54")
    grouped = {m: [r for r in rows if r["method"] == m] for m in METHODS}
    x = np.array(EPSILONS)
    def series(method, key):
        return np.array([r[key] for r in grouped[method]])
    def base(ax, title, percent=False):
        ax.set_title(title, loc="left", pad=13, weight="bold")
        ax.set_xscale("log")
        ax.set_xticks(x, ["0.001", "0.01", "0.05"])
        ax.minorticks_off()
        ax.set_xlim(.00067, .075)
        ax.set_xlabel("Requested increase per output, epsilon")
        ax.grid(axis="y", alpha=.22)
        ax.set_axisbelow(True)
        if percent:
            ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax = axes[0, 0]
    base(ax, "A  Actual relative terminal residual", percent=True)
    ax.set_yscale("log")
    ax.set_ylim(.004, 1.28)
    ax.set_yticks([.01, .1, 1.], ["1%", "10%", "100%"])
    ax.set_ylabel("Observed residual norm / requested norm")
    for method, color, marker, label in (("inverse", BLUE, "o", "Inverse"), ("gradient_ray", ORANGE, "s", "Gradient ray")):
        y = series(method, "actual_relative_residual")
        ax.plot(x, y, color=color, marker=marker, lw=2.1, ms=6, label=label)
        for xx, yy in zip(x, y):
            ax.annotate(f"{100*yy:.3f}%", (xx, yy), xytext=(0, -19 if method == "inverse" else 10), textcoords="offset points", ha="center", fontsize=10, color=color)
    ax.legend(loc="lower left", frameon=False)
    for ax, method, panel in ((axes[0, 1], "inverse", "B"), (axes[1, 0], "gradient_ray", "C")):
        label = "Inverse" if method == "inverse" else "Gradient ray"
        base(ax, f"{panel}  {label}: observed residual accounting")
        ax.set_yscale("log")
        ax.set_ylim(1e-5, 1.5)
        ax.set_ylabel("Component norm / requested norm")
        ax.plot(x, series(method, "actual_relative_residual"), "-o", color=BLUE if method == "inverse" else ORANGE, label="Actual residual", lw=2.0)
        ax.plot(x, series(method, "projected_installation_relative_term"), ":^", color=GOLD, label="Projected installation term", lw=2)
        ax.plot(x, series(method, "observed_forward_remainder_relative"), "--D", color=PURPLE, label="Observed forward remainder", lw=1.8, ms=4.5)
        if method == "gradient_ray":
            ax.plot(x, series(method, "ideal_linear_fit_relative_residual"), "-.s", color=GREY, label="Ideal linear-fit residual", lw=1.5, ms=4)
            ax.legend(loc="lower left", frameon=False, fontsize=9)
        else:
            v = series(method, "ideal_linear_fit_relative_residual")
            ax.text(.035, .08, f"Ideal linear fit: {v.min():.2e} to {v.max():.2e}\nBelow plotted range; no data floor", transform=ax.transAxes, fontsize=9, color=GREY)
            ax.legend(loc="upper right", frameon=False, fontsize=9)
    ax = axes[1, 1]
    ax.set_title("D  Measured wall time per arm", loc="left", pad=13, weight="bold")
    centers = np.arange(3)
    for offset, method, color, label in ((-.19, "inverse", BLUE, "Inverse"), (.19, "gradient_ray", ORANGE, "Gradient ray")):
        y = series(method, "wall_seconds")
        bars = ax.bar(centers + offset, y, width=.34, color=color, label=label, zorder=3)
        ax.bar_label(bars, labels=[f"{v:.3f}" for v in y], padding=4, fontsize=9)
    ax.set_xticks(centers, ["0.001", "0.01", "0.05"])
    ax.set_xlabel("Requested increase per output, epsilon")
    ax.set_ylabel("Wall time (seconds)")
    ax.set_ylim(0, 5.3)
    ax.grid(axis="y", alpha=.22)
    ax.set_axisbelow(True)
    ax.legend(loc="upper right", frameon=False)
    ax.text(.98, .68, "Shared Jacobian excluded\nEach arm observed once\nFixed order; no speedup claim", transform=ax.transAxes, ha="right", va="top", fontsize=9, color=GREY)
    exp = result["experiment"]
    shared = exp["counts"]["autograd"]["wall_seconds"] + exp["counts"]["forward_stages"]["full_parameter_jacobian"]["wall_seconds"]
    footnotes = [
        f"Recorded shared graph forward + two reverse passes: {shared:.3f} s; stored J: {exp['F64_jacobian_bytes']/2**20:.1f} MiB. Excludes Gram, I/O and restoration.",
        "Observed forward remainder = candidate observation - parent graph observation - J x effective installed change.",
        "No inference-mode zero-step baseline was logged. The remainder can include mode differences and finite-precision effects.",
        "No BP-training speedup or generalization claim. Six registered arms only. Input SHA256: " + RESULT_SHA256[:20] + "...",
    ]
    for y, text in zip((.13, .101, .074, .045), footnotes):
        fig.text(.085, y, text, fontsize=9.1, color="#45515F")
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    canvas = fig.bbox
    clipped = []
    for artist in fig.findobj(matplotlib.text.Text):
        if artist.get_visible() and artist.get_text():
            box = artist.get_window_extent(renderer)
            if box.width > 0 and box.height > 0 and (box.x0 < -1 or box.y0 < -1 or box.x1 > canvas.x1+1 or box.y1 > canvas.y1+1):
                clipped.append(artist.get_text())
    require(not clipped, "Text outside figure canvas: " + repr(clipped))
    fig.savefig(out / (STEM + ".png"), dpi=300, metadata={"Description": "Pinned six-arm real experiment; input SHA256 " + RESULT_SHA256})
    fig.savefig(out / (STEM + ".svg"), metadata={"Date": None, "Description": "Input SHA256 " + RESULT_SHA256})
    plt.close(fig)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    result, rows = load_rows(args.result)
    require(args.out.is_absolute(), "output must be absolute")
    args.out.mkdir(parents=True, exist_ok=False)
    make_figure(result, rows, args.out)
    dump(args.out / "PLOT_DATA.json", {
        "source_sha256": RESULT_SHA256, "source_bytes": RESULT_BYTES,
        "source_manifest_sha256": SCIENCE_MANIFEST_SHA256,
        "source_path_at_render": str(args.result),
        "formula": "relative norm = diagnostic vector norm / requested change norm",
        "mode_caveat": "parent grad=True; candidates inference; no same-mode zero-step baseline in original result",
        "rows": rows, "original_cost": result["cost"],
        "counts": result["experiment"]["counts"],
        "no_new_model_execution": True,
    })
    (args.out / "FIGURE_CAPTION_ZH.md").write_text(caption(result, rows), encoding="utf-8")
    outputs = {}
    for path in sorted(args.out.iterdir()):
        data = path.read_bytes()
        outputs[path.name] = {"bytes": len(data), "sha256": sha(data)}
    manifest = {
        "input_sha256": RESULT_SHA256, "input_bytes": RESULT_BYTES,
        "script_sha256": sha(Path(__file__).read_bytes()),
        "matplotlib": matplotlib.__version__, "numpy": np.__version__,
        "image_pixels": [3960, 3150], "six_arms_checked": True,
        "text_inside_canvas_checked": True, "new_experiment_run": False,
        "zero_baseline_subtracted": False, "outputs": outputs,
    }
    dump(args.out / "FIGURE_MANIFEST.json", manifest)
    print(json.dumps({"output": str(args.out), "manifest": manifest}, ensure_ascii=False))

if __name__ == "__main__":
    main()

