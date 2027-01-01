# Retrieval 候选去重与单一集成基线审阅 V1

## 结论与状态

采用**已发表的 shared R0 七文件与 history R0 五文件**作为唯一的后续组合源码基线，保留我方 V1R1 为审阅历史，只移植有明确差额的回归义务。root 已接受此方向。两套 history 生产方法完全相同；两套 shared 生产 API、共享 owner 和配置条件相同，差别主要在锁内工作量、说明和两个新配置错误消息。没有必要维护两份同名生产定义。

这不是一个已经创建的合并提交。固定 shared head 为 `f011f614ad0b60f0bea0e71ac86bfcc0fab27747`，固定 history head 为 `efb0264b69a792a16ed1e86c64c652ae34dbe606`。固定 compare 返回 diverged、ahead 1／behind 1，共同 base 为 `8baf4a9d8d9867770b44947a9149796a4412a8d6`。**任意一个 head 单独都不能被当成两项已集成。** compare 返回的五个 history 文件是 merge-base→head 的差分，不能误解为 f011→efb 的完整直接差分。

本轮为 SOURCE_ONLY：0 Rust 编译、0 formatter、0 测试执行、0 Owner/Provider/H、0 Git 写入/合并/PR 修改。读取使用完整固定 SHA，不采用可变 PR head。root 另做的我方补丁隔离 git apply --check/apply 成功与上游已保存的 source application 只说明补丁文本可应用，不替代 Rust 验证。

