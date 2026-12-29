# 完整 Gaussian、PSD 边界与单调递归效用

## 0. 新研究域，不替换已冻结算子

本片研究两种新定义的完整 Gaussian 积分映射。它不修改已发表的有限轴向 stencil、原 tanh² C0、原费用、N7、模型或目标。所有协方差结论均明确区分：PSD 锥上的相对导数；任意实矩阵因子 Σ 的双侧导数；完整积分；固定有限样本的函数。

固定 h>0、a=x+hb、C=ΣΣᵀ⪰0，ξ 为标准 m 维 Gaussian，X=a+√hΣξ。相同 C 的不同因子产生相同 X 的分布，允许秩亏。以下主要函数域为 C_b^k：函数及直到 k 阶的导数均连续有界。没有把硬 decoder 质量或一般 ReLU 网络假设成该函数域。

原径向候选为

\[
 Q_C(u)=\mathbb E u(X),\quad
 z_\Sigma(u)=h^{-1/2}\mathbb E[u(X)\xi],\quad
 S_\Sigma(u)=Q_C(u)-\nu h\tanh^2\|z_\Sigma(u)\|.
\]

外层隐式函数
\[
 F_h(y)=(1+\beta h)y+\kappa h y^3,\qquad
 \beta,\kappa,\nu\ge0
\]
在全实数上严格递增、满射，导数至少 1+βh。一个控制值可以定义为 F_h^{-1}(S+hℓ) 后再扣同一控制费用 c。费用的位置是定义的一部分，不能穿过非线性 F_h 移动。

## 1. 线性完整期望在 PSD 边界的相对 Fréchet 导数

**命题 1。** u∈C_b²。对任意 C,D⪰0，令 C_t=(1-t)C+tD，则
\[
 Q_D(u)-Q_C(u)
 =\frac h2\int_0^1\mathbb E[\nabla^2u(a+\sqrt h C_t^{1/2}\xi)]:(D-C)\,dt. \tag{1}
\]
因此在 PSD 锥的相对意义下，
\[
 D_C Q_C[H]=\frac h2\,\mathbb E[\nabla^2u(X)]:H. \tag{2}
\]
这表示所有 D⪰0、D→C 都满足线性近似余项 o(‖D-C‖)，不是宣称 C+H 在 PSD 之外也有 Gaussian 定义。

**证明。** 先取 C_t+εI≻0。正定 Gaussian 密度对协方差的方向导数等于其空间二阶导数与 H 的一半收缩。对 u 乘光滑紧支撑 cutoff 后分部积分两次，再利用 u、梯度、Hessian 有界及 Gaussian 尾去掉 cutoff，得到正定情形的 (1)。主平方根在 PSD 锥连续，使用同一个 ξ 时 C_t+εI 的采样点逐点趋于 C_t 的采样点。u 与 Hessian 有界，分别对 ξ 和 t 用支配收敛，即得含边界的 (1)。

记 K(C)=E Hess u(X)。相同耦合与支配收敛给出 K 在 PSD 锥连续。因此从 (1) 减去 hK(C):(D-C)/2 后，余项不超过 h‖D-C‖乘线段上 ‖K(C_t)-K(C)‖ 的上确界的一半，后者趋零。这就是所声称的相对 Fréchet 导数。证毕。

正定域里的分布版本 Price 定理不能单独代替这一步边界论证。此处 C_b² 不是多余条件：有界 Lipschitz 函数 u(t)=|t|e^{-t²} 满足
\[
 Q(c)=\sqrt{2/\pi}\frac{\sqrt c}{1+2c},
\]
故 c↓0 时没有有限的右协方差导数。

### 1.1 因子 lift 与可行方向

因子 Σ 位于无约束的实矩阵空间。由 (2) 和 C(Σ)=ΣΣᵀ 的普通链式法则，
\[
 \nabla_\Sigma Q=h\,\mathbb E[\nabla^2u(X)]\,\Sigma. \tag{3}
\]
即使 Σ 秩亏，这仍是双侧导数。Σ=0 时该梯度为零，并不意味着协方差方向导数 (2) 为零：小 Σ 扰动给 C 二阶变化。

