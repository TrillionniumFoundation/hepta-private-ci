# Canonical 神经状态与真实下一次使用：最小安全实施设计

日期：2026-12-27。主线固定为 `52232ed6968dfb1ab94af122ea11f635ae7b2725`。此文件是独立设计，不属于 Credit 候选；尚未更改任何神经状态、推理授权或采用合同。

## 结论

`collect_neural_signal` 丢弃下一 checkpoint 是实缺口，但把 `_` 改为某个内存字段、或者在这个函数里直接 `journal.commit`，都不能闭合普通请求的持久 next-use。当前至少有四个相连的边界：纯计算任务与宿主提交、真实 inference.control 与直接数值输入、RunStart 与 Cell 状态生命周期、实际神经输出与已签名评分输入。

现有持久化实现足够复用，不需要重写 Sparse 算法或发明第二 writer。建议先接同一已准入 run 内的普通 Cell 操作，再接 canonical 的实际消费；跨 RunStart 长期记忆应显式作为 MEM 生命周期设计，不能把不同 run 偷换成一个固定 run_id。

本次新增精确读取 15 个主线文件，Git blob、SHA-256 和引用在 `NEXT_USE_SOURCE_INDEX.json`。先前 33 文件审计仍单独保留。查过的 `typed-cell-decision-k01-222d` 是既有源码候选，不是主线，也没有被本次重新执行。

## 1. 已有合同与直接接线的风险

| 实际主线位置 | 已有合同 | 对最小实施的约束 |
|---|---|---|
| `hepta-agentd/src/intelligence_product.rs` | Owner inputs 持有 provider 给出的 `SparseConfig`、`SparseTick`、可选 previous；port 只返回 checkpoint 摘要 | 主线没有长寿命神经 owner；provider 的 previous 不能继续作为当前持久状态权威 |
| `intelligence_product_runner.rs` | 最多四个 `spawn_blocking` worker；permit 随真正 worker 保留；超时 abort 不能停止已运行的同步任务 | 超时后 worker 只能完成未发布计算。直接在 port 里追加 journal 会改变现有取消语义 |
| `hepta-agentd/src/neuron_runtime.rs` | `AgentdNeuronOwner` 同时拥有真实 runtime 与 inference.control，明确拒绝用直接 drive/prediction 绕过 feature-receipt adapter | 不应把目前纯数值 port 的任意向量包装成“真实模型持久计算” |
| `hepta-neuron/src/runtime.rs` | 生产 `tick` 拒绝任意 model callback；实际入口是 `tick_with_inference_control` 或内置 reference-memory 路径 | 新接线保留已有 FinalUse 和实际 model receipt 验证 |
| `runtime_prepared.rs` | 私有 prepared token 绑定活 owner incarnation、配置、预期 checkpoint、实际 model 输出；提交重新验证前沿 | 可复用的两阶段基础已经存在；若要开放，必须保留私有字段和不可克隆 token，并只开放原控制适配器入口 |
| `cell_population.rs` / `cell_journal.rs` | 完整 definition table 与 agent/principal/run 绑定；同 journal 原 admission、队列成本、checkpoint/决策、独立 witness；pending 只允许原请求 readback | 这是普通多次 Cell 操作最接近完成的现有 owner；可以新接宿主，不应重写持久化或自动重发 |
| `state.rs` / `intuition_policy_serving.rs` | canonical 开始前克隆 intuition request；runner 后用原 product scoring/assignment/签名 evidence 再认证，并检查 disposition/propensity 精确一致 | 只改变 advisory 选择会被真实产品门拒绝。新神经输出的评分、runtime qualification 和最终 Decision 必须是同一份数据 |

### 1.1 运行内状态与跨运行记忆必须区分

`CellScopeV1` 含 agent_id、cell_id、run_id、principal_digest。`CellPopulationRunV1::open` 要求同一人口表的 run 与 principal 一致；reopen 必须保留原表、原 journal、原 witness 和同一单调时钟 epoch。

