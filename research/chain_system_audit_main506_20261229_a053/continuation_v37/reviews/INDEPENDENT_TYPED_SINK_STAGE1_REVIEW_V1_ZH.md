# Retrieval typed sink 第一切片 V1：独立静态审阅

审阅者 `/root/latest_f1_scope`；日期按会话采用 2026-12-29，America/New_York。

## 1. 结论

**在本次固定 V1 的六个候选文件和具名原接口范围内，未发现确定的新增 Rust 可见性、borrow/move 或原错误丢失缺陷。发现一项具体回归覆盖弱点 TS1-T01：空 Weak 拒绝不能覆盖另一个仍活着、binding 相同的 writer allocation。当前生产 `Weak::ptr_eq` 实现拒绝该情形是正确的；建议只补这个有区分能力的测试场景。**

这是 SOURCE_ONLY 独立审阅。没有 Rust 编译、格式化、测试、Owner/Provider/H、候选导入或科学运行，也没有 Git 命令、远端发布或旧未知重放。源码可读与补丁可重建都不等于 Rust 工程门通过。根已另行安排 V1R1 窄测试稿；该新稿未包含在本报告的 V1 签核内。

新 03a 组合的 23 项原通过不能授予这个不同字节的候选。原 core/wrapper/State 接线没有在本切片实现；caller capture、取消后结果保留、外部 ACK 与持久恢复仍开放。

## 2. 固定对象与读取范围

实际目录是 `retrieval_typed_sink_stage1_v1_source_only/`，组合基线来自 shared `f011f614ad0b60f0bea0e71ac86bfcc0fab27747` 与 history `efb0264b69a792a16ed1e86c64c652ae34dbe606`，共同 base 为 `8baf4a9d8d9867770b44947a9149796a4412a8d6`。两个 head 是兄弟关系，不能把任何一个单独当作完整组合。

独立全文审阅了完整 patch、契约、六份候选、作者报告及具名来源。两份新模块先以完整新增 hunk 阅读，再与磁盘完整候选逐字核同；其他候选均全文按行读取。四份原 preimage 通过原文与完整 candidate/diff 对照核同，没有执行作者提供的机械 helper。其余原接口只读本目录范围 JSON 明列的部分，不声称 33 份原文件或全 workspace 全语义审完。

| 固定候选 | 字节数 | SHA256 |
|---|---:|---|
| cognitive_retrieval_learning.rs | 5,390 | `0ef75d5dbd3cfc2c288cf1285d0fdd99803887d826f96220a92af5ddbce25d17` |
| cognitive_retrieval_learning_typed.rs | 4,717 | `708f32d6fdf498623d28f855106849e3dfc9c777f97c9a501e469c3b26d1c2f5` |
| intuition_policy.rs | 46,121 | `5ee0d11873e6fd74b8070e3db4e8a02c65b3d14e48c02cff1ed7788b083ff8cb` |
| historical_append.rs | 15,613 | `373b06bfa8f87a66ef2423ae2b0d7634a49bf485ab6deabff66328663798efc8` |
| cognitive_retrieval_learning_tests.rs | 15,202 | `11c6180c6204acfa29952948eb675c7c466cfc30f9c2165edfa1ab4233a2956d` |
| cognitive_retrieval_learning_typed_tests.rs | 8,755 | `434ae1bd4dcbb52d21a2d12508fc6b511e55156f3f082d59eafb683bdeab2d2f` |

六候选合计 95,798 B。patch 为 19,193 B，SHA256 `812c229e99896c1faf351ecaab918e4dcead360dfa662a9895530e521771488e`；契约为 10,230 B，SHA256 `1185bf1aa239072d23b180ab452ba4163f64273b08ff42fd5757b7ba44fdd327`。

独立元数据核对得到：manifest 的 50 个成员均符合字节数/SHA256；来源索引的 33 个原文件还独立核同 Git blob；六份 patch 按原 hunk 字面重建均等于候选，合计 +366/-4。这些是文本及保管核对，不是六个程序测试或新的运行结果。

