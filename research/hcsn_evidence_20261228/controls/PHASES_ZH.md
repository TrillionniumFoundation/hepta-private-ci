# 历史 NDU 与 HCSN 桥接实验复核

**三份初始化下，允许动力学参数学习均优于保持固定。与直接 MLP 比较，只有一份领先，平均联合质量低 0.001289。** 这一档对照支持继续研究动力学的贡献，尚不能用来证明 HCSN 在这里整体更优。

本次从 [22 个固定对象](sources.tsv)中核对 453,819 字节文件的 Git 对象号和摘要。下列数字是对历史实验记录重新配对与计算，未重新执行实验或训练。[历史协议及结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_hcsn_bridge_20261223/TRAINING_RESULTS_ZH.md)采用 Adam、四轮、三个初始化 1103、2207、3301。三组均更新编码器和读出头，只有第三组同时更新 24 个驱动与耦合参数。这组研究与本轮直接编辑权重的协议不同。

| 历史模型 | 预期联合质量 | 正确标签概率 | 图像加权均方误差 | argmax 准确率 |
|---|---:|---:|---:|---:|
| 直接 MLP | 0.562330 | 0.591249 | 0.053393 | 70.09% |
| 固定 phase | 0.559345 | 0.588550 | 0.054051 | 69.63% |
| 可训练 phase | 0.561041 | 0.589728 | 0.053184 | 70.00% |

复核 [45 份检查点与 9 项选择记录的汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_hcsn_bridge_20261223/evidence/three_arm_training/independent_analysis/AUDIT_SUMMARY.json)中共同的入选轮次 4、记录的参数变化、逐种子指标和 12 组联合质量配对。每组与[事后分解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_hcsn_bridge_20261223/evidence/three_arm_training/figures/posthoc_diagnostics.json)的正确标签概率项和重建项之和相符，差值小于 1e−12。对照使用同一批 360 幅图像，3,240 次预测不能替代独立测试样本。

| 联合质量差 | 平均差 | 领先初始化 | 按图像聚合胜负 |
|---|---:|---:|---:|
| 可训练减固定 | +0.001696 | 3/3 | 234/126 |
| 可训练减 MLP | −0.001289 | 1/3 | 159/201 |
| 固定减 MLP | −0.002984 | 1/3 | 149/211 |

可训练模型在重建项相对 MLP 增加 0.000192，但正确标签概率项减少 0.001481。对于同时承载多个 Cell 输出的基座，单独改善重建误差无法推出联合目标改善。后续比较至少需保留相同数据、同一决策阈值和可比成本下的直接读出对照。

## 执行成本和可迁移性

历史三臂的每行平均测试前向时间依次约为 0.0049、5.4096、5.4338 毫秒。MLP 使用向量实现，phase 当时逐样本保留计算轨迹。计时次数有限，不能把差距当作架构固有下界。

另一份[向量化基准记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_hcsn_vectorized_20261223/evidence/cloud_benchmark/independent_audit.json)在每种批量各有 18 组配对调用。重算参考时间除以候选时间，批量 1、32、128 分别为 0.526、11.765、31.196。单行场景里候选更慢，不能将大批量收益套用到流式单事件，也不能将两份实验简单相乘。

另查 [Torch 历史数值记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_hcsn_torch_20261223/evidence/cloud_qualification/ROOT_INDEPENDENT_AUDIT_SUMMARY.json)中 493 项记录的预期数量与实得数量相符。其中 F32、F64 各 48 项数值对照，另有 1,344 次独立目标求值，后者未并入 493。数值一致性不证明新权重真实任务有效。

用 `python -B verify_phases.py 原始文件目录` 检查 [重算结果](summary.json)，原始文件按 Git 对象号命名，可加 extra- 前缀。脚本仅读取原文，未重新获取历史压缩包、梯度、计时或测试预测。
