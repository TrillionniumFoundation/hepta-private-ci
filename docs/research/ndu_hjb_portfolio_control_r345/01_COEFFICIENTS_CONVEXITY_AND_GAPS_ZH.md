# 冻结 HJB jet 到多输出资源组合：完整协方差、凸控制问题与误差界

状态：SOURCE_ONLY。本文没有运行 H、模型、求解器、参考程序、有限差分或新的原生数值入口；没有修改已冻结模型、控制点、历史负实验或普通 Git 引用。下列是实数数学及后继接口设计，不能替代任何浮点或机器资格。

## 0. 对象与继承范围

本文继承《DIFFUSION_HJB_STOP_ZH.md》的局部扩散一致性模型，以及《RISK_DUAL_BSDE_ZH.md》的有限时域固定策略定义。后两件原文及其不可变包身份随本包保留。它们不证明当前预测模型已经等于真实环境，也不把有限步隐式递推当作精确连续半群。

只在一个已指定的公共时空状态固定

\[
v=V(t,z),\qquad p=D_zV(t,z),\qquad H=D_z^2V(t,z)=H^\top.
\tag{1}
\]

这里的 `jet` 指这三个量。冻结它们后求一个控制向量，不同时更新价值函数、不重新选择经验 law、不求新的生成器最优点。本文得到的局部控制最优不等于全局反馈策略最优；第 8 节另外列出把局部误差积累为有限时域误差所需的验证前件。

为免和资源矩阵混淆，反应项记作

\[
\mathcal A(v)=\rho v+\lambda\log\cosh v,
\quad \rho>\lambda\ge0,\quad \beta\ge0.
\tag{2}
\]

风险项仍是 \(f_\beta(q)=\beta(\sqrt{1+\|q\|^2}-1)\)。旧两期控制问题的 \(\mu=97/1225125\) 不属于本问题；本文所有曲率下界均从本次 Hamiltonian 推出。

## 1. 物理输入、维数和单位

设状态维数为 \(n\)，同一个 Brownian 噪声的维数为 \(r\)，控制数为 \(m\)，资源约束数为 \(k\)。固定输入为

\[
\begin{aligned}
b(u)&=b_0+Bu, &b_0\in\mathbb R^n,\ B\in\mathbb R^{n\times m},\\
\sigma(u)&=\sigma_0+\sum_{i=1}^m u_iS_i,
&\sigma_0,S_i\in\mathbb R^{n\times r},\\
c(u)&=c_0+d_c^\top u+\tfrac12u^\top Ku,
&K=K^\top,\\
Q&=\{u\in\mathbb R^m:u\ge0,\ \mathsf A u\le b_{\rm resource}\}.
\end{aligned}
\tag{3}
\]

要求 \(Q\) **非空、紧、凸**。紧性不是由 `u>=0` 自动得到；须由真实资源菜单给出，并保存其有界性依据。以下推导允许资源冗余、边界解及低维可行面。若原输入 \(K\) 不是对称的，实数二次式仅使用其对称部分；实际接口必须明确报告该语义或拒绝，不能静默改原矩阵。\(H\) 亦须绑定真实对称 Hessian，不能以未说明的数值对称化代替误差界。

\(c\) 是固定物理时钟下的瞬时成本率，短步费用为 \(h c+o(h)\)。固定一次调用的 setup fee、已发生支出和终端扣费不能未经建模就当作成本率。若合同要求 \(c\ge0\)，还须在 \(Q\) 上证明它；仅 \(K\succ0\) 不保证有负线性项时成本非负。状态须包括剩余预算、真实时钟、生成状态或合法公共 belief；资源耗用应进入相应状态的漂移及约束。对控制率的约束不能和一次性资源增量混用。

\(\rho,\lambda,\beta\) 以及平方根内的固定单位尺度均来自原偏好/时钟 profile。本文沿用原归一化单位写常数 1；改变物理时间单位时须同时变换模型与 profile，不能让 actor 免费修改该常数或报告的 clock。\(\sigma_0,S_i\) 使用同一噪声坐标系，包含跨模态相关性。公共 law、成本、时钟或真实动作发生改变时，这是另一个物理控制问题，不是当前 jet 的数值近似。

## 2. 完整展开：一个二次项加一个范数项

冻结点的 Hamiltonian 为

\[
\mathcal H(u)=b(u)^\top p+\tfrac12\operatorname{tr}(\sigma(u)\sigma(u)^\top H)
-c(u)-\mathcal A(v)-\beta\big(\sqrt{1+\|\sigma(u)^\top p\|^2}-1\big).
\tag{4}
\]

