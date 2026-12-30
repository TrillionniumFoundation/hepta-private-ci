# 确定时变漂移下的首达、更新与人口反馈

状态：独立理论稿；未执行数值实验、拟合、训练或资格运行，未修改已有 renewal 源码、协议和结果，未推送远端。

本文承接 [RENEWAL_FREE_BOUNDARY.zh.md](RENEWAL_FREE_BOUNDARY.zh.md) 的固定 reset 与不应期，改用确定时间输入 \(\mu(t)\)。首达核依赖出发和命中的两个日历时刻，不采用恒漂移的 \(F(nx,T-(n-1)r)\) 距离可加公式。

本文证明外给漂移的首达与更新定义、有限窗读出的可微性，以及明确选择的因果滤波确定人口反馈的存在唯一性与参数可微性。它们不是有限随机 cell 的精确边际闭合，也不是已执行的算法。首达 Volterra、非平稳 renewal 与 Girsanov 均为已有方法 [1]–[4]，本稿只明确当前模型的合同与推导。

## 1. 固定合同与非自治状态

固定有限 \(T>0\) 及 \(x,\sigma,r>0\)。主模型用确定 \(\mu\in C^1([0,T])\)。期望与测度定理只需 \(\mu\in L^2\)，连续首达密度定理只需 \(\mu\in C\)；这些弱条件不被误写成任意时间正则性。

从日历时刻 \(s\) 活动 reset 后，首次触界前

\[
X_t=x+\int_s^t\mu(u)\,du+\sigma(W_t-W_s).
\tag{1}
\]

命中零发放一次脉冲，严格等待 \(r\) 再回到 \(x\)。初态在 0 时刻已活动，首次脉冲前没有不应期。活动时保留位置，不应期内保留剩余时间；加入日历时间后是非自治 Markov 状态。确定恢复不能换成指数恢复。

事件时刻几乎处处满足

\[
S_1>0,\quad S_{n+1}>S_n+r,\quad
0\le N_T\le K_T:=\lceil T/r\rceil.
\tag{2}
\]

任意长度 \(\delta<r\) 的区间，每条路径至多新增一次事件，无须该段从 reset 开始；整数 \(T/r\) 没有额外边缘事件。释放时刻之后的 Brownian 增量独立于此前，但未来漂移依赖释放时刻，周期一般不再独立同分布。未重置的适应或记忆变量必须另入状态。

## 2. 两时刻首达核与 Volterra 方程

令

\[
m_\mu(s,t)=\int_s^t\mu(u)\,du,\qquad
F_\mu(s,t)=\Pr(\tau_{s,x}\le t),
\quad \tau_{s,x}=\inf\{u\ge s:X_u=0\}.
\tag{3}
\]

对 \(t\le s\) 取零，有密度时记 \(f_\mu(s,t)=\partial_tF_\mu(s,t)\)。不能把 \(\mu(t)\) 或平均漂移代入恒漂移公式：终点分布不能决定整个穿越事件。

### 2.1 强 Markov 分解

考虑命中后仍继续的自由过程。其终点在零以下的概率为

\[
P_\mu(s,t)=
\Phi\!\left(-\frac{x+m_\mu(s,t)}{\sigma\sqrt{t-s}}\right).
\tag{4}
\]

终点在零以下的路径必已触界；对首次触界时刻 \(v\) 条件化：

\[
P_\mu(s,t)=\int_s^t k_\mu(v,t)F_\mu(s,dv),
\quad
k_\mu(v,t)=\Phi\!\left(-\frac{m_\mu(v,t)}
{\sigma\sqrt{t-v}}\right),\quad k_\mu(t,t)=1/2.
\tag{5}
\]

这是既有 first-passage/Volterra 分解 [1]，在此直接由终点事件推得。核包含所有 \(m_\mu(v,t)\)，不只包含 \(m_\mu(s,t)\)。

### 2.2 先取得 \(L^1\) 密度，再提升连续性

对固定 \(s,T\)，确定 \(L^2\) 漂移的路径律由 Girsanov 与零漂移路径律等价。零漂移首达时刻有 Lebesgue 密度，因此 \(F_\mu(s,\cdot)\) 先有一个 \(L^1\) 密度。

若 \(\mu\) 连续，令 \(u=t-v\)，

