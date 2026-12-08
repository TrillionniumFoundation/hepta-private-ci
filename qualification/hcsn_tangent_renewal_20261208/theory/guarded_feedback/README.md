# 有界 logit 边界反馈：正 reset gap、有限事件输入与局部网络谱

本目录是在已封存 `../regenerative/` 之外的新交付，不改旧结果。目标是修复旧控制器 `tau b_dot=b0+wJ-b` 没有全局正 reset gap 保证的问题。这里的“全局”首先指**给定累计事件输入时控制器自身的全局解**，以及**已存在的 admissible population/弱解的条件不变性**；后文另给有限粒子、指定级联规则的构造。它们都不等于已经证明原无限群体 PDE 的全局适定性。

数值例沿用统一的无量纲状态和时间单位。mobility 改变了时间参数的解释，迁移时使用 `tau_eff=tau/m(b*)`，不把新旧两个名为 `tau` 的参数直接等同。

## 1. 控制器与累计事件输入

固定有限常数 `ell<u<a<L`、`tau>0`，定义

\[
 \Delta=u-\ell,\qquad
 B(q)=\ell+\Delta\sigma(q),\qquad
 \sigma(q)=\frac1{1+e^{-q}},
\]
\[
 m(b)=\frac{(b-\ell)(u-b)}{u-\ell},\qquad
 q=\log\frac{b-\ell}{u-b}.
\]

有 `B'(q)=m(B(q))`、`0<m<=Delta/4`。增加 mobility 后的控制器是

\[
 \tau\dot b=m(b)[b_0+wJ(t)-b],\qquad w\ge0.
\tag{G1}
\]

对于非负 `J in L1_loc`，它等价于

\[
 \tau\dot q=b_0+wJ(t)-B(q).
\tag{G2}
\]

这里的 sigmoid 只是把边界参数化到允许区间，**不作为 rate-to-boundary 的额外非线性激活来制造双稳态**。括号内仍是原来的 affine rate feedback。

若只知道累计事件过程 `Lambda` 局部有限，必须采用明确声明的测度驱动控制器

\[
 q(t)=q_0+\frac1\tau\int_0^t[b_0-B(q(s))]ds
                 +\frac w\tau\Lambda(t),\qquad \Lambda(0)=0.
\tag{G3}
\]

`Lambda` 为非减右连续函数，可以有原子；它不一定能写成 `int J dt`。跳跃规则是

\[
 q(t)=q(t-)+\frac w\tau\Delta\Lambda(t),\qquad
 b(t)=B\!\left(q(t-)+\frac w\tau\Delta\Lambda(t)\right).
\tag{G4}
\]

这是 logit 坐标中规定的跳跃规则。不能把它偷换成以跳前 `m(b)` 乘以 count jump 的 Euler 跳跃；后者可跨出允许区间。边界上跳会扫过活动质量并可能触发级联；(G3) 对给定 `Lambda` 的存在性不负责自动构造与它自洽的群体弱解。

## 2. 给定事件测度时的全局唯一控制器

**定理 G1。** 对任意有限 `q0`、非减 càdlàg 且局部有限的 `Lambda`，(G3) 有唯一全局 càdlàg 解。若 `Lambda` 绝对连续，`q` 也绝对连续并满足 (G2)。对任意有限时间，`ell<B(q)<u<a`。

**证明。** 令 `alpha=w/tau`、`r=q-alpha Lambda`。则

\[
 \dot r=f(t,r)=\frac{b_0-B(r+\alpha\Lambda(t))}{\tau}.
\]

`f` 对时间可测，对 `r` 全局 Lipschitz，常数不超过 `Delta/(4 tau)`，且被常数 `max(|b0-ell|,|b0-u|)/tau` 一致控制。因此 Carathéodory 常微分方程存在唯一全局绝对连续 `r`。`q=r+alpha Lambda` 给出结论。`B` 将每个有限实数严格映到 `(ell,u)`。证毕。

这实际上也允许 `Lambda` 为任意给定局部有限变差信号，但物理 count 约束在这里保留非减性。控制器并未要求逐点有界的 firing rate。

## 3. 每个 cycle 至少 d 带来的明确有限时界

若单粒子每次发放后必须至少经过确定不应期 `d>0` 才能再次发放，则相邻事件时间满足 `t_(k+1)-t_k>=d`。对每条路径，在长度为 `T` 的时间区间内

\[
 N(T)\le1+\lfloor T/d\rfloor\le1+T/d.
\tag{G5}
\]

