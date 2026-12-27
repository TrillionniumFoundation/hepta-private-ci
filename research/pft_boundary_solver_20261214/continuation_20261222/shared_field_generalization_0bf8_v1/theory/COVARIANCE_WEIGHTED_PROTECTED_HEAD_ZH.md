# 协方差加权的保护头构造：闭式、经验 logit 风险与未见任务限制

日期：2026-12-22。状态：纯数学推导及第一手来源核查；没有执行科学实验、读取新的验证数据、选择数据或超参数，也没有修改 Git ref。本文提出一个后续可验证的目标，不改变既有 direct8-token 实验的命中结果或 fresh 评估失败判定。

加权伪逆、等式约束二次规划、协方差加权编辑、保护零空间都已有理论或模型编辑先例。ROME（NeurIPS 2022）、MEMIT（ICLR 2023）和 AlphaEdit 的具体关系见第11节；本文不主张发明这些方法，也不将下面的组合推论宣称为首创。

## 1. 固定合同：这里的“协方差”是未中心化二阶矩

父模型、backbone、tokenizer、可写且不与 embedding 绑定的输出头、训练前缀集合、保护矩阵 P、目标 hidden H 和端点 D 全部固定。记

\[
W_0,A\in\mathbb R^{m\times d},\quad
H\in\mathbb R^{d\times s},\quad
P\in\mathbb R^{d\times p},\quad D\in\mathbb R^{m\times s}.
\]

A 是输出头增量。H 的列是已知 solution 的正确前缀 hidden；D 可以沿用先前完整词表 margin water-filling 的同一端点。约束为

\[
AH=D,\qquad AP=0. \tag{1}
\]

给定 n 个训练前缀 hidden x_i，定义

\[
C=\frac1n\sum_{i=1}^{n}x_ix_i^\top,\qquad
\epsilon=\frac{\operatorname{tr}C}{d},\qquad Q=C+\epsilon I.
\tag{2}
\]

C 没有减去均值；若改成中心化协方差，下文与实际 logit 扰动均方的恒等式就改变了。n 是前缀数，不是文章数。32篇文章各取2个位置时 n=64，均匀前缀平均恰好等于文章内先平均再跨文章平均；不同文章位置数不同时，两者不等价，应在协议中先固定权重。

本方案要求 trace(C)>0；零 trace 则拒绝，不临时改用另一个 ridge。非零时 Q 正定，目标是

\[
J_Q(A)=\frac12\operatorname{tr}(AQA^\top)
=\frac12 R_C(A)+\frac{\epsilon}{2}\|A\|_F^2,
\quad
R_C(A)=\frac1n\sum_i\|Ax_i\|_2^2.
\tag{3}
\]

R_C 是经验平方 logit 扰动，不是交叉熵、语义错误率或动态 NDU 价值。Q 是 hidden 侧的 d×d 度量，不是实际优化器参数更新的噪声协方差。

## 2. 可达性与唯一加权解

取 N∈R^{d×r} 为 ker(Pᵀ) 的正交基，r=d−rank(P)。AP=0 当且仅当 A=XNᵀ。设

\[
U=N^\top H,\qquad G=N^\top QN\succ0,\qquad
K=U^\top G^{-1}U.
\tag{4}
\]

约束化为 XU=D，目标为 tr(XGXᵀ)/2。令 Z=XG^{1/2}、V=G^{-1/2}U，则 ZV=D 且目标为 ‖Z‖²/2。因此可达条件为

\[
D=DV^+V=DU^+U
\quad\Longleftrightarrow\quad \ker U\subseteq\ker D.
\tag{5}
\]

最后一个投影相同，是因为 G^{-1/2} 可逆，不改变 U 的行空间或零空间。改变正定度量不改变原约束的可达性，不能用 ridge 修复不可达端点。

在可达条件下，唯一最优头增量为

