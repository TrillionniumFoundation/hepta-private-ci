# 总体保持风险、统一样本包络与共同保护构造 V1

## 0. 状态、对象与结论范围

本稿是自包含的新证明稿，没有采样、模型/图调用、数值求解、资格或旧实验重跑。N、δ、B、d 均为符号，不是已取得的总体保持结果。现有 32 个拟合保护前缀在本稿中仍只有原有经验约束含义；没有给它们添加 iid、heldout 或父分布 rollout 身份。

取整数 d≥1、k≥1。固定已知父模型、网络主体、前缀到特征的函数 h、数值/输入语义和未绑定输出头。编辑行 J 非空且不覆盖整个词表，bias 不变，softmax 温度为 1。把这些行的权重差记为 W∈R^(k×d)，其余行差为零。不能同时改变主体、输入嵌入、特征 basis 或使 h 依赖 W。

给定一个**固定父前缀分布** μ；可包括 prompt 与前缀状态。假设 ||h(x)||₂≤B 对 μ 几乎处处成立，B 是覆盖分布支持的已知界，不是从有限样本取出的最大值。定义未中心化二阶矩

\[
\Sigma=\mathbb E_\mu[h h^\top],\qquad
\mathcal R_\mu(W)=\mathbb E_\mu D_{\rm KL}(p(\cdot|x)\|q_W(\cdot|x)).
\]

Σ 不是通常减去均值后的 covariance。恒定非零 h 的 centered covariance 为零，而 ||Wh||² 可非零；因此这里不能擅自中心化。

本稿给出一个对所有 W 同时成立的概率事件、该事件内的最小二次风险上界解，以及包含跨物理块代价的分布式公式。它解决的是“什么采样与矩阵条件可以给总体保证”的理论合同；没有替当前 32 个前缀补造这些条件。

## 1. 单前缀 KL 到未中心化二阶风险

令完整词表 logit 差为 a=pad_J(Wh)，父概率 p 为有限 logits 的数学 softmax。设

\[
f(t)=\log\sum_v p_v e^{t a_v}.
\]

于是 KL(p||q)=f(1)−f(0)−f'(0)，而 f''(t) 是在倾斜概率 p_v e^(t a_v) 下 a_v 的方差。任意取值于 [a_min,a_max] 的变量，其方差不超过 (a_max−a_min)²/4：减去区间中点的二阶矩至多为此数，而方差是所有常数中心化二阶矩的最小值。由积分余项，

\[
D_{\rm KL}(p\|q)
=\int_0^1(1-t)f''(t)\,dt
\le\frac{\operatorname{osc}(a)^2}{8}
\le\frac{\|a\|_2^2}{4}
=\frac{\|Wh\|_2^2}{4}.
\tag{1}
\]

第二个不等式来自 (a_i−a_j)²≤2(a_i²+a_j²)≤2||a||²。此方向是 KL(父 || 编辑)，不是反向 KL 或 greedy 字符串分布的 KL。

有界 h 和有限 W 使上式可积，故

\[
\boxed{\mathcal R_\mu(W)\le
\frac14\operatorname{tr}(W\Sigma W^\top).}
\tag{2}
\]

这一步仍需要已知父模型的白盒特征函数；输入和答案本身不提供 Σ、h 或父 logits。

## 2. 从有界变量独立推导有限样本尾界

以下证明不依赖未读的外部定理。令 X∈[a,b]，L=b−a，ψ(s)=log E exp(s(X−EX))。有界性允许对任意有限 s 在期望内求导，ψ(0)=ψ'(0)=0，且 ψ''(s) 是某个倾斜分布下 X 的方差。因此 ψ''(s)≤L²/4，积分得到

\[
\log\mathbb E e^{s(X-\mathbb EX)}\le s^2L^2/8.
\]

对 N 个独立同分布 X_i，独立性给乘积矩母函数。对 t>0 和 s>0，指数 Markov 不等式给

\[
\Pr\left\{\frac1N\sum_i X_i-\mathbb EX\ge t\right\}
\le \exp(-sNt+Ns^2L^2/8).
\]

取 s=4t/L²，得到 exp(−2Nt²/L²)；对 −X 同理。因此

\[
\Pr\left\{\left|\frac1N\sum_iX_i-\mathbb EX\right|\ge t\right\}
\le 2e^{-2Nt^2/L^2}.
\tag{3}
\]

