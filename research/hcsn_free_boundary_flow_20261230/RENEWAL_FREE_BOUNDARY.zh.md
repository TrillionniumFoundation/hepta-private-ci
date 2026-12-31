# 实际触界、固定不应期与重置：有限更新式及可逆期望读出

状态：理论推导与静态审查稿；本稿没有执行数值实验、拟合、训练或修改任何已有资格结果。

本文补充一个有真实触界事件的成分：一维 Brownian 漂移扩散在零边界首次命中时发放脉冲，经过固定长度的不应期后重置。它与本轮已经冻结的三态概率闭环演示是不同的数学对象。三态图采用正速率与指数恢复；本稿采用连续空间的吸收边界与确定长度的不应期，后者通常需要连续年龄状态，不能把两者的资格结论互相替代。

Brownian 首达、perfect integrate-and-fire 与 renewal 理论均是已有数学与神经建模方法。文献 [1] 的 IV.C.1 和附录讨论了 Brownian 漂移、首达分布及其 Laplace 变换；[2] 解释了 reset、不应期与更新描述所需的状态假设。本稿的作用是为仓库明确约定、推导可检查公式、连接固定特征编辑及列出适用边界，不主张发现一个新的 Brownian 模型，也不主张一般耦合网络已有闭式解。

## 1. 模型与首次脉冲的约定

固定一个观察窗。其参数满足

\[
x>0,\qquad \sigma>0,\qquad r_{\rm ref}>0,\qquad
\mu\in\mathbb R.
\tag{1}
\]

这里 \(r_{\rm ref}\) 是不应期，避免与金融无风险利率 \(r_f\) 混淆。窗内这些参数不随时间、样本路径或其他 cell 改变。

观察从活动状态开始，距吸收边界为 \(x\)：

\[
X_t=x+\mu t+\sigma W_t,\qquad
\tau_x=\inf\{t\ge0:X_t=0\}.
\tag{2}
\]

若永不触界，记 \(\tau_x=\infty\)。每次有限触界立即记一个脉冲，随后在不应期内不发放脉冲；等待 \(r_{\rm ref}\) 后回到活动位置 \(x\)，使用之后的新 Brownian 增量。首次脉冲之前没有额外不应期。把各次活动阶段的首达时间记为独立同分布的扩展随机变量 \(\tau_1,\tau_2,\ldots\)，则

\[
S_n=\sum_{i=1}^{n}\tau_i+(n-1)r_{\rm ref},
\qquad
N_T=\sum_{n\ge1}{\bf1}_{\{S_n\le T\}}.
\tag{3}
\]

强 Markov 性与固定 reset 保证这里的周期独立性；一次无限首达之后，不再出现后续脉冲。正不应期同时排除了有限时间内无限多次事件。特别地，不能把 (3) 的 \(n-1\) 换为 \(n\)。

## 2. 首达核与距离可加性

### 2.1 有缺陷的 Laplace 变换

对 \(s\ge0\) 定义首达的次概率 Laplace 变换

\[
\varphi_x(s)
=\mathbb E[e^{-s\tau_x};\tau_x<\infty]
=\exp\!\left[
-\frac{x}{\sigma^2}
 \left(\mu+\sqrt{\mu^2+2\sigma^2s}\right)
\right].
\tag{4}
\]

一个直接推导是解后向方程

\[
\frac{\sigma^2}{2}u''+\mu u'=su,\qquad u(0)=1,
\tag{5}
\]

并选择在正半轴上有界的衰减分支；\(s=0\) 的值取 \(s\downarrow0\) 极限。因此

\[
p_{\rm hit}:=\Pr(\tau_x<\infty)
=\begin{cases}
1,&\mu\le0,\\
\exp(-2\mu x/\sigma^2),&\mu>0.
\end{cases}
\tag{6}
\]

式 (4) 对 \(x\) 的指数形式给出

\[
\varphi_x(s)^n=\varphi_{nx}(s).
\tag{7}
\]

有限次概率测度的 Laplace 变换具有唯一性，所以 \(n\) 个独立活动阶段的首达时间之和，与从距离 \(nx\) 出发的一次首达具有相同的扩展分布；当 \(\mu>0\) 时，两边有限部分的总质量同为 \(p_{\rm hit}^{\,n}\)。这也可由同一常系数 Brownian 过程依次通过相隔 \(x\) 的下方水平面及强 Markov 性直接理解。