在 C=diag(1,0)，H=[[0,1],[1,0]] 的直线 C+tH 对任何 t≠0 都非 PSD；但
\[
 C(t)=\begin{pmatrix}1&t\\t&t^2\end{pmatrix}
\]
是双侧可行的秩一曲线且 C'(0)=H。相对导数适用于该曲线；不能把不可行直线当 Gaussian 输入。

“单调”也要区分变量：Q 对函数的点态序单调，并非对 Loewner 协方差序无条件单调。例如 u(t)=cos t 有 Q(c)=e^{-hc/2}，随 c 增大而减小。若 u 凸，则 Hessian⪰0 才可由 (2) 推出协方差增大时 Q 不减；有界全空间凸函数本身又受额外限制。

## 2. 径向风险完整积分的基不变性及导数域

对 u∈C_b¹，Gaussian 分部积分给出
\[
 z_\Sigma=\Sigma^\top a_C,\qquad a_C=\mathbb E\nabla u(X).
\]
所以 ‖z‖²=a_CᵀCa_C，仅依赖 C。Σ→ΣO、O 正交时，z→Oᵀz，径向风险不变。分量风险 Σ_j tanh²(z_j) 一般不具有该不变性，因而是另一个连续模型。

然而这只是完整积分的身份，有限 2m 轴向规则或固定 Monte Carlo 样本不自动继承。若 u∈C_b³，则对 s(C)=a_CᵀCa_C，
\[
 D a_C[H]=\frac h2\mathbb E[D^3u:H],\quad
 Ds[H]=a_C^\top Ha_C+2(Ca_C)^\top Da_C[H]. \tag{4}
\]
令 ρ(s)=tanh²√s，ρ'(0)=1；s>0 时
\[
 \rho'(s)=\frac{\tanh\sqrt s\,\mathrm{sech}^2\sqrt s}{\sqrt s}.
\]
于是 D_CS=(h/2)E Hess u:H−νhρ'(s)Ds[H]。这里 C_b³ 是明确的充分条件；不得只凭命题 1 的 C_b² 就跳过 a_C 的微分。

因子空间则可直接微分：
\[
 Dz_\Sigma[\Lambda]=\mathbb E[\xi\,(\nabla u(X)\cdot\Lambda\xi)].
\]
这利用有界梯度和 Gaussian 二阶矩，不需要对主平方根求导。径向函数 R(z)=tanh²‖z‖ 在 z=0 光滑，梯度连续取零；范数本身在零点的尖点不能错误传给 R。外层 F_h^{-1} 的微分再除以 F_h'(y)>0。

## 3. 完整 Gaussian 并未保住原径向映射的全函数单调性

沿函数扰动 v 的一阶变分为
\[
 DS_\Sigma(u)[v]
 =\mathbb E\!\left[v(X)
   \{1-\nu\sqrt h\,\nabla R(z_\Sigma(u))\cdot\xi\}\right]. \tag{5}
\]
权重均值为 1，但当 ν>0 且 ∇R(z)≠0 时，Gaussian 尾中权重为负，任意有限正步长均不能排除该尾。

这不是单靠“权重可能负”而未保证可用状态函数探测。径向梯度是 z 的标量倍数，z=Σᵀa_C，故 ∇R(z)·ξ 是 X 的一个线性函数。可以在负权重半空间取非负、有界光滑 bump，作为 v(X)。取足够小的正幅度，得到 u≤u+εv 但 S(u+εv)<S(u)。若 u 处于 [0,1] 的严格内部，还可保持该单位质量范围。∇R(z)=0 或 ν=0 的特殊点没有这项负权重结论。

### 3.1 有界 C∞ 的完整有限反例