第一项 1 允许区间起点附近已有一个事件。该界对事件时间自适应、边界反馈、同步级联以及初始不应期年龄均成立，只要同一粒子在不应期内不能再次发放。归一化总质量为 1 时，取期望或有限粒子的归一化平均，得到

\[
 \Lambda(T)\le C_T:=1+T/d.
\tag{G6}
\]

**逻辑限制：** (G5) 只推出累计事件测度局部有限，不推出 `Lambda` 绝对连续。若既有 population/弱解还提供了 `J=dLambda/dt`，才可以推出非负 `J in L1_loc` 并使用 (G1)–(G2)。例如所有粒子同一时刻发放一次满足 (G5)，但 count 是原子测度。

对任意 `t in[0,T]`，由 (G3) 得到统一界

\[
 q_-(T)=q_0+\frac{\min(0,b_0-u)T}{\tau}
 \le q(t)\le
 q_0+\frac{\max(0,b_0-\ell)T+wC_T}{\tau}=q_+(T).
\tag{G7}
\]

因此

\[
 b(t)-\ell\ge\Delta\sigma(q_-(T))>0,
 \qquad u-b(t)\ge\Delta\sigma(-q_+(T))>0,
\]
\[
 \boxed{a-b(t)>(a-u)>0.}
\tag{G8}
\]

实际 `Lambda(T)` 已知时，可将 `C_T` 换成它。边界距 `ell,u` 的保证依赖有限 horizon，而距固定 reset `a` 的保证具有统一下界 `a-u`。这些不等式是**对任何满足假设的解**成立的条件结论；它们不证明自洽 population 解一定存在，也不排除瞬态 count 的原子。

### 多单元条件不变性

对 `tau_i dq_i=(b0_i-B_i(q_i))dt+sum_j W_ij dLambda_j`，所有 `Lambda_j` 局部有限、`W` 为有限矩阵时，同样得到全局给定输入控制器。若权重有正负，界中分别使用正负部分：

\[
 q_{i,-}=q_{i0}+\frac{\min(0,b_{0i}-u_i)T-
          \sum_j W_{ij}^{-}C_{j,T}}{\tau_i},
\quad
 q_{i,+}=q_{i0}+\frac{\max(0,b_{0i}-\ell_i)T+
          \sum_j W_{ij}^{+}C_{j,T}}{\tau_i}.
\]

这不需要假设 `J_j(t)<=1/d_j`。

若还加入直接 boundary-to-boundary 项 `sum_j B_ij b_j`，给定 count 时令 `r_i=q_i-sum_j W_ij Lambda_j/tau_i` 后得到耦合向量 Carathéodory ODE。由于每个 `B_j(q_j)` 有界且全局 Lipschitz，任何有限矩阵的这个给定输入控制器仍有唯一全局解。为避免与映射 `B(q)` 的记号混淆，下面矩阵 `B` 总以两个下标或黑体语境出现。有限时界中，将标量 `b0_i-u_i`、`b0_i-ell_i` 分别替换为

\[
 c_i^-=b_{0i}+\sum_j B_{ij}^+\ell_j-\sum_jB_{ij}^-u_j-u_i,
 \quad
 c_i^+=b_{0i}+\sum_j B_{ij}^+u_j-\sum_jB_{ij}^-\ell_j-\ell_i.
\]

正负 count 权重项保持前式。这里仍仅证明给定局部有限 count 输入的全局控制器，不证明自洽 population 解。

## 4. 稳态不变与精确局部谱迁移

在 `ell<b<u` 内，mobility 严格正，所以 (G1) 的稳态条件仍为

\[
 b_*=b_0+w\Phi(b_*).
\]

没有额外内部稳态。在端点形式上令 `m=0` 会得到冻结点，但端点不属于这里的状态空间，有限 `q0` 和局部有限 count 不会在有限时间达到它们。

稳态附近线性化时，`m'(b*)` 乘以的括号残差为零，所以

\[
 \bigl[1+(\tau/m(b_*))s-w\chi(s)\bigr]\beta=0.
\tag{G9}
\]

因此新的有效控制器时间常数是

\[
 \tau_{\mathrm{eff}}=\tau/m(b_*),
\]

而不是 `tau*m(b*)`。`chi` 仍是已封存的同一实际扩散/reset/delay population 的响应。

取明确有理 guard

\[
 \ell=-2,\quad u=4/5,\quad a=9/10,\quad L=1,
 \quad\Delta=14/5,\quad m\le7/10.
\]