\[
\partial_t k_\mu(v,t)=
\phi\!\left(\frac{m_\mu(v,t)}{\sigma\sqrt u}\right)
\left[\frac{m_\mu(v,t)}{2\sigma u^{3/2}}
-\frac{\mu(t)}{\sigma\sqrt u}\right].
\]

把 \(k_\mu=1/2+(k_\mu-1/2)\) 代入 (5)。后者的导数受常数乘 \(u^{-1/2}\) 控制，与 \(L^1\) 密度的卷积可积；Fubini 允许几乎处处微分。于是

\[
\boxed{
f_\mu(s,t)=g_\mu(s,t)+
\int_s^t\ell_\mu(v,t)f_\mu(s,v)\,dv,
}
\tag{6}
\]

\[
g_\mu(s,t)=
\left[\frac{x+m_\mu(s,t)}{t-s}-2\mu(t)\right]
\frac{\phi\!\left(\frac{x+m_\mu(s,t)}
{\sigma\sqrt{t-s}}\right)}{\sigma\sqrt{t-s}},
\tag{7}
\]

\[
\ell_\mu(v,t)=
\left[2\mu(t)-\frac{m_\mu(v,t)}{t-v}\right]
\frac{\phi\!\left(\frac{m_\mu(v,t)}
{\sigma\sqrt{t-v}}\right)}{\sigma\sqrt{t-v}}.
\tag{8}
\]

当 \(\|\mu\|_\infty\le M\)，

\[
|\ell_\mu(v,t)|\le C_M(t-v)^{-1/2},
\qquad C_M=\frac{3M}{\sigma\sqrt{2\pi}}.
\tag{9}
\]

固定 \(x>0\) 使 (7) 的 Gaussian 因子在对角压倒所有负幂，故 \(g_\mu(s,s)=0\) 给出连续延拓。令 \(\mathcal V_\mu\) 为 (6) 的积分算子，其连续函数及对应 \(L^1\) 迭代范数均满足

\[
\|\mathcal V_\mu^n\|\le
\frac{(C_M\sqrt\pi)^nT^{n/2}}{\Gamma(n/2+1)}.
\tag{10}
\]

该界的级数有限，且随 \(n\) 趋零。因此
\(f_\mu=\sum_{n\ge0}\mathcal V_\mu^n g_\mu\)
在连续函数空间收敛并唯一解出 (6)。\(L^1\) 中的唯一性将它与实际首达密度识别。故 \(f_\mu\ge0\)，尽管源项 \(g_\mu\) 不必非负。

核空间须准确：\(\ell_\mu\) 本身不在闭三角域普通连续空间中；连续的是 \(\sqrt{t-v}\ell_\mu(v,t)\)，对角值为 \(\mu(t)/(\sigma\sqrt{2\pi})\)。也可直接使用 \(\mu\mapsto\mathcal V_\mu\) 的有界算子表述。

## 3. 完整更新的有限和

第 \(n\) 次事件的密度满足

\[
j_1(t)=f_\mu(0,t),\qquad
j_{n+1}(t)=\int_0^{t-r}j_n(s)f_\mu(s+r,t)\,ds.
\tag{11}
\]

\(t\le r\) 时积分为零。定义
\((\mathcal R_\mu v)(t)=\int_0^{t-r}f_\mu(s+r,t)v(s)\,ds\)。
每次施加它至少向后移动支持 \(r\)，所以
\(\mathcal R_\mu^{K_T}=0\)；整数边缘的剩余积分域仍为零测集。于是

\[
\boxed{
J_\mu(t)=\sum_{n=1}^{K_T}j_n(t)
=(I-\mathcal R_\mu)^{-1}f_\mu(0,t)
=\sum_{k=0}^{K_T-1}\mathcal R_\mu^k f_\mu(0,t),
}
\tag{12}
\]

\[
J_\mu(t)=f_\mu(0,t)+\int_0^{t-r}
J_\mu(s)f_\mu(s+r,t)\,ds,\qquad
M_\mu(t)=\int_0^tJ_\mu(u)\,du,
\tag{13}
\]

\[
\Pr(N_t\ge n)=\int_0^t j_n(u)\,du.
\tag{14}
\]