这里的距离可加性依赖空间平移不变的常系数模型，不是所有 reset 扩散的性质。

### 2.2 CDF、密度与零延拓

对距离 \(a>0\)、有效活动时间 \(u>0\)，设

\[
A=\frac{-a-\mu u}{\sigma\sqrt u},\qquad
B=\frac{-a+\mu u}{\sigma\sqrt u},\qquad
G=e^{-2\mu a/\sigma^2}\Phi(B).
\tag{8}
\]

首达 CDF 与未归一化密度分别为

\[
F(a,u;\mu,\sigma)=\Phi(A)+G,
\tag{9}
\]

\[
f(a,u;\mu,\sigma)
=\frac{a}{\sigma\sqrt{2\pi u^3}}
 \exp\!\left[-\frac{(a+\mu u)^2}{2\sigma^2u}\right].
\tag{10}
\]

它们满足 \(F_u=f\)。对 \(u\le0\) 统一定义 \(F=f=0\)。当 \(\mu>0\) 时，不应把 \(f\) 重新归一化为条件命中密度；这样会丢掉无后续脉冲的逃逸概率。

## 3. 有限时间脉冲统计的精确有限和

由 (3) 与 (7)，

\[
\boxed{\Pr(N_T\ge n)
=F\!\left(nx,\;T-(n-1)r_{\rm ref};\mu,\sigma\right).}
\tag{11}
\]

记 \(u_n=T-(n-1)r_{\rm ref}\)。由于每个 \(\tau_x>0\) 几乎处处成立，只有 \(u_n>0\) 的项可能非零。对 \(T>0\)，活跃项数是

\[
K(T,r_{\rm ref})=\left\lceil\frac{T}{r_{\rm ref}}\right\rceil.
\tag{12}
\]

在 \(T=k r_{\rm ref}\) 恰好为整数倍时，第 \(k+1\) 项的有效时间为零，仍然为零；活跃项为 \(1,\ldots,k\)。若实现采用 \(1,\ldots,\lfloor T/r_{\rm ref}\rfloor+1\) 的循环，整数边缘会多算一个零项，这不改变和，但不能据此把最大计数或期望的上端点写成 \(k+1\)。

期望计数与总体事件流率为

\[
\boxed{
M(T):=\mathbb E N_T
=\sum_{n=1}^{K}F(nx,u_n),
}
\tag{13}
\]

\[
\boxed{
J(T):=\frac{dM}{dT}
=\sum_{n=1}^{K}f(nx,u_n).
}
\tag{14}
\]

\(J(T)\) 是每单位时间的期望事件数；它既不是一条采样轨迹上的整数脉冲，也不是给定活动年龄后的条件 hazard。有限和还给出

\[
\Pr(N_T=n)=\Pr(N_T\ge n)-\Pr(N_T\ge n+1),
\tag{15}
\]

\[
\mathbb E[N_T^2]
=\sum_{n=1}^{K}(2n-1)F(nx,u_n).
\tag{16}
\]

因此有限窗内的均值、方差和整个计数分布都能由同一个首达核计算。计算成本随 \(K\) 增长；数学公式没有固定的项数上限。数值接口另设的最大项数、输入位长、设备或资源限制属于执行域，不改变 (1) 的数学域。

### 3.1 更新方程与首周期差异

令

\[
f_x(t)=f(x,t),\qquad
g(t)={\bf1}_{\{t>r_{\rm ref}\}}f_x(t-r_{\rm ref}).
\]

\(f_x\) 是首次等待密度，\(g\) 是两次相邻脉冲之间的周期密度。于是

\[
J=f_x+g*J,
\qquad
\widetilde J(s)
=\frac{\varphi_x(s)}
 {1-e^{-r_{\rm ref}s}\varphi_x(s)},
\qquad
\widetilde M(s)=\frac{\widetilde J(s)}{s}.
\tag{17}
\]

分子是 \(\varphi_x\)，不是 \(e^{-r_{\rm ref}s}\varphi_x\)。若从已经处于不应期的状态观察，必须另计初始剩余等待，不能继续使用同一分子。

## 4. 实际吸收与重置的质量守恒

为明确 (11) 描述的是触界后 reset 的过程，可同时写出其密度表示。设活动密度为 \(\rho(y,t)\)，\(y>0\)；不应期年龄密度为 \(q(a,t)\)，\(0<a<r_{\rm ref}\)。取 \(D=\sigma^2/2\)，则