所以两个不同的原生 Cell operation 可以在同一已准入 run 中共享状态；同一个 operation 的重试应返回原 receipt，不增加 sequence。两个全新的 ObjectiveStart/RunStart 不应自动共享这个运行内 owner。要跨 run 保留 MEM，必须明确哪些状态允许转移、由谁选择原 checkpoint、删除/撤回/模型版本变化如何 reset，以及新的 run 如何记录实际消费的原版本。

### 1.2 状态变化与动作准入不是同一个事务

即使神经状态提交成功，随后独立 policy ledger、run/context attach 或外部执行仍可能拒绝。不能报告“失败即回滚全部 owner”，也不能丢失已经提交的神经 receipt。

建议明确采用已有 Cell 的语义：状态记录已接纳的观察和计算；动作仍由独立宿主准入。后续失败携带原神经操作和已提交 receipt，精确重试只查询或恢复，不再计算/追加一次。若产品要求只有成功执行的动作才能推进神经状态，则要另建跨 owner 持久事务协调器，不能用一个 `Mutex` 宣称已经原子化。

## 2. 建议的最小分片

### N1：接一个真实 run 内 Cell owner，而非另造算法

优先复用 `CellPopulationRunV1<FileAnchorWitnessStore>`、`SequenceReaderHostV2::dispatch_prepared_cell` 和其原 readback 路径。在 Agentd 或 worker 的现有 composition 中只安装一个 owner handle，宿主持有原始文件路径、完整 specs、witness 身份和时钟 epoch。请求携带已认证 run identity 和稳定 operation_id；原 observation、source frontier、模型/参数版本由已有宿主 owner 提供。

一个 actor/互斥 owner 同时只承认该分区一个未解决操作。准入前与取得真实 owner 后检查当前 Fleet/readiness/deadline；同分区排队工作不能偷用已经过期的条件。实际 dispatch 继续走既有 Assigned control、原 attempt WAL、最终 feature receipt；unknown 一律原 readback。成功提交 checkpoint 与 CellDecisionReceipt 后再向调用者返回。

这一步不需要改变 `SparseConfig`、Cell journal 编码、已有 witness 算法或 inference.control 权限。若入口是 ordinary worker，新增宿主模块应接入实际执行函数，不能只增加又一个从未被调用的 facade。

涉及的候选文件：新增 `hepta-agentd/src/canonical_cell_owner.rs` 或 worker-host 对应私有 owner 模块（二者选一个真实调用归属）；相应 `lib.rs` 和 startup/config composition；真实 ordinary 调用文件；独立 sibling integration tests。原 `cell_population.rs`、`cell_journal.rs`、`cell_sequence_bridge_v1.rs` 原则上只消费，不修改合同。

N1 的闭合范围是“同一已准入 run 的两个实际 Cell 请求消费前一状态并可冷恢复”。它不等于 canonical 的评分接线、跨 run MEM 或参数采用。

### N2：canonical 实际消费与宿主提交

1. canonical neural 阶段不再接收 provider 自选的 previous checkpoint。由配置中的同一个真实 owner 取原快照，并把 operation identity、expected checkpoint、source/model/version、当前 RunStart 一起固定。
2. 纯计算 worker 只能取得只读快照和不可发布结果；不能持有 writer。若使用现有 `NeuronRuntime` 两阶段准备，应只开放真实 inference.control 的 prepare 方法和不可构造的 token，不能开放任意 callback 的生产入口。
3. runner 返回携带完整准备结果的内部 outcome，而非只返回 checkpoint 摘要。超时、失败和 future 被丢弃时，未提交 token 不会修改 journal。真实 host 在当前性与 lifecycle 再检查后持锁 CAS 提交，成功才发布已见证 receipt。
4. 当前 `inputs.intuition_request.clone()` 需要替换为实际消费已提交神经表示所构造的同一 request。相应 scoring commitment、runtime qualification 与最终 Decision evidence 由已有受信 owner 在这一真实输入确定后产生。不能在本地改签名字段、补造 signer 或关闭 outcome parity。
5. 若在神经提交后 policy 准入失败，错误必须保留原 operation/receipt；重试不能把这次神经转移又算成新 sequence。恢复必须重新核对原 journal/witness/run/version，不能退回最新配置或开启新文件。