[12 份上游完整正文及 pins](https://chatgpt.com/space/page_63bdd2b3cfc0819180acc04810b60d25) 共 185,120 B；加 manifest 共 13 个 envelopes，均已 readback 逐字及 SHA-256 核同。[我方 shared V1R1](https://chatgpt.com/space/page_a5a1fabf2bbc8191891ad65dd21ccfea) 与[我方 history V1R1](https://chatgpt.com/space/page_09b613d0c8808191b09d0be99140b618) 保留，不覆写。

## 1. 原始来源与机械核对范围

完整取得两个固定 commit 的 diff 和每份文件全文，并重新计算 UTF-8 字节长度与 SHA-256；Git blob ID 以固定 ref 的 GitHub 原响应记录。另固定读取两 head 的 AGENTS、各自 Cargo.toml，以及 shared head 的 intuition_policy.rs、cognitive_context_core.rs：AGENTS 两份与原 0e2 相同；两个 Cargo 与各自原件相同；后两核心文件与 0e2 全文相同。

使用保留的 0e2 原正文逐 hunk 做纯 JavaScript 文本重建，核上下文、旧/新行计数与完整最终正文；12/12 均与对应固定 Git 正文相同。三个新文件按 commit 的空 preimage hunk 校验。这是源码字节一致性核对，不是 git apply 运行、更不是测试执行。完整结果及机械 helper 原文随本报告保存。

两组修改路径不相交：shared 七件在 hepta-agentd；history 五件在 hepta-learning-ledger。它们形成明确的 12 路径组合 roster，尚不是实际 tree 或发布结果。本报告不将其他未读取路径或整套 CI 纳入已审范围。

## 2. shared writer：生产差异

### 2.1 sink 的结果与锁范围

上游 sink 为 4,212 B／SHA-256 `b3ec4a496f96801b2cb6868c0aa7ebf7c8cdc4fa4b3d221c7a68be6ad5fe9265`；我方 R1 为 4,306 B／`034924420575cfee44b1bfa9947154915d2dd47b2516a7a4776a8be703e162d3`。

两者都把原 writer 移交给既有 IntuitionPolicyLearningSink，或用内部 from_shared 保存原 Arc；不另开 writer、不增加第二把 Mutex。原 identity 域、episode/record 派生、bridge 参数、append_retrieval_assignment_current 和旧成功 receipt 都相同。

上游在取得锁前拆出 RetrievalAssignment；with_writer 内只调用原 append，释放 guard 后再把内层原错误转 String。我方在 guard 内做 enum 拆分和错误 Display。当前固定 bridge 只会成功返回 RetrievalAssignment，因此有效输入上的事件/回执语义相同；不能扩展为所有假设未来 bridge 变体和 poison 同时出现时的错误优先级也相同。上游减少该 guard 内非写入工作，但没有测量结果，不能据此宣称吞吐提升。

两者仍会把 receipt-bearing ProductionLedgerError 转成 String。上游没有解决 typed carrier；原 core 仍在成功时丢弃 receipt，失败时合并 join/append 错误。[固定上游 sink](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/src/cognitive_retrieval_learning.rs)

### 2.2 bootstrap 与配置

两者 retrieval_learning_for 都先 require_identity，再要求 policy host 与 learning 是同一实例，最后 Arc::clone 原 learning。差别仅 Rustdoc、import 与全限定类型写法。[固定 bootstrap](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/src/shared_terminal_process_bootstrap.rs)

两者显式 opt-in builder 同样要求 current retrieval context 已配置、不能已有 retrieval sink、必须已有 process bootstrap；两方向旧 standalone/shared 排斥仍在。只有新方法两个拒绝消息不同：

| 条件 | 我方 V1R1 | 上游固定 R0 |
|---|---|---|
| 无 current context | shared retrieval learning requires a configured current retrieval context | retrieval learning requires a configured current retrieval context |
| 无 process bootstrap | shared retrieval learning requires the process bootstrap | configure the shared process owner before retrieval learning |

均返回原 AgentdError::Invalid。选择上游后，新方法的测试消息随上游固定正文，不把我方未合入的消息强行变成兼容前件。已有独立入口的旧消息和行为不改。[固定 config](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/src/config.rs)

shared_terminal_process_bootstrap_tests.rs 两份全文相同，8,822 B／`c64fdd6e20c6c49f84ec61b198a7b94cc60e4c0f65c5f829e063e77db67464c6`，无需重复引入。

### 2.3 测试依赖更正

固定 Agentd Cargo.toml 没有 pretty_assertions direct/dev 依赖。root 已把我方两处新导入更正为 std::assert_eq，并保存旧候选。上游 Agentd 新测试同样用 std::assert_eq；选择上游不会再次引入这个已确认的依赖问题。Ledger crate 原本声明 pretty_assertions，history 测试使用它不属于同一问题。这只来自固定 Cargo/源码，仍没有编译通过记录。

## 3. shared 测试互补

双方保留原八个具名测试：五个 retrieval sink 测试与三个 bootstrap 测试。双方各有六个新增测试函数，但内容分配不同；数量是源码 roster，不是运行通过数或科学样本数。

- **上游更完整的关闭重开。** 明确 drop handle、State、config、sink、context、Memory，检查 Weak host/sink/memory 无强引用，然后用原实际 ACK 更新 fixture 保留 floor，重开原 Ledger，并重新打开原 SQLite Memory读取内容。我方原大测试只明确核 adapter 释放与 Ledger 重开，Memory 仍在本进程。保留上游版本；它仍是正常关闭重开软件用例，不是崩溃/断电恢复。
- **上游签名写入夹具。** sink 新测试在原 shared writer 上插入既有签名 Decision fixture，再核旧 assignment 幂等回执、历史及 Ledger/Witness 字节不变。无需复制我方两个 retrieval adapter 交错的同义测试。签名与 Decision 是原软件 fixture，不是新真实 Observer 或效用证据。
- **真实 witness 失败互补。** 上游核实际 readonly witness 失败后记录仍在、frontier 不可读、同请求再次调用拒绝，随后原 owner handle 可读同一 snapshot。我方另核不同新 request 也拒绝、Ledger/Witness 字节不变。后续可在上游现有失败测试补新身份拒绝与字节比较，不复制第二套 owner 生命周期。
- **Mutex poison 差额。** 我方 catch_unwind 测试 poison 原共享锁，并核精确 legacy lock 字符串；上游新测试没有。它与 readonly witness poison 不同，应保留为后续一个窄测试。
- **currentness 撤回差额。** 我方在已发出 context 后让 CurrentMemoryRetrievalContext fixture 明确拒绝，核原 FinalUse revalidation 和下一 read 均拒绝、学习 snapshot 不增。这是软件 currentness source 撤回，不是真实 signer/权限系统撤销。后续移植到上游本地 Memory/shared writer fixture，生产不加开关。
- **source drift 差额。** 上游在第二次 current() 回调里 append SQLite source，覆盖 await provider 后、learning append 前的原 cut 复查失败，核两学习文件不变。我方是在下一请求开始前先改变 source。两者边界不同；保留上游请求内 drift，后续可在撤回用例中保留一次请求前 stale-context 拒绝，不用一项概括全部。
- **配置/身份。** 双方五个拒绝场景与错 agent/generation/learning Arc 同义。我方精确匹配 Invalid 消息，上游多用 is_err。后续可在同一上游测试加强 variant 与已选消息断言，并补“配置 context+bootstrap 但未 opt-in 时 sink 为 None”，不新增重复场景。

双方主集成测试都在构造本地 State/owner 后直接调用 cognitive_context wrapper；不是一次真实 control socket CognitiveContext RPC，也不验证 typed carrier 穿过 State 提交后错误。这仍是下一切片的新增义务。[上游集成测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f011f614ad0b60f0bea0e71ac86bfcc0fab27747/codex-rs/hepta-agentd/src/shared_terminal_retrieval_learning_tests.rs)

## 4. history：生产方法完全相同

两份 historical_retrieval_assignment 方法完整 1,215 B 全文相同，SHA-256 为 `0f29afe148fabf9ded83777cc41221fdf1d9fdf8e70ea8f40c3624fe8f1d81a1`；返回 struct 字段与 derives 相同。historical_append.rs 删除 Rustdoc 行后全文相同；差异只是说明。lib.rs 与 production.rs 全文相同。原 historical_append_tests.rs 只在新增子模块名称与路径不同。

两者先检查 expected ledger binding，再经过原 historical_record 的完整性/witness 门，之后检查类型与 episode，使用原完整 event 构造历史 receipt，返回 owned assignment、原 predecessor 和原 receipt。三条 Binding 错误消息也逐字相同：

- historical retrieval ledger binding
- historical retrieval type
- historical retrieval episode

均不 append、不推进 witness、不恢复当前许可。上游测试较宽地匹配 Binding(_) 不是生产错误消息不同。None 只代表本次可读观察未见；poison 不变成 None；允许的 lag-one 保留原历史状态，不提升成 ACK。[固定上游 history 方法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/efb0264b69a792a16ed1e86c64c652ae34dbe606/codex-rs/hepta-learning-ledger/src/historical_append.rs)

上游 historical_append.rs 是 15,343 B／`f7891ac05f95dba27f189b9bd9d3be89439d4531703c00eebb8a0b7ce14685eb`。下一 binding getter/typed 方案必须以这份选定正文为 preimage，不能继续套我方 b16570…文件整体覆盖。

## 5. history 测试差额与一个确定的覆盖弱点

双方各有四个新增 history 测试，原五个历史测试完整保留。共有范围包括：后续追加后原身份、正常关闭重开、binding/type/episode/缺席、poison 包括 missing、重开后 Ack 与合法 lag-one。上游使用实际 append_retrieval_assignment_current，并在首测保留已有 Decision/Outcome 后的非零 predecessor，这部分继续保留。

上游额外覆盖 canonical 输入处理与未曝光字段：context_exposed=false、published_context_digest=None、delivered 空。我方额外覆盖 512 个完整候选／16 selected/delivered 的返回，以及修改返回副本不改变历史。两者互补，不能因为各有四个函数就说覆盖相同。

上游 canonical 用例把三个候选倒序，但 selected 集合是 {0,2}。该集合在反转后不变，因此“只排序候选而未正确重映射 selected 身份”的错误实现也可能通过这一断言。这是测试覆盖不足，**不是本轮发现原生产 canonicalizer 错误**。保留其未曝光意图，只把 canonical selected 改为 {0,1}，反转输入对应 {2,1}，即可让错误重映射可被区分；delivered 仍为空。[固定测试全文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/efb0264b69a792a16ed1e86c64c652ae34dbe606/codex-rs/hepta-learning-ledger/src/historical_retrieval_tests.rs)

我方重复查询循环没有必要整段复制；上游已有原持久状态前后比较。应优先保留能区分不同错误实现的新增断言，避免八个高度重叠测试形成第二套 query 模块。

## 6. 本次最小补强与保留清单

root 已要求先收敛一项独立、可审的小切片：在选定的 12 路径组合上，**只修改上游 historical_retrieval_tests.rs**，生产 0 改动；shared 七文件和 history 其余四文件都逐字保留。

本次测试稿仅 +55/-1：

1. 上游首测增加 owned-copy 断言：修改一次查询返回副本的 support_digest 和 delivered 集合，确认它不同于 expected；重新查询仍完整等原 expected，Ledger/Witness/状态仍原样。原关闭重开断言继续存在。
2. 上游 canonical/未曝光测试使用非对称 selected 集合 canonical {0,1}、反转 incoming {2,1}；其他未曝光字段及查询断言不变。
3. 追加一个最大边界测试：512 个 digest、完整 legal 索引、16 selected/delivered，使用原 append_retrieval_assignment_current；历史返回与完整 assignment、原 predecessor=ZERO 和原 expected_history 一起比较，并核原持久状态不变。没有把它投影成 Snapshot/wire，也不把单条边界记录叫性能实验。

四个上游具名 history 测试全部保留，新增一个测试函数；原两项冲突/poison 测试正文不改。不添加依赖、helper、生产 API 或第二 history 子模块。候选全文为 11,725 B／SHA-256 `82f5cc6f6c97e7bb8beb1ec422d19be029a17a79758e09297b7f658ba91b79f0`。本轮只形成源码和静态差分，没有编译、format 或运行这些断言。

第3节 shared poison/currentness 撤回等补充义务仍保留在后续清单，**本次不顺手扩展到 shared 测试**。此边界既保留上游全部既有覆盖，也使 root 能先审最小三项补强。

## 7. typed carrier 的准确后续 preimage

[原 typed 设计 V0](https://chatgpt.com/space/page_b1724958ee8c8191b2e6bdc4dcea0627) 保留，不改其历史版本。该设计的原 b16570…history preimage 与 03492442…sink preimage 在本次单一选择后必须明确替换为：

- shared sink：4,212 B／`b3ec4a496f96801b2cb6868c0aa7ebf7c8cdc4fa4b3d221c7a68be6ad5fe9265`。
- history module：15,343 B／`f7891ac05f95dba27f189b9bd9d3be89439d4531703c00eebb8a0b7ce14685eb`。
- IntuitionPolicyLearningSink 原文件仍 45,847 B／`cbe97ed31ecf6a3d9da72f8c0903b9bb4793f3683cae7e6dccfa114cad1c57c7`。
- core 原文件仍 28,223 B／`59003660f96603ac9d416e89fddf12ff5596155661e9f94a795ab36284f91a9d`。

下一步先形成最小原 binding getter／typed sink，不一次改整个 State dispatch。必须保留原 with_writer、原 error 对象及 AppendReceipt，核同一借用内 binding 后 append；旧 String 投影精确兼容。Weak 只表示进程内同一个 owner allocation，不证明磁盘身份、不延长强引用生命周期、不让冷重开的新 Arc 获得旧 intent 提交许可。

后续跨层 carrier 必须先保存 intent，再启动原 worker；取得返回后在后续 await/错误投影前保存原完整结果。caller-owned slot 应位于可取消 future 之外；取消时即便 worker 已完成，若等待方未取回返回，仍只能标 Unresolved。worker 为完成原调用持有的强 Arc 不会因历史 intent 使用 Weak 而自动释放。不得以丢 JoinHandle 或 Pin<&mut Future> 假装已销毁目标 future。

生产代码不会因有历史 query 就自动恢复当前许可。append 错误的 ACK 未确认不等于恢复后一定观察到 lag-one；其他原 ProductionLedgerError 也不能一概归为无提交。assignment.context_exposed 不证明 socket、客户端或模型已获得上下文。

## 8. 源码发布、工程门与仍开放的范围

当前新增目录只是源码证据包与 overlay，**不是完整仓库 checkout，也没有应用到研究分支**。基线 manifest 对每条路径标明来自 f011 或 efb；两兄弟 commit 的共同 base 与组合关系单列。该组合可以由 root 在明确分支/原工程输入上整合，不能将本目录存在称为已发布。

原 AGENTS 与 Cargo 约束保持。后续仍须按实际完整工程输入运行原 just fmt 和对应 crate 测试；若 source-only 差分通过机械应用，也不跳过这些门。本轮没有使用不存在的本地 Rust 工具，没有借用其他资格、云 unknown、旧 E08/RunStart 或拒绝路径。

没有声称解决：真实 CLI 的 retrieval producer、外部 ACK/跨层 wire、原始 request 的持久恢复、assignment/run lineage、独立效用 producer、自然任务收益和系统吞吐。此 12 路径候选本身不修改 native_cli_shared_learning；不据此推断仓库其他路径永远未变，也不把本地 fixture 的签名/currentness 数据等同真实生产观察。

本次完成的是候选去重、单一固定 preimage 的选择与三项有意义的测试补强源码。后续每个生产或执行结论仍按来源、实际工具终态和完整原件分别验收。