L=0 时变量恒定、误差为零，单独处理，无需除以零。这是经典有界变量集中论证的完整推导，不主张新的基础概率定理。

## 3. 统一 PSD 二阶矩上包络

令 x_1,...,x_N 独立同分布于 μ，N≥1；h_i=h(x_i)，且

\[
\widehat\Sigma=\frac1N\sum_{i=1}^N h_i h_i^\top.
\]

固定 0<δ<1，先假设 B>0。独立性要求的是样本单位之间，不要求同一 h 内的坐标相互独立。

唯一对称元素共 m_d=d(d+1)/2 个。对角项 h_a²∈[0,B²]；非对角由 2|h_a h_b|≤h_a²+h_b²≤B²，满足 h_a h_b∈[−B²/2,B²/2]。因此每个唯一元素的取值区间宽均至多 B²。将式 (3) 应用于各元素并作有限并集：

\[
\Pr\{\max_{a,b}|\widehat\Sigma_{ab}-\Sigma_{ab}|>t\}
\le 2m_d\exp(-2Nt^2/B^4).
\]

取

\[
t_N=B^2\sqrt{\frac{\log(2m_d/\delta)}{2N}},
\qquad
\varepsilon_N=d\,t_N.
\tag{4}
\]

则以至少 1−δ 的概率，所有元素误差≤t_N。对误差矩阵 E=Σ−Σhat 和任意 v，

\[
|v^\top Ev|\le t_N\Big(\sum_a|v_a|\Big)^2
\le d\,t_N\|v\|_2^2.
\]

所以该事件上 −ε_N I≼Σ−Σhat≼ε_N I。取 η≥ε_N 且 η>0，令

\[
\boxed{C_N=\widehat\Sigma+\eta I\succ0,\qquad \Sigma\preceq C_N.}
\tag{5}
\]

η=ε_N 或加任意非负 ridge 均可。η 可以按样本选择更大的值，只要此不等式始终保留；不能无额外证明缩小 ε_N。若 B=0，则 Σ=0 且总体风险为零；仍需 SPD 代数时可另取 η>0，但那是保守的正则上界。

同时，已知界本身总给 Σ≼B²I。较小 N 或较大 d 下，逐元素上包络可能比该先验界更松，并不保证带来有用的数值改进。可选择一个已经证明有效的整体上包络或其凸组合；不能未经 Loewner 次序证明，把多个矩阵逐元素取最小当成新的 PSD 上包络。

## 4. 为什么同样本自适应编辑仍受统一界控制

式 (5) 是只由样本确定的有限维矩阵事件。事件一旦成立，对**所有** W∈R^(k×d) 同时有

\[
\boxed{\mathcal R_\mu(W)\le
\frac14\operatorname{tr}(WC_NW^\top)
=\frac{1}{4N}\sum_i\|Wh_i\|^2+\frac{\eta}{4}\|W\|_F^2.}
\tag{6}
\]

所以即使 W 是该样本、目标答案、优化过程或附加随机性的自适应函数，仍可直接代入；无需再对被选择的 W 单独使用“固定 W”尾界。这不是对不可数模型作并集，而是同一个 PSD 事件蕴含所有行方向的二次型不等式。

因此同一批真实 iid 校准样本可以用于拟合并使用该统一保证；它们这时不叫 heldout。历史曝光本身也不等于 iid 失效。真正缺失的是可核对的固定 μ、采样独立同分布、预定 N/δ 与支持范数界。当前 32 个拟合保护前缀没有在本稿中取得这些来源条件，不能套入式 (4) 宣称总体保证。

W、目标 H、保护 K 或正则 η 可以在上述统一事件内自适应确定。若改变主体/特征函数、父分布 μ 或未预先控制的样本选择/停止规则，则原事件不自动复用。对同一固定 μ、h 和 C_N，反复选择不同累计 W 仍被这一个事件同时覆盖；改成每轮新父模型的 rollout 分布，则是另一个分布问题。

## 5. SPD 风险矩阵下的最小二次上界

在统计好事件内，取一个已证明 Σ≼C 的对称正定矩阵 C。固定保护特征 K∈R^(d×m)、目标 H∈R^(d×n) 和目标 logit 差 D∈R^(k×n)。可在同一事件内自适应选择这些对象，但它们一旦用于下述求解，须是共同的固定输入。考虑

