# 共享核权重场：可识别的最小能量设计、精确对偶与跨 cell 耦合

## 研究对象与边界

本节把已有“每个表示点一个局部读出修正”扩展到共享函数空间。输入是固定 backbone 的有限有效表示、完整词表 parent logits、每个表示上的目标计数，以及明确选择的核和场范数。求得的是这个模型类中满足输出约束的最小范数场。核、backbone、计数、代价和函数类不是初始文本与最终文本所唯一确定的量，结果不等于恢复产生那些文本的历史大模型权重。

下面全部定理是实数数学结论。配套有界 F64 合成实验检查公式和实现，打印残差及 gap 并不自动构成向外舍入的严格数值包围。既有33点实际模型、G=17/18和总体样本证据均保持原来的作用范围；本节不改变那些已执行候选。

## 1. 把矩阵权重场放入共享空间

令词表大小为 m，hidden 维数为 d，训练表示为 h_i∈R^d，i=1,…,n。固定标量再生核 Hilbert 空间 H_k，矩阵场 W 的 md 个分量均属于 H_k。定义

\[
 \|W\|_{\mathcal H}^2=\sum_{a=1}^m\sum_{b=1}^d
                         \|W_{ab}\|_{\mathcal H_k}^2,\qquad
 v_i=W(h_i)h_i.
\]

固定的 parent logits 为 z_i；部署后的 logits 为 z_i+v_i。若表示还依赖路由、记忆、上下文或 backbone 版本，h_i 必须代表能确定读出的完整有效状态。前一份表示相容性结果首先按真正相同的有效状态合并计数。

每一输出坐标上的观测 W↦[W(h_i)h_i]_a 是 H_k^d 中对
r_i=(h_{i1}k(·,h_i),…,h_{id}k(·,h_i)) 的内积。把任意场正交分解为 span{r_i} 中的部分和其正交补，补空间不改变任何训练 v_i，只增加范数。因此所有仅依赖这些观测、并严格惩罚范数的最优场都可选成

\[
 W(h)=\sum_{i=1}^n k(h,h_i)a_i h_i^\top,\quad a_i\in R^m.
\]

把 a_i 作为 A 的行，把 v_i 作为 V 的行，得到

\[
 \Gamma_{ij}=k(h_i,h_j)h_i^\top h_j,\qquad
 V=\Gamma A,\qquad
 \tfrac12\|W\|_{\mathcal H}^2=\tfrac12\operatorname{tr}(A^\top\Gamma A).
 \tag{1}
\]

这同时解释跨 cell 耦合：只要 Γ 的非对角元素非零，训练点 i 的系数会改变其他训练点的读出。

### 正定条件与退化条件

Γ 是 K 与 HHᵀ 的 Hadamard 乘积，所以半正定。更直接地，
Γ=Σ_b D_b K D_b，其中 D_b=diag(h_1b,…,h_nb)。
若 K 严格正定且每个 h_i 非零，对任何 x≠0 至少有一个 b 使 D_bx≠0，故 xᵀΓx>0。

在 Γ≻0 时，任意有限 V 都能实现，唯一最小范数插值场满足

\[
 A=\Gamma^{-1}V,\qquad
 J(V)=\tfrac12\operatorname{tr}(V^\top\Gamma^{-1}V).
 \tag{2}
\]

若 Γ 退化，必须增加 V 的每一列属于 Range(Γ) 的条件，最小范数代价使用 Γ 的 Moore–Penrose 逆。不能直接套用正定情形的任意 logits 可行性、逆矩阵或 Slater 结论。无偏置读出在 h=0 时永远给出零修正；加入常数特征 (h,1) 是一种不同模型设计。

### 独立局部场与共享场的联系

若 k(h_i,h_j)=0 (i≠j) 且 k(h_i,h_i)=1，则 Γ=diag(q_i)，q_i=||h_i||²，式(2)退化为已有 Σ||v_i||²/(2q_i)。共享核给出了该能量的函数空间来源。把核从对角改为非对角，同时改变了假设空间和范数；它不是同一个固定优化问题中免费减少代价。

## 2. 端点即使不碰撞，固定共享头也可能不可行

取常数核 k=1，d=m=2，parent logits 全零，
h_1=(1,0)，h_2=(0,1)，h_3=(1,1)，标签依次为0、0、1。此时 W 是常矩阵，令两输出坐标之差在 h_1,h_2 上分别为 a,b，在 h_3 上必为 a+b。三标签联合概率是

\[
 P(a,b)=\sigma(a)\sigma(b)\sigma(-a-b).
\]

log σ 严格凹，三个自变量之和为零，因此 Jensen 不等式给出

\[
 P(a,b)\le \sigma(0)^3=1/8,
\]

