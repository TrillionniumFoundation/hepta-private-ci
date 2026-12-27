# 子空间复算及设备恢复

参见[方案](PROJECT_SPAN_PLAN.md)、[数值结论](PROJECT_SPAN.md)、[SDK 与模型口径](THREE_REPLAY.md)和[上轮编译与分发](COLLECTIVE_REPLAY.md)。生产原始输入的教学模型与逐题录用规则都沿用上轮固定版本，无需重新调用教师。此轮只在公开合成任务上使用执行器。每台设备接收 32 条训练表示及来源行动标识和 512 条评测表示，不随评测输入传目标。各端同属一个操作者，可从公开实验生成任务。没有隐私保证。

## 计算

下例在本目录内运行，work 是全新的私有绝对路径。lib 是上轮独立编译并校验通过的 collect_sum.so 所在目录。数值环境是 NumPy 2.3.5，单线程。SDK 复算还需按上述链接配置 NEIGHBOR 和隔离环境。

~~~sh
set -eu
umask 077
export OPENAI_AGENTS_DISABLE_TRACING=1
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export COLLECT_LIB="$lib"
python3 -B span_inputs.py . "$work/open"
python3 -B span_study.py . "$work/study"
cmp "$work/study/span_rounded.json" "$work/study/span_half.json"
cmp span_rounded.json "$work/study/span_rounded.json"
python3 -B span_repeat.py "$work/repeat" "$lib" "$work/open" . "$work/study/span_half.json"
cmp span_plans.json "$work/repeat/recheck/span_plans.json"
python3 -B -m unittest test_collect_peer test_collect_record test_span_cert test_span_cluster
python3 -B collect_execute.py span_plans.json span_cluster.json "$work/sdk.json"
cmp span_sdk.json "$work/sdk.json"
python3 -B span_execute.py span_rounded.json span_report.json "$work/many.json"
cmp span_many.json "$work/many.json"
~~~

[基生成器](span_inputs.py)在 open/projection.npz 落盘完整的右奇异向量、坐标、奇异值和词项，另生成各数组未压缩字节的摘要。[登记表](span_basis.json)中的矩阵以小端 float64 写入，部署输入为小端 int16。不同 LAPACK 版本可能改变末位和重根子空间的取向。不能用摘要相异直接判定数值结论相异。当前主试验以登记的两份整数矩阵摘要为界。归一化时空行仍为空，再补常数列。此轮直接使用归一化后的训练行，随机映射对照仍使用原二元词项出现表。

[评分](span_study.py)分别重建未舍入的半数门槛、按二进制 24 位小数就近取偶再比较的门槛，输出逐题选择和每种方法的证据。前者为大于等于 1/2，后者为大于等于 1/2−2⁻²⁵。两个文件逐字节相同，提交其中一份。对偶解用 90 位小数的整数作为近似证人，做两次残差修正。修正不构成假设，最终误差只依赖剩余残差的整数上界。报告中的 diameter_1e24 是分数区间宽度乘 10²⁴ 向上取整，worst_delta_1e18 是相对理想核的最坏分数差上界乘 10¹⁸ 向上取整。

## 两组独立执行

[物理报告检查器](span_cluster.py)在四个端点按本机、两机和全体合并生成的 12 份报告及完整通信帧上运行。逐帧确认并用独立的全行消元重新求解。共 72 个已核对模型实例，四端最终 6 个不同模型的决策还与[区间解](span_cert.py)比对。六种模型、三个阶段按固定归属实际重放 18×512 次。另一项[全面重放](span_execute.py)把 75 份完整配置的行动合并成 31 份不同向量，各在 SDK 运行 512 次，共 15,872 次。[结果](span_many.json)记录每份执行覆盖哪些配置。两次执行的任务存在重叠，不能把次数视作独立用户样本。

本轮每帧 15,816 字节。两次四端单向投递共 126,528 字节，合计 6 个模型。包括转发的逻辑帧，不含传输封装、初始模型与公共矩阵分发、日志或失败后的恢复。公用评测表示的 JSON 单份 110,896 字节。每个端点只计最后一轮记录中重放的两次六模型合并，HIA 侧含编码、边界与结果检查约 1.01–5.92 毫秒，Python 在已解码整数上求和约 0.08–0.46 毫秒。后者少了检查，不能据此比较底层循环快慢。整数证明不依赖运行时间。

## 确实发生的一次恢复

秩 1 完成本机报告后，首轮交换找不到程序文件。检查发现本机输入、原始帧和程序都不在该临时目录，收到的帧仍在。不推断原因。重新提供同一程序、公共表示与相同秩的训练输入，在该机重跑第零步。程序要求生成的整帧摘要与第一次完全一致，然后才重新读取收到的帧并继续。最初第零步的整帧摘要为 a8e5ded23a61c071921b015a5eb70eebaad1d040e76428ec520f0caba86d42f9。确认两台相邻节点对首轮结果相同后，四端完成第二轮。四份末轮统计摘要都是 86168959a18060d4d38b5fd423410e8bf1a0589fe06459ad1913e6c4cc2a30bd。恢复依赖外部仍能重新供应该端获准输入。缺失且没有副本时，本实验不具备自动补齐功能。

[本机入口](span_repeat.py)另启动独立进程逐步拷贝消息，重建行动与四机相同。重复运行的时间、进程开销和包含时间的报告摘要会不同。
