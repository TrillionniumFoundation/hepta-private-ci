# 重放四端无中心求解实验

[三教师事实记录](THREE_TEACHERS.md)给出来源版本和合格条件。[固定投影](collect_project.py)中词项和 Q 原文平均向量分别投到 31 个方向，逐行归一化到长度 4 再放大 256 后就近取整，补一列常数 256。这里公开的只有[合成训练投影](collect_train.json)、[合成评测投影](collect_eval.json)、[元数据](collect_info.json)与可重建的行动。词项表示有一个空行，Q 表示没有。[输入分配](collect_inputs.py)先确认教师验收，再生成每台设备的训练条目。各端均可见公共的评测表示。

## 两轮

第 0 步，每台设备从本端训练条目计算三份版本的两类统计量。第一次交换 0 与 1、2 与 3。第二次交换 0 与 2、1 与 3。各端单独启动[端点程序](collect_peer.py)，消息内容仅为上一步统计量和范围绑定，转发不做加法。每轮都重放前一步并验证重复投递内容相同。收据的 first 表示文件首次建立，同一输出重复写入不会改变内容。文件不是并发持久化数据库，实验假设同一设备的同一会话串行执行。

[统计量](collect_stats.py)用整数二阶和及交叉和，正则项只在求解前添加一次。每个版本都做整数消元、回代和复乘。分数达到半数即通过，位掩码低位到高位为订单、商品、账户和计算器。合并后每台设备都能看到所有统计量。范围和一致性核对只能防止本程序接受错误的实验配置或数据损坏，不能证明某条训练记录有独立授权。

[独立复核](collect_audit.py)逐行生成增广矩阵，再以整数消去主元上下两侧。核对每一组的矩阵、系数、所有动作和版本。七个不同端点集合、两种表示、三个时期，一共 42 个不同配置。四个端点和三次输出共 72 个已验模型实例，每个给出 512 个工具集合。只有固定归属下的 9,216 次应用实际执行 SDK。报告中的四端时间是各自进程内的测量。后续单机重放会有不同的时间和报告摘要。

## 命令

在本目录运行，使用 [HIA 固定编译环境](HIA_INTERVAL.md)与[开放权重及 SDK 环境](OPEN_RUN.md)。HEPTA、COMPILER、PROBE 指向已经固定的源码、原生编译器和探针目录，work 是空的私有绝对路径。重放四个端点不需要本地模型文件。若还需从 Qwen3 重新生成表示，可额外运行最后一组。

~~~sh
set -eu
umask 077
export OPENAI_AGENTS_DISABLE_TRACING=1
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B collect_build.py "$HEPTA" "$COMPILER" "$PROBE/hia_residual_probe.py" "$work/lib"
python3 -B collect_inputs.py . "$work/input"
python3 -B collect_repeat.py "$work/repeat" "$work/lib" "$work/input" .
cmp "$work/repeat/recheck/collect_plans.json" collect_plans.json
COLLECT_LIB="$work/lib" python3 -B -m unittest test_collect_peer test_collect_record
python3 -B collect_execute.py collect_plans.json collect_report.json "$work/collect_sdk.json"
cmp "$work/collect_sdk.json" collect_sdk.json
~~~

单机复现用子进程和独立文件夹模拟四个端点，直接传递原始消息，已核对全部应用计划。原始运行是四台物理设备通过设备连接交换原始帧。只读检查发布结果时运行 test_collect_record，安装 NumPy 即可，不需要执行二进制。

~~~sh
python3 -B collect_project.py "$MODELS/q" "$run/engine.so" "$work/features"
cmp "$work/features/collect_train.json" collect_train.json
cmp "$work/features/collect_eval.json" collect_eval.json
~~~

相同模型下，数值库、压缩库或设备差异都有可能改变文件。遇到不一致应分别重算坐标、动作与终态，不能继承原有运行的时间和资格。
