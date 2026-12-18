# 原生 Cell 接入的数据依赖与联合采用：两个有限推导

对象：`hepta-private-ci` 固定提交 `e76b324a27d8fdb4a3aeddbf2794123c860c48d5`。
本文基于已阅读的函数体推导，不是新的运行实验，也不是对所有产品入口的完整程序证明。
源码及查询范围见 [接入审计](NATIVE_INTEGRATION_SLICE.md)。

## 1. 现有 canonical 路径中的条件非依赖性

`AgentdIntelligenceOwnerInputsV1` 分别保存神经请求与 `intuition_request`。
`collect_neural_signal` 调用 `sparse_tick`，只向 canonical 回执返回 checkpoint 摘要。
`decide_intuition` 取出原先保存的请求 `r`，调用纯决策函数
`decide_calibrated_v2(r)`，再从返回值提取候选和概率。
`start_canonical_intelligence` 还在运行前克隆同一请求，以供后面的产品 owner 认证。
这些是该固定源码的具体事实，不是关于所有 agent 的一般结论。[S1][S2]

**命题。** 考虑这条具体路径上的两个执行。假设它们都合法到达并成功完成
`decide_intuition`，输入给 `decide_calibrated_v2` 的完整请求逐字段相同，
所调用实现及其确定性数值语义相同。则两次执行的候选选择、abstain/slow-path
分类及相应 propensity 相同，即使之前的神经 checkpoint 摘要不同。

**推导。** 在此函数体中，候选与概率都由同一个函数作用于同一个请求产生。
神经 checkpoint、神经输出向量、MEM/PRED 状态和前一阶段 digest 均未作为该
函数的额外实参，也没有在此处改写该请求。对相同输入的确定性计算返回相同值；
随后的 disposition 分支和概率提取也相同。回执摘要可以因上游身份而不同，
这不改变刚得到的选择值。命题得证。

限制有三项：

1. 先前神经阶段可能因预算、输入绑定或其他检查失败，从而改变是否能到达策略阶段。
   命题只比较两个都成功到达的执行，不声称整个系统对神经输入完全不敏感。
2. 若受信 provider 在运行前已经根据其他计算构造不同策略请求，结论的“相同请求”
   前提不成立。这里指出的是本轮新产生的 Cell 输出尚未在这条端口实现中传递，
   不是否定所有可能的外部 provider。
3. 此命题不表示 `sparse_tick` 的数值无用，也不否定摘要的审计作用。
   它只排除“阶段摘要相连已经证明 MEM/PRED 表征影响 CTRL”这一推论。

### 对接入实现的要求

需要保存已提交的 MEM/PRED 输出及其 source/state frontier，并用它们构造本轮
CTRL 评分材料。canonical 决策与产品 intuition owner 必须认证同一份材料；
不能仍将运行前克隆的旧请求交给认证层，又在另一侧换成新分数。
现有 `authenticate_canonical_intuition` 对 disposition/propensity 的一致性检查
应继续保留。[S2][S3]

完成后的验证应做一次有意义的干预：对固定任务、候选和 CTRL 参数，选择两个
预先构造、数值不同的合法 MEM/PRED 输出，证明 CTRL 的实际评分输入按约定改变，
且输入、决策、结果回执均绑定同一回路版本。**不要求每个输入变化都改变动作**：
同一决策区域内动作保持不变是正常行为。若需要验证动作变化，应事先构造确实
跨过控制器边界的数值情形。以上是未来接入验收条件，本次未执行该干预。

## 2. 各组件单独通过，并不推出组合通过

以下是一个刻意简化的反例，不是 Hepta 的实测数据。
固定一个任务，其正确动作是 1。MEM 和 PRED 分别输出标量 `m`、`p`，其局部
监督目标分别为 1 和 -1；冻结的 CTRL 规则为：当 `m+p>0.5` 时选动作 1，
否则选动作 0。

| 组合 | m | p | 两个局部平方误差之和 | CTRL 动作 |
|---|---:|---:|---:|---:|
| 旧 MEM + 旧 PRED | 2 | 0 | 2 | 1，正确 |
| 新 MEM + 旧 PRED | 1 | 0 | 1 | 1，正确 |
| 旧 MEM + 新 PRED | 2 | -1 | 1 | 1，正确 |
| 新 MEM + 新 PRED | 1 | -1 | 0 | 0，错误 |

两个新组件各自精确达到局部监督目标；每个与旧伙伴配对时也保留正确动作。
但将两个分别通过的组件合在一起，会越过冻结 CTRL 的阈值，得到错误动作。
因此，即使已有单组件局部 loss 和单组件行动回归，仍不能省略完整候选组合的评价。
它不是在说组件改善必然有害，而是说明组合收益需要额外证据。

### 可证明的保守充分条件及其局限

若某二动作 CTRL 的 gap 为 `g(m,p)`，旧值为非零 `g0`，并且在整个更新区间内
具有已知常数 `Lm,Lp`，满足

\[
|g(m+\Delta m,p+\Delta p)-g(m,p)|
\leq L_m\|\Delta m\|+L_p\|\Delta p\|<|g_0|,
\]

则新 gap 与旧 gap 同号。这由三角不等式直接得到。
若 `g0>0`，新 gap 大于 `g0-|\Delta g|>0`；负号情形同理。
条件要求整个更新区间内成立的界，而不是只在旧点计算一次 Jacobian 后当作全局保证。

这个条件只能证明被保护的非零 margin 不翻转，既不会修好原错误，也不证明净收益提高。
旧 gap 为零时还需单独定义 tie 行为；多动作决策需保护相关 pairwise gap；
带状态或多步任务还需处理后继状态分布。它适合用作候选生成中的保守约束，
不能代替完整回路的独立未来任务评价与总成本核算。

## 3. 工程闭合和科学闭合各自是什么

真实数据依赖闭合，意味着 Cell 输出实际进入控制器，而且被相同版本的执行、
认证和结果记录消费。完整采用闭合，意味着已评价的是在线消费的同一个候选组合，
中断后能恢复其确切身份。二者仍不推出任务收益闭合。

任务收益闭合需要同信息、同完整预算下对未来任务的比较；递归改进还需要证明
新的改进器提高后续改善效率。不能把上述有限源码推导或反例称为已经实现 RSI。

## 固定源码

- [S1] [intelligence_product.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/intelligence_product.rs)：输入容器、`collect_neural_signal`、`decide_intuition`。
- [S2] [state.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/state.rs)：`start_canonical_intelligence`、运行前请求克隆及认证顺序。
- [S3] [intuition_policy_serving.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/intuition_policy_serving.rs)：`authenticate_canonical_intuition` 与 `require_outcome_parity`。
