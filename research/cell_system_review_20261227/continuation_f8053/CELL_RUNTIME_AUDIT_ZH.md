# 七类 Cell 的执行链审计与守恒信用接入

日期：2026-12-27。固定远端主线：`52232ed6968dfb1ab94af122ea11f635ae7b2725`。
本分工初步通过 GitHub 插件读取并核对了 33 个文档/源文件的 Git blob，清单为 `AUDIT_SOURCE_INDEX.json`。后续 next-use 审查的 15 个及普通入口的 9 个精确源文件分别记录在 `NEXT_USE_SOURCE_INDEX.json` 和 `N1_SOURCE_INDEX.json`，这些清单保留独立范围。
针对整个仓库的路径与分支盘点由主任务汇总；这里是七类计算职责、真实调用链和本次最小接线切片的语义审查。

## 1. 结论

现有架构可以支持基于 Cell 的系统，适当路线是保留现有唯一 writer、执行宿主和恢复机制，扩展异构计算核与真实学习消费者。七类功能分类仍有用，但当前源码没有把它们变成七种已上线、已共同训练的认知单元。

最重要的当前问题是：主线 canonical 路径仍然把神经计算压缩成摘要，普通 worker 没有调用已经存在的持久学习包装器，信用分配、提案、独立评价与冷启动采用仍未组成普通任务的完整链。HIA 标量核的数值验证和有限模型上的学习改进不能替代这条链。

## 2. 主线实际源码所显示的状态

### 2.1 角色标签与运行的内核仍是两层

`CellRoleV1` 包含 Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication，共 11 个语义标签。文件开头明确说明这是不改变现有 topology 记录的描述层。七个谱系映射到这 11 个职责，Communication 是横切职责。

实际 `CellDefinitionV1` 仍直接包含 `SparseConfig`；`CellEncodingRequestV1` 与 `CellOwnerSnapshotV1` 仍使用 `SparseCheckpoint`。`decide_cell` 构造 `SparseTick` 并调用 `sparse_tick`，最后由 `commit_cell_step` 交给 owner。因而不能通过增加 role enum 或新权重文件，自动获得不同状态语义的 MEM、HCSN、SSM 或验证服务。

固定源：[角色描述](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-types/src/cell_role.rs)、[执行类型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-neuron/src/cell_types.rs)、[实际转移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-neuron/src/cell.rs)。

### 2.2 canonical neural stage 丢弃了下一状态

在此次实读主线，`collect_neural_signal` 仍执行 `let (_, receipt) = sparse_tick(...)`。它检查数值回执的 authority，向 canonical pipeline 返回 `receipt.checkpoint_after`，但没有沿 Cell owner 提交下一 checkpoint。随后的 `decide_intuition` 仍从预先配置的 `intuition_request` 取出请求进行评分。`start_canonical_intelligence` 也在 runner prepare 前克隆这份 request。

这说明 canonical stage 有执行和摘要绑定，并不能证明这次 Cell 输出已经进入真实决策评分，或者持续状态被下一普通请求消费。此前独立候选的持久 owner 与新 scorer 改造不能自动写成主线事实。

固定源：[canonical 神经计算和 intuition](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/intelligence_product.rs)、[Agentd 入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/state.rs)。

### 2.3 ordinary worker 的真实入口没有走持久学习包装器

`hepta-infer-worker` 在存在 intelligence binding 时调用 `run_intelligence`，否则调用 `run`。它没有调用已有的 `run_intelligence_with_durable_learning`。已有 owner/capture/wrapper 是可继续使用的组件，但是否存在普通调用者必须单独验证。

同时，当前 SharedTerminal 原生消息中有 Decision、Outcome、HistoricalDecision、HistoricalOutcome、Freeze、Train、Publish、Load、Predict，却没有 Credit 或 HistoricalCredit。native Observer wire 也不能提供独立 CreditAllocator 的真实输入。一个模型过程成功退出，不能被当作正 reward 或守恒 credit。

固定源：[worker main](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs)、[原生消息](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/shared_terminal_runtime_protocol.rs)。

### 2.4 plasticity 准入存在可修复的不一致

实读主线的 `automation_admission_ready` 检查 Running、App Server、critical stores、revocation、required ports、admission_open 和未 fenced；`plasticity_admission_ready` 只检查 Running、App Server 和未 fenced。已有四文件候选复用完整 readiness predicate，已保存在上次交付中，本次不要再复制一套。该候选的源码审查不能替代标准 Rust 测试；单次 dequeue 检查也不证明整个提案事务对并发撤销原子化。

