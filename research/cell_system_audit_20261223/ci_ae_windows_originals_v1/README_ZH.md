# ae 原 blocking-ci 的 Windows 失败

这批原件来自 blocking-ci run **51470288349**，head **ae3eabdeea4cd5cb2df8d5667d0cbff3ff7c4862**，实际检出 merge **2c859b801c7dd70e68b675c2a9ed811db267c2bd**（8ff72549 + ae）。root 已读取 GitHub 完整 41 job 原 API 与两份实际日志的六段完整字节切片，未重新执行 build/test。

## 实际终态

完整工作流为 23 success、11 cancelled、4 failure、3 skipped。四个 failure 是 Windows shard2、shard3 及两个汇总门；不能说成四个独立测试失败。

| 原作业 | 实际失败 |
|---|---|
| 159058371074，Windows shard2 | Worker 的五个 feature_control_v2 测试发生 Windows Os33 文件锁读取/写入失败 |
| 159058371102，Windows shard3 | Neuron composite bounds 的一个测试发生同类 Os33 |

此外，exec_fork 的一个原 attempt 中 wiremock 期望两次匹配请求、实际一次；最终该 target 为 **FLAKY**。日志“failed in 1 out of 9”是 Bazel 汇总，不能扩写为九次重试或另一个最终失败 target。重复打印同一失败日志也不增加失败测试数。

这与 V8 workflow **51470288196** 的八个 Linux BuildBuddy capability failures 是两个不同的 workflow。不能把当前产品 CI 的未通过统一归因于连接故障。旧本地定向/全套资格不替代本次真实 Windows runner 结果。

## 证据范围

两个原完整日志分别为 9,203,325 B（2e44bca820006b99aa518b2b4b22f855a2b8d76f0cb6125a3ee74ec53c4213b8）与 8,851,462 B（39207510446c11ca8a6800e33f347e9029a7240492d06f964638fc829a6f42a6），已在原收集目录保留。当前提交提供完整原 API、原字节切片、行号上下文、切片 byte offsets/SHA 以及 root 复核记录。root 未重新读取整份约18 MB日志，不将局部日志复核冒称完整字节重审。

正在根据这六处真实失败定位最小持句柄测试修复。这里没有报告修复已通过，也没有重新触发原失败 CI。
