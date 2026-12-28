# NDU 联合输出组合的整段冻结估值契约

日期：2026-12-27。本轮在已集成的 `joint_portfolio` / `joint_emission`
之上增加 `JointPortfolioEpisodeV1`。这是一项更强的组合接口，原单步
valuator 没有承诺拥有整段 episode，不能把本次新增描述为修复其违约。

## 1. 为什么需要整段约束

固定正风险的联合 backup 为

\[
Q(s,a)=-\eta^{-1}\log\mathbb E_{\widehat P(\cdot\mid s,a)}
\exp\{-\eta[R+\bar V(S')]\}.
\]

同一固定风险系数下，有限时域的条件期望可以沿轨迹递归组合。若执行中
改用另一风险系数、奖励合同或 continuation，就需要重新说明整段目标；
每轮单独提供一个合法的 frozen target 并不能自动建立整段一致性。

已有 `JointPortfolioValuatorV1` 对单轮完整动作表使用一个不可变模型和
target，但调用者持有 `SessionV1`，可在下一轮调用另一个 valuator。
新对象直接私有持有 session、valuator 和 generation context，
对同一实例不提供替换模型、target、context 或可变 owner 的接口。

## 2. 新对象的行为

源码为 [joint_episode.rs](../../../codex-rs/hepta-ndu/src/joint_episode.rs)，
集成测试为 [joint_portfolio_episode.rs](../../../codex-rs/hepta-ndu/tests/joint_portfolio_episode.rs)。

| 接口 | 行为与保持的约束 |
| --- | --- |
| `new(config, model, target, generation_context)` | 从初始配置建立新 owner；任务身份直接取自该 owner；不能把已经执行一部分的 session 重新绑定至另一 target |
| `frozen_identity()` | 返回 model、target、context、任务索引和任务摘要；target 摘要包含风险系数、净奖励合同和全部 continuation |
| `choose_joint_emit(control)` | 自动使用当前执行快照；全部合法动作含随机 Emit 由同一联合模型估值，随后调用原 owner 一次 |
| `confirm_refinement(...)` | 仍需显式 session/version、选中模态和执行方回填的 latent 摘要；错误或过期回填保持 pending |
| `confirm_emission(...)` | 仍需当前 session/version、joint latent 身份和四路输出摘要；模型中的预测终端不能自动完成 episode |
| `snapshot()` / `output_digests()` | 只读；不暴露可变 owner 或 valuator |

新对象只提供联合律 Emit 路径，不接收任意外部 Emit 标量。已有外部
Emit API 保持原状，仍适用于它原先声明的单步研究合同。

### 不变性说明

构造完成后，模型和 target 只通过不可变引用参与估值；所有后续可调用
方法只可能改变私有 session。session 的变化仅委托给原 `choose`、
`confirm_refinement`、`confirm_emission`。因此对该对象所有正常返回的
调用序列，`frozen_identity()` 保持相等。估值错误发生在 owner 变更前；
执行确认错误沿用原 owner 的无变更语义。

这一不变性并不证明 `bar V` 已被正确学习、是 Bellman 解，或经验联合律
等于真实动力学。它确保执行没有在该对象内部悄悄改换所声明的估值问题。

## 3. 固定 context 的精确范围

本版冻结的是 generation context，而四个 latent 摘要、预算、refinement
计数和执行 phase 按 owner 规则变化。它适用于所有相关变化状态均由四个
latent 摘要表达、外部 generator/encoder 版本及条件保持不变的 profile。

如果 belief、KV/cache、条件、噪声记忆或其他会改变后继分布的变量在
latent 摘要之外演化，本接口不足以表达该状态。需要先定义独立的
动态上下文 owner 和版本化转移接口，不能继续复用一个不变 context
摘要来声称状态充分性。摘要只能绑定声明，不能证明 Markov 假设。

本版保留既有固定 MP1 物理配置：351232 MAC 总预算，3584 初始化，
330240 decoder reserve，每次 refinement 8704，至多两次。
结构 work control 按一张决策表计数；它不是跨轮累计计算预算或真实
延迟约束。构造新的对象也不构成持久恢复、全局唯一 session 注册或
跨进程执行去重。

## 4. 验证内容与证据边界

新测试实际调用 Rust MP1 owner、不可变经验联合模型和联合估值器。
执行端使用确定的 digest fixtures，确认调用由测试代码单独发起；
没有运行自然 encoder/refiner/decoder，也没有新增自然媒体质量结果。

三项集成测试覆盖：

1. 两次选中 refinement 的 pending 与回填，再到随机 Emit 和四路输出
   确认；整段估值身份保持不变，decoder reserve 保持，过期或错误回填拒绝。
2. 整表工作预算不足和取消时，快照、输出和冻结身份全部保持不变。
3. 回填后的状态不在冻结模型支持内时拒绝下一轮，不隐式切换模型、
   补零、扣费或自动回滚已经确认的执行结果。

测试中的 continuation 为预先供给的有限表，不是训练结果或最优性证明。
本文件记录测试设计；实际执行状态以本轮保存的测试日志为准。

## 5. 对现有适配器的复审

已逐项检查 `joint_portfolio.rs`、`joint_emission.rs`、MP1 owner 和它们的
回归测试：合法动作覆盖由 owner 的单一 `action_specs` 决定；状态身份
包含 latent、预算、计数、policy、任务和外部 context；Emit 使用专用
零 continuation 终端；整表工作量包括 Emit；估值成功才进入 pending；
预测后继不会替代执行确认。

在以上声明范围内，本次源码复审没有发现可复现的单步逻辑缺陷。
原有 tanh 轨迹测试计算四路标量前向，仍不代表自然四模态生成。
本轮新增对象推进的是整段估值一致性，后续仍需真实生成器的动力学、
独立数据、测量成本、异常完成/超时协议和产品装配证据。
