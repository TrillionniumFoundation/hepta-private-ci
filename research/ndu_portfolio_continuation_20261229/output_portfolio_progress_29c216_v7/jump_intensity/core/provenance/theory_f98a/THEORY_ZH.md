# HCSN reset、first-passage 与 NDU 输出组合的统一控制连接

状态：条件性理论推导 v1r1；明确有限互斥标记事件与控制无关风险系数，尚未执行相应混合控制实验。本文补上 diffusion-only 组合桥接与 HCSN reset 之间的建模接口，保留原数值算子的身份。没有把 Poisson reset、首次到达边界和任意神经网络优化视作同一件事。

## 1. 两类 reset 必须分别建模

令状态 \(s=(x,m,b,\pi)\) 包含生成状态、HCSN 记忆、剩余预算和 belief，控制 \(a\in K(s)\subseteq\Delta_4\)。所有物理概率、跳跃强度及费用先由独立物理模型确定，不能用偏好倾斜后的概率替代。

**首次到达的强制 reset。** 在开域 \(D\) 内按扩散演化，第一次到达指定边界 \(\Gamma_R\) 后立即送至 \(\mathcal R(s)\)，支付效用费用 \(C_R(s)\)。其经典值函数满足边界关系
\[
v(t,s)=v(t,\mathcal R(s))-C_R(s),\quad s\in\Gamma_R.
\]
这是内部 PDE 的非局部边界条件。若没有证明首次到达规律的近似误差，不能把它改成内部常强度 Poisson reset。

**强度驱动的随机 reset。** 使用有限标记点过程，标记集为 \(\{1,\ldots,J\}\)。其计数过程 \(N^j\) 每次跳幅为 1，且不同标记几乎必然不同时跳跃：\(\Delta N^j_t\Delta N^k_t=0\)（\(j\ne k\)）。第 \(j\) 个标记的物理可预测强度为 \(\lambda_j(s,a)\ge0\)，补偿子为 \(\int\lambda_jdt\)，完整事件映射为 \(\mathcal R_j(s)\)。这些是模型假设，不能由单独给定各边际强度推断。用未补偿的状态表示
\[
dS_t=b(S_{t-},a_t)dt+\sigma(S_{t-},a_t)dW_t
+\sum_j(\mathcal R_j(S_{t-})-S_{t-})\,dN^j_t.
\]
因而
\[
\mathcal L^a v=b^a\cdot\nabla v+
\tfrac12\operatorname{tr}(\sigma^a\sigma^{a\top}\nabla^2v)
+\sum_j\lambda_j^a\bigl[v(t,\mathcal R_j(s))-v(t,s)\bigr].
\]
这个表示中的 \(b\) 是跳跃间漂移；若实现使用补偿跳跃，则必须同步改写漂移，不能再重复加入补偿。

**共同事件必须作为完整标记保留。** 若多个 reset 通道可同时触发，把每种实际联合事件登记成一个独立标记，保存它的联合强度、实际整体状态映射和一次完整费用。联合映射由物理事件定义，不能任意用单通道映射的顺序复合或将单通道 continuation value 相加。扩大后的标记集仍须有限、互斥且具有所声明的补偿子。

边际强度不足的精确反例是 \(N^1=N^2=N\)、\(\mathcal R_1(x)=\mathcal R_2(x)=x+1\)。上面的未补偿状态和式实际每次把 \(x\) 送至 \(x+2\)；对 \(v(x)=x^2\)，真实生成元为 \(\lambda(4x+4)\)，按两个单通道值差相加却得到 \(\lambda(4x+2)\)。风险二次变差也会缺交叉项。正确的联合标记应有映射 \(\mathcal R_{12}(x)=x+2\)，并用它的完整净值创新。后文的生成元、\(\sum_j\lambda_jU_j^2\) 与逐标记换测度因子均采用这一互斥标记约定。

预算是状态的一部分。连续计算消耗写入 \(b_B=-k(s,a)\)，reset 的预算消耗写入 \(\mathcal R_{j,B}(s)\)。可执行动作还必须满足 reset 后预算与状态域约束。预算约束和效用费用有不同作用，是否同时计入由任务原始目标决定。

