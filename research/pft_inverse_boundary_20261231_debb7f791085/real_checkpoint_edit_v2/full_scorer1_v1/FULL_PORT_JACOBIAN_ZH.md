# 完整 scorer.1 端口的解析 Jacobian 与保护 Gram

恢复说明：执行环境重建后，本文按已完成的推导重新整理。原初稿 SHA 为 `70373d80ca68adb1aeb5a01f8e9040083e50e83d2605332bc375cd420735538d`；本文件不是原初稿的逐字节恢复。实际提取源码、计划、header 和原始工具回执从保留内容精确恢复，新的理论排版不代表重跑实验。

## 1. 真实模块与新增信息

原 Laya 0.3.28 的 scorer 是 `LayerNorm(768) → Linear(768,768) → GELU → Linear(768,1)`。原部署 `RowLoRALinear` 的 forward 是 `base(x).index_add(-1,rows,linear(linear(x,A),B))`。base 是完整 768×768 权重，原 rows 为 0..3，A 为 2×768，B 为 4×2，bias 冻结。因此原四行端口是在完整矩阵上嵌入 E₄BA，并非一个独立四行网络层。

实际 safetensors 的完整 weight 与 bias 已成功读取并通过完整源文件 SHA 核验；证据见 `SOURCE_AND_RECEIPT_ZH.md`。v3 已保存每个 option 的完整 `scorer1_input`（经过 LayerNorm）和完整 post-GELU `features`。固定这批输入的头部研究无需重新执行 encoder 或前面的 Transformer head。两个父必须各自绑定其输入、adapter、row IDs 和 norm reference。

本文首先定义固定第二层 w、固定第一层 bias 的连续实数矩阵问题。扩大端口尚未获得新 profile 或部署资格。

## 2. 外积 Jacobian 及基点边界

以样本/option 合并索引 j，d=768，定义

\[
a_j=W_pu_j+b,\qquad h_j=g(a_j),\qquad z_j=w^Th_j+\beta,
\quad g(x)=x\Phi(x),\quad g'(x)=\Phi(x)+x\phi(x).
\]

u 是已捕获的第一层 Linear 输入，Wₚ 是所声明的父有效矩阵。令 c_j=w⊙g'(a_j)，则

\[
Dz_j[\Delta]=\langle J_j,\Delta\rangle_F,
\qquad \boxed{J_j=c_ju_j^T}.
\]

若允许 bias 编辑，额外导数为 c_jᵀδb，可以把 u 扩为 [u;1]；但旧 profile 没有授权或计入 bias 编辑，本文保持它冻结。

完整 W、b 和 u 可以定义实数 a，也可供未来获准的头部重算使用。v3 只捕获前四行实际 preactivation；其余 764 行的 post-GELU 不能唯一逆推出原 preactivation：GELU 在部分负数区间非单射，FP32 输出还经过舍入。F64 或不同 GEMM 的重算不能被称为原 FP32 preactivation 的逐字节恢复。

后续必须明确选择：直接研究存储参数的实数函数，或使用 `h_j(Δ)=h_j⁰+g(a_j+Δu_j)−g(a_j)` 的实际输出锚定代理。后者在零增量处锚定，但导数仍取决于所声明的 a。二者均需对原 FP32 suffix 单独复核。本次没有执行头部重算。

## 3. Hadamard Gram 与精确实数保护投影

令 LΔ=(⟨J_j,Δ⟩_F)_j；其伴随及 Gram 为

\[
L^*\alpha=\sum_j\alpha_jc_ju_j^T,\qquad
\boxed{G_{jk}=(c_j^Tc_k)(u_j^Tu_k)},\quad
G=(CC^T)\odot(UU^T).
\]

U、C 以 u、c 为行。精确算术下，G 是两个 PSD Gram 的 Hadamard 积，仍 PSD。训练/保护的交叉块必须保留，不能只算各分片的自块。

分别记训练、保护算子 Lₜ、Lₚ；第一阶保护为 LₚΔ=0。Frobenius 内积下

\[
P\Delta=\Delta-L_p^*G_{pp}^{\dagger}L_p\Delta,\qquad
\boxed{S=L_tPL_t^*=G_{tt}-G_{tp}G_{pp}^{\dagger}G_{pt}}.
\]

† 是 Moore–Penrose 逆，允许保护行相关。P 是正交投影，S 为受保护训练 Gram。重建可表示为

\[
\Delta=PL_t^*\alpha
=\sum_{j\in t}\alpha_jc_ju_j^T-\sum_{k\in p}\eta_kc_ku_k^T,
\quad \eta=G_{pp}^{\dagger}G_{pt}\alpha.
\]

无需构造 d²×d² 的 P 或 d²×224 的显式 basis。旧 block L2 的表示思想可复用，但旧 768 维 last-row basis 不能直接用于新的矩阵端口；物理内积必须来自此处的 Gram。F64 的伪逆阈值、Schur 相减误差和 PSD 残差要记录，并在原 Lₚ 上核验残差。静默裁负特征值会改变数值问题，不能冒充精确投影。

## 4. 物理 L2、非零 prior 与全局样本权重

对平方损失软问题，令 Ω≥0 为全局样本权重对角阵，D=√Ω，λ>0，Q 为物理矩阵 prior：

\[
\min_{L_p\Delta=0}\frac12\|D(L_t\Delta-r)\|^2
+\frac\lambda2\|\Delta-Q\|_F^2.
\]

记 Qₚ=PQ，即使 Ω 含零也可使用

\[
(DSD+\lambda I)\beta=D(r-L_tQ_p),\qquad
\boxed{\Delta=Q_p+PL_t^*D\beta}.
\]

