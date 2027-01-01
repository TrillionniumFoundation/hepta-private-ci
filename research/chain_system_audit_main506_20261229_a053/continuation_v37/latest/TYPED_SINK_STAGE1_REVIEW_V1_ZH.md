# Retrieval typed sink 第一切片：固定组合来源、完整原回执与错误载体（SOURCE_ONLY）

## 1. 当前交付与结论

本交付形成六个 Rust 文件的最小增量：四个生产文件及两个测试文件，总计 **+366 / −4**。新增的独立生产模块为 121 行，回归测试模块为 189 行。源码覆盖：只读 ledger binding getter、原共享 owner 在构造时保存 binding、canonical intent、保留完整原错误与 receipt 的 outcome，以及原 String API 的显式兼容投影。

**这是可审阅的 SOURCE_ONLY 候选，尚无 Rust 编译、格式化、测试或普通产品执行结果。** 已完成的 36 项机械核对只检查文本、原字节及补丁逐 hunk 重建，不是 Rust AST、类型检查或科学实验。这里没有将此前 git apply、其他研究资格或保存的旧运行算作本次通过。

第一切片仅将 typed 结果保存到 sink 内部返回边界。现有 core 仍调用兼容 API，仍会丢弃成功 receipt，并把错误映射成 RetrievalLearningUnavailable；wrapper 和 State 的后置拒绝也尚未携带 typed outcome。因此它为后续接线提供准确载体，**不闭合普通请求的端到端 ACK／取消恢复问题**。这些实际调用点以固定全文和行定位保存在 CALLSITES_V1.json。

固定来源：

