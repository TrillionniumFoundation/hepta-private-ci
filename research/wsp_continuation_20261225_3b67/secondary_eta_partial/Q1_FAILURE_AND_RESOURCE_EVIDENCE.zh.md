# 唯一 q1：部分完成与资源证据

原 v2 源码 `1284a542…`、协议 `b261c46a…` 只执行一次，原结果为失败，未重跑、未提高预算、未改 dual。原 RESULT 为 40566 B，SHA256 `1f8a9ca546b0e18c9d16384f5c974309abedf6884d5b789fea38f1fc3808aaff`。它没有完整全 η 上界字段。

## 完成到哪里

10 个初始输入身份、原 1469 个对偶列、5872 项 secondary 系数绑定、276 项 η 来源全部通过。完整写出 67 个点证书，ordinal 0–66，均记录为 `retained_above_existing_U11_upper`，没有排除任何一个。第 68 个点已做完列验证，但在形成 `minimum_column_after_additional_mass_repair` 的 Fraction 最小值记录时进入超时处理；没有写出该点完整证书。

原计数保留为 100257 个局部系数列、99824 个非负列、68 个 free τ 核验和 67 个完整点证书。三段 interval、195 项完整覆盖以及源程序的最终 10 输入 postcheck 都没有到达。不能把它称为全 η 完成或把第 68 次列检查当作已持久证书。

独立只读保存检查 `audit_preserved_failure.py` 验证全部 70 个已存载荷 hash、67 个证书回执和原失败状态，没有重新算任何数学列、LP 或 PMF。它另行在失败后读取 10 个输入，均与原 pin 相同；这个事后检查单独记录，不将原运行 `completed=false` 改成成功。

## 资源设置与实测不能混称

| 项目 | 原记录 |
| --- | ---: |
| 请求 RLIMIT_CPU soft / hard | 60 / 65 秒 |
| 请求 alarm / 外层 timeout | 90 / 95 秒 |
| 源程序 CPU（最终文件写入前） | 69.824539830 秒 |
| 源程序 wall（最终文件写入前） | 70.709103272 秒 |
| 外层该子进程 user + system CPU | 69.904888000 秒 |
| 外层 wall | 70.805706027 秒 |
| 峰值 RSS | 70444 KiB |
| 外层超时 | false |
| 返回码 | 1 |

源码在读取科学输入前调用 `setrlimit(RLIMIT_CPU,(60,65))`、地址空间和文件限额，再安装 SIGXCPU 与 SIGALRM 处理器。运行已越过这些语句并完成 67 点，说明这些调用没有立即抛出异常。**原程序没有调用或保存 `getrlimit` 回读，也没有保留运行中的父/子实际 limits 快照。** 请求值不能代替实际 enforcement 证据。

原 traceback 是 `record(min(after[:tau]))` → `Fraction.__lt__` → `timeout` → `TimeoutError`。SIGXCPU、SIGALRM 共用同一个 handler，handler 没有记录 `signum`；因此原件只能证明该 handler 路径发生，不能事后精确确定是哪一个信号。外层没有触发其 95 秒 timeout。

CPU 记录不是把 stdout 字节数或其他实验累计时间当成该科学运行时间。源程序使用本进程 `time.process_time()` 的起止差，外层使用该唯一子进程前后的 `RUSAGE_CHILDREN` 差；两者相差约 0.08034817 秒。源 CPU 采样发生于异常 traceback 之后、finally 开头少量 bookkeeping 之后，且先于最终 RESULT/ARTIFACTS 写入。原件没有为信号交付、异常格式化与 finally 分别计时，所以不能断言这约 9.82 秒超出值由某个具体阶段造成。

**为什么观测 CPU 超过 hard 65，现有保存证据不足以确定。** 本次不宣称 hard 65 被严格执行，也不拿新进程的 getrlimit 代替已终止进程的缺失历史值。没有为解释此问题另跑资源压力试验或重新运行科学源码。

## 剩余范围

完整双 law 全 η 上界仍是此前已验证的安全范围；本次 partial 没有把它收紧成全局结论。原 fixed-(1,1) 上界、已完成 primary 276 项筛选、全部新失败与已写证书均保留。任何更便宜的解析代替或新的执行协议必须单独冻结，不将未完成的本次运行改名为成功。
