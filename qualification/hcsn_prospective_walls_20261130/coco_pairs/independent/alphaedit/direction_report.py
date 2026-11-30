"""Tabulate the frozen positive-direction native readout tests."""
from pathlib import Path
import json
import numpy as np
d=Path(__file__).resolve().parent
results=json.loads((d/'direction.json').read_text())['rows']
table=['# 只保护部署向量方向时，32 个独立旧键还允许哪些编辑','',
       '固定图像塔偏置和全部特征，保留 32 个训练锚点的归一化输出，允许正的长度变化。设 K 是 32 个线性独立图片键的列矩阵，Y 是对应旧原始读出。所有保持原方向的改动均可写为 ΔW = Y diag(c) K⁻¹，且每个 1+cⱼ>0。于是满秩的 32 个键仍允许 32 个径向自由度。对单个真实新键，要求精确写入某条真实说明得到另一组 32 维线性方程，仅当解的锚点尺度均为正才有效。实验把尺度下界固定为 0.01，并在原图的 FP32 权重上执行。','',
       '|写入范围|方法|精确写入总数|32 锚点原方向全部合格的试验|目标 R@1 %|未写同图说明 I→T / T→I R@5 %|248 张未改图换首选 %|',
       '|---|---|---:|---:|---:|---:|---:|']
for name in ('one_unconstrained','one_positive','eight_positive'):
    rows=[r for s in results.values() for r in s['rows'] if r['mode']==name]
    exact=sum(r['exact_writes']['writes'] for r in rows);okay=sum(r['all_anchor_dirs_preserved'] for r in rows)
    den=sum(len(r['indices']) for r in rows)
    mean=lambda f:100.*np.mean([f(r) for r in rows])
    vals=['单图独立' if name.startswith('one') else '8 图联合','自由符号诊断' if name=='one_unconstrained' else '保持正尺度',
          f'{exact}/{den}',f'{okay}/{len(rows)}',f"{mean(lambda r:r['target_recall'][0]):.2f}",
          f"{mean(lambda r:r['other_captions_i2t'][1]):.2f} / {mean(lambda r:r['other_captions_t2i'][1]):.2f}",
          f"{mean(lambda r:r['unedited_changed_top1']/248):.2f}"]
    table.append('|'+'|'.join(vals)+'|')
table.extend(['','锚点合格要求最大归一化向量 L2 误差 ≤10⁻⁴。自由符号组故意允许负尺度；负号会令方向反转，所以即便写入精确也不能记为有效保护。固定的单图组逐一从原模型重启，其余 248 张指原八张面板以外的图片。按尺度 ≥0.01 的可行集合检验不足以排除尺度落在 (0,0.01) 的其他可行目标，但若原始满秩单目标系统的唯一精确解明确包含负尺度，则其严格正向解不存在。','',
              '|实际保护的方向数|种子 17 剩余自由度|种子 41 剩余自由度|种子 73 剩余自由度|','|---:|---:|---:|---:|','|32|32|32|32|'])
for n in ('1','2','8','2016'):
    dims=[results[str(s)]['direction_constraints'][n] for s in (17,41,73)]
    table.append(f"|{32+int(n)}|"+'|'.join(str(a['null_1e10']) for a in dims)+'|')
same=all(a['null_1e7']==a['null_1e10'] for s in results.values() for a in s['direction_constraints'].values())
table.append('')
table.append('对附加旧图 k，设原归一化输出是 n，则每条方向约束为 (I−nnᵀ)Y diag(K⁻¹k)c=0。将确切存储的 FP32 键、权重和偏置解释为 float64 系数后求秩；部署的 FP32 偏差另计。两档相对奇异值容差 10⁻¹⁰ 和 10⁻⁷ 得到'+('完全相同' if same else '不同')+'的自由度。原始输出相等、归一化方向相等、检索顺序相等具有不同约束，跨任务或其他架构的自由度需重新测量。逐个目标与每个权重见 direction.json 和 direction-heads.npz。')
(d/'DIRECTION.zh.md').write_text('\n'.join(table)+'\n')
