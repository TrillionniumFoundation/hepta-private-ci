# 触发计数与终端状态的联合 NDU 梯度

本文接续已验证的冻结 reset 联合值和五个物理参数导数，补齐收益系数、风险系数及变换后的链式项。过程仍为一维常系数 Brownian motion 到达 b 后即时归零，v<b、b>0、sigma>0、t>0。写 X=v+mu*t+sigma*W_t，N 为触发次数，V=X-bN；收益为 R=rN+qV。所有坐标 v、mu、sigma、b、t、r、q、eta 相互独立，eta>=0。

这是一项条件 law 的梯度参考，不修改原 Hepta Core，不对整数 N 做逐样本 pathwise AD，也不证明一般生成器参数的全局可解性。r/q/eta 可求导不意味着允许生成器任意更改外部评价目标或偏好来抬高分数。

## 1. Count payoff 的两个缺失导数

令 C(a,eta)=-log E[exp(-eta*a*N)]/eta，tilt 概率与原 p_n 的比率为 exp(-eta*a*n)/M。物理 law 此处固定。指数矩在有限 t 下对所有有限参数存在，因此

\[
C_a=E_{tilt}[N],\qquad
C_\eta=\frac{aE_{tilt}N-C}{\eta}
       =-\frac{KL(P_{tilt}\Vert P)}{\eta^2}\le0.
\]

eta=0 的连续延拓是 C_a=E[N]、C_eta=-a² Var(N)/2。a=0 时 C=0、所有物理参数导数为0、C_eta=0，但 C_a=E[N] 通常不为0。这一项不能因 count 值恰为零而丢弃。

### 近零 eta 的稳定恒等式

直接把两个 O(1) 值相减再除 eta，会丢失近零风险的导数。设 ell=-eta*a，x_n=ell*n，

\[
D=\sum_n p_n[-an]\,\frac{\operatorname{expm1}(x_n)}{x_n},\quad
A=\eta D=M-1,
\]
\[
T=\sum_n p_n a^2n^2h(x_n),\quad
h(x)=\frac{e^x(x-1)+1}{x^2},\quad h(0)=1/2,
\]
\[
k(A)=\frac{(1+A)\log(1+A)-A}{A^2},\quad k(0)=1/2.
\]

由 M*KL=E[e^x(x-1)+1]-[(1+A)log(1+A)-A] 得

\[
\boxed{C_\eta=-\frac{T-D^2k(A)}{1+A}.}
\]

这里没有显式的 eta^-1 或 eta^-2。eta 趋于零时，分子趋于 a² Var(N)/2，得到正确极限；仍可能在近确定计数时发生方差消去，普通 F64 并非全域数值证书。实现仅在 abs(ell)<=1e-4 且解析尾界保证 abs(A)<=1/4 时使用中心式，其他非零风险使用 tilted mean 公式。

## 2. 矩和中心式的实数截断界

保留 n=0,...,K，n0=K+1。令 d=n0*b-v-max(mu,0)*t>0、s²=sigma²*t、h0=(bd+b²/2)/s²。对权重 ell 且 rho=exp(ell-h0)<1，定义 L=2exp(ell*n0-d²/(2s²))。

\[
S_0=(1-\rho)^{-1},\quad S_1=\rho(1-\rho)^{-2},\quad
S_2=\rho(1+\rho)(1-\rho)^{-3}.
\]

遗漏的 0/1/2 阶未归一化矩分别不超过

\[
B_0=LS_0,\quad B_1=L(n_0S_0+S_1),\quad
B_2=L(n_0^2S_0+2n_0S_1+S_2).
\]

这是 p_n<=P(N>=n) 与 Gaussian 最大值上界、相邻项 geometric 比率的结果，不要求独立触发。已冻结 count CE 给出 [L_C,U_C]、估计 Cbar、宽度 g。用 Mbar=exp(-eta*Cbar) 归一化的部分矩 mj，其误差不超过 B_j exp(eta*U_C)+abs(mj)expm1(eta*g)。方差误差由 e2+e1(2abs(m1)+e1) 控制。