取 d=m=h=ν=Σ=1、a=0，
\[
 u_0(t)=\tfrac12+\tfrac38\sin t,\qquad
 u_1(t)=u_0(t)+\tfrac18e^{-(t-6)^2/2}.
\]
两者在 C_b∞，并且 1/8≤u0≤u1≤1。定义
\[
 \delta=\frac{e^{-9}}{8\sqrt2},\quad
 Q_0=\tfrac12,\ Q_1=Q_0+\delta,\quad
 z_0=\tfrac38e^{-1/2},\ z_1=z_0+3\delta. \tag{6}
\]
这些等式来自 Gaussian 特征函数及平方配方：原标准 Gaussian 密度乘 bump 后的中心为 3。

只用有理界即可确定符号。由 8/3<e<3，得 z0>3/14>1/5、z0<15/64；又 e⁹>512，故 δ<1/4096，因此 z1<15/64+3/4096<1/4。对 r∈[1/5,1/4]，
\[
 \tanh r\ge r-r^3/3,\quad
 \mathrm{sech}^2r\ge1-r^2\ge15/16,\quad
 R'(r)\ge37/100.
\]
第一条可由导数 r²−tanh²r≥0 及零点值证明。因此
\[
 S(u_1)-S(u_0)\le\delta-\tfrac{37}{100}(3\delta)
 =-\tfrac{11}{100}\delta<0. \tag{7}
\]

进一步固定 β=3/32、κ=1/32、ℓ=0，两根都在 (0,1/2)：RHS 大于 1/2−1/16，且小于 1/2+1/4096<F(1/2)=141/256。此区间 F'≤143/128，故
\[
 y_0-y_1\ge\frac{352}{3575}\delta
 >\frac{352}{3575\cdot12\cdot3^9}>0. \tag{8}
\]
相同后扣控制费用不改变差值。此例还满足原有限轴向充分条件 16ν²mh=16≤27，所以不能把该有限支持 CFL 移植为完整 Gaussian 的全函数单调门。这里没有浮点求根、模型或有限差分。

### 3.2 近似单调与经典误差条件

径向 R 的梯度范数上界为 L_R=4/(3√3)。令 t*=ν√h L_R，并定义
\[
 \tau_-(t)=\mathbb E(tG-1)_+
 =t\phi(1/t)-\Phi(-1/t),\quad G\sim N(0,1),\quad \tau_-(0)=0.
\]
τ_-'(t)=φ(1/t)>0，且 τ_-(t)≤tφ(1/t)。若 0≤v−u≤ε，沿 u_s=u+s(v-u) 积分 (5)，得到
\[
 S(v)-S(u)\ge-\epsilon\tau_-(t_*).
\]
同样 E|1-tG|=1+2τ_-(t)，故 S 的 sup 范数 Lipschitz 常数不超过 1+2τ_-(t*)，外层除以 1+βh。负尾误差在 ν 有界时比任意 h 幂更小，但有限 h 下仍不是严格单调。

只有另有统一的经典解局部残差 Kh²、固定可行动作集合、精确积分/求根与固定系数上界时，才可用
\[
 e_N\le(1+2\tau_-(t_*))^N(e_0+KTh),\quad N=T/h
\]
得到条件性的全局 O(h)。该论证只对精确光滑解建立局部一致性，再用离散稳定性传播；不假设 max 后的数值函数自动光滑，也不声称一般粘性解收敛或 Monte Carlo 误差已经证明。

## 4. 正路线：条件 entropic 完整期望与隐式耗散

现在显式定义**另一个**风险映射，固定温度 τ>0：
\[
 {\cal E}_{\tau,C}(u)=-\tau\log Z_C,\qquad
 Z_C=\mathbb E_C e^{-u(X)/\tau}.
\]
新控制算子为
\[
 {\cal T}_{h,C}(u)
 =F_h^{-1}({\cal E}_{\tau,C}(u)+h\ell)-c. \tag{9}
\]
这里 β、κ、ℓ、c、C、τ 在比较两个 continuation 函数时全部固定，且费用仍在外层根之后。它不是原 Q−νh tanh²‖z‖ 的改写。