\[
\partial_t\rho=-\mu\partial_y\rho
 +D\partial_{yy}\rho+q(r_{\rm ref}-,t)\delta_x,
\qquad
\rho(0,t)=0,
\tag{18}
\]

\[
\partial_tq+\partial_aq=0,\qquad q(0,t)=J(t),
\qquad
J(t)=D\,\partial_y\rho(0+,t).
\tag{19}
\]

初态为活动质量 \(\delta_x\)、不应期质量零。这里 \(q(r_{\rm ref}-,t)=J(t-r_{\rm ref})\)，并对负时间取零；最后一个等式需按相应密度/弱解意义理解。活动概率流在零边界的流出恰好等于新进入不应期的质量；不应期末端流出在 \(x\) 注入活动密度。

在无穷远无有限时间概率通量流失的标准条件下，

\[
\frac{d}{dt}\int_0^\infty\rho(y,t)\,dy
=-J(t)+q(r_{\rm ref}-,t),
\]

\[
\frac{d}{dt}\int_0^{r_{\rm ref}}q(a,t)\,da
=J(t)-q(r_{\rm ref}-,t),
\]

所以总质量恒为 1。即使 \(\mu>0\)，最终可能逃向远处的活动路径也没有在有限时间被删除或归一化掉。

固定不应期是年龄平移/延迟结构。用单个指数恢复态或有限 Erlang 链近似它是另一个模型或近似方案，需要单独声明误差；不能把确定长度的不应期自动压成三态 Markov generator。

## 5. 边缘项平坦与可微性

对 \(a>0\)，当 \(u\downarrow0\) 时，(10) 含有因子

\[
\exp[-a^2/(2\sigma^2u)].
\]

它比任意 \(u\) 的负幂衰减更快。对 \(a,\mu,\sigma,u\) 作任意有限阶微分，新增因子在参数局部紧集上仍受多项式控制，因此 \(f\) 的所有这些导数趋于零。由积分表示 \(F(a,u)=\int_0^u f(a,s)\,ds\)，\(F\) 也有相同的平坦延拓性质。

因此，把 \(F,f\) 在 \(u\le0\) 置零后，它们在 \(u=0\) 为 \(C^\infty\)。在任意 \(x,\sigma,r_{\rm ref}>0\) 的局部紧邻域，(13)–(14) 都能写成统一有限项数的零延拓和。于是 \(M,J\) 对有限 \(\mu\) 以及 \(x,\sigma,r_{\rm ref},T\) 联合光滑；特别是在

\[
T=(n-1)r_{\rm ref}
\]

增加一个活跃项时不会出现导数跳变。这里是平坦的光滑拼接，并非跨该边缘的解析延拓。

这一结论不在 \(x\to0\)、\(\sigma\to0\) 或 \(r_{\rm ref}\to0\) 时一致成立。零噪声极限会重新出现确定阈值，零 reset 距离具有立即触界退化，零不应期会把有限项和变为无限项和。

它还只保证期望、密度和分布读出可微，不把采样路径上的整数计数 \(N_T\) 变成逐路径可微函数。用 \(M\) 或 \(J\) 作为可微训练读出是对目标对象的明确选择，不是已经证明普通 BP 可穿过任意实际硬脉冲轨迹。

## 6. 三种漂移区间的长期行为

### 6.1 \(\mu<0\)：有限平均周期与正长期事件率

由 (4) 在 \(s=0\) 的导数，

\[
\mathbb E\tau_x=\frac{x}{|\mu|}.
\]

相邻脉冲间的平均周期为

\[
\ell=r_{\rm ref}+\frac{x}{|\mu|}.
\]

故

\[
\lim_{T\to\infty}\frac{M(T)}{T}
=\frac{1}{\ell},
\qquad
\lim_{T\to\infty}J(T)=\frac{1}{\ell}.
\tag{20}
\]

首个等待时间没有 \(r_{\rm ref}\)，但这只改变有限时间的瞬态，不改变长期率。

第二个极限不能仅通过对第一个等价式形式求导得到。一个合法依据是 (17) 的更新表示：\(g\) 是非格点的连续周期密度，具有有限均值 \(\ell\)；\(f_x\) 在零点平坦且在无穷远具有指数尾，因此直接 Riemann 可积。关键更新定理作用于 \(J=f_x*U_g\)，给出极限 \((\int f_x)/\ell=1/\ell\)。

