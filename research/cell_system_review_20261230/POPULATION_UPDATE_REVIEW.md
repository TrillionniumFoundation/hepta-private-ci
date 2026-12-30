# Population 提案入口独立源码审阅

对象：本轮新增 `CellPopulationRunV1::propose_update`，以及对应 population 回归。
审阅基线：`adb081b28a1daa46552f022510e37db7a520270b` 加本轮未提交差异。
此记录为另一实现方向的独立源码审阅，不计作 Rust 编译或测试执行。

## 结论

新增入口使用 run 原始定义和当前 journal owner 委托既有 `propose_cell_update`。
本次审查未发现该委托新增可确认的语义漏洞。它补齐 population host 访问原有提案合同的接缝，
不实现新的训练器、候选采用器或部署权限。

## 不变量核对

| 关注点 | 实际路径 | 审阅结论 |
|---|---|---|
| 完整 scope | `partition_index` 对整个 `CellScopeV1` 做相等匹配 | 未接纳 cell/run/principal 在 learner 调用前返回 `ScopeMismatch`。 |
| 原始定义 | 只从 `self.specs[index].definition` 取不可变引用 | caller 不能为单次提案换一份 definition；语义 digest、bundle 和 generation 仍由原 helper 核对。 |
| reset 后 frontier | wrapper 没有读取 `spec.source_frontier`；helper 使用 `owner.snapshot()` 的 `source_frontier` | specs 表中保留初始 frontier 是正确恢复语义，不会使旧 frontier 在 reset 后继续有效。 |
| InferenceOnly | helper 检查 `definition.native.role_seal()` 的更新模式 | 保留原拒绝语义，learner 不应被调用。 |
| fenced parent | helper 在 learner 前后都调用 `owner.require_writable` | journal 的健康状态和 parent fence 均沿原路径检查；重开重放恢复 fence。 |
| Candidate 不采用 | wrapper 只有 `&self`，helper 只接收不可变 owner | 返回候选不改变定义表、version vector、checkpoint、journal 或 witness。 |
| Candidate 完整性 | 原 helper 检查身份、数据／credit／mask、代际、允许参数、执行成本与 `DENY_ALL` | 本改动没有旁路或削弱这些条件。 |
| genesis 子代 | `open_with_split_genesis` 使用 `genesis.targets` 初始化 specs 和 journal；冷重开使用显式 targets | 子代使用自己的 bundle/generation；没有发现复用 parent definition 的隐式路径。 |

主要依据：

- [新增 population 入口及固定表](../../codex-rs/hepta-neuron/src/cell_population.rs)。
- [共享 update 合同](../../codex-rs/hepta-neuron/src/cell_update.rs)。
- [population genesis](../../codex-rs/hepta-neuron/src/cell_population_genesis.rs)。
- [journal 健康与 owner 委托](../../codex-rs/hepta-neuron/src/cell_journal.rs)。
- [reset 的实际状态更新](../../codex-rs/hepta-neuron/src/cell_owner.rs)。
- [parent fence 记录及恢复条件](../../codex-rs/hepta-neuron/src/cell_owner_fence.rs)。

## 针对性回归审阅

审阅时新增测试已经覆盖 mixed partitions、Candidate/NoUpdate 不采用、journal/witness 字节不变、
冷重开、四种 role 更新模式，以及 fenced parent 的重开拒绝。

审阅提出的 reset／冷重开风险已由实现方补入第 4 项测试，源码复核覆盖：

1. 从原表打开 run，先执行一次真实 step，再执行 `reset_at_frontier(new_frontier, epoch=2)`。
2. 旧请求应返回 `StaleSource`，learner 调用数保持零。
3. 保留相同 definition/bundle/generation，只把请求 frontier 改为当前 snapshot 值，应可产生候选。
4. 候选前后 snapshot、version vector、journal/witness 字节保持相同。
5. 用原始表冷重开，再验证同一结果，确保恢复不是通过改写 specs 表实现。

此处记录测试源码的覆盖情况；正式测试通过数量与构建范围以实现方的执行回执为准。

genesis 子代新 run 的提案可以作为补充场景；它应沿子代代际和 bundle，而非 parent 身份。
此建议没有要求扩展更新语义或新增任意数值内核。

`propose_cell_update` 的成本预算是对 learner 返回记录的合同检查，
不是外部训练进程的强制计时／内存隔离器；本 wrapper 没有改变这一既有边界。
候选本身没有采用权，因此提案可用不代表普通请求的独立评价、采用与后继消费已经闭合。
