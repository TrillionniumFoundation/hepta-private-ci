# 从 reset 联合分布计算递归效用：带符号计数与终值的窄精确解

本页在冻结一维 Brownian reset 模型内推导，并不把已训练 Core 的均值递推改称真实随机路径。漂移、扩散、阈值在整个区间固定，命中正阈值 b 后立即归零并继续演化；起点 v<b，sigma>0，时域 T 有限。没有适应、双障碍、相关神经元或数据驱动漂移。本页的 NDU 是固定 eta>=0 的 entropic 特例，不是任意 Neural Differential Utility 聚合器。

## 1. 保留计数与终值之间的依赖

令未 reset 的过程 X_t=v+mu*t+sigma*W_t，N_t 为依次跨越 b,2b,... 的次数，则逐路径有 V_t=X_t-b*N_t。N 和 V 不是独立变量。

考虑事先给定的终端收益 R=r*N_T+q*V_T，其中 r,q 可正可负。写 a=r-q*b，则 R=q*X_T+a*N_T。对 eta>0，定义 C_eta(R)=-log E exp(-eta*R)/eta。常系数指数鞅

    D_T = exp(-eta*q*sigma*W_T - eta^2*q^2*sigma^2*T/2)

具有期望 1。以 D_T 改变路径测度，未 reset 过程的漂移变成 mu'=mu-eta*q*sigma^2，阈值路径定义保持不变。因此

    C_eta^mu(r*N_T+q*V_T)
      = q*(v+mu*T) - eta*q^2*sigma^2*T/2
        + C_eta^(mu-eta*q*sigma^2)((r-q*b)*N_T).

证明只把指数鞅乘入完整路径期望，没有把联合分布拆成边缘分布乘积。有限 T 的 Brownian 最大值具有 Gaussian 尾部，N 由该最大值控制，所以每个有限实数 r,q,eta 的所需指数矩存在。

eta=0 单独使用期望：q*(v+mu*T)+(r-q*b)*E_mu N_T。不能用浮点除以接近零的 eta 代替这一极限。r=q*b 时计数项逐路径抵消，R=q*X_T，结果必须退化为 q*(v+mu*T)-eta*q^2*sigma^2*T/2；这是独立于 reset 阈值的精确校验。

## 2. 任意符号的计数收益

写 H_n=P(N_T>=n)，p_0=1-H_1，p_n=H_n-H_(n+1)。H_n 是距离 n*b-v 的 first-passage CDF。对 s=-eta*a，

    E exp(s*N_T) = sum_(n>=0) exp(s*n)*p_n.

旧 count_certainty_equivalent API 的合同明确限制 reward>=0，即 s<=0；PGF 尾和恒等式本身并不在数学上仅限这个半轴。新实现允许 s>0。所有有限 s 的级数收敛。使用非负概率项的 log-sum-exp，避免先计算两个接近 1 的大数之差。计算 p_n 时，H_n 大于 1/2 切换成 S_(n+1)-S_n，其中 S_n=1-H_n，并使用 log-difference。这个数值分支不改变分布。

保留 n=0,...,K，n0=K+1，A=max(mu,0)*T，d0=n0*b-v-A>0，s2=sigma^2*T。反射界给出

    H_(n0+j) <= 2*exp(-(d0+j*b)^2/(2*s2)).

若 h=b*d0/s2+b^2/(2*s2) 且 rho=exp(s-h)<1，则遗漏的正 MGF 尾部满足

    B_K <= 2*exp(s*n0-d0^2/(2*s2))/(1-rho).

若 partial 为正项部分和，真实 CE 位于

    [-log(partial+B_K)/eta, -log(partial)/eta].

宽度可以稳定计算为 log1p(B_K/partial)/eta。这里是实数运算的解析截断界；普通 F64 代码不具有向外舍入，不能将该区间作为包含全部数值误差的形式化证书。

接近 eta=0 时改为计算 delta=sum p_n*expm1(s*n)，使用总概率精确等于 1 的数学事实，在 log1p(delta) 中避免 O(eps/eta) 的常数归一化误差。由 |expm1(s*n)|<=|s|*n*exp(max(s,0)*n)，在 rho0=exp(max(s,0)-h)<1 时遗漏 delta 的绝对值不超过

    2*|s|*exp(max(s,0)*n0-d0^2/(2*s2))
      * [n0/(1-rho0)+rho0/(1-rho0)^2].

