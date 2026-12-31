# 768 维末行与 Typed Cell statistics 的连接审查

**当前 Typed V1 不能直接承载本轮完整 768 维末行。** 其 primal/residual 维数上限是 32，全参数轴上限 512；本轮完整保护零空间至少有 656 个坐标。新增的小型转换器连接的是经过 host 准入的投影 raw 数据，不是完整模型的已完成去中心化接口。

本研究链物理双 worker 执行为 **0**，HIA 绑定未完成；没有新增模型运行或云任务。六项小型转换边界检查不替代上游十二组 qualification。

## 1. 固定来源

已读 [Typed bridge@106f04cda6185c92454917a3e6a61fea93d6d2e4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/106f04cda6185c92454917a3e6a61fea93d6d2e4/research/pft_stable_transport_20261230_9712/typed_cell_statistics_bridge_v1/source) 的 API、THEORY、data_axis、parameter_axis、contexts、records，补读 limits_work、exact_reference、canonical_wire。成本来源为 [393c253f27126242e6f15d1f511a9596a80c5309](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/393c253f27126242e6f15d1f511a9596a80c5309/research/pft_stable_transport_20261230_9712/cell_interfaces_and_cost_v1/cost_frontier)。十一份副本均按 Git blob 身份核验，清单位于 `references/SOURCE_MANIFEST.json`；上游未修改。

还逐函数读取了本轮 `protected_solver/protected_row.py`、`independent_checks.py`。该 floating solver 的 source、原矩阵 checker 和 FP32 row gate 继续保留，不能由 Typed record 的成立替代。

## 2. 真实矩阵与直接接入的阻碍

每个父模型分别冻结 32 个 construction 输入、7 个选项和 16 个 protection 输入。因此 H 为 768×224，R 为 1×224，K 为 768×112。完整保护基 B 有

$$q=768-\operatorname{rank}_{\rm declared}(K)\in[656,768].$$

这是维数结论，没有假定 K 满秩。两父模型的前层 adapter 不同，不能混合其 H/K/B。B 必须以同一份字节共享；各 worker 独立 SVD 后，即使 rank 相同，也可能有不同符号或旋转坐标。

数据轴满足 A_i=H_iᵀB，r_i=R_iᵀ；局部统计为 S_i=A_iᵀΩ_iA_i、g_i=A_iᵀΩ_ir_i、c_i=r_iᵀΩ_ir_i。它们共享 primal z，物理增量 δ=Bz。`local_statistics` 的 S/g/residual_square 对应该语义，但两个局部 primal 解不能直接相加。

| 接口 | 实际不匹配 | 处理 |
| --- | --- | --- |
| DataContext primal | q≥656，上限 32 | 拒绝；另立经过资格验证的浮点后端，或证明并验证降维 |
| data block rows | 每 worker 16 输入×7=112，上限 32 | 可分 4 输入×7=28 行、全局 8 microblocks；仍未解决 q |
| observation ID | 原 row ID 加 horizon/option 可能超过 64 字符 | 用短顺序 ID，完整身份映射绑定 residual_layout |
| ParameterContext | 原物理轴 768>512；写入加保护最多 336 残差行>32 | 不强转；parameter G 与 data S 不可互换 |
| margin | 32×6=192 个不等式 | Typed V1 不实现 QP；正规方程不等于 margin 约束 |
| FP64 S/g 转 exact | 统计已舍入，不能自动满足 exact 原始 Gram 来源关系 | 从已冻结 raw A/r/Ω 重算，不 cast 旧统计 |

数据分片是样本轴分工，不是权重所有权分工。稠密 B 的不同列通常覆盖同一批物理权重；将 z 分块后，各 B_i z_i 仍需相加，不能当作互不重叠的原生参数块。数值 BᵀB 也不自动是精确块对角 metric，不能为适配 parameter_axis 而删掉交叉项。直接将768物理坐标分成两个384块时，metric可取块对角单位阵，但必须共享完整残差轴和共同dual；各块分别解完整目标或分别强制零保护泄漏都不是原问题。全局 Kᵀδ=0 允许跨块抵消，局部强保护可能错误排除可行编辑。

## 3. 完整共同绑定

| SharedBindings 字段 | 本轮应绑定的实际内容 |
| --- | --- |
| parent | base、candidate manifest、adapter 和代次 |
| graph | 原运算次序、scorer/action mask、源码、tokenizer |
| features | 本父模型实际 feature artifact 及各 partition 来源 |
| protection | 完整 K、保护规则、原矩阵容差 |
| objective | R/targets、soft/hard/QP 类别、τ/prior 定义 |
| basis | B 的精确字节、形状、生成算法 |
| variable_layout | z 次序及 δ=Bz 到实际 scorer 行的映射 |
| variable_metric | 物理有效权重范数诱导的 BᵀB 及计算精度 |
| residual_layout | 32×7 展开次序和短 ID 到原 row/option 的映射 |
| residual_metric | 全局 Ω；不能误用变量空间 M |
| batch_measure | 每观察的全局权重、归一化、完整覆盖 |
| units | logits、概率、权重与参数范数的单位 |
| storage | FP32/FP64、字节序、wire、舍入规则 |
| cost_contract | 实际 host/消息/进程限制和成本范围 |
| implementation | builder/solver/checker/backend 的实现身份 |
| version | 同一正整数代次；重要条件改变后重绑 |

