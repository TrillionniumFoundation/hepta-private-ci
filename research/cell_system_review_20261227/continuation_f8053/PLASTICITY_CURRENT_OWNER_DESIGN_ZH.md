# Plasticity 的真实源 owner 与宿主时间：接普通学习前的最小依赖

日期：2026-12-27。主线固定为 `52232ed6968dfb1ab94af122ea11f635ae7b2725`。本文件是只读审计和实施设计，没有修改源码，也不属于已通过的 Credit 12 文件、N1 回归或 P2 队列容量切片。

后续实施边界：排队陈旧时间已另行实现为 `plasticity-host-clock-v2.patch`，详见 `PLASTICITY_HOST_CLOCK_CANDIDATE_ZH.md`；它在 dequeue 和完整 readiness 之后取宿主时钟，标准门状态单独记录于 `CLOCK_SOURCE_MANIFEST.json`。下文更广的同一 learning/artifact owner、锁后 frontier/trust 与完整提交当前性设计尚未实施；不能把该窄时间片称为整个设计闭合。

## 1. 已确认的两个相连缺口

`IntuitionPolicyLearningSink` 已用一个 `Mutex<LedgerWriter>` 持有实际产品 ledger、独立 witness 与活 trust。它的 `with_writer` 仅允许同步借用，guard 不能逃逸到异步 I/O。本次 Credit/HistoricalCredit 接线复用的就是这个 owner。

另一方面，`PlasticityRuntimeBootstrapV1` 和 `PlasticityRuntimeOwnerV1` 持有自己的 `DurableLedger` 与 `LearningEvidenceVerifierV1`，constructor 也接收这两个独立值。`propose_agentd_plasticity_v1` 确实会重新查询它收到的 ledger head，并核对 admission/coverage；但仅凭这个行为，不能证明该 ledger 就是当前 SharedTerminal writer，也不能证明 verifier 与该 writer 当前 trust 相同。将启动时的 snapshot、裸 head digest 或另外打开的 DurableLedger 传给它，都不能提供这种证明。

第二个缺口是时间归属。`AgentdState::submit_parameter_plasticity_v1` / `submit_topology_plasticity_v1` 接收调用者的 `now`，producer 原样传递，`PlasticityRuntimeCommandV1` 将它随请求入队。owner dequeue 后把这一旧值直接传入 `propose_agentd_*`。`propose_authenticated_parameter_plasticity_v1` 最终也把相同 `now` 用于独立 Generator、Observer、coverage 与 role-separation 的校验。当前代码没有在真正处理请求时重新读取宿主时间。

这不是本次观察到的已部署事故：默认 ordinary caller 仍未接齐。它说明仅修复 `plasticity_admission_ready` 的生命周期条件，不能证明排队、等锁后的全部当前性。低层纯验证函数显式接收时间用于确定性测试是合理的；真实异步入口应该让 owner 选择最终准入时刻。

固定源：[实际唯一 learning writer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/intuition_policy.rs)、[runtime 的独立 store/verifier 与队列 now](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/plasticity_runtime.rs)、[state producer 输入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/state.rs)、[最终 product 校验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-intelligence/src/plasticity_product.rs)。后两个新增读取文件的 Git blob/SHA-256 在 `PLASTICITY_ADDITIONAL_SOURCE_INDEX.json`。

## 2. 推荐的窄实现边界

### 2.1 在 composition 中绑定同一个已有 sink

将实际 production plasticity bootstrap 绑定到已经配置的 `Arc<IntuitionPolicyLearningSink>`，而不是另收一份 ledger/verifier。expected ledger binding 是 bootstrap 的固定身份，不允许每条队列请求选择新的 owner。proposal registry、anchor store 和 topology writer 继续由其原 runtime owner 独占。

在同步 owner 操作中进入原 `with_writer`；锁后重新检查 Fleet/readiness，并从这个 writer 读取当前 head、binding、trust generation/distribution 与 verifier。不得先取 head 再释放锁、之后仅凭裸 digest 做所谓同一前沿校验。需要变更 `propose_agentd_*` 的内部 adapter，让其能消费原 `LedgerWriter` 的只读 view；现有低层接受 `DurableLedger` 的 API 可以为历史测试/离线入口保留，不能继续作为新普通 production 路径。