有限 Neumann 和来自不应期，不是距离可加。它保留历次事件时刻对下一活动区间输入的作用，每项仍可能需要历史积分。对外给 \(\mu\)，(13) 对 \(J_\mu\) 线性；对 \(\mu\) 一般非线性。

## 4. 年龄、活动密度和归一化

### 4.1 与事件律等价的年龄表示

记 \(S_\mu(s,t)=1-F_\mu(s,t)\)。有限窗的有界漂移下它严格为正：若 \(\|\mu\|_\infty\le M\)，一次活动的逐路径比较可用恒漂移 \(-M\) 在时长 \(T\) 的生存概率给出正下界。故定义

\[
h_\mu(s,t)=f_\mu(s,t)/S_\mu(s,t).
\tag{15}
\]

年龄 \(a\) 表示距上次事件的时间，对有质量的状态范围，

\[
\lambda_\mu(t,a)=
\begin{cases}
0,&0\le a\le r,\\
h_\mu(t-a+r,t),&a>r.
\end{cases}
\tag{16}
\]

用“上次事件在 \(-r\)”的形式初始标签编码活动 reset，即 \(n(a,0)=\delta_r(a)\)，但不将标签计入事件。年龄方程为

\[
\partial_tn+\partial_an=-\lambda_\mu n,\qquad
n(0,t)=J_\mu(t)=\int_0^\infty\lambda_\mu(t,a)n(a,t)\,da.
\tag{17}
\]

它与脉冲时序分布等价，采用只观察事件历史的条件信息；不声称在已经观察实际位置 \(X_t\) 的更大过滤族中，hazard 仍只依赖年龄。

### 4.2 初始 cohort 与守恒

一次事件 \(s\) 后直到 \(t\) 未再次发放的概率为

\[
S_{\rm after}(s,t)=
\begin{cases}1,&t\le s+r,\\S_\mu(s+r,t),&t>s+r.\end{cases}
\]

路径或尚无事件，或有唯一的最后事件，因此

\[
\boxed{1=S_\mu(0,t)+
\int_0^tS_{\rm after}(s,t)J_\mu(s)\,ds.}
\tag{18}
\]

这个初始项固定正确归一化；对 (18) 求导得到 (13)。

令活动密度为 \(\rho(y,t)\)、\(y>0\)，不应期年龄密度为 \(q(a,t)\)、\(0<a<r\)，\(D=\sigma^2/2\)。弱密度方程为

\[
\partial_t\rho=-\mu(t)\partial_y\rho+
D\partial_{yy}\rho+q(r-,t)\delta_x,\quad \rho(0,t)=0,
\]

\[
\partial_tq+\partial_aq=0,\qquad q(0,t)=J_\mu(t).
\tag{19}
\]

初态为活动质量 \(\delta_x\) 与零恢复质量；负时间取零后，\(q(r-,t)=J_\mu(t-r)\)。存在经典边界通量迹时，
\(J_\mu(t)=D\partial_y\rho(0+,t)\)。
更基本的定义始终是 (11)–(13)；通量式不用于跳过边界迹正则性。连续时间系数和非退化常扩散下，(19) 可用 killed 转移核与重置注入构成弱解。

活动质量的 \(-J+q(r-)\) 与恢复质量的 \(J-q(r-)\) 抵消，总质量为 1，不需重新归一化。跨窗口必须保留位置/年龄分布，不能把每个新窗都设为确定 reset。

## 5. 有限窗期望的 Fréchet 导数

### 5.1 固定路径泛函与全日历 Girsanov

在参考 Wiener 空间固定 \(x,\sigma,r\)，将零漂移触界/reset 规则作用于同一连续坐标路径 \(W\)，得到可测的 \(N_t(W)\) 及随机事件核

\[
\mathcal E_W(A)=\sum_{S_n\le T}{\bf1}_{\{S_n\in A\}}.
\tag{20}
\]

路径规则本身不含待变 \(\mu\)。对确定 \(\mu\in L^2([0,T])\) 定义

\[
Z_\mu=\exp\!\left[
\int_0^T\frac{\mu(u)}{\sigma}\,dW_u
-\frac1{2\sigma^2}\int_0^T\mu(u)^2\,du
\right],\quad d\mathbb P_\mu=Z_\mu d\mathbb P_0.
\tag{21}
\]

