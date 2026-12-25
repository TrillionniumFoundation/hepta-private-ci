# 054cc 正式源：必需 codex helper 的一次实际构建

本目录记录固定源 `054cc78a4c32295b627f464f465b5c44ebefd54d`、tree `f060280a92bba94f7b4be2ef5ddb76e6cba2e198` 的 helper 构建终态。原 `cargo build --locked -p codex-cli --bin codex` 从 `codex-rs` 目录执行一次，返回 **0**，耗时 **439.90533251781017 秒**。原生作业 `1a2933fedd9-774e-c34c` 也返回 **0**，无取消、超时、输出截断或自动重试；完整 stdout 为 3,998 B，stderr 为 50,821 B。证据见 [HELPER_RESULT.json](HELPER_RESULT.json)、[PROCESS_RECEIPTS_REDACTED.json](PROCESS_RECEIPTS_REDACTED.json) 与 [PROCESS_EXIT.json](PROCESS_EXIT.json)。

## 固定来源与构建结果

| 项目 | 实际观察 |
| --- | --- |
| 精确后续 Git pack | 142,017 B；SHA-256 `670a6568ee471bc02962eee8fd15a5ce4d9185afdf439c99883cb2dc92a094a0`；原生 `index-pack --strict` 成功 |
| 准备后输入对已发布源 | 493 文件逐字节匹配；自 48964 起全部 Rust/Cargo 输入的 tree 差异仅四个已审格式路径 |
| 构建前后 | HEAD、tree、493 文件、Cargo.lock、工作树状态均保持一致 |
| 源清单 | 92,581 B；SHA-256 `640908a848a6d68f6238a00f7c29fc7a347016216c63686381e2f95ee65f7d7d` |
| codex 文件 | 565,222,704 B；host-observed SHA-256 `6f0d3aaa284cd86059511d3bd1a5da976702c21ab80482cac3c58bf63655f412` |

[来源绑定原件](SOURCE_BINDING_RESULT.json) 与 [完整 493 文件清单原件](SOURCE_MANIFEST.json) 提供输入身份。构建结果 JSON 由已审 driver 在实际 Cargo 返回后写入。二进制大小和摘要由 Desktop 端读取文件计算；本地没有下载、重新计算这个 565 MB 可执行文件的摘要。完整返回 JSON、stdout/stderr、终态见证已逐字节回收并核对原生文件身份。

## 范围与保留的历史

这次是新正式源的必需 helper 构建，**没有运行 Rust 测试**。后续两个 infer 包、修复后的 signed 精确单例、两例独立 phase 诊断各有自己的运行身份与结果。此目录不替代那些测试，也不包含模型质量或多模态优势结论。

新源上传曾出现一次 conditional binary-write 的 `Broken pipe`；随后只读确认目标文件不存在，再按固定 payload/hash 完成 staging 与 commit。该传输失败保留在公开派生 metadata 中，不能记为 Cargo 失败或 helper 重跑。先前未知的只读 dep-info 快照没有重发，其未决输出没有参与本次资格判断。原 7fc 构建期 exit 254 的原因仍未确定，本次构建成功不会追溯证明其原因；原 331 gate 的一项断言失败和两项 TIMEOUT 保留原结论。

## 原件与公开表示

[ARTIFACT_IDENTITIES.json](ARTIFACT_IDENTITIES.json) 逐件绑定完整私有原件、脱敏后完整文本和公开 gzip 的 bytes/SHA-256。两份公开日志只替换私有宿主路径等识别信息，保留所有原行及空白；gzip 解压后即对应完整派生文本，没有摘录或过滤告警。公开 JSON 的真实 launch nonce 统一替换为 `<LAUNCH_NONCE>`；exit、witness 及 receipts 均为派生表示，source manifest 与 binding 保持原字节。witness 内保留的 exit SHA-256 指向完整私有原始 exit.json，不是公开脱敏 exit.json 的摘要。完整私有 tool 对象与原流保留在私有原件目录，由父任务按 Library 版本检查点另行归档；公开 metadata 不携带可逆编码的私有路径或 nonce。

- [HELPER_STDOUT.redacted.log.gz](HELPER_STDOUT.redacted.log.gz)
- [HELPER_STDERR.redacted.log.gz](HELPER_STDERR.redacted.log.gz)
- [HELPER_PREFLIGHT.json](HELPER_PREFLIGHT.json)
- [PROCESS_EXIT_WITNESS.json](PROCESS_EXIT_WITNESS.json)

