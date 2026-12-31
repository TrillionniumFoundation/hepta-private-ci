# 带观测延迟的 Cell 控制：随机端点、剩余 Gramian 与最小能量

状态：解析推导完成，待独立审阅。本稿没有模型前向、求解器、采样、云任务或新资格执行，不改变既有科学实验的目标、扩散、预算或验收阈值。

本稿接续共同 Gramian 的确定性边界构造，以及 `FBSDE_TOLERANCE_AND_DIFFUSION_V1_ZH.md` 的全控制方向扩散判据。这里同时允许有限的可写方向、随时间变化的控制能力和固定观测延迟。关键对象是噪声变得可见以后仍剩余的控制 Gramian，而非仅初始时刻的总 Gramian。

## 1. 固定对象与信息合同

给定 T>0、确定性 x0,y∈R^m，以及 q 维 Brownian motion B。使用使 B 为 Brownian motion 的通常过滤 F；不准预见未来 Brownian 增量。δ∈[0,T] 为共同观测延迟，控制在时刻 t 仅能使用 F_(t−δ)_+。F0 中允许独立初始随机性，但 x0、y 和系数均确定。

固定可测矩阵 K(t)∈R^(m×d)、E(t)∈R^(m×q)、对称 M(t)∈R^(d×d)，满足

\[
0<\underline m I\preceq M(t)\preceq\overline m I,
\qquad \int_0^T(\|K(t)\|_F^2+\|E(t)\|_F^2)dt<\infty.
\]

控制类是对上述延迟过滤渐进可测、且 E∫uᵀMu dt<∞ 的过程。状态和成本为

\[
dX_t=K(t)u_tdt+E(t)dB_t,\quad X_0=x_0,
\qquad C(u)=\tfrac12\mathbb E\int_0^T u_t^\top M(t)u_tdt.
\tag{1}
\]

令 e=x0−y，H(t)=K(t)M(t)^−1K(t)ᵀ，定义剩余 Gramian

\[
W(t)=\int_t^T H(s)ds,\qquad 0\le t\le T.
\tag{2}
\]

W 对称半正定，连续且按半正定序递减，W(T)=0。允许任意秩和中途秩下降，不假设不同时间的矩阵彼此交换。伪逆和 range 均指精确实数对象。

这些假设保证终端映射 u↦∫Ku 有界：由 Cauchy–Schwarz，

\[
\mathbb E\left\|\int_0^T K u\,dt\right\|^2
\le\left(\int_0^T\|KM^{-1/2}\|_F^2dt\right)
\mathbb E\int_0^T u^\top M u\,dt.
\tag{3}
\]

因此状态有连续终点延拓。X 可以是已知线性动力学经状态转移和终端读出消去后的端点坐标；此时 K、E 必须来自那个已声明的真实模型。自然语言输入本身没有提供这些算子。

## 2. 有限终端罚：延迟控制下的精确解

对 κ>0，记

\[
P_\kappa(t)=(\kappa^{-1}I+W(t))^{-1}.
\]

考虑 Vκ,δ=inf_u{C(u)+κ E||X_T−y||²/2}。其唯一最优控制为

\[
u_t^{\kappa,\delta}=-M(t)^{-1}K(t)^\top
\left[P_\kappa(0)e+
\int_0^{(t-\delta)_+}P_\kappa(s+\delta)E(s)dB_s\right].
\tag{4}
\]

其值为

\[
\boxed{
V_{\kappa,\delta}=
\tfrac12 e^\top P_\kappa(0)e
+\tfrac12\int_0^{T-\delta}\operatorname{tr}
[E(s)^\top P_\kappa(s+\delta)E(s)]ds
+\tfrac\kappa2\int_{T-\delta}^T\|E(s)\|_F^2ds.}
\tag{5}
\]

δ=0 时末项为空。δ=T 时随机控制补偿项为空，全部噪声只进入终端罚。有限 κ 下 ||Pκ||≤κ，所以 (4) 为准入控制，不存在伪逆的局部可积性问题。

**证明。** 将 (4) 代入终端积分，交换平方可积确定核的积分，得到

\[
R_T:=X_T-y=
\kappa^{-1}P_\kappa(0)e
+\kappa^{-1}\int_0^{T-\delta}P_\kappa(s+\delta)E(s)dB_s
+\int_{T-\delta}^T E(s)dB_s.
\tag{6}
\]

