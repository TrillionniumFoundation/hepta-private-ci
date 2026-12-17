# process_start 的 stdin 与 launch_unknown：窄源码诊断

## 结论

本次没有找到能够证明“34 KiB / 150 KiB 输入导致 Linux 启动失败”的实现错误。已读的当前源码与可精确绑定的旧 START helper 都把请求 JSON 送入 SSH 的 stdin，再把工作负载输入写入独立文件；请求输入不会扩大固定 helper 的 argv。不能把这几次 unknown 归因于 E2BIG、管道死锁、认证或某个后端超时。

可证明的问题是诊断粒度不足：当前公开 `launch_unknown` 故意丢弃底层错误细节，因而不能区分本地 SSH 生成、stdin 写入、远端解析/落盘、systemd 提交与 ACK 丢失。这个隐私保护行为有明确测试；直接回传 raw stderr/异常字符串不是合适的修复。没有修改运行时、请求身份、权限或任何原请求历史。

## 固定身份与实际证据

- 当前源码 main：`4c68a0c961904d57d6d3366e8f9126486b28594e`；递归树 `cbf4d0da660a60729b8e3dbd33f7c12397fb23eb`，已读非截断树。
- 对照旧源码：`09464736e815940ee4c5bf91d36f6c84a3faee2c`。
- 已有 AI 退役回执：hepta-private-ci blob `18636aaa597297af3b24029117de8ee76a48871c`，1156 B，SHA256 `52c5041632a863783a330682d0cb7aa0eff45f29708f32bae9b6f7c27435ee55`。
- 该回执所绑定的 `old_start_helper_sha256` 是 `b4a01e3fb1f7f24b174948d804dab7857e339900d36f29436e1023750166c2ec`。从旧提交 jobs.rs 的 `START_CODE` 精确提取的 **43190 B** 字节得到完全相同 SHA256。
- 当前 `START_CODE` 为49558 B / SHA256 `2060af6ecbee6a552a879c94402de6c1cd25811fb9f4cae5e80e964302832143`，因此不能拿当前源码冒充旧 helper。

上述匹配只绑定回执指向的旧 START 常量。它没有证明本 MCP 服务当前内存中运行的是哪个完整 Rust/SSH 二进制，也没有证明旧 helper 已经执行。HIA selected release 的文件记录不替代当前服务绑定。

原 AI 请求 `1a285ae6791-774e-2ed3` 保持：`future_original_launch_fenced=true`、`historical_execution_outcome=unknown`、`current_process_quiescence_verified=false`、`original_request_must_not_be_replayed=true`。这些原字段不因源码审阅改变。

## 已核对的调用顺序

| 环节 | 源码事实 | 对本次诊断的意义 |
|---|---|---|
| 输入校验 | stdin 最大1048576字节；完整输入与身份一起绑定。 | 34/150 KiB 低于所读源码上限；没有证明实际旧请求使用相同完整配置。 |
| Rust 请求 | JSON中独立的 stdin 字段；普通 launch 使用20秒传输观察期限。 | 工作负载的120/360秒限制不等于 launch ACK 的20秒期限。 |
| SSH | 固定 Python helper 作为远端命令；JSON经本地 piped stdin。 | 输入本身不进入 helper argv。 |
| 本地 I/O | write_all、shutdown/关闭、两条输出读取与 child wait 以 try_join 并发。 | 没有先写完再开始读输出所造成的这一类管道死锁。 |
| 远端阶段 | json.load 完成后才创建 job 目录；stdin.bin、request 和 runner按顺序排他创建/同步。 | 当前“未找到目录”不能区分 SSH/解析/目录建立失败；更不能单凭它声称历史无执行。 |
| Linux 提交 | staging之后调用 systemd-run；最终 runner从 stdin.bin读取工作负载输入。 | systemd 分支不是输入长度的 argv拼接点。 |
| 不确定结果 | 无可信 ACK 时保留原身份、unknown和禁止自动重试。 | 本轮不替原请求换key或再次launch。 |

