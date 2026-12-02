# 原生编译器环境更正：1.96.0

本记录明确替代 #7953 与 #7956 初始环境说明中的 Rust/Cargo **1.95.0**。
这个数值来自 `codex-rs` 之外的主机默认版本查询；实际 test/fix 命令的工作
目录是对应 checkout 的 `codex-rs`，其中已提交的 toolchain 固定为 **1.96.0**。
这是元数据错误，不是重新运行或重新解释测试。原 environment 文件、原始
nextest 日志、源码 manifest 与 256/260 项结果均保留。

`environment-correction.json` 的 `supersedes` 精确列出原 PR、提交、文件与
被更正字段。该记录包含以下相互核对的证据：

- e74/ABI 源树的 `codex-rs/rust-toolchain.toml` 内容和 SHA256。
- 显式在各自 `codex-rs` 执行的 `rustc -Vv`、`cargo -V` 和
  `rustup show active-toolchain`；均显示 1.96.0，且没有 `RUSTUP_TOOLCHAIN` override。
- 两个原生执行各自专用 `target-cell-84ee/.rustc_info.json` 的完整无损压缩
  和 SHA256；编译缓存记录的 rustc 同样是 1.96.0，提交
  `ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96`，LLVM 22.1.2。

这里的环境查询和缓存核对发生在测试后，时间明确记录为 `observed_at`，
不伪装为原测试开始时采样。它纠正工具链说明，不替代原测试命令或原结果。
#7956 的 ABI 源码提交 `e7ce4f83a805a00eb6b9c5aad9490c96a0a199ab` 保持冻结；
其 PR 正文指向本更正，并由后续组合资格记录继续独立采集正确工作目录下的环境。