### 6.2 \(\mu=0\)：半阶等待尾与次线性计数

这时

\[
F(x,T)=\operatorname{erfc}
 \!\left(\frac{x}{\sigma\sqrt{2T}}\right),
\]

\[
1-F(x,T)
\sim \frac{x}{\sigma}\sqrt{\frac{2}{\pi}}\,T^{-1/2},
\qquad
f(x,T)\sim\frac{x}{\sigma\sqrt{2\pi}}\,T^{-3/2}.
\tag{21}
\]

首达仍几乎必然发生，但等待均值无限。固定的有限不应期不改变以下首项常数：

\[
\boxed{
M(T)\sim\frac{\sigma}{x}\sqrt{\frac{2T}{\pi}},
\qquad
J(T)\sim\frac{\sigma}{x\sqrt{2\pi T}},
\qquad
M(T)/T\to0.
}
\tag{22}
\]

可以直接由有限和证明 (22)，避免从均值渐近未经检查地求导。令

\[
a_0=\frac{x}{\sigma\sqrt2},\qquad y_n=\frac{n}{\sqrt T},
\qquad v_n=\frac{T}{T-(n-1)r_{\rm ref}}.
\]

在 \(y_n\) 的任意固定紧区间上，\(v_n\to1\) 一致成立。因此 (13) 除以 \(\sqrt T\) 的 Riemann 和趋于

\[
\int_0^\infty\operatorname{erfc}(a_0y)\,dy
=\frac{1}{a_0\sqrt\pi}.
\]

尾部可用 \(u_n\le T\) 导出的
\(F(nx,u_n)\le\operatorname{erfc}(a_0n/\sqrt T)\)
控制。

对流率，乘上 \(\sqrt T\) 后的求和项对应函数

\[
\frac{x}{\sigma\sqrt{2\pi}}\,
y\,v^{3/2}e^{-a_0^2y^2v}.
\]

当 \(\beta=a_0^2y^2\ge3/2\)、\(v\ge1\) 时，

\[
v^{3/2}e^{-\beta v}\le e^{-\beta}.
\]

这给出可积的统一尾部控制，故极限是

\[
\frac{x}{\sigma\sqrt{2\pi}}
 \int_0^\infty y e^{-a_0^2y^2}\,dy
=\frac{\sigma}{x\sqrt{2\pi}}.
\]

这也处理了靠近 \(u_n=0\) 时表面上的 \(u_n^{-3/2}\) 奇异性。

### 6.3 \(\mu>0\)：有缺陷更新与有限总事件数

设 \(p=e^{-2\mu x/\sigma^2}<1\)。每次重置后再次触界的概率均为 \(p\)，因此

\[
\Pr(N_\infty\ge n)=p^n,\qquad
\Pr(N_\infty=n)=(1-p)p^n,\quad n=0,1,\ldots,
\tag{23}
\]

\[
\boxed{
\mathbb E N_\infty
=\frac{p}{1-p}
=\frac{1}{e^{2\mu x/\sigma^2}-1}.
}
\tag{24}
\]

总脉冲数几乎处处有限；概率 \(1-p\) 的路径连第一次脉冲都不会发放。不应期改变事件时刻，却不改变最终事件总数。

\(M(T)\uparrow\mathbb E N_\infty\)，且 \(J(T)\to0\)。后一个结论可由 (17) 的密度级数证明：\(\|g\|_1=p<1\)，于是

\[
\|f_x*g^{*k}\|_\infty\le\|f_x\|_\infty p^k.
\]

每项在无穷远趋零，级数在上确界范数下一致收敛。不能把单次首达密度的指数尾率直接当成整个带延迟更新流的精确衰减率；多次循环和延迟会改变后者的主导尺度。

上述三种长期行为不与有限窗内对 \(\mu\) 的光滑性矛盾：长期极限在 \(\mu=0\) 附近并非一致。

## 7. 临界长尾与 theta 谱方法的准确连接

在 \(\mu=0\) 时，记 \(\kappa=x\sqrt2/\sigma\)，则

\[
\varphi_x(s)=e^{-\kappa\sqrt s},
\qquad
\widetilde J(s)
=\frac{e^{-\kappa\sqrt s}}
 {1-e^{-r_{\rm ref}s-\kappa\sqrt s}}
\sim\frac{1}{\kappa\sqrt s}
\quad(s\downarrow0).
\tag{25}
\]

半阶核具有正指数谱表示