且 a=b=0 取等。三个 hidden 全部不同且非零，也不能使联合概率达到0.951。一般“有限互异点可用连续函数插值”的命题不能替代对实际固定权重类、秩和资源规模的检查。

## 3. 完整词表凸训练问题与唯一解

令 n_i∈R_+^m 为第i组标签计数，N_i=Σ_a n_ia>0。每组完整词表交叉熵为

\[
 L_i(v_i)=N_i\log\sum_a e^{z_{ia}+v_{ia}}
                   -n_i^\top(z_i+v_i),\quad L(V)=\sum_iL_i(v_i).
\]

设 r_i=n_i/N_i，约定0log0=0。无约束 logits 的下确界是
L_inf=Σ_iN_i H(r_i)。在 Γ≻0 且

\[
 L_{\inf}<\alpha<L(0)
 \tag{3}
\]

时，问题 min J(V) subject to L(V)≤α 严格可行、可行集闭且非空，J 严格凸且强制，因此存在唯一最优 V*，并有有限正乘子 λ*。约束必须取等，否则向零小幅缩放仍可行而降低 J。若 α=L_inf，是否能由有限 logits 取到以及是否存在有限乘子须单独检查；若 α≥L(0)，零场已最优。

固定 λ≥0，令 V(λ) 唯一最小化 J+λL。记
p_i=softmax(z_i+v_i)，g_i=N_i p_i−n_i，
C_i=diag(p_i)−p_i p_iᵀ，则

\[
 \Gamma^{-1}V+\lambda g=0,\qquad
 V=-\lambda\Gamma g,
 \tag{4}
\]
\[
 \mathcal H[B]=\Gamma^{-1}B+\lambda
                    [N_iC_iB_i]_{i=1}^n.
 \tag{5}
\]

它是耦合的有限凸优化，不是免迭代的闭式权重恢复。已固定 backbone 后，不需要反传穿过全部模型层；完整词表概率、核耦合与求解仍有实际计算成本。

取 Γ=BBᵀ 的 Cholesky 分解并令 V=BU，则 J=||U||_F²/2，白化 Hessian 的谱满足

\[
 1\le\lambda_{\min}(\mathcal H_U)
 \le\lambda_{\max}(\mathcal H_U)
 \le1+\lambda\|\Gamma\|_2\max_iN_i/2.
 \tag{6}
\]

证明使用分类协方差 0≼C_i≼I/2；后一个界可由任意单位向量 x 的分量范围≤sqrt(2)及方差≤范围平方/4得到。

隐函数求导给出 V'=-H^{-1}g，因此

\[
 \frac{dL}{d\lambda}=-\langle g,H^{-1}g\rangle_F<0,\qquad
 \frac{dJ}{d\lambda}=\lambda\langle g,H^{-1}g\rangle_F.
 \tag{7}
\]

在(3)的非平凡问题中，有限λ时g不能为零，否则(4)会使V=0且L(0)=L_inf。对任意 L_inf+ε 的有限近似点作目标比较，得到 L(V(λ))≤L_inf+ε+J(V_ε)/λ，故 L随λ趋于L_inf。于是 L(V(λ))=α 有唯一有限正根；对偶曲率严格负，但不承诺λ→∞时的统一负下界。

### Softmax gauge

逐行常数不改变 L。写 V=V_0+c1_mᵀ，V_0 逐行和为零，代价精确分裂为
J(V)=J(V_0)+(m/2)cᵀΓ^{-1}c。唯一最优解逐行均值为零。核耦合不取消这个 gauge，也不能把两种不同能量约定混称同一个问题。

## 4. 完整概率对偶与可直接核对的 gap

对每行选择任意 P_i∈Δ_m，令 R_i=N_iP_i−n_i。log-sum-exp 的变分公式可直接由 KL(P_i||softmax(x_i))≥0 推出：

\[
 L_i(v_i)=\max_{P_i\in\Delta_m}
            [R_i^\top(z_i+v_i)+N_iH(P_i)].
\]

对固定λ≥0，最小化二次项后得到约束问题的一个下界

\[
 D(P,\lambda)=
 \lambda\sum_i[R_i^\top z_i+N_iH(P_i)-\alpha_i]
 -\frac{\lambda^2}{2}\operatorname{tr}(R^\top\Gamma R),
 \tag{8}
\]

其中仅要求Σ_iα_i=α；等价写法把 −λα 放在总和外。对固定λ，它关于P凹；不把式(8)在(P,λ)上宣称联合凹。允许零概率并采用0log0连续延拓。

对任意V,P,λ，令 q_i=softmax(z_i+v_i)。配方与KL恒等式给出

\[
 J(V)+\lambda(L(V)-\alpha)-D(P,\lambda)
 =\frac12\|\Gamma^{-1/2}V+\lambda\Gamma^{1/2}R\|_F^2
   +\lambda\sum_iN_i\,KL(P_i\|q_i).
 \tag{9}
\]

