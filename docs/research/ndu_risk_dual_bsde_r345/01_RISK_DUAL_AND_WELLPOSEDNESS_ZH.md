# 扩散 NDU 的风险对偶与有限时域固定公共策略 BSDE

状态：SOURCE_ONLY 数学增量。继承原 DIFFUSION_HJB_STOP_ZH.md 的全部目标、符号、费用位置和公共信息范围，不改原稿、有限步代码、模型、参数或任何保存结果。本文未运行 H、模型、forward/backward、求解器、参考程序、数值实验或新的资格菜单；没有写普通 Git refs。所有公式是实数数学。文献核对使用原始论文的正文和证明，本文另给所需专门命题的完整证明。

## 1. 结论、继承关系与必须补齐的前件

固定有限 T>0、归一化物理时间和偏好参数
\[
\rho>\lambda\ge0,\qquad \beta\ge0,\qquad
A(v)=\rho v+\lambda\log\cosh v.
\tag{1}
\]
原一步目标为
\[
H_h(v)=v+hA(v),\quad
F_h(Y)=E[Y]-\beta h\{\sqrt{1+\operatorname{Var}(Y)/h}-1\},
\quad Q_h^u\phi=H_h^{-1}\{F_h(Y_h^u)-hc^u\}.
\tag{2}
\]
这里的期望/方差先条件于同一公共信息；c 是单位归一化时间的完整新增成本率。定义 Brownian 风险函数
\[
f_\beta(q)=\beta\{\sqrt{1+\|q\|^2}-1\},\quad q\in\mathbb R^r.
\tag{3}
\]
本文证明三件相互区分的事：

1. 式(3)有精确风险对偶，给原 HJB 的同一噪声空间内的漂移失真解释。
2. 给定一条公共可预测策略，连续递归方程
   \[
   dV_t=\{A(V_t)+c_t+f_\beta(Q_t)\}\,dt+Q_t\cdot dW_t,\qquad V_T=\xi
   \tag{4}
   \]
   在明确 Brownian 表示性质与 L² 数据下，有唯一 S²×H² 解，并满足比较、稳定性和固定策略的时间拼接性质。
3. 终值和成本有界时，(4)等于一族换测度后的、仍然非线性的递归 BSDE 的本质下确界；一个明确的公共可预测失真过程取得等号。

Root 所提的对偶公式及 Girsanov 符号正确。需要明确的加强是：usual filtration 本身不保证 Brownian 鞅表示；L²(P) 终值本身不保证换测度后的 L²；反射 STOP、控制优化及 sup/inf 交换是另外的命题。本文不通过改变信息集、删去协方差、假定线性期望或忽略这些前件来取得结论。

原扩散稿正文完整 pin 为 32699 B / SHA256 1f2b2fd6221a91d60c27e950e12f95c92b8cd0720226332636cc35d2805ca492，所属不可变包为 163bfb93fa524fc4bd5c47bb323ec6ebf8503a30。本包只读副本和来源清单明确区分正文 pin 与 whole-bundle pin。

## 2. 风险共轭：边界、最小化子与 β=0

### 2.1 完整共轭计算

先令 β>0。对任意 ν，置 rν=||ν||。由 Cauchy 不等式，沿与 ν 同向的 q 取等，因此 Fenchel 共轭为
\[
f_\beta^*(\nu)
=\sup_{t\ge0}\{r_\nu t-\beta\sqrt{1+t^2}+\beta\}.
\tag{5}
\]
当 rν<β 时，导数为 rν−βt/√(1+t²)，唯一最大点为
\(t=r_\nu/\sqrt{\beta^2-r_\nu^2}\)，包括 rν=0 时 t=0。代入得到 β−√(β²−rν²)。当 rν=β 时，表达式等于
\(\beta-\beta/(\sqrt{1+t^2}+t)\)，随 t→∞趋于 β；该上确界在有限 t 不取得。当 rν>β 时，线性增长项使上确界为正无穷。故完整闭凸共轭是
\[
\boxed{\displaystyle
k_\beta(\nu)=
\begin{cases}
\beta-\sqrt{\beta^2-\|\nu\|^2},&\|\nu\|\le\beta,\\
+\infty,&\|\nu\|>\beta.
\end{cases}}
\tag{6}
\]
闭球边界不是删除项；0≤kβ≤β 在整闭球成立。共轭在边界取有限值，不表示式(5)在边界存在有限的最大 q。

