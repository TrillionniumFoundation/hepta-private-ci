# V80 原生 3072 请求：审计名称拒绝的实际诊断

原控制器 `1a29c3738f3-d253-7f70` 权威 `exit 1`。客户端发送了一次 `weight_cohort3072_patch_v1`，服务器返回 JSON-RPC `-32603`：`request audit unavailable; dispatch refused`。原执行没有成功 patch 回执，restore 与 cohort status 调用均为零。本次诊断保留该失败，不重放原请求。

## 可核对的因果链

已从原停止范围取回完整 `MCP_TRANSCRIPT.jsonl`、运行结果、当时实际加载的工具目录、实际审计文件，以及构建目录中的 `server.rs`、`request_audit.rs`、`request_audit_batch.rs` 和 `main.rs`。35 个原文件的大小、SHA256 与归档 CRC 均已核对。原件 ZIP 为 622261 字节，SHA256 `8374d061c561c1cc3935b0cfc590cad279821fc7c2d11260de1aebec9b9da3dd`。取回中的一次普通分页读取返回 `INVALID_ARGUMENT`，原错误响应也已保留；后继读取仍绑定原不可变版本及未取得的字节偏移。

构建时 `request_audit.rs` 的 `valid_tool` 只接受非空、至多 64 字节、全为小写 ASCII 字母或下划线的名称。新增的三个正式注册名称均包含数字：

- `weight_cohort3072_patch_v1`
- `weight_cohort3072_restore_v1`
- `weight_cohort3072_status_v1`

实际原 patch 因名称校验失败，在 `begin_with_read_at` 的 `store_lock`、审计目录打开和 request ID 分配之前返回。实际构建时 `server.rs` 在 `router.call(call).await` 之前先要求审计 begin 成功；该错误映射正是原响应的错误码和文字。因此这条原响应与固定执行源码共同定位到 handler 派发前拒绝。它并不是上传、模型参数数值或者工件写入失败。

可选批量协调器的 `Coordinator::begin` 与 `prepare_begin` 也调用同一 `valid_tool`；保留记录的 `read_record` 再次使用该校验。只改调用方名称、跳过 begin、换一个请求 key，或在别处允许写入，都不能正确闭合这项兼容缺陷。

## 实际审计与存储观察

原范围里只有一个 257 字节的审计记录，名称为 `rea_inspect_model`，状态 `completed`；hot 与 archive 两份原字相同。没有 patch 审计记录。原停止范围的工件存储目录与 cohort journal 在这次读取中均不存在。这是逐文件稳定只读观察，未被表述成原子文件系统快照或对所有历史的独立证明。

源中的审计容量为全局 512 条、每 owner 128 条，单记录上限 2048 字节。这些限额不是此次拒绝原因：原 patch 尚未到磁盘审计分配，且原审计记录只有一个。215315 字节的完整参数请求并不作为参数正文进入这个元数据记录。

## 版本化修复与资格边界

V81 保留旧字符语法及 64 字节限制，只在共享 `valid_tool` 增加三个精确名称；所有 begin、锁、完整文件同步、archive/hot 发布、结果写入与不可写时拒绝的流程保持原字。正常资格仅新增六个审计元数据用例，涵盖串行与正式 Coordinator 的三名称完整 begin/完成/保留读取、未知数字名称拒绝、以及临时只读目录拒绝。

这些资格不调用权重 handler，不修改原模型、配置、运行二进制或审计状态。构建完成后仍需另一个明确绑定新二进制、独立工件范围和实际候选的原生生命周期请求，才能声称完整 3072 参数事务实际成功。

机器可核查的身份及安全投影在同目录 `DIAGNOSIS_BINDING.json`；完整私有原件在相邻 `actual_retention/retained/`，归档在 `actual_retention/ORIGINAL_NATIVE_FAILURE.private.zip`。
