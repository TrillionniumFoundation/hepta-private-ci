# 只展开八字节读写，HIA 局部时间约减半

[试前条件](HIA_BYTES_PLAN.md) · [原始程序](HIA_INTERVAL.md) · [变体生成](interval_variants.py) · [C 对照](interval_scalar.c) · [计时器](interval_measure.py)

**两台设备的两项最大规模对照均通过。** 每组 11 轮里，完整展开每轮都比原循环快。整个工单程序第一台设备从 14.12 到 13.37 秒，第二台从 16.26 到 15.95 秒。两次都是单次进程 CPU 计时，包含模拟器和回放核对，不能据此承诺服务延迟改善。

## 逐项核验

HIA 主入口在四种构建下原文一致。只改定长小端字的读取、写入或两者。八个偏移固定为 0 到 7，位移为 0 到 56。每个被读写的字原先都由外层范围检查包围。写入只发生在原位置，辅助函数不跨字。没有把校验移给调用方。所有版本分别编译两次。两台对应 HIA 对象和共享库的摘要一致。C 对照分别用 GCC 14.2 和 13.3，产物不同。

每版本每设备都先比较原 4,487 个用例。计时前再次全量复算。原始和全部展开的 HIA 独立重放完整的 96 条在线流及保留任务，输出与[已有结果](interval_replay.json)字节相同。[重放耗时与摘要](interval_replay_times.json)只对应这两种 HIA 实现。C 使用同样的外部布局、同样的返回规则和独立的实现，可用固定宽度 memcpy 读写完整机器字。没有把 C 作为 HIA 的替代后端。

## 配对时间

最大规模为 4,096 条记录或候选、64 个列，单位微秒。先预热，11 轮中每轮随机交错各实现及测量方法。前五列为预绑定缓冲的单次调用中位数，仍包含 Python 到动态库的调用与状态检查。Python 参考包含解码和构建返回值。最后一列为同轮完整展开时间除以原始时间，再取中位数。

|设备与操作|原始|仅读|仅写|完整展开|标量 C|Python|配对比|
|---|---:|---:|---:|---:|---:|---:|---:|
|A 合并|2,728.04|1,806.36|2,490.60|1,288.93|15.04|1,943.90|0.472|
|B 合并|3,541.97|2,246.98|3,231.36|1,725.00|20.83|3,047.72|0.481|
|A 选择|938.73|458.09|945.50|455.67|8.69|748.69|0.478|
|B 选择|1,284.85|643.78|1,283.91|641.40|9.38|929.05|0.499|

读取决定主要改善。选择器只写两个字，仅展开写入在 A 的配对比为 1.00144，5/11 轮更快。两台大规模完整展开都快于 Python 解码参考，仍明显慢于标量 C。每次重新申请并核对所有缓冲时，两个候选的完整展开在 A、B 分别为 10.23、12.31 微秒，原始为 10.78、12.66 微秒。在小动作集合里，跨语言开销很重要。

[设备 A 原始记录](interval_time_A.json) · [设备 B 原始记录](interval_time_B.json) · [A 中位数](interval_medians_A.json) · [B 中位数](interval_medians_B.json)。每个三元组为单次纳秒中位数、对应同轮比值中位数、严格快于原始的轮数。只有 Python 参考拿预绑定原始作分母，带缓冲版本拿带缓冲原始作分母。记录的是受限机器上的交错测量，不能直接外推到 GPU 或基础模型。

## 复现

沿用[原构建](HIA_INTERVAL.md)的环境与整数表，使用新的空输出路径。用 [test_interval_measure.py](test_interval_measure.py) 复核已提交的轮次、输入和产物绑定。这里不要求读者的本机重现相同速度。

~~~sh
python3 -B interval_variants.py "$HEPTA" "$work/hia/native-compiler" "$PROBE/hia_residual_probe.py" "$work/variants"
python3 -B interval_measure.py "$work/variants"
for version in original both
do
  python3 -B interval_ticket.py "$TICKET_API" "$work/variants/$version" "$work/book.json" | cmp - interval_replay.json
done
python3 -B -m unittest test_interval_measure
~~~
