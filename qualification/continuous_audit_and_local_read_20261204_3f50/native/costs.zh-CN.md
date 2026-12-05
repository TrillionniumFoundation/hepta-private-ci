# 七条既有原生命令的耗时索引

本索引只读现有回执与日志，不查询远端、不运行任何项目命令。四次 build 与三次 Worker 共七条；其中六份完整 receipt/terminal 当前本地可读，第二次 build 的整份本地 receipt 缺失，保留原远端路径/SHA、实际成功 V3 的已绑定 predecessor 字段和原失败 binding。

| 记录 | 原命令墙钟秒 | 原命令退出 | qualification | 原生测试数 |
|---|---:|---|---|---:|
| build-1 | 600.151580744 | -15 | False | 0 |
| build-2 | 600.255272992 | 原失败；本地精确退出码缺失 | False | 0 |
| build-3 | 101.243576225 | 0 | True | 0 |
| worker-1 | 600.178457845 | 143 | False | 0 |
| worker-2 | 189.036387359 | 101 | False | 0 |
| build-corrected-imports | 4.289085442 | 0 | True | 0 |
| worker-corrected-imports | 33.477822868 | 101 | False | 0 |

这七条原 command_seconds 合计 **2128.632183474954 s**；其中三条 Worker 合计 **822.692668071948 s**。最新 Worker 为 33.47782286792062 s / Cargo 101 / 八个 E0432 / 0 测试。

这些数据不是持续审计墙钟、全系统 CPU 总账、训练时间或完整工作区资格。controller_elapsed 包含其 command_elapsed，不能重复相加。两个原 UNKNOWN 及 cancel_unknown 没有可靠终态，未据此补造成本。第二次 build 的产物 AssertionError 与其原命令超时分别保留，不把后验错误说成 Rust 编译错误。

INDEX.json 逐条提供可读本地原件、原远端 receipt/terminal、SHA/size、CPU 限流差额、内存峰值、后验失败及事实来源。所列数值均由原件字段提取，未新增实验。
