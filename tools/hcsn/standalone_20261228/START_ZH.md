# HCSN 三档离线运行入口

**一个压缩包即可运行快速模式。** 它包括三个已计算的结构化参数文件，Python 3.12、NumPy 2.3.5、SciPy 1.17.0 实测。无需联网、GPU、仓库或大张量目录。在本包解压后的目录运行以下命令。

~~~bash
export OPENBLAS_NUM_THREADS=1
python -B hcsn_fast.py 0.1B
python -B hcsn_fast.py 0.5B --events start.json
python -B hcsn_fast.py 1B --text "bank account frozen" --text "lunch" --text "tire pressure" --text "flight status" --text "give a name"
python -B hcsn_fast.py 1B --keys 0 15 732 733
python -B -m unittest test_hcsn check_fast
~~~

默认四步事件输出 [1, 3, 4, 0]，0 为弃权，1 至 4 为合法候选编号。五句英语的 choices 依次是 [1, 2, 3, 4, 0]，对应银行、餐饮、车辆与通勤、旅行、弃权。两套编号互不对应。没有外部行动执行。

事件由 outcome、fee、legal 组成，三项均为四个数字。outcome 的 −1、0、1 分别为失败、缺失、成功，fee 在 0 至 1，legal 是 0 或 1。未提供事件时使用程序里的四步样例。返回每个事件七头的值。默认首层改权，--base 选择未编辑版本。--keys 按数字地址读取当前模型，733 是首个空地址。英语只覆盖冻结词组的分流，无法用于一般对话。

**快速模式是对特定权重程序的近似执行。** 约 7.3 MB 的三个参数文件保存了首层合成算子、完整投影、读出和编辑因子。后续层通过正交变换、置换和低秩项执行，保留全宽两态。文件大小不等于原始模型字节数或独立知识量。不能直接应用任意别的稠密更新。浮点舍入可能改变接近零或平局时的选择，故在 ACT 第一和第二差距不超过 0.00004 或合法 VERIFY 的绝对值不超过 0.00002 时显示 null 和 margin_deferred。这个阈值是诊断性保护，不是未知输入的全局误差证明。对这些位置请用完整模式复查，不能按自动许可处理。

## 完整模式

[README_ZH.md](README_ZH.md) 说明如何使用另两份已交付压缩包 HCSN_Renewal_Weights_20261228.zip 和 HCSN_Internal_Edits_20261228.zip 跑真实稠密矩阵。hcsn.py 仅依赖 NumPy，能够在基座、首层改权、全层改权之间切换，支持状态交接。约 7 GB 空间可解码全部三档。附 verification.json 为同一批次的核对结果。

在 GitHub 源码中，bundle_fast.py 可从固定的原始实现、三个由 archive.py 编译出的 NPZ 和已交付 drive 目录重建快速入口。这里提供已经生成的 hcsn_fast.py。包内两种方式均仅供离线研究。
