# 复验与导出

需要并列的 [frontier](../frontier/) 和 [scan](../scan/) 源码及其中的公开结果文件。环境采用 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0，Linux 单线程 BLAS。除重新求解外的模型运算不要求 SciPy。所有命令均从本目录运行，保留 Python 的断言。原始归档适用 [scan 的输入校验规则](../scan/REPLAY.zh-CN.md)，代码不执行归档内的启动程序。

## 直接检查

~~~bash
python3 -B check_archive.py
python3 -B test_slots.py
~~~

第一条只依赖标准库，核对文件摘要、中心和方向的二进制规范散列、整数误差扣除、所有预算与 11 个重放结果之间的关系。第二条需要 NumPy，构造 19 个独立开关，故意翻转一条轴或把一条轴混入固定位置，验证两个错误模型均被识别，并测试撤回和编码。它们不重新计算原网络激活。

## 生成一份可逆的物理写入

~~~bash
A=/path/to/EXECUTION.tar.gz
python3 -B codec.py --archive "$A" --verify
python3 -B codec.py --archive "$A" --mask 8447 > chosen-patch.json
~~~

8447 表示本次改变 9 个旧位置的前缀方案。合法掩码从 0 到 524287，第 i 位对应 [budgets.json](budgets.json) 中 controls 的第 i 行，从零计。两类模型散列须分开解释。budgets.json 是未压缩表构造的头，codec.py 采用 7,998 字节压缩表，直接重算的 14 个代表散列见 [schedule.json](schedule.json)。预测目标一致，浮点字不同。codec.py 从共同起点和表构造真正的权重差异，记录改前和改后的每个浮点字，检查正向应用及逆向恢复。这里只输出 JSON，不覆盖模型。

## 从原始参数验证

如有先前由同版本 frontier 生成的严格一致缓存，可以复用目录 D 并省去 states.py。否则由下列命令重新计算。隐藏缓存约占 980 MiB。传入的 D 首次生成时须为空。提供独立 ARTIFACTS.json 副本时，含 --archive 的命令还可追加 --index 指向该文件。

~~~bash
D=$(mktemp -d)
python3 -B ../frontier/states.py --archive "$A" --work "$D" --verify
python3 -B integer.py --work "$D" --verify
python3 -B compact.py --work "$D" --verify
python3 -B budgets.py --archive "$A" --work "$D" --verify
python3 -B schedule.py --archive "$A" --work "$D" --verify
~~~

integer.py 和 compact.py 校验缓存来源和隐藏值摘要后，直接针对发布的参数重算符号一致性界。budgets.py 从原始输入和权重重新执行一次完整 Transformer，逐个评分位置对比隐藏值，在末层分成 11 个不同读出。它还逐项核对每次改动、所有 59 个位置的预测散列和旧任务评分首选变化。schedule.py 复核所有 524,288 种选择编码、压缩表代表解、事件重排与完全撤回。选择编码的遍历不等同于遍历所有模型推理。

## 重新求解和测时

~~~bash
python3 -B evaluate.py --archive "$A" --work "$D" --verify
python3 -B train.py --archive "$A" --work "$D" --verify
python3 -B prove.py --archive "$A" --work "$D" --verify
python3 -B timing.py --archive "$A" --work "$D"
~~~

最后一条可选，仅用于 Linux 的进程 CPU、墙钟与峰值常驻内存测量，依次复跑 train、prove、integer。各脚本运行时分别做加载及摘要核对。计时随机器和并发负载变化，程序不强求时间逐项一致。本次记录来自相同环境下重解共同头和 19 条轴、重复扫描步幅、重算整数界。训练轨迹、全部系数、步幅诊断和整数证书与首轮逐项相同。不同 BLAS 或 SciPy 版本可能产生不同的最优路径或隐藏值。整数证书只约束已发布的表和明确的隐藏缓存，不能自动转移到其他模型。

本次从父模型重新执行了一遍 11 路共同前向，没有再重复第二遍相同的 11 路完整重跑。白化对照、三个压缩表和乱序试验均生成过一次，压缩表写入另由 codec.py 复算。盲测、云端执行、低精度隐藏层和多机一致性均未据此验收。
