# 确认64原AST资格：独立只读审查 v1

审查协议SHA：`95097fcbb8754a66bb8bef1e05bf9a39152c125d1b61a74f8a3c816524837cc4`。审查者只读取源码与manifest元数据，没有打开64个世界/Checkpoint的内容，没有运行Actor、DP、PMF、NumPy或新云请求，没有改写受审文件。

## 科学与信息域结论

支持其严格两阶段顺序。`rebuild_actor.py`只从allowed模型、world、同源源码和profile构建两父输出；`allowed_actor.py`直接选取原始AST节点，不施加MatMult替换，原predict仍有两次NumPy `@`。完整57,622次调用、两父各28,811状态、E6额外28,811次public_features均有封存前的硬计数条件。

所有64世界、forward50、动作、X85、profile前后和输入pin通过后，Actor阶段才写SEALED_ORIGINAL_ACTORS。比较进程先核完整输出manifest及文件集合，再打开旧输出payload。Actor的Python open白名单不包含旧数值结果路径；依赖目录仅为ROG的标准库和NumPy目录。该审计机制按说明属于Python级文件访问合同，不是操作系统安全边界。

旧评价的实际策略来源已追到原 `old_evaluate.py`：读取candidate目录动作；其冻结`legacy_reuse`与`action_reuse`均为空，所以两父legacy值确实使用这些动作求值。新比较代码不仅依赖128个预绑定hash，还逐字读取旧evaluated-action并与旧Actor动作比较。新旧Q均在同一mask下重新做first-legal解码。

复用规则正确地以“两父完整动作均不变”为条件。固定raw law、状态、mask、支付及动作相同时，所有policy值、费用路径PMF和占用量相同；同时固定E6参照，才能复用R3相对E6的changed/firsthit。若任一父动作改变，源码对该世界两父×两law全部重算legacy DP、posterior-canonical DP和完整二元PMF，每类最多256次。它没有依据微小forward差异直接推断policy值不变。

新PMF重算检查质量、canonical均值、调用/Continuation以及相对E6 firsthit。原PMF复核的是保存质量、均值、占用总和/调用和CVaR的身份；原occupancy逐节点的传播方程以及原firsthit并未重跑，其可信性依赖已固定旧评价源、原封存结果和hash链。这个复用范围应保持原样表述。

profile与原producer一致只是限定数值合同；源码明确保留历史未记录的完整dispatch/FPE字段为未知，也明确新事件不是历史同一进程或同一原始epoch。固定raw law复用也不表示重新由本次Actor构造了一套新law。

## 资源合同需要执行前修订

v1有完整最终接纳门，但不能证明所有失败路径都严格不超过合并消耗上限：

1. `run_event.total_cpu()`只含controller自身和已退出子进程的RUSAGE_CHILDREN。当前运行子进程的CPU到退出才加入；两个各300秒子额度再加controller，理论上可以先超过600秒，再由终态门拒绝。100% CPU quota控制并发速率，不等于合并累计CPU秒预算。
2. Actor与comparison各128MiB、execution另16MiB；总量由轮询和终态检查，单次写入前没有共享余量。因此最终拒绝不等于所有途中写入都不会越过256MiB。
3. TERMINAL_RESOURCE_CHECK中的output_bytes在写该文件之前采样，未包含收据自身的字节。应预留并计入最后收据的输出，而不是将写前采样称作全部最终输出。

建议保留原v1冻结记录，在无科学执行的条件下采用总预算内的子预算和controller/终态余量，形成独立v2冻结；科学输入、57,622次调用、比较和重算规则保持不变。root已将此修订交由hia_runtime_audit处理，待diff再次只读核验。

准备的正式H入口声明单核、nice15、MemoryMax2GiB、930秒监督超时；实际资源合同启用仍需由正式H启动/结束回执证明。本审查不把准备文件当作已发生的执行。

## 身份与审查边界

18份受审源码的完整bytes/SHA均与协议相符。本机Python3.12生成的`ast.dump`摘要与原ROG Python3.14冻结摘要不同；该格式身份不具有本次已证明的跨版本保证，本审查以原源码逐字匹配作为源身份依据，没有据此推断算术发生改变，也未改写原AST摘要。

此结论仅支持所列源码的阶段顺序、复用依据和失败记录逻辑。v1没有执行；预算修订审阅完成后，是否派发唯一资格事件由root按新冻结协议决定。