这里使用 W(t)Pκ(t)=I−κ^−1Pκ(t)，不是不同时间矩阵的交换。对 G_t=F_(t−δ)_+ 取条件期望，未来 Brownian 积分消失。因此

\[
M(t)u_t^{\kappa,\delta}
+\kappa K(t)^\top\mathbb E[R_T\mid G_t]=0.
\tag{7}
\]

对任意准入扰动 v，代价的交叉项为

\[
\mathbb E\int u^{\kappa,\delta\top}Mv\,dt
+\kappa\mathbb E\left[R_T^\top\int Kvdt\right]=0.
\]

条件期望代入合法，因为 v_t 是 G_t 可测，且 (3) 保证所需可积性。故任意 u=uκ,δ+v 满足精确平方分解

\[
J_\kappa(u)=J_\kappa(u^{\kappa,\delta})
+\tfrac12\mathbb E\int v^\top Mv\,dt
+\tfrac\kappa2\mathbb E\left\|\int Kvdt\right\|^2.
\tag{8}
\]

M 一致正定给出全准入类中的唯一最优性，不仅是线性反馈类的最优性。

对 (4) 的控制能量使用 Ito 等距和 Tonelli，其确定项为 eᵀPκ(0)W(0)Pκ(0)e/2，随机项为 ∫tr(EᵀPκ(s+δ)W(s+δ)Pκ(s+δ)E)ds/2。将 (6) 的终端罚相加，并用

\[
P_\kappa W P_\kappa+\kappa^{-1}P_\kappa^2=P_\kappa,
\]

即得 (5)。末段噪声与先前两项正交，形成最后一项。证毕。

## 3. 精确硬端点的充要条件

定义允许为无穷的量

\[
I_\delta=\int_0^{T-\delta}\operatorname{tr}
\left[E(s)^\top W(s+\delta)^\dagger E(s)\right]ds.
\tag{9}
\]

存在有限能量的延迟适应控制，使 X_T=y 几乎处处，当且仅当以下四项同时成立：

1. e∈range W(0)；
2. 对几乎所有 s<T−δ，E(s) 的每一列属于 range W(s+δ)；
3. E(s)=0 对几乎所有 s∈(T−δ,T) 成立；
4. Iδ<∞。

可行时唯一的最小成本为

\[
\boxed{C^*_{\rm hard,\delta}
=\tfrac12 e^\top W(0)^\dagger e+\tfrac12 I_\delta.}
\tag{10}
\]

### 必要性

硬可行控制的终端罚对每个 κ 都为零，因此 C(u)≥Vκ,δ。对任一对称半正定 W，Pκ=(κ^−1I+W)^−1 随 κ 按半正定序递增；在 range W 上收敛到 W†，在 ker W 上等于 κI。

若第一项 range 条件失败，(5) 的确定项发散。若第三项失败，末项线性发散。若第二项失败于正测度集合，E 在相应 ker W(s+δ) 上的平方投影积分严格为正，随机项也发散。三个 range/尾条件成立后，对非负 trace 使用单调收敛，(5) 的极限就是 (10)，允许为无穷。因此有限能量硬控制必满足全部四项，并受 (10) 下界约束。

单独计算伪逆的 (9) 而遗漏第二项不正确：伪逆会把不可达方向投影成零，并掩盖其 κ 罚发散。

### 构造与取得：不额外假定伪逆局部有界

令确定性加权 Hilbert 空间 U=L²([0,T],M(t)dt)，端点算子 Lh=∫Khdt。对每个噪声时刻 s<T−δ 定义 U 值矩阵核

\[
g_s(t)=-1_{\{t\ge s+\delta\}}
M(t)^{-1}K(t)^\top W(s+\delta)^\dagger E(s).
\tag{11}
\]

在四项条件下，

\[
\|g_s\|_{U,F}^2
=\operatorname{tr}[E(s)^\top W(s+\delta)^\dagger E(s)],
\qquad Lg_s=-E(s).
\tag{12}
\]

第一式由积分区间上的 H 得到 W，再用 W†WW†=W†；第二式还使用 E 的 range 条件。伪逆是矩阵的 Borel 可测函数，故该核可测。Iδ<∞ 保证 U 值 Ito 积分有定义，设