确定平方可积 integrand 使它成为均值 1 的指数鞅。在新测度下
\(W_t^\mu=W_t-\int_0^t\mu(u)/\sigma\,du\)
是 Brownian 运动 [2]。路径规则在每个活动区间使用的
\(\sigma(W_t-W_s)\) 恰等于
\(m_\mu(s,t)+\sigma(W_t^\mu-W_s^\mu)\)。
不应期坐标增量仍存在于测度变换，但 reset 规则不使用它们；随机释放时刻仍为停止时刻。

所以全日历变换产生正确的时变 reset 模型，没有让不应期位置继续漂移。它未必是方差最小的 score 表示。

### 5.2 显式余项

在基点 \(\mu\)，令

\[
I_\eta=\frac1\sigma\int_0^T\eta(u)\,dW_u^\mu,\quad
a=\|\eta\|_2/\sigma,\quad
R_\eta=Z_{\mu+\eta}/Z_\mu=e^{I_\eta-a^2/2}.
\]

Gaussian 指数矩直接给出

\[
\mathbb E_\mu[(R_\eta-1-I_\eta)^2]
=e^{a^2}-1-a^2.
\tag{22}
\]

对任意固定有界泛函 \(\Psi\)，

\[
\left|\mathbb E_{\mu+\eta}\Psi-\mathbb E_\mu\Psi
-\mathbb E_\mu[\Psi I_\eta]\right|
\le\|\Psi\|_\infty\sqrt{e^{a^2}-1-a^2}
=O(\|\eta\|_2^2).
\tag{23}
\]

这是真正的 Fréchet 余项，不只是固定方向微分。导数连续性再由
\(\|R_\eta-1\|_2=\sqrt{e^{a^2}-1}\)
及 Gaussian 二阶矩得到，故映射为 \(C^1\)。

对计数，

\[
\boxed{
DM_\mu[h]=\mathbb E_\mu\!\left[
N_T\,\frac1\sigma\int_0^T h(u)\,dW_u^\mu\right].
}
\tag{24}
\]

score 均值为零。中心化 \(N_T\) 并用
\(\operatorname{Var}(N_T)\le K_T^2/4\)，得

\[
\boxed{|DM_\mu[h]|\le\frac{K_T}{2\sigma}\|h\|_2.}
\tag{25}
\]

计数的 (23) 余项系数也可改为 \(K_T/2\)，因为减去该常数不改变余项。沿输入线段积分，得

\[
|M_\mu(T)-M_\nu(T)|
\le\frac{K_T}{2\sigma}\|\mu-\nu\|_2.
\tag{26}
\]

这些界不随基点漂移大小增长，但不在 \(\sigma\to0\)、\(r\to0\)、\(T\to\infty\) 时一致。证明没有要求单条触界时刻可微。

## 6. 事件测度与因果滤波

按集合定义
\(\Xi_\mu(A)=\mathbb E_\mu[\mathcal E_W(A)]\)。
对带 score 的导数也按集合定义；可数可加性由
\(N_T|I_h|\) 可积和支配收敛得到。这里不假定原子随机测度作为 TV Banach 空间取值随机变量具有 Bochner 强可测性，也不使用这种 Bochner 期望。

采用总变差约定

\[
\|\nu\|_{\rm TV}
=\sup_{|g|\le1}\left|\int g\,d\nu\right|,
\tag{27}
\]

不再除以 2。由 \(|\int g\,d\mathcal E_W|\le K_T\)，对所有测试函数一致估计：

\[
D\Xi_\mu[h](A)=\mathbb E_\mu[\mathcal E_W(A)I_h],
\qquad
\boxed{\|D\Xi_\mu[h]\|_{\rm TV}
\le\frac{K_T}{\sigma}\|h\|_2,}
\tag{28}
\]

\[
\|\Xi_{\mu+\eta}-\Xi_\mu-D\Xi_\mu[\eta]\|_{\rm TV}
\le K_T\sqrt{e^{a^2}-1-a^2}.
\tag{29}
\]

故 \(L^2\) 漂移到有限事件测度为 \(C^1\)。这是对确定的期望测度证明 TV Fréchet 可微，不是随机原子测度在 TV 范数下逐路径可微。

对固定有界因果核
\(Y_\mu(t)=\int_{[0,t]}\psi(t,s)\Xi_\mu(ds)\)，有

