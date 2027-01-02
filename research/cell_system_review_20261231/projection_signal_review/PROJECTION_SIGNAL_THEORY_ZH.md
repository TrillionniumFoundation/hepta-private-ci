# Temporal Cell 分裂：状态投影、信号聚合与原 owner 边界

## 已得到的结论

TemporalTraceV2 可以在**相同模型、相同时间常数、相同实际时钟增量、相同输入坐标和完整 Q61 状态**下进行精确坐标分裂；每个子细胞继续一步，再按原坐标重组，数值上与未分裂父细胞一致。

这个结论不自动延伸为信号聚合、资源成本、NDU、任务收益或 RSI 等价。当前信号的平均误差和活动比例已经取整。直接平均子细胞均值会丢失信息；按正确维数加权仍可能分别损失一个 Q24 LSB 或一个 ppm。原信号保留完整 activation，因此活动计数本身可以重新计算；对一般非零 prediction，原 signal 未包含 prediction，预测误差不能仅靠子 signal 普遍恢复。应复用原 receipt 中的 representation 和原 typed checkpoint，不另设写入权威。

本报告没有发现或声称主干正在执行错误的均值聚合。下面的反例限定了一种拟采用的分裂组合规则，供 Stage11 后续 cohort 聚合实现验收。

## 固定源码与实际执行

核对对象固定于 [7600a0b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5)：

| 原文件 | Git blob | 相关合同 |
| --- | --- | --- |
| [temporal_trace_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-neuron/src/temporal_trace_v2.rs) | 37b9c009748f3d0d766120fdf8cbd754dc4acde5 | 逐坐标 Q61 更新；Q24 readout；误差和活动比例 |
| [cell_kernel.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-neuron/src/cell_kernel.rs) | 5d239066eeda1727b42aad6e16896346dd39e1e0 | CellKernelSignalV1 的四项原字段 |
| [temporal_trace_v2_codec.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-neuron/src/temporal_trace_v2_codec.rs) | fad9c8ee12811a0ec3578ebfa8d31c2da39e8d3c | 原 Q61 坐标复制、时间及序号保留、lineage 重绑定 |
| [cell_split_typed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/codex-rs/hepta-neuron/src/cell_split_typed.rs) | 3a78be1eec9406d2fb6735a69557fc262c68e5b9 | 原模型身份、至少两非空子集、完整不重叠覆盖 |

[参考源码](verify_projection_signals.cjs)与[协议](PROTOCOL.json)先冻结为 Git blob，逐字读回后，于 **2026-12-31 22:37:15 UTC** 开始唯一一次参考执行。实际执行器为 functions.exec V8，整数运算使用 BigInt。结果为 **5 组见证、14/14 检查通过**，完整返回见 [RESULT.json](RESULT.json)。

源码 blob 为 f2bd2fd831837cd9f9290d03f2189f3deb837753；协议 blob 为 b6a967bab0a44cf560dd9322fca346abbf4815e0；结果 blob 为 67fcadc7ec0f9797ac8bf3162a250aaa20a9c4c8。此次 Rust、HIA、provider 调用、live owner 写入均为 0，没有性能计时。有限见证与下面的代数证明分别说明，不把参考执行当作 native 资格。

## 一、坐标投影与一步更新交换

令 F=2^37，H=8·2^24。内部状态 X 和内部 drive D=F·u 都满足绝对值不超过 2^64；公开输入 u 的绝对值不超过 H。原 TemporalV2 的时间常数满足 1≤τ≤86,400,000,000 微秒；合法相邻 frontier 给出整数 Δt≥1。

逐坐标更新可写为：

\[
G_{\tau,\Delta t}(X,u)
 = \operatorname{trunc}_0
 \left(\frac{\tau X+\Delta t\,F u}{\tau+\Delta t}\right).
\]

这里 trunc₀ 是向零取整。原实现避免直接计算可能溢出 i128 的 Δt·Fu，而用 τ(X−Fu) 的商、余数及符号修正获得同一整数。τ(X−Fu) 的绝对值小于 2^102；分母小于 2^65，均在原实现的有符号整数范围内。数学参考使用无溢出的 BigInt 校对这些见证，未对全部 i128 lowering 作证明或测试。