\[
u^*(t)=-M(t)^{-1}K(t)^\top W(0)^\dagger e
+\int_0^{T-\delta} g_s(t)dB_s.
\tag{13}
\]

核的支撑条件 t≥s+δ 保证控制可取延迟适应版本；(13) 按 dt×P 几乎处处解释。不能在一般变秩情形下，未经核验就把 K(t)ᵀ 提到随机积分外并断言完整乘子过程 ∫W†E dB 存在。U 值构造只要求实际控制核的平方可积，正好对应 (9)。

准入所要求的渐进可测性还可由有限罚控制的强极限严格取得。置 Dκ(r)=Pκ(r)−W(r)†。谱分解给

\[
0\preceq D_\kappa(r)W(r)D_\kappa(r)\preceq W(r)^\dagger.
\]

在正特征值 λ 上，中间特征值为 κ^−2/[λ(κ^−1+λ)²]，趋于零；在零特征值上为零。由 (4)、(11) 的能量积分，uκ,δ 与 (13) 之差的 L²(U) 范数平方为相应确定项加 ∫tr(EᵀDκWDκE)ds。Iδ 有限，支配收敛使差趋于零。每个 uκ,δ 对延迟过滤渐进可测，而这些过程在 L² 中形成闭子空间，故 (13) 具有渐进可测代表。该论证没有把任意联合可测、适应过程直接当作渐进过程。

L 为有界算子，可与该 Ito 积分交换；此事实也可用有限阶梯核先证明，再由 (3) 和 Ito 等距作 L² 极限。因此 (12) 给

\[
Lu^*=-e-\int_0^{T-\delta}E(s)dB_s.
\]

末段 E=0，于是 X_T−y=e+Lu*+∫EdB=0 几乎处处。Ito 等距给 E||u*||²_U=eᵀW(0)†e+Iδ，成本达到必要性下界。可行集为仿射凸集，U 范数平方严格凸，得到唯一性。证毕。

当 K=0 时 W=0，这一定理要求 e=0 且 E=0，最优 u=0；不会从零 Gramian 的伪逆制造假的可达性。若不同时间可控方向减少，第二项逐噪声时刻检查其在“可见后剩余”的像空间中，不能以初始 range W(0) 替代。

## 4. 观测延迟给出不可消除的终端误差下界

任意准入控制的终端受控部分 ∫Ku 都是 F_(T−δ) 可测。此前噪声积分也在该信息内，而最后 δ 长度的 Brownian 积分与此信息独立。因此

\[
\mathbb E[(X_T-y)(X_T-y)^\top]
\succeq\int_{T-\delta}^T E(s)E(s)^\top ds,
\qquad
\mathbb E\|X_T-y\|^2\ge
\int_{T-\delta}^T\|E(s)\|_F^2ds.
\tag{14}
\]

这是原延迟信息合同下的下界，不依赖控制算法或控制计算速度。它并不把所有分布式编辑都假定成 Brownian 随机系统；确定性编辑 E=0 没有这一噪声下界。若节点可立即观察和补偿自己的局部扰动，也不能套用“所有控制都具有同一个 δ”的前提。

### 常噪声的一维精确例子

取 K=1、M=ν^−1、E=σ>0，且 0≤δ<T。则

\[
V_{\kappa,\delta}
=\frac{\kappa e^2}{2(1+\nu\kappa T)}
+\frac{\sigma^2}{2\nu}\log[1+\nu\kappa(T-\delta)]
+\frac{\kappa\sigma^2\delta}{2},
\tag{15}
\]

\[
R_{\kappa,\delta}:=\mathbb E|X_T^{\kappa,\delta}-y|^2
=\frac{e^2}{(1+\nu\kappa T)^2}
+\frac{\sigma^2(T-\delta)}{1+\nu\kappa(T-\delta)}
+\sigma^2\delta.
\tag{16}
\]

式 (16) 由 (6) 的 Ito 等距直接得到，也等于 2∂κVκ,δ。它随 κ 严格下降至 σ²δ。有限能量控制甚至不能精确取得此误差底线：若误差≤σ²δ，则对所有 κ 有 C(u)≥Vκ,δ−κσ²δ/2，而 (15) 的对数项发散。