### 4.1 全域比较与正权变分

**命题 2。** 对任意有界可测 u≤v，Eτ(u)≤Eτ(v)。定义真实倾斜概率
\[
 d\widehat P_u(X)=\frac{e^{-u(X)/\tau}}{Z_C}\,dP_C(X).
\]
对任意有界方向 w，
\[
 D_u{\cal E}_{\tau,C}(u)[w]=\mathbb E_{\widehat P_u}w. \tag{10}
\]
权重严格正且归一，故
\[
 \inf(v-u)\le{\cal E}(v)-{\cal E}(u)\le\sup(v-u).
\]
特别 Eτ 对函数为全域单调、1-Lipschitz、现金可加。若 v>u 的集合具有正 P_C 概率，则严格增大；秩亏时只有 Gaussian 支撑上的正测度改变有意义。

**证明。** exp(-u/τ) 随 u 递减，负 log 再反转顺序；有界性保证 Z 严格正和微分的支配函数。微分后得到 (10)，沿 u+s(v-u) 积分即可得到双边界。证毕。

因此 (9) 对函数仍全域单调，sup 范数 Lipschitz 常数≤1/(1+βh)。外层变分恰为 E_tilt w / F_h'(y)>0。**只有内层 entropic 现金可加，外层带 κ 或 β 后不再具有同一现金平移性。** 费用固定位置的声明不能省略。

### 4.2 Gibbs 变分与固定输入边际

对底层 Gaussian law P_C，包括奇异 Gaussian，
\[
 {\cal E}_{\tau,C}(u)
 =\inf_{Q\ll P_C}\{\mathbb E_Q u+\tau D_{\rm KL}(Q\Vert P_C)\}. \tag{11}
\]
唯一最优概率为上述 \(\widehat P_u\)。确切恒等式为
\[
 \mathbb E_Q u+\tau D_{\rm KL}(Q\Vert P_C)
 ={\cal E}_{\tau,C}(u)+\tau D_{\rm KL}(Q\Vert\widehat P_u).
\]
有限 KL 的 Q 下该式由 Radon–Nikodym 对数直接相加得到；无限 KL 时目标为 +∞。有界 u 使两种倾斜支持相同，无需非奇异 Lebesgue 密度。

若输入 context 的 law μ 已固定，(11) 应逐 context 条件化，优化各自 Q(.|context)，不允许偷偷改变 μ。它不把固定表的条件 KL 优化扩成受控 C0 的通用全局解，也不保证共享神经 policy 能表示每个条件最优 law。

### 4.3 Entropic 相对 PSD 导数

**命题 3。** u∈C_b²、τ>0。对 C⪰0，
\[
 D_C{\cal E}_{\tau,C}[H]
 =\frac h2\,\mathbb E_{\widehat P_u}
 \left[\nabla^2u-\frac{\nabla u\nabla u^\top}{\tau}\right]:H. \tag{12}
\]
普通因子 lift 梯度为
\[
 \nabla_\Sigma{\cal E}_{\tau,C}
 =h\,\mathbb E_{\widehat P_u}
 \left[\nabla^2u-\frac{\nabla u\nabla u^\top}{\tau}\right]\Sigma. \tag{13}
\]
外层 (9) 的协方差或因子梯度再除以同一 F_h'(y)。这些是完整积分的弱协方差梯度，不是固定样本函数的 pathwise 协方差梯度。

**证明。** g=e^{-u/τ} 属于 C_b²，且 g 有正的全局下界。其 Hessian 为
\[
 \nabla^2g=g\left[-\frac{\nabla^2u}{\tau}
                 +\frac{\nabla u\nabla u^\top}{\tau^2}\right].
\]
对 g 用命题 1 的包含 PSD 边界的线段积分证明，再对 -τlog 作普通链式法则，得到 (12)。有界性与正下界保证所有相对余项连续受控。由 C=ΣΣᵀ 得 (13)。证毕。