\[
\min_{WK=0,\;WH=D}\;\mathcal B_C(W),
\qquad
\mathcal B_C(W)=\frac14\operatorname{tr}(WCW^\top).
\tag{7}
\]

定义

\[
Q_C=K^\top C^{-1}K,\quad
P_C=C^{-1}-C^{-1}KQ_C^\dagger K^\top C^{-1},\quad
G_C=H^\top P_CH.
\tag{8}
\]

这里 P_C 是带度量的正半定算子，一般不是普通 Euclidean 正交投影；不可把 P_C²=P_C 当作证明步骤。正确恒等式是 P_C C P_C=P_C，且 P_C K=0。K 为空时定义 P_C=C⁻¹。

**定理。** 可行性等价于

\[
\boxed{D=D G_C^\dagger G_C.}
\tag{9}
\]

可行时唯一最小风险二次上界编辑为

\[
\boxed{W_C^*=D G_C^\dagger H^\top P_C,\qquad
\min\mathcal B_C=\frac14\operatorname{tr}(D G_C^\dagger D^\top).}
\tag{10}
\]

若 G_C≻0，用普通逆即可，任意 D 都可达。G_C 奇异只限制具体 D 的相容性，不表示所有端点不可达。

**完整证明。** C 有唯一 SPD 平方根。令 Z=WC^(1/2)、Kbar=C^(−1/2)K、Hbar=C^(−1/2)H。保护条件变成 Z Kbar=0。取 ker(Kbarᵀ) 的标准正交基 N_C，则 Z=U N_Cᵀ，且 ||Z||_F=||U||_F。记 F_C=N_Cᵀ Hbar，剩余约束为 U F_C=D，而 G_C=F_CᵀF_C。

UF_C=D 可解当且仅当 D 每一行在 row(F_C) 中，即 D=D F_C†F_C=D G_C†G_C。可行时取 U*=D G_C†F_Cᵀ。它满足约束；任意其他解 U*+V 有 V F_C=0，因此 <U*,V>_F=0，范数平方只增加 ||V||_F²。由 C≻0，回到 W 的变换可逆，故物理 W 的最优解唯一。代回给式 (10) 及最小值。

同时，P_C=C^(−1/2)N_CN_CᵀC^(−1/2)，直接给出上述 PSD、保护与 P_C C P_C 恒等式。证毕。

由 vᵀG_Cv=||N_CᵀC^(−1/2)Hv||² 可知

\[
\ker G_C=\{v:Hv\in\operatorname{span}K\}.
\]

所以 SPD 风险度量改变最优方向及代价，但不改变精确线性端点约束的可达集合。保护秩耗尽或目标近依赖仍是独立问题；C 的 ridge 不会创造新的参数自由度，也不保证 G_C 条件良好。

式 (10) 最小化的是已证明的二次**上界**，不是真实总体 KL。若其最小值≤给定预算，则在统计好事件内给出一个充分可行方案；若最小值超过预算，不能推出真实 KL 预算无解。若 D 先取自单前缀最小 KL 投影，这里是在实现同一 D 的编辑中选最小总体二次上界，不是重新证明仅有 margin 约束时的总体 KL 全局最优。

## 6. 重点退化：校准样本全进入硬保护时没有新最优方向

若 span{h_1,...,h_N}⊆span K，则每个满足 WK=0 的 W 都有 Wh_i=0。因此对 C_N=Σhat+ηI，

\[
\boxed{\mathcal B_{C_N}(W)=\eta\|W\|_F^2/4
\quad\text{在整个可行域内精确成立。}}
\tag{11}
\]

令 P_0 是 ker Kᵀ 的 Euclidean 正交投影，G_0=HᵀP_0H。相容时最优编辑恰为原来的最小 Frobenius 范数解，

\[
W^*=D G_0^\dagger H^\top P_0,\qquad
\min\mathcal B_{C_N}=\eta\,\operatorname{tr}(D G_0^\dagger D^\top)/4.
\]

**这里新增的是有条件的总体风险保证，不是一个新的最优编辑方向。** 无需为同一解额外构造稠密风险逆。经验保持为零也不意味着总体保持为零，式 (11) 仍保留范数惩罚。

