# Batch15：Memory owner、跨代恢复与 H7 运行边界全文审计

## 交付结论

本批在固定 main 提交 `9b849ab60cb26677831b3fcac409317093e9585e`、根树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` 上完成 **50 个此前未读文件、1,554,765 字节、40,439 行**的逐段全文语义审阅。192 个完整可见阅读段覆盖每个文件从首行到末行；3 次截断读取保留为零信用记录并用较小段补齐。源码类别为 45 个 implementation candidate、5 个独立 test/support 文件；implementation 文件内的测试亦全文阅读。

前批经 ROOT 正常复核的累计覆盖为 693 路径。本批提出的累计覆盖为 **743 路径，新增 50 仍须 ROOT 交付复核**。这不是 12,636 个文件全仓审计完成，也不把目录枚举、源码下载、嵌套模块声明或静态补丁计为运行验证。SOURCE_IDENTITIES.json、READ_SEGMENTS.json、SOURCE_READ_NOTES.json 保留逐文件版本和逐段凭据。

最需要实际修复的是合法跨代恢复之后的普通租约终结：完整历史在某个局部 guard 中被先按当前 generation/token 过滤，导致继承 occurrence 的原 admission 丢失。提供的两文件静态补丁恢复完整状态重放，并保留当前租约的未结责任边界；尚未应用、构建或测试。另有两条需要后续产品合同确认的接线问题：恢复代文件与 federation 固定旧文件路径不一致；目标观察器把当前未见记录解释为终局 NotApplied 时缺少独立的终止证明。H7 feedback 尚未进入 durable trajectory store 是显式 qualification 设计边界，不应通过去掉检查直接接通。

## 1. 已有真实实现与其范围

| 源码链 | 已实现的行为 | 对原全模态 NDU 目标的意义与边界 |
| --- | --- | --- |
| cognitive_store → memory/intelligence writer → KG projection | SQLite owner/scope 约束；来源、memory revision、citation、facts 和 projection 的原子事务；当前 head CAS；校验既有持久化内容 | 可承载输入与反馈证据。Verified 是调用方提交的字段，facts 也是调用方提供；本链没有自动事实验证、encoder 或 NDU 梯度训练 |
| cognitive_store_recovery → active generation pointer | 在外部授权和独立 current cut 下复制恢复到新代文件，复核后发布 active pointer；保留原 DB/WAL/SHM 原件 | 是可审计恢复基础。普通 open 不会凭空发现所有外部历史截断；读取旧固定路径的消费者须跟随代身份 |
| local_lease_outbox → production_writer → final-use target | durable admission/outbox、租约/epoch/fence、一次 dispatch、未知结果保留、目标 observation 与 reconciliation | 有真实 effect 管理接口；跨代完成后的普通 release 有本批确认的功能缺陷，见第 2 节 |
| local compact / turn registry / atomic witness | local qualification 的元数据日志、逻辑回合与物理尝试绑定、原子 witness 和显式 timeout | 这些元数据不等于完成真实压缩、恢复模型记忆或执行外部工具 |
| recall / cognitive retrieval / owner adapter | Unicode lexical overlap、BM25/recency/typed KG channels、整数 RRF、bounded candidate observation 与 cut 验证 | 是离散检索基线；causal channel 路由已标注的 relation，不表示发现因果。没有 raw-media encoder |
| H5 neuron proposal / H6 intuition / shadow advisory | 调用方 features 的固定整数建议、硬条件筛选、同一 epoch 下的只读组合与重算 | 明确 shadow-only；confidence 是启发式或输入值，不是校准后的模型成功概率，也不产生可执行策略 |
| H7 feedback / runtime / signed artifact | 纯内存反馈归因与 clipped self-normalized importance 统计；qualification artifact registry/reload 元数据；既有签名库的功能性验证 | 没有神经权重训练/装载证据；propensity 输入不证明真实采样器按该 law 执行 |
| H7 trajectory store / schema tests | SQLite 中持久化 typed turn_start/terminal、租约绑定、零 reward 的 qualification 轨迹 | 当前明确拒绝 Feedback、propensity/support 和非零 reward；不能宣称已闭合 NDU 训练反馈环 |
| shared experience / owner withdrawal | 绑定 exact revision、consumer/workspace、Recall 或 Replay 目的；每次使用重新向 owner 校验；支持冷撤销 | 是未来学习证据的资格控制。Recall 不授予 Replay，撤销也不表示参数 unlearning；本模块不训练模型 |

依据分别见 [store](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_store.rs)、[recovery](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_store_recovery.rs)、[production writer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/production_writer.rs)、[shadow advisory](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/shadow_advisory.rs)、[shared experience](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/shared_experience.rs)。更细的逐文件依据在 SOURCE_READ_NOTES.json。

## 2. F15-01：合法跨代恢复之后的普通 release/rollback 状态重放不完整

**状态：静态源码确认的功能缺陷；生产包装层可达；尚未实际复现或运行测试。**

`production_writer.rs:598–634` 显式终结过期 predecessor 并建立 successor；897–912 允许恢复 inherited queued receipt，922–934 允许在 predecessor fence 已 terminal 后跨代 reconcile。queued final-use 路径在 1328–1361 进入当前 fence 的 indeterminate 后，1457–1525 记录终局观察。local journal 的跨代权限检查仍在 `local_lease_outbox.rs:2338–2537`。这些是源码允许的正常调用链，不需要绕开 admission、授权或租约资格。

随后 `ProductionDurableWriter::release`（1125–1133）调用 lease release。其 `transition_lease` 在 BEGIN IMMEDIATE 中依次验证当前 active fence、完整 events/outbox 与 pairing，再在 1332 调用 unresolved guard。问题是 `ensure_no_unresolved_outcomes_except:4310–4355` 的 4325–4327 先删除所有旧代事件，然后才重放当前代事件。旧代 admitted 被删掉，当前代 indeterminate/reconcile 就成为这个局部状态机的首事件；`advance_outcome_state:4233–4237` 正确拒绝 non-admitted 起始，因此合法已完成恢复也可能在普通终结处被误判为 corrupt。

现有两个 production handoff 测试分别在 3560–3643 与 4072–4229，已经检查旧代过期、successor reconciliation 或一次 dispatch、状态/receipt/outbox 身份，但都在普通 release 之前结束。另一个 `production_cognitive_readback_tests.rs:213–279` 的 successor release 测试，是前代已经 settled/released、后代没有继承 outcome 事件的路径，不能覆盖这里的缺口。

**静态修复：** 完整重放全部已经验证的事件链，同时收集“至少一个事件带有当前 generation/token”的 occurrence 集合；最后仅对这个集合检查 Queued/Indeterminate，并原样保留已有 caller-specific exclusion。这样旧 admission 继续给状态机提供合法起点，未被 successor 触及的旧责任仍沿用原隔离边界，当前继承后仍未知的责任仍阻止普通 release/rollback。不新增 admission，不重写历史，不把未知解释为成功，不改 expiry/reconcile/final-use 权限。

交付 `PROPOSED_LEASE_TERMINALIZATION.patch` 和两个 PROPOSED 完整文件。生产变化只在 guard；测试变化补充 inherited StillIndeterminate 必须阻止 release，以及两种 handoff settled 后 release 成功的断言。逐句证明、兼容性前提与 ROOT 验证方案在 `LEASE_TERMINALIZATION_REVIEW_ZH.md`。

依据：[完整链与 guard](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/local_lease_outbox.rs#L1297-L1351)、[状态机与先过滤问题](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/local_lease_outbox.rs#L4215-L4355)、[已有 takeover 测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/production_writer.rs#L3560-L3643)。

## 3. F15-02：恢复代发布与 federation 固定文件消费者尚未对齐

**状态：静态集成不一致已确认；实际用户配置和部署状态未观察，未提供自动修补。**

`cognitive_store_recovery.rs:161–269` 恢复后保留原文件，并向新的 generation 发布 active pointer；`cognitive_store.rs:1547–1689` 有对应 resolver/publisher。但 federation 的固定数据库名位于 `cognitive_federation.rs:38,575`，capability 在 762–812 保留 pool，940–957 复用该 pool。它不能仅凭这些路径自动获得新的 active generation。因此“owner 恢复后默认 open 能进入新代”不能推出“现有 federation capability 也已读取新代”。

后续需要一个显式代切换合同：owner 的 active generation 身份进入 capability 绑定，在实际使用边界比对；旧代 capability 失效后通过正常 owner 资格路径重新取得新代读取资格。不能静默把一个旧授权/旧 cut 替换成任意新文件。当前 feature 默认关闭和 ROOT 正在验证的 façade 提案均不应被写成这条接线已经部署。

依据：[federation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_federation.rs#L548-L589)、[恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_store_recovery.rs#L161-L269)。

## 4. F15-03：目标当前缺席与终局 NotApplied 需要分开

**状态：源码中的语义推断缺少独立终止前提；不据此声称实际并发故障已发生。**

`production_cognitive_source_target.rs:243–291` 观察到 exact row 时返回 Applied；没有同一 source identity 的行时在 283 返回 NotApplied。该 observation 经 418–442 映射进入 target trait，`production_writer.rs:993–998` 会将它记录为终局 rejection。观察函数本身没有给出该 operation 的 durable negative tombstone、已完成的拒绝回执或明确的无在途写入 fence；“此快照尚无行”本身不足以证明未来不再提交。

这与 target 正常 dispatch 内部在 BEGIN IMMEDIATE 中发现 predecessor CAS 不匹配而同步返回 NotApplied（379–389）不同；后者是一次具体调用的确定性拒绝。现有 `production_cognitive_source_target_tests.rs` 覆盖重复语义、同步 predecessor mismatch 后观察、实际提交后 lost ACK 的正向恢复，未证明独立观察时的负终局条件。

建议先补明确合同：只有已有 durable negative terminal evidence 或已证明的 operation quiescence 才能给 terminal NotApplied；否则 empty-row observation 保留 Indeterminate/Unavailable。修复必须继续遵守当前 owner/fence/operation 身份校验，不能通过复发 dispatch 去确认。此项未放进 F15-01 的局部补丁，避免混合终局政策变更。

依据：[source target](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/production_cognitive_source_target.rs#L243-L291)、[observer 消费](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/production_writer.rs#L981-L1010)、[已有测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/production_cognitive_source_target_tests.rs#L264-L409)。

## 5. F15-04：H7 与 NDU 的下一段工作是明确接线，不是去掉 guard

`h7_feedback.rs:944–1024` 的统计量是 clipped self-normalized importance weighted reward，输入 propensity/support 由调用方提供；它不是 NDU 递归价值、真实 sampling law 证明、ESS 或置信区间。其全 retained record 都要求 in_support，因而 coverage 在这个已过滤样本内不能证明数据外动作覆盖。H7 artifact/reload 也不包含已训练神经参数的证据。

`h7_trajectory_store.rs:252–265` 和 `cognitive_store_tests.rs:482–588` 明确把 durable profile 限定为 typed turn_start/terminal，拒绝 Feedback/propensity/support/非零 reward。要接入用户原目标，应另建有版本的真实反馈生产与消费合同：绑定实际策略/encoder/decoder 版本、实际被执行动作及其 law、transition/terminal evidence、utility/cost 的时间单位、是否允许 Replay 的 owner 授权，并由训练器消费。当前 guard 不能因“想要训练”而被删除。

本批看见可复用的 state/evidence/operation 管理基础，但没有 raw text/audio/image/video encoder 调用→生成 forward 状态→多输出动态策略→NDU backward/adjoint→权重更新的实际全链。source_support_digest、snapshot/model/encoder digest 字段可用于将来绑定，却不是这些模型运算已经发生的证据。该边界与 ROOT 另行取得的有限数值实验结果互不替代。

依据：[feedback 统计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/h7_feedback.rs#L944-L1024)、[durable profile](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/h7_trajectory_store.rs#L235-L270)、[schema 明确拒绝 feedback 的测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-memory/src/cognitive_store_tests.rs#L482-L588)。

## 6. 保留而不夸大的待核事项

1. `local_lease_outbox.rs:3882–3889` 的 operation ledger 校验对每个 operation 扫描 event/outbox Vec 并查询历史，源码最坏工作量具有 O(O×(E+B)) 部分。100,000 行 cap 不是线性冷启动耗时证明；本批未测性能。
2. lease/compact/logical-turn 的读取 cap 与写入处未见同型显式 cap。此结论尚需 migrations 约束全文确认，不能在没读 schema 前宣布可写出不可读状态。NEXT_SCOPE_PLAN 固定 16 个 migration 加相关测试与合同，零预先语义信用。
3. `operation_claims.rs:422–467` 只显示 latest claim 解析，不能借此宣称完整 claim 历史已按语义重放。该边界需对 schema 与独立测试核对。
4. local compact hooks 把多类 executor error 收敛到 TargetRejected；是否可能包含不确定 commit 必须结合事务/错误合同进一步核实。未给事故或数据丢失结论。
5. `memory_admission.rs` evidence constructor 的 256 字节输入上限小于 candidate 文本允许范围；公开 digest 字段不构成语义真实性证明。暂列接口一致性审阅，不用手工绕开 constructor 作为解决办法。
6. `cognitive_store_tests.rs:435–480` 的 KG crash matrix 是 ignored qualification；`cognitive_store_bootstrap_crash_tests.rs` 两个 crash tests 则未标 ignored，但 child wait 无本地 deadline。任何测试已运行的结论都须实际 runner 回执。
7. `recall.rs:132–138,1001–1033` 明确延后 context-window 比例限制；token_count 是输入，不是本函数证明的 tokenizer 数。下游 attachment 才能结合实际模型窗口做最终预算。

这些事项不进入本批最小生产补丁，也不把原源码测试中的故障注入片段当成已执行实验。

## 7. 交付与下一步

- 原源码全部精确保全；PROPOSED 是单独候选，没有覆盖固定树文件。
- 静态 patch 2 路径，生产 guard 1 处，扩展既有 takeover 测试 2 个；没有 Cargo 依赖、SQL migration、feature/default、授权 profile 或资源限制变化。
- 构建须遵循当前 AGENTS：`just fmt`，Rust tests 通过 `just test`。本批没有执行项目、测试、AST/import、H、模型或 Git ref；也没有可引用的实际 Rust/just/bazel 构建成功回执。若 ROOT 合并其他批的依赖变动，需按其独立范围完成 `just bazel-lock-update` 并包含 MODULE.bazel.lock。
- 本地只读资料没有提供可确认的完整可执行 Rust checkout；Library 保存的是固定源快照与提案前置件，不能把它当作完整 workspace。
- 下一批固定 50 个未读路径：16 个 memory migration、33 个剩余 memory test/support 源、TERMINAL_RECONCILIATION.md。仅准备索引，不预先计覆盖。

完整逐文件结论在 SOURCE_READ_NOTES.json，覆盖合并和未读分类在 CURRENT_COVERAGE.json，补丁的可审前后镜像在 PROPOSED_PATCH_IMAGES.json 与 PROPOSED/，最终 immutable Git 正常全文读回记录在 GIT_READBACK_EVIDENCE.json。发布和运行仍由 ROOT 唯一执行。
