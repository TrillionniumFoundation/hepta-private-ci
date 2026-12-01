"""Generate the numerical report directly from terminal scored and checked artifacts."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
load=lambda p:json.loads((HERE/p).read_bytes())
def fmt(x,n=6):return f'{x:.{n}f}'
def gap(v):return f"{v['mean']:+.6f} [{v['lohi'][0]:+.6f}, {v['lohi'][1]:+.6f}]"
def show():
    raw=load('result.json');f=load('frozen-fit.json');late=load('late-calibration.json');manifest=load('waveform-manifest.json')
    prior=raw['methods']['native_prices']['path_fitted'];new=raw['methods']['native_prices']['time_fitted']
    obs=new['observed'];pc=raw['contrasts']['native_prices_timing_minus_path_fitted'];control=raw['contrasts']['native_minus_flat_timing_fit']
    l=late['native_prices'];ds=len(raw['donors']);n=sum(v['total'] for v in new['donors'].values())
    lines=['# 用逐段条件时刻似然训练同边际的连续首达过程','',
      f"在预先锁定的下一批新小鼠中，原生几何的条件时刻训练相对整条电压路径训练，逐供体时刻 NLL 差为 **{gap(pc['time'])} nat/初始窗口**。有 {pc['time']['negative']} 只降低，{pc['time']['positive']} 只升高。整轨迹 NLL 的配对差为 **{gap(pc['path'])}**。这里比较的是同一个两分量模型、同一批训练供体和同一项初始混合参数。",'',
      '## 同一生成律，两个训练目标','',
      '原生年龄传输 A 与无漂移吸收布朗内时钟 B 在所有绝对年龄具有相同的无条件首达概率与存活电位边际。给定在窗口开始时的潜在选择概率 π，观察到电位后使用两分量的完整跨地标转移密度更新后验。完整路径的训练把脉冲时间和存活电位的联合观测计分。此次训练只把下一段中精确的事件时刻或存活到段末的概率计入损失，当段实测的存活电位仍然用于更新下一段预测。两种训练都遵守相同的因果顺序。','',
      '设两个分量对已观察历史的似然为 H_A、H_B，下一段精确首达或存活的密度/概率为 L_A、L_B。该段预测等于 [(1−π)H_A L_A + π H_B L_B] / [(1−π)H_A + π H_B]。这个正的线性分式在每个区间上单调，因此一条观测的最小 NLL 出现在区间端点之一。分别取每条观测两个端点的较小值再相加，得到整个训练目标在该区间的有效下界。程序按最小下界区间继续细分，同时更新可行上界。这个数值证书允许总目标非凸，按浮点运算给出训练损失误差界。','',
      f"训练仅用先前12只小鼠的4,281条20 ms轨迹，分成四个5 ms段。整路径拟合在平坦和原生几何中均选 π=0。改用条件时刻训练后，两种几何都选 π=1，原生训练时刻 NLL 从 {f['geometries']['native_prices']['endpoint_nll'][0]:.6f} 降到 {f['geometries']['native_prices']['timing_nll']:.6f}。相对全局最小值的损失上界分别为 {f['geometries']['flat']['absolute_global_gap']:.3g} 和 {f['geometries']['native_prices']['absolute_global_gap']:.3g} nat。逐一去掉每只训练供体的12次诊断重新拟合，两个几何均保持 π=1。两种训练选择了相反端点；这次数据没有要求非平凡混合权重。",'',
      '## 新供体的时间与路径评分','',
      f"从原920只供体的固定公开元数据中排除所有过往已登记的374只，在其余546只中按预定盐和供体 ID 排序取前16只，不换样。供体名单先于拟合冻结，两种几何的新权重先于原始波形获取冻结。已分析 {ds} 只，{n:,} 个起始窗口，20 ms 内共有 {sum(obs)} 次触界。官方原始 NWB 共 {sum(m['source'].get('bytes',0) for m in manifest.values()):,} 字节。区间用同一批整供体配对重抽 20,000 次。独立组仍来自同一 Allen 采集体系与物种；没有跨实验室外推。",'',
      '| 几何和训练目标 | 逐段时刻 NLL | 整路径 NLL | 末段时刻 NLL | 末段时间/电位联合 NLL | 所有在险段 Brier |',
      '|---|---:|---:|---:|---:|---:|']
    for g,gl in [('native_prices','原生'),('flat','平坦')]:
        for a,al in [('time_fitted','条件时刻'),('path_fitted','整路径')]:
            m=raw['methods'][g][a];z=m['means']
            lines.append('| '+gl+'，'+al+' | '+' | '.join(fmt(t) for t in (z['time'],z['path'],z['time15'],z['joint15'],m['brier_pooled_all_observed_intervals']))+' |')
    tail=load('tail-replay.json');prec=load('multiprecision.json')
    lines+=['','**整路径损失有明确的异常来源。** 原生模型中，单个供体的路径 NLL 差为 '+fmt(tail['largest_donor_effect']['mean'],2)+'。去掉这一供体后仍为 '+fmt(tail['equal_donor_mean_without_largest'],3)+'，逐供体中位差为 '+fmt(tail['median_donor_effect'],3)+'。其一个存活窗口在 10 至 15 ms 的实测电压只变化约 0.31 mV。该窗口起始时估计的正漂移使目标累计首达概率已接近极限，零漂移内时钟在这5毫秒只前进约 '+fmt(prec['B']['internal_elapsed']*1e8,3)+'×10⁻⁸ 个内时单位；所需的潜在电位变化相当于 '+fmt(abs(prec['B']['standardized_transition']),1)+' 个标准差。以105位十进制精度独立重算，这一段的 B 减 A 负对数密度差为 '+fmt(float(prec['mp_NLL_B_minus_A']),3)+' nat，与双精度结果绝对差 '+fmt(prec['absolute_scipy_gap_disagreement'],7)+' nat。增加测量归一或更换数值精度并不能消除这个生成律自身造成的路径问题。']
    lines+=['',f"同预算的原生减平坦条件时刻拟合，逐段时刻差 {gap(control['time'])}，整路径差 {gap(control['path'])}。原生时刻拟合相对预先指定的纯 B 对照，各评分逐位相同。由此只能归因于在这两种候选生成律中选择了 B；这项比较不估计一般神经元的隐轨道，也不能直接外推为深度网络训练优势。",'',
      '## 条件事件校准','',
      '| 从窗口起点经过的时间 | 在险窗口 | 实际首次触界 | 原生整路径拟合预计 | 原生时刻拟合预计 |',
      '|---|---:|---:|---:|---:|']
    for k in range(4):lines.append(f"| {5*k}–{5*(k+1)} ms | {new['by_interval'][str(k)]['at_risk']} | {obs[k]} | {prior['expected'][k]:.2f} | {new['expected'][k]:.2f} |")
    lines+=['',f"合并后三段，实测 {l['observed']} 次，原生整路径训练预计 {l['path_fit_expected']:.2f} 次，时刻训练预计 {l['timing_fit_expected']:.2f} 次。预测总数绝对误差的变化为 {l['pooled_absolute_count_error_change']:+.2f} 次，整只供体重抽的95%区间 [{l['pooled_absolute_count_error_change_95'][0]:+.2f}, {l['pooled_absolute_count_error_change_95'][1]:+.2f}]。时刻头预计与实际比为 {l['time_fit_over_observed']:.3f} [{l['time_fit_over_observed_95'][0]:.3f}, {l['time_fit_over_observed_95'][1]:.3f}]。逐供体比较后三段事件总数的绝对误差，{l['donors_with_improved_absolute_count_error']} 只减少，{l['donors_with_worse_absolute_count_error']} 只增加。第一段两分量的预测相同，后续差异来自依次加入的真实电位，绝对时刻边际并未改变。",'',
      '## 复现与证据','',
      'PROTOCOL.md、census.json 与 frozen-fit.json 记录方案、供体和权重。result.json 有每只动物的逐项结果和供体配对区间，late-calibration.json 汇总后三段，waveform-manifest.json 逐一记录官方文件号和 SHA。无损压缩的 paths.json.gz 包含实测电位、精确首次穿越时刻和质控字段，可以直接重算。训练诊断按各 π 给出的两种似然在 diagnostic-train-frontier.json 中，可复核目标之间的权衡。此诊断只使用训练数据。','',
      '父目录需要相邻已发表的 coherent-path、fractional-telemetry、theory 和 new-allen-panel。Python 依赖 NumPy、SciPy，重新抽取原始波形另需 h5py。','',
      '```bash','OPENBLAS_NUM_THREADS=1 python study.py fit','OPENBLAS_NUM_THREADS=1 python study.py score','OPENBLAS_NUM_THREADS=1 python checks.py training','OPENBLAS_NUM_THREADS=1 python checks.py calibration','```']
    (HERE/'README.zh.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':show()
