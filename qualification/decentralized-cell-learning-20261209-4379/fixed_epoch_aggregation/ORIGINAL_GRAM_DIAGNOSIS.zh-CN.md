# 原 producer 首个 batch-2 Gram 的精确核对

## 实际结论

受管 Colab 请求 `hepta-hcsn-epoch-cpu-4379-v1` 的外层执行和证据回收完成，但内部实验退出码为 **1**。原 baseline 在第一个 `observe` 后调用 `snapshot()`，由原 `validate_statistics` 的严格对称性条件拒绝。原源码、失败日志和已产生的中间结果均保留；没有把外层 provider 成功记作聚合成功。

本次独立核对只读取原 `outputs/baseline/observe-0.json`，把保存的两行七维 feature 及八维增广 Gram 的所有 binary64 位模式解释成精确二进有理数，重建全部 64 个 `Σz_i z_i^T` 元素。行中 feature 和原 tensor 扁平保存的 feature 逐项一致，bias 坐标为 1。

| 原矩阵位置（从 0 开始） | 上三角 bits | 下三角 bits | 数值绝对差 |
| --- | --- | --- | --- |
| (1,6) 与 (6,1) | `3ee30a5a650f06d1` | `3ee30a5a650f06d0` | 2^-69 ≈ 1.6940658945086007×10^-21 |
| (2,6) 与 (6,2) | `bedd916d64066671` | `bedd916d64066670` | 2^-70 ≈ 8.470329472543003×10^-22 |

这两对数值各相差 1 ULP；其余无数值不对称对。整个保存矩阵均为有限数，对角非负，末端 bias 计数恰为 2。对全部精确 Gram 元素的最大绝对误差约为 1.1102230246251565×10^-16。完整逐元素精确值、有符号误差和平方 Frobenius 误差保存在 `ORIGINAL_GRAM_EXACT_DIAGNOSIS.json`。

## 修复的含义

原 backend 使用矩阵乘法形成 Gram；实数的对称恒等式不保证这次浮点执行的两个三角逐位一致。失败不是数据缺失或本机没有 Torch，也不是通过修改容差即可宣布原实现已通过。本次诊断不更改 producer、validator 或任何原结果。

后继修复应明确规定对称累加的执行规则，保留原有限性、计数、正定性和状态恢复要求，并冻结新的源身份与数值 profile。新代码必须在真实原后端上运行；不能继续使用旧 producer hash 宣称同一实现成功。对称性修复也不自动带来任意分区逐位一致、跨 owner 去重、总体效用或生产采用。

## 核对成本与复现范围

`review_original_gram.py` 实际执行一次，退出码 0，约 0.048 秒；该退出码表示诊断成功，JSON 明确记录 `original_gram_numerically_symmetric=false`。新增模型调用、teacher 调用、任务 episode、浮点求解和精确线性求解均为 0。它没有产生 baseline 的后续 observation、baseline proposal 或 pooled proposal，也没有执行原来尚未到达的 merge / duplicate / epoch 控制。

冻结输入、源文件和执行回执分别见 `ORIGINAL_GRAM_REVIEW_PROTOCOL.json` 与 `ORIGINAL_GRAM_REVIEW_EXEC.json`。本文件的十进制数只方便阅读，判断和逐元素比较使用结果中的精确分子、分母与原位模式。