取 Frobenius 内积 \(\langle X,Y\rangle_F=\operatorname{tr}(X^\top Y)\)。定义

\[
\begin{aligned}
M_{ij}&=\operatorname{tr}(S_i^\top H S_j),
&h_i&=\operatorname{tr}(S_i^\top H\sigma_0),\\
R&=K-M,
&\ell&=B^\top p-d_c+h,\\
a&=\sigma_0^\top p,
&G&=[S_1^\top p\ \cdots\ S_m^\top p],\\
\kappa_0&=b_0^\top p+\tfrac12\operatorname{tr}(\sigma_0^\top H\sigma_0)
-c_0-\mathcal A(v).
\end{aligned}
\tag{5}
\]

\(M\) 对称，因为 \(H\) 对称。完整扩散项恰为

\[
\tfrac12\operatorname{tr}(\sigma(u)^\top H\sigma(u))
=\tfrac12\operatorname{tr}(\sigma_0^\top H\sigma_0)+h^\top u+\tfrac12u^\top Mu.
\tag{6}
\]

两个线性交叉项各带 \(1/2\)，合并才是 \(h^\top u\)。噪声投影为 \(\sigma(u)^\top p=a+Gu\)。令

\[
x(u)=a+Gu,\quad s(u)=\sqrt{1+\|x(u)\|^2},\quad
F(u)=\tfrac12u^\top Ru-\ell^\top u+\beta(s(u)-1).
\tag{7}
\]

于是

\[
\max_{u\in Q}\mathcal H(u)=\kappa_0-\min_{u\in Q}F(u).
\tag{8}
\]

这是等式，没有忽略完整协方差：
\(\operatorname{tr}(\sigma\sigma^\top H)=\sum_{j,l}H_{jl}\,\sigma_{j,:}\cdot\sigma_{l,:}\)，
\(\|\sigma^\top p\|^2=\sum_{j,l}p_jp_l\,\sigma_{j,:}\cdot\sigma_{l,:}\)。一般不能删除 \(j\ne l\) 项，不能改成逐模态风险之和。共同、固定的正交噪声基变换 \(\sigma_0\mapsto\sigma_0O,S_i\mapsto S_iO\) 保持这些实数式；逐动作任意换基后仍宣称同一个 affine \(\sigma\) 模型则不成立。

## 3. 凸性、唯一解和新的曲率系数

直接求导得

\[
\nabla F(u)=Ru-\ell+\beta G^\top\frac{x}{s},\qquad
\nabla^2F(u)=R+\beta G^\top T(x)G,
\tag{9}
\]

其中

\[
T(x)=s^{-1}I-s^{-3}xx^\top,\qquad
s^{-3}I\preceq T(x)\preceq s^{-1}I\preceq I.
\tag{10}
\]

证明：沿 \(x\) 方向的特征值为 \((s^2-\|x\|^2)/s^3=1/s^3\)，与 \(x\) 正交的方向为 \(1/s\)；\(x=0\) 时均为 1。因此范数风险项凸且处处光滑。

### 3.1 容易检查的充分条件

若 \(H\preceq0\)，则对任意 \(w\in\mathbb R^m\)，

\[
w^\top Mw=\operatorname{tr}\!\left[
\left(\sum_iw_iS_i\right)^\top H\left(\sum_iw_iS_i\right)\right]\le0.
\tag{11}
\]

所以 \(K\succeq0\) 给 \(R\succeq0\) 及凸 \(F\)；\(K\succ0\) 给 \(R\succ0\)。更一般地，无需假定 \(H\preceq0\)，只要直接证明完整代数矩阵 \(R=K-M\succ0\) 即可。

本文用新的符号 \(m_H>0\) 表示 **Hessian 下界**：

\[
w^\top\nabla^2F(u)w\ge m_H\|w\|^2
\quad(u\in Q,\ w\in\mathcal L),\qquad
\mathcal L=\operatorname{span}(Q-Q).
\tag{12}
\]

相应 Taylor 二次余项是 \(m_H\|w\|^2/2\)。这避免和旧文用 \(2\mu\) 作为 Hessian 下界的约定混淆。若 \(R\succeq m_HI\)，式 (12) 立即成立。只需在可行差分空间 \(\mathcal L\) 上成立；\(Q\) 是单点时唯一解平凡，不需要虚构正曲率。

连续函数在非空紧集上取到最小值；凸性给最优集合凸，式 (12) 给唯一解。严格凹的 Hamiltonian 仍可能在资源边界取最优，不意味着内点。

### 3.2 风险曲率可帮助，但不能偷换锥规划前提

取一个已证明的 \(X_{\max}\ge\sup_{u\in Q}\|a+Gu\|\)，有

