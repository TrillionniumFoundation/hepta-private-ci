# 受保护物理 L2 软等式：仿射降维与完整交叉块组合

本交付补上了一个明确的接口路径：真实 `H[768,224]`、`K[768,112]` 对应的受保护软等式问题，在规定条件下可用至多 224 个自由坐标表示；再把所有坐标对组织成不超过 32 维的现有 TypedV1 记录，保留全部交叉 Gram 块，最后作分块 Schur/Cholesky 求解。新增代码没有修改 TypedV1 上限，也没有把一个 224 维问题假装成一个 32 维记录。

已完成的执行仅为一个 `q=40`、跨块耦合、非零 prior 的小型数值接口验证。真实模型调用、物理多节点执行均为 0，HIA 绑定未完成。此协议的维数组织已有实现；真实特征的数值秩、分数位数及工作量准入、实际通信和最终 F32 模型验收仍须分别检查。

## 1. 精确降维的条件与证明

设 `H∈R^{d×n}`、`K∈R^{d×p}` 已冻结，保护要求 `Kᵀδ=0`。令 `N=ker(Kᵀ)`，`P` 为到 N 的欧氏正交投影，原物理 prior 为 `p0∈R^d`，全局对角观测权重 `W≽0`，且 `λ>0`。研究的目标严格限定为

\[
\min_{\delta\in N}
\frac12(H^\top\delta-r)^\top W(H^\top\delta-r)
+\frac\lambda2\|\delta-p_0\|_2^2.
\tag{1}
\]

保护是硬线性等式；写入目标以平方残差作软拟合。这没有把 margin 不等式转换为 normal equations，也不宣称软拟合达到了所有写入等式。

取 `a=Pp0`。因 `δ-p0=(δ-a)-(I-P)p0` 是正交分解，(1) 在 N 上等价于以 a 为中心的物理 L2 正则，外加常数 `λ‖(I-P)p0‖²/2`。再令

\[
S=\operatorname{range}(PH),\qquad
\delta=a+u+v,\quad u\in S,\quad v\in N\cap S^\perp.
\]

对 v 有 `Hᵀv=(PH)ᵀv=0`，因此数据项与 v 无关，正则增加 `λ‖v‖²/2`。由于 λ 严格为正，唯一最优点满足 v=0。因此

\[
\boxed{\delta_*\in Pp_0+\operatorname{range}(PH)},\qquad
\dim S\le\min\{n,d-\operatorname{rank}K\}.
\tag{2}
\]

对于本轮尺寸，`dim S≤224`；它不要求先生成具有 656 至 768 列的完整 null basis。取 `range(PH W^{1/2})` 还可能更小；当前代码保留整个 `range(PH)`，没有根据样本零权或希望的通信尺寸额外裁剪。

**非零 prior 的要点：** (2) 是仿射空间。除非 prior 在 N 中的不可观察分量本来就是零，否则不能删去 a 或直接要求 `δ∈span(PH)`。本次数值例中，这个应保留的分量范数为约 1.32858。

若 λ=0，数据项不再排除 v。可以另选一个在 S 中的最小物理范数最优解，但唯一性及 prior 的上述作用均已改变；当前实现明确拒绝非正的 λ。若正则是任意稠密物理度量、L1、逐块独立预算或其他约束，应重新建立相应表示定理，不能直接沿用 (2)。

### 1.1 保留非正交坐标与非零坐标 prior

令 U 是 S 的正交基，T 是任意可逆的同维坐标变换，`B=UT`。令

\[
b_0=(P-UU^\top)p_0,\qquad z_0=T^{-1}U^\top Pp_0,
\qquad\delta=b_0+Bz.
\]

于是 `Pp0=b0+Bz0`，且物理正则的可变量为

\[
\|B(z-z_0)\|_2^2=(z-z_0)^\top M(z-z_0),
\qquad M=B^\top B\succ0.
\]

写 `A=HᵀB`、`r0=r-Hᵀb0`，共享的 normal system 为

\[
Gz=g,\qquad
G=A^\top WA+\lambda M,
\qquad g=A^\top Wr_0+\lambda Mz_0.
\tag{3}
\]

在精确的 S 中，`Hᵀb0=0`；代码仍按原 H 计算这个平移，保留 FP64 投影残差。M 的非对角块必须保留，不能在换坐标后仍把物理 L2 写成 `‖z-z0‖²`。