平方根取同一个对称正定根；也可不构造根，直接算
J(V)+λ⟨R,V⟩+(λ²/2)tr(RᵀΓR)。
式(9)非负，故对任意可行V，D(P,λ)≤J(V)。可行原始点提供上界，任意概率点和非负λ提供下界。使用P=q时，KL项为零且剩余平方项恰是梯度残差的Γ度量平方/2。

强凸原始目标与简单形紧性允许固定λ的凸凹最小最大交换；(3)再保证约束强对偶。也可以避开交换定理：式(9)先给出任意点的弱对偶；把KKT最优点及P=q代入，右侧为零且L=α，直接得到等值。

## 5. 共享核向未观测表示的传播与风险上界

对任意h，定义 β_i(h)=k(h,h_i)h_iᵀh。最小范数场的修正为

\[
 \delta(h)=\beta(h)^\top\Gamma^{-1}V,\qquad
 M(h)=\beta(h)^\top\Gamma^{-1}\beta(h).
 \tag{10}
\]

扩大的Gram矩阵半正定，Schur补给出
0≤M(h)≤k(h,h)||h||²。Cauchy–Schwarz得到

\[
 \|\delta(h)\|_2\le\sqrt{2M(h)J(V)},\qquad
 \operatorname{osc}(\delta(h))\le2\sqrt{M(h)J(V)}=s(h).
 \tag{11}
\]

对任意parent softmax和任何目标标签，
|ΔNLL|≤s(h)，KL(parent||candidate)≤min{s(h),s(h)²/8}，
TV(parent,candidate)≤tanh(s(h)/4)。
第一项来自log E_p expδ在[minδ,maxδ]之间；KL由同一区间及Hoeffding中心化界；TV界为给定对数似然范围的两点极值，亦可由先前utility_envelope证明直接复用。这里s是保守的实数界；部署中须另加实际GEMM/softmax/存储等实现误差。

若固定分布μ下E M<∞，则
E|ΔNLL|≤2sqrt(J) E sqrt(M)≤2sqrt(J E M)。
这不是正的泛化收益保证：场会传播，也可能传播错误。全支撑核通常在旧局部支持之外非零，不能沿用“有限局部支持外位级不变”或旧零命中概率事件。核的传播范围、范数约束和质量风险必须作为新模型类重新评估。

## 6. 去中心化训练必须传递的耦合量

对角Γ允许在共享标量λ下按cell独立求解。一般Γ的式(4)含每个其他cell的完整m维R_j。只同步标量λ而忽略非对角项，会求解另一个目标。可以把Gram行块分发并交换R，或在有限特征情况下聚合共享充分量；这些方法需要明确的通信和陈旧误差预算。

若k(h,h')=ψ(h)ᵀψ(h')，φ(h)=ψ(h)⊗h∈R^{rd}，
Γ=ΦΦᵀ。共享量可写S=Σ_i φ(h_i)R_iᵀ，尺寸rd×m。若rd<n，Γ必退化；不能一面宣称任意插值，一面把特征维数任意压低。这里的尺寸是这些实现的成本账，不是所有可能分布式协议的信息论通信下界。

若实际近似Gram为Γ_tilde，并有经过验证的
||Γ_tilde−Γ||₂≤ε，则固定P,λ的对偶值差满足

\[
 |D_{\tilde\Gamma}(P,\lambda)-D_\Gamma(P,\lambda)|
 \le\frac{\lambda^2\epsilon}{2}\|R\|_F^2
 \le\lambda^2\epsilon\sum_iN_i^2.
 \tag{12}
\]

第二步使用||N_iP_i−n_i||₂≤sqrt(2)N_i。因而
D_tilde−λ²ε||R||²/2仍是真实问题的下界；只报近似图上的gap不足以证明真实训练目标。ε必须有真实上界，不能把普通浮点估计当严格证明。相同点同一Gram的对偶差公式可直接核对符号与常数。

不同步的P与λ可以组成一个合法的对偶测试点，只要P仍在各单纯形、λ统一非负并使用同一个冻结Γ/z/n。它不自动是当前原始最优点，也不能混合不同backbone、核或数据版本。原子持久提交解决提交顺序和重放身份；它不解决上述优化、统计或网络收敛问题。

## 7. 预先冻结的小型数值核对

配套检查只用三组确定性合成表示、词表3–5类和4行以内的正定核问题。检查包括：Gram/插值/范数、耦合KKT、λ曲率、完整Fenchel gap、SLSQP独立约束解、gauge分解、未观测表示范数/NLL/KL/TV界、近似Gram对偶误差、常数核1/8不可行例。