λ>0 使系数矩阵正定。训练相关修正位于 range(PLₜ*)，维数最多 224；非零 prior 在此空间以外的可行分量不能删除。这是仿射表示，不是任意删减物理坐标。分片聚合必须保留全局 Ω 语义，λ/prior 只能一致地加入一次。

设 α=Dβ，物理编辑范数为

\[
\|\Delta\|_F^2=\|Q_p\|_F^2+2\alpha^TL_tQ_p+\alpha^TS\alpha.
\]

零 prior 时是 αᵀSα，不能用非正交坐标的 ||α||² 替代。候选重建后仍需从实际物理矩阵重新核验范数。

## 5. Margin 不等式与有限增量

训练 32 个样本各七个 option，共 224 个 logit；正确类与六个竞争类产生 192 个 margin。以稀疏差分矩阵 E 表示，第一阶门为

\[
EL_t\Delta\ge m-Ez^0,\qquad L_p\Delta=0,
\quad G_{\rm margin}=ESE^T.
\]

最小物理范数求解是 QP；添加半径后仍需对应约束优化。不能把 margin 阈值改成 normal equations 目标后宣称解决分类门。零 prior 最小范数 QP 的 dual 可写为

\[
\max_{\mu\ge0}\mu^T(m-Ez^0)-\tfrac12\mu^TESE^T\mu,
\qquad \Delta=PL_t^*E^T\mu.
\]

可行性、KKT 与适用的强对偶条件必须检查。第一阶失败不能直接推出真实非线性完整端口不可达。

实数 GELU 的全局二阶导上界是 M=√(2/π)，保守取 4/5。固定 w 时

\[
|z_j(W_p+\Delta)-z_j(W_p)-\langle J_j,\Delta\rangle_F|
\le\frac M2\|w\|_\infty\|\Delta u_j\|^2
\le\frac M2\|w\|_\infty\|\Delta\|_F^2\|u_j\|^2.
\]

margin 的余项由两个 option 的界相加。保护投影只消去一阶，有限增量仍会产生二阶变化。后续必须用原实际头部 checker 核验 logits、分类、保护、softmax 派生置信度和 action 路径。若编辑第二层，另有 δwᵀ[g(a+Δu)−g(a)] 交叉项，不能把本固定 w 公式当作联合非线性解。

## 6. Rank-two replacement 不等于任意矩阵增量

将原四行 B 补零得到 B₀∈R^(768×2)。新的 rank-two replacement 是 B'A'，相对父增量是 B'A'−B₀A₀；该差可以 rank=4。在父 adapter 上再添加 rank-two UV 则使总 adapter 一般 rank≤4，不能称为同一 rank-two replacement。

无约束 Gram 解允许任意 768×768 Δ，通常不满足 rank-two replacement。SVD 截为 rank two 一般破坏保护或 margin，不能直接成为合格候选。

局部因子映射与导数为

\[
\delta W=\delta B A_0+B_0\delta A,\quad
J_{B,j}=c_j(A_0u_j)^T,\quad J_{A,j}=(B_0^Tc_j)u_j^T.
\]

有限同时变化还有 δBδA 项。因子 gauge `(B,A)→(BR,R⁻¹A)` 使物理切空间 metric 可能奇异；因子欧氏正则 ||δA||²+||δB||² 不等于物理 ||δW||²。

实数 replacement 的物理范数可在小矩阵上表达：

\[
\begin{aligned}
\|B'A'-B_0A_0\|_F^2={}&\operatorname{tr}((B'^TB')(A'A'^T))
+\operatorname{tr}((B_0^TB_0)(A_0A_0^T))\\
&-2\operatorname{tr}((B'^TB_0)(A_0A'^T)).
\end{aligned}
\]

实际 F32 `full_effective_weight()` 还有乘法和 base 加法舍入，最终物理门应比较实际生成矩阵与冻结父矩阵。

## 7. Profile、范数分母与成本

现有构造器拒绝不等于固定 PROFILE 的配置；完整第一层的 589,824 个潜在物理坐标超过 `native_max_effective_deltas=4096`。完整 rank-two 因子的存储参数虽只有 3,072 个，不能用它绕过 effective-coordinate cap。再计 scorer.3 的 768 和 action 的 128 个坐标，潜在总量为 590,720。

原层范数分母已经使用完整父 effective matrix，并非四行范数。若新 profile 保留相同父矩阵、相同层集合、原阈值且只编辑 W，记 D₁、D₃、Dₐ 为三个完整父矩阵平方范数，则必须合取

\[
\|\Delta W\|_F\le\min\{0.005\sqrt{D_1},\;0.0025\sqrt{D_1+D_3+D_a}\}.
\]

v3 的三个分母可作绑定参考；扩展 row mask 后须核验实际 F32 父恢复完全一致，不能只用补零的实数等价推断。改变层集合或允许 bias 编辑需要明确新 profile/分母，不能偷偷沿用旧门。

以 224 训练 option +112 保护 option 计，F64 显式 Jacobian 为 1,585,446,912 B；U/C 各 2,064,384 B，完整 Gram 903,168 B，单个 Δ 矩阵 4,718,592 B。构造 a 与最终重建 Δ 仍各有 O(nd²) 稠密工作，Gram 为 O(n²d)，还需保护分解与 dual solve。这些是算术与内存量级，没有实测速度提升、物理分布式执行或通信效率结论。

旧四行联合端口不可达结论仍只针对原端口和声明预算。完整参数信息与局部公式不会自动闭合新 profile、rank-two 可实现性、真实非线性输出或部署质量门。
