# main 430f：当前数据确认状态、失败成本与真实 learner 入口的增量审计

## 结论与范围

本轮发现并准备修复一项具体生产正确性缺口：learning-ledger 正常支持“事件已落账、独立 witness 尚未确认”的恢复状态，但原 dataset freeze/current-use 入口未把这个状态与可用训练数据区分。[L09,L13]
修复保留原真实签名重试与恢复，只在两处当前数据入口加已确认 frontier 门；四 Rust 源 +234/-0，尚未编译或执行测试。
同时，现有 Cell inference 已有持久 admission、缺失成本保持未知、原请求只读恢复和 witnessed readback，不能继续把这部分描述成“全无实现”。[L01–L08]
这些 inference 机制也不能自动等同于 learner 失败成本的持久结算或全局 NDU credit。

固定 main：`430f7da79585611adc14e192c1c349aa822f37ee`。
本次新增完整阅读 18 个文件、238,155 个 UTF-8 字节、6,269 行：13 个非测试 Rust 文件、2 个测试文件、3 个构建清单。
“非测试文件”不是“已证明进入默认生产图”的别名；其中 objective_ingress 的真实入口范围另见下文。
逐文件完整 Git SHA、SHA256、字节、行数和 [1,last] 阅读范围在 `FULL_READ_LEDGER.json`；18 件原字均独立核 SHA1 Git framing、SHA256 和本地完整读回。
与此前 main430f 的 30 件账本、12 件 NDU 账本及三份更早账本按精确路径去重，本轮没有把这些旧全文件再次计入新增量。
production.rs 以前在 owner-fit 工作中读过特定接口段，本轮补齐全文；这不是声称别人从未读过。
目录清单、Git 搜索结果和 root AGENTS 不计入上述语义阅读量，亦不宣称全仓语义审计已经完成。

## 逐文件范围

| ID | 固定路径（均全文） | 实际审查重点 |
| --- | --- | --- |
| L01 | codex-rs/hepta-neuron/src/cell.rs | Cell prepare/decide/commit、真实 encoder 边界与 state owner |
| L02 | codex-rs/hepta-neuron/src/cell_inference.rs | admission 前置持久化、clocked queue 成本、原请求 readback |
| L03 | codex-rs/hepta-neuron/src/cell_batch.rs | 数值共批、独立 Cell state、完整 request/receipt 对应 |
| L04 | codex-rs/hepta-neuron/src/cell_journal_codec.rs | 已有 commit/reset/inference/queue 帧与兼容性 |
| L05 | codex-rs/hepta-neuron/src/cell_journal_history.rs | witnessed 历史观察、数值 replay 和作用权限边界 |
| L06 | codex-rs/hepta-agentd/src/objective_frozen_credit.rs | 可选两方向 preview、bounded profile 与 DENY_ALL |
| L07 | codex-rs/hepta-neuron/src/cell_journal_readback.rs | 完整已确认 head、只读当前性检查 |
| L08 | codex-rs/hepta-neuron/src/cell_journal_export.rs | owner 原 receipt 与 checkpoint 对应，公开数据不授予权限 |
| L09 | codex-rs/hepta-learning-ledger/src/production.rs | 正式签名 writer、恢复、freeze/materialize/current-use |
| L10 | codex-rs/hepta-learning-ledger/src/model.rs | 原 Decision/Outcome/Credit/撤销等事件模型 |
| L11 | codex-rs/hepta-agentd/src/objective_ingress.rs | 仓内旧式 ingress 源；未冒称已接当前 lib |
| L12 | codex-rs/hepta-learning-ledger/src/production_tests.rs | 真签名 fixture、既有 lost-ack/process-death 恢复合同 |
| L13 | codex-rs/hepta-learning-ledger/src/witness.rs | 独立持久 frontier、poison 与 recover |
| L14 | codex-rs/hepta-agentd/src/lib.rs | 实际 module/export 图与 feature 门 |
| L15 | codex-rs/hepta-learning-ledger/src/dataset_ledger_binding_tests.rs | 精确源集合、cut/frontier 与 correction 绑定 |
| L16 | codex-rs/hepta-learning-ledger/Cargo.toml | 原 crate feature/dependency/pretty_assertions |
| L17 | codex-rs/hepta-learning-ledger/BUILD.bazel | 原 crate 宏与 qualification source glob |
| L18 | codex-rs/hepta-agentd/Cargo.toml | 实际 lib/binary/可选 frozen-credit-preview |