\[
\sup_{t\le T}|DY_\mu[h](t)|
\le\frac{K_TB_T}{\sigma}\|h\|_2,\quad
B_T=\sup_{s\le t\le T}|\psi(t,s)|.
\tag{30}
\]

固定 \(t\) 只需 \([0,t]\) 的方向范数，因为未来 score 的条件期望为零。它不删除全局参数方向中的历史作用。

期望事件测度在有限窗绝对连续：零漂移 reset 有密度，Girsanov 保持所有零测事件。若卷积核满足
\(k\in C^1([0,T]),k(0)=0\)，则

\[
Y_\mu'(t)=\int_0^t k'(t-s)\Xi_\mu(ds)
\tag{31}
\]

连续，不必调用 \(J_\mu(t)\) 点值。绝对连续有限测度构成 TV 闭子空间，该滤波是到 \(C^1\) 的有界线性映射，故导数和余项亦适用于 \(C^1\) 读出范数。具体例子是 \(k(u)=u e^{-\lambda u}\)、\(\lambda>0\)。

这些是 score/似然比导数；不等于已实现低方差训练器，也不是逐路径穿过硬触界的 BP。

## 7. 瞬时密度导数：额外使用连续输入空间

TV 可微本身不能推出密度上确界可微。现固定 \(x,\sigma,r\)，取 \(\mu,h\in C([0,T])\)。记

\[
u=t-s,\quad \bar h(s,t)=u^{-1}\int_s^t h(v)\,dv,\quad
y=\frac{x+m_\mu(s,t)}{\sigma\sqrt u},\quad
a=\frac{x+m_\mu(s,t)}u-2\mu(t).
\]

由 (7)，

\[
\dot g_\mu[h](s,t)=
\frac{\phi(y)}{\sigma\sqrt u}
\left[\bar h(s,t)-2h(t)
-a\,y\,\frac{\sqrt u}{\sigma}\bar h(s,t)\right].
\tag{32}
\]

对 (8)，令 \(u=t-v\)、\(z=m_\mu(v,t)/(\sigma\sqrt u)\)、
\(b=2\mu(t)-m_\mu(v,t)/u\)，则

\[
\dot\ell_\mu[h](v,t)=
\frac{\phi(z)}{\sigma\sqrt u}
\left[2h(t)-\bar h(v,t)
-b\,z\,\frac{\sqrt u}{\sigma}\bar h(v,t)\right].
\tag{33}
\]

在 \(\|\mu\|_\infty\le M\) 的邻域，\(\sqrt u\,\ell_\mu\) 及其导数在闭三角域连续且统一有界；平均算子 \(\mu\mapsto m_\mu/u\) 的范数至多 1。固定 \(x>0\) 又使 \(g_\mu,\dot g_\mu\) 的对角延拓连续。相同估计控制 Fréchet 余项，故

\[
\mu\mapsto g_\mu\in C(\Delta_T),\qquad
\mu\mapsto\mathcal V_\mu\in\mathcal B(C(\Delta_T))
\]

均为 \(C^1\)，其中 \(\Delta_T=\{0\le s\le t\le T\}\)。由 (10) 的逆存在性及有界算子逆微分，

\[
\boxed{\dot f=\dot g+\mathcal V_\mu\dot f+
\dot{\mathcal V}_\mu[h]f_\mu}
\tag{34}
\]

唯一给出实际首达密度在 \(C(\Delta_T)\) 中的 Fréchet 导数。固定 \(r\) 时，

\[
(\dot{\mathcal R}_\mu[h]v)(t)
=\int_0^{t-r}\dot f[h](s+r,t)v(s)\,ds,
\]

\[
\boxed{
\dot J=(I-\mathcal R_\mu)^{-1}
[\dot f[h](0,\cdot)+\dot{\mathcal R}_\mu[h]J_\mu].
}
\tag{35}
\]

该强导数积分后与第 6 节的测度导数一致。

这是确定性积分方程定义，不是一般初等闭式，未实现稳定离散化或浮点包络。输入空间可微不同于日历时间任意阶可微；不能由 \(\mu\in C^1\) 就宣称所有输出对时间 \(C^\infty\)，本稿也未证明学习 \(r\) 的任意阶光滑。

## 8. 确定人口反馈的有限窗定理

### 8.1 明确选择模型