源码位置：

- [请求校验与 launch payload](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/src/mcp/runtime/jobs.rs#L3862-L3924)，[launch 20秒](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/src/mcp/runtime/jobs.rs#L4251-L4331)。
- [SSH 固定命令与分离 stdin](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/src/mcp/runtime/ssh.rs#L479-L594)。
- [并发 pipe I/O、deadline、原 child cleanup](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/src/mcp/runtime/ssh_direct.rs#L313-L360)。
- [远端解析与 durable staging](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/src/mcp/runtime/jobs.rs#L2479-L2561)，[systemd/配置允许的 detached后端](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/src/mcp/runtime/jobs.rs#L3412-L3482)。
- [旧 START 常量](https://github.com/TrillionniumFoundation/hepta-runtime/blob/09464736e815940ee4c5bf91d36f6c84a3faee2c/src/mcp/runtime/jobs.rs#L2388)，[旧 SSH 实现](https://github.com/TrillionniumFoundation/hepta-runtime/blob/09464736e815940ee4c5bf91d36f6c84a3faee2c/src/mcp/runtime/ssh_direct.rs#L313-L360)。

Linux helper的 systemd-run 子进程没有单独内层timeout；外层SSH仍受20秒观察期限控制。慢提交可能导致 ACK 不可观察，系统必须保留 unknown。这是代码行为的条件说明，不是本次失败原因的证据。给它随意加重试、杀远端或重新分配身份，会改变原执行语义，当前不做。

## 为什么不能从现有 unknown 推出根因

`preserve_launch_outcome` 把无可信 ACK 和传输错误都映射到同一公开 unknown，原异常字符串不向用户返回。已有测试明确禁止泄漏 `SECRET`、私有输出和路径。因此现有回执没有足够阶段信息去区分错误。参见 [结果降级](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/src/mcp/runtime/jobs.rs#L4101-L4153) 与 [隐私/unknown测试源码](https://github.com/TrillionniumFoundation/hepta-runtime/blob/4c68a0c961904d57d6d3366e8f9126486b28594e/src/mcp/runtime/jobs_tests.rs#L877-L931)。

若完全相同 helper和目录命名空间得到可靠历史绑定，控制流顺序可以限制失败所在阶段。但本次没有这种完整 live binding；后来目录缺失及一次小metadata成功都不能补足它。已观察 ENOSPC 的其他请求也不能自动充当这个 AI 原请求的原因。

## 最小可行诊断改进：只作前瞻设计

建议未来正式版本增加一个受限诊断信封，维持全部原状态和fence语义：

1. 在实际发生处记录有限阶段枚举：本地spawn、stdin写/关闭、输出读取、远端parse/directory/stage/request-sync、backend-submit/ack及decode。无法观察则明确unknown。
2. 只允许数值errno、SSH exit、deadline标志、耗时和固定身份摘要；不包含原始stderr/stdout、stdin、路径、token或任意异常消息。
3. 远端错误必须来自版本化固定helper的严格有界结构，不从任意stderr文本猜阶段；公开层依旧不据诊断把 unknown 升为failed/success/no-effects。
4. 发布前保留现有隐私测试，并补隔离的partial write、EOF、磁盘错误、丢ACK与取消测试。它们验证未来诊断，不重放已经fence的实际请求。

本次仅提供接口设计，未写或部署运行时代码，也未声称新测试已通过。旧请求没有可追溯重建的阶段错误时，保留unknown即为准确结论。

## 本次工作范围

实际动作只有Git源码/既有回执读取、JavaScript字节身份复算和此审计记录的未引用blob创建。没有H调用、进程启动、AST/import、CI执行、科学训练、服务升级或ref更新。完整源pins与提取常量SHA见同目录JSON。源码中存在测试不等于本次执行了测试。