注意 (12) 的矩阵可能不定或负定。全函数比较不等于“增加噪声协方差有利”。例如可积的仿射 u=a₀+gᵀX 有精确式
\[
 {\cal E}_{\tau,C}(u)=a_0+g^\top a-\frac{h}{2\tau}g^\top Cg,
\]
因而协方差增加可能降低值。仿射函数不是 C_b²，但此例的 Gaussian 指数矩和微分可直接计算，不借 bounded 定理越界。

### 4.4 新生成元与时间一致的有限递推

若 u∈C_b⁴、b,C 在比较中固定且有统一界，τ固定远离0，则对 g=e^{-u/τ} 的 Gaussian Taylor 展开给出
\[
 {\cal E}_{\tau,C}(u(x+hb+\sqrt h\Sigma\xi))
 =u+h\left(b\cdot\nabla u+\frac12C:\nabla^2u
       -\frac{\nabla u^\top C\nabla u}{2\tau}\right)+O(h^2). \tag{14}
\]
有限二阶 Gaussian 矩给出 h 项；奇次中心矩消失，四阶导数与四阶矩控制余项。由于 g 正下界，log 的展开保持 O(h²)。

若 c_h=hk，则新 (9) 的一致生成元为
\[
 b\cdot\nabla u+\tfrac12 C:\nabla^2u+\ell-k
 -\beta u-\kappa u^3-\frac{\|\Sigma^\top\nabla u\|^2}{2\tau}. \tag{15}
\]
原径向模型的风险是 -νtanh²‖Σᵀ∇u‖，此处是二次风险。只有在小 z、并选择 1/(2τ)=ν 时有局部二阶匹配；有限 z、有限 h 与一般参数下都不是等价模型。原固定金额费用未按 h 缩放时，不能直接套 (15)；本片不改变任何旧价格。

有限时域上，把状态、剩余预算、可见信息及固定费用位置纳入 Markov 状态，使用每个状态同一个明确定义的 (9) 递推，并要求动作可拼接，便是时间一致的递归控制定义。对各固定动作的全域比较和 Lipschitz 界在取 max 后仍成立。可行动作集合若依赖未知 continuation 值，需另证明；不能直接沿用此结论。

若存在满足统一光滑性与边界/终端条件的经典精确解，并且其每步残差≤Kh²，则单调非扩张性给出 e_N≤e_0+KTh。该证明只对精确解作 Taylor 展开，不要求离散 max 函数本身光滑。未证明一般粘性解理论、一般 BSDE 存在、共享网络全局最优或完整 Monte Carlo 训练收敛。

## 5. Full expectation、有限 quadrature 与样本梯度

### 5.1 有限主平方根 stencil 的尖点确实可被完整积分消除

取 v=(3/5,4/5)、n=(-4/5,3/5)，h=1/2，
\[
 C_\epsilon=vv^\top+\epsilon^2nn^\top,\quad
 C_\epsilon^{1/2}=vv^\top+|\epsilon|nn^\top,
\quad u(x)=(v^\top x)^3(n^\top x).
\]
2m=4 轴点规则的步长 √(mh)=1。主平方根轴点平均为
\[
 \frac12|\epsilon|\sum_{j=1}^2v_j^3n_j
 =\frac{42}{625}|\epsilon|. \tag{16}
\]
用另一个同协方差因子 Σ=[v,εn] 的轴点平均则恒为0。完整 Gaussian 中 v、n 两个坐标独立，E[V³N]=0，因而 Q(Cε)=0，无尖点。

这可改成真正 C_b∞ 例子：在上述多项式外乘 χ(‖x‖²)，其中 χ 是光滑紧支撑函数、在 ‖x‖²≤4 处为1。对 |ε|≤1 的全部轴点公式不变；完整 Gaussian 仍因 n 坐标奇性而平均为0。无需把一个无界多项式冒称 C_b∞。

