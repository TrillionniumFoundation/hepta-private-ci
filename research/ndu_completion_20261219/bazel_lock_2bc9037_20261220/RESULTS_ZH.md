# 固定容量候选的 Bazel 锁更新

**`just bazel-lock-update` 已在固定提交 `2bc9037ac0111337f283b1df22600023d3ea4415` 成功执行，命令耗时 255.302 秒，退出码为 0。** 工作树保持干净，`MODULE.bazel.lock` 前后内容一致，`LOCK_DIFF.patch` 为零字节。该必要锁更新检查已完成，无锁文件代码差异需要提交。

| 项目 | 记录 |
| --- | --- |
| 固定提交 | `2bc9037ac0111337f283b1df22600023d3ea4415` |
| 完整 Git tree | `431565a50162cae89e31144fd08e948e16725483` |
| 锁更新作业 | `1a2971c6fb8-d253-26fc` |
| 官方工具安装作业 | `1a297166489-d253-26bd` |
| 仓内 recipe | `bazel mod deps --lockfile_mode=update` |
| Bazel | `9.0.0` |
| 终态 | `succeeded`、exit `0`，输出完整/持久化/终态发布均确认 |

本次使用新隔离 worktree，最终容量候选的七个文件在执行前后逐字摘要一致。原有 b25 checkout 的 HEAD 与干净状态也在前后重新核对。可读提取见 [RECEIPT_PUBLIC.json](RECEIPT_PUBLIC.json)，权威终态的公开投影见 [TERMINAL.json](TERMINAL.json)。

锁文件执行前后 SHA256 均为：

```text
0e69d65397445cb33f2b811d46d221099452059e76433598586d646f7d8e6f29
```

## 工具来源与结果边界

从 [Bazel 官方 9.0.0 release](https://github.com/bazelbuild/bazel/releases/tag/9.0.0) 下载 Linux x86_64 binary 及官方校验文件。65,821,854 字节 binary 的 SHA256 为 `c44a93f25398c68f904fa1d19b61d321de6c0d2f09dca375d7bc0dc9b9428403`；Python 摘要与 `sha256sum -c` 均核对通过，实际版本输出为 `Build label: 9.0.0`。工具与输出目录只用于本任务，没有修改全局 PATH。

完整安装与锁更新的 stdout/stderr 均按原 byte offsets 收齐。安装权威终态见 [INSTALL_TERMINAL.json](INSTALL_TERMINAL.json)；锁更新过程见 [stdout.log](stdout.log) 和 [stderr.log](stderr.log)。原始 UTC 时间保留于收据，目录日期沿用研究任务标识。

stderr 保留了实际提示：`platforms` 声明 1.0.0、解析为 1.1.0；`rules_cc` 声明 0.2.18、解析为 0.2.20；另有 `libgit2-sys` 与 `libssh2-sys` 的 crate annotation 建议。命令最终返回 0；本次没有关闭直接依赖检查，也没有修改模块版本来消除提示。

此结果证明指定固定源码上的必需锁更新命令成功。Rust 编译、原四项回归与受影响完整包测试各有独立执行记录，其结果由各自真实终态决定。

## 原件与公开投影

完整私人原件保留于交付原件包。公开日志替换私人账户、路径和主机别名，公开终态省略 launch_nonce 并明确标记为派生公开投影；状态、退出码、源 SHA、命令与耗时均保留。[PROJECTION_MANIFEST.jsonl](PROJECTION_MANIFEST.jsonl) 逐文件记录保留原件与公开投影的字节数和 SHA256。`RECEIPT_PUBLIC.json` 明确标为派生摘要，没有冒充远端原始 JSON。