以下先推导有限强度随机 reset 的内部控制问题。强制边界可另外接入上述边界条件；这要求存在非爆炸的可容许 reset 过程、边界值相容和相应可积性。本文不把这些条件当作已经由现有 HCSN 代码证明。

## 2. 含跳跃费用的效用方程及符号

令每次第 \(j\) 类 reset 支付效用费用 \(c_j(s)\)，实际累计支付为
\[
dA_t=\ell(S_{t-},a_t)dt-\sum_j c_j(S_{t-})\,dN^j_t.
\]
取 \(\rho\ge0\)。风险系数 \(\beta=\beta(t,s)\ge0\) 有统一有限上界，并且不依赖当前控制 \(a\)；每个逐状态优化中把它固定为该状态的同一数值。所有比值、曲率和控制梯度均采用此约定。采用递归效用定义
\[
dY_t=-dA_t+
\left[\rho Y_{t-}+\beta\left(\sqrt{1+\lVert Z_t\rVert^2+
             \sum_j\lambda_j^a U_{j,t}^2}-1\right)\right]dt
+Z_t\,dW_t+\sum_jU_{j,t}\,d\widetilde N^j_t ,
\qquad Y_T=G(S_T).
\]
这里 \(U_j\) 是包含当次费用后的效用创新。若 \(Y_t=v(t,S_t)\)，则跳跃关系给出
\[
U_j=d_j(s):=v(t,\mathcal R_j(s))-v(t,s)-c_j(s).
\]
相应 \(Z=\sigma^{a\top}\nabla v\)。将 \(c_jdN^j\) 展开成补偿项与漂移，得到内部 HJB：
\[
0=v_t+\sup_{a\in K(s)}
\left\{
\ell-\rho v+b^a\cdot p+
\tfrac12\operatorname{tr}(\sigma^a\sigma^{a\top}H)
+\sum_j\lambda_j^a d_j
-\beta\left(\sqrt{1+\lVert\sigma^{a\top}p\rVert^2+
                    \sum_j\lambda_j^a d_j^2}-1\right)
\right\}.
\]
其中 \(p=\nabla v,H=\nabla^2v\)。reset 后值 \(v(t,\mathcal R_j(s))\) 是必须实际求值或有界近似的非局部量；当前状态的梯度和 Hessian 不能代替它。

若不向效用直接收费，只把 reset 消耗记入预算，则取 \(c_j=0\)，预算消耗仍由 reset 状态体现。费用、强度、状态版本及 critic 参数必须同时冻结，才可比较两条组合策略。

## 3. 跳跃 NDU 还需要单调性条件

对带跳跃的 BSDE，driver 对 jump integrand 的 Lipschitz 性本身不足以推出所需的比较顺序。令
\[
q=1+\lVert Z\rVert^2+\sum_j\lambda_jU_j^2,\qquad
\gamma_j=-\frac{\beta U_j}{\sqrt q}.
\]
对后续 reset 值的局部有效系数为
\[
\lambda_j(1+\gamma_j)
=\lambda_j\left(1-\frac{\beta U_j}{\sqrt q}\right).
\]
若这个系数为负，提高某个后续状态的效用反而可能降低当前评价。故“全局最大化 NDU”作为单调效用控制的解释需要明确的比较域。

一个容易登记和验证的充分条件是：所有可容许控制、候选值过程以及比较线段上的净跳跃创新满足
\[
|U_j|\le U_{\max},\qquad
\beta U_{\max}\le1-\delta,\qquad\delta>0.
\]
因为 \(q\ge1\)，于是 \(1+\gamma_j\ge\delta\)。若使用权重 \(h_J\sum_j\lambda_jU_j^2\)，对应充分条件变为 \(\beta h_JU_{\max}\le1-\delta\)。改变这个权重即改变效用算子，旧值区间不能直接沿用。