取有限个类型 \(i=1,\ldots,d\)，固定 \(x_i,\sigma_i,r_i>0\)。给定
\(a_i\in C^1([0,T])\)、有限实权重 \(W_{ij}\)，以及
\(k_{ij}\in C^1([0,T])\)、\(k_{ij}(0)=0\)。定义

\[
\boxed{
\mu_i(t)=a_i(t)+
\sum_jW_{ij}\int_0^t k_{ij}(t-s)\Xi_{\mu_j}(ds).
}
\tag{36}
\]

输入由其他类型的期望事件流产生，是确定人口/概率模型，不是把有限随机 cell 实际事件换成均值后仍声称其联合分布精确。

右侧记为 \(\Phi(\mu)\)，工作空间为 \(C([0,T];\mathbb R^d)\)，使用最大 cell 上确界范数。由第 6 节，\(\Phi\) 为 \(C^1\)，且输出属于 \(C^1\)。

### 8.2 全窗小增益

令 \(B_{ij,T}=\sup_{u\le T}|k_{ij}(u)|\)，
\(K_j(T)=\lceil T/r_j\rceil\)。则

\[
\|\Phi(\mu)-\Phi(\nu)\|_\infty
\le L_T\|\mu-\nu\|_\infty,
\]

\[
\boxed{
L_T=\max_i\sum_j
\frac{|W_{ij}|B_{ij,T}K_j(T)\sqrt T}{\sigma_j}.
}
\tag{37}
\]

若 \(L_T<1\)，Banach 定理给出全窗唯一解。这是保守充分条件。任意固定点均有

\[
\|\mu_i\|_\infty\le\|a_i\|_\infty+
\sum_j|W_{ij}|B_{ij,T}K_j(T),
\]

\[
\|\mu_i'\|_\infty\le\|a_i'\|_\infty+
\sum_j|W_{ij}|\|k_{ij}'\|_\infty K_j(T).
\tag{38}
\]

第二式利用 \(k_{ij}(0)=0\)，没有即时密度边界项。

### 8.3 逐段收缩不要求全窗权重很小

取已解前缀 \([0,t_0]\)，比较两个在此前缀完全相同的漂移延拓。新段长度
\(\delta<r_{\min}:=\min_jr_j\)。

后缀 Girsanov score 只含 \((t_0,t_0+\delta]\)。过去事件及其未来滤波贡献是前缀可测量，乘该 score 后期望为零，其分布也不受后缀输入改动。新段每条路径至多新增一次事件，因此 (28) 中 \(K_T\) 换为 1。局部延拓常数满足

\[
\boxed{
L_\delta\le
\max_i\sum_j
\frac{|W_{ij}|B_{ij,\delta}\sqrt\delta}{\sigma_j},
\quad B_{ij,\delta}=\sup_{u\le\delta}|k_{ij}(u)|.
}
\tag{39}
\]

由 \(k_{ij}(0)=0\)，只要