\[
k_{1/2}(t)=\frac{1}{\sqrt{\pi t}}
=\frac{1}{\pi}\int_0^\infty
 \lambda^{-1/2}e^{-\lambda t}\,d\lambda,
\qquad t>0.
\tag{26}
\]

因此 \(J(t)\sim k_{1/2}(t)/\kappa\)。这为仓库 theta 方法关注的半阶长尾提供了一个具体来源。但必须区分：

- 单次等待的生存尾是 \(t^{-1/2}\)；
- 单次首达密度是 \(t^{-3/2}\)；
- 临界 reset 更新流的长期密度是 \(t^{-1/2}\)。

这三者不是可互换的同一函数。特别是完整 \(J(t)\) 满足 \(J(0)=0\)，随后在小正时间上升；任意非零的正权重衰减指数混合在 \(t>0\) 上非增。因此完整的 \(J\) 一般不可能直接等于这样的正谱混合。theta 正谱技术可以用于明确分离的长尾项、声明过的近似窗口或另行证明适用的组合核，不能仅凭 (22) 就给完整 \(J\) 套全时间正谱结论。

\(k_{1/2}\) 在无穷远不属于 \(L^1\)。若用固定有限个 \(\lambda_j>0\) 的正指数近似，则该有限模型具有有限 DC 增益和指数最终衰减，不能在整个无限时间轴上保持对半阶尾的统一相对精度。取极低谱率极限时，之前有限谱的记忆增益与收缩常数也需要重新检查。这里不把已冻结三模态闭环模型改称对 (26) 的全时间逼近。

## 8. 解析导数与期望计数的严格单调性

利用 (8) 的 Gaussian 恒等式

\[
\phi(A)=e^{-2\mu a/\sigma^2}\phi(B),
\tag{27}
\]

两个正态 CDF 对漂移的密度项正好抵消，得到

\[
\boxed{
F_\mu(a,u)
=-\frac{2a}{\sigma^2}G<0
\quad(a,u,\sigma>0).
}
\tag{28}
\]

其余一阶导数为

\[
F_a=-\frac{2\phi(A)}{\sigma\sqrt u}
      -\frac{2\mu}{\sigma^2}G,
\]

\[
F_\sigma=\frac{2a\phi(A)}{\sigma^2\sqrt u}
           +\frac{4\mu a}{\sigma^3}G,
\qquad F_u=f.
\tag{29}
\]

在 \(u\le0\) 使用前述平坦零延拓。在任意有限窗，链式法则给出

\[
M_x=\sum_n nF_a(nx,u_n),\quad
M_\mu=\sum_n F_\mu(nx,u_n),\quad
M_\sigma=\sum_n F_\sigma(nx,u_n),
\]

\[
M_{r_{\rm ref}}=-\sum_n(n-1)f(nx,u_n),\qquad
M_T=J(T).
\tag{30}
\]

由于 \(T>0\) 时第一项严格为负，

\[
M_\mu<0.
\tag{31}
\]

当 \(T\le r_{\rm ref}\) 时 \(M_{r_{\rm ref}}=0\)，因为窗内只有第一次事件有机会发生；当 \(T>r_{\rm ref}\) 时该导数严格为负。\(M_\sigma\) 一般没有统一符号。

### 8.1 不能把计数的单调性移给流率

由 (10)，

\[
\partial_\mu f(a,u)
=-\frac{a+\mu u}{\sigma^2}f(a,u).
\tag{32}
\]

当 \(T\le r_{\rm ref}\) 时只有首项，故

\[
J_\mu(T)
=-\frac{x+\mu T}{\sigma^2}J(T).
\tag{33}
\]

这个导数在 \(\mu=-x/T\) 两侧改变符号。下面的唯一单调反解定理针对期望计数 \(M\)，不能未经新证明用于目标流率 \(J\)。

### 8.2 可逆期望读出的可达区间

对固定 \(x,\sigma,r_{\rm ref},T>0\)，

\[
\lim_{\mu\to+\infty}M(T;\mu)=0,\qquad
\lim_{\mu\to-\infty}M(T;\mu)
=K=\lceil T/r_{\rm ref}\rceil.
\tag{34}
\]

第一式可由 \(\Phi(A)\to0\)、\(0\le G\le e^{-2\mu a/\sigma^2}\to0\) 得到。第二式中每个活跃项均有 \(\Phi(A)\to1\)，结合 \(F\le1\) 即得；有效时间为零的项一直保持零，不随漂移极限改变。