仅在当前点检验 positivity 不足以代替整个比较线段的条件。零强度事件也不能从所有控制的物理模型中删去：另外一个动作可能使它获得正强度，届时 \(d_j\) 及 \(d_j^2\) 均贡献一阶控制效应。

### 条件性验证论证

假设有限时域、通常条件下的滤过具有相对于 \(W\) 与这些互斥标记补偿鞅的表示性质、强度总和有统一上界、相关系数有界、效用方程有相应平方可积解、经典候选 \(v\) 及其导数满足所需可积性、终端值正确，并且上述单调域对所有待比较值过程有效。先在这个有限标记随机 reset 问题上给出验证；若另叠加强制边界 reset，需逐次使用边界值与费用的跳变抵消，并验证局部化极限的可积性。令 \(v\) 满足 HJB，而某可容许反馈 \(a\) 的 Hamiltonian 缺口为 \(r_t\ge0\)。Itô 公式说明 \(v(t,S_t)\) 与策略效用 \(Y^a_t\) 的差满足线性化 BSDE；Brownian 线性化系数有界，jump 系数是比较线段上 \(\gamma_j\) 的平均，仍大于 \(-1+\delta\)。

相应随机指数具有严格正的 jump 因子 \(1+\gamma_j\)。有界 Brownian 系数、有限时域、有界有限强度与有界 jump 系数保证这个换测度指数为真正的鞅。换到比较测度 \(Q^a\) 后，
\[
v(t,S_t)-Y^a_t
=E_{Q^a}\!\left[
  \int_t^T e^{-\rho(u-t)}r_u\,du
  \,\middle|\,\mathcal F_t
\right]\ge0.
\]
取得逐点最大值的可容许策略使缺口为零，因而达到候选值。若缺口统一不超过 \(\varepsilon\)，则损失不超过
\[
\varepsilon\frac{1-e^{-\rho(T-t)}}{\rho}
\]
（\(\rho=0\) 时取 \(\varepsilon(T-t)\)）。这是统一 Hamiltonian 缺口下的条件界，不能由有限测试点误差直接替代。

物理训练、观测和轨迹校准依然使用原测度 \(P\)；\(Q^a\) 只用于比较表示。这里没有把偏好测度解释成真实事件频率。

## 4. 逐状态组合问题如何改变

固定状态、时间与 critic，假设：

1. \(b^a=b_0+\sum_i a_ib_i\)，且包含预算漂移；
2. \(\sigma^a=\sigma_0+\sum_i a_i\sigma_i\)；
3. \(\ell^a=\ell_0+\ell^\top a-\tfrac12a^\top C_s a\)，其中 \(C_s=(C+C^\top)/2\)；
4. reset 映射和费用不依赖当前 \(a\)，强度为
   \(\lambda_j^a=\lambda_{0j}+\sum_i a_i\lambda_{ij}\)；
5. 所有互斥标记强度在完整 \(K\) 上非负，包含已登记的全部联合事件；
6. \(\beta\ge0\) 与当前 \(a\) 无关。若学习了依赖控制的 \(\beta(a)\)，其一、二阶导数必须另外进入梯度和曲率，不能使用下列删项后的公式。

设
\[
z_0=\sigma_0^\top p,\quad L_i=\sigma_i^\top p,\quad
R=C_s-D,\quad D_{ik}=\operatorname{tr}(\sigma_i\sigma_k^\top H),
\]
\[
r_i=\ell_i+b_i\cdot p+
 \operatorname{tr}(\sigma_i\sigma_0^\top H)
 +\sum_j\lambda_{ij}d_j,
\qquad c_0=\sum_j\lambda_{0j}d_j^2,\quad
c_i=\sum_j\lambda_{ij}d_j^2.
\]
去除与控制无关的项后，原目标为
\[
F_J(a)=r^\top a-\tfrac12a^\top Ra
-\beta\left(\sqrt{\,1+\lVert z_0+La\rVert^2+c_0+c^\top a\,}-1\right).
\]