如果现成 null basis 是非正交的 `N0∈R^{d×q_full}`，令 `M0=N0ᵀN0`，则物理 prior 的坐标中心为 `μ=M0^{-1}N0ᵀp0`，最优坐标修正位于

\[
\operatorname{range}(M_0^{-1}N_0^\top H).
\]

应在 M0 内积下分解 prior，或先转回物理坐标再按上式构造。直接使用欧氏 `range(N0ᵀH)`、忽略 M0，或分别对每个块作本地保护投影，都会改变问题。

另一个精确表示无需构造 S 的独立基：

\[
\delta_*=a+PHW^{1/2}
\bigl(W^{1/2}H^\top PHW^{1/2}+\lambda I_n\bigr)^{-1}
W^{1/2}(r-H^\top a).
\]

该 residual Gram 也是至多 224 维且严格正定。本次实现选用 (3)，因为它直接接上现有 data-axis 统计和独立原矩阵检查器；没有另造第二套对偶实现。

## 2. 不扩大 TypedV1 的分块组合

固定完整 host contract，包括 ReducedProblem 的原数组身份、全部 15 个 SharedBindings digest 与 version、有序全局坐标轴、全部逻辑观测分片、一次 prior 规则和 atom 宽度。每个 atom 最多 16 个坐标；每个 atom 自身或两个 atom 的并集最多 32 维。

对每一对 `i≤j`，在每个不超过 32 行的逻辑数据分片 s 上，复用现有 `raw_reference` 和 `attach_data_stat`，对

\[
A_s^{(ij)}=[A_{s,i}\ A_{s,j}]
\]

生成真正的 `DataNormalStat`。i=j 时只放一份列。每对使用独立、完整且固定的 DataContext，`regularizer=0`，prior point/metric 为零；上下文仍绑定同一全局物理问题。没有把跨块非对称矩阵硬塞成一个应当 PSD 的独立 statistic。

并集 normal matrix 的四个块提供 `A_iᵀWA_i`、`A_iᵀWA_j`、`A_jᵀWA_i`、`A_jᵀWA_j`。聚合器：

1. 要求完整坐标对 roster，不接受缺对、重复对或不同 parent/context。
2. 从已准入的投影原始数组重建每个 pair 的源，并调用现有 `verify_data_stat_source`；不仅相信提交的 S/g。
3. 每个对角块取其自身 pair 的统计；每个交叉块取对应联合 pair 的右上块。
4. 只从各 diagonal pair 取一份 g；重复 g 与常数 c 作为精确一致性检查，不再次累加成数据权重。
5. 完整数据 Gram 建立后，在 host 层仅加入一次 `λM` 和 `λMz0`，包括所有 prior 的交叉块。

原全局观测权重按值使用，不按分片的样本数或权重和重新归一化。32 个 construction 输入对应 224 个 scalar 观测；两台物理 worker 可各持 16 个输入，即 112 行，再各分成 4 个 28 行的逻辑分片。标签中的 worker 名称并不证明实际存在该物理 worker。

对于 q=224，有 14 个 16 维 atom、105 个坐标对，每个 pair 8 个逻辑分片，总共 840 个 TypedV1 data records。任一已有 context 均没有超出 primal≤32、row≤32、parts≤16；全局组合是新增且单独标明的 host 协议，并非 TypedV1 原有单记录容量扩大。没有调用 ParameterContext，因而也没有绕过或修改其 512 参数轴上限。

## 3. 必须保留的 Schur 交叉项

把 (3) 按相同坐标组分块。消去第 k 块时，对每个未消去的 i、j 同时更新

\[
G_{ij}^{new}=G_{ij}-G_{ik}G_{kk}^{-1}G_{kj},\qquad
g_i^{new}=g_i-G_{ik}G_{kk}^{-1}g_k.
\]

后续回代恢复所有块。这些更新通常产生新的非零交叉项，即使某些原块为零也不能省略。代码以 block Cholesky 实现等价步骤，每次分解和三角求解宽度最多 16，且强制所有 upper-block 键存在。它没有显式形成逆矩阵，没有用独立逐块最优点替代共享解。