\[
\nabla^2F(u)\succeq R+
\frac{\beta}{(1+X_{\max}^2)^{3/2}}G^\top G.
\tag{13}
\]

若 \(R\succeq0,\beta>0\)，且
\(\ker R\cap\ker G\cap\mathcal L=\{0\}\)，右端在非零可行方向上正定，由有限维紧性得到一个统一正 \(m_H\)。若 \(R\) 本身不定，式 (13) 仍可作为凸性/强凸性的充分条件；不过这不再自动允许第 5 节用 \(L^\top L=R\) 的简单 SOCP 表达。不能把“总 Hessian 在 Q 上正定”错换成“不定 R 已有实数平方根因子”。

若 \(R\succeq0\)，梯度 Lipschitz 上界可取

\[
L_H=\|R\|_{\rm op}+\beta\|G\|_{\rm op}^2.
\tag{14}
\]

一般对称 \(R\) 时该式也给梯度范数的上界，但凸性仍须另证。所有实际误差界都要用真实 \(m_H\) 的正下界和 \(L_H\) 的上界，不能拿浮点特征值点估计直接当严格界。

### 3.3 β=0、非严格凸和非光滑最优映射

\(\beta=0\) 时风险项为零，不需要计算风险范数，问题退为带线性约束的二次规划；\(R\succeq0\) 时为凸 QP。\(R\succ0\) 在 \(\mathcal L\) 上足以给唯一解。\(R=0,G=0,\ell=0\) 时每个可行点都最优；缺少正曲率不允许报告唯一策略或距离界。另一方面，线性目标也可能在一个顶点唯一最优，所以没有 \(m_H\) 不等于必定多解。

即使每点的控制解唯一，active set 切换处也不保证控制关于 jet 的经典导数存在。后文可在统一强凸及固定 Q 下证明 Lipschitz 稳定性；要再对最优控制本身求 VJP，仍需适当的活跃约束正则性，不能把 KKT 等式形式当作处处可逆的隐函数。

## 4. KKT 与边界：先保可行性，再看残差

凸分支的最优点 \(u_*\) 等价于变分不等式

\[
\nabla F(u_*)^\top(w-u_*)\ge0\qquad(\forall w\in Q).
\tag{15}
\]

对多面体 Q，其法锥由活跃线性约束法向生成，因此存在资源乘子 \(\lambda_Q\ge0\) 和非负控制乘子 \(\eta_Q\ge0\)，使

\[
\begin{cases}
u_*\ge0,\quad\mathsf A u_*\le b_{\rm resource},\\
Ru_*-\ell+\beta G^\top x(u_*)/s(u_*)+\mathsf A^\top\lambda_Q-\eta_Q=0,\\
\lambda_{Q,j}(\mathsf A u_*-b_{\rm resource})_j=0,\quad
\eta_{Q,i}u_{*,i}=0.
\end{cases}
\tag{16}
\]

必要性可以直接用 (15) 与多面体法锥/Farkas 分离证明；充分性是将驻点式与互补松弛代入 Q 上凸函数的一阶下界。这里不要求所有资源都有严格 slack、也不要求所有 \(u_i>0\)。其中 \(R\succeq0\) 的分支目标在全空间凸、有限且光滑，约束全 affine，也符合 refined Slater 的可行性版本；仅在 Q 上凸的较广分支采用前述变分不等式证明，不借用全空间凸性。冗余约束可以使乘子不唯一；不能把任意某个乘子标签当作物理边际价格的唯一导数。[R1]

若只有非凸问题，式 (16) 不再充分。例如 \(Q=[0,1],F(u)=-u^2/2\)，\(u=0,\lambda_Q=\eta_Q=0\) 满足这些等式，但并非最小点。本文不会用 KKT 残差掩盖缺失的凸性证明。

## 5. 精确锥规划、QP 退化与可复核对偶

### 5.1 R 半正定分支的 SOCP

若 \(R\succeq0\)，取一个实数因子 \(L^\top L=R\)（可为秩亏因子）。旋转二阶锥采用约定

\[
\mathcal Q_{\rm rot}=\{(x,y,z):x\ge0,y\ge0,\ 2xy\ge\|z\|^2\}.
\tag{17}
\]

则 (8) 中的最小化与下式在最优值和最优 u 上等价：

\[
\begin{array}{ll}
\text{minimize}_{u,w,t}&w-\ell^\top u+\beta t-\beta\\
\text{subject to}&u\ge0,\quad\mathsf A u\le b_{\rm resource},\\
&(w,1,Lu)\in\mathcal Q_{\rm rot},\\
&\|(1,a+Gu)\|_2\le t.
\end{array}
\tag{18}
\]

