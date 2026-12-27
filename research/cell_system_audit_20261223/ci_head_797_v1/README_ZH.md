# 当前 7974473 的七项发布构建失败原日志

观察点为 2026-12-23 17:35 UTC，代码头 `79744739890e7f8c48455d95602b6e18e09a2fe1`。61 个检查中，21 success、4 skipped、1 neutral、7 failure、19 in_progress、9 queued。这是该时刻快照，不是所有 CI 的最终结果。

对当时已完成的七个失败逐个读取其本次原始 job log。七个均在获取 `v8+`、计算 Bazel repository mapping 时报告 BuildBuddy remote capabilities `UNAVAILABLE`，随后 exit 37；尚未进入这些任务的实际目标编译。没有用旧提交的基础设施失败替代本次日志判断。也没有因此声称代码或发布构建已经通过。

完整原检查响应、七份各自的完整日志、独立分类和传输状态保存在 `ORIGINAL_LOGS_V1.tar.gz`，共 12 个成员、134,054 B，SHA256 `a877f1f33b5b33520d57998dc84421a6f1197623a6783d2e38ab236bf1961390`。返回的解码日志按原 UTF-8 内容写入；未删去失败或把命令脚本中的 echo 当成实际错误。每一项实际错误行与 job URL 在 `ROOT_CLASSIFICATION_V1.json`。

初次远端保存请求因 1 MiB stdin 参数上限被拒绝，没有产生有效 job；分成两次有界写入后，原日志保存 job `1a2a3fb3dc7-d253-14a17` 与原包收集 job `1a2a3fc854f-d253-14a3e` 均实际 exit 0。该事件仅是传输包装，新增 build/test/native 均为 0，未触发 CI 重跑。

其他仍在运行或排队的工作、旧 Windows shard 缺失的测试 stdout、当前提交 CLI 独立构建，均不由这七份日志关闭。Rust lint/format 汇总检查成功也不代表所有跨平台 tests 已成功。