`LedgerWriter` 同时支持 durable 与 segmented backend。新 adapter 不应只暴露 DurableLedger 或强制复制整库记录。既有 `snapshot`、`verifier`、`trust_distribution_digest`、`trust_generation` 与本次只读 `binding_digest` 已覆盖大部分需要。若提案的消费规则要求独立 witness 已确认到对应源前沿，还应显式核对原 witness，明确 pending/unacknowledged 状态；不能借历史回读顺手推进 witness 或把历史存在性变成新采用许可。

对 artifact owner 同样要确定实际归属。目前 runtime 持有自己的 `ArtifactRegistry`，必须说明它是否就是普通产品正在更新的 owner；不能把解决 ledger 归属表述为同时解决了 artifact 归属。所有跨 owner 获取顺序应固定并记录，避免 proposal resolver 回调再取得相同 learning mutex。

### 2.2 最终时间由处理请求的 owner 取样

真实 daemon 路径在 dequeue、取得必要 owner、完成锁后 readiness 检查之后，取宿主时钟用于整个同步 admission。记录中的 observation 时间、学习 window、历史事件时间继续来自原记录，不用当前时间重写历史。

最小做法是在 production `run` 里使用已有宿主时钟函数，内部确定性 tests 通过私有 test-only clock path 提供样本。不要增加调用者可设的生产时间开关。低层 `propose_agentd_* (..., now)` 可继续保留；更上层真实 Handle/Command 中的 `now` 应移除或明确只作提交诊断，不能作为最终授权时间。

时钟失败必须在任何 proposal/anchor 写入之前返回。若 owner 在锁后仍可能长时间计算，需明确最终签名准入/提交取样点，并让过期结果返回具有原状态的拒绝；不要用一个早期采样声称任意长同步阶段的时间都有效。

### 2.3 不把当前性改造合并成自动采用

该切片仅证明源 identity、当前 source frontier、trust 和宿主时间来自同一真实 owner。Parameters/Model/Policy 的 payload 类型、支持集合、模型 lineage 和消费方需要另一组 typed adoption 实现。提交提案不等于选中、发布或普通任务实际消费新参数。

## 3. 可执行出口

| 回归场景 | 必须观察到的真实事实 |
|---|---|
| 原 writer 增加一个有效 outcome/credit | 同一个 plasticity owner 下一请求看到更新后的 head；旧 admission 拒绝；不重新打开第二个 ledger |
| 原 writer 完成合法 trust successor 切换 | 下一请求使用该 writer 的当前 verifier 与 trust identity；startup clone 不再参与最终校验 |
| 不同 ledger/witness binding | 在 proposal/anchor 写入前拒绝，不把相同 payload/head 视作同 owner |
| 排队后已过期 | owner 取新的真实处理时刻，原 caller time 不影响结果；proposal journal 与 anchor 字节不变 |
| 等锁期间 drain | 锁后再次检查 generation/readiness，拒绝后无写；已有提交的返回仍保留原 receipt |
| 宿主时钟失败 | 失败发生在任何 mutation 前，原字节不变，没有默认时间回退 |
| source 改变与 proposal 提交竞争 | 确定并测试单一锁顺序；旧源不产生新 proposal，既有 committed proposal 恢复不重新生成 |
| witness 已提交但未确认 | 明确历史恢复与新提案准入的差异；不把只读查询变成 ACK 或采用 |

涉及文件为 `plasticity_runtime.rs`、`plasticity_learning_producer.rs`、`state.rs`、`plasticity_host.rs`、`topology_plasticity_host.rs`、bootstrap composition 与 sibling integration tests；后两类 adapter 的源身份已在 `CLOCK_SOURCE_INDEX.json` 记录。完整同 owner 方案需要修改构造合同，且会与独立 readiness/clock 片发生文件重叠；应在当前通过的片之上作为新 patch 和独立标准门推进。
