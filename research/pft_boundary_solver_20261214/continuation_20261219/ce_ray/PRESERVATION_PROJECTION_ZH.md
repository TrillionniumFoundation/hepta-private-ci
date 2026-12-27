# 保持约束的结构化行投影与 Q 度量 ADMM

日期：2026-12-19（America/New_York）。本增量实现几何续解所需的一个投影子问题。它利用保持不等式的行结构，避免显式构造 dc×dc Hessian 或约束数平方的对偶 Gram。ADMM 和度量投影是既有方法；此处贡献是把完整词表保持约束、可行修复、非负乘子与已有矩阵 gap 接成可检查的数值参考实现。

## 1. 范围与接口

给定固定父模型 logits Z、可写列集合 S、保护特征 R∈ℝ^(m×d)、共同正定 Q∈ℝ^(d×d)，求

\[
\min_X J(X)=\tfrac12\operatorname{tr}((X-V)^\top Q(X-V)),
\qquad RX\in K.
\]

V 是待投影矩阵，不一定可行。X 为相对于同一父模型的增量。每行 K 保持父 winner 相对所有竞争类至少 γ_i 的 logit margin。调用方应先证明 γ_i 的来源，例如 γ_i=2ε_i+τ_i；代码不从一次候选的观测误差推断全域安装预算。

核心接口：

- PreservationRows(parent_logits, classes, margin)：固定完整词表约束，拒绝不可写竞争之间已经不可能满足的常数约束。
- rows.project(values)：按行的欧氏投影，返回投影值、非负乘子和实际数值 stationarity 残差。
- rows.slacks(values)、rows.adjoint(multipliers)：在压缩槽位上计算真实余量和线性伴随；不形成大稠密 A。
- metric_project(target, quadratic_matrix, features, rows, anchor=...)：有限迭代的 Q 度量投影，返回已检查可行的 incumbent、该点 gap、状态与 ADMM 残差。

margin=0 只定义弱不等式，保证原 winner 仍在最大值集合内；没有额外 tie-breaking 条件时，不能声称 argmax 索引必然不变。模块没有额外的参数盒约束；如果安装误差预算仅对某个盒域有效，调用方还需强制该域，不能把本模块的约束集合擅自扩大为已经覆盖该盒域。

## 2. 全词表约束的精确压缩

令一行父 winner 为 a、可写列增量为 u∈ℝ^c。

### 2.1 winner 不可写

对每个可写 j，

\[
u_j\le Z_a-Z_j-\gamma.
\]

这就是 upper box。其余不可写竞争 j≠a 产生常数条件

\[
Z_a-Z_j-\gamma\ge0.
\]

只需检查其中最强的一条。若不满足，无论修改哪些可写列都无法修复；构造器直接报错。常数等号可被接受，不妨碍变量约束存在严格可行 anchor。

### 2.2 winner 可写

对每个可写竞争 j≠a，

\[
u_j-u_a\le Z_a-Z_j-\gamma.
\]

所有不可写竞争可合并为

\[
-u_a\le Z_a-\max_{j\notin S}Z_j-\gamma.
\]

无不可写列时，没有这条下界。代码保留 m×c 槽位：winner 槽存下界，其余槽存竞争约束；缺失下界的槽 inactive，其余量和乘子均置零。这样不会把不存在的约束加入严格可行检查。类索引可按任意无重复顺序输入，代码保持该顺序。

## 3. 行投影的阈值闭式求解

winner 不可写时直接逐坐标截断到 upper box。

winner 可写时，令 w=Z_S+v。给定投影后 winner logit t，每个 loser 的最优值是 min(w_j,t−γ)，因此只需最小化

\[
\psi(t)=\tfrac12(t-w_a)^2+
\tfrac12\sum_{j\ne a}(w_j+\gamma-t)_+^2,
\qquad
t\ge \max_{j\notin S}Z_j+\gamma.
\]

没有不可写列时去掉下界。导数为

\[
\psi'(t)=t-w_a-\sum_{j\ne a}(w_j+\gamma-t)_+.
\]

其斜率至少为 1，存在唯一无约束根 t₀。将 w_j+γ 降序排序；从 t=w_a 开始，逐个纳入仍大于当前均值的元素，更新包含 winner 和该前缀的平均值。第一个不大于当前均值的元素之后都无需纳入。故

\[
t=\max\{\max_{j\notin S}Z_j+\gamma,\ t_0\}.
\]