在实数模型中，`G≽λM≻0` 保证所有 Schur pivot 正定。FP64 中若出现非有限值、非正定 pivot 或不合法输入，就明确失败；代码不通过加大 ridge、裁剪维数或丢弃交叉块让它继续。

**坐标块不是物理参数块。** B 的列通常同时支撑大量甚至全部 768 个物理权重。把 z 分块只是在共享坐标中分解线性代数；最终 `δ=b0+Bz` 仍需由同一 parent 原子装配并通过完整模型检查。这不等同于互不重叠的物理 cell 权重所有权。

## 4. 精确理论、Fraction 与 FP64 的边界

原 TypedV1 仍对保存的投影 FP64 值按其精确二进制有理数解释，局部 S/g/c 构造、源复核、跨 pair 的 g/c 一致性都使用原 Fraction 代码。这里没有把先前计算的浮点 S/g 冒充精确原始来源。

以下步骤仍是 FP64：K 的 SVD、P 的作用、S 的数值秩选择、B 与 prior 的转换、物理 metric 的形成、精确统计到浮点的最终转换、全局 prior 加法，以及 block Cholesky。故整个实现没有“精确求出真实物理最优权重”的认证。特别是：

- rank threshold 只能选择一个数值子空间；代码报告丢弃的最大 singular value、`KᵀB`、`Kᵀb0` 和原投影重建残差，不把它们作为精确秩证明。
- 正规方程在病态情况下会放大误差；λ>0 给出实数正定性，但小 λ 或病态 T 仍可能造成差的条件数。
- 假设理想 G 的最小特征值至少 α>0，统计与 prior 总误差为 E/e，保存解相对已保存系统的残差为 s，则 `G(zhat-z*)=e+s-E zhat`。因此 `‖zhat-z*‖≤(‖e‖+‖s‖+‖E‖‖zhat‖)/α`。实际声称此界时，还需可靠计算 α 及误差界，普通 FP64 诊断不自动给出向外舍入保证。
- `MAX_BITS=4096`、每 operation 的算术/摘要上限和 canonical message 上限仍由原库执行。维数合法不保证任意真实 FP64 数据都通过这些上限；超限应报告失败，不能偷偷降精度或提高上限。
- 全局 context 的身份冻结不是外部 admission 或可信物理观测证明。原 H/K、父权重、bias、存储 dtype、动作决策和原保护门仍须由原始 checker 复核；有非零 offset 时，范数及保护必须检查完整 δ。

此程序不处理 margin QP、非线性 GELU joint edit、模型参数历史识别、优化器状态续接或异步多 parent 更新。

## 5. 唯一的 q=40 接口验证

执行文件为 `check_coupled_q40.py`。物理维数 48、保护 rank 4、完整 nullity 44；观测 span 的维数是 40，使用 `[16,16,8]` 三个 atom。非正交 T 为 identity 加稠密 rank-one 项，产生显著的物理 metric 交叉块；physical prior 同时含观察方向、不可观察但可行方向以及受保护方向。

对照解直接在全部 44 个可行物理坐标上构造增广最小二乘，调用 `np.linalg.lstsq`。它没有复用 tile Gram、block Cholesky、降维后的 prior 或返回的统计作为真值。原 `protected_solver/independent_checks.py / check_sharded_solution` 同时保留；另以原 H/K 和完整 δ 计算 physical objective、保护及投影梯度。

| 检查 | 实际结果 |
|---|---:|
| 与完整物理增广 least-squares 解的最大绝对差 | 3.3306690738754696e-16 |
| 原物理投影梯度最大绝对值 | 3.3306690738754696e-16 |
| 原保护残差最大绝对值 | 0 |
| 原完整物理目标的绝对差 | 0 |
| 丢弃交叉块后的原目标恶化 | 2.695581201809844 |
| 重复加入一次全局 prior 后的原目标恶化 | 0.08554476513438414 |

完整坐标对缺失和不同 parent 均明确拒绝。12 个 TypedV1 records、6 个 pair contexts 被实际构造并按原始投影数组核验；没有运行真实模型、torch 或物理节点。该例证明了跨越 32 维且保留上述信息的必要路径，没有替代真实 feature profile 的资格。

机器可读证据为 `Q40_QUALIFICATION.json` 与 `Q40_EXECUTION_TRACE.json`。只执行了这一个构造案例及其明确的负控；没有重跑旧套件或扩大模型实验。

## 6. 成本、复用及仍需推进的接口

