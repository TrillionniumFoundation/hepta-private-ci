# 同一完成事务的隔离 MCP stdio 调和

## 目的与已有实际结果

这一步仅验证真实 JSON-RPC/stdio 传输能进入已完成的 typed owner 事务，并完整返回此前的价值拒绝与原字恢复结果。它不重新应用候选、不重算价值，也不再次调用 HIA patch。原方向修正版功能门已完成五次真实 patch：三次 forward、两次 inverse。已完成 known-loss 分支中，R3→fcfc R1、六个严格负共同 law 根值界、R3 完整 gzip 恢复都已有保全原件。该分支原有两份 native.intent 与两份 native.returned；本次必须全部原字保留，文件集合也不得增加。

新 main build 已由 root 唯一启动并实际通过。保留主程序 123,353,864 B，SHA256 `821b0496bf293ce562a70c02cd7cbbdcc4de3d11d8307b167ae874a6efe76246`。它来自同一套 723 文件 / 18,502,323 B 的 V5 源；本次没有任何 Rust 生产源码修改。12 源 owner 实现摘要仍为 `9573c412241ad341b166d24a754659de182bcd1bbcbedba56a6bd9a10309e27a`。构建成功不代表本次 stdio 已执行；当前 main 与 MCP 启动次数仍为零。

## 精确复用边界

唯一请求取自原 `request.json` 的完整 typed request，不重新选择 request_id、patch child key、模型、参数或 value contract。使用原 known-loss state 的绝对路径、原序两个 workspace roots、同一原 profile 和 42,664 B HIA ELF。输入全字节绑定包含原 25 个 owner 文件、27 个原功能输入、完整旧 RESULT/COMPLETION、main 构建结果、主程序和源摘要闭包，共 91 个固定文件。

进入 stdio 前必须确认 owner state 恰好是原 25 文件，不存在此前的 controller/audit 会话残留。原 request/outcome 摘要必须相符，forward subject、owner/version/kernel、generation、R3/R1 整模型和头、已完成 inverse lineage 必须全部吻合。完整恢复 gzip 与原 R3 输入按全部字节比较。原 saved value consumer 已产生的六个负根结果与原 original46686 的 23 个旧比较失败、4 个新比较失败同时保留；两种拒绝来源不合并。

`operate` 的已完成分支先返回原 artifact；`validate_owned` 的已完成分支先返回原 validation outcome 和恢复 artifact。因此本次不重新数值消费 real24 图，也不新运行原 46686 门。最外层 transaction 会重核完整恢复字节和 owner lineage，并核对已存稳定 outcome；调用次数是 invocation-specific 的外层字段，必须为整数 0。

## 实际 MCP 入口及唯一消息序列

不是直接调用 Rust typed 函数。父进程唯一启动已绑定 main，使用默认 stdio，明确不设置 HTTP bind。独立 research runtime config 只启用原 F64 gzip 安装；它包含一个所有 execute/PTY/write/job-network 能力均关闭的占位 host，以满足现有 RuntimeConfig 至少一 host 的结构条件。不调用任何 host、shell、search 或 process 工具，不修改 installed provider。

消息固定如下；未知、错误或超限时不重发、不分页、不换请求：

1. RPC id 1，`initialize`，明确版本 `2025-03-26`。
2. 一次 `notifications/initialized` 通知。
3. RPC id 2，`tools/list`，必须单页完整包含五个 research gzip 工具及 request_history。
4. RPC id 3，`tools/call`，同一 `weight_gzip_f64_value_transaction` 请求。
5. RPC id 4，`tools/call`，`request_history`，limit 2。

共四个 RPC 请求、一个通知、两个工具调用。audit 保持启用；history 是既有不自我入账的观察器，必须看到恰一个本会话 canonical value_transaction completed 记录。该记录只证明 native dispatch 观察，不冒称跨会话用户身份、delivery 或业务成功。transaction 的完整返回 outcome 必须与原稳定 outcome 逐结构相等，新的 native patch 和数值 value replay 都必须为零。