排序成本为 O(c log c)。代码先减去父 winner logit，利用平移不变性；前缀平均值采用凸组合递推，不把巨大同号数直接累加。不能在 float64 中表示的中间量明确报数值失败，不把溢出后的结果当成投影。

非负乘子为

\[
\nu_j=(w_j+\gamma-t)_+ \quad (j\ne a),
\qquad
\nu_a=t-w_a-\sum_{j\ne a}\nu_j
\]

（第二式仅在存在下界时使用）。没有下界则该槽 ν_a=0。截断根证明 ν_a≥0，且与下界互补。在精确算术中

\[
v-\Pi_K(v)=T^*(\nu),
\]

其中 T 为行约束线性算子。实现独立构造非负 ν，并报告这个等式的普通浮点残差；不会把求解状态当作严格舍入证明。

## 4. 复用 d×d 因子的 ADMM

引入 U=RX，应用标准两块 ADMM，使用 scaled dual Λ：

\[
X_{k+1}=(Q+\rho R^\top R)^{-1}
\{QV+\rho R^\top(U_k-\Lambda_k)\},
\]

\[
U_{k+1}=\Pi_K(RX_{k+1}+\Lambda_k),\qquad
\Lambda_{k+1}=\Lambda_k+RX_{k+1}-U_{k+1}.
\]

ρ 固定为正数。Q+ρRᵀR 正定，R 可以秩亏。SciPy cho_factor 只分解这一 ADMM 系统一次，所有迭代及可写列复用 cho_solve；实现不显式求逆。代码另行对 Q 做正定检查，现有 curvature_gap 辅助函数每次验收仍重新分解 Q，这项成本没有隐藏。

两块 ADMM 的经典收敛结论见 Boyd 等作者版论文第3.2节：闭、proper、凸目标和存在 saddle point 时，残差、目标及对偶变量满足相应收敛结论。这里两个子问题均有唯一解：X 子问题 Hessian 正定，U 子问题是非空闭凸集的欧氏投影。非空可行多面体上的正定 QP 有最优点和 KKT 乘子，可提供所需 saddle point。

本问题还可以明确推出 X 收敛。记 s_k=ρRᵀ(U_{k+1}−U_k)，X 更新给出

\[
Q(X_{k+1}-V)+\rho R^\top\Lambda_{k+1}+s_k=0.
\]

由标准残差结论 s_k→0 和对偶收敛，Q 可逆给出 X_{k+1}→X*。因此这里不需要把 R 的满秩作为额外前提。该论证针对精确子问题和精确算术；有限浮点运行仍以实际 gap 验收。