本实现先保证组合语义与原 source verifier 可用，存在明显重复计算和重复传输，不能称为天然高效。

| 项目 | q=40 已执行例 | q=224 尺寸算术 |
|---|---:|---:|
| pair contexts / data records | 6 / 12 | 105 / 840 |
| pair statistic 数值按 F64 计算的总字节数 | 46,048 | 6,400,576 |
| 全部原投影 A/r/weights 的 F64 字节数 | 13,440 | 404,992 |
| 每物理 worker 的理论紧凑 S/g/c/weight-sum 字节数 | 6,896 | 203,408 |
| 完整候选坐标广播字节数 | 320 | 1,792 |
| d=768 时共享 B 的 F64 字节数 | 245,760 | 1,376,256 |

q=40 的 context/stat canonical payload 实际为 174,762 字节，构造 wall 约 2.721 秒，按原始投影数据复核与聚合约 3.474 秒，block solve 约 0.000919 秒；总检查体约 6.291 秒。这些不是网络测量，也不含进程启动和依赖导入。trace 保存各已记录算术入口的局部计数，阶段 wall 则覆盖该阶段内全部操作；不把局部计数合计冒充完整 host 指令计数。

q=224 的数字只是格式算术。不能从 6.40 MB 的 F64 参考体积推断 Fraction canonical 数据适合现有云端输入上限；真实分子/分母位数、上下文、帧头、完整 source 数据和接收端核验还要另外计量。两台 worker 各 112 行时，即使另写无冗余的紧凑统计格式，每台 203,408 字节也略大于原投影 A/r/weights 的 202,496 字节；还没加 1,792 字节候选广播及共享 basis。不能把降维本身当成通信收益。

同等 central 基线应共享同一 frozen features/basis 和缓存机会，并测投影与 rank 决策、所有分片构造、canonical 编解码、源复核、网络调度、Gram 求解、原物理检查、F32 装配、模型 forward、故障恢复和完整生命周期。当前 pair source checker 明确需要已准入的投影原数组，不能宣称中央已经不需要原数据。

复用审查见 `SOURCE_REUSE_AUDIT.json`：已读固定 commit `106f04c...` 的现有 data-axis、parameter-axis、context/records、exact-reference、cost 和相关理论；另作默认分支的 Schur/block 符号检索。原 exact-reference 已有小矩阵 Schur PSD 与 RREF，data-axis 已有一次 prior 及来源复核；本次直接复用这些能力，新增的只有跨 context 的完整交叉块连接、affine reduction 和 FP64 分块求解。已有 envelope/margin 理论的目标类型不同，没有改名包装为本软等式实现。递归全树请求发生 transport error，因此本次不作“整个仓库绝无类似实现”的断言。

后续需要冻结真实 H/K 后检查 numerical reduced rank 与各完整 pair 的实际资源开销，再决定保留本透明参考协议还是另行设计带严格 source verifier 的无冗余矩形 tile wire。物理两节点 receipts、独立部署接受、HIA lowering 与真实速度优势目前均未闭合。

## 源文件入口

- `protected_reduction.py / reduce_protected_l2`：物理 prior、原 H/K 到带 offset、非零 coordinate prior 和完整 M 的数值降维。
- `typed_block_composition.py / frozen_contract`：完整 host 身份冻结，不颁发外部许可。
- `make_pair_contributions`：复用原 TypedV1 构造有界 pair records。
- `aggregate_pair_contributions`：完整 roster 与源复核、保留全部交叉块、prior 只加一次。
- `solve_block_spd`：不超过 32 的块核，完整 Schur 更新和回代。

引用的原实现与理论：[TypedV1 API](../references/typed/API_V1_ZH.md)、[data_axis.py](../references/typed/data_axis.py)、[exact_reference.py](../references/typed/exact_reference.py)、[既有共同坐标与 margin 边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/106f04cda6185c92454917a3e6a61fea93d6d2e4/research/pft_stable_transport_20261230_9712/decentralized_statistics/ENDPOINT_AND_MERGE_THEORY_V2_ZH.md)、[共同对偶 Gramian 理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/106f04cda6185c92454917a3e6a61fea93d6d2e4/research/pft_stable_transport_20261230_9712/cell_gramian_boundary_theory_v1/THEORY_V1_ZH.md)。