若独立校准样本更丰富，而硬保护 K 只覆盖其中一部分或另一个固定子集，则经验二次项不必消失，风险度量才可能改变最优方向。更多 iid 样本可使统计包络更紧，但若同时全部加进硬保护，保护秩也可能增加、缩小可达空间；不能把扩大精确保护和无限连续可编辑容量同时免费获得。

## 7. 一般稠密 C 的物理分块：先有共同线性求解

把物理坐标完整、不重叠地分成 d_s 维块。C 通常有非零跨块 C_sr。先共同求

\[
C U=K,\qquad C V=H.
\tag{12}
\]

第 s 个块方程是 Σ_r C_sr U_r=K_s、Σ_r C_sr V_r=H_s，不是 C_ss⁻¹K_s 或 C_ss⁻¹H_s。

之后可求和得到

\[
Q=\sum_sK_s^\top U_s,\quad
M=\sum_sK_s^\top V_s,\quad
A=\sum_sH_s^\top V_s.
\]

Q=KᵀC⁻¹K、M=KᵀC⁻¹H、A=HᵀC⁻¹H。ker Q=ker K，因此 M 属于 Q 的列值域。任意精确 QT=M 的解都给相同 U_sT；无需实现 Moore–Penrose 选解才能得到物理结果。令

\[
G=A-M^\top T,\quad G\Lambda=D^\top,\qquad
\boxed{W_s^\top=(V_s-U_sT)\Lambda.}
\tag{13}
\]

第二个方程可解正是式 (9)。任意两个 Λ 的差在 ker G 内，因 (V−UT) 在该核上为零，故物理 W 相同。满秩时 Λ=G⁻¹Dᵀ，式 (13) 拼接为式 (10)。

一般稠密 C 下，单个 K_sᵀU_s、H_sᵀV_s 未必对称或 PSD，只有全局和具备相应性质；不能直接复用“本地 Euclidean Gramian PSD”的语义。实际仍须计入共同 C 求解、跨块信息和验证成本。

一个精确反例：K 为空，C=((1,1/2),(1/2,1))，H=e_1，D=1。W=(1,t) 的能量 tr(WCWᵀ)=1+t+t²，最优为 (1,−1/2)，能量 3/4；丢掉跨块项会给 (1,0)，能量 1。这是手算代数反例，没有运行数值测试。

## 8. C_N 的低秩加 ridge 结构：保留跨块的精确共同路径

令 X=[h_1,...,h_N]∈R^(d×N)，则 C_N=ηI+XXᵀ/N。设

\[
S_X=N\eta I_N+X^\top X\succ0.
\]

直接相乘可验证

\[
\boxed{C_N^{-1}=\eta^{-1}(I-X S_X^{-1}X^\top).}
\tag{14}
\]

证明：C_NX=XS_X/N，因此 C_N 乘右侧为 I+XXᵀ/(Nη)−XXᵀ/(Nη)=I。没有使用未证明的稠密求逆捷径。

按物理块 X_s，可聚合

\[
X^\top X=\sum_sX_s^\top X_s,\quad
X^\top K=\sum_sX_s^\top K_s,\quad
X^\top H=\sum_sX_s^\top H_s.
\]

共同求 L_K=S_X⁻¹XᵀK、L_H=S_X⁻¹XᵀH，各所有者恢复

\[
U_s=\eta^{-1}(K_s-X_sL_K),\qquad
V_s=\eta^{-1}(H_s-X_sL_H).
\tag{15}
\]

然后接式 (13)。这条路径精确保留跨块关联，把一个 d 维公共求解改写为 N 维样本空间求解，并不等于独立块求逆。必须计入 N×N 样本 Gramian、N×m/N×n 交叉统计、共同求解和广播；N 大时未必节省资源。样本列顺序、父版本、特征和 η 必须完全一致，不能合并不同来源的局部最优权重。

若式 (11) 的全部校准样本已硬保护，风险目标已经精确退化，可直接复用最小范数结构；不应为了表面使用风险矩阵而无意义地增加式 (14)–(15) 的计算。

## 9. 可独立逐块求逆的保守上包络

设固定物理分区有 S≥1 个非空块，每块 d_s≥1。假设在一个概率至少 1−δ 的**共同事件**内，各局部未中心化二阶矩满足 Σ_ss≼C_s，且 C_s≻0。给任意 α_s>0、Σ_sα_s=1，对任意分块向量 v 逐点有