## 1. 本轮可实际修复：未确认尾事件不应准入当前训练数据

### 正常失败与恢复状态

原 `LedgerWriter::new` 经过 `validate_witness_state` 接受 lag 0 或 lag 1；lag 1 代表独立 witness 比已落账 ledger 少一条，必须保留这个状态供原 owner 恢复。[L09:198–222,1103–1151]
原 `commit` 在 lag 1 只允许最后同一事件的精确幂等重试；原 predecessor、完整 event 和认证路径均未放宽。[L09:659–711]
若 ledger 已提交、witness.advance 随后失败，writer 返回 `IndeterminateAfterLedgerCommit`；这不是“没有发生提交”。[L09:704–708]
Witness 在真正写入前置 poison，成功同步才移 frontier 并解除 poison；失败时其 frontier 读取会拒绝。正常重新打开并恢复后也可能只剩 lag 1，而不是 poison。[L13:79–123,131–173]

### 原缺口及最小修复

原 `freeze_dataset` 从 backend snapshot 派生合法 payload 并验证 Evaluator 签名，但未读取 witness；原 `revalidate_dataset_snapshot` 只检查 receipt 与 active source；materialize 调后者。[L09:585–656]
因此这三条数据使用链没有拒绝尚待确认的当前尾部。结论来自完整源码控制流，不来自漏洞利用、外部目标试验或原候选执行。
候选新增私有 `require_acknowledged_dataset_frontier`，只复用原 ledger/witness 状态比较，要求 lag 0；lag 1 返回已有 WitnessLag，其他原错误通过 `?` 保留。
两调用点分别是 freeze_dataset 与 revalidate_dataset_snapshot；read_dataset_records 经原调用自动受保护。
未追加 event、不改 witness、不自动恢复，不触碰 raw snapshot/records、constructor、commit 或原 authenticated retry。
当前 frontier 未确认时，即使某旧 dataset 的选中记录更早，也先等待确认；不是偷偷退回较早训练视图。
已确认后原 receipt、签名、correction/revocation/unlearning 判据仍执行；现有 Evaluator 原签名保留义务不被 self-describing receipt 替代。

两个新增回归候选使用实际签名 fixture 与正式 durable writer：
第一项同时保护三入口拒绝、不变原状态、精确重试后无重追加、完整回执/原 dataset/records 恢复一致；
第二项保护已认证 correction 恢复后仍使旧 dataset 失活。两项均未运行，不改变既有测试或 cfg(test)。

## 2. 已有真实失败成本链：作用域是 inference

`infer_cell` 在实际 native contact 前先调用 owner.admit_inference；该兼容入口明确只计 control 自身 queue time。
`infer_cell_with_clock` 另测 durable admission 前后原时钟差，dispatch 前重核deadline/queue；即使 native 返回错误或 receipt 形状无效，先保存该次真实 host queue 样本。[L02]
如果原样本未能持久化，pending.host_queue_age 仍为 None，恢复返回 UnmeasuredQueueCost；不填零、不用后来恢复耗时替代。
`recover_cell_inference` 只找原 operation/request、重核 owner snapshot 与原 feature request，通过 readback 读取原请求；不会重发模型。[L02]
batch 将相同 runtime/bundle/state-schema 的数值请求共批，但 Cell admission、operation、commit 与成本各自独立；拒绝或缺 receipt 不生成“没发生计算”的结论。[L03]
journal codec 已持久化 inference admission 与 host queue 原值；只读视图拒绝未完成或未见证尾部，export 最后重读 witness 并明确返回的是数据，不是签名/持续权限。[L04,L07,L08]

