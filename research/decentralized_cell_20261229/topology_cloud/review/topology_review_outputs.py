"""Charts and Chinese report for the frozen-result post hoc review."""

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

METHODS = ("composed_sparse", "observed_route", "best_fixed",
           "pooled_head", "dense_compatible", "actual_factor_oracle")
CONTROLS = METHODS[1:5]
CONTEXTS = ("factor_cues", "opaque_pair_cues")
LABELS = dict(composed_sparse="Composed sparse", observed_route="Observed paths",
              best_fixed="Best fixed path", pooled_head="Pooled head",
              dense_compatible="Dense compatible", actual_factor_oracle="Oracle (diagnostic)")
ZH = dict(composed_sparse="稀疏组合", observed_route="仅已见路径", best_fixed="最佳固定路径",
          pooled_head="汇总读出", dense_compatible="全兼容路径混合", actual_factor_oracle="真实因子 oracle（诊断）")
COLOR = dict(zip(METHODS, ("#176b9b", "#6c7d91", "#a28657", "#8471ad", "#cc693f", "#899397")))


def lookup(result, context, split, method):
    return next(x for x in result["summaries"] if
                (x["context"], x["split"], x["method"]) == (context, split, method))


def estimate_text(x):
    lo, hi = x["descriptive_bootstrap_95"]
    return f'{x["mean"]:.7g} [{lo:.7g}, {hi:.7g}]'