\[
\boxed{
A_Q=DK^+U^\top G^{-1}N^\top
}
\tag{6}
\]

且

\[
J_Q(A_Q)=\tfrac12\operatorname{tr}(DK^+D^\top).
\tag{7}
\]

证明：最小范数白化解是 Z*=DV⁺；由 V⁺=(VᵀV)⁺Vᵀ 代回即得式(6)。任意额外 Z 方向属于 V 的左零空间，与 Z* Frobenius 正交。Q 正定同时保证原问题严格凸，所以可行时整个 A 唯一，而不仅是预测唯一。

若 U 满列秩，K 正定，式(6)中的 K⁺ 可以改为 K⁻¹；此时所有 D 都可达。若 s>rank(U)，只有满足式(5)的特殊 D 可达。r=0 时仅 A=0，因而必须 D=0。实现可处理该退化情况，或预先声明当前 full-column-rank 方法拒绝它。

### 等价的原坐标形式

定义

\[
M_Q=NG^{-1}N^\top
=Q^{-1}-Q^{-1}P(P^\top Q^{-1}P)^+P^\top Q^{-1}.
\tag{8}
\]

这是 Q^{-1/2} 左右夹住 ker((Q^{-1/2}P)ᵀ) 正交投影得到的矩阵，满足
M_QP=0、M_QQM_Q=M_Q。于是 K=HᵀM_QH，且

\[
A_Q=D(H^\top M_QH)^+H^\top M_Q.
\tag{9}
\]

实际计算宜在 N 的坐标下解 G 的 Cholesky 系统，并对白化目标矩阵做 SVD；不要显式求 Q 的逆，也不要把 Gram 逆掩盖为无条件稳定的公式。

## 3. 条件数与尺度

C≽0 且 trace(C)>0，所以

\[
\lambda_{\min}(Q)\ge\epsilon,\qquad
\lambda_{\max}(Q)\le\operatorname{tr}C+\epsilon=(d+1)\epsilon.
\]

因此在r>0时，

\[
\kappa_2(Q)\le d+1,\qquad \kappa_2(G)\le d+1. \tag{10}
\]

当前 d=128 时，上界为129。它只控制度量白化，不保证目标／保护几何良好。满列秩 U 下，

\[
\kappa_2(K)\le\kappa_2(G)\kappa_2(U)^2.
\tag{11}
\]

因此目标仍可能接近保护 span、或各目标 hidden 几乎线性相关。应同时保留原 H、P 的尺度、U 的奇异值、白化 V 的奇异值、原约束残差和实际 F32 行为。数值截断不等于证明精确实数零空间。

若所有训练 x_i 同比缩放，C 和此规则得到的 Q 同比缩放，式(6)的最优 A 不变。但任意可逆 hidden 重参数化一般不会把 εI 按相同规则协变运输；本方案固定原生 hidden 坐标，不声称任意 gauge 下相同的最小能量代表。

## 4. 与 Euclidean 解的比较：实际 C 风险也下降

令 A_E 是满足同一个固定 D、H、P 的 Euclidean 最小 Frobenius 范数解，令

\[
\Delta=A_Q-A_E,\qquad R_Q(A)=\operatorname{tr}(AQA^\top).
\]

两者同属一个仿射可行集，故 ΔH=ΔP=0。Euclidean 投影的正交性与 Q 投影的正交性分别给出

\[
\langle A_E,\Delta\rangle_F=0,\qquad
\langle A_QQ,\Delta\rangle_F=0.
\tag{12}
\]

由第一式，

\[
\|A_Q\|_F^2=\|A_E\|_F^2+\|\Delta\|_F^2.
\tag{13}
\]

由第二式展开 A_E=A_Q−Δ，

\[
\boxed{R_Q(A_E)-R_Q(A_Q)=R_Q(\Delta)\ge0.} \tag{14}
\]

再减去各自的 ridge 项，得到更明确的经验风险恒等式：