固定源：[两个实际谓词](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-agentd/src/state.rs)、[最新候选状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/research/cell_system_review_20261227/validation/ADMISSION_PROGRESS.zh-CN.md)。

## 3. 七谱系应该具体推进什么

| 谱系 | 主线职责 | 已有基础 | 下一项必要实现与验收 |
|---|---|---|---|
| PERC | Representation | 共享 encoder 一次调用、数值特征及输入预算；没有等同于通用多模态能力的证据 | 绑定 encoder/量化/坐标/缺失掩码和可用时间，真实输出进入已提交评分；同信息与完整成本比较共享小头、独立小头和强感知模型 |
| MEM | MemoryRead | owner、checkpoint、原意图和历史回读；异构持久状态仍在独立候选 | 精确检索与可塑记忆并存；明确写入/读取/重置语义，记录真正消费的状态版本；延迟回忆、修正、撤回和冷重启一起验证 |
| PRED | Predictor | 一般 prediction 通道、稀疏时序状态；另有 HCSN/SSM/GRU 研究 | 动作条件的分布预测，显式 dt、reset、延迟标签与校准；HCSN 必须与简单趋势、GRU/SSM、冻结核在相同预算比较 |
| CTRL | Value、Decision、Planner、Router | 有界候选、实际 propensity、NDU 评价和预算 | 先让已提交的 MEM/PRED 输出真实改变选择；再比较固定/条件/有限前瞻控制，纳入通信、等待、所有被拒候选和旧任务退化 |
| VERIFY | Evaluator | 独立角色、数值检查、完整回执、版本和 witness | 验证数值、验证状态转移、评估任务收益三者分开；保留未来任务托管、完整尝试分母与负例，不让可学习组件改其自身验收标准 |
| ACT | ActionProposal | 原 worker、run control、FinalUse、持久 intent/terminal | 普通请求→原执行→真实结果→原恢复，未知效果不能重发；不以模拟签名 fixture 替代真实外部服务 |
| LEARN | Plasticity | 三因子生成、独立 evaluation/proposal、owner registry；有限模型 HIA 数值调用 | 真实 outcome→守恒 credit→参数/trace 归因→候选→独立选择→新版本消费；信用、训练成本、保持与拒绝都保留 |

上述分工需要共同的生命周期 stem，不要求统一权重或统一递推方程。可从共享表示读出、时序核、持久记忆核、确定性服务四种实现家族承载七个功能谱系。七是实验起点，实例数与分裂/合并应由未来任务净收益和资源曲线选择。

## 4. 本次守恒信用切片：继承部分与新写部分

### 4.1 已有 historical-credit 候选，经本次独立核对

上次目录 `historical-credit-recovery-222d` 已有五文件候选，新增 `LedgerWriter::historical_credit_receipt`，把原 credit 结构/排序/精确守恒/序列化逻辑抽成 crate-private canonical core。它核对原 predecessor、完整 batch、原 signed evidence、真实 ledger record 和独立 witness，返回原 `HistoricalAppendReceiptV1`。

本次确认三个被修改的原文件仍与主线 52232ed 完全一致：`causal_v2.rs` blob `2bd6de5...`、`historical_append.rs` blob `727f5a2...`、`production_tests.rs` blob `db99394...`；新增 `credit_canonical.rs` 在该主线返回 404。该候选确实尚未进入此固定主线。

其只读语义合理：当前过期/撤销不抹去历史事实；新 append 仍走当前角色和时间检查；只有 ledger 实际提交、witness 尚未确认时保留 `LedgerCommittedUnacknowledged`，不补写 ACK。既有六组测试源码包括真实冷重开、过期/撤销、全部字段绑定、真实 witness 失败和回滚。它们属于继承输入，不能算作本次新实现。

### 4.2 本次新写七文件 host 接线

新增加 Credit 与 HistoricalCredit 两种 process-local typed 请求，包含明确 ledger binding、原 predecessor、完整 batch 和完整 evidence。调用仍进入已经配置的同一个 `IntuitionPolicyLearningSink`，不新开 ledger，不建立第二 writer。新 `LedgerWriter::binding_digest` 只公开既有 ledger/witness 身份用于接线核对。

在进入有界队列前拒绝空/超过 256 项的 allocations 和零 owner identity；在真实 writer mutex 内再次检查 lifecycle/readiness，核对 ledger identity，随后才读取原生毫秒时钟并调用原 `append_credit_batch`。历史查询不取新的授权时间、不追加、不推进 witness、不自动训练或采用。结果仍走现有 Append/HistoricalAppend reply 和原 `AdmissionChanged` 恢复路径，丢失调用方等待不会取消已经接纳的同步提交。