实际编译依赖 rmcp 3.9.0 的原源码已只读核对：2026-07-28 采用 discover 生命周期；2025-03-26 仍在支持的 initialize 集合中。本有限合同选择后者，并要求响应同一版本。`Implementation::from_build_env()` 在 rmcp crate 内编译，真实 serverInfo 标签为 rmcp / 3.9.0；这个标签不是 main 二进制身份，main 身份由完整 ELF SHA 和构建来源独立绑定。早期未执行草稿中的 hepta-runtime / 0.1.0 标签已在源码静审期间纠正，v1/v2 草稿完整保留，所有草稿执行次数均为零。

## 原件保全和失败路径

每一条发送前写入 create-only WIRE_INTENT；完整写出后保存 WIRE_SENT。完整 stdout/stderr 原字同步保留，响应在业务验收前保存。禁止重复 JSON key、非有限 JSON 常数、重复响应 id、意外 server request、无界行或未收齐尾部。原生调用数不靠工具返回布尔单独认定：还需前后完整 25 文件的 inode/时间/权限/长度/SHA 身份和 native.intent/native.returned 集合完全相同。

controller 初始化和审计会产生新 metadata；它们与两个 immutable owner 子目录分开记录，不能宣称整 state 完全未变。正常完成后关闭 stdin，等待原 child 的正常 EOF/exit 0，收齐原 wait4 和 cgroup 终态。此步骤不声称 crash recovery。任何异常只终止原进程组并有界收集前缀，不启动第二个 main，不重新调和 unknown 请求。若新输出或完整最终文件校验失败，functional qualification 必须失败；已有原件和原失败事实仍保留。

输出 ZIP_STORED 包括控制记录、stdout/stderr、完整保存的 state 文件、claim 和完整 manifest。压缩率不是准入前提。COMPLETION 在 ZIP 之后独立保存；snapshot 完整与功能通过分别报告。大 main ELF 不在该小包中，原远端 ELF 保留并再次按全部字节校验。

## 资源合同

使用 desktop 上既有研究目录和主程序。一个子进程，CPU soft/hard 30/31 s、AS 1 GiB、FSIZE 1 MiB、NOFILE 1024、affinity 0/1；父进程 CPU 40/41 s、AS 1 GiB、FSIZE 32 MiB。systemd CPUQuota 100%、MemoryMax 1 GiB；cgroup CPU 的采样和最终资格门为 40 s，不能把它描述成逐指令硬总 CPU 截断。child wall 60 s，父 alarm 90 s，外层正常 process timeout 100 s。

NOFILE 1024 有具体来源：现有 descriptor_budget.rs 的启动预算包含 258 个 archive/layout pins、8 个 roots 和 32 个 transient reserve，加当前描述符数。旧 lib-test 的 256 hard limit 不适合直接复用到实际 MCP；本次明确独立冻结该额度，不修改运行时的预算谓词。

stdout ≤4 MiB、stderr ≤1 MiB、单帧 ≤1 MiB，最多 36 入站帧 / 32 通知；出站总字节 ≤1 MiB。state 最多 512 文件、2048 目录、8 MiB；完整 raw snapshot ≤16 MiB、最多 641 ZIP 成员，存储型 ZIP ≤24 MiB。父 alarm 在原 child 终结后的最终保全阶段取消，保全仍有大小界、实际 90 s 结果门和外层 100 s 运行封套；不冒称 finally 全程保持相同 hard alarm。

## 验收与保留的 blocker

只有实际完整四 RPC 顺序、两工具返回、audit、正常 EOF、所有原字和资源门均通过，才称该隔离 research binary 的同请求 MCP 调和通过。没有新候选、HIA 数值调用、Actor、DP、训练、rounding 或选择。价值/NDU/production 仍不准入，原 fcfc 负收益不改变。

当前已安装 live HIA discovery 是另一份 integer/bool scalar profile，没有本研究 F64 foreign-buffer ABI。该事实仍单独保留；本研究 main 的真实 stdio 资格不能冒充修改或验证了已安装 provider 的 F64 支持，也不触碰 Pocket4 或任何生产模型指针。
