# 主线 zbus 锁与消费者验证

本轮直接接纳固定主线 `035ae9492fb1b07572fdaf046dcec64ab56023cb` 的两份原始锁。实际 Linux 运行组合为产品基线 `4d4edaf51abe4276ed7170084b6fd6791e16177b` 加上述锁；`cargo deny --all-features --locked check`、原 `just bazel-lock-check` 成功，`codex-secrets` 15 项和 `codex-login --lib` 156 项全部通过，均无跳过。原格式命令也成功；没有 Rust API 改动。

根任务独立回读主线两个锁的 Git 内容并重算 SHA256；98 个消费者、声明、测试与 vendor 文件在两源间逐 blob 和模式完全一致。其余产品增量、完整新主线及最终 PR 未由这项验证覆盖。现有 keyring mock 用例不代表真实 Secret Service 交互。

升级使用 zbus 6.12.0、zbus_macros 6.12.0、zbus_utils 6.3.0，保留主线原依赖绑定。没有添加 advisory ignore 或重复补丁。原始标准 Bazel 生成候选与主线 MODULE 逐字相同，原、新锁的完整比较和源对应关系保存在私人原件。

[RESULT.json](RESULT.json) 包含命令、终态、耗时、日志摘要和完整归档身份。[ROOT_SOURCE_REVIEW.json](ROOT_SOURCE_REVIEW.json) 是根任务独立检查。完整归档保存旧候选 92 份原件、主线锁验证 21 份原件，根任务重新核对内外 manifest 全部字节和摘要。旧、新的同组 171 项不累加成不同测试。