第一锥正好是 \(w\ge u^\top Ru/2\)。其目标系数为正，所以最优时取等。\(\beta>0\) 时第二锥也取等；\(\beta=0\) 可完全删除 t 及第二锥，直接求凸 QP。常数 \(-\beta\) 及 \(\kappa_0\) 不能在报告完整 Hamiltonian 值时丢掉。

这是 **SOCP**。直接写
\(1+\|a+Gu\|^2-t^2\le0,t\ge0\)
虽然描述同一个锥的正支，但二次式在 t 方向 Hessian 为负，不是标准“每个二次约束函数凸”的 QCQP。一般 \(\beta>0\) 不能仅凭平方宣称标准凸 QCQP；\(\beta=0\)、或风险是与 u 无关的常数等特殊退化才直接是凸 QP。SOCP 与凸 QCQP 的这个包含关系在 [R1] §4.4.2 中有明确区分。

调用标准库 Cholesky 或现有 QP，并不自动取得机器可用的精确 L。若部署用近似因子 \(\widehat L\)，必须保留 \(\|R-\widehat L^\top\widehat L\|\) 的包围并纳入第 7 节，而不是把近似因子当完全等价变换。

### 5.2 一个显式、可独立检查的对偶下界

令 \(y=(y_0,y_v)\in\mathbb R^{1+r}\)，\(\|y\|\le\beta\)。Cauchy–Schwarz 给
\(\beta\|(1,x)\|\ge y_0+y_v^\top x\)。对任意 \(\lambda_Q,\eta_Q\ge0\)，置

\[
d_*=-\ell+G^\top y_v+\mathsf A^\top\lambda_Q-\eta_Q.
\tag{19}
\]

若 \(R\succ0\)，下式是 \(\min_QF\) 的下界：

\[
D(y,\lambda_Q,\eta_Q)=y_0+a^\top y_v-\beta
-b_{\rm resource}^\top\lambda_Q
-\tfrac12d_*^\top R^{-1}d_*.
\tag{20}
\]

证明：对可行 u，先以 y 线性下界风险范数，再加非正量
\(\lambda_Q^\top(\mathsf A u-b)-\eta_Q^\top u\)，最后在全空间对二次式配方取下确界。这是弱对偶的直接证明，不依赖某个求解器的成功标签。这里的 \(R^{-1}d_*\) 是有依据的线性系统解，并非 Merton 投资公式。

在最优点取 \(y_*=\beta(1,x(u_*))/s(u_*)\)，再取 (16) 的乘子，则 \(d_*=-Ru_*\)，所有不等式取等，给出对偶达到。若 \(R\succeq0\) 但奇异，须额外要求 \(d_*\in\operatorname{range}R\)，并用 \(R^\dagger\)；否则对全空间的二次式下确界是 \(-\infty\)。不能悄悄用不合法逆矩阵。

任何真实对偶可行点给

\[
0\le\max_Q\mathcal H-\mathcal H(\widehat u)
=F(\widehat u)-\min_QF\le F(\widehat u)-D,
\tag{21}
\]

前提是 \(\widehat u\) 也真实可行，且 D 的数值下界被正确包围。浮点 y 球约束略超出、负乘子被忽略、或线性系统残差未计入，都会破坏“D 是下界”的前提。

### 5.3 可求解不等于已运行或已有本机求解器

若已知 \(0<m_H\le L_H\)，精确投影迭代
\(u^+=\Pi_Q(u-\gamma\nabla F(u))\)
在 \(0<\gamma<2m_H/L_H^2\) 时收缩，因投影非扩张且

\[
\|u^+-v^+\|^2\le(1-2\gamma m_H+\gamma^2L_H^2)\|u-v\|^2.
\tag{22}
\]

最优点由 (15) 是该映射的不动点，故该条件给数学上的收敛构造。每次投影本身是一个凸 QP，仍需实际准确求解与误差控制；本包未调用它。不能把原 CompactQP 的某个已通过输入菜单泛化为任意浮点投影或一般 SOCP 已被实现。后继可以选择真正 SOCP 或有误差账的迭代，但须先冻结源码、输入、算术、次数及原始失败保留方式。

## 6. 对偶残差、互补 slack 与距离界的精确系数

以下 \(\widehat u\in Q\)，\(\lambda_Q,\eta_Q\ge0\)；先核真实可行性，不能只因为 primal residual 很小就当成可行。定义

\[
r_K=\nabla F(\widehat u)+\mathsf A^\top\lambda_Q-\eta_Q,
\qquad
s_K=\lambda_Q^\top(b_{\rm resource}-\mathsf A\widehat u)
+\eta_Q^\top\widehat u\ge0.
\tag{23}
\]

