# 新 64 世界六分片评测：首片在前向前因 CPU 合同不一致终止

本次 E00 已完成唯一派发、权威终态观察、正常工件收集和资源释放。**没有产生任何 Actor 前向、表示重算或世界质量结果。** 当前 64 世界评测尚未完成；其余五片尚未派发，原 G 世界和三端点均保持原字节。

## 实际失败点

冻结入口要求本片的完整 `numerical_contract` 与生成 G 时的记录相等。E00 的 `run` 进入一次，第一条相等断言即拒绝，原异常为 `ValueError: same G numerical contract before E forward`。因此不能说 worker 从未进入，也不能把进程启动成功当作科学完成。

逐叶比较完整 G/E00 记录，1,482 项相同，只有五个 CPU 字段不同：vendor、family、model、model name 和 flags。G 记录的是 Intel Xeon，E00 新分配的是 AMD EPYC 7B12。两次均记录 OpenBLAS `Haswell`、版本 `0.3.31.188.0`、单线程；NumPy、已绑定源码/运行库文件、浮点环境和其余数值合同字段相同。原记录没有逐算子的 NumPy CPU 分派字段，故这些相同项目不构成跨 CPU 位型等价证明。

之前的映像来源门本次已通过。失败发生在更后的跨阶段数值环境相等门；不能沿用旧映像故障解释本次失败。

## 实际计数和资源

| 项目 | 本次原件记录 |
|---|---:|
| `stage_run_calls` | 1 |
| Actor 开始 / 完成 | 0 / 0 |
| 额外表示重算 | 0 |
| 完整世界 / 已核 G frame | 0 / 0 |
| 新世界抽样、训练、优化 | 0 |
| RESULT 写入前 CPU | 0.732523973 秒 |
| RESULT 写入前 child wall | 3.814586022 秒 |
| FINALIZATION 写入前 CPU | 0.734336986 秒 |
| FINALIZATION 写入前 child wall | 3.822749598 秒 |
| 科学提交次数 | 1 |

实际官方限制仍为 CPU 45/46 秒、wall 60 秒、地址空间 1 GiB、单 CPU affinity、nice 15、64 FD、单文件 4 MiB。未增加预算、修改源、换端点、重抽世界或自动重投。设备原始时间戳独立保留，不作为客户端日历日期。

## 终态与原件闭合

控制层的 execute 和 collect 均有完整、耐久、权威的 exit 0 回执。execute 的含义是正常完成控制流程；科学结果为失败。早期 `run` 收据中的 `ConnectionError/unknown` 被原样保留，后续同一身份的正式 observation 已确认 `failed`、执行停止、submit 1。正常 collect 最终为 `COLLECTED`，release 已确认。

全部 25 个工件和 2 份日志已在远端耐久保存，并独立取回、核验每件长度/SHA 和完整归档 CRC。工件合计 791,992 字节，连同日志共 792,439 字节；压缩原件包为 156,646 字节。独立后验审计另外绑定了实际 child PID/start ticks、科学源、正式资源回执、输入回执和失败 FINALIZATION。

两个“after”口径必须分开：官方父包装器确认私有输入在 child 退出后仍未改变；科学入口自己的 `original_sources_and_inputs_checked_after` 为 false，且 `runtime_after` 为 null。没有事后映像闭合，故这份失败前缀不能进入合格分片 union。

## 后继边界

后续研究需显式决定 G 固定图字节、E 实际浮点策略、V 精确保存数据分析之间的接口。可以依据源码提出新的合同；不能直接删去五个 CPU 字段后宣称原合同通过，也不能把混合硬件分片称为同一硬件策略的总体确认。

原六分片划分、三个端点、所有已发生失败和原资源限制保持。当前没有完整 E union，已审 V 分片源码尚未执行。原 28 项统计事件也未计算，不能用零前向失败推断模型好坏。

本报告的聚合字段见 `RESULT_PUBLIC.json`；源、原 RESULT、正式回执及私有归档身份见 `SOURCE_AND_RECEIPT_PINS.json`。公开材料不包含私有世界、模型权重、账号或完整运行环境。
