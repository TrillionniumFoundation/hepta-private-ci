"""Render the already completed, immutable public-summary audit. No target imports."""
from pathlib import Path
from fractions import Fraction as F
import csv
import hashlib
import json
import os
import resource
import time

ROOT = Path(__file__).resolve().parent
RESULT_SHA = '3fc409a36b295e7b4a56669a79c0058b3d75e1b0b1d2bc73b5ee618351f3aa52'
UPSTREAM = 'a9cfdb72605d3ad4230113fa683582ed620ce9b9'
OUT = ROOT / 'publication'


def pin(b):
    return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())


def write(name, text):
    with (OUT / name).open('x', encoding='utf-8', newline='') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())


def main():
    c0, t0 = time.process_time(), time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    raw = (ROOT / 'audit_once/RESULT.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == RESULT_SHA
    result = json.loads(raw)
    qual = json.loads((ROOT / 'audit_once/SYNTHETIC_QUALIFICATION.json').read_bytes())
    original = json.loads((ROOT / 'ORIGINAL_EXECUTION.json').read_bytes())
    assert result['complete'] and len(result['settings']) == 20
    assert len(result['comparisons']) == 40 and qual['complete']
    OUT.mkdir(exist_ok=False)
    holm = {(x['metric'], x['comparison']): x for x in result['multiple_comparison_sensitivity']}
    settings = {(x['model'], x['bench']): (i, x) for i, x in enumerate(result['settings'])}
    rows = []
    for z in result['comparisons']:
        i, s = settings[z['model'], z['bench']]
        n = z['n']
        b, a = s['categories']['base'], s['categories'][z['method']]
        row = dict(setting_index=i, model=z['model'], benchmark=z['bench'], method=z['method'], n=n,
                   upstream_WSP_empty_edit=s['empty_edit'], strict_delta_count=z['strict_delta_count'],
                   strict_gain_pp_exact=z['strict_gain_pp'], strict_gain_pp=float(F(z['strict_gain_pp'])),
                   lenient_delta_count=z['lenient_delta_count'], lenient_gain_pp_exact=z['lenient_gain_pp'],
                   lenient_gain_pp=float(F(z['lenient_gain_pp'])), recovered_net_count=z['recovered_net_count'],
                   recovered_net_pp_exact=z['recovered_net_pp'], recovered_net_pp=float(F(z['recovered_net_pp'])),
                   true_U_to_S_lower_count=z['actual_U_to_S_identified_bounds'][0],
                   true_U_to_S_upper_count=z['actual_U_to_S_identified_bounds'][1],
                   base_parsed_n=z['base_parsed_n'], base_parsed_delta_count=z['base_parsed_delta_count'])
        for label, values in [('base', b), ('edited', a)]:
            row.update({label + '_' + k: v for k, v in zip(('S', 'P', 'U', 'V'), values)})
        for metric, field in [('strict', 'strict'), ('lenient', 'lenient'), ('base_parsed_subset', 'parsed')]:
            family = holm[metric, z['method'] + '_vs_base']
            row[field + '_published_p'] = z['published_p'][field]
            row[field + '_Holm_reject'] = family['holm_reject'][i]
            row[field + '_Holm_adjusted_p_exact'] = family['holm_adjusted_p'][i]
        rows.append(row)
    with (OUT / 'COMPARISONS_40.csv').open('x', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
        f.flush(); os.fsync(f.fileno())
    with (OUT / 'HOLM_8_FAMILIES.csv').open('x', encoding='utf-8', newline='') as f:
        fields = ['metric', 'comparison', 'family_size', 'positive', 'negative', 'p_rounding_stable', 'paired_p_recomputed']
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader()
        for z in result['multiple_comparison_sensitivity']:
            writer.writerow(dict(metric=z['metric'], comparison=z['comparison'], family_size=20,
                                 **z['holm'], p_rounding_stable=z['decisions_stable_over_p_rounding_interval'], paired_p_recomputed=False))
        f.flush(); os.fsync(f.fileno())
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'svg.fonttype': 'none', 'axes.spines.top': False, 'axes.spines.right': False})
    fig, axes = plt.subplots(1, 2, figsize=(17.6, 15.6), sharey=True, gridspec_kw={'width_ratios': [1.38, 1]})
    colors = {'GRPO': '#cf6c32', 'WSP': '#2878b5'}
    for j, z in enumerate(rows):
        color = colors[z['method']]
        if (j // 2) % 2 == 0:
            for ax in axes: ax.axhspan(j - .5, j + .5, color='#f3f5f7', zorder=0)
        axes[0].barh(j, z['strict_gain_pp'], height=.66, color=color, alpha=.88, zorder=2)
        axes[0].plot(z['lenient_gain_pp'], j, 'D', markersize=4.5, markeredgecolor='#263847', markerfacecolor='white', zorder=3)
        if z['strict_Holm_reject']:
            axes[0].text(z['strict_gain_pp'] + .42, j, '*', va='center', fontsize=12, color='#263847')
        lo = 100 * z['true_U_to_S_lower_count'] / z['n']; hi = 100 * z['true_U_to_S_upper_count'] / z['n']
        axes[1].plot([lo, hi], [j, j], color=color, linewidth=2.8, solid_capstyle='butt')
        axes[1].plot([lo, hi], [j, j], '|', color=color, markersize=7)
        axes[1].plot(z['recovered_net_pp'], j, 's', markersize=4.6, markeredgecolor=color, markerfacecolor='white', zorder=3)
    axes[0].set_yticks(range(40), [f"{z['model']} / {z['benchmark']} / {z['method']}" for z in rows], fontsize=8.4)
    axes[0].set_ylim(39.8, -.8); axes[0].set_xlim(-2.2, 51.5)
    upper = max(100*z['true_U_to_S_upper_count']/z['n'] for z in rows)
    axes[1].set_xlim(min(-2.2, min(z['recovered_net_pp'] for z in rows)-.5), upper+1.5)
    for ax in axes:
        ax.axvline(0, color='#7a8790', linewidth=.8); ax.grid(axis='x', color='#dce2e6', linewidth=.6); ax.set_axisbelow(True)
    axes[0].set_title('A. Strict gain and lenient gain', loc='left', fontsize=14, pad=14)
    axes[1].set_title('B. Identified U-to-S flow and net U reduction', loc='left', fontsize=14, pad=14)
    axes[0].set_xlabel('Accuracy gain over base (percentage points)')
    axes[1].set_xlabel('Share of the complete benchmark (percentage points)')
    axes[0].legend(handles=[Line2D([0],[0],color=colors['GRPO'],lw=6,label='GRPO strict'),Line2D([0],[0],color=colors['WSP'],lw=6,label='WSP strict'),Line2D([0],[0],marker='D',linestyle='',markerfacecolor='white',color='#263847',label='Lenient gain')], loc='lower right', fontsize=9, frameon=True)
    axes[1].legend(handles=[Line2D([0],[0],color='#4b5963',lw=3,label='True U-to-S identified range'),Line2D([0],[0],marker='s',linestyle='',markerfacecolor='white',color='#4b5963',label='Net U reduction')],loc='lower right',fontsize=9,frameon=True)
    fig.suptitle('Public WSP vs GRPO: complete 20-setting audit', x=.02, ha='left', fontsize=20, weight='bold', y=.982)
    fig.text(.02,.956,'All 40 comparisons retained; plotted from the immutable completed audit, with no new model run.',fontsize=11,color='#42525e')
    fig.text(.02,.035,'* Saved within-family Holm rejection for strict accuracy vs base (20 tests per family); original paired p-values were not recomputed.\nU: leniently correct but not parsed. The interval is an identification bound, not a confidence interval; net U reduction is not a paired transition count.\nSource: Day333/wsp-vs-grpo @ a9cfdb72605d; audit result SHA256 3fc409a36b295e7b4a56669a79c0058b3d75e1b0b1d2bc73b5ee618351f3aa52.',fontsize=9,color='#42525e')
    fig.subplots_adjust(left=.23,right=.985,bottom=.095,top=.918,wspace=.12)
    fig.savefig(OUT/'FIGURE_2_PANEL.png',dpi=180,metadata={'Software':'Matplotlib; immutable saved-result rendering'})
    fig.savefig(OUT/'FIGURE_2_PANEL.svg',metadata={'Date':None,'Description':'All 40 saved public comparisons; no new model evaluation'})
    plt.close(fig)
    htable = '\n'.join(f"| {x['metric']} | {x['comparison']} | {x['holm']['positive']} | {x['holm']['negative']} | 是 |" for x in result['multiple_comparison_sensitivity'])
    dtable = '\n'.join(f"| {x['model']} / {x['bench']} / {x['method']} | {x['shown']} | {float(F(x['exact'])):.10f} | {float(F(x['shown'])-F(x['exact'])):+.10f} |" for x in result['derived_display_mismatches'])
    ctable = '\n'.join(f"| {x['model']} | {x['benchmark']} | {x['method']} | {x['strict_gain_pp']:+.4f} | {x['lenient_gain_pp']:+.4f} | {x['recovered_net_count']} | [{x['true_U_to_S_lower_count']}, {x['true_U_to_S_upper_count']}] | {'是' if x['strict_Holm_reject'] else '否'} |" for x in rows)
    report = f'''# WSP 与 GRPO 公开结果：整数一致性、格式恢复与配对流量边界复核

## 已完成的结果

本次唯一正式事件完整保留 5 个模型 × 4 个任务的 20 组设置、40 项相对基线比较，以及 5 个 WSP 空编辑设置。180 个已发布边际百分比在其显示精度内都对应唯一整数计数。未修改的原 FCS 实现通过 16 个合成流夹具；816 个合成运输表和 1,632 个端点见证均通过。没有运行新模型、训练、推理、权重修改或从汇总表重新产生原配对 p 值。[完整结果](../audit_once/RESULT.json)与[原始执行回执](../ORIGINAL_EXECUTION.json)保留了本次资格和成本。

以原论文报告的 p 值作事后敏感性分析，对每个预设展示族分别进行 20 项 Holm 校正：严格正确率相对原模型的正向显著设置数为 GRPO 18、WSP 11；在原模型已成功解析的固定子集上，分别为 GRPO 10 正向/1 负向、WSP 1 正向/1 负向。这支持在这套已发布实验中区分任务能力变化与输出格式变化，不能据此断言任意 WSP 算法不可能有效，也不能外推到 Hepta 的结构化决策图。

## 来源、范围与复现层次

上游为 [Day333/wsp-vs-grpo 固定提交](https://github.com/Day333/wsp-vs-grpo/tree/{UPSTREAM})，论文 [Can Weight-Space Programming Replace GRPO for LLM Post-Training?](https://arxiv.org/abs/2612.25872)。本包保存 16 份原 MIT 许可源码/文档，逐文件绑定原提交、长度、SHA256 与 Git blob，见 [PINNED_SOURCE_IDENTITIES.json](../PINNED_SOURCE_IDENTITIES.json) 和 [LICENSE](../vendor/LICENSE)。

上游设置包含 Qwen2.5-0.5B、Qwen3-0.6B、Qwen3.5-0.8B、Qwen3.5-4B 和 Gemma-3-270M-IT；任务样本数分别为 GSM8K 1,319、MATH 5,000、BoolQ 3,270、ARC-Challenge 1,172。WSP 预算是 50 次 forward 工具调用，不能改称 50 个样本；GRPO 使用上游规定的一轮 LoRA 训练。两者预算单位、搜索流程和训练路径不同，本审计不宣称等 FLOPs、等实际成本或方法全局公平最优。

公开仓库没有本次所有原始逐题配对预测、训练运行目录和检查点。因此完成的是原源码的合成功能复现及公开汇总的独立精确核验；原真实训练、全部模型评估和原配对检验没有被重跑。论文成本数字是历史报价模型，不是本次真实已支付费用，也不是当前云资源报价。本报告不据此做当前经济性承诺。[原研究范围](../METHOD_AND_SCOPE_ZH.md)

## 为什么净格式恢复数不等于真正的 U→S 样本数

把输出分成四类：S 为严格正确；P 为成功解析但错误；U 为宽松判定正确但未成功解析；V 为未解析且宽松判定错误。严格正确数为 S，宽松正确数为 S+U，于是有精确恒等式：

`ΔS = Δ(S+U) + (U_base − U_edited)`。

FCS 中的 recovered 对应最后一项的净变化。它可以包含 U 流向 S、P 或 V，以及其他类流入 U 的抵消；因此它不是逐题因果归因，也不自动等于 U→S。给定原模型成功解析子集上编辑后严格正确的数量 B，令 K=S_edited−B，则未解析的 U/V 到严格正确的总流量为 K。真正 U→S 的可识别紧界是 `max(0,K−V_base) ≤ U→S ≤ min(U_base,K)`。本次为上下界保存了满足全部行列边际和 B 约束的完整 4×4 非负整数运输见证。

例如 Qwen2.5/GSM8K/GRPO 严格正确增加 115、宽松正确增加 90、U 净减少 25；公开边际和原解析子集信息只把真正 U→S 限定在 0–28。把净减少 25 当作已观察到的 25 个格式修复样本会超出证据。图 B 同时显示紧界与净 U 变化；线段是可识别范围，不是置信区间。

![完整 40 项比较及配对流量边界](FIGURE_2_PANEL.png)

## 多重比较敏感性

以下每行是独立的 20 项展示族，显著阈值为 0.05。正负方向由相应公开统计量决定，p 值直接使用已发布值；本审计没有用边际计数虚构配对检验。8 个族不是一次统一的 160 项校正，也不是预先未曝光数据上的确认研究。所有保存结论在原 p 值显示精度允许的区间两端均保持相同。

| 指标 | 比较 | Holm 正向 | Holm 负向 | p 舍入区间稳定 |
|---|---|---:|---:|---|
{htable}

WSP 对 GRPO 的严格指标有 1 个显著正向和 13 个负向设置；宽松指标为 0 个正向、13 个负向。未显著不等于等效，特别是高基线精度、小幅编辑或样本数有限时。本报告保留全部零编辑和非显著设置，不在看过结果后缩小比较范围。

## 7 个四位显示偏差

七项都是派生 `len` 展示值与唯一整数计数对应值的四位舍入存在细微差别；每项绝对差均小于 0.0001 个百分点。保存的原展示值均满足其展示级 `len = gain − rec`，与先舍入各项再做减法的情形一致，但单凭汇总不能证明上游具体生成顺序。没有据此判断数据造假、显著性改变或实质模型异常。

| 设置 | 原显示 pp | 整数计数导出的 pp | 显示−精确 pp |
|---|---:|---:|---:|
{dtable}

## 全部 40 项结果

以下显示值四舍五入到四位，完整整数、精确分数、原 p 值、保存的 Holm 决策和四类边际均在 [COMPARISONS_40.csv](COMPARISONS_40.csv)。U→S 一列以样本数表示。星号图形的资格与最后一列相同，均指严格指标相对原基线的保存 Holm 决策。

| 模型 | 任务 | 方法 | 严格增益 pp | 宽松增益 pp | U 净减少数 | 真 U→S 紧界 | 严格 Holm 拒绝 |
|---|---|---|---:|---:|---:|---|---|
{ctable}

## 对 Hepta Weight-Space Programming 的具体含义

这项公开证据要求把“直接编辑能改变输出”与“提升目标能力”分开验收。对 Hepta，格式恢复的对应风险是局部算子、终点标签或全状态 Q 变化很好看，但实际根分布收益、完整兑现支付尾部、执行成本或外部规律仍退化。解析结构提供了更强的可检验对象：固定数学输入、真实动作解码、访问质量、完整终点支付及可回滚的参数字。

因此已有 Hepta 研究继续同时保存直接解、同目标梯度对照、未修改父模型、算力和教师构造成本；先冻结候选，再形成独立世界；保留收益与风险的所有退化。该公开表格不能替代真实 Hepta 检查点测试，也不能证明 Agent 已直接理解内部电路。相反，本次配对流量紧界展示了一个可复用原则：证据不足时给出精确可识别范围，避免把漂亮的分解指标解释成未观察到的机制。

## 执行、独审与可复核性

唯一正式审计由冻结协议 `9779f1461640180a7a77943846f807df048c6b2819e2dae7a64220d2c8419749` 驱动，原工具 chunk `07690e`、exit 0；进程 fsync 后快照为 CPU 0.140583115 s、wall 0.138246393 s，工具墙钟 0.184169865 s。科学输出 58,941 B；锁和外部回执另存。CPU/wall 快照在最终 stdout flush 前，不宣称等于全部端到端成本。

独立保存结果审阅只读取已产生结果、公开原表和源码身份，复核 180 边际、40 对比、80 个上下界见证、120 个原 p 值身份和 7 项展示偏差；没有再次调用目标 FCS、资格脚本、模型或优化器。其工具 chunk `cbe4ea`、exit 0、工具墙钟 0.264515502 s。报告绘图另行计成本，不混入研究执行。两份独审及证据随包保存。

本报告唯一数据源 RESULT 为 39,104 B，SHA256 `{RESULT_SHA}`。本次报告生成仅做保存字段格式化、CSV 和图表输出，不重新进行原实验、Holm 排序或配对检验。图的浮点坐标只用于显示；所有论断可回到原整数和精确分数。当前 Library 配额阻止新上传，完整文件以本地和 Git 固定版本保留，不删除旧用户档案。
'''
    write('REPORT_ZH.md', report)
    assert (ROOT / 'audit_once/RESULT.json').read_bytes() == raw
    files = {p.name: pin(p.read_bytes()) for p in sorted(OUT.iterdir()) if p.is_file()}
    receipt = dict(result=pin(raw), complete=True, compared_rows=40, holm_families=8, files=files,
                   renderer_source=pin(Path(__file__).read_bytes()), matplotlib_version=matplotlib.__version__,
                   report_CPU_seconds=time.process_time()-c0, report_wall_seconds=time.monotonic()-t0,
                   model_forwards=0, target_audit_reruns=0, original_paired_p_recomputed=False,
                   cost_scope='Rendering process snapshots before manifest write and stdout flush.')
    write('REPORT_MANIFEST.json', json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2)+'\n')
    print(json.dumps(dict(complete=True, files=len(files)+1, rows=40, CPU_seconds=time.process_time()-c0, wall_seconds=time.monotonic()-t0),sort_keys=True),flush=True)


if __name__ == '__main__':
    main()