- shared writer：[`f011f614ad0b60f0bea0e71ac86bfcc0fab27747`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f011f614ad0b60f0bea0e71ac86bfcc0fab27747)。
- historical query：[`efb0264b69a792a16ed1e86c64c652ae34dbe606`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/efb0264b69a792a16ed1e86c64c652ae34dbe606)。
- 二者是兄弟提交，不是 shared → history 的父子链；按既定七路径与五路径组合。已有完整组合及差异说明见[单一基线与历史测试补强](https://chatgpt.com/space/page_28e8de194290819191c7cff12b1464e6)。

前一包的 historical_retrieval_tests.rs 补强版本继续原样保留：11,725 B，SHA256 `82f5cc6f6c97e7bb8beb1ec422d19be029a17a79758e09297b7f658ba91b79f0`。本次没有重新修改其 512 候选、owned-copy 或非对称 selected 断言。

## 2. 逐文件最小变化

| 文件 | 本次变化 | 增删 |
|---|---|---:|
| hepta-learning-ledger/src/historical_append.rs | 新增 copy-only ledger_binding_digest；原 historical query 正文完全保留 | +7 / 0 |
| hepta-agentd/src/intuition_policy.rs | 原 LearningSink 私有 binding 字段、构造时读取原 writer、只读 getter | +7 / 0 |
| hepta-agentd/src/cognitive_retrieval_learning.rs | 抽出同一 canonical prepare；原入口立即调用 append_prepared 后投影回旧返回类型 | +39 / −4 |
| hepta-agentd/src/cognitive_retrieval_learning_typed.rs | 新增 intent、failure、outcome、原 writer 的同步提交路径 | +121 / 0 |
| hepta-agentd/src/cognitive_retrieval_learning_tests.rs | 原七个具名测试逐字保留，只附加三行测试模块声明 | +3 / 0 |
| hepta-agentd/src/cognitive_retrieval_learning_typed_tests.rs | 四个基于原文件／原共享 writer 的回归源码 | +189 / 0 |

以上路径均以 codex-rs/ 开始；完整 before/after 字节、SHA256、旧文件是否存在及新文件状态在 BEFORE_AFTER_V1.json。完整 patch 为 TYPED_SINK_STAGE1_V1.patch。新文件明确使用 new-file hunk，空串 SHA 只表示“无旧正文”，不会把原来不存在的路径说成已存在的空文件。

现有 intuition_policy.rs 已超过建议模块长度。本次在那里只增加原类型必须持有的私有字段、构造时获取及五行 getter；完整新行为均放在独立模块，未向该大文件加入另一套 dispatch 或异步流程。这是对其七行变化的具体理由。原 [AGENTS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/AGENTS.md) 仍适用，原 just 工程门仍需后续完成。

## 3. 类型及身份合同

### 3.1 只读 binding 不授予使用许可

LedgerWriter::ledger_binding_digest 直接复制原 backend.binding()。它不访问文件、不推进 witness，也不验证当前 readiness、最新授权或文件路径／inode。原 IntuitionPolicyLearningSink 在消费该 writer 的构造函数中保存一次这个 binding；其 getter 不锁 mutex，即使 mutex 已 poisoned 仍可取回原身份。真正提交时仍在原 with_writer 借用内重新比较 writer 的 binding。[原 backend 和 writer 定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/efb0264b69a792a16ed1e86c64c652ae34dbe606/codex-rs/hepta-learning-ledger/src/production.rs)

Intent 保存：

- 原 AgentId、body_generation、request_id；
- 原 ledger binding；
- 原桥生成的完整 RetrievalAssignmentFact；
- 指向原 IntuitionPolicyLearningSink 分配实例的 Weak。

Weak::ptr_eq 比较的是同一进程内共享 writer 的分配身份。它不会恢复一个已经关闭的 writer，不会把同路径冷重开的新对象认作旧对象，也不证明路径、文件身份或 AgentId 当前授权。名为 OwnerMismatch 的分支仅表示共享 writer 分配不同，不应解释成对 AgentId 的独立认证。Weak 不增加该 owner 的 strong count；其中保留的 assignment 只是原请求事实，不是新的使用 grant。

### 3.2 Prepare 保持原 canonical 构造

prepare_append_with_delivery_policy 原样保留旧 episode ID、record ID、assignment 输入与桥调用。机械比较确认该连续源码片段 1,438 B 逐字相同。它完成后才把完整 assignment 与原身份装入 Arc；准备阶段不借用 writer、不 append，也不产生独立历史证据。

原 delivered candidates、context_exposed、published_context_digest、downstream_policy_digest、delivery_propensity 及 DENY_ALL 等原语义均未改。它们不因被放入 intent 就变成外部 Provider 已实际消费 context 的证明。[原 assignment 桥](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/efb0264b69a792a16ed1e86c64c652ae34dbe606/codex-rs/hepta-learning-ledger/src/retrieval_assignment.rs)

### 3.3 Append 只进入原共享借用一次

append_prepared 先比较 Weak 分配身份；不匹配时原 intent 随 outcome 返回。匹配时只调用一次原 with_writer：

1. 在该同步借用内比较实际 writer binding 与 intent 的原 binding；
2. 不匹配即返回 WriterBindingMismatch；
3. 匹配后调用原 append_retrieval_assignment_current，传入原 canonical assignment 的 clone；
4. 完整保存原 Result；之后释放原 mutex，再构造／返回 outcome。

原 with_writer 方法全文不变，不添加第二把锁、第二 writer、后台重试或 await。getter 和 append 的 binding 检查与提交发生在同一个借用里，避免在两个借用之间形成新替换窗口。但这一身份检查本身仍不构成当前 FinalUse、generation、expiry、revocation 或 source-currentness 验收；既有调用者必须继续遵守原产品门。[原 shared owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/src/intuition_policy.rs)

## 4. 返回错误与持久事实严格分开

| 当前返回 | 本次载体保留什么 | 不得推断什么 |
|---|---|---|
| prepare 的原 String 错误 | 原 ID／canonical bridge 的拒绝 | 不评价更早相同文字身份的请求 |
| OwnerMismatch | 原 intent；本调用尚未借用 writer | 不表示历史无提交，不允许自动重试 |
| WriterBindingMismatch | 原 intent；本调用在原借用内未进入 append | 不证明该账本从未写入，不授予新许可 |
| WriterUnavailable | 完整原 AgentdIntuitionPolicyError；当前来源是 LearningLockPoisoned | 不表示被 poison 前没有提交 |
| Ledger(error) | 完整原 ProductionLedgerError，保留所有 variant 和字段 | 普通 Err 不能归类为“没有提交” |
| IndeterminateAfterLedgerCommit | 原 AppendReceipt 和原 witness_error 同时保存 | 不等于客户端 ACK，也不保证 witness sync 成功 |
| Ok(receipt) | 原 Appended 或 IdempotentReplay receipt | 不代表 context 已到外部模型、自然效用改善或当前授权 |

原 commit 先执行 backend.append，再检查 frontier／sequence，并尝试 witness.advance；因此不仅显式 IndeterminateAfterLedgerCommit，其他后续错误也不能被笼统解释为“无提交”。本切片保留完整 error，而没有新增一个错误地把所有 Err 计成未提交的 bool。[原 commit 与 ProductionLedgerError](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/efb0264b69a792a16ed1e86c64c652ae34dbe606/codex-rs/hepta-learning-ledger/src/production.rs)

成功 append 与 witness 确认、客户端 ACK、原始授权使用是不同事实。历史查询仍使用原方法：None 是当次未观察到，poison 是 Unavailable；它不推进 witness，不把历史状态转成当前使用许可。本次没有在 typed sink 内自动调用 history 或重写一个 recovery owner。[固定 historical query](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/efb0264b69a792a16ed1e86c64c652ae34dbe606/codex-rs/hepta-learning-ledger/src/historical_append.rs)

### 兼容投影的边界

原 new(writer)、from_shared、append_with_delivery_policy 签名保持。旧入口现在同步调用 prepare → append_prepared → into_legacy_result；后者是一个明确有损的兼容边界：

- 锁错误继续使用原字符串 retrieval learning ledger writer lock poisoned；
- ledger 错误继续使用完整原 ProductionLedgerError 的 Display，而不是 AgentdIntuitionPolicyError::code；
- 原成功 receipt 仍返回给旧调用者；
- intent 在此显式释放，不声称旧调用者已获得新的 recovery carrier。

新增的两个身份拒绝有独立字符串，不与现有错误混用。正常旧入口自己准备、立即使用同一 owner，所以不会凭空引入其他 owner 的 intent。若内部代码替换了同一 owner 中的 writer 并改变 binding，新的检查会明确拒绝；该字段固定于构造时，不随替换悄悄改变身份。

## 5. 四个有意义的回归源码，执行数为零

1. **准备只读、成功 receipt 完整及旧入口精确重放。** 使用原 standalone sink fixture。准备前后比较 ledger/witness 全字节及 owner strong count；提交后比较整份 RetrievalAssignmentFact 和完整 AppendReceipt，再通过旧入口验证同身份 replay 不改文件字节。它覆盖 new(writer) 兼容路径，不新增另一 writer。
2. **同 owner／binding 拒绝及原无效 delivery。** 仅在 descendant test 的私有 intent 上构造空 Weak 或不同 binding；检查原文件与空 snapshot 不变。另将 delivered candidate 的 revision 改为原选集之外的值，要求原 canonical bridge 拒绝。这里的私有字段修改不是对外可提交的凭证或生产授权方式。
3. **实际 mutex poison 与旧字符串兼容。** 在原 with_writer 闭包内触发测试 panic，以 catch_unwind 捕获，使原 mutex 确实 poisoned；检查完整 typed error、原 intent 与旧字符串投影，文件保持原字节。该回归依赖正常 test unwind 行为，候选不改变生产 panic 配置。
4. **原 read-only witness 造成实际写后确认失败。** 复用原共享 runtime fixture 的 ReadOnly witness 和原 learning Arc；不调用 Fixture::start 或 Owner::run。通过一次 spawn_blocking 返回拥有原字段的 outcome，以便将来编译时验证所需的 Send/'static 边界。核对原 ledger record、完整 receipt、原 witness_error；history 应明确返回 poisoned error；ledger 字节改变而 witness 不变；后续新身份追加仍拒绝且不再改字节。最后确认旧投影等于原 error.to_string。

第四项是“worker 已返回”的源码用例，不是 future 取消测试，不模拟生产 ACK，不检查真实外部 Provider。这里没有通过删错误、重开 writer 或自动 retry 来制造通过。原 [fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/src/shared_terminal_runtime_test_support.rs) 与 [只读 witness 构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/src/native_terminal_owners_test_support.rs) 全文随包保存。

新测试使用 std::assert_eq。固定 Agentd Cargo.toml 没有 pretty_assertions direct/dev 依赖；这保留 root 已纠正的构建依赖边界，不为了断言增加 Cargo 依赖。Tokio 的既有 rt-multi-thread 与宏等特性已经存在；这只能支持依赖来源核对，不能替代编译。[固定 Cargo.toml](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/Cargo.toml)

## 6. 构建输入与静态证据的范围

本包完整保存 33 份特定原文件正文及 Git blob／SHA256，对应 SOURCE_INDEX_V1.json。它是本切片审阅来源集合，**不是整个 Rust workspace 的完整构建依赖闭包**。新增模块用已有显式 path module 形式；固定 Agentd BUILD.bazel 调用默认 codex_rust_crate，其 defs.bzl 的 lib_srcs 使用 src/**/*.rs，已有资格目标也用该 glob。没有新增 include_str/include_bytes、外部数据、crate、Cargo 依赖或 Bazel compile_data。[BUILD.bazel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/BUILD.bazel)；[defs.bzl](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/defs.bzl)。

36 项机械检查确认：六文件逐 hunk 重建后全文相等；全部 declared bytes/SHA 相等；原 new/from_shared/with_writer/trust_digest、原 history query 及原 canonical 构造片段保留；原七个 sink 测试保持；新增四个具名测试；本轮未触 core/wrapper/State、protocol、Cargo 或 RunStart 文件。该检查没有验证 Rust 的全部生命周期、auto traits、Clippy、跨平台文件行为或实际错误路径。

新增 Arc/Weak 操作和完整 assignment clone 有实际成本。clone 发生在原 mutex 内，可能增加持锁时间；canonical assignment 仍受原边界约束，但没有据此声称零成本或吞吐提升。若后续保留多个 intent，调用者还需界定保留数量与生存期；本切片不提供无限历史缓存。

## 7. 下一层的精确接线点与未闭合项

下一步只应围绕现有几个调用点增加小型 carrier，而不是复制整段 State dispatch：

- [cognitive_context_core.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/src/cognitive_context_core.rs)：原第 460 行附近 spawn_blocking 调旧 sink，第 473–475 行把 join 与 sink 错误映射为 RetrievalLearningUnavailable，并丢弃成功 receipt。后续需要在真正 dispatch 前向 caller-owned capture 保存 intent，并在 worker return 后、任何后续 await 前保存原 outcome。
- [cognitive_context.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/src/cognitive_context.rs)：第 140 行 core 返回后仍做 provider/ranker/current plan、owner cut 与 lease 检查。后置拒绝不能丢掉已产生的 append 事实，但所有拒绝条件仍必须生效。
- [state_control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/src/state_control.rs)：原 CognitiveContext 分支约第 253 行，wrapper await 约第 272 行，随后 refresh_generation/readiness。这里需要保留与业务响应独立的原结果；本包没有改该文件，也没有触碰其 RunStart 分支。
- [control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/src/control.rs)：业务 response 后还有序列化、write_all 与 shutdown。发送成功、调用方收到响应和 ledger commit 仍是不同观察；本次不新增 wire/schema。

future 取消时，必须由未来外层 caller 保留 capture，并真正丢弃被取消的 future；仅丢 JoinHandle 或 Pin<&mut> 不构成这一证据。worker 已完成但 join 尚未被消费也不能算“未提交”。本包没有声称解决这些义务，没有因此重试原请求。

实施准入仍须：根审当前完整 before/after；在可用环境按原 just fmt／scoped test 门验证类型和四个真实文件回归；保存失败与所有终态；再分别推进 core capture、wrapper 后置错误保留、State 小型接口及外部 ACK。当前本地工具缺失与旧运行拒绝边界不允许以另一任务资格替代。本任务的用户推进授权已明确；这里的限制是当前 SOURCE_ONLY 工作阶段及未取得的新工程结果，不是要求用户重新授权。

**交付界限：SOURCE_ONLY；Rust 编译 0、formatter 0、Rust 测试 0、Owner/Provider 执行 0、远端 job 0、Git 写入 0。** 原签名字节、授权姿态、generation/expiry/revocation、原预算、原 shared 配置 opt-in 与历史查询语义都保持；自然任务收益、assignment/run lineage、独立 utility producer 和端到端 ACK 仍开放。