def save_figure(fig, output, name):
    fig.savefig(output / f"{name}.svg", metadata={"Date": None}, bbox_inches="tight")
    fig.savefig(output / f"{name}.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def render_figures(result, root, output):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "svg.hashsalt": "hepta-topology-review-20261229"})
    rows = json.loads((root / "run/results.json").read_text())["rows"]
    fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.7), sharex=True, sharey=True)
    for ax, context, title in zip(axes, CONTEXTS, ("Factor cues", "Opaque pair cues")):
        for y, method in enumerate(METHODS):
            values = [x["mse"] for x in rows if (x["context"], x["split"], x["method"]) ==
                      (context, "unseen", method)]
            summary = lookup(result, context, "unseen", method)["mse"]
            mean = summary["mean"]
            lo, hi = summary["descriptive_bootstrap_95"]
            ax.scatter(values, y + np.linspace(-0.13, 0.13, 24), s=15,
                       color=COLOR[method], alpha=0.28, linewidth=0)
            ax.errorbar(mean, y, xerr=[[max(0, mean-lo)], [max(0, hi-mean)]],
                        fmt="D", color=COLOR[method], capsize=3, markersize=5, linewidth=1.6)
            ax.text(0.235, y, f"{mean:.3g}", ha="right", va="center", fontsize=9)
        ax.set_title(title, fontweight="bold")
        ax.set_xscale("log")
        ax.set_xlim(1e-6, 0.25)
        ax.set_xlabel("Unseen MSE (log scale; lower is better)")
        ax.grid(axis="x", which="major", color="#d9dfe5", linewidth=0.6)
        ax.set_yticks(range(len(METHODS)), [LABELS[m] for m in METHODS])
    axes[0].invert_yaxis()
    fig.suptitle("Unseen compositions — all 24 paired worlds retained", fontsize=15, fontweight="bold", y=0.98)
    fig.text(0.5, 0.01, "Small dots: world means. Diamonds/bars: mean and descriptive 95% world-bootstrap interval.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 0.92))
    save_figure(fig, output, "topology_unseen_mse")

    costs = result["costs"]
    y = np.arange(len(METHODS))
    fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.4), sharey=True)
    calls = [costs[m]["cell_calls"] for m in METHODS]
    axes[0].barh(y, calls, color=[COLOR[m] for m in METHODS], height=0.6)
    for yi, value in zip(y, calls):
        axes[0].text(value + 0.35, yi, str(value), va="center")
    axes[0].set_xlim(0, 23)
    axes[0].set_xlabel("Cell evaluations per input (algorithmic count)")
    call_cost = np.array(calls) * 0.0005
    total = np.array([costs[m]["declared_cost"] for m in METHODS])
    axes[1].barh(y, call_cost, color="#176b9b", height=0.6, label="Cell-count contribution")
    axes[1].barh(y, total-call_cost, left=call_cost, color="#40a39a", height=0.6,
                 label="Numeric-operation contribution")
    for yi, value in zip(y, total):
        axes[1].text(value + 0.00015, yi, f"{value:.6f}", va="center", fontsize=9)
    axes[1].set_xlim(0, 0.0145)
    axes[1].set_xlabel("Declared cost proxy per input")
    axes[1].legend(loc="lower right", fontsize=8)
    for ax in axes:
        ax.set_yticks(y, [LABELS[m] for m in METHODS])
        ax.grid(axis="x", color="#d9dfe5", linewidth=0.6)
        ax.set_axisbelow(True)
    axes[0].invert_yaxis()
    fig.suptitle("Inference accounting — the same costs in all 48 candidates", fontsize=15, fontweight="bold", y=0.98)
    fig.text(0.5, 0.01, "Counts and a declared proxy; these bars do not measure wall time, GPU kernels, network requests or energy.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 0.92))
    save_figure(fig, output, "topology_calls_cost")

    fig, axes = plt.subplots(2, 2, figsize=(13.4, 7.4), sharey=True)
    for i, context in enumerate(CONTEXTS):
        for j, metric in enumerate(("mse", "net_loss")):
            ax = axes[i, j]
            records = [next(x for x in result["paired_method_differences"] if
                            (x["context"], x["split"], x["comparator"]) == (context, "unseen", method))
                       for method in CONTROLS]
            for y, record in enumerate(records):
                summary = record[metric]
                mean = summary["mean"]
                lo, hi = summary["descriptive_bootstrap_95"]
                ax.errorbar(mean, y, xerr=[[max(0, mean-lo)], [max(0, hi-mean)]],
                            fmt="o", color="#176b9b" if i == 0 else "#cc693f", capsize=4)
                ax.annotate(f"{mean:+.3g}", (mean, y), xytext=(0, -16),
                            textcoords="offset points", ha="center", fontsize=8)
            ax.axvline(0, color="#454c52", linewidth=0.8)
            ax.set_yticks(range(4), [LABELS[m] for m in CONTROLS])
            ax.set_ylim(3.6, -0.6)
            ax.grid(axis="x", color="#d9dfe5", linewidth=0.6)
            ax.set_title(("Factor cues" if i == 0 else "Opaque cues") +
                         (" — MSE difference" if metric == "mse" else " — cost-adjusted difference"))
            ax.set_xlabel("Comparator − sparse; positive favors sparse")
    fig.suptitle("Paired unseen differences — 24 worlds, descriptive intervals", fontsize=15, fontweight="bold", y=0.99)
    fig.text(0.5, 0.01, "Post hoc 95% paired-world bootstrap intervals; no multiplicity adjustment, new gate or adoption.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    save_figure(fig, output, "topology_paired_differences")


def write_report(result, output):
    v, costs = result["validation"], result["costs"]
    lines = [
        "# 冻结拓扑实验结果：独立复核与配对世界分析",
        "",
        "日期：2026-12-29（America/New_York）。本报告是冻结运行完成后的描述性分析，"
        "没有重跑、重新拟合或修改原实验，没有更改原 campaign 的 alpha、接受决定或 adoption。",
        "",
        "## 1. 主要结论",
        "",
        "- factor cues 条件下，24 个候选全部达到冻结的接受门槛；opaque pair cues 条件下仅 2 个达到门槛，"
        "其余 22 个在 8,192 个 qualification 观测内未达到联合门槛。所有结果均保留。",
        "- factor 条件的未见组合误差接近使用真实 factor 标签的诊断 oracle。opaque 条件的局部 Cell 仍然拟合良好，"
        "但实际组合路由的未见误差明显较大；不能把类型兼容闭包等同于上下文可识别。",
        "- 两个 opaque 接受案例并不表示每个 split、每个指标都胜出。冻结门槛针对等权 seen/unseen 混合总体的"
        "含成本收益。两个案例的未见路由准确率都很低，且存在未见测试输给某个对照的情况。",
        "- 稀疏组合每输入计 2 次 Cell 计算，全兼容混合计 20 次；声明成本分别为 0.001560 和 0.012340。"
        "这是算法调用计数和声明的运算成本代理，不能称为 10 倍或 7.91 倍 wall-time 加速。",
        "",
        "## 2. 来源、完整性与统计单位",
        "",
        f"冻结提交：`{v['frozen_commit']}`。独立脚本核对了冻结源码 SHA256、结果中的源码身份、"
        "CLOUD_REVIEW 的来源摘要及 zip 摘要；CSV 与 JSON 的 576 行按键逐项一致。"
        "保存的均值、标准差、净损失、成本和调用计数均从原始汇总行重新核算。",
        "",
        "| 项目 | 核对结果 |", "|---|---|",
        "| 配对世界 | 24；同一 seed 的两种 context 共享生成世界 |",
        "| 候选评价 | 24 × 2 context = 48；不等于 48 个独立世界 |",
        "| 报告行 | 24 × 2 context × 2 split × 6 方法 = 576 |",
        "| 每个候选的数据划分 | train 2,048；selection 512；qualification 8,192；report seen/unseen 各 2,048 |",
        "| 拓扑 | 8 个观察节点、8 条观察边、16 条兼容路径，其中 8 条未见组合 |",
        "| 观察边覆盖 | 本次 48 个候选均满足冻结覆盖检查，没有丢弃或重采样失败 seed |",
        "| 实际外部教师请求 / 独立用户声明 | 0 / 0 |",
        "",
        "qualification 从 16 个 pair 均匀 IID 抽取，因 seen/unseen 各占 8 个 pair，其总体混合权重各为 1/2；"
        "实际 seen 数在 3,974–4,172 之间，并非固定各 4,096。reporting 则另用独立随机流生成"
        "每个 split 各 2,048 个案例。训练和 selection 只含观察边。",
        "",
        "本分析以 **24 个完整配对世界** 为重采样单位。同一世界的所有方法、两种 context 和两个 split "
        "始终使用同一组 bootstrap 索引；不会把 576 行或每行的 2,048 个案例当作独立样本。",
        "",
        f"区间为固定种子 `{result['statistical_scope']['bootstrap_seed']}`、"
        f"{result['statistical_scope']['bootstrap_replicates']:,} 次 world bootstrap 的 2.5%–97.5% 分位区间。"
        "它们用于描述世界间稳定性，是逐项、后验、未经多重比较校正的区间，不是新的 familywise 保证。"
        "这里没有逐例损失，无法另外估计世界内部的有限测试集误差。没有计算 p 值或据此重新选择方法。",
        "",
        "来源：[results.json](../run/results.json)、[metrics.csv](../run/metrics.csv)、"
        "[CLOUD_REVIEW.json](../CLOUD_REVIEW.json)、[冻结源码](../frozen/topology_experiment.py)、"
        "[冻结协议](../frozen/PROTOCOL.md)。完整核对结果和全部 48 个决定保存在 [topology_analysis.json](topology_analysis.json)。",
        "",
        "## 3. 未见组合误差与路由",
        "",
        "下表为全部 24 个世界的平均 MSE，以及描述性 95% world-bootstrap 区间；没有按照 accepted 筛选世界。",
        "",
        "| 方法 | factor cues：未见 MSE [区间] | opaque cues：未见 MSE [区间] |",
        "|---|---:|---:|",
    ]
    for method in METHODS:
        lines.append(f"| {ZH[method]} | {estimate_text(lookup(result, CONTEXTS[0], 'unseen', method)['mse'])}"
                     f" | {estimate_text(lookup(result, CONTEXTS[1], 'unseen', method)['mse'])} |")
    lines += ["", "![全部世界的未见组合 MSE](topology_unseen_mse.png)", "",
              "图中小点是单个世界的 MSE，菱形和横线分别为均值与描述性区间，横轴为对数尺度。"
              "oracle 直接使用实际 factor 标签，是不可用的诊断参考，不属于四个 qualification 对照。", ""]
    for context, label in zip(CONTEXTS, ("factor", "opaque")):
        a = lookup(result, context, "unseen", "composed_sparse")["route_accuracy"]
        seen = lookup(result, context, "seen", "composed_sparse")["mse"]
        lines.append(f"- {label}：稀疏组合未见路由准确率平均 {a['mean']:.6%}，"
                     f"世界范围 {a['minimum']:.6%}–{a['maximum']:.6%}；已见 MSE 平均 {seen['mean']:.7g}。")
    difference = next(x for x in result["paired_context_differences"] if
                      x["split"] == "unseen" and x["method"] == "composed_sparse")
    lines += ["", f"同一世界中，opaque 减 factor 的稀疏组合未见 MSE 配对差为 {estimate_text(difference['mse'])}。"
              "这是本生成机制下改变 cue 结构的比较，不是对真实用户或一般语言任务的外推。",
              "", "## 4. 相对对照的配对差异", "",
              "每个差值先在同一世界内计算，再跨 24 个世界汇总。定义为“对照 − 稀疏组合”，"
              "正值有利于稀疏组合。净损失定义为 MSE/4 + 声明成本。", "",
              "| context | 对照 | 未见 ΔMSE [区间] | 未见 Δ净损失 [区间] | ΔMSE > 0 的世界 |",
              "|---|---|---:|---:|---:|"]
    for context in CONTEXTS:
        for method in CONTROLS:
            x = next(x for x in result["paired_method_differences"] if
                     (x["context"], x["split"], x["comparator"]) == (context, "unseen", method))
            lines.append(f"| {'factor' if context == CONTEXTS[0] else 'opaque'} | {ZH[method]} | "
                         f"{estimate_text(x['mse'])} | {estimate_text(x['net_loss'])} | {x['mse']['positive_worlds']}/24 |")
    lines += ["", "![配对差异与描述性区间](topology_paired_differences.png)", "",
              "opaque 下，稀疏组合未见原始 MSE 可以差于 dense 或最佳固定路径，但成本调整可能改变与 dense "
              "的排序。平均配对差等于两个平均值之差，但其区间必须保留同一世界内的相关性，"
              "不能把两个独立均值区间相减来替代；图表和 JSON 均保留配对结构。",
              "", "## 5. 调用计数与声明成本的逐项核算", "",
              r"实际代码使用 $c=0.0005[\mathrm{calls}+(\mathrm{MAC}+\mathrm{other}+\mathrm{exp})/100]$。",
              "下表的成本在全部 48 个候选中相同；汇总读出的 selection 在全部候选中都选中了 interaction family。",
              "", "| 方法 | Cell 计算/输入 | MAC | 其他标量计数 | exp | 声明成本 |",
              "|---|---:|---:|---:|---:|---:|"]
    for method in METHODS:
        x = costs[method]
        lines.append(f"| {ZH[method]} | {x['cell_calls']} | {x['affine_macs']} | "
                     f"{x['other_scalar_units']} | {x['exp_count']} | {x['declared_cost']:.6f} |")
    lines += ["", "![调用与声明成本](topology_calls_cost.png)", "",
              "稀疏路径执行两个仿射 Cell，源码检查累计的每输入逻辑调用数为 2。dense 缓存四个 first-stage 输出，"
              "再执行 16 个 second-stage pair，计 20。它还包含 36 个 softmax 非 exp 标量步骤、16 个外积权重乘积、"
              "64 个 clipping 比较和 8 个 exp；32 个加权混合 MAC 包含在 dense 的 344 个 MAC 中。",
              "",
              "这些 Cell 计算数对应算法的每输入计算路径，不是实测 Python/BLAS kernel、GPU launch 或 RPC 次数。"
              "8 个 exp 虽单独列数，在声明公式中也按一个计数单位计价；这不意味着真实 exp 与 MAC 的时间或能耗相同。"
              "模型没有计入 Python 查找/分配、教师采集、训练摊销、独立评估、网络或能源。",
              "",
              "组合与 dense 共享 120 个 Cell 参数、72 个 factor-router 参数；pooled 有 90 个参数。"
              "组合/dense 还获得中间调用与组件身份监督，pooled 只获得最终输出监督，"
              "所以不能把全部差异归因于优化器或宣称完成参数、信息量匹配的比较。",
              "", "## 6. 接受门槛与两个 opaque 接受案例", "",
              "冻结的唯一候选是 composed_sparse，四个 complete controls 是 observed_route、best_fixed、pooled_head、"
              "dense_compatible。每个 seed/context 分配 alpha=0.05/48=1/960；固定 stakes 为 0.25、0.5、0.9，"
              "各过程使用固定凸混合。必须在同一 prefix 上四个 e-process 都达到 960。", "",
              "每步收益为 `(对照 MSE/4 − 候选 MSE/4 + 对照成本 − 候选成本)/1.01234`。"
              "它针对 fresh qualification 的 equal-mixture 分布，不要求 seen 与 unseen 各自优于每个对照，"
              "也不要求按未计成本的 MSE 排名第一。",
              "",
              "factor 的首次联合过线 prefix 为 1,592–3,721。opaque 只有下列两个接受。"
              "表中 qualification 的 MSE 差是从保存的平均 normalized gain、归一化分母和成本差代数还原，"
              "不是重跑数据；无法由这些总均值还原 qualification 的两个 stratum 各自贡献。",
              "",
              "| seed | 首次联合过线 | qualification seen 数 | 未见路由准确率 | 未见稀疏 MSE |",
              "|---|---:|---:|---:|---:|"]
    for case in result["accepted_opaque_cases"]:
        row = case["unseen_sparse"]
        lines.append(f"| {case['seed']} | {case['first_all_crossing']} | {case['qualification_seen_count']}/8192 | "
                     f"{row['route_accuracy']:.6%} | {row['mse']:.7g} |")
    lines += ["", "下表所有差值均为“对照 − 稀疏”，正值有利于稀疏。qualification 净收益未除以 1.01234。", "",
              "| seed | 对照 | qualification ΔMSE | Δ成本 | qualification Δ净收益 | 独立未见报告 Δ净损失 |",
              "|---|---|---:|---:|---:|---:|"]
    for case in result["accepted_opaque_cases"]:
        for c in case["controls"]:
            lines.append(f"| {case['seed']} | {ZH[c['control']]} | {c['qualification_mean_mse_difference']:+.7g} | "
                         f"{c['declared_cost_difference']:+.7g} | {c['qualification_mean_net_gain']:+.7g} | "
                         f"{c['reporting_net_differences']['unseen']:+.7g} |")
    lines += ["", "具体地，seed 29122043 的独立未见报告中，最佳固定路径的净损失低于稀疏组合，"
              "但 qualification 混合总体仍给出了相对该对照的正平均净收益。两个接受案例中，dense 的未见原始 MSE "
              "都更低，然而它的额外声明成本改变了净损失排序。这些现象与冻结门槛的定义一致。",
              "",
              "不能把这两个接受称为已证明的“错误接受”，也不能据此认定 opaque cue 已被识别。"
              "alpha 的条件零假设针对固定完整对照和 qualification 分布；独立 reporting 的单个 split 不是同一个命题。"
              "同样，22 个未接受是门槛未在有限样本内达到，不等于已经证明候选对所有任务无用。",
              "",
              "可从原文件核对 accepted、prefix 范围、终点 log-evidence 和完整 control 列表。"
              "但包内没有逐 prefix 的 e-process 数组或逐例 qualification 预测，所以本次只读分析不能独立重算"
              "每个“首次联合过线”的精确位置；该字段保留为冻结运行报告值。未为补齐此信息重跑实验。",
              "", "## 7. 全部配对世界：包括全部 22 个未接受", "",
              "“未达”表示冻结 qualification 在 8,192 个观测内未达联合门槛。终点最弱对照仅按最后一个 "
              "log-evidence 排序，不能被当作已重建完整 prefix 路径的失败原因。",
              "",
              "| seed | factor 首次过线 | factor 未见 MSE | factor 路由% | opaque 首次过线 | opaque 未见 MSE | opaque 路由% | opaque 终点最弱对照 / logE |",
              "|---|---:|---:|---:|---:|---:|---:|---|"]
    ledger = {(x["seed"], x["context"]): x for x in result["all_candidate_decisions"]}
    for seed in sorted({key[0] for key in ledger}):
        a, b = ledger[seed, CONTEXTS[0]], ledger[seed, CONTEXTS[1]]
        ar, br = a["reporting"]["unseen"], b["reporting"]["unseen"]
        weakest = b["final_weakest_control"]
        lines.append(f"| {seed} | {a['decision']['first_all_crossing']} | {ar['mse']:.6g} | "
                     f"{100*ar['route_accuracy']:.3f} | {b['decision']['first_all_crossing'] or '未达'} | "
                     f"{br['mse']:.6g} | {100*br['route_accuracy']:.3f} | "
                     f"{weakest} / {b['decision']['final_log_evidence'][weakest]:.4f} |")
    lines += ["", "## 8. 可复现性与结论范围", "",
              "在本目录执行：", "",
              "```bash", "python3 analyze_topology_results.py --input .. --output . --bootstrap 20000", "```", "",
              "脚本仅读取冻结文件并重新计算汇总、代数成本和后验配对区间；不会导入或执行原实验模块，"
              "不会再训练或再抽取实验案例。numpy 和 matplotlib 使用已有环境，无网络安装依赖。"
              "PNG 与 SVG 均可共享；SVG 保留矢量图形。",
              "",
              f"冻结程序报告的计算段耗时为 {result['original_run']['elapsed_seconds']:.6f} 秒，"
              "这不是单方法 latency benchmark，也不含完整 provision/setup/collect 生命周期，不能据此比较方法加速。"
              "保留回执未报告 provider 账单金额，费用应记为未知而不是零。CLOUD_REVIEW 记录 5 个原单元测试通过及"
              "资源 release 已确认；本分析没有重新执行那些测试。",
              "",
              "本次证据支持：在固定 affine 算子、给定端口与两跳深度、可转移 factor cue 的合成环境中，"
              "由观察调用拟合的 Cell 可以组合出未见路径并有较好报告表现；稀疏执行在声明成本模型中较便宜。"
              "它没有证明任意拓扑涌现、独立用户增长收益、真实 Agent/MCP 端到端质量、生命周期 PoUW 利润、"
              "通用 foundation model 或整体 BP 替代。原来的 0.05 campaign 风险预算和 production adoption=false 均保持不变。",
              "", "### 输入摘要", "", "| 输入 | SHA256 |", "|---|---|"]
    for name, value in v["input_sha256"].items():
        lines.append(f"| `{name}` | `{value}` |")
    lines += ["", "分析源码身份、完整数字与所有决定见 `topology_analysis.json`；"
              "输出文件摘要见 `ANALYSIS_MANIFEST.json`。"]
    (output / "TOPOLOGY_RESULTS_ZH.md").write_text("\n".join(lines) + "\n")