\[
\left(\sum_s v_s^\top h_s\right)^2
=\left(\sum_s\sqrt{\alpha_s}\frac{v_s^\top h_s}{\sqrt{\alpha_s}}\right)^2
\le\sum_s\frac{(v_s^\top h_s)^2}{\alpha_s}.
\]

取期望并使用局部上包络，得到

\[
\boxed{\Sigma\preceq
R_\alpha=\operatorname{blockdiag}(C_s/\alpha_s)\succ0.}
\tag{16}
\]

这不需要各 owner 特征相互独立。直接删掉跨块而使用 blockdiag(C_s) 一般无效；均匀 α_s=1/S 时必须保留 S 的膨胀因子。

一种完整有限样本实例：每个块维度 d_s，有已知 ||h_s||≤B_s；固定 δ_s>0 且 Σδ_s≤δ，在同一批 iid 样本上取

\[
\widehat\Sigma_{ss}=X_sX_s^\top/N,\quad
\varepsilon_s=d_sB_s^2
 \sqrt{\frac{\log(d_s(d_s+1)/\delta_s)}{2N}},\quad
C_s=\widehat\Sigma_{ss}+\eta_sI,\quad
\eta_s\ge\varepsilon_s,\;\eta_s>0.
\tag{17}
\]

第 3 节的证明逐块应用，再并集得共同事件；不要求不同块的事件独立。没有更紧局部范数时可使用全局 B，但可能更保守。

**α 的自适应范围。** 在共同事件内，式 (16) 对所有正的 simplex α 和所有 v 同时成立。因此 α 可按同一校准样本、目标、候选 W 或优化轨迹自适应选择；它是该次编辑固定的一个公共向量，不需要为每次 α 另扣置信度。不能让不同 owner 暗用不同向量，也不能把 α 变成逐个新输入 x 的函数后仍套固定矩阵式。

式 (17) 默认分区、δ_s、样本数和支持界在采样前固定。事后选择分区或置信分配不能只套某个单独固定分区的概率声明。若从第 3 节的全矩阵统一元素事件出发，则任何物理坐标子集也同时满足相应 d_s t_N 主子块上界；这是另一个明确可用的统一依据，不应与事后声称更紧的局部式混淆。主体、μ 和特征语义仍保持固定。

### 9.1 对 R_alpha 的共同最优恢复

令 R_s=C_s/α_s。由于全局风险矩阵现在确为 block diagonal，各所有者可独立算

\[
A_s=H_s^\top R_s^{-1}H_s,\quad
Q_s=K_s^\top R_s^{-1}K_s,\quad
M_s=K_s^\top R_s^{-1}H_s.
\]

汇总 A,Q,M，选任意精确 QT=M，G=A−MᵀT。G≻0 时

\[
E_s=R_s^{-1}(H_s-K_sT)G^{-1},\qquad
W_s^\top=E_sD^\top.
\tag{18}
\]

最小二次上界仍为 tr(DG⁻¹Dᵀ)/4，且

\[
\sum_sK_s^\top E_s=0,\quad
\sum_sH_s^\top E_s=I,\quad
\sum_sE_s^\top R_sE_s=G^{-1}.
\tag{19}
\]

最后一个恒等式是风险度量版本，不是旧 Euclidean ΣE_sᵀE_s=G⁻¹。G 奇异时用第 5 节的相容条件及等价共同线性求解；不能机械宣称全部端点可达。

### 9.2 保守性和 α 搜索成本

式 (16) 是保守替代，不是删除真实 cross blocks 后的等价目标。若 C_s 取同一个 PSD 全局 C 的主块，则相同加权 Cauchy 论证给 C≼blockdiag(C_ss/α_s)，所以在同一可行域上最小替代二次上界不会更小。若 C_s 使用不同局部维数与 δ_s 的统计膨胀，和某个全矩阵包络未必有固定 Loewner 大小关系；二者各自的有效性应分别证明，不能预言谁更紧。

完全相关的块可使膨胀在某些方向达到等号，而相互抵消方向的真实二阶风险可为零、替代上界却为正；没有普遍的小相对误差保证。

给定 α 后式 (18) 是闭式共同解。若还要搜索 α，这是一项额外的选择计算，不能算成零成本或认为同一公式已经解完联合搜索。α 变化时每块 inverse 只是 α_s C_s⁻¹ 的缩放，可缓存未缩放统计；全局 T/G、源身份与校验仍须一致更新。以上都不是实测网络或运行时间结果。