\[
\boxed{
R_C(A_E)-R_C(A_Q)=R_C(\Delta)+2\epsilon\|\Delta\|_F^2\ge0.
}
\tag{15}
\]

所以在这个严格的同端点比较中，下降的不只是 regularized 目标，实际训练前缀的平方 logit 扰动也下降；若 A_Q≠A_E，则两者都严格下降。相应地，参数范数通常增大，不能同时宣称取得最小 Euclidean 头。

还可给出一个粗略参数幅度界：

\[
\|A_E\|_F\le\|A_Q\|_F
\le\sqrt{\lambda_{\max}(Q)/\epsilon}\,\|A_E\|_F
\le\sqrt{d+1}\,\|A_E\|_F.
\tag{16}
\]

若训练 hidden 全部位于 span(P)，所有可行 A 的 R_C 都为0，式(15)迫使 A_Q=A_E；此时引入 C 不会带来变化。

式(15)的比较对象和可行集必须一致。若同时把 D 改成联合 margin 最优端点，就不能继续套用该恒等式与旧的 fixed-D Euclidean 头比较。对于同一个凸 margin 可行集的两个真正全局极小点，仍能用各自最优性推得 R_C(A_Q)≤R_C(A_E)，但仿射正交恒等式改为相应不等式；旧 water-filling 头未必是那个 Euclidean 全局最小点。

## 5. Logit、KL、CE 与未见分布之间的边界

### 5.1 能直接证明的 KL／CE 上界

对任一固定 hidden h，记 δ=Ah、父 logits z₀、p₀=softmax(z₀)，真实标签为 y。完整 softmax 的 Hessian 是 diag(p)−ppᵀ，其算子范数≤1/2：对任意单位向量 v，分类方差不超过取值范围平方的1/4，而该范围平方≤2‖v‖²。

Taylor 积分给

\[
0\le {\rm KL}(p_0\|\operatorname{softmax}(z_0+\delta))
\le \tfrac14\|\delta\|_2^2,
\tag{17}
\]
\[
\Delta{\rm CE}
\le(p_0-e_y)^\top Ah+\tfrac14\|Ah\|_2^2,\qquad
|\Delta{\rm CE}|\le\sqrt2\|Ah\|_2.
\tag{18}
\]

因此训练前缀的平均 parent-to-candidate KL≤R_C(A)/4，平均 CE 改变量的绝对值≤√(2R_C(A))。这是上界下降，不是实际 KL 或 CE 必然下降。CE 上界还包含标签相关的一阶项；C 本身没有这些标签信息。

若预先知道某个目标分布的
C_*=E[hhᵀ]≼αQ，则

\[
E_*{\rm KL}(p_0\|p_A)\le\alpha R_Q(A)/4,\qquad
|E_*\Delta{\rm CE}|\le\sqrt{2\alpha R_Q(A)}.
\tag{19}
\]

这仍只约束幅度，并不保证非正 CE。可用的充分条件是另行证明
E_*[(p₀−e_y)ᵀAh]+R_{C_*}(A)/4≤0；仅有协方差界不够。ε 的正定化作用也不证明经验 C 覆盖未来分布。

### 5.2 有界协方差偏移时的 logit 风险比较

若 C_*=C+E、‖E‖op≤δ_C，则由式(15)

\[
R_{C_*}(A_Q)-R_{C_*}(A_E)
\le -R_C(\Delta)-2\epsilon\|\Delta\|_F^2
+\delta_C\{\|\Delta\|_F^2+2\|A_E\|_F\|\Delta\|_F\}.
\tag{20}
\]

右侧为负是未见分布平方 logit 风险下降的一个充分条件。δ_C 必须有独立依据，不能用新验证结果反推后再声称事先保证。即便式(20)成立，CE 仍有一阶项。

### 5.3 显式反例：经验扰动更小，未见标签 CE 更差

取 d=m=2、无保护约束、W₀=0，