### 5.2 固定样本的 C 函数与完整弱梯度不相同

取一维单个固定样本 ξ₁=1、u(t)=sin t。有限经验 entropic 函数只有一个点，故恰等于 sin√c；c↓0 时无有限协方差导数。完整 Gaussian entropic 映射却由 (12) 在 c=0 有导数 -h/(2τ)（取 a=0、h=1即 -1/(2τ)）。它的因子 Σ 双侧导数在 Σ=0 为0。

固定样本作为 **Σ 的函数** 则是 sinΣ，导数1；它并非处处不可微。不可混淆“对 covariance 的主平方根参数化尖点”与“平滑 u 下对自由因子的 pathwise 微分”。

有限样本的 reparameterization 梯度、完整期望的 Price 梯度、把 Price 期望再 Monte Carlo 近似，分别是三个对象。有限样本不满足精确 Gaussian 分部积分；倾斜期望的 ratio estimator 一般还有有限样本偏差。不得把 (12) 当作某一固定样本目标的精确反传。

### 5.3 正权经验 entropic 保留比较，但不保留全部协方差性质

任何固定非负归一权重的有限 log-sum-exp entropic 映射仍对样本处 u 值全域单调，其偏导是正的归一后验。它可以有 PSD 参数尖点、有限 quadrature 偏差或基依赖。相反，原 Q−νhR(z) 即使完整 Gaussian 消除了某个参数尖点，仍有第3节的负尾非单调问题。这是两个独立性质，不能互相替代。

零权项贡献0，负权 quadrature 不适用正权结论；u/数据依赖权重、样本、自适应删点时还必须加其链式项。完整Gaussian同法则的基不变性不意味着固定随机种子逐样本旋转后输出字节相同。

## 6. 纯数学资格与接口范围

固定八个小案：P01 边界 Price 多项式恒等式；P02 秩亏/零因子的双侧 lift；P03 PSD 可行曲线与不可行直线；P04 式(16)与 Gaussian 奇性；P05 有界 bump 反例全部有理常数；P06 固定样本与矩匹配不足；P07 仿射 Gaussian entropic 的准确风险/梯度；P08 有限正权 entropic/Gibbs 的有理指数矩与既有严格 log 区间。

多项式案用于检验代数，适用其 Gaussian 可积增长范围，不充当所有 C_b² 函数的实验穷举。P05 检查有限有理证明常数，不执行 exp/sin/tanh 求值。唯一 transcendental 计算是 P08 复用 Stage471 已发表64项 atanh/192位向外 log 界。主程序不读任何保存或新目标，不加载模型、求解器、云端或原生工作进程。

本片可提供有限矩/倾斜矩的组装接口和正权有限表算子，但没有完整 Gaussian 数值积分后端。若未来接入，caller 必须提供积分及误差来源、固定条件 law、τ、系数、费用、控制域和类型身份；仅输入一个标为“Gaussian”的有限样本列表不能获得完整积分证书。

## 7. 原始文献定位与本片独立证明

Felix Voigtlaender, *A General Version of Price’s Theorem*, Journal of Theoretical Probability 34 (2021),1474–1485, DOI [10.1007/s10959-020-01017-w](https://link.springer.com/article/10.1007/s10959-020-01017-w)。本轮已读取出版社页面的定理1与摘要，其正定域分布公式是背景；本片 PSD 相对边界结论由第1节另证，不把正定定理的域静默扩大。

Fahim–Touzi–Warin, *A Probabilistic Numerical Method for Fully Nonlinear Parabolic PDEs*, Annals of Applied Probability21(4),2011,1322–1364, DOI [10.1214/10-AAP723](https://doi.org/10.1214/10-AAP723)，只作为概率数值方法背景定位；本轮未取得可核全文，不引用其未读定理条件支持本片新全局结论。全部具体反例、边界和稳定性条件已在上文独立给出。