对 σ²δ<ε<e²+σ²T，存在唯一有限 κ 使 (16)=ε，其控制达到预算最优成本 Vκ,δ−κε/2。证明与无延迟预算问题相同：任意预算可行 u 有 C(u)≥Vλ,δ−λε/2，取上述 κ 反馈后等号成立。这是期望平方误差的成本界，不是 token 或 KL 门。

### 延迟下仍可精确达到硬端点的例子

取 K=M=1、e=0，固定 0≤δ<T。令 E(s)=σ(T−δ−s) 当 0≤s<T−δ，之后为零。此时

\[
I_\delta=\sigma^2\int_0^{T-\delta}(T-\delta-s)ds
=\frac{\sigma^2(T-\delta)^2}{2},
\quad u_t^*=-\sigma B_{(t-\delta)_+}.
\tag{17}
\]

利用 ∫_0^(T−δ)B_tdt=∫_0^(T−δ)(T−δ−s)dB_s，终端控制积分与噪声精确抵消，成本为 σ²(T−δ)²/4。这个例子重新规定了噪声在截止前消失，不能被用来取消常噪声合同的下界。这里只是手算恒等式，没有数值采样。

## 5. 扩散衰减必须快于控制能力的衰减

在无观测延迟的一维情形，取

\[
K(t)=k_0((T-t)/T)^\beta,\quad
E(t)=\sigma_0((T-t)/T)^\alpha,\quad M=\nu^{-1},
\]

其中 k0≠0、σ0>0、ν>0，β>−1/2、α>−1/2，以保证系数平方可积。对 t<T，

\[
W(t)=\frac{\nu k_0^2(T-t)^{2\beta+1}}
{(2\beta+1)T^{2\beta}}.
\]

range 条件自动成立，而噪声能量积分有限当且仅当 α>β。可行时

\[
C^*_{\rm hard,0}
=\frac{e^2(2\beta+1)}{2\nu k_0^2 T}
+\frac{\sigma_0^2(2\beta+1)}{4\nu k_0^2(\alpha-\beta)}.
\tag{18}
\]

证明是将 E²/W 代入 (9)：尾积分的指数为 2(α−β)−1。β=0、k0=1 恢复先前的 α>0 判据。若控制方向也快速失效，仅有 α>0 不再足够。该条件依赖相同 T 归一化，不能把 T 的因子丢失后比较不同时间合同。

## 6. 不同 Cell 的观测延迟

现在将控制分为互不重叠的 Cell 块 u_i，K=(K1,…,Kp)，M=diag(M1,…,Mp)。每块符合第一节的可测性和一致正定条件，块 i 的信息为 F_(t−δ_i)_+，δ_i∈[0,T]。仍假定它们观察同一 Brownian 信息流的不同延迟版本；异质且不互相包含的信息源需要另外建模。

确定性初始误差使用总 Gramian

\[
W_0=\sum_i\int_0^T K_i(t)M_i(t)^{-1}K_i(t)^\top dt.
\]

噪声时刻 s 的“可见后剩余 Gramian”则为

\[
\mathcal W(s)=\sum_i\int_{s+\delta_i}^T
K_i(t)M_i(t)^{-1}K_i(t)^\top dt,
\tag{19}
\]

积分下限≥T 时该项定义为零。一般不能以 ∑W_i(s) 或 W0 替代它。定义 P0κ=(κ^−1I+W0)^−1、Pδκ(s)=(κ^−1I+𝓦(s))^−1，则有限罚的唯一最优控制是

\[
u_{i,t}^\kappa=-M_i(t)^{-1}K_i(t)^\top
\left[P_{0\kappa}e+
\int_0^{(t-\delta_i)_+}P_{\delta\kappa}(s)E(s)dB_s\right],
\tag{20}
\]

\[
V_\kappa=\tfrac12 e^\top P_{0\kappa}e
+\tfrac12\int_0^T\operatorname{tr}
[E(s)^\top P_{\delta\kappa}(s)E(s)]ds.
\tag{21}
\]