原先三个根 `-1,0,1/2` 全部仍位于允许区间。它们的 mobility 分别为

\[
 m(-1)=9/14,\qquad m(0)=4/7,\qquad m(1/2)=15/56.
\]

`tau>=35` 已足以让整个允许区间的 `tau_eff>=50`。对仅这两个外根，充分阈值还可减为 `tau>=225/7`；这不是最小稳定时间常数。下面的网络例使用更保守的 `tau=50`。

已封存的 `tau_eff=50` 小增益证书可直接迁移到所有更大 `tau_eff`，因为对 `Re s>=0`，`|1+tau_eff s|` 随正 `tau_eff` 单调不减。因此无需重跑旧谱实验。中根的 `w chi(0)>1` 不因 mobility 改变，仍有正实不稳定根。

### 阈值、双稳态与 BP 的必要取舍

对单元稳态残差 `b*-b0-w Phi(b*)=0`，隐函数导数仍为
`db*/db0=1/(1-w Phi'(b*))`。本有理例两外根均为 5，fold 上分母为零。mobility 和控制器时间常数只改变动态响应，不改变稳态方程与 DC 易感度；将 `tau` 放大不能消除 fold 的稳态梯度病态。适当正则性下的有限时间 smooth 数值流可以逐步 BP，但不能由此推出跨分岔的稳态映射全局单值可微。

全域统一 contraction 与真实双稳态也不能同时要求：若整个允许区间满足 `sup_b w Phi'(b)<1`，则稳态残差严格单调，至多有一个根。本模型双稳态的中间分支恰有 `w Phi'=10/9>1`；guard 不消除这个结构。保留相变和记忆分支需要面对初态、路径和分支选择，不能用“信息连续”替代相应的梯度与稳定性分析。

## 5. 两单元耦合的局部谱充分证书

考虑

\[
 \tau_i\dot b_i=m_i(b_i)
 [b_{0i}+\sum_jW_{ij}J_j-b_i].
\]

在指定归一化稳态处，令 `j_i=chi_i(s) beta_i`。控制器给出

\[
 (1+\tau_{i,\mathrm{eff}}s)\beta_i=\sum_jW_{ij}j_j.
\]

以 flux 为特征变量时，正确的 feedback 矩阵是

\[
 \boxed{\mathcal L_J(s)
   =\operatorname{diag}\!\left[
       \frac{\chi_i(s)}{1+\tau_{i,\mathrm{eff}}s}\right]W.}
\tag{G10}
\]

以 boundary 为变量时则是

\[
 \mathcal L_b(s)=\operatorname{diag}[(1+\tau_{i,\mathrm{eff}}s)^{-1}]
                    W\operatorname{diag}[\chi_j(s)].
\]

两者由 `det(I-AB)=det(I-BA)` 给出同一特征零点；不需要假设每个 `chi_i` 非零。**不得将 flux 公式的 receiver 行因子与 boundary 公式的 source 列因子混用。**

若已有整个右半平面的界

\[
 \left|\frac{\chi_i(s)}{1+\tau_{i,\mathrm{eff}}s}\right|\le M_i,
 \quad \gamma:=\max_i M_i\sum_j|W_{ij}|<1,
\tag{G11}
\]

则诱导无穷范数小于 1，Neumann 级数保证 `I-L_J(s)` 可逆，排除该工作点的右半平面反馈特征根。每个 population 未被控制器观测的右半平面模态须同时排查；本目录沿用旧模型已明确的零漂移、归一化质量空间与 killed diffusion 条件。

### 具体非零交叉连接例

取相同的 guard、`tau_1=tau_2=50`，两个 population 的目标边界为 `(-1,1/2)`，扩散/reset/delay 参数沿用原有理见证。设

\[
 W=\begin{pmatrix}45/8&1/10\\1/10&45/8\end{pmatrix},
 \quad J_*=(4/15,8/15)^\top,
\]
\[
 b_{01}=-383/150,\qquad b_{02}=-379/150.
\]

它们精确满足 `b*=b0+WJ*`。由旧证书

\[
 (45/8)M_1<878371/10^6,\qquad
 (45/8)M_2<937242/10^6,
\]

以及行和比 `(45/8+1/10)/(45/8)=229/225`，得到

\[
 \boxed{\gamma<\frac{937242}{10^6}\frac{229}{225}
                 =0.95390408<1.}
\tag{G12}
\]

