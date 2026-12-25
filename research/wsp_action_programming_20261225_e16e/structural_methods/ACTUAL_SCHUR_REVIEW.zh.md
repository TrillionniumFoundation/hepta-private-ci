# Actual Schur：实际 E6 读出吸收的独立审阅

## 结论与覆盖

一次独立验算成功，analysis CPU **0.967478006 秒**，含导入等成本的 process CPU **1.12132063 秒**，低于20秒预算。177个开发世界的全部76984个物理状态 H48、48个单神经元方案均经 pin 核对；全行残差、QR压缩、独立逆 Gram 删列恒等式、精确参数范数及清零列均一致。没有调用 Actor、求新教师、生成世界、训练或重算路径 PMF。

48个方案中 **38个**满足原数值半径。两个选择标签均为 **neuron39**，故六个 stress 标签对应三个不同模型；重复标签被保留，不能当作两份独立成功。

没有发现本次吸收计算错误；它验证的是另一个 **4×48=192 outgoing 坐标类**，不能推翻原159 continuation-only 类的必要下界，也不构成质量准入或 NDU 改善。

## QR 压缩与独立推导

令 H 为全部行特征，W=diag(w)，每个世界总权重1/177，世界内均匀；A=W^(1/2)H。薄 QR 为 A=QR，QᵀQ=I。对任意读出改变量 Δ，均有

\[
\|W^{1/2}H\Delta^\top\|_F^2
=\|QR\Delta^\top\|_F^2
=\|R\Delta^\top\|_F^2,\qquad R^\top R=H^\top WH.
\]

因此一次 QR 后，可以在48行的 R 上处理全部48个删除方案。原 run 第99行向核心传入 √48 R，第100行使用48个均匀权重1/48，在实数模型中正好还原 R。两个平方根的 F64 实现可能有末位误差，不能因此声称位等价；本验算直接检查全76984行与压缩残差。

删除第j个特征、保留集合S，原列读出为 b∈R⁴，转移矩阵 T∈R^(47×4)，则目标为

\[
\min_T\|R_ST-R_jb^\top\|_F^2.
\]

满列秩时 G=HᵀWH，P=G⁻¹。本验证器采用与原自写 SVD 核心不同的删列公式：

\[
\beta=-P_{Sj}/P_{jj},\qquad T_*=\beta b^\top,\qquad
E_*=\|b\|_2^2/P_{jj}.
\]

这来自 G_SS β=G_Sj 和块逆/Schur 补。数值上先解 R 的逆，再形成 P=R⁻¹R⁻ᵀ；不导入原 absorb_readout。若数值秩不足，代码回退到压缩设计的截断投影，保留 rcond=10⁻¹²，并不声称精确奇异解。本次全部保留矩阵数值秩为47，未进入该回退分支。

实际数值：全特征数值秩48；最大/最小奇异值为 1.8694079540320439 / 0.007196161904859478，条件数约 259.7784734067276。这是数值证据，不是对全部 dyadic 输入作过精确 rank 证明。

| 检查 | 最大观察误差 |
|---|---:|
| RᵀR 对直接 Gram | 4.996003610813204e-16 |
| 独立转移量对冻结 installed delta | 6.7169978278185965e-15 |
| 独立残差预测对全行残差 | 1.734723475976807e-18 |
| 原保存 Schur 预测对全行残差 | 2.31641962555873e-14 |
| 正规方程残差 | 2.493855810372384e-15 |

原 Schur 公式涉及相近 Gram 项的相减，其消去误差略大；本例与约10⁻⁶级真实残差相比很小。保留原数值阈值，没有根据结果调整 rank 或容差。

## 参数、半径和实际模型来源

读出中删除列为−b，其余补偿为T。实数理想形式为 ‖Δ‖²=‖T‖²+‖b‖²；单列满秩情形也等于 ‖b‖²(1+‖β‖²)。安装时采用保存的 F64 权重字节，逐项以 Fraction(after)−Fraction(before) 重算真正参数差，之后平方求和，避免把一次 F64 减法误当成精确实数差。

neuron39的精确 norm² 为：

\[
801501987523553748573233822541364427 / 10633823966279326983230456482242756608
\]

对应 norm≈0.27454122583055146，半径≈0.6290078693833516。四个 outgoing 元素均精确为零；first layer、两个 bias 和其余原模型字段在 model-copy 哈希构造中保留。原模型压缩字节 SHA 为 da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d；选中 readout SHA 为 15cad50b7ebc81c5ed6b9891a1d330cb9333216102a776adc6dcf1cc43d28e91。

原 run 第106行保存 rounded delta，第151行用原 readout 加回。独立核对全部48个方案：重建权重与冻结 readout 的 **word mismatch 全为0**。三个实际 probe 模型的完整 JSON 哈希也从原模型和同一变换独立复算一致。

