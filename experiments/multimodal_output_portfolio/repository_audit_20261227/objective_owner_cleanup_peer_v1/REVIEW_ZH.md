# 新 run context 失败补偿：独立源码审阅

## 结论与实际范围

在固定 coordinator 与调用者源码下，未发现这个限定补偿分支的新确定逻辑阻断。它只处理 canonical `start_run` 实际新插入之后，第二次时钟或 `attach_context` 返回 Err 的路径。原幂等 run 不进入新增取消／删除分支；generation、fence、deadline、attachment 和 expected revision 的原门未被放宽。

本次只运行一次本地标准库字节／差分审计：123 项元数据检查通过。它不是 123 个独立实验。候选导入／调用、Rust 编译／测试、Git、H、模型与新目标读取均为 0；历史 Rust 失败未重新分类。

这不是全准入事务保证。late policy binding、旧兼容入口、崩溃恢复、整个 preparation 预算尚未被该片修复。Rust 编译与功能 gate 尚未执行。

## 原件与阅读

交付根：`runtime_hia_objective_full_context_v1`。真实清单名是 `DELIVERY_MANIFEST.json`，并非 `MANIFEST.json`。固定基底标签为 `9f1ae4287ce04762858634d5551618aa94c6cfb4`；原 candidate patch SHA 为 `3bbfb27ed2617242f9e89b468f1a9a12e11c1aeaa1c533067aa2117dd9e0781c`。本次只核现成原字，没有 Git 查验或修改。

完整语义阅读：proposed／baseline `state.rs`，candidate invocation、product、runner、objective runtime、canonical input、deadline、lib，六个固定依赖。candidate state 由完整 proposed 加完整差分覆盖。其余测试／prompt 文件只做原字身份核验，不算全文语义审阅。详细名单与 SHA 在 `READ_SCOPE.json`／`SOURCE_PINS.json`。

只读核验包括：73 个交付文件、原 tar 全 17 个 candidate、10 个 baseline pin、六个 dependency 与根原始副本、两个 dependency index、精确 candidate→proposed patch。核验前后原件未改。结果／真实命令返回在 `IDENTITY_CHECKS.json` 与 `IDENTITY_COMMAND.original.json`。

## 新插入的状态证明

`start_run` 对同 ID、同完整 snapshot 的既有记录返回 `idempotent=true`；只有实际新插入返回 false，初态为 `Admitted/revision=1`。清理只在 `!admitted.idempotent` 下执行。原先的正常 attach 和拒绝仍保留，并不保证所有 retry 成功。

start、attach、cancel、remove 持有同一个 runs mutex，新增区域没有 await／spawn／重复取锁。固定 `attach_context` 的身份、revision、deadline、phase 检查都在写 context 前；唯一写后 Result 错误是 revision checked-add。新记录只有 revision 1，锁内没有别的修改，故 1+1 不会溢出。因此该新记录的 context_result 为 Err 时仍是刚插入的 Admitted/revision1。这个论证不覆盖 panic、OOM、进程终止或未来不同 coordinator。

补偿用原 `cancel_run(cleanup_now_ms,id,admitted.revision,reason)`，再用实际返回的 `cancelled.revision` 调 `remove_closed_run`。live 新记录取消为 revision2；已到期的新记录先由 expire_record 取消为 revision2。两者均 closed，可回收 active／retained 槽。cancel 自身核 ID/revision；fence 的依据来自原 start 完整 snapshot 加同锁新记录身份，不是 cancel 另做了一次 authority 核验。

第二时钟本身失败时只使用之前已真实读取的 now 取消，不以旧时刻重新准入、attach 或 dispatch。取消原因可与已到期分支不同。补偿不会回退 objective publication、policy commit、WAL、已发生的工作或费用。

## 主错误与 policy receipt

正常清理完成后仍 `return Err(source)`，保留进入该分支时原 AgentdError 的 variant。原 `run_error` 已把底层 lifecycle 错误映射为 Protocol，这里没有声称恢复了底层 typed AgentRunError。

return 在外层 admission closure 内，因此仍到原字的 `finish_canonical_admission`。已有 policy receipt 时，固定 finalizer 构造 `AdmissionFailedAfterPolicy { receipt, source: Box<AgentdError> }`；service 具有 acknowledged receipt 访问与 source 链。本片不重新 commit，也不以清理成功冒称前面的 append 没发生。

清理本身意外失败则改返回 Protocol，包含 primary、cleanup 和已有 start/cancel receipt 的 Debug 诊断。**这时原 primary 仅以文本保留，不能宣称所有分支都保持其 typed variant。** 固定新 revision1 的正常 Result 路径推导排除了预期的 cancel/remove 拒绝，但不能代替未来故障注入和编译验收。

补偿成功的三个 receipts 只在 `tracing::warn!` 中；源码明确不承诺 durable receipt。最终 `objective_runtime::submit` 也只把成功 admission 转成 disposition 并发观察性日志，没有新增 wire receipt。

固定材料没有提供 `error.rs` 的 AgentdError 定义和 `From<AgentdIntuitionServiceErrorV1>` 实现。本审确认 typed wrapper 的构造与原字 `.into()` 调用未变；不独立认证转换后的完整外层 ABI、控制传输或持久化。若产品需要端到端 receipt 保全，这个原件及控制错误编码仍需固定来源复核。它是证据范围缺口，不是本差分已发现的新增回归。

## fence 和剩余边界

精确 diff 只有 post-start clock/attach 区域。生产 profile、currentness、authenticated objective、provider 原输入、durable generation/fence、实时 deadline、start 完整字段及成功/finalizer 后缀均保留。第二时钟仍取 max，attachment 全字段未删。没有 fake clock、authority 提升或跳过 revision。

同 runs 锁不冻结外部 trust/fleet。这里没有证明跨 owner 原子化，也不能把既有双 currentness 检查当成永不发生外部变化的证明。

| 未闭合项 | 当前准确状态 |
| --- | --- |
| Rust gate | 0 编译／功能测试；静态结论不能追认通过 |
| attach 后 policy binding／序列化 Err | 实际 fallible 边，可能留下 ContextAttached；本片未补偿，未证明有效 production 输入必然触发 |
| 旧 `prepare_and_admit` | 原两步路径未改，不自动继承新补偿 |
| 幂等旧 run | 新清理不触及；不保证所有原 retry 被接受 |
| primary／receipt 的强 ABI | cleanup Err 保留文本；外层 error.rs 与运输未审；日志非 durable |
| 全 preparation 预算 | provider 前置工作等未被本补丁纳入单窗口 |
| panic／OOM／进程崩溃 | 不承诺回滚或重启恢复 |

若目标仅是这一个新插入错误分支，当前未发现需要改源的确定 blocker。若目标是“任何最终准入 Err 都不留 run”，当前补丁仍不足；需另审 final bind 的事务边界。

真正的后续验收应核准确 proposed 源的 Rust 编译、deadline／clock 失败后新 ID 消失与容量无净增、身份拒绝不放宽、prior 各 phase 不被新增清理取消、start 前拒绝不误删、实际 policy receipt 可恢复、清理故障主次错误可区分，以及正常成功和 late-bind 失败分别保持真实状态。此处只是验收边界，没有执行这些用例，也没有以源码审查替换历史失败。
