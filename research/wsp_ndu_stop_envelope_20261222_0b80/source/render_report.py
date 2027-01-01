"""Render the saved result only; no target kernel, PMF or model is rerun."""
from fractions import Fraction as F
from pathlib import Path
import csv
import hashlib
import io
import json
import os
import resource
import time

ROOT = Path(__file__).resolve().parent
CPU, WALL = time.process_time(), time.monotonic()
os.environ['MPLCONFIGDIR'] = str(ROOT/'plot_cache')
os.environ['OPENBLAS_NUM_THREADS'] = '1'
resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
resource.setrlimit(resource.RLIMIT_AS, (768*1024*1024,)*2)
raw = (ROOT/'output_once/RESULT.json').read_bytes()
assert len(raw) == 116993 and hashlib.sha256(raw).hexdigest() == '5282a2ff91c49c683338c4ad50b1cdb2bf66b04349034b15034d17eac04f6d45'
saved = json.loads(raw)
assert saved['complete'] and saved['strict_C_STOP_dominance_proved'] == 18
out = ROOT/'publication'
out.mkdir(exist_ok=False)


def number(q):
    return float(F(q))


rows = []
table = []
for group in saved['families']:
    models = {x['model']: x for x in group['models']}
    c = models['C']; candidate = models['candidate']
    cross = next(x for x in group['comparisons'] if x['model'] == 'candidate')
    table.append('| '+group['selection']+' | '+group['law']+' | '+
        f"{number(candidate['stop_crossing_interval'][0]):.9f} | "+
        f"{number(c['stop_crossing_interval'][0]):.9f} | "+
        f"{number(cross['pairwise_C_crossing_interval'][0]):.9f} | 是 |")
    for model in group['models']:
        lo, hi = model['possible_optimal'], model['guaranteed_optimal']
        stop = model['stop_crossing_interval']
        rows.append({'selection': group['selection'], 'law': group['law'], 'model': model['model'],
            'mean_low': model['intervals'][0], 'mean_high': model['intervals'][1],
            'risk_low': model['intervals'][2], 'risk_high': model['intervals'][3],
            'possible_empty': lo['empty'], 'possible_lower': lo['lower'], 'possible_upper': lo['upper'],
            'guaranteed_empty': hi['empty'], 'guaranteed_lower': hi['lower'], 'guaranteed_upper': hi['upper'],
            'stop_crossing_lower': None if stop is None else stop[0],
            'stop_crossing_upper': None if stop is None else stop[1]})