这是**选定两单元 operating point 的严格局部特征谱充分条件**，不意味着所有 `2^N` 分支组合稳定、任意大扰动收敛、全局网络适定或训练优化收敛。

### 直接传递 boundary 的 feedforward 网络

另考虑一种不同连接方式，直接把上一单元的 `b_j` 作为下游输入：

\[
 \tau_i\dot q_i=b_{0i}+\sum_jB_{ij}b_j+w_iJ_i-b_i.
\]

令矩阵 `B` 在某个拓扑排序下**严格下三角**（包括零对角），各 population 只保留自身 rate feedback，即 `W=diag(w_i)`。稳态基线取 `b0=b*-B b*-W Phi*`。线性特征矩阵为

\[
 \mathcal C(s)=\operatorname{diag}(1+\tau_{i,\mathrm{eff}}s)
                 -B-W\operatorname{diag}(\chi_i(s)).
\tag{G14}
\]

它是下三角矩阵，对角元恰为 `1+tau_eff_i s-w_i chi_i(s)`。因此在选定工作点，各个单元已有的右半平面排除证书直接排除整个有限 feedforward 网络的特征根，不需要限制严格下三角边的大小。这一结论不适用于 `B` 有非零对角或 feedback cycle 的情况。

例如 `B_21=1/10`、其余 `B_ij=0`，`W=diag(45/8,45/8)`，保持目标边界 `(-1,1/2)`，基线为 `(-5/2,-12/5)`。两单元间传递的确是连续边界 `b_1`。原单元小增益证书仍成立；此例与前面的双向 rate coupling 是两个分别验证的连接方式，未把两种条件混成任意网络定理。

有限 feedforward 边不改变特征根，但可以放大输入响应、瞬态和梯度。本例 DC 特征矩阵的逆为

\[
 \mathcal C(0)^{-1}=\begin{pmatrix}5&0\\5/2&5\end{pmatrix}.
\]

若一条链的每个局部 DC 分母均为 `1/5`、相邻 boundary 权重为 `c`，末端对首端 baseline 的导数为 `5(5c)^(n-1)`。所以“下三角谱稳定”并不保证训练梯度随深度受到统一控制。这是完整 density/age 状态的线性化结论，不把每个单元的内部状态压缩成两个标量。

## 6. 更进一步：有限粒子模型的全局路径构造

这里额外声明一种有限粒子、测度驱动的实现，与绝对连续 population PDE 区分。每个 population 有有限个粒子，活动粒子由连续 Brownian 路径在固定上端反射，在其本 population 的下边界吸收；发放后立刻转入长度 `d_i>0` 的不应期，之后从固定 `a_i>u_i` 重新进入活动态。所有网络权重非负。边界按照 (G3) 的 empirical count 驱动。

这里的 admissible 初态具体要求：各 `q_i(0)` 有限，初始活动位置严格位于 `(b_i(0),L_i]`，不应期年龄位于 `[0,d_i)`。因此与约定 `Lambda_i(0)=0` 相容。若给定初态含有边界上的粒子，必须先显式执行一次 `t=0` 级联并把其后的状态作为初态，不能同时忽略初始 count 原子。

**级联规则是模型的一部分。** 一次物理时刻，先取已到达各自边界的活动粒子集合 `S0`。给定已标记集合 `S`，计算各 population 的 count 增量 `Delta Lambda_j(S)`，更新

\[
 b_i(S)=B_i\!\left(q_i^-+
               \frac1{\tau_i}\sum_jW_{ij}\Delta\Lambda_j(S)\right).
\]

将所有满足 `y_k<=b_i(S)` 的剩余活动粒子加入 `S`，反复进行直到无新增。由于 `W>=0`，集合单调增大；有限总粒子数使它在至多总粒子数步内停止。最终得到包含 `S0` 的最小自洽集合。已标记粒子进入不应期，不能在同一时刻二次发放。不能把其他更大的自洽集合任意当作同一个解；若不声明最小级联规则，方程可能不唯一。

**定理 G2（有限粒子）。** 给定有限个连续 Brownian 驱动路径、admissible 初态、有限参数、严格 guard 和正确定不应期，并采用上述最小级联规则，有限粒子模型可按事件逐段构造为全时间路径；在该规则内路径唯一。取 Brownian 输入时构造适应于其自然过滤，给出此具体有限粒子模型的强路径解。