fβ 是偶函数，且
\[
D f_\beta(q)=\frac{\beta q}{\sqrt{1+\|q\|^2}},\quad
D^2f_\beta(q)=\frac{\beta I}{\sqrt{1+\|q\|^2}}
-\frac{\beta qq^\top}{(1+\|q\|^2)^{3/2}}.
\tag{7}
\]
其径向特征值为 β/(1+||q||²)^(3/2)，正交特征值为 β/√(1+||q||²)。因此 fβ 严格凸、非负，且
\[
|f_\beta(q)-f_\beta(q')|\le\beta\|q-q'\|,\qquad
0\le f_\beta(q)\le\beta\|q\|.
\tag{8}
\]
Fenchel 不等式应用于 −q 给出
\[
\boxed{\displaystyle
-f_\beta(q)=\min_{\|\nu\|\le\beta}\{\nu\cdot q+k_\beta(\nu)\},
\quad
\nu^*(q)=-\frac{\beta q}{\sqrt{1+\|q\|^2}}.}
\tag{9}
\]
这是最小值而不仅是 inf；每个有限 q 的最小化子都在开球内。直接核对：
\(\sqrt{\beta^2-\|\nu^*\|^2}=\beta/\sqrt{1+\|q\|^2}\)，故
\(\nu^*\cdot q+k_\beta(\nu^*)=-f_\beta(q)\)。严格凸性或等号条件给唯一性。

### 2.2 β=0

β=0 时 f0恒为0，不能把需要除以 β 的推导直接代入。其共轭为 k0(0)=0、ν≠0 时 k0(ν)=+∞，允许失真集合只有 {0}。式(9)解释为唯一 ν*=0，后文 Pν=P、所有风险和罚项为零。并不产生除零分支。

## 3. HJB 的精确对偶与完整协方差

继续使用原稿的公共状态扩散
\[
dZ_t=b(t,Z_t,u_t)\,dt+\sigma(t,Z_t,u_t)\,dW_t,\quad
a=\sigma\sigma^\top,\quad
\mathcal L^u\phi=b^u\cdot D\phi+\tfrac12 a^u:D^2\phi .
\tag{10}
\]
在一个光滑点令 q=σᵀDV。逐动作应用(9)，原继续 Hamiltonian 完全等价于
\[
\boxed{\displaystyle
\sup_u\inf_{\|\nu\|\le\beta}
\left[(b^u+\sigma^u\nu)\cdot DV
+\tfrac12a^u:D^2V-c^u-A(V)+k_\beta(\nu)\right].}
\tag{11}
\]
因而原候选 STOP 方程仍是
\[
\max\{G-V,\;V_t+\text{式(11)}\}=0,\qquad V(T,\cdot)=G_T.
\tag{12}
\]
这首先是 Hamiltonian 的代数恒等式。将其解释为控制游戏值、证明动态规划、验证 PDE 解或构造全局鞍点，均没有由该恒等式自动完成。

ν 是原 r 维共同 Brownian 空间中的一个向量，球约束是 ||ν||≤β。其状态漂移失真是 σν，通常不是逐模态独立的盒约束。相同的 σ 同时出现在漂移失真、a=σσᵀ 和 q=σᵀDV 中；即使 a 奇异也不能任意增加不存在的失真方向。分块写出
\[
\|\sigma^\top DV\|^2
=\sum_{m,n}(D_mV)^\top a_{mn}D_nV,\quad
a:D^2V=\sum_{m,n}a_{mn}:D^2_{mn}V .
\tag{13}
\]
因此 mean generator 和 risk 两处的跨模态项都保留。一个共同 Brownian 驱动完全抵消的方向，不会因为重新写成对偶就变成多个独立风险源。

### 3.1 不得交换 sup 与 inf：本风险下的严格例子

取两个动作 u∈{−1,+1}、标量 σu=u，并在一个点取 DV=1、D²V=0。其余共同项在比较中消去。于是
\[
\sup_{u=\pm1}\inf_{|\nu|\le\beta}\{u\nu+k_\beta(\nu)\}
=-\beta(\sqrt2-1)<0,
\]
\[
\inf_{|\nu|\le\beta}\sup_{u=\pm1}\{u\nu+k_\beta(\nu)\}
=\inf_{|\nu|\le\beta}\{|\nu|+k_\beta(\nu)\}=0.
\tag{14}
\]
β>0 时严格不等；两动作甚至有同一个 a=1。DV=1 的点可来自有界光滑函数，例如 sin z−1 在 z=0。故只有在另有 Isaacs/凸紧性及可实现策略条件时才可交换顺序；“对偶球很简单”不是理由。

## 4. 概率空间、策略和解的精确定义

以下是本文足够且可逐项检查的前件。

**B1 公共过滤。** 固定完备概率空间，公共过滤 (G_t) 满足 usual conditions，W 是其中的 r 维 Brownian motion。另明确要求：每个平方可积 G_t-鞅有相对 W 的表示
\(M_t=M_0+\int_0^t Q_s\cdot dW_s\)。
例如 W 的自然增广过滤满足这一要求。若有非平凡 G0，也必须满足所声明的表示性质；V0 可以是 G0-可测随机变量，不擅自换成无条件数。

**B2 固定公共策略。** u 是一条事先选定的 G_t-可预测合法策略，满足原预算、clock、生成状态和公开信息限制。它可以依赖已观察历史；本节没有在 Picard 迭代中重新优化或训练 u。给定 u 后，c_t 是可预测过程。要由(10)产生 c 和 ξ，还需沿原稿验证 SDE 的存在、状态/费用可测性和真实 terminal 语义；BSDE 证明自身只使用所得 c、ξ。

**B3 数据。** \(\xi\in L^2(G_T,P)\)，\(E\int_0^T|c_t|^2dt<\infty\)。Root 所给的有界系数和成本是充分的上游条件；本节可允许仅 H² 的 c。隐变量或未公开 outcome 不能直接提升为公共可预测控制输入。ξ 必须属于所声明的终端信息；若不属于，须先明确正确的终端信息/评估模型，本稿不代为填入一个隐藏量或随意条件均值。

**B4 固定参数和单位。** 参数为(1)，h/物理时间、成本 c 与原稿一致。A′=ρ+λtanh v，所以 A 全局 Lipschitz 常数可取 Ly=ρ+λ；由(8)，风险常数为 Lq=β。这些是整个实数域的界，不依赖未来根是否落在机器叶的 [−B,0] 接口中。

记
\[
\mathcal S^2(P)=\{V:\text{连续适应},\ E\sup_{t\le T}|V_t|^2<\infty\},
\quad
\mathcal H^2(P)=\{Q:\text{可预测},\ E\int_0^T\|Q_t\|^2dt<\infty\}.
\tag{15}
\]
V 按不可区分性、Q 按 dt⊗P 几乎处处相等识别。标准 backward driver 是
\[
g(t,v,q)=-A(v)-c_t-f_\beta(q),\qquad
V_t=\xi+\int_t^T g(s,V_s,Q_s)\,ds-\int_t^T Q_s\cdot dW_s.
\tag{16}
\]
g(t,0,0)=−c_t 属 H²，且
\[
|g(t,v,q)-g(t,v',q')|\le L_y|v-v'|+L_q\|q-q'\|.
\tag{17}
\]
这正是已核对的 Lipschitz BSDE 前件 [PP90, EKPQ97]；下节给本问题所需的完整构造，而不是只引用网页摘要。

## 5. 有限 T 的存在唯一性：完整加权 Picard 证明

### 5.1 冻结 driver 的映射

在可预测过程对的 Hilbert 空间 H²(P;R)×H²(P;R^r) 上使用等价范数；本节及 §6 的标量 a 是权重指数，不是 §3 的扩散矩阵 a=σσᵀ：
\[
\|(y,q)\|_a^2=E\int_0^T e^{at}(|y_t|^2+\|q_t\|^2)\,dt,\qquad a>0.
\tag{18}
\]
T 有限使该范数与通常 H² 范数等价，空间完备。给定任意输入 (y,q)，置 h_t=g(t,y_t,q_t)。由(17)和 B3，h∈H²。令
\[
M_t=E\left[\xi+\int_0^T h_sds\mid G_t\right].
\]
Doob 不等式、Cauchy 不等式及 B1 给唯一 Q∈H²，且 M 有连续版本满足 \(M=M_0+\int QdW\)。定义
\[
V_t=M_t-\int_0^t h_sds .
\tag{19}
\]
则 V∈S²、(V,Q) 解冻结 h 的 BSDE，VT=ξ。把此映射记为 Φ(y,q)=(V,Q)。

### 5.2 收缩估计及随机积分的合法性

对两个输入及其输出，用 δ 表示差。两输出终值相同，故加权 Itô 公式给
\[
E|\delta V_0|^2+
E\int_0^T e^{at}\{a|\delta V_t|^2+\|\delta Q_t\|^2\}dt
=2E\int_0^T e^{at}\delta V_t\,\delta h_tdt .
\tag{20}
\]
此处的乘积随机积分不是未经证明就叫 L² 鞅。由
\[
E\left(\int_0^T e^{2at}|\delta V_t|^2\|\delta Q_t\|^2dt\right)^{1/2}
\le e^{aT}(E\sup|\delta V|^2)^{1/2}
          (E\int\|\delta Q\|^2)^{1/2}<\infty ,
\]
BDG 与定位给其可积最大值，因此它是真正一致可积鞅，期望为零；这已足够支持(20)。

用 \(2xy\le(a/2)x^2+(2/a)y^2\)，并取 a≥2，
\[
\|\delta\Phi\|_a^2
\le\frac2a E\int_0^T e^{at}|\delta h_t|^2dt
\le\frac{4\max(L_y^2,L_q^2)}a\|(\delta y,\delta q)\|_a^2.
\tag{21}
\]
选定 \(a=2+8(L_y^2+L_q^2)\)，右侧系数严格小于 1/2（两个常数皆零时为零）。于是 Φ 在完整有限区间上是收缩，不需要把 T 假定很小。

Banach 定理给唯一 Hilbert 空间不动点。取该不动点由(19)生成的连续版本：输入与输出按 dt⊗P 相等，driver 也按 dt⊗P 相等，因此此连续版本和 Q 解(16)，且 V∈S²。任何 S²×H² 解都是同一 Φ 的不动点，所以唯一；其 Q 相等，BSDE 再给 V 不可区分。Picard 的收敛是存在性证明，不是本任务执行过的数值迭代。

因此，B1–B4 下，(4)确实定义了有限 horizon 的固定公共策略递归价值。ρ>λ 的严格单调结构对后续控制很有用，但本存在证明实际只需要全局 Lipschitz 常数有限。

## 6. 比较、稳定性与有界数据

### 6.1 标量比较：成本方向不能翻转

设两个标量标准 driver g1、g2 有同类 Lipschitz 前件，终值 ξ1≤ξ2，并且
\(g_1(t,V_t^2,Q_t^2)\le g_2(t,V_t^2,Q_t^2)\)
按 dt⊗P 成立；要求全部 (v,q) 上 g1≤g2 是一个充分条件。则
\[
V_t^1\le V_t^2\quad\text{对全部 }t\in[0,T]\text{，不可区分地成立}.
\tag{22}
\]
证明：令 δV=V1−V2、δQ=Q1−Q2，应用广义 Itô 公式于 e^{at}(δV+)²。函数 (x+)² 一阶连续、二阶导数为 2·1{x>0} 几乎处处；可由光滑逼近推出，不存在未计入的零点局部时项。在 δV>0 上，
\[
2\delta V^+\delta g
\le (2L_y+2L_q^2)(\delta V^+)^2
+\tfrac12\,1_{\{\delta V>0\}}\|\delta Q\|^2 .
\]
取 a>2Ly+2Lq²、利用 (δξ+)²=0，并按 §5 定位随机积分取期望，得到非负左侧不大于零。故每个时点 δV+=0；在有理时点取共同零测集，再由连续性推广到全部时点，得(22)。

对(4)，相同 ξ、A、β 下，若 c1≥c2，则 g1≤g2，故 V1≤V2。更高的真实新增成本降低价值。该比较是标量结论，不能直接推广成一般耦合向量 BSDE 的分量比较。

### 6.2 数据扰动的显式 S²×H² 稳定界

设 g1 的常数为 Ly、Lq，两个解皆存在，定义
\[
e_t=g_1(t,V_t^2,Q_t^2)-g_2(t,V_t^2,Q_t^2)\in\mathcal H^2(P),
\quad a=2L_y+2L_q^2+2,
\]
\[
R=E[e^{aT}|\delta\xi|^2]+E\int_0^T e^{at}|e_t|^2dt .
\tag{23}
\]
因为
\[
2\delta V\,\delta g
\le(2L_y+2L_q^2+1)|\delta V|^2
+\tfrac12\|\delta Q\|^2+|e|^2,
\]
加权 Itô 公式给任意确定 t：
\[
E[e^{at}|\delta V_t|^2]
+E\int_t^T e^{as}\{|\delta V_s|^2+\tfrac12\|\delta Q_s\|^2\}ds
\le R .
\tag{24}
\]
为明确得到 supremum 范数，置
\(\delta M_t=E[\delta\xi+\int_0^T\delta g_sds\mid G_t]\)。
由 δV=δM−∫δg、Doob 与 Cauchy，
\[
E\sup_{t\le T}|\delta V_t|^2
\le16E|\delta\xi|^2+18T E\int_0^T|\delta g_t|^2dt .
\]
又由(24)及
\(|\delta g|^2\le3L_y^2|\delta V|^2+3L_q^2\|\delta Q\|^2+3|e|^2\)，得到一个不求最优的完整常数：
\[
\boxed{\displaystyle
E\sup|\delta V|^2+E\int_0^T\|\delta Q\|^2dt
\le[18+54T(L_y^2+2L_q^2+1)]e^{aT}
\left(E|\delta\xi|^2+E\int_0^T|e_t|^2dt\right).}
\tag{25}
\]
这是同一概率空间、同一信息结构下的 driver/terminal 稳定界。若仅改变 c，e=−(c1−c2)。若同时改变固定偏好参数，则由 |logcosh v|≤|v| 和(8)，
\[
|e_t|\le(|\delta\rho|+|\delta\lambda|)|V_t^2|
+|\delta\beta|\|Q_t^2\|+|\delta c_t|.
\tag{26}
\]
若还改变真实 law、过滤、合法动作或 assessor，必须先给出相同对象上的正确耦合/误差输入；不能用(25)直接把 encoder 重建误差或一次浮点 residual 改称真实目标误差。

### 6.3 有界数据先给有界 V

为鲁棒表示另加强
\[
|\xi|\le K_\xi,\qquad |c_t|\le C
\quad\text{以确定常数控制}.
\tag{27}
\]
令
\[
m_t(C)=K_\xi e^{L_y(T-t)}
+C\int_t^T e^{L_y(s-t)}ds,\qquad M=m_0(C).
\tag{28}
\]
上、下 driver 分别取
\(g_+(v,q)=L_y|v|+L_q\|q\|+C\)、
\(g_-(v,q)=-L_y|v|-L_q\|q\|-C\)。
它们夹住 g，且相应终值 ±Kξ 的解是 (±m(C),0)：m′=−Ly m−C，mT=Kξ。由(22)，
\[
|V_t|\le m_t(C)\le M.
\tag{29}
\]
本证明没有预先用换测度下的 Q 可积性。

若 ξ≤0、c≥0，还可与相同 A、β、零成本零终值的零解比较，得 V≤0。但一个未选择 STOP 的坏策略可以给 V<−B；B 是机器根的有限接口界时，不可据此数学存在定理扩大或静默裁剪接口。后文的固定 ν 辅助价值甚至可能为正，因为其有效成本为 c−kβ(ν)。