\[
H=e_1,\quad D=(1/2,-1/2)^\top,\quad
x_{\rm train}=(1,1)^\top.
\]

于是 C=[[1,1],[1,1]]、ε=1、Q=[[2,1],[1,2]]。两个解为

\[
A_E=\begin{pmatrix}.5&0\\-.5&0\end{pmatrix},\qquad
A_Q=\begin{pmatrix}.5&-.25\\-.5&.25\end{pmatrix}.
\]

直接代数计算：
R_C(A_E)=.5、R_C(A_Q)=.125；
R_Q(A_E)=1、R_Q(A_Q)=.75。
二者在目标 H 上都严格达到相同 D。

但在未见 hidden e₂、标签1上，A_E 不改变父概率，NLL=log2；A_Q 给 logits (−.25,.25)，NLL=log(1+exp(.5))>log2。这个反例严格遵守所指定的 trace/d ridge，无需调参。甚至在训练 hidden (1,1)、标签1上，A_Q 的 CE 也高于 A_E，尽管二者都比父模型低；可见平方 logit 扰动与标签损失不是同一排序。

更一般地，只要某个未见 h 的预测概率发生变化，总有至少一个词概率下降；把该词作为真实标签，CE 就上升。对任意未知标签分布都保证不劣，除非该 h 的概率不变。有限 P 的精确保留、经验平均扰动或其最坏任务 proxy，都不能替代动态 NDU 所需的条件风险／转移分布／未来反馈论证。生成后续 token 还改变随后访问的前缀分布，固定 teacher-forcing C 没有自动覆盖这种变化。


## 6. 加权最小能量／退化 FBSDE 的准确解释

选择人工控制系统 A(0)=0、dA/dt=u，时域 T>0；终端集合为 S={A:AH=D,AP=0}。固定 Q 的问题是

\[
\inf_{A(T)\in S}\frac12\int_0^T\operatorname{tr}(u(t)Qu(t)^\top)\,dt.
\tag{21}
\]

对白化路径用 Cauchy–Schwarz，给定终点 A_T 时最小代价为 J_Q(A_T)/T，取等路径 A(t)=tA_T/T。在式(5)可达时，最优终点正是式(6)，控制为 u=A_Q/T。

取最小化 Hamiltonian
\(\mathcal H(u,Y)=\operatorname{tr}(uQu^\top)/2+\langle Y,u\rangle_F\)，则

\[
\dot A=-YQ^{-1},\quad \dot Y=0,\quad Y(T)\in N_S(A(T)).
\tag{22}
\]

normal cone 约定为 N_S(A)={Y:〈Y,B−A〉≤0,∀B∈S}。实际解 Y=−A_QQ/T 和终端KKT一致。若写成随机前后向形式，它只是零扩散、Z=0的确定性特例。

这里选择了参数积分器和成本，没有推导真实SGD／Adam的漂移、动量状态、扩散或历史。hidden二阶矩C不能替代实际梯度噪声的joint covariance。已知W₀才使A(0)=0有明确含义，知道prompt并不等于知道参数初态；条件解唯一性不识别原训练权重。

## 7. F32 部署仍需独立验收

若有效存储增量 A_store=A_Q+E，则在固定训练hidden上

\[
R_C(A_{\rm store})\le
(\sqrt{R_C(A_Q)}+\sqrt{R_C(E)})^2,\quad
R_C(E)\le\lambda_{\max}(C)\|E\|_F^2.
\tag{23}
\]

式(15)的实数优势需要大于舍入影响，才可转成存储后优势。若两头都经过F32写入，应计两侧误差，或直接比较实际存储矩阵在同一训练hidden上的扰动。