**证明。** 交换各块控制核的终端积分，其噪声补偿矩阵之和为 𝓦(s)Pδκ(s)。因此终端残差为 κ^−1P0κ e+κ^−1∫_0^T Pδκ(s)E(s)dB_s。对每块自己的延迟信息取条件期望，得到与 (7) 相同的分块驻点条件。各块 M_i 正定，(8) 的同一平方分解给唯一最优性。能量积分按块相加时出现 𝓦，和终端罚一起化简为 (21)。没有要求各块独立求解完整端点。证毕。

硬端点有有限能量解，当且仅当

\[
e\in\operatorname{range}W_0,\qquad
\operatorname{range}E(s)\subseteq\operatorname{range}\mathcal W(s)
\text{ a.e.},\qquad
\int_0^T\operatorname{tr}[E^\top\mathcal W^\dagger E]ds<\infty.
\tag{22}
\]

最小成本为 eᵀW0†e/2 加上 (22) 最后一项的一半。必要性由 (21) 单调收敛；充分性将第三节的 Hilbert 空间改成块直和，令

\[
g_{i,s}(t)=-1_{\{t\ge s+\delta_i\}}
M_i(t)^{-1}K_i(t)^\top\mathcal W(s)^\dagger E(s).
\]

其总平方范数和总端点像仍分别等于 tr(Eᵀ𝓦†E) 与 −E。相同的 U 值 Ito 构造完成证明。所有 δ_i=δ 时，s>T−δ 有 𝓦=0，(22) 精确恢复第三节的四条件。

每块的渐进可测代表也由有限罚控制的块直和 L² 强极限取得：将第三节的 W 换成 𝓦，按块相加的误差范数仍由同一个 Dκ𝓦Dκ 和 (22) 的可积量控制。

一个无延迟 Cell 只有在其剩余作用空间能够覆盖噪声方向时，才能消除共同延迟的末段障碍。它仍须满足加权能量积分；“存在一个快节点”本身不是充分条件。若成本含跨块耦合，M 不是此处的块对角形式，(19) 的独立求和也不能直接沿用。

## 7. 伴随过程与实际权重编辑接口

前一篇扩散定理是本稿的具体特例：δ=0、K=A、M=ν^−1I、E=AΣ、x0=Aθ0，给 W(t)=ν(T−t)AAᵀ。由 Aᵀ(AAᵀ)†A=A†A，(9) 精确化为 ν^−1∫||A†AΣ(s)||F²/(T−s)ds，(10) 的确定项为 ||A†(Aθ0−y)||²/(2νT)。兼容 y 时，这与原可见子空间公式逐项一致。

有限 κ、无延迟时，Y_t=κ E[X_T−y|F_t]，u_t=−M(t)^−1K(t)ᵀY_t，Y 是具有终值 κ(X_T−y) 的平方可积鞅。这是这个已知线性模型的前后向最优性系统。有延迟时应使用相应条件期望：u_i,t=−Mi^−1KiᵀE[Y_t|F_(t−δ_i)_+]；不能让每个 Cell 使用自己尚未看到的完整 Y_t。

硬端点有限能量并不自动提供平方可积的完整终端乘子。对无延迟的自然伪逆乘子表达，∫||W(s)†E(s)||F²ds<∞ 是其 Ito 积分具有平方可积终值的条件；(9) 只要求更弱的能量积分。本稿的 Hilbert 核构造刻意不额外断言该乘子存在，也不将有限罚终值先设残差为零后得出 Y_T=0。其他伴随解空间需要独立声明。

对 Hepta Neuron，明确的可执行对象因此包括：同一父参数和固定特征、各 Cell 的实际可写坐标及 K_i、物理度量 M_i、噪声或误差模型 E、每个节点实际可用的信息与延迟、端点和保护条件、数值格式与提交规则。K_i 的构造、噪声观测和 Gramian 形成均有成本；仅知道自然语言 input/output 没有提供这些信息。

该理论给出的是线性模型中的可达性、最小成本和因果条件。它不恢复非可辨识的历史全权重，不把有限罚当作硬端点，不建立多主机实际加速，也不替换既有原生 logits、stored F32、greedy、KL、持出质量和真实消费者门。HIA 可承担这些已知算术、数据契约和原子写入；其性能仍按相同问题的完整路径实测。

所有公式均由本文列出的合同推导；没有文献优先性主张，没有新增外部实证或新增运行结果。