设 P_j 按原始顺序选取坐标集合 I_j。该更新不访问其他坐标，因此每一合法坐标都满足：

\[
P_j G_{\tau,\Delta t}(X,u)
  =G_{\tau,\Delta t}(P_jX,P_ju).
\]

若各 I_j 非空、两两不交且覆盖所有坐标，按原索引放回后得到整个父向量。对子细胞每一后续步骤归纳，可在整个合法输入前缀上保持数值等价。归纳条件包括每一步相同的实际 Δt、对应 drive 和保留的 τ；不能由相同最终时间或相同净事件数替代。

此处等价的是数值状态及逐坐标 Q24 activation 投影。新 child 的 cell id、generation、runtime identity、lineage 和 checkpoint digest 理应重新绑定，不应伪造成父 checkpoint 身份。原 codec 保留 Q61、序号和时钟而重算身份，符合这个区别。

### Q24 round-trip 不是合法状态迁移

取合法低位状态 X=[2,−2,8,−8]，u=[1,−1,3,−3]，τ=86,400,000,000，Δt=1。一次更新得到 [3,−3,12,−12]。先读出 Q24 再乘 F，会把旧 X 全部变为 0，随后更新只得到 [1,−1,4,−4]。

本组低位状态在原验证的有界整数域内；证明和见证不声称它们已由真实 owner 历史生成。它说明任何欲对全部合法 checkpoint 实现分裂的 codec 都必须保留 Q61，不能以公开 Q24 readout 代替原状态。协议以有序分区 [[2,0],[3,1]] 同时核对实际坐标顺序。

## 二、平均误差的正确聚合和精度界

令 x_i 为父 Q24 activation，p_i 为同一次原 representation 的 prediction。原误差为：

\[
E=\sum_{i=1}^{N}|x_i-p_i|,\qquad
e=\left\lfloor E/N\right\rfloor.
\]

对子集 I_j 定义 n_j=|I_j|，E_j=Σ_{i∈I_j}|x_i−p_i|，e_j=⌊E_j/n_j⌋。精确聚合需要先加未取整的 E_j 和 n_j，再除一次：

\[
e=\left\lfloor\frac{\sum_j E_j}{\sum_j n_j}\right\rfloor .
\]

直接平均 e_j 会错误地令每个细胞的权重相同。合法宽度 N=256、分区 1+255、x=[H,0,…,0]、p=0 时，真实 e=524,288，未按宽度加权的子均值为 67,108,864，相差 128 倍。这里是一个精确构造反例，不是测得的模型任务退化。

即便按 n_j 加权，仍不能普遍精确：

\[
\widetilde e=\left\lfloor\frac{\sum_j n_je_j}{N}\right\rfloor.
\]

写 E_j=n_je_j+r_j，其中 0≤r_j≤n_j−1，则 0≤Σr_j≤N−m<N。因此：

\[
0\le e-\widetilde e\le1.
\]

这是 **一个 Q24 LSB** 的界，不是无界误差。该界可达：x=[1,0,3,0]、p=0，均分为两组后 e_j=0、1；真实父误差为 1，而正确维数加权的已取整均值仍为 0。若下游阈值恰位于这个整数边界，动作可能变化；本次未测量任何真实 NDU 或任务策略变化。

所有原合法输入满足 |x_i−p_i|≤2H、N≤256，所以 E≤2^36，可直接用已验证的非负 i64 范围保存精确误差和；实现仍应使用 checked 计算和明确宽度上限。

## 三、活动比例可以由完整 activation 精确重算

令 A_j 为子细胞正 activation 的个数，M=1,000,000。父比例是：

\[
a=\left\lfloor M\frac{\sum_jA_j}{N}\right\rfloor.
\]

对子比例 a_j=⌊MA_j/n_j⌋ 再按宽度取整加权，最多向下偏 1 ppm，证明与上一节余数分解相同。反例 x=[1,0,0,1,1,0]，两组三维：a_1=333,333，a_2=666,666，加权得 499,999，真实父比例为 500,000。

