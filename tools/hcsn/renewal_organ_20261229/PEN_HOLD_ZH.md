# 直接赋权的笔迹分化在第二个分区上复核

[预登记](PEN_HOLD_PLAN_ZH.md)在 b54f513f6df7f7d2fdd854864742f70dc27e37f5，八份[预测摘要](results/pen_freeze.json)在 f803a0a495aff6cde0f34a82e8a09b88bdfe5d53，随后才运行[标签计分](pen_assess.py)。本批取原始 train 分区全部 7,494 条，只评估手写权重。不同输入的坐标字节共 7,494 种，与[前一批](HISTORY_PEN_ZH.md)的 3,498 条逐字节重复为零，故剔除重复后结果完全相同。没有核验书写者身份，不把分区独立性推广到身份或数据源。

|读出|全对|准确率|十类宏召回|
|---|---:|---:|---:|
|joint|5886|78.54%|78.26%|
|joint_silent|5887|78.56%|78.27%|
|phase|4577|61.08%|60.84%|
|position|5540|73.93%|73.56%|
|silent|4586|61.20%|60.96%|
|stroke|5787|77.22%|76.91%|
|tilt_joint|5940|79.26%|79.00%|
|tilt_stroke|5844|77.98%|77.68%|

[完整评分](results/pen_assess.json)含逐类和成对计数。带相位的固定 3 比 1 融合比原几何增加 356 个正确、损失 257 个，净增 99，宏召回增加 1.351 个百分点。预登记的**两项增益通过，严格保持失败**。关反馈融合比开反馈多对 1 个，单独相位多对 9 个，反馈增益不成立。即使关反馈，单通道动力学仍在递推。手工剪切的几何提升 57 个，融合提升 54 个，宏召回均有提高。剪切融合仍改坏 194 个原正确。下一步验收需使用保留约束，单次总分最高不足以替换父版本。

## 消息与分类间隔

[无标签前向](pen_forward.py)对查询和模板都使用 [HIA 原生程序](phase24.hepta)。第一批四类部件和两项关反馈共六份预测逐字节复现先前 NumPy 结果。第二批原坐标经过同一整数缩放。只引入事前规定的模板倾斜幅度。原坐标是题目输入，原数据集学习出的模型或标准化统计均未进入这个程序。

每时刻每通道双分量消息误差以 e=10437/2²⁴ 为界，模板与问题都取同一个 Q24 驱动输入约定。固定原先整数模板估得的八个标准化尺度 s(t)。384 维标准化轨迹均方根距离的偏差由三角不等式至多为

$$
2e\sqrt{\frac{1}{16}\sum_{t=1}^8 s(t)^{-2}}.
$$

所以对每个模板，距离平方可用原距离开方后的上下界再平方，负下界先截到零。融合时保持几何不动。若原选类的最小上界低于所有其他类的最小下界，则该分类对指定误差预算分离。第二批相位读出有 7,220 个，固定融合有 7,442 个满足。这里使用双精度间隔并留出 10⁻¹⁰ 的数值松弛，未做整条浮点读出链的机器级区间证明。其余样本间隔未确认，不能断言发生翻转。间隔分离也不代表分类正确。

## 复算

SOURCE 是 [上游固定文件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd31fb9d98cefd22d77af819d6af3b0e22f7334a/qualification/hcsn_reset_identification_20261204/reports/fullphase_replay_20261204/fullphase_65003_benchmark.py)。[静态提取器](pen_input.py)只读字面量，不执行该文件。ELF 按[原生构建说明](PHASE24_NATIVE_ZH.md)生成。计分器检查固定的原始收据字节，包含原计时。重放时独立比较所有确定性字段后，使用原收据和本机的新预测即可核验，无须伪造时间。

```bash
python3 -I -B pen_forward.py "$SOURCE" "$ELF" "$NEW"
python3 -I -B - "$NEW" <<'PY'
from pathlib import Path
import sys,json
d=Path(sys.argv[1])
a=json.loads((d/'receipt.json').read_bytes())
b=json.loads(Path('results/pen_freeze.json').read_bytes())
for i in (a,b):
    del i['seconds']
if a!=b:raise ValueError('prediction mismatch')
(d/'receipt.json').rename(d/'replay.json')
(d/'receipt.json').write_bytes(Path('results/pen_freeze.json').read_bytes())
PY
python3 -I -B pen_assess.py "$SOURCE" "$NEW"
```