## 3. Rust 可见性、借用与拥有关系

### 3.1 模块路径与私有字段

`cognitive_retrieval_learning::typed` 是 `pub(crate)` 子模块，intent/failure/outcome 也限制在 crate 内。intent 字段为 `pub(super)`，可由父模块构造，并可被该父模块的 descendant unit tests 访问；普通 sibling consumer 只能取得已准备的 Arc 和只读 getter，不能通过这些字段直接改写 intent。

`append_prepared` 虽在子模块内为父类型定义实现，仍可访问父模块私有 `learning` 字段。`historical_append` 是 production 的子模块，其 getter 可读取父类型的 backend 并调用父模块的 binding 方法。crate 的原导出项包含 LedgerWriter、AppendReceipt、RetrievalAssignmentFact、ProductionLedgerError 和 AgentdIntuitionPolicyError；没有发现此次新引用的确定导出缺口。

新 tests 通过父测试模块导入原 helper，显式使用 `std::assert_eq`，没有再次引入未声明的 pretty_assertions。原 Cargo 包含 Tokio macros/rt-multi-thread 等依赖来源。固定 BUILD 默认通过 `src/**/*.rs` 收集源码；新模块没有 compile-time include 文件。该检查不等于实际 Cargo/Bazel 编译或所有 feature 组合通过。

### 3.2 binding 在 move 前复制

构造器先求值 `ledger_binding: writer.ledger_binding_digest()`，取得 owned/copy 的 Digest32，再将 writer move 到原 Mutex，没有让对 writer 的引用留在新对象中。新字段不改变原 `with_writer`：同步借用 guard，调用闭包，返回 owned T 后释放 guard。没有新增 mutex 或跨 await 保持的 guard。

getter 本身只委托原 backend binding；已读 Durable 的 binding_digest 是字段复制。原 Segmented 后端该 getter 的传递实现未在这包中重新全文审阅，因此本独审不把此 wrapper 的静读结论扩展成所有后端内部实现的全面审计。

### 3.3 闭包借用与原返回拥有关系

`append_prepared` 的闭包只在同步 `with_writer` 内借用 intent，复制/clone assignment 交给原 append；闭包返回后再把同一 Arc move 进 outcome。没有把 `MutexGuard`、`&mut LedgerWriter` 或 stack 引用装进返回值。

回归四把 owned sink Arc、intent Arc move 到 spawn_blocking，返回 owned outcome；测试中的 error 借用在 clone receipt、生成 error String 后不再使用，再消费 outcome，未见确定的悬挂借用或部分 move 再用问题。源中 receipt/assignment 的 Debug/Clone/Eq 定义与相应使用一致。

**不宣称已经证明所有传递类型满足 Send/Sync/'static。** 原错误枚举还引用多个外部 crate 类型，包不是完整依赖闭包；测试中的 spawn_blocking 将在真实编译时施加所需约束。契约 G3 的 compiler/type/lint 门应继续开放，不能把这里的静态阅读当成其通过证据。

## 4. intent、owner 和 binding 的精确边界

prepare 保持原 episode/record ID 与 canonical bridge 输入，存入完整 assignment、原 AgentId/body_generation/request_id、构造时 binding 和指向原 LearningSink 的 Weak。它不调用 with_writer，不 append；准备成功不是一次提交事实。

append 的身份检查分两步：先 `Weak::ptr_eq` 限定同一 LearningSink allocation，再在**同一锁内**比较实际 writer binding 并调用原 append。不存在 getter 与 append 分两次借用引入的新窗口。原 record identity、canonical bridge、幂等检查、predecessor 与 witness 路径未被替换。

这个 intent **可以**通过 Arc clone 转交给另一任务，或交给共用同一 LearningSink Arc 的另一个 adapter；这是对同一原 writer 的进程内转交。它不是单次使用 token：调用者可以保留 Arc，原 ledger 幂等逻辑仍决定后续同身份调用的结果。该事实不能被解释成未知任务自动重试许可。

