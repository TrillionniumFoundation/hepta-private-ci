# 复算入口

使用 [scan 的输入说明](../scan/REPLAY.zh-CN.md) 指定的 EXECUTION.tar.gz 及相邻 [frontier](../frontier/) 与 [scan](../scan/) 源码。固定归档 SHA-256 为 d18552fd10126575faff0d91c9272429427a03f26ebc40f5515d7eed2b454c67，程序读取归档数据并核验原始清单，不执行归档 Python。共享工作机为 Linux x86-64，Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0。脚本强制 BLAS 单线程。不要关闭 Python 断言。先做不依赖原始参数归档的校验。

~~~bash
python3 -B check_archive.py
python3 -B report.py --verify
python3 -B test_losses.py
python3 -B test_adam.py
python3 -B test_threshold.py
python3 -B test_online.py
~~~

前两条只用标准库。第一条检查归档文件、重新选择所有候选、对齐模型和组别、核对在线轨迹与阈值。第二条从原始计时重建分项账本。后四条检查投影、共轭梯度、分差和交叉熵梯度、偏置优化、浮点并列和舍入消去及 930 种分片子集。

## 重建输入包和固定读出

从当前目录执行。临时工作目录预留 1.5 GiB 以上。先比较真实网络前向和原始固定测试预测，生成按组隔离的 float64 隐藏表。随后仅用已选参数重放两套固定测试和全旧检查。以下命令均保留断言，不写回本文档。输入归档以外的原始权重与缓存不会随结果一并上传。

~~~bash
A=/path/to/EXECUTION.tar.gz
D=$(mktemp -d)
python3 -B prepare.py --archive "$A" --work "$D" --verify
python3 -B judge.py --archive "$A" --work "$D" --verify
python3 -B compare.py --archive "$A" --work "$D" --verify
python3 -B additional.py --family adam --archive "$A" --work "$D" --verify
python3 -B additional.py --family scalar --archive "$A" --work "$D" --verify
~~~

准备阶段核对 20,910 条互不重复命令的全分区索引。取旧命令的原始父模型首选作为旧拟合与旧选择目标。单独的 audit.npz 含所有旧真值，只有评估阶段使用。三个拟合程序不加载该文件和测试分组。相同仓库内分阶段访问和脚本断言并不构成独立第三方盲审。

## 从训练数据重新求解

~~~bash
python3 -B fit.py --archive "$A" --work "$D" --verify
python3 -B adam.py --archive "$A" --work "$D" --verify
python3 -B scalar.py --archive "$A" --work "$D" --verify
python3 -B threshold.py --archive "$A" --work "$D" --verify
python3 -B online.py --archive "$A" --work "$D" --verify
python3 -B repair.py --archive "$A" --work "$D" --verify
~~~

完整复算会重新花费前向与优化时间，尤其是全七行多类分差以及 126 次全域检查。计时和峰值内存不参与 --verify 的相等断言。原始数据、非计时浮点值及模型散列严格比较。切换硬件、BLAS、SciPy 或 NumPy 可能改变优化轨迹和末位舍入。主实验的初次未完成进程没有纳入完成运行账本。只报告成功运行的各阶段计算时间，不能把它们理解成全部研发成本。所有实测都在单台共享 CPU 完成，未获 HeptaRuntime 的云端执行编号。

各个预先写下的计分规则分别见[主比较](protocol.md)、[交叉熵 Adam](adam.md)、[单偏置](scalar.md)、[随机配对](threshold.md)、[分片撤回](online.md)、[拒绝后的投影](repair.md)。它们为本次工作内的实验记录，未提交给外部预注册平台。配对说明中提到的开发选择在候选拟合完成后、固定分区评估前执行。计时的每个数组依次是进程秒和墙钟秒。拟合结果、分区结果、审计脚本和摘要一并保存，重建的大型浮点缓存不随包分发。切点与分片的压缩数字载荷不含模型身份，运行前必须核验配方、词表、网络参数及舍入流程。
