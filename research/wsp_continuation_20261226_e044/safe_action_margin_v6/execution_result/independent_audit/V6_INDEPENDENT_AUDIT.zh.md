# v6 独立复核

两个审计只读原作业 `1a2b2bda28a-d253-301c9` 的已保存数据，零新 Actor、world、拟合、优化器或原生运行。

`audit_v6_saved_evidence.py` 重算并核对 407 个对象、1,735 条路径和 111 个科学工件。对全部 20 个候选检查实际浮点保存、4,177 个保护词、其他语义字段与 Fraction 总半径。15 个非零候选和 5 个零 REPAIR 均符合原回执。全部拒绝门保留；5 个完整最终 checkpoint 与 E6 逐字节相同，未生成测试熵。审计 CPU 1.370741061 秒，wall 1.375925918 秒，未重评质量 PMF。

`audit_v6_direct_dual.py` 不导入 NumPy 或原 solver，以封闭 NPY 解析器和整数共同分母重算三个主要 Direct 方案各 5,742 个约束。位移来自真实 saved-minus-old 分数，每行按48权重加1偏置排列。原目标、Fenchel 对偶下界、范数、活跃数和间隙与原实验逐个有理数完全相等，CPU 1.544656973 秒。

| 原方案 | 凸子问题间隙上界（显示小数） |
|---|---:|
| direct_wait | 1.077012593358372e−26 |
| direct_read | 4.6237630374785195e−27 |
| direct_terminal | 2.245149574047786e−24 |

这排除了三个冻结凸子问题求解不充分的解释，并不把 surrogate 最优等同于端到端 NDU 最优。原选择集未选中改动，零新 TEST world，尚无本轮总体质量提高证据。表示遗漏、终端解码、目标代理和泛化需分别诊断。

原27个科学子阶段合计58.976854 CPU秒，含依赖前检59.168488 CPU秒，协调器7.110487476 CPU秒，wall78.616267459秒。不能以solver-only时间代替总成本。

完整原始包 `Hepta_WSP_Safe_Action_Margin_V6_20261226.private.zip` 已保存Library：5,479,750字节，SHA256 `c6916ac216f01c4f2f41a3a7b2a0866e8fc3b34ba4f64565dab4222c18aea234`。确切身份见 `LIBRARY_DELIVERY_RECEIPT.json`；控制器原key和恢复记录在Git执行结果目录。异机复核应恢复原对象并配置脚本路径，不得重跑原实验替代原证据。
