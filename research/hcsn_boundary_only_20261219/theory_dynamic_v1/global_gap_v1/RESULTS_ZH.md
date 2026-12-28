# 全时间 gap 控制的结构检查

本目录支持 [GLOBAL_GAP_CONTROL_ZH.md](../../GLOBAL_GAP_CONTROL_ZH.md) 的代数与数值结构核查。全时间适定性的来源是该文的候选空间不变量、矩界与统一局部延拓证明；下述有限输入检查不构成新的连续群体数值资格。

## 固定来源与检查方法

原始物理、边界初态、绝对初始位置和速度上限来自已经保存的 `qvi_meanfield_v1/QUALIFICATION_PROTOCOL.json`，SHA256：

`3b4d1673d5ca1181d5ebd6cce7b8df90b5e5cb7555911da6406489b7897920f2`

其中有 `mixed_drift_pair` 的两个 cell 和 `positive_drift_single` 的一个 cell。每个窗口使用预先写入脚本的规则 `δ=(H−b₀)/2`、`b₋=b₀−2/5`，随后通过解析逆映射设定 `c₋=𝒞(b₋)`、`c₊=𝒞(H−δ)`。这些 δ 的近似显示值分别为 0.270、0.285 和 0.280；完整数值按原 binary64 参数转换后的 90 位算术保存，不把这些显示小数当作原参数。

对每个 cell，使用固定驱动 `F∈{−20,−2,0,2,20}` 和数学时刻 `t∈{0,0.2,1,10,100}`。恒定驱动下，logit 有显式解 `z(t)=z₀+(4L/D)tanh(F)t`。脚本核查中心新 ODE、速度界、端点距离、正 gap、有限时间强化 gap 下界及边界对 logit 的导数界。

边界值通过独立的 signed scalar 方程二分 260 步计算，再与解析逆映射比较；没有导入被冻结的 meanfield、边界或 HIA 数值模块。中心对 `L,z₀,F` 的显式参数导数与 mpmath 的高精度数值微分相互比较。这个恒定驱动导数检查不包含真实网络权重通过完整概率历史产生的导数；后者在理论中证明，尚未由本脚本实现。

全部结构比较使用事先固定的 90 位 mpmath 精度与 `1e-65` 绝对检查阈值。这是高精度数值一致性检查，不是 Decimal 向外舍入证书或机器级形式化证明。

## 结果

| 项目 | 实际结果 |
|---|---:|
| 已有 cell 的窗口及端点 | 3/3 |
| 恒定驱动记录 | 75/75 |
| 记录内独立检查项 | 750/750 |
| 故意采用大 Euler 步的越界反例 | 3/3 |
| 最大新 ODE 恒等式残差 | `<8.438e-92` |
| 最大 signed-root / inverse 一致性残差 | `<4.624e-78` |
| 最大显式参数导数差 | `<6.315e-89` |
| 记录中最小 `H−b−δ` | `>5.665e-9` |
| 高精度标量二分 | 84 次、21,840 步 |
| 群体 solver／优化／训练调用 | 均为 0 |
| 导入后的完整结构验证时间 | 36.518584 秒 |

Euler 反例从中心区间中点出发，取固定 `F=1`、步长 `Δt=2D/L`。中心显式 Euler 更新超出 c₊；同一恒定驱动的 logit 精确更新仍在开区间内。它揭示连续时间不变量与任意时间离散之间的真实差别，不是用大步长估算数值精度。

冻结前后的 `meanfield.py`、`run_qualification.py`、`QUALIFICATION_PROTOCOL.json` 身份全部一致。没有修改其方程、参数、资格门或结果，也没有把之前旧控制器的资格结果转移给新模型。

## 完整原件

- [verify_global_gap.py](verify_global_gap.py)：可重放结构检查脚本；输出目录必须不存在。
- [evidence/GLOBAL_GAP_STRUCTURAL_REVIEW.json](evidence/GLOBAL_GAP_STRUCTURAL_REVIEW.json)：来源、汇总、文件校验和可信范围。
- [evidence/global_gap_structural_v1.tar.gz](evidence/global_gap_structural_v1.tar.gz)：唯一开发运行的源码快照、原协议、全部高精度结果、事前配置和摘要。

本次没有产生训练或硬件性能结论。新的不变中心模型仍需要单独的全历史离散实现、稳定求积、有限精度 cap 证明、值与梯度收敛验证，以及任务实验。