buf = io.StringIO(newline='')
writer = csv.DictWriter(buf, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
(out/'REGIONS_30.csv').write_text(buf.getvalue())

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
colors = {'candidate': '#286fbc', 'e6': '#dc8a3e', 'r3': '#9879af', 'C': '#208675', 'STOP': '#202b33'}
fig, axes = plt.subplots(3, 2, figsize=(12.2, 9), squeeze=False)
lookup = {(g['selection'], g['law']): g for g in saved['families']}
for row, selection in enumerate(('all', 'iid', 'ood')):
    for col, law in enumerate(('learned', 'independent')):
        ax = axes[row, col]; group = lookup[selection, law]
        comparator = next(m for m in group['models'] if m['model'] == 'C')
        cutoff = number(comparator['stop_crossing_interval'][0]); xmax = 1.45*cutoff
        grid = [xmax*i/160 for i in range(161)]
        for model in group['models']:
            mu = number(model['intervals'][0]); risk = number(model['intervals'][2])
            label = 'Fixed-C terminal candidate' if model['model'] == 'candidate' else model['model']
            ax.plot(grid, [mu-k*risk for k in grid], color=colors[model['model']],
                    linewidth=2.3 if model['model'] in ('C','STOP') else 1.4,
                    label=label, linestyle='--' if model['model'] in ('e6','r3') else '-')
        ax.axvline(cutoff, color=colors['C'], linewidth=1, linestyle=':')
        ax.text(cutoff, .035, f'C / STOP\n{cutoff:.6f}', ha='center', fontsize=8, color=colors['C'])
        ax.set_title(f'{selection.upper()} ({group["worlds"]} worlds) / {law}', loc='left', fontsize=11)
        ax.set_xlim(0, xmax); ax.grid(alpha=.2); ax.spines[['right','top']].set_visible(False)
        if col == 0: ax.set_ylabel('Research utility')
        if row == 2: ax.set_xlabel('Risk-aversion parameter kappa')
fig.suptitle('Adding root STOP changes the relevant NDU comparison', x=.065, ha='left', fontsize=18, y=.985)
handles, labels = axes[0,0].get_legend_handles_labels()
fig.legend(handles, labels, loc='upper left', bbox_to_anchor=(.06,.951), ncol=5, frameon=False, fontsize=9)
fig.text(.065,.027,'All 18 candidate/E6/R3 regions are exactly empty for every kappa >= 0; each is strictly below max(C, STOP).',fontsize=9)
fig.text(.065,.010,'Display uses saved interval endpoints; exact rational regions and tiny crossing uncertainty are retained. Already exposed research worlds; C planning costs unpriced.',fontsize=8)
fig.subplots_adjust(left=.075,right=.985,bottom=.09,top=.885,hspace=.35,wspace=.18)
fig.savefig(out/'STOP_ENVELOPE_6.png', dpi=145)
fig.savefig(out/'STOP_ENVELOPE_6.svg')
plt.close(fig)

report = '''# NDU 全局比较补上根 STOP：六组精确上包络结果

## 关键结果

在此前固定的 all / IID / OOD 三个集合、own（文件名 learned）/ independent 两种规律下，加入根 STOP 后，原固定-C 终端控制候选、E6、R3 的“可能最优区间”全部为空：**18/18 项在任何 κ≥0 都不可能成为本次五策略族的最优者**。C 与 STOP 两者取效用较大者，即可在所有非负 κ 上严格压过这三者。每项结论同时保存了完整区间交和独立的两端正余量见证。

这修正的是此前两两 NDU 比较的解释，不改变原始均值或风险数据。候选相对 E6/R3 的均值增加、风险下降仍然成立；候选在足够大 κ 下超过 C 也仍成立。但这个交点出现时，两者已同时低于根 STOP。不能用“在高风险厌恶下胜过 C”来证明候选值得采用。

## 五策略的身份与适用范围

C 是原 checkpoint-table Bellman 结构规划策略：使用检查点自身的部署转移表、混淆表和公开世界信息，而不是把独立评估规律输入策略。它具有独立的构表、存储和执行成本。candidate 是保持 C 信息采集路径的终端提交/STOP 保留控制器。二者不是已经写入 E6 原 196 参数末层并通过质量门的新权重。

因此，本结论是这五个既有策略在**既有研究支付定义**下的比较。没有证明同容量神经头可以实现 C，也没有把 C 的规划费用当成真实零成本。搜索、模型推理、验证与部署费用尚未共同计价，生产 NDU 与交易 PnL 不能由此推断。这里在不同 κ 选择一个固定策略，不是随机混合策略；没有假设 CVaR 对策略混合线性。

本次全部输入是已经曝光的 305 世界保存结果，其中 IID/OOD 各136个。没有新增世界或确认集，也没有据本次结果重新选权重或风险价格。

## STOP 的零支付从哪里来

原任务 `joint_task.py` 的根状态设置 charges=0；动作0在任何新费用累加前终止，并令 submitted=None；终端评估将其 reward 设为0、utility=reward−charges。因此根 STOP 的收益与损失都确定为0，均值和 CVaR95 均为0。这一证明不适用于已经发生费用的中途 STOP，也没有覆盖外部部署和资源费用。

该源文件完整 SHA256 为 `51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5`；独立审阅保留精确函数位置。原图规范费用是沿路径原 F64 费用字的精确和，根路径为空，与原任务零费用一致。

## 六组完整比较

表中阈值显示到9位小数。真实阈值是有理数区间；显示相同不表示上下界完全相等。C 保证占优区间的右端是其零效用阈值下界，STOP 保证占优区间的左端是该阈值上界；极窄间隔内仅需保留 C/STOP 两者，三种被支配策略仍然严格排除。

| 集合 | law | 候选开始低于STOP的阈值 | C/STOP 切换阈值 | 候选/C 两两交点 | 候选全域被C+STOP严格支配 |
|---|---|---:|---:|---:|---|
'''+'\n'.join(table)+'''

以全305世界 own law 为例：候选平均收益约0.237740059、CVaR95约1.177998481；C分别约0.321861956、1.239629058。候选在 κ约0.201816949 已达到零效用，C到约0.259643765才达到零；候选超过 C 要到 κ约1.364937676。在这最后一个区间比较谁的负效用较少，遗漏了效用为零的根 STOP。

![六组含STOP的全局风险效用比较](STOP_ENVELOPE_6.png)

图只展示各组 C/STOP 转换附近的有限 κ 范围；全非负半轴的排除结论来自精确不等式求交，不能靠图形外推。图坐标使用原保存区间的端点浮点显示；完整分数、每个对手不等式、空集原因与严格余量见 [RESULT](../output_once/RESULT.json) 和 [30行区域表](REGIONS_30.csv)。

## 为什么这个排除是严格的

若 μ_i∈[μLi,μUi]、r_i∈[rLi,rUi]，则 κ≥0 时 L_i=μLi−κrUi ≤ U_i ≤ H_i=μUi−κrLi。真实最优者必满足 H_i≥L_j 对每个 j 成立；这些一次不等式与非负半轴的交若为空，便严格排除它。充分的保证最优区域则用 L_i≥H_j，二者从不混用。

另一个更直观的证明只用 C 与 STOP。设 t_i=μUi/rLi，检查 κ=0 和 κ=t_i 时 L_C−H_i 均严格为正，则整个 [0,t_i] 上 C 都严格更好；κ>t_i 时 H_i<0，STOP严格更好。本次18项的两端余量全部严格正。这对区间内全部可能真实均值与风险都成立，不依赖取中点或舍入精度。

这不是所有策略空间上的最优性结论，不排除以后有真正更好的风险感知策略；它排除的是当前候选应靠高 κ 优势被采用的理由。

## 完成的资格、执行与成本

独立参照枚举625组精确仿射家族，检查7,014次区间成员关系和808次支配关系；4个区间家族的64角点完成1,200次内外包络包含检查；10个非法输入全部拒绝。参照直接在所有非负交点及开区间计算效用，没有复用被审区间交算法。

v1 原事件工具 `b8c4d0` exit1：资格已完成后，实际 reader 误把48个上下包络与24条模型区间记录当成相同计数，在实际家族计算前停止。原源、冻结协议、原回执和已完成资格均保留，未删除失败。v2只修正这一已观察 schema 并绑定复用已完成资格，未再次运行资格核。

v2 原工具 `4c1635` exit0，唯一完整结果为116,993B，SHA256 `5282a2ff91c49c683338c4ad50b1cdb2bf66b04349034b15034d17eac04f6d45`；冻结协议为3,736B，SHA256 `d790235d871c7879d0376d082d9ee67c0e0fcf8b0b4c5472e4f63af0c0188ab8`。fsync后CPU约0.045426451秒、wall约0.062948938秒，RSS峰值13,056KiB，输出连锁117,771B。该快照不等于总工具端到端时间；v1 CPU未捕获，不能填零，工具墙钟0.170655907秒另存。绘图与报告成本另行记录。

0次新模型 forward、0次梯度、0次新PMF/DP/LP、0次新随机数或世界、0次生产修改。已有24条有理数均值/风险包络完整身份为59,064B / `9f5cc539aaed68eeb92f96f42dac43394af8babf438e67aa858488b09fadf835`，来自已完成的305世界混合风险审计，未在本次重算。

## 对下一步权重编辑的影响

风险验收至少同时保留未修改父模型、可计算的结构规划比较者与根 STOP；同时报告这些比较者的构造和推理成本。若只对一个较弱父模型验证相对改进，仍可能采用被另一个已有策略或停止决策全域压过的候选。

下一项实际工作是用已经保存的七臂动作检查新的全局风险门，识别真实编辑被拒绝的位置；随后才能把可达到的安全动作约束连接到参数修改。当前结果没有生成新权重，不改变任何正在训练的 checkpoint，也不会绕开旧147执行的历史UNKNOWN。
'''
(out/'REPORT_ZH.md').write_text(report)
manifest = []
for path in sorted(out.iterdir()):
    body = path.read_bytes(); manifest.append({'name':path.name,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()})
receipt = {'saved_result_sha256':hashlib.sha256(raw).hexdigest(), 'new_target_executions':0,
           'CPU_s':time.process_time()-CPU,'wall_s':time.monotonic()-WALL,'files':manifest}
(out/'RENDER_RECEIPT.json').write_text(json.dumps(receipt,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
print(json.dumps(receipt,ensure_ascii=False))