现有 floating `local_statistics` 只要求五项非空 context 字符串和 B 身份。merge 额外检查重复 owner/sample、S/g 形状和近似对称性，但不会自动核全 expected roster、全部 source digest 或 Ω 的全局语义；它也不汇总 c/weight_sum 成一个完整审计目标。必须增加完整 host envelope，原始 checker 仍须执行。

小转换器 `row_to_typed_data.py` 严格比较完整 SharedBindings、canonical context digest、原始数组身份及有序 roster；只允许有限 FP64 raw A/r/全局权重切片和≤32×32的维数。它把保存的 FP64 值解释为精确二进制有理数，不宣称恢复 A=HᵀB 中丢失的舍入信息。它不证明来源因果、物理 worker 身份或模型质量。

## 4. 可证明的降维与数值条件

若 prior 为零、P 是保护空间的精确正交投影、目标为平方误差加正的物理 L2 正则，则 δ 在 span(PH) 正交补中的分量不改变 Hᵀδ，却增加范数。因此最优 δ∈span(PH)，其维数≤224。硬写入最小范数解也在此空间；margin 最小范数解使用投影的 192 个差分方向，维数≤192。

这不意味着实际维数≤32。SVD 阈值内的小奇异值不能视为精确零；实际压缩必须报告保留/丢弃谱、原 H/K 残差、恢复后的范数和成本。非零 prior、不同 metric 或改变的可行约束要重新核对证明条件。

## 5. prior、权重与解的选择

prior 必须在共同聚合处只加一次，含 τM、τMz₀ 和 τz₀ᵀMz₀。两个 worker 各加完整 prior 会变成 2τ；八个 microblock 各加会变成 8τ。上游 `_aggregate` 从共同 prior 初始化一次的实现正确。

若每个观察采用全局权重 1/224，每 worker 权重和为 1/2。两个 local mean 直接相加会把数据项放大两倍，改变其相对 prior 强度。FP64 保存的 1/224 与数学 Fraction(1,224) 也不同；转换器保留前者的二进制值，不暗中换成后者。

Typed 奇异解采用 RREF free-zero，floating merge 使用截断特征分解；二者的 z 不必相同。逐点对照要求同一选择规则，或预先固定 M 正定、τ>0 的唯一解问题。目标值相同也不省去物理范数、保护与实际输出检查。

## 6. 量化与原始门

量化后的 S/g 必须有新的内容身份。若全局正规矩阵 T 正定、扰动 E 满足 ∥E∥₂<λmin(T)，右端误差为 e、求解残差为 ρ，则

$$\|\widehat z-z\|_2\le
\frac{\|e\|_2+\|E\|_2\|z\|_2+\|\rho\|_2}
{\lambda_{\min}(T)-\|E\|_2}.$$

基量化另增加 ∥ΔB∥₂∥ẑ∥₂；把物理误差传入原 K/H 才得到保护和写入余量。奇异、秩切换或阈值截断时不能直接套此界。最后 FP32 因子转换仍须走原乘法顺序、父/候选分别 FP32 合并再转 FP64 的 norm 门、实际 action 重算及保护 argmax 检查。

## 7. 通信与 HIA

一个远端 data worker 有112观察，发送F64对称上三角 S、g、c、weight_sum，再接收F64 z，payload 为8[q(q+1)/2+2q+2]。

| q 示例 | 统计加返回 z | 原投影 A/r/weights | 未压缩768×q F64基 |
| --- | ---: | ---: | ---: |
| 32 | 4,752 B | 30,464 B | 196,608 B |
| 224 | 205,200 B | 202,496 B | 1,376,256 B |
| 656 | 1,734,480 B | 589,568 B | 4,030,464 B |
| 768 | 2,374,672 B | 689,920 B | 4,718,592 B |

这不是测量值，也不是 Fraction canonical JSON 的大小。完整一行 FP32 delta 仅3,072B，但仅发送候选并不提供计算它所需的原始信息，不能作为完整通信对照。当前特征先在协调 host 取得，分发 B/H 是额外流量。实际序列化还必须满足私有输入单文件4MiB/总8MiB；不能通过隐蔽拆分规避合同。

HIA 尚需真实 ABI、布局、FP32/FP64舍入、归约次序和同一原矩阵 checker。类型成立、Python运行或编译成功不证明这些绑定完成。旧HCSN分量耗时只能用于其固定工作量下的条件成本计算，不能拿来宣称新的HIA或多host性能收益。

## 8. 本次证据恢复说明

本地执行环境重启清空临时目录后，十一份上游来源从已保留的不可变 Git 工具结果恢复并再次核验。此审查及新转换器重新落地；小型检查重新记录，不能伪作之前丢失文件的逐字节恢复。真实模型/物理 worker 的执行计数没有因此增加。