对中心式，改用 ell+=max(ell,0) 的未归一化矩尾界。由于 abs(expm1(x))<=abs(x)exp(max(x,0))，以及 0<=exp(x)(x-1)+1<=x²exp(max(x,0))/2，有 eD<=abs(a)B1(ell+) 与 eT<=a²B2(ell+)/2。

在 abs(A)<=1/4 上，k(A)=积分_0^1 (1-u)/(1+uA) du，所以 abs(k)<=2/3、abs(k')<=8/27。令 dmax=abs(Dpartial)+eD，则 G(D)=D²k(eta D) 的遗漏误差不超过

\[
e_G=e_D\left(\frac43d_{max}+\frac8{27}\eta d_{max}^2\right).
\]

Mmin=1+eta*Dpartial-eta*eD>=3/4。中心式估计 z=-[Tpartial-G(Dpartial)]/[1+eta*Dpartial] 的实数截断误差不超过 (eT+eG+abs(z)*eta*eD)/Mmin。

实现记录 log-tail；普通 exp 下溢到0不代表数学余项为0。概率计算、特殊函数、中心 h/k 的有限级数求值和浮点求和舍入均在这些实数级数尾界之外，另用高精度数值检查验证；没有 outward-rounded 声明。

## 3. 联合收益的八坐标链式项

记 a=r-qb、m=mu-eta*q*sigma²，已证明的精确测度变换是

\[
J=q(v+\mu t)-\tfrac12\eta q^2\sigma^2t+C(v,m,\sigma,b,t,a,\eta).
\]

把右侧 count C 的七个导数记为 (gv,gm,gs,gb,gt,ga,ge)，则

| 原坐标 | J 的偏导 |
|---|---|
| v | q+gv |
| mu | q*t+gm |
| sigma | -eta*q²*sigma*t+gs-2eta*q*sigma*gm |
| b | gb-q*ga |
| t | q*mu-eta*q²*sigma²/2+gt |
| r | ga |
| q | v+mu*t-eta*q*sigma²*t-eta*sigma²*gm-b*ga |
| eta | -q²*sigma²*t/2-q*sigma²*gm+ge |

特别是 q、eta、sigma 改变了 tilted drift，b、q 改变了有效计数收益。漏掉这些项会得到不属于原联合目标的梯度。实数截断界按上表各项绝对系数逐项相加传播；确定的 Gaussian 项没有概率级数截断，但浮点运算误差仍需单独计入。

## 4. eta=0 仍必须保留计数与电压的协方差

常漂移 Brownian 路径相对于 drift 的 score 为 (X-v-mu*t)/sigma²。N 是同一路径的最大值函数，因此

\[
\operatorname{Cov}(N,X)=\sigma^2\partial_\mu E[N].
\]

此式可由有限参数邻域的 Gaussian 指数可积性支配，交换 drift 导数与积分；它不是 N、X 独立的假设。于是

\[
\operatorname{Var}(rN+qV)=a^2\operatorname{Var}N+q^2\sigma^2t
 +2qa\sigma^2\partial_\mu E[N].
\]

上表 eta 行在零风险恰等于负半方差。直接使用 Var(rN)+Var(qV) 会漏掉 Cov(N,V)=sigma²∂mu E[N]-bVarN。

## 5. 高价值结构核验及不可外推的边界

当 r=qb 时，收益恒等于 qX，值退化为 Gaussian CE。但这里八个坐标独立，不能把这个约束先代入后宣称 J_b=0。正确切向恒等式是 J_b+qJ_r=0，以及 J_q+bJ_r=v+mu*t-eta*q*sigma²*t。v、mu、sigma、t、eta 的偏导在该点也应与相应 Gaussian 值一致。

q=0 时，前五个物理导数和 r/eta 导数应回到 count-only VJP，q 导数仍通常非零。r=q=0 时，物理导数及风险导数为0，而 J_r=E[N]、J_q=E[V]；不能把整行梯度全部抹零。

本实现不含 state-dependent mu/sigma 的连续自适应过程、多神经元噪声相关结构、非线性 decoder continuation 的完整梯度，亦不含 actor、偏好参数和输入 posterior 的其它上游链式项。它可作为明确冻结网格/条件 law 模型的受限训练算子；真实生成质量是否改善仍需单独训练、选择和持出实验。
