# 首层已安装驱动矩阵的 HIA 实测

[改写后结果](hia_probe.jsonl)与[未改权对照](hia_parent.jsonl)只测第一层独立单事件。每档实际读取输入投影、第一层 drive 和 time 的权重与偏置共六个张量，另按公式生成四行读出。改写版本直接读取安装目录中的 drive_00.npy，检查父清单、安装清单及矩阵摘要。对照版本使用原父矩阵。两种路径均不读取增量因子、外部词义系数或测试标签。

| 规格 | 改动首层系数 | 改写后分数最大绝对误差 | 四维译码一致的词条 | 空地址非零分量 | 原父非零分量 | 改写后实测秒数 | 原父实测秒数 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.1B | 1,048,576 | 4.47e-07 | 733/733 | 0 | 0 | 18.88 | 18.03 |
| 0.5B | 4,194,304 | 3.874e-07 | 733/733 | 0 | 0 | 72.43 | 94.44 |
| 1B | 6,553,600 | 1.311e-06 | 733/733 | 0 | 0 | 131.91 | 106.82 |

计时包括 HIA 原生计算、数据转换、所有 Q48 行与 Q24 状态对的独立整数核验。单独列出的文件校验、共享库编译和 F32 对照时间不计入表内。CPU 上存在其他并行任务，计时只说明这次运行成本。各档原父的 3,060 个输出均为零，安装后 733 个地址各有至少一个非零分量，合计 777 个非零分量。每档 2,932 个词条分量的结果摘要均与给定清单一致，另外 128 个空地址分量保持零。改写版逐项匹配重跑的 Local.probe 及已有 NPZ。原父逐项匹配禁用改写后重跑的 Local.probe。

## 执行范围

1. Python 按[首层公式](../../tools/hcsn/internal_edit_20261228/local.py)构造 DCT 地址和读出矩阵。所有地址共有的存在位投影由 Q24 HIA 执行一次。Q27 残差核加入各自地址，Q27 RMS 完成归一化。drive 和 time 两个矩阵分别按行块量化一次，每块供全部 765 个输入复用。
2. 每个地址独立初始化两个状态为 0.5。Q29 通道核计算 Call、Put、Hit、时钟与转移系数。Q24 状态核一步更新，Q29 混合核固定门值为 1，输出 $6(b-0.375)$。四行直接读出使用 Q24 矩阵核和零偏置。每个 Q48 累加都通过保守界检查，并与 NumPy 整数运算逐行对比。
3. 用相同原生物理通道计算 7 个幅值、正反符号和快慢时钟的 28 个状态对，经 Q24 读出合成七级参考响应。相对解析 F64 路径的最大绝对误差为 $2.92\times10^{-7}$。[HIA 译码核](../../tools/hcsn/internal_edit_20261228/q29_nearest.hepta)在 Q29 单位下取最近响应，平局保留较低序号。额外校验 20 个端点和中点邻域位置，拒绝 6 类不合规输入。
4. [测试驱动](../../tools/hcsn/internal_edit_20261228/probe_hia.py)在原生推断结束后才计算 F32 参照、读取已保存结果并验证清单中的词条摘要。数值检查阈值为绝对误差 $10^{-4}$。报告中的最小判决余量取最近、次近两级距离之差的一半，给出保持最近值不变的保守扰动界。

此处没有运行第一层门投影、输出投影、后续层、完整七头或自然语言任务。三个规模的[全层改写 F32 路径](inference.jsonl)共 92 个被编辑的矩阵，本项 HIA 试验只接入其中三个首层矩阵。字典精确恢复属于有限码值读取，未检验未知概念泛化和长期自主决策。

## 重跑

使用 Linux x86-64、GNU ld、Python、NumPy 与 SciPy。在仓库根目录提供 [Hepta 固定版本](https://github.com/TrillionniumFoundation/Hepta/tree/11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc)的导入路径。另用 [hepta-runtime 同源前端](https://github.com/TrillionniumFoundation/hepta-runtime/tree/28bcc3cf2a51cd0614c21a414a2e81b784299f82)对新增译码核复核得到相同的 Core 摘要。需预先准备父模型、安装目录和[对应清单摘要](build.jsonl)。--saved 只增加既有 NPZ 的对照，省略后仍会重跑 F32 参考。

~~~bash
export PYTHONPATH="$PWD/../Hepta" OPENBLAS_NUM_THREADS=1
J=tools.hcsn.internal_edit_20261228
P=research/hcsn_internal_edit_20261228/build.jsonl
python3 -B -m "$J.probe_hia" models internal "$P" 0.1B 0.5B 1B --saved local_results
python3 -B -m "$J.probe_hia" models internal "$P" 0.1B 0.5B 1B --parent-control
~~~