不同活跃 allocation 即使 binding、AgentId 和路径文字相同，现有 ptr_eq 也拒绝；冷重开产生的新 allocation 不被旧 Weak 认作原对象。Weak 不增加 owner strong count，不证明磁盘对象或 inode，也不独立认证 AgentId。已有内部 `with_writer` 权限仍属于可信 owner 模块边界；若可信代码整体替换其内部 writer，新检查只比较实际 binding，不能识别具有相同 binding 的任意替换物理文件。这不是新授权保证，也不是当前补丁新增的替换路径。

普通 crate 外部无法调用该 crate-private prepare/append_prepared，也不能构造 intent 字段。父模块及 descendant tests 仍可改写私有数据，正如负例回归所做；这不代表面对任意同 crate 恶意源码的不可伪造性。outcome 字段为 pub(crate)，同 crate 可信代码可自行构造或改写它，因此类型本身也不是认证凭证。当前 sink 返回值的原件保留来自具体构造路径，不应仅凭一个同名结构体就信任外部提交事实。

AgentId、generation、context_exposed 和 delivery 数据只是原 canonical caller 输入；新类型没有执行当前 currentness、FinalUse、revocation、readiness 或外部消费证明。这些边界已由契约明确，不属于本切片已解决内容。

## 5. 原错误与提交事实是否完整保留

| 分支 | 静态观察 | 允许的解释 |
|---|---|---|
| OwnerMismatch | 原 Arc 随 outcome 返回；尚未借 writer | 本次调用未进入 append；不说明更早调用无提交 |
| WriterBindingMismatch | 在原锁内拒绝，保留原 intent | 本次不调用 append；不是物理文件或授权证明 |
| WriterUnavailable(error) | 保存原 with_writer 返回的 AgentdIntuitionPolicyError | 当前原实现来源为 LearningLockPoisoned；不否定 poison 前已有提交 |
| Ledger(error) | 通过 enum constructor 移入整个 ProductionLedgerError | 保留原 variant 和字段，没有统一投影成“未提交” |
| IndeterminateAfterLedgerCommit | 原 receipt 与原 witness_error 同时在原 error 中 | 已知 ledger commit；witness/客户端 ACK 不被升级 |
| Ok(receipt) | 原 AppendReceipt 原样进入结果 | Appended/IdempotentReplay 完整保留；不证明外部使用或自然效用 |

原 production::commit 在 backend.append 后仍可能因 frontier/sequence 或 witness 操作返回错误。新代码没有假设只有命名的 IndeterminateAfterLedgerCommit 才可能在提交后出现，也没有添加把其余 Ledger(error) 当作 no-commit 的 bool。这个保留方式与原错误合同一致。

它也没有丰富原错误：若原后端在已提交后仅返回不带 receipt 的错误，新 sink 只能保留该原错误，不能据此恢复一个不存在于返回值里的 receipt。不得把“完整保留已返回的字段”扩展成“所有错误都有可恢复提交回执”。

旧入口继续 prepare→append_prepared→into_legacy_result。ID/bridge String 拒绝保持；writer lock 仍投影为原字符串；Ledger(error) 仍用原 ProductionLedgerError::Display；成功仍返回原 receipt。新增两项身份错误有新字符串，但正常旧入口自己在同 owner 上即时 prepare，不接收其他 owner 传入的 intent。缓存 binding 与被可信内部代码替换后的实际 binding 不同会新增明确拒绝，作者已经披露。

兼容投影明确有损：它释放 intent，并把 typed error 变为 String。现有 core 仍走这条投影，故第一切片没有修复 core 丢 receipt、wrapper/State 后置拒绝或取消时丢结果的问题。

## 6. 四项回归与具体覆盖缺口