因此 \(\mu\mapsto M(T;\mu)\) 是从 \(\mathbb R\) 到 \((0,K)\) 的光滑严格递减双射。对任何

\[
m^*\in(0,K)
\]

存在唯一有限 \(\mu^*\) 使 \(M(T;\mu^*)=m^*\)。可以用仅调用函数值的单调括区间与二分方法求解。此处是可唯一求解的标量逆问题，不是已经给出一个初等函数形式的闭式逆。

目标 0 或 \(K\) 只能由无限漂移极限达到；区间外不可达。若漂移本身受限于 \([\mu_{\min},\mu_{\max}]\)，可达区间变为

\[
[M(T;\mu_{\max}),M(T;\mu_{\min})].
\]

在整数 \(T/r_{\rm ref}\) 处，上端点 \(K\) 的极限变化与有限 \(\mu\) 下的平坦光滑并不冲突，因为 \(\mu\to-\infty\) 的极限在那里不一致。

隐函数导数为

\[
\frac{d\mu^*}{dm^*}=\frac{1}{M_\mu(T;\mu^*)}<0.
\tag{35}
\]

当 \(|M_\mu|\) 很小时，反解会病态，尤其接近极端目标时；严格单调不提供统一的浮点条件数或误差包络。

## 9. 固定特征下的直接漂移权重编程

设给定有限批次，每行的 \(x_i,\sigma_i,r_i,T_i\) 已固定，所需期望计数目标 \(m_i^*\) 均处于各自可达开区间。先逐行求得唯一漂移 \(\mu_i^*\)。

再明确选择一个冻结的特征矩阵 \(A\)，其列可包含固定 Call/first-hit 特征及常数偏置列，并采用线性漂移参数化

\[
\boldsymbol\mu=A w.
\tag{36}
\]

相对父权重 \(w_0\)，记 \(d=\boldsymbol\mu^*-Aw_0\)。则：

\[
\exists\,\Delta w:\ A\Delta w=d
\quad\Longleftrightarrow\quad d\in\operatorname{range}(A).
\tag{37}
\]

若可达，\(\Delta w=A^+d\) 给出最小 Euclidean 范数改动。它在精确实数下同时命中这批期望计数目标；若不可达，最小二乘残差不等于零，不能继续称为精确编程。

若还要求保护旧线性读出

\[
K_{\rm protect}\Delta w=0,
\]

取 \(Z\) 为 \(\ker K_{\rm protect}\) 的标准正交基，则

\[
d\in\operatorname{range}(AZ)
\tag{38}
\]

是受保护编辑的精确可达条件，最小范数解可写为

\[
\Delta w=Z(AZ)^+d.
\tag{39}
\]

独立保留约束会压缩可达空间。既有某一缓存矩阵的满行秩证明不能自动移用于新特征矩阵 \(A\)；方差、范数、系数盒域等额外约束也需要单独检查。

若 PFT 方法指定一个固定正定代价度量 \(G_w\)，可以在固定坐标变换 \(\Delta w=G_w^{-1/2}v\) 后做同样的受约束线性代数；这只是一个定义明确的编辑代价与可达性问题，并不允许把任意知识声明直接转成可实现权重。

这条路线是实际的参数拟合/训练方法：标量根求解、函数值评估、矩阵分解及参数写入都必须计费与记账。只能在实际未调用时报告 BP 或梯度下降次数为零；不能据此报告“没有数据学习”或“训练成本为零”。它也没有证明泛化、全参数网络最优、编辑规模无限，或优于同支持的梯度训练。

还有一个必须保持的建模选择：若 \(\mu\) 是独立的神经漂移控制量，(36) 可与冻结金融边界特征并存；若坚持 \(\mu\) 的每次改变都来自金融 \(r_f,\delta,\sigma_f\) 的联动变化，则金融边界、权益特征和 \(x\) 可能一起改变，固定 \(x,\sigma,A\) 的单调逆问题不再等于整个编辑问题。此时应重新推导联动约束，而不能沿用 (37) 的结论。

## 10. 与 HX 自由边界及双通道特征的关系

He–Xiong 的 JF 2012 模型采用风险中性基本面过程

\[
dV_t/V_t=(r_f-\delta)\,dt+\sigma_f\,dW_t.
\]

在固定默认边界 \(B>0\) 上，令 \(X=\log(V/B)\)，则

