# Typed sink V1R1 独立窄审：TS1-T01 源码覆盖补强

审阅者 `/root/latest_f1_scope`；日期按会话采用 2026-12-29，America/New_York。

## 结论

**V1R1 已在源码层面补上 TS1-T01：合法 A intent 被交给另一个仍存活、binding 相同的 B allocation 时，要求精确返回 OwnerMismatch，并检查 A/B 两组原持久文件字节不变。** 原空 Weak、binding mismatch、invalid delivery 控制和其余三个 typed 回归保持；四个测试方法的名单不变。

这里只关闭该项**源码覆盖缺口**。没有执行四项测试或错误变体，没有 Rust 编译、格式化、H、Owner、Provider、Git 或科学调用。V1 的实际应用结果、03a 的另一组合 23 项测试结果均不转给 V1R1；原工程与跨层接线义务不变。

## 固定身份与最小差异

本次读取实际目录 `retrieval_typed_sink_stage1_v1r1_source_only/`，并对照已独审的 V1 固定文件。没有再次全文审阅原生产源。

| 对象 | 字节数 | SHA256 |
|---|---:|---|
| V1_TO_V1R1_TEST_ONLY.patch | 1,792 | `f4176df41ec8cc27db4c2a833baec228f77f98f38d3dec2fba5c8c4a53dd4ddc` |
| V1 原 typed tests | 8,755 | `434ae1bd4dcbb52d21a2d12508fc6b511e55156f3f082d59eafb683bdeab2d2f` |
| V1R1 完整 typed tests | 9,634 | `6d236af66730485af252058db2fb24a1af35036dfe8984d82e6f660b47f7e514` |

独立按原 hunk 字面重建得到完整 after，且逆替换恢复 V1 全文。唯一变化为旧第 77 行注释替换为新第 77–93 行：**单文件 +17/-1**，旧 189 行变为新 205 行。该位置之前的全部正文、该位置之后的全部原正文均逐字相同。

其余五份 candidate 均与 V1 全字节相同，其中四份为生产文件，另一份为原 sink 测试模块；新增 module linkage 未变。字节比较与方法名单提取只属于文本核对，不是 Rust AST、编译或测试运行。

## 新场景为何能够区分原缺口

新段使用原测试的 sink A，再以 `super::sink()` 创建 B。限定路径避免局部变量 `sink` 遮蔽原 helper。A 与 B 各有独立 TempDir、ledger、witness，使用既有相同 fixture binding；不在生产链创建第二 writer，也不对同一文件再开 writer。

新段显式断言 `!Arc::ptr_eq(&sink.learning, &other_sink.learning)` 及两个 `ledger_binding_digest()` 相等。因此拒绝不能靠“binding 不同”替代原 allocation 身份条件。

`live_owner_intent` 只通过 A 的正常 prepare 创建，使用原合法 observation、owner 和新 request_id 85；没有篡改其 Weak、binding 或 assignment。之后调用的是 **B** 的 append_prepared，而非 A 的方法。A 在调用后继续用于原负例，B 在调用时为 receiver；两个强引用均存活，因而此例没有退化成空 Weak 或已失效 Weak。

返回值必须精确匹配 `Err(RetrievalAppendFailureV1::OwnerMismatch)`。新的两个全文比较分别覆盖 A 与 B 的 ledger/witness，不只比较被调用者一侧。原后续 A snapshot 为空的断言也保持。

若采用先前指出的错误替代逻辑——仅检查原 Weak 能否 upgrade——A 仍存活会使该错误检查放行，B binding 又相同；它无法依靠 binding mismatch 获得本例要求的 OwnerMismatch。无论随后 append 成功还是产生其他原 Ledger 错误，精确 variant 断言都不能被满足。这是源码层面的区分论证，**不是执行过 mutation test**。

## 原控制及边界保持

空 Weak 私有修改、错误 binding 私有修改、delivered candidate revision 变更及其拒绝仍在原相对次序；原文件字节及空 snapshot 检查也仍在。另三个完整 typed 测试的正文位于未变前后缀中：prepare/成功/旧 replay、Mutex poison/旧字符串、原只读 witness/worker 返回。

原注释“no second writer”已收窄为仅说明 empty-Weak 控制修改该 fixture 的私有 intent，与新增独立 B fixture 一致；没有继续保留不准确的全局表述。生产原 `Weak::ptr_eq`、同锁 binding 检查、完整 error/receipt 返回以及旧 API 投影没有修改。

本窄审未发现新增确定的源码问题，未提出进一步扩大测试或生产修改的要求。实际类型、格式、跨平台文件行为和拒绝运行结果仍待原工程门；core/wrapper/State、取消保管和外部 ACK 仍未在本切片接入。

完整读取范围和逐文件 pins 见 `INDEPENDENT_TYPED_SINK_STAGE1_V1R1_SCOPE.json`：全文读 28 行窄 patch、after 第 66–126 行、三份修订说明/身份文档；其余源码仅做精确字节关联，不把它写成重做全源审计。原 V1 独审保持原件，本 addendum 独立保存。