原目标／保护等式、完整词表margin、实际greedy、保护argmax、真实NLL/KL与新任务尾部仍逐项检查。[DIRECT_SEQUENCE_PROTECTED_HEAD_ZH.md](DIRECT_SEQUENCE_PROTECTED_HEAD_ZH.md) 的基准误差、等式残差、写入误差、短前缀hidden差异与head算术误差分解继续适用。普通F64残差不是区间证书。


## 8. 联合 margin-QP 与低目标维度协调问题

要在所有合格端点中最小化J_Q，应解

\[
\min_{A:\ AP=0}J_Q(A),\quad
(e_{y_t}-e_v)^\top(W_0H+AH)_{:t}\ge\kappa\quad(v\ne y_t).
\tag{24}
\]

固定D的式(6)不自动解此问题。下述分解要求U满列秩、K≻0；rank-deficient情形仍需行空间兼容约束。

令a=W₀H，D的第v行为d_vᵀ，d_v∈R^s。由式(7)，联合问题等价于

\[
\min_D\frac12\sum_vd_v^\top K^{-1}d_v,\quad
a_{y_t,t}+d_{y_t,t}\ge a_{vt}+d_{vt}+\kappa.
\tag{25}
\]

若K为对角阵，每列目标只是各自范数乘一个正数，逐列water-filling恰好给联合最优D；s=1属于此情况。一般非对角K耦合各时点，已有两时点反例表明逐列构造可能严格次优。

### 8.1 完整对偶与s维协调乘子

定义I_v={t:y_t=v}、J_v为补集、c_v=a_v+κ1_{J_v}。完整对偶为

\[
\max_{\{\beta_v\}}
\sum_vc_v^\top\beta_v-\frac12\sum_v\beta_v^\top K\beta_v,
\quad \sum_v\beta_v=0,\quad \beta_{v,J_v}\ge0,
\tag{26}
\]

其中β_{v,I_v}自由。非目标坐标是普通margin约束的非负乘子；平衡条件使目标坐标为其他词乘子之和的负值。完整对偶仍有O(ms)个变量。

对s个平衡约束引入θ∈R^s，得到

\[
\min_\theta F(\theta)=\sum_v f_v(\theta),
\tag{27}
\]
\[
f_v(\theta)=\max_{\beta_{v,J_v}\ge0}
[-\tfrac12\beta_v^\top K\beta_v-\beta_v^\top b_v(\theta)],
\quad b_v=\theta-a_v-\kappa1_{J_v}.
\tag{28}
\]

θ可解释为每个时点目标词的最终logit。它是完整行对偶平衡约束的s维乘子，不表示总计算只剩s个数；每个词仍需一个至多s维QP及完整词表扫描。

对应行primal为

\[
f_v(\theta)=\min_{d_v}\tfrac12d_v^\top K^{-1}d_v,\quad
d_{v,I_v}=b_{v,I_v},\quad d_{v,J_v}\le b_{v,J_v}.
\tag{29}
\]

Lagrangian取二次型加βᵀ(d−b)，故d_v=−Kβ_v。K正定保证行乘子唯一，包络导数为

\[
\nabla F(\theta)=-\sum_v\beta_v(\theta).
\tag{30}
\]


### 8.2 强凸性与停止界

任意θ、θ'的行最优d，其目标坐标覆盖全部s个位置，故