四个新 host 测试源码使用现有真实 Fleet、Memory、DurableLedger 和 witness fixture，增加独立 CreditAllocator 测试身份，覆盖同 writer 写入、错误 ledger/batch、无写历史回读、丢 reply、原 evidence 过期、队列前界限和排队后的真实 generation 关闭。冷重开和 committed-unacknowledged 的底层保证由继承 ledger 测试验证；本次未通过新的生产测试 hook 人为制造 post-commit race。

本地已完成静态 apply、完整源身份和字段顺序核对。ROG 随后实际运行标准 Rust 门：`codex-hepta-learning-ledger` 140 项通过、1 项既有 ignored，含继承的六项 historical-credit 回归；`codex-hepta-agentd` 326 项通过、6 项既有 ignored，含本次四项 host-credit 回归。首次新增测试引用了该 crate 没有声明的 `pretty_assertions`，已移除该引用而未增加依赖；随后三个既有 capture 测试因缺少同源 `codex` CLI 失败，构建原 source/lock 的 CLI 后完整门通过，未跳过失败测试。这些失败日志全部保留。

两个 crate 的 scoped fix、workspace fmt 和 diff-check 均实际 exit 0，Cargo.lock 未改变。本分工复核了最终 12 文件的 SHA-256；格式化只改变两个测试文件的换行、尾逗号和等价 closure block，生产源码保持原已过门身份。原始 fix 还产生两处无关 compaction 机械变化，已在本切片选定 patch 中排除。完成证据见 `CREDIT_FINAL_REVIEW.json`，运行记录由 `runtime_access_inventory/credit-final-RESULT.json` 提供。初始 `STATIC_CHECK.json` 仍是当时的静态观察，不改写为运行证据。

交付：`CREDIT_SOURCE_MANIFEST.json`、`CREDIT_FINAL_REVIEW.json` 和 `candidate/`；选定最终 patch 为 `runtime_access_inventory/credit-final-selected.patch`。继承五文件和本次新七文件明确分开。`shared-terminal-credit-v1.patch` 及一行 compile-fix 作为过程材料保留。

### 4.3 队列内存与 next-use 的独立后续切片

已修复条目数界限以外的真实队列保留容量缺口：调用者可以交入长度很短但保留极大容量的 allocations Vec 或 StableId String。独立 `credit-prequeue-capacity-v1.patch` 在原界限检查后、入队前深复制合法 payload，收紧 allocations 容量并释放原 String 容量，保持所有签名字段字节等价。新增回归直接经过真实 mpsc 队列，覆盖两种请求、Vec 容量 8192 及七个各保留 1 MiB 的短身份，检查整个 payload、签名字节和保留分配。该独立追加片现已完成标准门：327 pass / 6 既有 ignored，fix/fmt/diff-check 均为 0；两份最终源、原 JUnit 和相对 prior patch 已独立核对，门后仍为深 clone，没有变为复用旧容量的 clone_from。第一次测试编译的 Debug 约束错误及单行断言修正保留。最终补丁是 runtime_access_inventory/capacity-relative-to-prior-final.patch，证据为 CAPACITY_FINAL_REVIEW.json。实际 StableId 上限 128 bytes，最多 N+6 个 ID；该资源界不等于整个进程 RSS 界。此门是上述 Credit 12 文件之后单独执行的增量，身份与边界详见 P2_CAPACITY_STATIC_REVIEW_ZH.md。

N1 的实际默认 CLI 缺少 Cell/feature owner composition，具体缺失 constructor 输入已记于 `N1_ORDINARY_ENTRY_GAP_ZH.md`。本次没有填造真实输入，而是为已有可执行 bridge 加了两个集成回归：同一 run 的三次真实数值请求、原文件冷重开和精确无写回读，以及旧 preparation 的竞争拒绝。第一次完整 worker-host 门编译成功，187 项通过，新增两项因 fixture 只提供三次而实际调用链取五次时钟样本失败。现按 admission、dispatch、readback、decision、commit 五个真实阶段明确提供时间并断言精确消费次数，`same-run-next-use-v3.patch` 的两个新增回归随后实际通过；初次完整门 188 pass / 1 个既有 CLI 构建产物缺失失败；随后同 source/lock 补齐 CLI，v4 全门 189/189 pass、0 skip，fix/fmt/diff-check 全部为 0。两份最终源与 JUnit 已独立核对，最终补丁为 runtime_access_inventory/n1-final.patch，详见 N1_FINAL_REVIEW.json；没有修改生产逻辑。默认 CLI、canonical scoring 和跨 run MEM 不因此宣称闭合。