\[
dX_t=\left(r_f-\delta-\frac{\sigma_f^2}{2}\right)dt
+\sigma_f\,dW_t,
\qquad
x=\log(V_{\rm reset}/B)>0.
\tag{40}
\]

这是 [3] 的基本面与对数坐标结构在本稿中的数学对接。原论文的权益定价方程包含股息、债务 rollover 收支和贴现，边界由价值匹配与平滑贴合确定；默认之后的神经重置与不应期是本稿另行指定的规则，并非从论文自动推出。

可将冻结权益值 \(E(B e^x)\) 和某个明确期限下的 \(F(x,h)\) 作为双通道特征。权益不能直接改称标准 vanilla call，未贴现的首达概率也不是 put 价格。把两个特征称为 Call/Put 通道只是接口命名；它们如何影响神经漂移、输入或反馈仍须写出具体动力学。固定首达风险特征也不自动等于带多次 reset 后的更新计数或闭环真实风险。

若金融时间与神经时间采用 \(t_f=c\,t_n\)，则

\[
\mu_n=c\mu_f,\qquad \sigma_n=\sqrt c\,\sigma_f.
\tag{41}
\]

该换算必须明示。它不构成生理时间或神经数据的校准证据。

若边界在某个非退化平滑分支上由

\[
H(B,\theta)=0,\qquad H_B\ne0
\]

隐式定义，则 \(B_\theta=-H_\theta/H_B\)。在窗内固定参数、\(x>0\) 的前提下，可以组合

\[
M_\theta
=M_x\left(\frac{(V_{\rm reset})_\theta}{V_{\rm reset}}
          -\frac{B_\theta}{B}\right)
+M_\mu\mu_\theta+M_\sigma\sigma_\theta
+M_{r_{\rm ref}}(r_{\rm ref})_\theta+M_TT_\theta.
\tag{42}
\]

这说明一个可微自由边界如何进入期望读出的链式导数。它不覆盖 \(H_B=0\)、边界分支切换、reset 落在边界上或任意移动边界反馈。若 \(B=B(t)\)，对数坐标还多出 \(-d\log B(t)/dt\) 项；只有额外满足常系数与重置一致性条件时才能重新归入本文模型。

## 11. 哪些推广保留 IID，哪些公式不能照搬

### 11.1 自治位置漂移：可保留 IID，但一般失去距离可加

对于

\[
dX_t=b(X_t)\,dt+\sigma(X_t)\,dW_t
\]

这样的固定自治扩散，只要过程具有所需的强 Markov 性，并且每次都把全部相关状态重置到同一个 \(x\)，各周期仍可独立同分布。不能笼统地说“漂移依赖状态就一定破坏 IID”。

但通常没有 \(\varphi_x^n=\varphi_{nx}\)。这时仍可使用周期卷积和一般更新方程，不能把第 \(n\) 次脉冲概率简化成同一首达函数在距离 \(nx\) 处的值。

### 11.2 日历输入、跨 cell 与未重置记忆

若漂移依赖日历时间输入、其他 cell 状态或未重置的记忆变量，下一周期开始时的环境一般不同。此时周期律可能取决于开始时间、条件状态和历史，普通同分布独立更新通常不再成立。应保留所需增强状态，采用条件更新、年龄/密度方程或相应 Volterra 表述。

把系数在一个窗内冻结是一种可声明的局部模型或离散近似；不能仅凭局部常系数公式就宣称连续反馈网络被精确求解。原金融测度、抽样随机系统、总体密度闭环和确定可微读出也需要分别定义。

### 11.3 跨观察窗不能丢掉初态

(11) 从活动 reset 位置开始。如果初始活动距离为 \(a_0>0\)，随后每次重置距离为 \(x\)，在同一常系数条件下可改为

\[
\Pr(N_T\ge n)
=F\!\left(a_0+(n-1)x,\;T-(n-1)r_{\rm ref}\right).
\tag{43}
\]

如果初始处于不应期，剩余时间为 \(d_0\ge0\)，结束后回到 \(x\)，则

\[
\Pr(N_T\ge n)
=F\!\left(nx,\;T-d_0-(n-1)r_{\rm ref}\right).
\tag{44}
\]

一般初始分布须对活动距离和剩余不应期混合。不能将任意切出的训练窗口都擅自重新设成确定的 reset 初态。

## 12. 数值实现的检查点与本稿结论边界