来源：[Boyd, Parikh, Chu, Peleato, Eckstein, Distributed Optimization and Statistical Learning via the Alternating Direction Method of Multipliers, 2011，作者版](https://web.stanford.edu/~boyd/papers/pdf/admm_distr_stats.pdf)，DOI 10.1561/2200000016。

## 5. 有限迭代可行修复与不能固定乘 0.99 的原因

U∈K 不代表 RX∈K。实现不会直接返回尚违反保持约束的 X。

若 V 已可行，投影解就是 V，目标与 gap 均为零，不需要 anchor。否则，当前修复方法要求已知 anchor X_a 对所有变量约束具有严格正余量。它不把“找不到严格 anchor”误称为原问题不可行；无内部的可行集合需要其他修复方法，本模块明确不覆盖这种情况。

设 s_a=b−T(RX_a)>0、s_c=b−T(RX_c)。若 X_c 违反约束，线段的最大可行系数是

\[
\alpha_{\max}=
\min_{i:s_{c,i}<0}\frac{s_{a,i}}{s_{a,i}-s_{c,i}}.
\]

比值用按最大绝对量缩放的正数计算，避免分母先溢出。额外退让采用固定 b₀>0 下的

\[
\alpha=\frac{\alpha_{\max}}
{1+b_0(1-\alpha_{\max})}.
\]

代码再向零取相邻浮点数，形成凸组合，并重新计算实际 R X_safe 的全部余量。若仍有负值，有限次减半；最终可回退到已经检查过的 anchor。

固定使用 α=0.99α_max 会在边界最优点产生不消失退让：即便 α_max→1，α 也仅趋于0.99。上述退让则满足 α→1。在精确算术、有限约束、严格 anchor 与 ADMM 收敛条件下，X_safe→X*。以最小目标值维护的可行 incumbent 也收敛至该唯一最优点。浮点相邻值和回退会带来有限精度影响，代码没有把这一渐近论证误称为严格机器算术证明。

## 6. 在返回点验收 QP gap

行投影输入 v=RX_new+Λ_old，所以其法向量是 Λ_new。若行乘子为 ν，则原 QP 乘子为 μ=ρν。实现用独立构造的非负 μ 计算 T*(μ)，不直接把存在舍入差的 Λ 当作乘子来源。

必须在 X_safe 或所选 incumbent 上重算

\[
S=b-T(RX_{\rm safe}),\quad
G=Q(X_{\rm safe}-V)+R^\top T^*(\mu).
\]

然后调用冻结的 constrained_matrix_gap：

\[
J(X_{\rm safe})-J^*
\le \tfrac12\operatorname{tr}(G^\top Q^{-1}G)+\langle\mu,S\rangle.
\]

对本正定二次目标，右侧也是该可行 primal 和非负 dual 的对偶 gap。U 上的互补项为零，不能移用于修复点：一般 μ·S(X_safe)>0。测试专门使用 target=10、Q=R=1、父 logits=(0,2)、可写第一列的一步 ADMM，检查这一项严格为正。

只有实际 gap≤gap_tolerance 时，才返回数值收敛状态。达到迭代上限返回 iteration_limit、可行 incumbent 和该点实际 gap；运行中可识别的数值失败返回 numerical_failure 与此前有效 incumbent。ADMM 残差属于最后原始迭代，可能并非所返回 incumbent；它们只是报告项，不作为成功门槛的替代品。输入不合法、anchor 不适用或尚不能形成初始有限 gap 时，会明确抛出异常。

接回几何续解时，若 V=x−η𝕄⁻¹g，单位 Q 投影 gap 对外层模型误差的贡献是 gap/η。它不是原完整 CE 的最优性 gap；后者仍需当前完整梯度和同点保持余量。

## 7. 成本与去中心化边界

构造器首先读取完整 m×V 父 logits，并经输入验证临时复制它，因此构造阶段另有 O(mV) 读取成本与峰值存储。构造完成后，Gram 与分解预处理为 O(md²+d³)。每次 ADMM 的主要成本是 O(d²c+mdc+mc log c)，另有当前 gap 检查中的 Q 分解与矩阵作用。后续 ADMM 状态存储约 O(d²+dc+md+mc)，不构造 dc×dc 或约束数平方的矩阵。

按保护行分片时，RᵀR 是各节点未归一化 Gram 的和；每轮需要聚合 ΣR_sᵀ(U_s−Λ_s)，一般为 d×c 数组，并向各节点提供同一个 X。局部排序投影可并行。全局 Gram、当前版本、行覆盖和乘子必须一致，才能保持与集中式算法的等价性。

当前代码是串行参考；没有部署真实网络或证明通信加速。固定射线的六个数值与两个计数不能代替本投影或外层全梯度所需的矩阵通信。ADMM 的迭代数、rho 选择和精度成本仍需在真实负载上计价。

## 8. 独立验证

test_preservation_projection.py 由独立审阅者编写，直接从完整词表的每个 winner-versus-competitor 关系生成稠密 A,b，使用活动集 KKT 枚举及小型 SciPy 约束优化作为对照。它不借用本模块的压缩 bounds 来构造 oracle。

验证范围包括可写/不可写 winner、完整词表都可写、c=1、固定不可变竞争可行性、inactive 槽、严格 anchor 前提、秩亏 R、非对角 Q、未收敛返回状态、真实 X_safe 互补项以及修复系数的边界极限。独立审阅者实际运行其16项测试全部通过；实现者随后补充一个巨大前缀平均回归检查，并扩展单类别无约束情形，修复了该情形中不必要的 threshold−margin 运算可能溢出的问题。

最终命令 python3 -B -m unittest -v test_preservation_projection 实际运行17项测试，全部通过，测试报告耗时0.103秒。巨大前缀例的输入为 (8×10^307,1.2×10^308,1.4×10^308)，直接求总和会溢出，但正确投影值均为 (17/15)×10^308；实现与缩放后的独立解析结果一致。单类别、没有任何约束时，margin=10^308、输入=−10^308 仍返回原输入和零乘子。

标量一步反例实际返回 X_safe≈1.25、乘子≈3、互补项≈2.25、gap≈18.78125。独立测试还直接计算二次对偶最小点，检查返回gap等于 J(X_safe)−D(μ)，因此仅用U的零互补项无法通过。以上记录仅为有限合成问题的普通浮点验证；未读取真实模型缓存、未执行安装、未连接分布式节点。
