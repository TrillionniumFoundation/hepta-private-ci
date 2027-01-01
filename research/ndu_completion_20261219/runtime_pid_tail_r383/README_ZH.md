# Daemon stderr tail 的固定长度读取修复（SOURCE_ONLY）

## 结果与基线

候选修改两个既有 Rust 文件，共 97 changed lines（96 加、1 删）。固定 main `8baf4a9d8d9867770b44947a9149796a4412a8d6`，tree `43d01774d049eb0fb2b973f84c09db280d661a0a`。当前读取的研究提交 `460bd047012e3c15430fda02d5942c653499093c` 两个目标前像也逐字相同。只做源码与保存身份验证；正常 Rust gates 全部 UNRUN。

原实现 stat 得到 len，以 len.saturating_sub(4096) 定位，但随后 read_to_end 没有长度限制。正在追加的 stderr 日志可在 stat 后增长，从而让实际诊断读取和 Vec 增长超过原尾部目标。完整 caller 是 read_stderr_log_tail → backend.append_stderr_log_tail_context → Daemon.app_server_not_ready_context；PidBackend.start 的 start-time 失败诊断也使用该路径。完整 before、caller 原文和固定身份都在包内，未把静态交错描述成已执行事故。

## 最小实现

read_log_tail 保留原打开文件、NotFound、metadata 错误语义；把同一文件与观察 len 传给共享读取段。start = len.saturating_sub(byte_limit) 保持；seek 后通过 Take(len-start) 读取，因此返回给 read_to_end 的原始字节最多 len-start≤byte_limit。生产入口的 byte_limit 仍为 4096。原 read/seek 错误上下文、首行裁剪、UTF8 lossy、trim_end、空结果均保留。

两项回归使用这段正常共享实现，先观察真实文件长度，再完成追加，最后读取，避免新增生产 test-only hook。旧 pid_tests 全文保留，仅增加所需 imports 和两个测试。具体辨别性见 REGRESSION_DESIGN_ZH.md。

Tokio 锁定版本为 1.53.3。精确 docs.rs 页面本次不可达，原失败保留；随后从官方 tokio-rs/tokio 的真实 1.53.3 tag 取得 Take、File 和 ReadToEnd 来源，核了 Take 全文、ReadToEnd 全文及 File 的相关实现。Take 限制传入 inner 的 ReadBuf 并在余量为零时返回 EOF；新打开 File 的读取段与该限制相接。来源 pin、精确阅读范围及官方链接在 TOKIO_API_SOURCE_JOIN.json。此为源级接口核，不能替代本仓编译。

## 没有扩张的主张

这是观察长度限定，不是文件内容的原子快照。并发 overwrite/truncate 仍可能改变窗口内字节或使读取提前 EOF。UTF8 替换编码可能膨胀最终文本，所以 raw cap 不等于输出 String 恰好 4096 字节。没有新增 IO 硬期限、进程取消、权限或 PID 恢复语义；spawn→PID 发布的另一取消窗口保持独立未修。

## 规则与正常门

AGENTS 原件与当前 main 逐字核同；四个下级 AGENTS 路径的 404 原响应保留。原规则要求 normal just test、专用测试文件、opaque literal 注释、无单次引用小 helper；本 helper 同时由真实生产入口和两个回归引用。没有依赖或 include 变化，不改 Cargo.lock、Cargo.toml 或 BUILD.bazel。

建议顺序为 `just test -p codex-app-server-daemon` → `just fix -p codex-app-server-daemon` → `just fmt`。按原 justfile/runner/profile 使用完整 package、原 retries/timeout；FIX/FMT 后不复测。本次没有 common/core/protocol 修改，故此局部变更本身不新增全仓测试要求。正常执行需要完整固定 checkout 与明确的实际依赖/工具/资源前件；这个源包不是完整 checkout，不能借其它任务的未完门宣称通过。

## 保全与覆盖

完整 before/after/diff、规则、真实 caller、crate/workspace/lock 与 runner 原件均封存。Cargo.lock 保存的是 `8baf4a9d8d9867770b44947a9149796a4412a8d6` 的真实 419908 字节版本；不能替代研究分支实际 lock。固定85全仓审计新增只属于另交 daemon6 包；本修复支持源、现行测试与第三方 API 阅读均不额外增加 canonical 数。