\[
\delta<r_{\min},\qquad
\delta^{3/2}\max_i\sum_j
\frac{|W_{ij}|\|k_{ij}'\|_\infty}{\sigma_j}<1,
\tag{40}
\]

就得到该段收缩。有限 \(W\) 与正 \(r_j,\sigma_j\) 总允许选出正 \(\delta\)。

首段从共同初态出发；以后保留前缀输入及由其确定的完整活动位置/年龄分布。在连续延拓空间逐段应用不动点定理，用有限段覆盖 \([0,T]\)，便得到 (36) 在任意有限窗的唯一连续解。由 (31)、(38) 和 \(a_i\in C^1\)，解实际为有界 \(C^1\)。

没有在新段重新 reset 所有 cell，也没有删掉旧事件贡献。“过去项不变”仅对同前缀、仅改未来漂移的比较成立，不适用于全局参数方向。

### 8.4 参数导数必须保留前缀切向

令 \(a(\theta),W(\theta)\) 共同 \(C^1\)，保持 \(x,\sigma,r,k\) 固定。对固定点 \(\mu_*\)，\(\eta=\partial_\theta\mu_*\) 满足

\[
\eta_i=\partial_\theta a_i+
\sum_j(\partial_\theta W_{ij})Y_{ij,\mu_{*,j}}+
\sum_jW_{ij}DY_{ij,\mu_{*,j}}[\eta_j].
\tag{41}
\]

若 \(L_T<1\)，

\[
\|\eta\|_\infty\le
\frac{\|\partial_\theta a+(\partial_\theta W)Y\|_\infty}
{1-L_T}.
\tag{42}
\]

若只有逐段条件，\(D_\mu\Phi\) 为因果有界算子，每段后缀对自身范数小于 1。方程 (41) 可逐段求解：此前已求切向作为下一段的非零已知 forcing 保留，自身后缀用收缩逆求解。有限段复合给出有界线性逆；在参数共同邻域固定足够小的分段，由隐函数定理或逐段微分得到固定点 \(C^1\) 参数依赖。

这不提供与段数无关的良好条件数，逐段放大可能累积；也未实现反向算法或离散误差控制。改变 \(r,\sigma,x\) 会改变固定路径泛函，不能套用 drift-only 的 Girsanov 导数。

## 9. 恒漂移的单调权重反解不能直接推广

单次活动中，若 \(\mu_-\le\mu_+\)，共享 Brownian 路径即可比较位置，所以较低漂移的首达不会更晚。但不同首达时刻改变哪些输入被不应期跳过，多次计数不能直接使用这个比较。

下面是存在性反例，不是数值实验。取 \(x=r=1,T=21/10\)，先考虑零噪声分段漂移：

| 日历区间 | \(\mu_+\) | \(\mu_-\) |
| --- | ---: | ---: |
| \([0,1/10]\) | \(-10/9\) | \(-10\) |
| \((1/10,1]\) | \(-10/9\) | \(-10/9\) |
| \((1,11/10]\) | \(0\) | \(0\) |
| \((11/10,19/10]\) | \(10\) | \(10\) |
| \((19/10,21/10]\) | \(-10\) | \(-10\) |

处处 \(\mu_-\le\mu_+\)。较低漂移在 \(1/10\) 发放，\(11/10\) 恢复后活动距离增长到 9，窗内无第二次事件，计数为 1。较高漂移在 \(9/10\) 发放，\(19/10\) 恢复后于 2 再次命中，计数为 2。

命中均横穿边界，且与窗末有正间隔。作对应常值端点延拓，用共同非负光滑 mollifier 平滑两漂移保持点态顺序；充分小的平滑保留计数和横穿性质，得到固定有界 \(C^\infty\) 漂移。

再固定这些光滑漂移，让共同正噪声趋零。共享 Brownian 路径下
\(\sup_{t\le T}|\sigma W_t|\to0\)；横穿与有限次 reset 的递归稳定性使计数分别趋于 1、2。计数始终不超过 3，有界收敛给出：存在足够小而严格正的共同 \(\sigma\)，仍满足

\[
\mathbb E_{\mu_-}N_T<\mathbb E_{\mu_+}N_T,
\qquad \mu_-\le\mu_+.
\tag{43}
\]

因此一般时变 reset 计数不具有恒漂移标量问题的点态反单调性。固定特征
\(\mu_\theta(t)=\sum_k\theta_k\varphi_k(t)\)
可以用 (24) 或 (34)–(35) 求合法输入导数；一般目标的可达性、唯一逆、保护约束和求解方法仍需独立研究，不能直接换成旧伪逆公式。

## 10. 临界半阶尾与一般时间漂移

恒零漂移在整个正半轴成立时，前稿已证

\[
1-F(0,t)\sim
\frac{x}{\sigma}\sqrt{\frac2\pi}\,t^{-1/2},
\qquad
J(t)\sim\frac{\sigma}{x\sqrt{2\pi t}}.
\tag{44}
\]

本稿有限窗的确定、有界、\(C^1\) 条件不能决定无限时间尾。两漂移可以在 \([0,T]\) 相同，此后平滑转为正常数、负常数或零，窗内统计相同而后续周期性质不同。

“长期平均漂移为零”本身也不能推出 (44) 的常数或幂次；需要对累计漂移、边界增长与更新环境给出额外条件和证明。本文不主张一般时变尾分类。

theta 半阶谱的直接连接仍限于已经证明的临界模型或声明的尾部近似。一般 \(f_\mu(s,t)\) 与 \(\mathcal R_\mu\) 没有时间平移不变性，不能压成单一卷积核并套 Laplace 商；完整流率也未被证明为正指数混合。

## 11. 随机有限 cell 与即时反馈的边界

- 若 \(\mu_i(t,\omega)\) 由有限个其他 cell 的实际事件驱动，输入与路径一般相关，不能条件化成任意确定漂移后忽略依赖。
- 未重置的适应、记忆和跨 cell 状态必须进入联合 Markov/历史描述，两时刻核通常不再独立闭合。
- 对未滤波反馈 \(\mu_i(t)=a_i(t)+\sum_jW_{ij}J_j(t)\)，测度 TV 界不提供瞬时密度上确界增益；第 8 节不能原样搬用。
- 适应性 Girsanov 或可处理另一联合路径合同，但须单独证明存在、唯一性、可微性与估计，本稿未完成。
- 人口固定点不是有限网络精确边际，这里没有证明粒子极限、传播混沌或有限规模误差。

## 12. 真正闭合与剩余项

| 对象 | 已证明/定义 | 未完成 |
| --- | --- | --- |
| 确定时变首达 | 两时刻核、弱奇异连续密度、唯一性 | 稳定求解器、严格浮点包络 |
| 不应期更新 | 有限 nilpotent Neumann 和、初态与守恒 | 有限状态近似确定恢复的误差 |
| 有限窗计数 | \(L^2\) Fréchet 导数、余项、Lipschitz 界 | 低方差估计与实际训练优势 |
| 事件测度/滤波 | TV 导数、因果滤波控制 | 未滤波即时反馈增益 |
| 瞬时密度输入导数 | 连续函数空间的 (34)–(35) | 已执行梯度、离散与舍入控制 |
| 确定人口反馈 | 全窗或逐段收缩、参数固定点导数 | 有限随机 cell 相关性闭合 |
| 时间输入权重编辑 | 合法导数、一般单调性反例 | 一般唯一逆与保护编辑 |
| 半阶尾 | 保留恒零漂移的已证范围 | 一般时变长期分类和全时间谱逼近 |

全部结论指声明函数空间的精确实数映射。本文不宣称已执行算法求值这些连续对象，不把浮点自动微分当成严格误差证书，不将理论 score 导数称为训练效率优势。

## 文献和静态核查

1. G. Peskir, “On Integral Equations Arising in the First-Passage Problem for Brownian Motion,” Journal of Integral Equations and Applications 14(4), 397–423 (2002). [DOI](https://doi.org/10.1216/JIEA/1181074930)；[作者机构记录与摘要](https://www.maphysto.dk/oldpages/publications/publ-328.html)。本文符号、弱奇异界和唯一性推导在正文自给。
2. I. V. Girsanov, “On Transforming a Certain Class of Stochastic Processes by Absolutely Continuous Substitution of Measures,” Theory of Probability & Its Applications 5(3), 285–301 (1960). [原始论文页面](https://doi.org/10.1137/1105027)。本文使用确定平方可积漂移特例，另证有界 reset 泛函的余项。
3. W. Gerstner 等，Neuronal Dynamics：[14.1 Population activity equations](https://neuronaldynamics.epfl.ch/online/Ch14.S1.html)。核对时变更新、初始归一化和适应状态限制，未用逃逸噪声示例替代 Brownian 首达。
4. B. Pietras, N. Gallice, T. Schwalger, “Low-dimensional firing-rate dynamics for populations of renewal-type spiking neurons,” Physical Review E 102, 022407 (2020). [DOI](https://doi.org/10.1103/PhysRevE.102.022407)；[作者原文](https://page.math.tu-berlin.de/~schwalge/assets/docs/2020_Pietras_Gallice_Schwalger.pdf)。人口模型按 (36) 声明，未将既有谱降阶当作本模型已完成算法。
5. [RENEWAL_FREE_BOUNDARY.zh.md](RENEWAL_FREE_BOUNDARY.zh.md)，本次起点 SHA256：0e72d26a470d917448e92b8c9122842a9f7a39a2657be7e0d71880c64d6ecd3c。恒漂移可加性和单调反解只在其原合同中使用。

repo_audit 独立静态核对了 Fortet/二类方程的符号、加权核空间与 \(\mathcal R^{K_T}=0\)；theta_weight_edit 独立核对了全日历 Girsanov、TV 约定、同前缀局部收缩及前缀参数切向保留。未运行数值程序或修改已冻结科学文件。