必要文件：`intelligence_product.rs`（私有准备输出和 port 数据流）、`intelligence_product_runner.rs`（超时纯计算与返回准备结果）、`state.rs`（真正提交与后续错误保留）、`intelligence_ingress.rs`（post-neural 真实评分/evidence owner 接口）、`intuition_policy_serving.rs`（消费同一 request，保留 parity）、`neuron_runtime.rs` 和配置/启动接线。只有确实选择 NeuronRuntime 两阶段方案时才改 `hepta-neuron/src/runtime_prepared.rs`、`runtime.rs`、`lib.rs` 的受限公开 API。测试放新 sibling 文件，不继续堆大模块。

这些修改横跨至少六个调用文件以及签名评分构造时间，因此不是可以直接塞进 Credit 七文件的一个安全单行修复。先确定 N1 的真实普通入口与 N2 的 post-neural evidence owner，再实施；已保存状态的直接向量适配或把预先签名 request 原样保留，都不能满足完整出口。

## 3. 确定性集成验收

| 场景 | 必须看到的真实证据 |
|---|---|
| 第一次普通 Cell 操作 A | 真实宿主→原控制/worker→同 journal 提交；sequence=1；journal/witness 都存在；输出 receipt 无 effect authority |
| 第二次同 run 操作 B | B 的 checkpoint_before 等于 A 的 checkpoint_after；sequence=2；编码或递推实际读取 A 状态；对比空状态分支证明消费，不只比较摘要 |
| A/B 精确重试 | 返回完整原 receipt；没有第二次模型调用或 journal/witness 增长；改变相同 operation 的任一语义字段则冲突 |
| 冷 reopen 后 C | 丢弃全部原内存 owner，使用原文件、spec、独立 witness 和时钟 epoch；C 的 before 等于 B 的 after；没有把 latest-tag 或新文件当恢复 |
| 两请求并发 | 同一前沿的竞争不会都提交；待解决操作阻挡后续新 dispatch；被拒请求无模型调用或追加；明确计入排队成本 |
| 等锁期间 drain/revocation | 锁后再检查真实 Fleet/readiness；失败保持原字节；已经提交的结果转为有 receipt 的恢复状态而非无证据“未执行” |
| timeout / cancelled worker | 超时后让计算真实完成，确认原 journal/witness 未变化；若原 dispatch 已准入，原 pending 的恢复不会二次 dispatch |
| witness 确认失败 | 使用原失败注入/实际持久文件，让 ledger/journal 已写但确认失败；错误保留原操作；冷恢复只解决原记录 |
| 真正评分消费 | 改变已提交神经输出时，在冻结合法候选和其余输入下，真实 scoring/propensity/选择按既定映射变化；认证门仍精确通过；向量或版本替换被拒 |
| 跨 run / principal / 版本 | 默认拒绝串用；若设计显式迁移，必须单列迁移证据，而不是宽化原 scope 校验 |

测试中的模型、签名者和外部观测若来自 fixture，必须继续标注为工程验证，不宣称具备真实任务学习收益。N1/N2 标准门至少覆盖受影响的 neuron、agentd 或 worker-host crates；当前设计尚未运行这些新测试。

## 固定源

- [canonical 纯计算合同及丢弃点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/intelligence_product.rs)
- [worker 超时与 permit 生命周期](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/intelligence_product_runner.rs)
- [真实 Neuron owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/neuron_runtime.rs)
- [私有两阶段 token](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-neuron/src/runtime_prepared.rs)
- [run 级 Cell population 与原恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-neuron/src/cell_population.rs)
- [独立 witness 的 Cell journal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-neuron/src/cell_journal.rs)
- [实际评分认证与 parity](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/intuition_policy_serving.rs)
