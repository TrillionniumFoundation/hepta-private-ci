# HCSN 补充审阅与本轮状态递推复核

## 通过路径找到的证据

在五类文件的关键词清点之外，又按路径读取 `hepta-private-ci` 的 HCSN 文档与源代码。扩展名与计数见[补充范围](named_coverage.json)。路径共 794 份，与全文检索结果重叠 494 份，另有 30 份命中仅出现在路径以外。两集合并集 824 份，按路径共 8,175,284 字节。所有内容均重新取回并核对固定 Git blob 和文件长度。这里未逐个执行或审查压缩归档内的对象。

部分重要结果的文件正文不包含检索词，单用全文检索容易遗漏。下表是[主线固定快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6f9c1d5adba582098378573a56cee66a112c15ec)中的历史结果。

| 线索 | 影响架构选择的证据 |
|---|---|
| [R19 未见生成规律](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/experiments/hcsn_unknown_generator_r19_20261101/REPORT_ZH.md) | 三个面板共 3,072 个新世界。完整转移模型对非确定回答的错误率单侧簇上界，从同分布的 7.45% 升至新反向规律的 50.0% 和二阶滞后规律的 57.14%。两个未见规律均未通过可靠性门。该实验比较普通混合参照，不能把数值当作新 stem 的测试成绩 |
| [R19 Rust 核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/tools/hcsn/native_kernel_r19_20261101/REPORT_ZH.md) 与 [R20 参数化](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/tools/hcsn/native_financial_r20_20261101/REPORT_ZH.md) | 有独立的 40 状态传播、Bayes 更新及显式重置，64/64 次原生冷续算完全一致。后续版本用三个金融参数直接构造边界与生成器，对高精度边界最大绝对差 2.84×10⁻¹⁴。该路线适合作为低维动力学生成器对照 |
| [目标可达性约束](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_audit_20261227/TARGET_GEOMETRY_BOUND.md) | 对固定 margin 下可行 Risk 区间以外的目标，若其到区间的距离为 δ，空间斜率界为 S，则两个坐标合计平方误差至少为 δ²/(1+S²)。即使每步可独立设值，约束仍可能使目标不可达 |
| [有限双目标控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/tools/hcsn/curvature_pareto_control_20261227/RESULT.md) | 64 时刻任务上，margin 与 Risk 的误差平方和分别下降 11.61% 与 25.37%。八步都选择同一端点，混合系数为零。这是有导数的更新，未检验无样本赋权 |

## 本轮独立执行的 CPU 数值比较

对本轮 `tools/hcsn/renewal_evidence_20261228/runtime.py` 的 FP32 扫描，独立使用 SciPy FP64 矩阵指数。给定冻结输入产生的 Call、Put、命中率 f 和持续时间，增广状态为列向量 (b,a,1)。其连续生成矩阵为

$$
G=
\begin{pmatrix}
-3/4 & 3f/16 & 3(3\operatorname{Call}+9\operatorname{Put})/64\\
0 & -(1/2+f) & 1/2\\
0 & 0 & 0
\end{pmatrix}.
$$

每步通过 $\exp(G\Delta t)$ 更新。独立实现采用展开的通道多项式和约分后的有理系数，不调用候选的系数函数、近重根级数和解析积分。选取 6 条长度 37 的序列，每条 13 个通道，包含 $f=1/4$ 附近的重根、驱动接触点、极端时钟及四个状态角点。递推和每步重置分别检查 2,886 个通道步。

| 检查条件 | 读出轨迹最大绝对差 | 终端边界最大差 | 终端就绪状态最大差 |
|---|---:|---:|---:|
| 保留历史 | 1.318×10⁻⁶ | 1.483×10⁻⁷ | 1.978×10⁻⁷ |
| 每步重置 | 5.420×10⁻⁷ | 5.889×10⁻⁸ | 5.307×10⁻⁸ |
| 分块 1、6、24、6 与整段 FP32 比较 | 0 | 0 | 0 |

[独立检查程序](../../tools/hcsn/renewal_evidence_20261228/check_renewal.py)与[实际结果](renewal_check.json)绑定源文件摘要、库版本、种子和误差。可在仓库根目录将 PYTHONPATH 设为当前目录后执行检查程序。结果仅覆盖这组数值算例的状态推进。它不涉及稠密矩阵、动作价值、设备间一致性和新任务迁移。