## 10. 父分布、iid 单位与序列 KL

### 10.1 真正的样本单位

必须先固定 μ 的定义：prompt 来源、父 checkpoint、原生/数学采样语义、temperature、prefix 时间选择和停止处理。仅有 seed 列表或一次“随机打乱”不能替代这些定义。

一种足够的方案是 N 条相互独立的父模型 rollout；每条使用独立抽取的 prompt（或同一个事先固定 prompt 下独立 rollout），再独立抽取一个预先规定分布的时间索引，保留该前缀特征。这样 N 个保留前缀才是相应 μ 下的 iid 样本。只固定单一 prompt 时，保证只针对该条件分布。

同一条轨迹的所有 token 前缀通常相关，不能把 T 个相关位置记成 T 个独立样本。人工挑选、依据成功/错误筛选、改变父策略或选择性丢弃失败轨迹，均需新的采样论证。对原 32 个拟合前缀重抽样，至多得到其经验分布下的 iid；不会因此覆盖原来未知的父 rollout 分布。

N 和 δ 需按固定样本方案预先指定。观察数据后停止并选取“最好的一段 N”不能直接复用固定 N 界；那需要另行设计跨时刻的统一置信事件，本稿没有声称提供它。

### 10.2 有限长度随机序列的链式关系

令 P、Q_W 是同一 prompt 分布下、同一长度上限 T 的父/编辑随机序列分布。条件分布由同一数学 softmax 规则给出，支持相容，P≪Q_W。EOS 使用共同吸收态处理：出现 EOS 后条件概率为相同确定转移、条件 KL 为零；相应风险计算特征记为零。也可直接采用事先明确的共同固定 horizon。

把序列概率因子分解并取 log 后求父分布期望，有限求和给

\[
\boxed{D_{\rm KL}(P\|Q_W)
=\sum_{t=1}^T\mathbb E_{x_{<t}\sim P}
 D_{\rm KL}(p_t(\cdot|x_{<t})\|q_{W,t}(\cdot|x_{<t})).}
\tag{20}
\]

期望必须在**父**前缀分布下，不是编辑模型 rollout 或任意 teacher-forced 集合。若 μ 是这些父时间边际的均匀混合，Σbar=E_μ[hhᵀ]，则

\[
D_{\rm KL}(P\|Q_W)
\le\frac{T}{4}\operatorname{tr}(W\overline\Sigma W^\top)
\le\frac{T}{4}\operatorname{tr}(WC_NW^\top)
\tag{21}
\]

在对应统计事件内成立。每前缀预算与总序列预算相差此 T 因子；任意 μ 不能自动乘 T 得到序列保证。

也可利用每条独立 rollout 的全部 T 个位置，先形成一个随机矩阵

\[
Y_i=\frac1T\sum_{t=1}^T h_{it}h_{it}^\top,\qquad
\widehat\Sigma_{\rm traj}=\frac1N\sum_{i=1}^N Y_i.
\]

N 个 Y_i 独立，每个唯一元素仍在宽至多 B² 的同一区间内，所以第 3 节证明原样成立，**统计样本数仍是 N，不是 NT**。若为了式 (14) 采用全部位置的特征矩阵，则有 NT 列，低秩样本 Gramian 的计算维数也可能是 NT；不能同时把统计和计算都冒记成更小或更大的有利口径。

本节不自动覆盖改变支持的 top-k/top-p、不同停止策略或不可执行的截断路径。若这些处理依赖编辑后的 logits，则式 (1) 的 simple softmax 模型与绝对连续性需重新核对。greedy 输出是确定性路径；小 softmax KL 不保证 argmax 字符串相同，更不应把式 (20) 当成两个 greedy Dirac 分布的 KL。贪心目标仍需实际前缀正 margin 与一致的 EOS/stop/cache 语义。

## 11. 从明确 LayerNorm 算子得到特征范数界

这里给一个可用的充分条件，不假定已读到当前模型的实际 γ、β 数值。若输出头输入恰为下述精确实数 LayerNorm 的输出：

\[
h=\gamma\odot\frac{x-\bar x\mathbf1}{\sqrt{v+\epsilon_{\rm LN}}}+\beta,\qquad
v=\frac1d\sum_j(x_j-\bar x)^2,\quad\epsilon_{\rm LN}>0,
\]