| 原回归 | 能表达的义务 | 未表达的义务 |
|---|---|---|
| prepare read-only/success | prepare 前后两原文件字节和 strong count 不变；完整 assignment/receipt；旧入口相同身份 replay 不改文件 | 未测崩溃、取消、外部 ACK 或大规模负载 |
| identity/invalid delivery | 空 Weak、不同 binding、delivered revision 不在枚举中的拒绝；文件和空 snapshot 保持 | **没有测另一个活着且 binding 相同的 allocation，见 TS1-T01** |
| mutex poison | 原锁内 panic 后 catch_unwind；typed 原错误、intent 与旧 String；字节不变 | 依赖 test unwind；不证明生产 panic 后进程恢复 |
| readonly witness/worker return | 原 fixture 以只读 File 恢复 witness；append 后错误含原 receipt/witness_error；历史查询明确 poison；后续 append 拒绝且字节不再变 | worker 已 awaited 返回，不是未消费 join、future drop 或 caller cancel 的用例 |

已核 fixture::new 创建原本地 Fleet/Memory/owner 对象，但新第四项没有调用 Fixture::start/Owner::run，不制造外部 Provider 结果。witness.advance 的原实现先设置 poisoned，写失败映射 Indeterminate；随后 witness.frontier 返回 Poisoned。backend 的 snapshot 与 witness frontier 分开，因而第四项“账本记录可读而历史查询拒绝”在静态原路径上相容，不存在由这两种观察推导出的矛盾。

### TS1-T01：空 Weak 不能区分身份相同与存活性相同

位置是新 typed tests 的第二项；现有负例把 `original_writer` 改为 `Weak::new()`。

一个能区分覆盖能力的**未执行文字反例**是：假设未来把现有 ptr_eq 错改成“仅在原 Weak 无法 upgrade 时 OwnerMismatch”。空 Weak 负例仍拒绝，其余正例都是同一原 writer；四项测试仍可能接受这个错误实现。可它会允许从活着的 writer A 取 intent 后交给活着、binding 相同的 writer B。该错误替代不是当前实现，也没有在本任务构造、编译或运行。

窄修订应放在原身份拒绝回归内：复用原 standalone sink helper，创建两套不同原文件、不同活跃 allocation，但保留相同 fixture binding；用 A 合法 prepare 的完整 intent 调 B.append_prepared，要求 OwnerMismatch，并比较 A/B 各自 ledger 与 witness 前后全文不变。应确认两个 allocation 不同及 binding 相同，避免测试因其他拒绝条件偶然通过。原四个回归及原空 Weak、binding、invalid delivery 断言都保留，不改生产或权限门。

根已接受该窄建议并安排作者另存 V1R1；本报告只记录 V1 的覆盖弱点，不把尚未独审的新稿或其未来执行记为已完成。

## 7. 工程及保管边界

源码约 366 行新增、四行删除；主要新行为放在 121 行独立模块，既有大 intuition 模块仅保有构造字段/getter。新增 Arc/Weak 和完整 assignment clone 有成本，clone 位于原 mutex 内，不能称为吞吐优化或零成本。保存多个 intent 的总数量与生命期仍由未来调用者限制，单条候选边界不自动给出全局缓存上界。

原 just fmt、两个 scoped crate 测试及 compiler/lint/跨平台文件行为门仍必须取得真实结果。15 路径 resolved slice 与 33 原源不是完整 Rust workspace 构建闭包。Git hunk 或父任务另行应用成功，只说明该精确补丁在对应文本上可应用。

独立审阅未修改 V1 原文。一次本地元数据脚本错误地把目录中新保管 ZIP 当 UTF-8，出现 UnicodeDecodeError 后退出 1；未导入候选、未改来源或运行任何测试。随后把二进制仅列为身份项，完整完成来源及 patch 文本核对。该元数据失败与修正明确记录在 `IDENTITY_AND_PATCH_READBACK_V1.json`，不将它隐匿为“所有操作从未失败”。

源码范围、全 pin 清单、文本核对及本报告均存于本独立目录。V1R1 只在收到明确路径后另作窄差分审阅；当前静态结论不自动扩大。
