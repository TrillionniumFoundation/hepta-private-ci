# 正常 filetrace V1：启动 tracer 前的源身份拒绝

## 实际发生了什么

正常任务框架确实启动了这一次诊断 operator；其权威终态为 failed、exit 2，外层日志完整且持久。operator 在源身份前置门拒绝，记录 `pin_sha`，终态回读又记录 `post_identity_pin_sha`。

失败角色为 **colab_entry**。固定请求顺序是 bootstrap、cleanup、colab_entry；source_before 恰好只有前两项。最终检查对全部角色逐项处理，source_after 除 colab_entry 外其余角色通过。这与固定 normal_trace_operator.py 219–221 和 318–324 的控制流一致。

原请求对 colab_entry 绑定 1030 B / e5ceac02589468b6d14b88891a55abcb2181aaed13e67487292df21c3d904c96。失败读取没有发布实际内容或实际摘要，因此这些值仍为 unknown。本轮不猜测是谁修改、何时修改、变成哪个版本，也不把失配内容替换进原请求。

## 未到达的操作边界

原始记录与冻结单一启动路径共同支持：

- tracer_spawn_attempted=0、tracer_spawn_completed=0；
- run_marker_created=false；
- normal CLI / normal plan 调用为 0，science execute 为 0；
- 本次未执行 SDK/provider、认证或模型；
- trace=null、normal_projection=null，三个内部流读取字节均为 0；
- streams_complete=false 表示这些诊断流没有建立，不等于外层任务日志丢失；
- cleanup_completed=true、terminal_unknown=false，没有遗留本次 tracer 子树。

因此这是**诊断 operator 的源校验失败**，不是一次正常 plan 的 provider 失败，也不是对先前 dependency_missing 根因的新定位。normal_plan_effects 原值 not_observed、源前后比较 false 均保留，不改写成后端恢复或云实验完成。

source_prepost_equal=false 的两端集合本来就不完整：前置检查在第三项停止，后置则继续核其他项。它不能单独证明所有源在执行中发生变化；同样不能声称前后整体身份已通过。

## 日志、工作量与成本

外层 stdout 为 3091 B / 0957207de9e1b8e4a2b79ec51b958d8d79e84ffd65e831ce81e48d2fd7069d25，stderr 为 0 B；正常任务终态确认无截断、已同步、output_complete=true、output_durable=true。保留的解析结果为 3780 B，两者 JSON 语义逐字段一致。它们的不同字节数来自格式化，不是不同实验。

实际计数：

| 项目 | 原记录 |
|---|---:|
| pin_reads_attempted | 17 |
| pin_reads_completed | 15 |
| pin_bytes_read | 10138598 |
| stream_reads | 0 |
| tracer spawn attempted / completed | 0 / 0 |

这些读取字节包含身份检查工作；不是模型权重下载量或科学输入消费量。

operator 本体 user CPU=0.005181999999999992 s、system CPU=0.008948 s、elapsed_body_seconds=0.0225022170052398、peak RSS=35624 KiB。该范围排除解释器启动和外部服务。外层完整 CPU/wall、整树 cgroup 成本、外部 provider/service 费用没有完整观测，保持 null，不由时间戳差推算。

实际内部限额为单核、AS 1 GiB、CPU soft/hard 60/75 秒、nice 15、core dump 0；外层请求是 200 秒、CPU quota 100%、memory max 1 GiB。这些是准入上限，不是消耗量。

## 精确来源与后续边界

- 原解析结果：3780 B / 8d0be74a707af75dd14d1de1a2d1056814cf3eb3844f3ffd6bead84135bb2554。
- 完整原始工具观察：19716 B / 24028ee0954855c37507a488deadbc5ef9cabae2db8fc7ed45f7133e281959de。
- 原诊断 stdin：3121 B / 3792ecbbeade8d7ef5c4a3faace835c2b5da6d87da8f6aa5a474bc61b51e7881。
- 原外层 request：3924 B / 48fbd4d52be0135f3e7b2a12e7b66d022d50ba418a0afb9a663ba1676768eb51。
- 冻结 normal operator：18433 B / ffa2a9710b92c9b9e4ecc13d69befa4893f1ba2961fd68e335276c7ba7ac2ea3。
- 原 source freeze：5476 B / 8bb8d27923066fd0f9cb857343741377589b6d61328bbc86fd2cc34a0b338ac8。

本次整理没有修改固定源、request、pins、guard 或 release；没有启动新的 H 请求、SDK、认证、测试、计划或模型。旧失败和原 UNKNOWN 记录均不被本次保全关闭。