则归一部分的平方范数为 d v/(v+ε_LN)≤d，因此

\[
\boxed{\|h\|_2\le B_{\rm LN}
=\|\gamma\|_\infty\sqrt d+\|\beta\|_2.}
\tag{22}
\]

这个证明不需先限制有限实数 x 的振幅，但要求分母/算子确实如此定义，并且头输入没有再经过未计入的放大变换。它不能直接证明实际 F32 实现永不溢出或满足同样误差。若另有全支持的特征误差界 ||h_native−h_exact||≤ξ_h，才可使用 B_native=B_LN+ξ_h。

实际 head role、是否与输入嵌入共享存储、bias/temperature、LayerNorm 参数与数值路径都需冻结。仅在 32 个已见前缀测得最大 ||h_i||，不能作为总体支持界 B。若编辑 bias，必须显式增广常数特征及维数/范数预算；本稿当前权重族没有默默包含这一变化。

## 12. 原生存储与数值误差必须另入界

### 12.1 二阶矩与包络的舍入

若实际保存的对称矩阵 Σtilde 满足已验证的 ||Σtilde−Σhat||_op≤ζ，则在原统计事件内

\[
\Sigma\preceq\widetilde\Sigma+(\eta+\zeta)I.
\tag{23}
\]

右侧仍 SPD，因为 Σhat≽0、η>0。实际 η 的计算还须向外保证不小于式 (4) 的值；普通 exp/log/sqrt 近似没有自动提供严格的置信包络。不得以未控误差的经验矩阵或 rank 阈值代替这些条件。

### 12.2 原生 logit 差

对实际存储权重差 W，如果同一前缀下原生完整 logit 差可写成

\[
a_{\rm native}(x)=\operatorname{pad}_J(Wh(x))+e(x),
\]

并另有覆盖 μ 的 E||e||²≤η_e²，则由 Cauchy–Schwarz，

\[
\boxed{\mathcal R_{\mu,\rm native}(W)
\le\frac14\left(\sqrt{\operatorname{tr}(WC_NW^\top)}+\eta_e\right)^2.}
\tag{24}
\]

这里的概率是有限原生 logits 对应的数学 softmax。e 必须包含父/编辑差值所需的全部算术误差；不能只控制其中一次乘法或只在拟合前缀上观察误差。若 W 自适应选择，该误差条件也须对选定 W 确实有效，或具有同族统一证明。

直接对**实际存储**的 W 使用统一式 (6) 是允许的；舍入后 W 仍只是事件内众多矩阵之一。但 WK=0、WH=D 和最优性可能被写入破坏，必须分别核对，不能从风险上界倒推这些等式成立。

若主体或上游 LoRA 也改变，h 不再是原先的固定函数，本稿不能直接赋予原 joint body+head 候选总体保证。若浮点 softmax 下溢产生零概率，其数值张量也不自动等于本稿的数学分布，完整词表 KL 的计算/采样语义须另证。

## 13. 完整代价、可缓存内容与下一步合同

本稿没有新增实验，因此以下是计算对象和代价口径，不是实测耗时或通信优势。

| 路线 | 必须实际取得或计算的内容 |
|---|---|
| 采样与特征 | 固定父 rollout/prompt law，独立采样单位数，实际 token/前缀数、body forward、缓存、失败/停止与保留特征 |
| 稠密 C_N | 未中心化二阶矩的跨块元素，约 O(Nd²) 乘加；d 阶分解约 O(d³)，m+n 个 RHS 约 O(d²(m+n)) |
| 低秩精确式 (14) | d×N 特征；N 阶样本 Gramian、N×m/N×n 交叉统计与共同分解；N 大时不一定比稠密路线便宜 |
| block diagonal 式 (16) | 每块局部二阶矩及支持界/置信分配，局部分解和 α 缩放；用显式保守性换取局部可逆 |
| 共同恢复 | Q 的值域解、G 的可达/条件核验、多 RHS、物理块恢复和源绑定，均有真实成本 |
| 原生验收 | 实际存储差、端点/保护、总体数值误差前提、真实 decode 与资源终态；理论推导不替代这些工作 |

这些 O 计数以标量代数运算为单位，不含位复杂度、数值精度、迭代误差、网络帧或运行环境，不能据此宣布速度胜利。