**证明。** 两次 count 事件之间，`q_i` 分别满足具有全局 Lipschitz 有界漂移的 ODE。活动粒子的固定上端反射由一维 Skorokhod 映射唯一给定；连续活动路径与连续下边界的首次接触定义下一次吸收时刻。另把已排定的 refractory release 时刻纳入事件队列。释放位置严格高于所有可能边界，所以释放本身不会导致立即吸收。每次吸收触发的有限级联按前述最小集合唯一处理。由于每个粒子两次发放至少间隔 `d_i`，任何有限 horizon 内发放次数不超过 `sum_i n_i(1+T/d_i)`；release 次数也有限。因此事件时刻不能在有限时间积聚，逐段构造可延拓到任意有限 `T`。guard 始终保证 reset 位置有效。证毕。

这个结果**没有**证明 `n_i->infinity` 的收敛、传播混沌、极限解唯一性或原连续密度 PDE 的全局存在。有限粒子的 empirical count 有原子，因此它也不是“所有神经状态已连续可微”的证明；级联集合改变处仍有离散分支。

**有限粒子实现中的 `b(t)` 可以跳跃；它与要求严格连续边界的 mean population 模型是不同层次的构造。有限粒子全局存在不被记作原核心连续模型的全局适定性闭合。**

有限粒子的 physical cascade 不是新的通用方法。相关先例是 Delarue–Inglis–Rubenthaler–Tanré, *Particle systems with a singular mean-field self-excitation*, arXiv:1406.1151v3，pp.11–12、Eq.(3.5)、Lemma 3.3，https://arxiv.org/pdf/1406.1151 。本模型新增 guard、固定 reset gap 和确定不应期，因而这里的非积聚证明直接使用 (G5)。该文的 mean-field 极限定理不被移植到本模型。另见同作者的小耦合全局适定性研究 https://arxiv.org/abs/1211.0299 ，其假设也不等于这里的系统。

## 7. 数值实现与可微步

`guarded_controller.py` 以 `q` 为权威状态，提供坐标变换、log gap、累计 count 的严格有限时界、精确 count jump 和单步隐式更新。对步长 `h>=0` 与给定 count 增量 `Delta Lambda>=0`，使用

\[
 q_{n+1}=q_n+\frac h\tau[b_0-B(q_{n+1})]
                   +\frac w\tau\Delta\Lambda.
\tag{G13}
\]

其残差对 `q_(n+1)` 的导数为 `1+h m/tau>=1`，因此全局唯一；有显式有限 bracket。该算法对漂移是**一阶隐式 Euler 近似**，`h=0` 时 count jump 精确，不冒充任意时间步闭式群体解。

令 `Dstep=1+h m(b_(n+1))/tau`，可微步梯度为

\[
 \frac{\partial q_{n+1}}{\partial q_n}=D_{step}^{-1},\quad
 \frac{\partial q_{n+1}}{\partial\Delta\Lambda}
     =\frac{w/\tau}{D_{step}},\quad
 \frac{\partial q_{n+1}}{\partial b_0}
     =\frac{h/\tau}{D_{step}}.
\]

这些是给定 count 增量的控制器局部导数；`Delta Lambda` 自身对边界、密度、历史的导数仍必须通过真实 population 传播，不能 stop-gradient 后宣称完成全反馈 BP。

浮点 sigmoid 会在极端 `q` 舍入到端点；实现保存有限 `q` 和两个 log gap，并明确标记端点舍入。需要严格可表示的边界时直接拒绝该算术域，不以静默 clipping 冒充数学正 gap。

`verify_guarded.py` 检查变换、原子输入、有限时界、隐式步的独立 ODE 收敛及梯度、最小级联与所有候选集合的独立枚举、有限 count/refractory 规则，以及两单元证书的精确有理算术。既不训练模型，也不重复旧的谱实验或运行 Monte Carlo。

复现时使用自己的新输出名：

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 python verify_guarded.py --output guard_recheck.json
```

## 8. 已闭合与未闭合的边界

已闭合：给定有限 count 输入的控制器全局唯一性、有限时严格端点距离、统一正 reset gap、原稳态与局部谱的准确迁移、一个非零交叉连接的两单元局部谱证书、指定最小级联规则下有限粒子的非积聚构造。

未闭合：自洽无限 population 的全局弱/强适定性、其 count 的绝对连续性、非线性全局稳定、所有多稳态组合的稳定性、有限维精确状态闭合、级联事件处的光滑 BP、训练时间或基础模型性能优势。`../regenerative/` 的旧谱证明与本目录的 guard 证明不能消除这些区分。