**这里没有信息论上的不可识别性**：CellKernelSignalV1 已含每个坐标的 activation_q24。在验证完整分区、顺序和同一事件后，重新数正数即可精确恢复活动比例；也可从原 checkpoint 的 readout 重算。不能把平均方式的错误说成完整 signal 已丢失所有相关信息。

## 四、一般 prediction error 不能只从 child signal 恢复

强反例使用相同 activation x=[0,0,0,0]，均分成两个二维子集：

- 世界 A：prediction=[0,0,−2,0]；
- 世界 B：prediction=[−1,0,−3,0]。

两世界每个 child 的 **全部四项** CellKernelSignalV1 完全相同：activation 都是 [0,0]，活动比例都是 0，误差依次为 0 和 1，projection_count 都为 0。父误差却分别为 0 和 1。

若存在只以这些 child signals、相同分区与宽度为输入的普遍确定性恢复函数，它必须在相同输入上同时输出 0 和 1，矛盾。因此必须读取原 prediction 或与其绑定的未取整误差和。单独增加 digest 可以标识输入，但不能从摘要重建 prediction 的数值。

原 TemporalV2 允许这些非零 prediction。当前 scalar SequenceReader 的固定零 prediction 是更窄特例：此时 E=Σ|x_i|，已有 activation 足以恢复。因此不能把该反例错误套用为零预测 Reader 必然无法恢复。

## 五、采用原 journal 的最小实现方向

[原 CellOwnerJournalV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ea58d13037de322383c1380ee290b516aa3ade/codex-rs/hepta-neuron/src/cell_journal.rs) 及原 population 提供进一步实现入口；具体 receipt、representation 与 witnessed history 的字段和路径见独立接口审查。当前已确认原 receipt 持有完整 representation，原 witnessed history 可返回 receipt 与 typed checkpoint。后续聚合应由原 owner 只读地产生材料，避免接受调用方声称可信的误差统计。

需要逐项验收的条件为：

1. 原 split operation、source anchor、genesis、global model head 和每个 child 的确切有序坐标相符；完整 cohort 没有遗漏、重复、重叠或额外 child。
2. 每条 receipt 的原 input、runtime、checkpoint、sequence、generation 和 witness 与该 child 一致。共同 logical round 的身份由原执行合同建立，不能只用“同一整数 sequence”猜测跨 owner 同步。
3. activation 来自与该 receipt 配对的 typed checkpoint；prediction 来自该 receipt 的原 representation。若比较未分裂的父步骤，还必须证明全体 child drive/prediction 是同一全局输入的坐标投影。
4. 同一原截止和预算继续沿用；分裂、重试、重基均不恢复额度。历史 witnessed 读回只证明历史事件，不能签发实际当前使用权限。
5. 输出精确计数、误差和及一次取整后的父 readout；保留来源与聚合身份。标量汇总不依赖坐标顺序，但完整 activation 向量重建依赖原 mapping；两种 API 应明确区分。

这些是待实现合同，尚无新的 Rust aggregator 或 HIA aggregator 通过声明。Stage11 的 typed split Reader 首先验证状态投影与真实执行接线；本报告不把它提前提升为组织级等价或全局 NDU 证明。

## 六、验证边界和下一项验收

本轮关闭的是“投影何时精确、哪种聚合会失败、丢失了什么信息”的理论问题，并给出保存的可重复有限整数见证。下一项工程门是在原 journal/cohort 上实现只读材料、拒绝不完整或混合来源，并在实际 Linux 全工作区对原所有者和调用端运行测试。

必须覆盖正确次序和交换次序的坐标、非等宽 child、非零 prediction、取整余数、真实 checkpoint 的低位保留、冷重开、重复/缺失 child、旧 epoch、同 scope 但不同 genesis、以及被拒绝时原 journal/metrics/witness 不写入。真实异步跨 owner 一致性与一次性当前使用不能由本报告的数值恒等式替代。