这不是原先仅含 \(\lVert z_0+La\rVert^2\) 的风险项。把 \(\sqrt{\lambda_j(a)}d_j\) 添入风险向量，也不会使该风险向量关于 \(a\) 变成仿射。若 reset 映射本身依赖 \(a\)，非局部值 \(d_j(a)\) 也必须进入优化，当前这个形式就不再自动成立。

### 正定 \(R\) 仍不够：精确曲率反例

沿 \(\Delta_4\) 的边 \(a=(x,1-x,0,0)\)，取
\[
R=I/32,\quad \beta=1/2,\quad z_0=L=0,\quad
\lambda_1(a)=x,\quad d_1=1,\quad r_1=1,\ r_{2,3,4}=0.
\]
则
\[
F_J(x)=x-\frac{x^2+(1-x)^2}{64}
-\frac12\left(\sqrt{1+x}-1\right),\quad
F_J''(0)=-\frac1{16}+\frac18=\frac1{16}>0.
\]
此处 \(R\succ0\)，且 \(\beta|d_1|=1/2<1\) 满足严格单调性充分条件，目标仍不是凹函数。因此单调效用与组合凹性是两项不同的要求，不能互相替代。

## 5. 保留原跳跃目标的全局上界

令
\[
q(a)=1+\lVert z_0+La\rVert^2+c_0+c^\top a\ge1,\quad
g_q(a)=2L^\top(z_0+La)+c.
\]
取任意已验证的 \(R\succeq-\kappa_R I\)。例如对称 \(R\) 的有理 Gershgorin 上界给出
\[
\kappa_R=\max\!\left(0,\max_i\left[
\sum_{k\ne i}|R_{ik}|-R_{ii}\right]\right).
\]
直接微分得
\[
\nabla^2F_J
=-R-\frac{\beta L^\top L}{\sqrt q}
+\frac{\beta g_qg_q^\top}{4q^{3/2}}
\preceq
\left(\kappa_R+\frac{\beta D_q^2}{4}\right)I,
\]
其中 \(D_q^2\ge\sup_{a\in K}\lVert g_q(a)\rVert^2\)。

在 \(\Delta_4\) 上，\(g_q\) 仿射，平方范数为凸函数，故可直接登记
\[
D_q^2=\max_{i=1,\ldots,4}\lVert g_q(e_i)\rVert^2.
\]
只要 \(c_0+c_i\ge0\) 对四个顶点成立，整个 simplex 上的 jump variance 项就非负。这些是有理数关系，不需要重新求矩阵特征值。更小的已知多面体可用其完整顶点集合替代，但必须先证明顶点覆盖。

由 Taylor 积分式，对任意同一凸可行域中的 \(a,w\)，
\[
F_J(a)\le F_J(w)+\nabla F_J(w)^\top(a-w)
+\frac{\kappa}{2}\lVert a-w\rVert^2,
\quad
\kappa=\kappa_R+\frac{\beta D_q^2}{4}.
\]
因此已有非凹 simplex 的覆盖、最长边细分和上下界算法可以作一个明确的新版本，而无需更换优化目标。

## 6. 有理区间与独立保存 reader 的具体接口

在中心 \(w\) 令 \(z=z_0+Lw\)、\(u=L^\top z+c/2\)，并用整数平方关系保存
\[
s_L\le\sqrt{q(w)}\le s_U,\quad s_L\ge1,\qquad
\tau\in[\beta/s_U,\beta/s_L].
\]
那么
\[
\nabla F_J(w)=r-Rw-\tau u.
\]
对 cell 顶点 \(v\)，令 \(d=v-w\)，得到可保存的上界
\[
U_{\rm cell}=F_{J,U}(w)+
\max_v\left\{
(r-Rw)^\top d
-\min(\tau_Lu^\top d,\tau_Uu^\top d)
+\frac{\kappa}{2}\lVert d\rVert^2
\right\}.
\]
所有方向共享同一 scalar \(\tau\)，不能把其不同分量当作独立参数并冒称精确梯度。上式通过共同区间取保守上界。

