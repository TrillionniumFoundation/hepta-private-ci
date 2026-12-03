# 并发 Cell 的局部改进为何需要联合采用规则

## 一个在 Q24 格点内成立的两 Cell 反例

令两个 Cell 的参数为 u、v，组合输出为 uv，目标为 2，端到端损失为

\[
L(u,v)=(uv-2)^2.
\]

从 u=v=1 开始，损失为 1。Cell 1 冻结 v=1 后直接求出精确最优 u'=2；Cell 2 冻结 u=1 后也求出精确最优 v'=2。各自的候选验证损失均为 0。但并发采用两个候选得到 u=v=2，输出为 4，损失变成 4。下一轮相同规则把两者都改回 1，从此在损失 1 和 4 之间循环。

两个更新改的是不同参数，单独优化的问题都是一维严格凸二次式，求解完全精确且不需要 BP。因此「各 Cell 使用直接编辑」「本地训练目标下降」「参数写集合不相交」三项一起，也不能推出组合任务的损失下降。用 BP 精确求同一局部最优同样遇到这个问题；关键是耦合和采用时读到的版本。

固定一半步长也没有普遍保证。从 u=v=1/2 开始，各自完整最优是 4；取一半新旧参数后得到 u=v=9/4，损失由 49/16 增至 2401/256。以上反例的输入、参数和输出均为 Q24 可精确表示的 dyadic 数，绝对值不超过 8，不依赖浮点误差或越界。脚本用 Fraction 精确核对该事实；没有执行 native Cell evaluator。

## 可以证明安全并发的条件

若共享表示 φ、输入、标签语义和代次固定，总目标明确分离为

\[
F(W_1,\ldots,W_m)=\sum_j F_j(W_j),
\]

而每个更新只改变自己的 W_j 并使自己的 F_j 不增，则把这些更新一起采用有

\[
F(W'_1,\ldots,W'_m)-F(W_1,\ldots,W_m)
=\sum_j [F_j(W'_j)-F_j(W_j)]\le0.
\]

这一结论允许同一个 encoder 的不可变输出被多个 readout 复用。它只针对声明的可分离训练目标；共同的端到端任务、共享预算、路由、上游可变表示或后续非线性组合，都可能使这个分离前提失效。

对有依赖的编辑，可并行产生候选，然后由实际采用 owner 验证每个候选的完整读依赖版本。例中先采用 u'=2，旧 v' 候选读过的 u=1 已经过期，应拒绝原候选或重新验证。用新 u 重算得到 v'=1，组合损失为 0。仅检查候选自己的父参数版本无法发现这个冲突：v 的旧版本没有变，u 已变。

读集合检查与候选发布必须是同一个原子条件提交，或受同一个串行化 owner/锁/事务保护。若两个 owner 都先检查旧版本通过，再分别写出参数，即使都保存了完整读集合，也仍然允许上面的坏组合。跨机器时还必须明确谁拥有这项提交权和怎样处理未决提交，不能把本地 compare-and-swap 扩大成全局原子性。

需要跟踪的读依赖包括实际 upstream artifact、feature ABI、encoder generation、路由/图版本、输入和目标语义，以及候选验证所依据的保留条件。跨 Cell 的并行训练和持久采用是不同阶段。脚本只顺序演示 stale refusal，未执行并发事务，也尚未成为 Hepta 或 Chain 的新增生产 owner。

## 当前仓库边界

固定 [e82bf2fd 的 CellCircuitRoutePlanV1](source_snapshots/e82_cell_circuit_plan.rs.txt) 已把 route policy 与 action-head binding 固定，并把 source observation 指向确切 checkpoint；这是可以继续利用的约束。该路径是冻结 Observe→Decide 的执行，不是本文两个自治 Cell 同时重写耦合权重的生产实现。

同一树的 [CellEdgeSelectionRunV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/490a882379046996601a99d3c3b807f75becd921/codex-rs/hepta-neuron/src/cell_edge_selection_types.rs) 保存 Direct/Relu 两个固定候选的尝试、成本和训练目标选择，且声明描述性对象不认证来源或授权采用。本文没有发现或声称该入口已允许上述不安全并发；反例排除的是未来设计中从局部编辑直接推到「并发越多，整体必然更强」的推断。

## 复核

运行 `python circuit_concurrency_counterexample.py`。原始有限控制结果为 `CIRCUIT_CONCURRENCY_RESULT.json`。没有网络、模型训练、native build、自动任务或奖励提交。