若显式传送本稿的样本空间充分统计，每个 owner 的新增数值上行为 N(N+1)/2 个样本 Gramian 元素与 N(m+n) 个交叉统计，之后还需共同系数/恢复相关通信。这不是信息论通信下界，也未计编码、来源和网络帧。若用整条轨迹的 NT 个位置建立特征矩阵，替换的是计算列数 NT，置信独立单位仍为 N。

也可先汇总原始 Euclidean Q_0=KᵀK、A_0=HᵀH、M_0=KᵀH，记 B_K=XᵀK、B_H=XᵀH，使用式 (15) 的 L_K/L_H 得

\[
Q_C=\eta^{-1}(Q_0-B_K^\top L_K),\quad
A_C=\eta^{-1}(A_0-B_H^\top L_H),\quad
M_C=\eta^{-1}(M_0-B_K^\top L_H).
\tag{25}
\]

这是式 (14) 直接展开，精确保留 cross blocks；它避免把一般不对称的 K_sᵀU_s 误当本地 PSD Gramian，却仍新增样本空间统计与求解，并可能有严重数值消去。

block diagonal 路线中，局部 Q_s/A_s 真正是加权 PSD Gramian，可按明确协议传上三角；另有 M_s、风险矩阵身份、α、采样证据与共同 T/Λ。它不等于旧 Euclidean 三统计 schema；metric 和全局语义必须成为类型身份的一部分。

仅当主体、μ、校准样本、特征输入、保护、目标顺序和数值语义保持所需对应关系时，相关特征/分解可缓存。新父 rollout 分布、新特征或新保护会使某些项失效。若搜索 α、改变目标或重估包络，新增工作需独立记录，不能算作一次“免费”的分布式合并。

### 13.1 在任何实际实例前需要冻结

- 父 checkpoint、untied head 角色、固定 h 及 basis、bias/temperature/stop/cache 语义。
- μ 的具体定义、采样单位、iid/独立轨迹协议、预定 N/δ 与失败样本处理。
- B 或各 B_s 的来源及全支持有效性；不能使用有限样本最大值代替。
- Σhat 的 1/N 未中心化定义、完整来源、metric/α、数值包络和误差门。
- K/H/D 的来源与共同顺序、实际解的可达条件、保护/端点残差及存储差。
- 真实样本/forward/token/矩阵/字节/资源生命周期成本；仅 source acquisition 不能计为科学验证。

## 14. 依据、独立核对与最终范围

本稿式 (1)–(25) 的关键推导均完整给出。没有引用未读全文的外部定理，也没有为当前模型补造 γ/β、B、iid 或数值误差数据。

已完整阅读的内部固定依据：

| 文稿 | 字节 | SHA-256 | 使用范围 |
|---|---:|---|---|
| SPARSE_HEAD_EXACT_KL_AND_PROTECTED_CONSTRUCTION_V1_ZH.md | 10932 | 6ff0a3d12c2a98c2469fc3a7161b1bc0737efeb1429e6d24dbb1d5c848befa3a | fixed-body/untied-head、KL 方向、保护与端点构造语义 |
| CONTINUAL_CAPACITY_AND_AMORTIZED_COST_V1_ZH.md | 5546 | 4e86bd6b85380e68e313b63f446f648589ed4c4ddc81eb4fb71ba5b5941d1ffe | 精确保护秩、特定端点与任意端点、完整代价边界 |
| SPARSE_HEAD_KL_INDEPENDENT_PEER_V1_ZH.md | 12604 | ca84aaa06c64cdc8c9c0729d8a59e3f295db8c45702a859af51803105d8fdfd5 | 之前的完整独立审阅与 range-solve 语义 |

/root/greedy_and_frontier 另纯数学核对了式 (4) 的常数与同样本自适应解释、未中心化限制及稠密 C 的反例；未运行数值或读取真实样本。其消息不是全文外部审稿，也不代表实验通过。

新增结果是一套可审阅的条件总体保证与可实现的共同代数路径。它既不证明当前 32 个拟合前缀代表总体，也不证明给定 input/solution 可以识别未知全模型权重。式 (11) 尤其说明：样本全部硬保护时，只新增有条件的保持保证，没有新的最优方向。完整稿交 root 审阅后，任何实际实例仍需独立冻结与证据。