解析公式并不自动保证稳定的 binary64 求值。例如 \(\mu<0\) 时，(8) 的 \(G\) 可以出现极大指数乘极小 CDF。恒等改写

\[
G=\phi(A)\sqrt{\frac{\pi}{2}}\,
  \operatorname{erfcx}\!\left(-\frac B{\sqrt2}\right)
\tag{45}
\]

在该负漂移尾部可避免这类乘积；其他参数区间仍需按数值域选择稳定表示。应保留必要的 log 值与有符号导数表示，而不是把下溢后的零解释成数学上没有梯度。

在边缘处应对所存输入的 \(T-(n-1)r_{\rm ref}\) 符号作一致判断。精确有理表示可用于决定分支，但不能把这个分支判断升级为 CDF、密度和反向导数的严格浮点包络。标量单调求根若需可验证的参数括区间，还应另行约束函数评估误差与终止条件；仅凭库函数返回值和理论单调性不足以给出严格区间保证。

本稿闭合的是一个受限成分的实数数学合同：真实首达、固定不应期、固定 reset、有限更新和光滑期望读出，以及冻结特征下的条件性直接漂移编程。它没有更改现有三态闭环、Torch 固定网格、WSP 语音编辑或 theta 资格的源码/协议；没有运行新训练臂；也不把上述命题当作全模态大模型、通用 hepta cell、任意闭环 BP 或整体架构优越性的实验结论。

## 附录 A：流率的一阶导数

在 \(a,u,\sigma>0\) 上，可先用

\[
\partial_a\log f=\frac1a-\frac{a+\mu u}{\sigma^2u},
\qquad
\partial_\mu\log f=-\frac{a+\mu u}{\sigma^2},
\]

\[
\partial_\sigma\log f
=-\frac1\sigma+\frac{(a+\mu u)^2}{\sigma^3u},
\qquad
\partial_u\log f
=-\frac{3}{2u}+\frac{a^2}{2\sigma^2u^2}
-\frac{\mu^2}{2\sigma^2}
\tag{46}
\]

构造 \(f\) 的导数，再对有限和作链式求导：

\[
J_x=\sum_n n f_a,\quad
J_\mu=\sum_n f_\mu,\quad
J_\sigma=\sum_n f_\sigma,\quad
J_{r_{\rm ref}}=-\sum_n(n-1)f_u,\quad
J_T=\sum_n f_u.
\tag{47}
\]

所有项均在 \((a,u)=(nx,u_n)\) 评价，并在非正 \(u_n\) 平坦置零。实际代码不能直接把已经下溢的 \(f=0\) 与可能溢出的 log 导数相乘而产生 \(0\times\infty\)；这是独立的数值实现检查点。

## 文献与仓库衔接

1. B. Pietras, N. Gallice, T. Schwalger, “Low-dimensional firing-rate dynamics for populations of renewal-type spiking neurons,” Physical Review E 102, 022407 (2020). [DOI](https://doi.org/10.1103/PhysRevE.102.022407)；[作者公开原文](https://page.math.tu-berlin.de/~schwalge/assets/docs/2020_Pietras_Gallice_Schwalger.pdf)。相关位置：IV.C、IV.C.1、附录 D。用于确认 Brownian/PIF 与更新描述的已有背景；本文 (11)–(47) 的具体约定、推导及范围在正文展开。
2. W. Gerstner 等，Neuronal Dynamics，作者在线版：[14.1 Population activity equations](https://neuronaldynamics.epfl.ch/online/Ch14.S1.html)。相关位置：14.1.1 的 reset、初始/历史信息和不应期约定；它也讨论了加入适应状态后的限制。
3. Z. He and W. Xiong, “Rollover Risk and Credit Risk,” The Journal of Finance 67(2), 391–430 (2012). [作者公开原文](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf)。相关位置：式 (1)、式 (9)、式 (11)、Appendix (A1)–(A2)。本文没有把该论文与 Dynamic Debt Runs 混为同一模型。
4. 仓库已有 [CLOSED_LOOP_THEORY_REVIEW.zh.md](CLOSED_LOOP_THEORY_REVIEW.zh.md) 与 [WSP_EXACT_SLAB_SOLUTION.zh.md](WSP_EXACT_SLAB_SOLUTION.zh.md) 分别讨论已选有限闭环模型与固定特征编辑可达性。本文只把相同的明确范围和线性可达约束用于新的首达成分，没有重写这些已冻结结果。
