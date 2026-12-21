# F30 普通功能最小修复设计（静态，未实施）

## 身份与限制

适用固定源为 main 9b849ab60cb26677831b3fcac409317093e9585e。完整 preimage 位于本批 sources。没有修改源码、没有运行测试、没有启动任何 H/网络/进程。ROOT 是唯一后续 apply、gate、commit/ref 执行者。本设计只修正正常失败诊断和示例结果传播，保持 admission、owner、fence、权限、deadline、重试与历史未知状态。

## F30-01：局部诊断截止

preimage：codex-rs/hepta-agentd/tests/five_agent_rolling_upgrade.rs
Git：634da2d536b046f3884de82755df61426137109d
SHA256：15744ad42da073b3701bd2a8566428bf8880ab7288d0f9d6755a8cd683fc3548
位置：656–715，特别705–715。

### 当前普通调用链

assert_peers_healthy_and_unchanged 先观察 supervisor 里的当前 generation，再使用 typed AgentdClient health。只有原 health 已失败时才追加 raw_health_response。raw helper 自行连接当前 socket、写入同 generation 的 health 请求并读一行；这些 await 没有局部 timeout。它的返回仅用于原 bail 错误正文。

### 建议的最小 delta

把这次 raw helper 的整个 connect/write/shutdown/read 操作包在一个固定诊断 timeout 内，使用现有同目录 supervisord_health_diagnostics 的 1 秒局部截止作统一选择。正常返回原字符串；传输错误按现有 Result 返回；timeout 转成明确诊断失败。最初 typed health 错误必须保留并优先呈现，不能以之后 raw health 成功恢复原失败。

不修改 supervisor readiness、RELEASE_WAIT、nextest slow-timeout/retries，也不修改之前 ROOT 独立修好的进程间 test-group。原 FLEET_FIXTURE semaphore 保持，以兼容标准 harness。没有新自动重试或新增科学任务。

### 窄正常回归设计

使用可控制完成时刻的本地 helper seam，核正常完成值、普通读取错误及诊断预算耗尽三种 outcome；预算耗尽必须在同一固定局部 deadline 返回“diagnostic timeout”。不再运行整套 fleet 来证明一个 helper 的截止，也不把受控 helper 用例算成真实 Agentd 生命周期成功。原 typed 错误与后续诊断结果应同时保留。完整 fleet gates 仍由 ROOT 按原命令执行，不能跳过或延长。

现有参考：support/supervisord_health_diagnostics.rs，Git 55ffa8bde8e8bddca5fa7947b03262fb40049125，14–52 行已有 fixed 1 秒、失败专用、不得 rescind 原 unhealthy snapshot 的实现。

## F30-02：JSONL writer 关闭结果传播

preimage：codex-rs/hepta-codex-adapter/examples/hmi_jsonl.rs
Git：920aca0230ac7215610bb4d9cc7fc91d8b9e1cf3
SHA256：e58b3dc23248789ced253971edacfa12ce785a3e3bbbac97984c7e4e3d143527
位置：222–235。

正文源的精确 SHA 与本批 SOURCE_IDENTITIES 相同。此处目标是 owner-operated 示例，不是默认 Matrix runner。

### 当前结果结构

writer 的 JoinHandle 返回 Result<(), Box<dyn Error + Send + Sync>>。因此 timeout(..., &mut writer).await 的语义层次有三层：

| 外层观察 | 实际含义 | 当前尾分支 |
| --- | --- | --- |
| Ok(Ok(Ok(()))) | writer 正常结束 | Ok |
| Ok(Ok(Err(error))) | writer I/O / 序列化等失败 | 被忽略并返回 Ok |
| Ok(Err(join_error)) | writer task 未正常返回 | 被忽略并返回 Ok |
| Err(elapsed) | 固定等待未观察到结束 | 请求 abort，仍返回 Ok |

主循环 writer 分支会处理循环内先被选中的退出，但 Stop / EOF 已选中后使用的是这段尾分支，因此两段不能互相代替。

### 建议的最小 delta

保持 revoke→abort/join submissions→events shutdown→drop output 的顺序。尾部显式匹配上述所有结果，仅正常完成返回成功。I/O/序列化、JoinError 保留原原因；timeout 仍固定 1 秒，发出原 abort 请求并返回明确关闭超时，不能说已观察 writer 终止。不能为了等待 abort 再引入无界 await。

不更改输入上限、队列大小、request identity、允许范围、权限、生成代次或 reconnect 的 ReconcileOnly 行为。保留 main 的 runtime shutdown_timeout 及源注释：OS stdio worker 不能由 Tokio abort 充分证明终止。示例配置仍不能代替认证或 device grant。

### 窄正常回归设计

把关闭结果转换提取为很小的可测试函数或 typed helper，覆盖正常关闭、已返回的普通 I/O 错误、JoinError、固定等待超时。每个失败均应返回 Err 并保留可诊断原因；超时保持取消“请求”语义。另核 Stop/EOF closeout 走到该结果转换；不能用文本查找测试代替行为。

现有 hmi_tests.rs 的四个 socket 回归只覆盖库级协议、取消、撤销和重连，没有调用 example 的关闭分支。保留这些原回归，不要求改成新的 model 测试。

## 后续 gate 合同

ROOT 实施前核当前工作树 preimage 与本批 blob 是否相同并读取适用 AGENTS。已知仓库要求 Rust 测试通过 just test，不直接以 cargo test 代替；格式走 just fmt，相关 Clippy/原 crate 门保持。若最终不改依赖或 schema，不为这些局部修复添加无关 Cargo/Bazel lock 变化。任何新 gate 失败必须保留，不通过跳过原测试、放宽 deadline 或重试规避。

本设计没有 patch/postimage，没有声称已通过编译、fmt、Clippy 或测试。默认产品调用范围需维持表述：F30-01 是测试失败诊断，F30-02 是 standalone 示例。