\(s_K\) 是保留全部约束的互补余项，不是可删除的诊断值。设 \(\varepsilon_K\ge\|r_K\|\)，\(D_Q\ge\operatorname{diam}Q\)，并在强凸分支取 (12) 的 \(m_H>0\)。则

\[
\begin{aligned}
\operatorname{gap}(\widehat u)
&:=F(\widehat u)-F(u_*)
=\max_Q\mathcal H-\mathcal H(\widehat u)\\
&\le s_K+\varepsilon_K\|\widehat u-u_*\|
-\tfrac{m_H}{2}\|\widehat u-u_*\|^2\\
&\le s_K+\frac{\varepsilon_K^2}{2m_H}.
\end{aligned}
\tag{24}
\]

证明：强凸一阶下界在 \(\widehat u\) 展开；将
\(\nabla F=r_K-\mathsf A^\top\lambda_Q+\eta_Q\)
代入。可行性给
\(\lambda_Q^\top(\mathsf A u_*-\mathsf A\widehat u)\le\lambda_Q^\top(b-\mathsf A\widehat u)\)，
\(\eta_Q^\top(\widehat u-u_*)\le\eta_Q^\top\widehat u\)。余下标量二次式对距离取最大值，系数正是 \(1/(2m_H)\)。

强凸增长及最优变分不等式分别给

\[
\|\widehat u-u_*\|^2\le
\frac{2}{m_H}\left(s_K+\frac{\varepsilon_K^2}{2m_H}\right),
\tag{25}
\]

以及更直接的

\[
m_H\|\widehat u-u_*\|^2\le s_K+\varepsilon_K\|\widehat u-u_*\|,
\quad
\|\widehat u-u_*\|\le
\frac{\varepsilon_K+\sqrt{\varepsilon_K^2+4m_Hs_K}}{2m_H}.
\tag{26}
\]

式 (26) 来自强单调性
\((\nabla F(\widehat u)-\nabla F(u_*))\cdot(\widehat u-u_*)\ge m_H\|\widehat u-u_*\|^2\)
以及 \(\nabla F(u_*)\cdot(\widehat u-u_*)\ge0\)，不是误把约束最优点的梯度设成零。

没有正曲率时，凸分支仍有

\[
\operatorname{gap}(\widehat u)\le s_K+D_Q\varepsilon_K.
\tag{27}
\]

这不给唯一解或到某个最优点的距离。若将 (23) 的 slack 删除，驻点残差即便为零也会误报：取
\(F(u)=u^2/2-u,Q=[0,1],\widehat u=0,\lambda_Q=1,\eta_Q=0\)，则 \(r_K=0\)，实际 gap 为 \(1/2\)，而 \(s_K=1\)。该反例只用符号代入，没有执行数值入口。

### 6.1 可行线性化 gap 与已有真实梯度区间

定义支持函数形式的 Frank–Wolfe gap

\[
\Gamma(\widehat u)=\max_{w\in Q}\nabla F(\widehat u)^\top(\widehat u-w)\ge0.
\tag{28}
\]

凸性给 \(\operatorname{gap}\le\Gamma\)。强凸时，用 (26) 之前的强单调论证可得更强的距离关系

\[
\|\widehat u-u_*\|^2\le\Gamma/m_H.
\tag{29}
\]

若改用 Hessian 下界 \(2\mu_H\) 的命名，右端才写 \(\Gamma/(2\mu_H)\)；不能将两种约定混合。这里仍没有使用旧两期问题的数值 \(\mu\)。

若保存梯度 \(\widehat g\) 只有 \(\|\widehat g-\nabla F(\widehat u)\|\le e_g\)，则可安全用

\[
\varepsilon_K=\|\widehat g+\mathsf A^\top\lambda_Q-\eta_Q\|+e_g,
\qquad
\Gamma\le\widehat\Gamma+D_Qe_g.
\tag{30}
\]

\(\widehat\Gamma\) 本身须是真正支持问题的上界；不能用某个测试方向的值代替对整个 Q 的最大值。原始区间梯度可以逐坐标取外包围以构造 \(e_g\) 或直接包围残差，不能以区间 midpoint 冒充真实梯度。乘子非负性、真实 primal 可行性、slack 上界与 \(m_H\) 正下界都需要相同输入和算术范围。

式 (21)、(24)、(27)、(28) 的有效上界可以取最小值，但每一项都必须针对同一真实 \(F,Q,\widehat u\)。不能把不同 law、不同 jet、不同资源菜单或不同数值目标下的较小值混进来。