所选可行点的值下界 \(B\) 与所有未剪枝 cell 的上界 \(U\) 满足
\[
F_J^\star-F_J(a_{\rm selected})\le U-B.
\]
剪枝只使用 \(U_{\rm cell}\le B\)，故不会丢掉一个严格更优的可行点。二分时必须保存两子 cell 及其覆盖关系，完整提交后才能删除父 cell；失败前缀不能被解释为完整覆盖。

在有界输入上，取
\[
Z_j^{\max}=|z_{0j}|+\max_i|L_{ji}|,\quad
G=\max_i\left(
|r_i|+\sum_k|R_{ik}|+
\beta\left[\sum_j|L_{ji}|Z_j^{\max}+|c_i|/2\right]\right).
\]
对 root 网格 \(Q\)、cell 直径 \(d_{\rm cell}\)，有
\[
U_{\rm cell}-F_{J,L}(w)
\le \beta/Q+2Gd_{\rm cell}+
\tfrac{\kappa}{2}d_{\rm cell}^2.
\]
这里系数 2 来自四维 \(\ell_1\) 与 \(\ell_2\) 范数关系。结合已证明的最长边细分直径趋零，任意超过固定 root 网格误差底限的精度都有有限细分达到；若需要任意精度，必须同时选择足够大的 \(Q\)。固定 split 数或软工作截止若在一次完整细分的边界先到，可返回带完整覆盖和有效界的 HOLD。字节、位宽、写入失败或中途硬终止仅保留实际已写前缀；缺完整 final 时不能声明完整 HOLD。有限细分达到精度的定理不保证本轮给定资源帽足够。

独立 reader 需要新增且完整核对：互斥标记和全部联合事件的完整登记、jump 强度非负、控制无关的非负 \(\beta\)、净 reset 值／费用身份、\(c_0,c\) 的形成、radicand、\(u\)、\(D_q^2\)、\(\kappa\)、同一覆盖树与实际 gap。现有两个不带 jump 字段的分配器不应静默接受这些输入。

## 7. 停止与可选 impulse 的接口

若允许立即输出，令停止收益为 \(G_{\rm stop}\)。若 reset 本身是可选 impulse，定义
\[
(\mathcal Mv)(s)=\sup_\xi\{v(\mathcal R_\xi(s))-C_\xi(s)\}.
\]
在经典验证适用且 impulse 策略非爆炸的范围，值满足
\[
\max\{v_t+\sup_a\mathcal H^a v,\,
       G_{\rm stop}-v,\,
       \mathcal Mv-v\}=0.
\]
强制首次到达 reset 则使用第 1 节的边界等式。三者的触发条件不同，测试中必须保留各自事件身份。无限次零成本 reset、预算不可行 reset 和跨边界不相容值均不在上述条件性验证内。

## 8. 可立即实现的下一组实验

1. 共同事件准入：保留 \(N^1=N^2\) 反例，拒绝仅边际强度声明；用显式联合标记还原生成元和风险项。
2. 零 jump 回归：\(c_0=c=0\) 时对齐已有四输出值区间及选择规则。
3. 单一可控 jump：复现第 4 节正定 \(R\) 仍非凹的有理曲率反例。
4. 有效 jump 权重：分别登记严格正、边界零和负有效权重，检查比较域门，保留负例而不改参数掩盖。
5. 支撑出生：当前 \(\lambda_j=0\)、另一动作使其正值，核一阶均值及二阶风险项均保留。
6. 固定 reset 费用与预算：检查即时费用、预算跳转、读出值和 restart 状态的身份。
7. 强制 first-passage：比较真实停止边界条件与另外标识的强度近似，分别报告误差；不将两者混记成同一 actual。
8. HIA：先独立核 dot、quadratic、radicand、正权重与 outward root 的数值误差，再决定是否替换参考算术。普通 f64 位一致性不能单独推出方向正确的全局界。

训练时必须对 reset 后非局部值、强度模型和物理事件频率作实测或误差控制。上述推导给出了可执行的正确接口和必要比较条件；真实多模态模型、连续状态因果贡献、一般神经 critic 的误差及所有 reset 策略的全局最优仍需独立研究与实验。
