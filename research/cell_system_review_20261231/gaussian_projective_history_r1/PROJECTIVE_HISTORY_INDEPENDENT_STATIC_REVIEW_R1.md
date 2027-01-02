# Gaussian projective-history R1 独立静审

范围：完整读取 GAUSSIAN_PROJECTIVE_HISTORY_R1_ZH.md（9004 B，SHA256 4de3f68f86302f9c0fff29f21e0de8e30a8c100aa52c973e175fe7b0ea7a43b7）与 prove_gaussian_projective_history_r1.py（8546 B，SHA256 3ebff3a492220d0914336973b598b0bf42f50a718550be1fa27e8763c69d9567）。本审阅未导入或运行控制、模型、HIA、native、轨迹或 owner。

## 结论

在文稿列出的正常数 RNE helpers 正确、真实 seed lineage、固定 ordered nodes/dynamics、实际每节点两符号共享 ratio 及逐前缀预算前提下，未发现数学必改项。此结论不证明 helpers、编译器、历史真实性或生产多次迁移资格。

1. 精确参照使用 a_ij=RN(wp_i*wh_j) 的实际产品字。seed 的共同 pairwise 分母在 projective metric 中消去，逐质量除法一次；后续乘 1/2 在当前正常数域精确，所以 B(0)=1。若参照改成未舍入产品，至少另计产品舍入，不能直接沿用 B(0)=1；文稿已明确此边界。
2. 首观察无 transition，增加 emission 与最终除法两次；后续每条 transition 输出虽有两乘一加，但每条正项路径只有一乘一加，误差增加2，再加 emission/除法共4。B(t)=4t−1（t≥1）正确。
3. 同静态节点两 hidden signs 共用 RN(b_i/a_i)，则 ratio 生成、乘、最终除法各一次，编辑增加3。精确 ratio 与原 block-diagonal T 及 emission 对易；多次中间 prior 比相消。actual/fresh 三角界 2B+3E 正确，无逐bit等价结论。
4. 正算子的非扩张性仅要求输出正，不要求矩阵不可约或严格收缩。本文正确保留了这个限制。
5. 归一化后比率范围≤R给出的两端点 TV 式正确：最大值在 a=R^(-1/2)，等于 (sqrt(R)−1)/(sqrt(R)+1)，从而≤log(R)/4≤(R−1)/4。raw 坐标额外乘 K=A+/A−；raw L1≤2 A+ TV+(A+−A−) 也成立。
6. exact 保存字 T 与逐节点 T/S_h 是不同参照。逐步额外比率范围 (1+delta)/(1−delta)，最多63次，不能重复加到同 T 的 actual/fresh 比较；文稿区分正确。
7. 所有合法 (t,E) 数可独立手算：t=5k+r，r=0..4，各块可取 E 数为3k+(3,4,4,5,5)，13块总 Σ_(k=0)^12(15k+21)=1443。最大 B+3E=375、2B+3E=630、floor指数956、one-edit比较513，与源码一致。
8. 质量下界2^(-(52+11t+5E))与原codec2^(-(64+14t))比较，得到每前缀5E≤12+3t。t=64上限40不能允许提前将40次用于seed；名义identity prior但实际再归一化仍须计E。文稿正确不把该理论上限作为生产许可。
9. 全部合法前缀最坏指数956，额外13位后969<1022。产品、ratio、tau、transition/emission与metadata numerator的正常数边界有余量；仍以原R0 c<1、sum guard及固定ratio范围证明为前提。

## 一个执行尾段建议

读取的控制版本在目录fsync后检查 wall<10，再 print(...,flush=True)，随后 signal.alarm(0)。建议在 print 后、撤 alarm 前再作一次显式 wall<10 复核，消除撤 timer 前最后输出阶段的合同空隙。原 alarm 保持 unblocked/default 已正确设置；此建议不改变数学控制、样本、CPU或内存预算。外层终态、完整结果与失败事实仍需联合验收。

## 保留的边界

本审查是源码/代数审阅，运行次数0。R1常数控制尚未由本审阅执行；既有R0及正在编写的one-edit prototype保持原身份。没有完整前缀来源的任意codec帧不能借此获得全历史界；所有编辑计数、owner generation/事件revision/当前性依旧由原owner另验。

## 最终一行修订回读

再次完整读取最终控制，8587 B / SHA256 ab3a2b4f28d364cb76dbbf14194d85376280f11f83e05068412f058d23bbc8bf。相对上述已审版本逐字只增加 print(flush=True)之后、signal.alarm(0)之前的 assert time.monotonic() - START < 10；无其他差异。该尾段建议已在最终源闭合。没有运行控制；数学审阅结论不变。