### 4.4 继承准入修复的实际重跑

此前 222d 的四文件 readiness 候选已在本轮从精确主线前像按原 hunk 应用，并完成完整 Agentd 标准门：328 pass / 6 既有 ignored，fix/fmt/diff-check 均为 0。生产 `plasticity_admission_ready` 复用完整 automation predicate，包含当前 Running generation、AppServer、critical stores、revocation、required ports、global admission 和未 fenced。新增回归针对四个可关闭前置条件分别发出真实参数与拓扑请求，核对五份原始 owner 文件在拒绝和停机后均未改变。关闭条件的 helper 只注册在 cfg(test) 模块，没有生产开启旁路。

四份最终源、原始 328-case JUnit 及相对 prior 补丁均已独立核对；state 和 lifetime 在门后逐字节未变，另外两个测试文件仅格式化。继承源与本轮重跑的归属见 READINESS_FINAL_REVIEW.json，最终补丁为 runtime_access_inventory/readiness-relative-to-prior-final.patch。该修复不单独证明共享 live ledger/trust 或整个事务的当前时间有效性。

### 4.5 最终源码身份与工作树观测

五个独立代码片合并后共 21 个源码路径；protocol 和 lifetime 的重叠按最终版本覆盖，清单为 PUBLISHABLE_SOURCE_UNION.json。本分工重算了全部 21 份候选源的 SHA-256，并与远端收尾报告逐项比对。固定的 10,802 个 Rust 构建输入中，10,790 个保持原字节，12 个是已声明修改；另有 9 个已声明新增源。没有缺失源或未声明的源码身份差异。这是源码身份核验，不等于对 10,802 个文件逐一完成语义审计，也不等于全工作区集成门。

严格工作树检查仍记录为 failed：源码根保留了一份未跟踪的 `.cleanup-source-retained-index-20261227.json` 回执。该失败与源码身份结果分开保留，没有为了让检查变绿而扩大允许表、删除回执或重跑可选测试。详见 FINAL_SOURCE_OBSERVATION.json 和 runtime_access_inventory/FINAL_BUILD_INPUT_IDENTITY_FIRST_CHECK.json。早先源文件缺失事件的原因仍未知。

## 5. 这个切片完成后仍有哪些真实阻塞

1. 普通宿主尚未为 Credit 提供真实、独立、可追溯的 allocator 输入，也没有启动整个普通学习协调器。
2. plasticity bootstrap 仍可能持有独立 ledger，而 SharedTerminal 使用产品 intuition 的 writer；下一切片应从同 owner 锁下取当前 frontier 和 trust，禁止把裸 digest 或 startup clone 视为当前权威事实。
3. 参数 delta 到实际 Parameters/Model/Policy payload 的类型、support digest 和 lineage 尚不能互相替代。不能通过改 kind 标签接通采用。
4. 真实 Cell 输出进入持久状态和真实评分、异构 kernel/state ABI、完整 HIA forward/credit/training 仍需各自接入。
5. Plasticity 原队列保留 caller now 的缺口已经另行实现 `plasticity-host-clock-v2.patch`：真实宿主在 dequeue + 完整 readiness 后取当前毫秒，保留请求全部原始时间和签名字节，时钟失败返回既有 Unavailable。五项新增真实 owner 回归全部在最终 333-case 标准门实际执行通过，另有 6 项原有 ignored，fix/fmt/diff-check 为 0，三份门后源与原 JUnit 已独立核对；最终补丁为 runtime_access_inventory/clock-relative-to-prior-final.patch，见 CLOCK_FINAL_REVIEW.json。采样后的 owner 锁及完整事务当前性仍开放。
6. 同预算强基线、独立未来任务、多代保持和改进器交叉交换实验仍缺。T8 减少有限模型回溯开销没有证明通用任务收益、全系统 RSI 或全面超越现存 agent。

最近主线记录的 T8 是一次冻结 72-fit、2,680 次真实 native 调用；原回溯与 guard 的 24 组终点/接受路径相同，guard 降低该有限目录内的调用与 fit 成本，固定门仍更便宜。这些具体结果是读取已有报告，本分工没有重新训练或重新执行该实验。根任务可以据此设计下一项真实任务验证，但不应重复同目录实验来增加所谓能力证据。

固定源：[T8 与工程状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/research/cell_system_review_20261227/README.md)、[开放出口清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/research/cell_system_review_20261227/BLOCKERS.json)。