尾项符号由 s 决定。此式给出单调的数学上下界；同样不包含 F64 舍入误差。极端输入超出实现的浮点范围应明确报错，不能默默把风险项归零。

## 3. 独立联合密度：不复用漂移移位恒等式

令 phi(x) 为均值 v+mu*T、方差 s2 的 Gaussian 密度。对上障碍 m>v，未命中 m 的终值密度是

    K_m(x)=phi(x)*[1-exp(2*(m-v)*(x-m)/s2)], x<m,
    K_m(x)=0, x>=m.

这是 drifted Brownian maximum/endpoint 的标准反射与指数倾斜结果。基础联合密度可参见 Nicolas Privault 的作者课程文本 [Maximum of Brownian motion, Proposition 10.3](https://personal.ntu.edu.sg/nprivault/MA5182/maximum-brownian-motion.pdf)。下面的 reset 分解与验证合同是本研究的显式推导。

因为 N=0 对应最大值小于 b，而 N=n>=1 对应最大值位于 [n*b,(n+1)*b)，所以 y<b 时

    k_0(y) = K_b(y),
    k_n(y) = K_((n+1)*b)(y+n*b) - K_(n*b)(y+n*b), n>=1.

这是 (N_T=n,V_T in dy) 的联合密度。数值上不能直接相减两个很接近的 Gaussian 值。n>=1、y<0 时，令 A=2*(n*b-v)*y/s2，B=2*((n+1)*b-v)*(y-b)/s2，则

    k_n(y)=phi(y+n*b)*exp(A)*[-expm1(B-A)].

y>=0 时第二个 K 为零，使用 phi(y+n*b)*[-expm1(B)]。n=0 使用第一式。这个正密度可以直接对 exp[-eta*(r*n+q*y)] 积分，用原始 mu 复算上一节的漂移移位公式。其密度积分也必须等于 p_n，终值一阶矩必须等于 v+mu*T-b*E N_T。

## 4. 真正的分布传播与递归结构

对一般终值函数 g，不可仅将 g(E V_T) 代入。完整的一步算子应写为

    T_T g(v) = -log[sum_n integral_(y<b)
                         exp(-eta*(r*n+g(y)))*k_n(T,v,y) dy]/eta.

在固定 eta、同一时间齐次过程及所需指数矩有限且非零的条件下，强 Markov 性与条件期望塔性质给出 T_s(T_t g)=T_(s+t)g。所有组成算子的 continuation 都须满足这一可积性合同；eta=0 的期望特例另要求绝对可积。内层指数效用必须按实际 V_s 的分布积分；用一个均值状态替换它通常破坏此恒等式。eta 随节点变化的一般递归风险偏好也不能化成一个固定 eta 的全程 CE。

以剩余时域 tau 表示，固定系数的值函数在内部满足

    d_tau F = mu*d_v F + sigma^2*d_vv F/2
              - eta*sigma^2*(d_v F)^2/2,
    F(tau,b-)=r+F(tau,0),  F(0,v)=g(v), v<b.

指数变换 Z=exp(-eta F) 将内部方程变为线性漂移扩散方程，边界为 Z(tau,b-)=exp(-eta*r)*Z(tau,0)。终值若不满足边界兼容性，不能声称在 tau=0 的边界角点有经典光滑解。此处由期望定义值函数，没有另行宣称所有增长类的 PDE 唯一性。

这为一维冻结 Hepta 单元提供完整分布下的风险算子。多输出全局问题还需要定义真实语义收益、联合噪声与状态、预算、停止及可执行控制；不能把独立单元的 CE 相加就当作相关多模态组合的最优值，更不能自由优化偏好系数来制造更高分数。

独立审阅后的文字澄清：上面的 API 半轴限制与一般 g 的指数可积条件是对最初 proof blob 6b0957e0802a9c2d1c5aa929ee653dfe42cef26a 的表述收窄，没有修改已冻结的实现、数值协议、容差或实际结果。