所有误差容差、循环上限和单次预算写入PROTOCOL.json。该实验不运行大模型、不读取真实训练/总体数组、不改变现有场、不产生新的未见质量证据。共享场的实际模型实现、可扩展稀疏/低秩求解、真实网络通信和持续学习收益仍须后续具体实验。

## 8. 这与 FBSDE 边界求解究竟是什么关系

### 无噪声、固定表示和二次控制成本

人为规定权重场从零开始，\(\dot W_t=U_t\)，时域为 \([0,T]\)，其中 \(0<T<\infty\)，并最小化
\(\frac12\int_0^T\|U_t\|_{\mathcal H}^2dt\)，终端满足 \(L(W_T)\le\alpha\)。
Cauchy–Schwarz 给出
\[
 \frac12\int_0^T\|U_t\|_{\mathcal H}^2dt
 \ge \frac{\|W_T\|_{\mathcal H}^2}{2T},
\]
且常值控制 \(U_t=W_T/T\) 取等。因此这个特定动力学恰好退化成前面的静态优化，最优终端 V 不随 T 改变；最优能量变为 J(V)/T，乘子变为 λ*/T。这里的初值是我们指定的**权重场初值**，不是输入文本经 encoder 得到的 hidden 初值。

在有限表示坐标中，把终端修正记作 V_T，取控制 \(\dot V_t=u_t\)，代价
\(\frac12\int_0^T\operatorname{tr}(u_t^\top\Gamma^{-1}u_t)dt\)。
Hamiltonian 关于 u 的一阶条件给出 \(u_t=-\Gamma P_t\)。伴随与边界是
\[
 \dot V_t=-\Gamma P_t,\qquad
 \dot P_t=0,\qquad
 V_0=0,\quad P_T=\lambda g(V_T).
\]
消去常值 P 得 \(V_T=-T\lambda\Gamma g(V_T)\)，即式(4)中乘子换成 Tλ。初始 hidden、目标 token、终端伴随条件和权重初值是四种不同对象，不能把它们互相替代。

### 固定扩散下的适应随机控制

另行规定有限维 Brownian 概率空间及其通常增广的 Brownian 滤过、固定矩阵扩散 Σ、Γ≻0，以及控制 Hilbert 空间 \(L^2_{\mathrm{prog}}(\Omega\times[0,T];\mathbb R^{n\times m})\)，并使用
\[
 dV_t=u_tdt+\Sigma dB_t,\qquad V_0=0,\qquad
 \mathbb E L(V_T)\le\alpha.
\]
目标仍为期望二次控制能量 \(C(u)\)。终端线性算子有界：\(\|\int_0^T u_tdt\|_{L^2}\le\sqrt T\|u\|_{L^2}\)。完整词表交叉熵的梯度 g 有界，所以 \(u\mapsto\mathbb E L(V_T)\) 是连续凸泛函；其可行次水平集弱闭。非空可行集上的二次强制性与 Hilbert 空间的弱紧性给出存在，能量严格凸给出唯一性。若进一步满足 Slater 条件，则有有限非负的期望约束乘子 λ，并满足互补条件。固定 λ 后，终端梯度平方可积；在上述 Brownian 滤过下用鞅表示可写
\[
 dV_t=-\Gamma P_tdt+\Sigma dB_t,\qquad
 dP_t=Z_t dB_t,\qquad
 P_T=\lambda g(V_T).
 \tag{13}
\]
这里 P_t 是终端梯度的条件期望，不是观测终端 token 本身。必要性来自终端变分和条件期望。充分性对**增广目标** \(\mathcal L_\lambda(u)=C(u)+\lambda(\mathbb E L(V_T)-\alpha)\) 使用凸性：任意控制差 Δu 满足
\(\mathcal L_\lambda(u)-\mathcal L_\lambda(u^*)\ge\mathbb E\int_0^T\langle\Gamma^{-1}u^*_t+P_t,\Delta u_t\rangle dt=0\)。
这一不等式不直接断言任意非可行控制的原能量都更大。对可行竞争控制 u，有 \(C(u)\ge\mathcal L_\lambda(u)\ge\mathcal L_\lambda(u^*)=C(u^*)\)，最后的等号来自最优点可行性与互补条件，因而得到原约束问题的最优性。若改为几乎处处的终端约束，乘子一般为随机变量，这一标量 λ 推导不再原样适用。

式(13)是一个明确规定后的 FBSDE 问题。它仍需指定 Γ、Σ、概率分布、滤过、期望目标和控制类；单个输入/输出对不提供这些数据。Σ=0 时回复上一段确定性边值问题；改变 drift、状态依赖扩散、backbone 或路径成本后，也必须重新推导伴随方程。配套实验仅检查静态有限维公式，没有运行或验证随机 FBSDE 求解器。