这是可复用的生命周期模式，不能直接复用旧帧当训练账。
现有本范围 Cell 帧与 learning-ledger event 枚举未定义“训练 attempt 已完成 units/失败成本结算”事件；后者原 CreditBatch 是因果 credit 分配，不等于 fit 的实际 CPU/RSS/elapsed 账。[L04,L10]
本分支之前实现的受控 fit、成功/失败 work receipt、OS-reported memory 与 private Terminal-table binding，应继续保持其实际已发布源码和各自工程门身份；本 main 审计不倒写它们已执行通过。
下一最小持久化增量应以真实 owner attempt ID 和实际原回执为输入，独立版本化记录准入、一次实际完成或未知、恢复时只读同 attempt，禁止把未知成本改零或重新运行当查询。
这仍需要与实际 producer 的错误/取消/进程死亡路径接线，本轮未添加这种 journal，也未冒称该 blocker 闭合。

## 3. Credit 与多模态消费者：避免把名称当实现

当前 Agentd Cargo 的 frozen-credit-preview 是非默认可选 feature；lib 同样有 cfg 门。[L14,L18]
其 `propose` 实际计算有界 5 维 SparseConfig、两个方向 eligibility/modulator 和 FrozenTemporalCredit preview，并逐级检查 DENY_ALL；它不是任意 NDU critic、任意模型的梯度或参数批准器。[L06]
这证明已有一个具体 preview，而不是证明通用 credit 已接 CellUpdate。
本轮没有改变这个 feature，也没有将 caller 提供的 source/feedback digest 升格成独立观测认证。

`objective_ingress.rs` 虽包含从 AuthBus 到旧式 Objective owner 的代码，但当前全文 lib.rs 没有相应 module 声明；
已读 Cargo 的普通 lib 入口就是此 lib.rs。因此它的文件存在及搜索命中不足以证明当前库生产链已调用它。[L11,L14,L18]
本报告只作这一已读入口判断，不宣称搜索完整覆盖所有显式 path、测试/示例和其他二进制。
真实默认 objective_runtime/input_replay 与 shared_terminal_* 导出仍在 lib 中；不能因这个旧源未接线而否认已发布的 owner→fit→publish/load/use 链。[L14]
完整 native terminal capture 的独立补读若另交付，应单独计其源与阅读范围，不提前加入本 18 件数字。

## 4. 本轮对 blocker 矩阵的准确修正

| 项目 | 本轮证据后的状态 | 验收边界 |
| --- | --- | --- |
| 当前 dataset 独立确认 | 原缺口明确；最小修复候选与两必要测试已写 | ROOT 需应用真实前像后执行正常 crate 门 |
| Cell inference 失败/未知成本 | 已有真实持久 admission/queue/readback 源码 | 不代表新训练失败成本已有耐久账 |
| 通用 learner 失败成本持久化 | 仍需真实 attempt/producer 接线 | 不以旧 CreditBatch 或 inference receipt 顶替 |
| 两方向 frozen credit preview | 可选 feature 的具体实现已证 | 不提升为任意 NDU/全参数 learner 或授权 |
| owner 实际 learner | 既有实现及研究分支增量保留 | 工程门按各固定提交实际结果，不借用旧门 |
| 四模态 encoder/decoder 与自然收益 | 本轮不产生新运行结论 | 不从 source 搜索、目录名或有限 fixture 推导收益 |
| 全仓语义审计 | 继续逐源扩展，尚未完成 | 18 件是本轮真实全文范围，不是全仓计数 |

## 5. 交付与执行边界

`PATCH.diff`、四源与 `SOURCE_IDENTITIES.json` 给出完整前后像；
研究 `d790c921820f2159f2a92381e8def1abbab408ef` 的两旧源逐字与固定 main 相同，两新路径正常404。
根 AGENTS 全读；学习账本三个目录无额外 AGENTS；既有 pretty_assertions 足够，不加 dependency。
本轮只调用正常 Git 只读/create_blob 和纯数据文本/hash/diff IO。
没有 AST/import、编译、测试、formatter、H、模型、科学重跑或 tree/commit/ref 修改。
完整静态独审与 ROOT 审核之后，实际工程门仍须固定真实 source/event 并留原日志、JUnit、失败及 post-fix/fmt 字节；
本候选未预言通过，也不把格式后源码叫已测试。
