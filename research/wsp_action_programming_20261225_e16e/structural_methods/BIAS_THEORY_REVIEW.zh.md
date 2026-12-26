# Continuation bias 数学与源码只读审阅

## 结论与对象

对已经冻结的六个 base，源代码实现了声明的 real-affine 共同 continuation 偏置路径。未发现新的数学阻断点；本侧未重跑事件搜索。以下结论不把任意 BLAS/FMA 下的 F64 运算等同于实数仿射运算。

`bias_sweep.compile_events` 逐世界断言第 48 列特征等于 1。三个 continuation 动作因此具有共同斜率 −tau；它们内部的排序不变，固定终止动作 STOP/PUT/CALL 的排序也不变。每个状态只会从最优 continuation 转到最优终止动作。first-index ties 仍须单独评价：STOP 的 index 为 0，在平分时优先于 continuation；PUT/CALL 的 index 为 4/5，在平分时落后于 continuation。

将同一 law 下的转移随机性耦合，较大 tau 的策略与较小 tau 的策略走相同 continuation 前缀，随后相同时间或更早终止。包含最终终止调用在内的路径调用数逐路径不增，故期望 calls 不增；非负费用下费用也不增。均值与 CVaR 没有对应单调结论。该推导适用于任一固定 law，前提是策略的状态语义、打分与转移 law 在比较中不变。

## norm 区间与实际实现

令 b 为三个 bias 之和、c=||D||²，改变向量的平方范数是

\[
c-2b\tau+3\tau^2.
\]

若 c≤R²，非负可行区间的上端为

\[
\tau_*=(b+\sqrt{b^2+3(R^2-c)})/3.
\]

源码使用根号的 80-bit dyadic 下界，随后乘以 1−2^-40，并将负的计算上端截到零。因零点可行且二次函数凸，得到的 [0,tau_cap] 完整位于 norm 球内；在边界且 bias_sum≤0 的情形，只有 tau=0 可行也允许发生。`norm_limit` 对最终上端再次作精确二次式检查，安装后另对 F64 参数作精确范数检查。

独立结果验算检查了下包络的两侧平方不等式、保守 cap 与源码公式的精确一致性，以及六个实际 tau 和最终参数。这确认的是**声明的保守内侧区间**；不应把它写成覆盖无理数真实上端的全部 norm-admissible tau。

## 事件、可达性与选择范围

`compile_events` 用冻结 D 与 F64 特征字的精确 dyadic 内积构造截距，使用标准化位置 u∈[0,1] 与共同 continuation 斜率 −tau_cap，最终 tau=tau_cap*u。固定动作的 collapse 保留最高截距及最小 index，等斜率 continuation collapse 同样保留实际赢家；不会漏掉其余状态的有效切换。

`sweep` 批处理同一位置的状态变化，分别评价 exact point 和右侧开区间；若 changed set 与旧的正概率 reachable set 无交集，新路径不可能先到达一个变化状态，因为它之前的前缀未变化。当前 bias 结构还给出更强的前缀停止性质。代码对每次事件更新的 pooled calls 作精确不增断言。

内部 event points 只进入 theoretical-best 审核，不进入可安装候选；可安装候选是 open-cell 中点及端点。四预算条件在这一固定代表点集合上筛选，然后按 J 最大、位置较小打破平局。其范围不是全部159维参数空间，也不是包含所有孤立内部 tie 点的无限 tau 集合。tau_cap=0 时是恒定路径，保留既有 base 与重复 label 合法。

## F64 与失败续跑

三个 bias 分别向 F64 写入时可能有不同的舍入误差，因此影子共同斜率证明不会自动升级为所有 tau 的实际 F64 单调性。正确做法是保留实际 mismatch 与原 forward/full-PMF 验收；本次六个已选候选确实全部为 0/80425 mismatch，并通过两套 law 的预算。

原 `evaluation.py` 缺少 NumPy import 会在第一次需要 np 的调用之前失败。明确的新 validation-only 目录加入 import、保留原搜索/family/失败 pins，只复制未改的12参数文件做评价；本侧没有调用 producer.execute、重新搜索或重新拟合。其输出 Evidence.save 已保留相对于输出根目录的路径，没有复现 regret 的 basename 索引缺陷。
