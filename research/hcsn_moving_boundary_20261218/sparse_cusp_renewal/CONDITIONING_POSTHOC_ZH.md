# 既有稀疏前向记录的求和条件数分析

这是对已经保存的三条前向记录所做的事后代数分析。没有再次执行概率核、前向、
VJP、采样或计时，也没有把本项加入原来20个资格阶段。
分析源码和理论先发布于提交 `2fbb55588f49a5ad3570d2c92b769555e539fa51`，
随后唯一一次标准库脚本执行成功，输出 [conditioning_posthoc_v1.json](conditioning_posthoc_v1.json)。

原始 summary SHA 为 `46b617aecc17835135d798071f0e3ce252def3bc507c580f09bae1f27a3af02d`，
绑定科学运行源提交 `1130d276cc1ef48f0f2415dda4fb3464b9fd43cc`。
分析脚本 SHA 为 `6b579a5d723156ec1ddec5559c2c3315039f9c303d75e08e572d305a9cf9c951`。
派生 JSON SHA 为 `e6ee916fb443101b4c8e3c194edfb35d8220268f2cba9a8e48799145661da76e`。

| 已保存路径 | 内部计数相对余量 delta | 余量统一上界 (2−delta)/delta | 按真实权重的最大上界 | 保存分量推得的最大条件数 |
|---|---:|---:|---:|---:|
| flat_zero_beta | 1 | 1 | 1 | 1 |
| hump_signed_beta | 0.9277570064 | 1.1557368860 | 1.1523890774 | 1.0439055007 |
| alternating_delay_one | 0.9197300072 | 1.1745512101 | 1.1729415233 | 1.0408519576 |

这里用保存的 J、beta 和单位 cohort 通量重建修正分项，再由 J−修正总和重建 base。
base 没有从原密度重新计算；因此最后一列是保存数组之间的诊断，不能冒称独立
复算概率模型。全部计数权重与 E 公式重构一致，三项代数一致性检查通过。
J_0=0 的相对条件数保留为 null，绝对分量和为0。

这几条路径没有显示严重的局部求和取消，但结论仅针对所存小网格和这些参数。
它没有测量实际舍入误差，也没有给出全递推误差、VJP 条件数、连续误差或低精度
HIA 资格。严格推导与适用范围见 [POSITIVITY_AND_CONDITIONING_ZH.md](POSITIVITY_AND_CONDITIONING_ZH.md)。

复算可运行 `summarize_conditioning.py --output <新的JSON路径>`；脚本核对原始 SHA，
拒绝覆盖已有输出，仅使用 Python 标准库。派生诊断不可替代原前向/VJP资格记录。