\[
\sum_v\|d_v(\theta)-d_v(\theta')\|^2\ge\|\theta-\theta'\|^2.
\]

这些行解的凸组合对中间θ可行。对行二次型使用强凸Jensen，得到F至少以1/λmax(K)强凸。行乘子解映射以1/λmin(K) Lipschitz，因而m/λmin(K)是∇F的安全全局Lipschitz上界。精确内层下，

\[
F(\theta)-\min F\le
\frac{\lambda_{\max}(K)}2\left\|\sum_v\beta_v(\theta)\right\|^2.
\tag{31}
\]

8-token情形可使用8维协调优化器，但没有有限预算必通过或全模型训练闭式结论。m=50304使粗Lipschitz上界可能很松。K正定且全部目标label行保留是关键；半正定或删除目标行时不能沿用此强凸界。

行QP可用active set：S包含I_v及活跃的J_v，候选
β_S=−K_{SS}^{−1}b_S、β_{Sᶜ}=0；再检查β_{S∩J_v}≥0、d_I=b_I、d_J≤b_J。至多2^s个集合，可共享K的主子矩阵分解，但每词求解、活动集合检查和词表扫描均计成本。不能忽略未进入任意top-k的词表约束。

### 8.3 可行 primal／dual gap

任意满足全部margin的D由式(6)产生保护可行头；任意满足式(26)的β给下界
\(L(\beta)=\sum_vc_v^\top\beta_v-\frac12\sum_v\beta_v^\top K\beta_v\)。
于是

\[
0\le J_Q(A)-J_Q(A_*)\le
\underbrace{J_Q(A)-L(\beta)}_{\mathrm{gap}},
\quad
\|A-A_*\|_F\le\sqrt{2\,\mathrm{gap}/\epsilon}.
\tag{32}
\]

若行乘子尚未平衡，保留其非目标坐标的非负值，将每个目标坐标设为该时点其他词之和的负值，即得对偶可行点。gap可能变松，但仍是合法下界。近似行primal可把目标坐标设为b_I、其余坐标截到上界b_J，得到式(29)的可行点，再构造A。实际浮点可行性与gap仍需误差说明；没有向外舍入时只报告诊断，不能把近似内层代入式(31)而隐去误差。


## 9. 真实模型观察与完整成本

C需要真实backbone hidden。最后只解8×8或128×128矩阵，不意味着这些观察或整个词表输出成本为0。

若预先固定32篇训练文章、每篇128输入token、位置63/127、batch4，则从头构建C的观察成本为：

| 操作 | 数量 |
|---|---:|
| backbone forward | 8次 |
| 输入token | 4096 |
| 选中的hidden | 64×128 |
| 仅为C所需output-head forward | 0次 |
| C矩阵乘 | 1次，128×64乘64×128 |

这是backbone-only收集路径；若沿用会额外调用head的observe函数，实际head调用和rows仍须照计。这是与已有训练集合相容的成本例子，不是本稿执行或重新选择的样本。可靠档案若已有相同hidden，可复用并把新增观察记0，同时保留原缓存生成成本和身份。跨版本或不同前缀的hidden不能仅凭权重SHA假设逐bit相同。

完整费用还包括目标H、保护P的已有或新增观察；完整词表D；保护零空间分解；C/ridge、G解系统及目标白化SVD；两个候选的独立原约束核对；F32头重建/写入；实际greedy、保护及新任务评估；缓存、同步、I/O和进程启动/终止。

m=50304、d=128、s=8时，完整F64增量含6,438,912个元素，约51.5MB。式(6)可保存为m×s和s×d两个低秩因子；实际重建原生头仍有O(msd)工作和m×d写入。只保留因子、作为额外模块推理是另一种部署口径，不能混用成本。联合margin每次θ迭代还需完整词表的行QP、乘子和gap。

可实现接口如下；本稿没有执行：

    build_metric(train_hidden, protection_hidden, frozen_policy)
        -> C, epsilon, N, G, factorization, source_and_cost
    solve_fixed_endpoint(H, D, metric)
        -> factors, compatibility, primal_and_KKT_residuals
    compare_same_endpoint(A_E, A_Q, C, epsilon)
        -> R_C, R_Q, norms, identities_13_to_15_residuals
    joint_margin_oracle(theta, parent_logits, K, targets, margin)
        -> F, gradient, row_QP_counts, primal_D, dual_beta, gap
    install_and_audit_native_head(parent, factors)
        -> stored_identity, actual_F32_greedy, protection, costs

运行前须冻结数据、单一ε规则、数值秩/残差容差、路线与预算。固定D加权构造和联合margin求解是不同候选，不能运行后择优仍宣称只有一条预定方案。

## 10. 可证伪标准及尚未闭合项

下一实现可分别核对白化SVD与原坐标KKT解、不可达D拒绝、AH−D/AP原残差、式(13)–(15)、C/Q风险、实际F32边界与保护、联合margin的全词表可行性及primal-dual gap。前文2维反例须保持“经验扰动改善、未见CE变差”，否则实现或报告口径有错。

即便这些代数检查全部通过，仍未证明新任务平均/尾部CE、生成中的前缀分布偏移、动态NDU、完整速度/资源优势或去中心化通信效率。已用于提出新目标的旧fresh16可以保留作事后诊断，但不是新方案的未见验收；不能据其调整ε、前缀或端点后声称无适应。本文没有读取这些新数据，也不改变已有失败判定。


## 11. 第一手来源与本轮定位

1. **经典约束二次规划。** [Boyd–Vandenberghe官方讲义](https://web.stanford.edu/~boyd/cvxbook/bv_cvxslides.pdf)，Chapter10的等式约束QP、KKT系统和零空间消元。加权最小范数解属于已有框架；本文展开维度、可达性及代价关系供实现复核。

2. **ROME，NeurIPS2022。** [论文v5](https://arxiv.org/html/2202.05262v5)，§3.1式(2)、AppendixA式(13)/(26)、§E.5；[作者项目](https://rome.baulab.info/)。其单关联更新含
   Δ=(v−Wk)kᵀC⁻¹/(kᵀC⁻¹k)，C由未中心化hidden二阶矩估计。附录明确将推导归于经典等式约束最小二乘。去掉P、只留一个目标时，本文就是这种加权rank-one形式；不是首次直接协方差权重编辑。ROME的目标value仍需另行取得，最后的插入公式不等于整条任务无须优化。

3. **MEMIT，ICLR2023。** [论文v2](https://arxiv.org/html/2210.07229v2)，§4.2式(9)/(14)/(15)、§4.3；[作者项目与会议说明](https://memit.baulab.info/)。其批更新
   Δ=RK₁ᵀ(C₀+K₁K₁ᵀ)⁻¹组合旧关联二阶矩与新关联平方误差，并在多层间分配改动、重新取得受上游改变影响的激活。多目标协方差编辑已有先例。本文固定输出头、精确AH=D及AP=0，与该批量软平方误差目标不同；不能移用其经验结果作为本方案保证。

4. **AlphaEdit。** [官方论文v4](https://arxiv.org/html/2410.02355v4)，§3和AppendixB。零空间保护也是既有编辑机制。本文的严格保护仅指有限固定P的等式，不把有限样本或数值特征值阈值等同于全部知识／未来分布保护。

5. **仓库既有研究。** [matched_readout_training/THEORY_ZH.md](../../../continuation_20261220/matched_readout_training/THEORY_ZH.md)，已读取commit b4289a7a16c664519d00f005fd2f8836020f1f94、blob be9a2ae657250db6755048c8d2f54df91583e4cf；已有保护消元、SVD、共享预条件L-BFGS比较与完整成本限制。[DIRECT_SEQUENCE_PROTECTED_HEAD_ZH.md](DIRECT_SEQUENCE_PROTECTED_HEAD_ZH.md)及[DIRECT_SEQUENCE_MINIMUM_COUNTEREXAMPLE_ZH.md](DIRECT_SEQUENCE_MINIMUM_COUNTEREXAMPLE_ZH.md)已经区分指定端点和联合margin最优性。

本轮推进是把预定trace/d ridge、固定多目标和严格有限保护放在同一合同下，给出实际C与regularized风险的精确比较、CE反例、8维协调分解，并明确真实F32、迁移与全成本仍待验证。包括风险恒等式在内的推导不作“首次发现”的优先权主张。本文没有把已知线性代数包装为全模型训练或原创突破。