“minimum_error_within_numeric_radius”只是在48个无约束吸收方案中筛选；未解决每个删除约束下的完整 norm-ball constrained least-squares，更不是所有192维参数的全局最优结论。

## 负控制与32世界 stress

下表的 calibration 损失已独立重算。stress 指标来自原结果的固定聚合，已核对结果/plan/probe pins、原32世界顺序、模型哈希、计数与必要数值边界；**没有独立重放 stress Actor**。

| neuron39 变体 | 独立 calibration 四-logit平方误差 | 原报告 stress 四-logit平方误差 | 原报告动作变化/14605 |
|---|---:|---:|---:|
| 补偿 | 0.000006022701492877395 | 0.000008566174156881459 | 29 |
| 不补偿 | 0.001170170913385703 | 0.0011796427547953847 | 362 |
| 循环错配补偿列 | 0.004941535112549476 | 0.004731909026456829 | 680 |

这是32个已暴露 fresh-v2 世界的 first16IID+first16OOD，非随机新样本、非未见 holdout。所选计划在 PROBE_INTENT 前保存，没有使用这些 stress 指标重新选择。

原字段 equal_world_logit_MSE 实际先对四个 logit 的平方差求和，再按世界/状态平均，未除以4；表内按“四-logit平方误差”报告。若需要每标量 logit 的 MSE，应再除以4。

原保存结果计数：baseline Actor14605次，modified Actor87630次=6×14605。重复标签导致三个不同修改模型各执行两遍。补偿仍报告29个动作变化，故不能称为动作不变；平均 logit 小误差不保证 argmax，belief logit 也在本次修改范围内。没有端到端 PMF/风险/NDU 评估。

## 保护槽位与 data-free 能力边界

本吸收需要全部76984行观测激活；它不需要新目标标签或梯度，但**不是 data-free 构造**。outgoing 清零只表示选中隐藏响应暂不被四个输出使用，尚未写入新 detector，也未证明对某个保护域有非零可写容量。

设今后槽位在保护域和目标域响应分别为 Φ_C、Φ_T。若要严格保持保护输出，新增系数必须满足 Φ_C B=0。令 Z 张成 ker Φ_C，则目标可达响应空间为 col(Φ_T Z)，维数

\[
\operatorname{rank}\begin{bmatrix}\Phi_C\\\Phi_T\end{bmatrix}
-\operatorname{rank}(\Phi_C).
\]

该值可以为零。对当前固定 H，若精确保护矩阵确实满列秩，其 outgoing-only 零空间为零；本次数值满秩支持谨慎判断，但未提供精确 rank 证明。改写 incoming weights 会换一套响应函数，必须另行建立保护与目标可分性，不能从一个 outgoing 零列推出新行为可实现。即使有限校准集上为零，也不自动保护整个未来输入域。

所选校准残差明确大于零，也没有新行为写入；因此这里验证的是近似吸收机制，不是 data-free protected-slot 容量或安全写入准入。

## 原实验仍存在的两个证据边界

1. actual_schur/run.py 第74行读取 ndu_ray_search/PROTOCOL.json，但第57至60行的执行 source list 未包含它。当前观察身份为050d8d4e5bf32ee4d23676152bc41211ec511b134dc993d0a195903aba6be552；本审阅又独立固定 scientific d461… 与 evaluation816…，不能追溯补成原运行前 pin。
2. 原 run 只保存 stress 聚合，没有保存每状态 original/edited q、四个 raw logits 和隐藏特征。模型哈希与聚合计数核对不能替代逐状态结果重建；本次没有将这些聚合称为独立复算通过。

用户已另行授权一个新目录 validation-only 续验，显式补齐依赖 pins并重放同32世界/同六标签、保存逐状态证据。那是新证据，应另行记录；本原实验审阅与历史限制保持不改写。

## 可重复验算

需要 Python、NumPy 和 POSIX resource。只读原产物，stdout为公开聚合；私有输入 descriptor 与模型/数组不进入公共包。

~~~sh
python3 -B actual_schur_review.py --run "$ACTUAL_SCHUR_RUN_DIR" --inputs "$ORIGINAL_INPUT_DESCRIPTOR" --fresh "$FRESH_V2_RUN_DIR" --preflight ACTUAL_SCHUR_REVIEW_PREFLIGHT.json
~~~

一次成功，无重试、无失败、无源码改写。20秒内的预算实际使用约1.12秒。完整48方案检查、数值差异、模型身份和验证边界保存在 ACTUAL_SCHUR_REVIEW_RESULT.json；源码冻结、执行费用和公共清单分别保留。未执行 Git、Library、生产或现场设备操作。
