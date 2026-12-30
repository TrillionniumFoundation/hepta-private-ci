# 两 cell 完整闭环切向的有限时间一阶误差界

**状态：独立数学推导，供 root 审查；未运行数值实验。** 本稿不修改已冻结的闭环理论稿、源码、协议、资格门或结果。比较对象是连续切向 ODE 与同一固定步数、同步旧状态指数 Euler 映射的**精确实数完整 Fréchet 切向**。证明不对状态误差上界求导，也不把普通 FP64 自动微分输出当作具有舍入包络的量。

## 1. 固定合同与方向

绑定 tools/hcsn/closed_loop_flow_20261230/ 的冻结文件：

| 对象 | SHA256 |
| --- | --- |
| model.py | cc6afa38a32c76f948568aaa923f6bb7adf4b71ae339c52e73494b5d1c4ba408 |
| cases.py | 7332e09500c1797bbfe5457b9d778e5cbd01df9abce33196d93882096300f4e8 |
| PROTOCOL.json，frozen=true | f80eb90b8588a99e7f32803054451d6e206c6043672fe0a8d4abd96e6c74e35f |
| 既有 CLOSED_LOOP_THEORY_REVIEW.zh.md | d0db0b6f0357ec0c9a9049dff926e0f0ca449f970763f8f5fde668f123ba9232 |

状态 \(X=(p,q)\)，其中 \(p_i\in\Delta_3\)，三个坐标为 near、far、recovery；\(q_{icm}\) 有两个 cell、两个通道和三个记忆模态。固定

\[
\lambda=(1/4,1,4),\quad w=(1/4,1/2,1/4),\quad
\beta=(1/16,-1/16),\quad c\in[0,1]^{3\times2}.
\]

金融特征表 \(c\) 的储存数值在这里定义为确定实系数；金融公式的构造误差不在本稿内。记

\[
y_{ic}=p_ic_{\cdot c},\quad m_{ic}=\sum_mw_mq_{icm},
\quad
z_i(t,X)=u_i(t)/4+\beta_i+\sum_{j,c}W_{ijc}y_{jc}
+\sum_{j,c}H_{ijc}m_{jc}.
\]

外部输入为 cases.py 的任一类：

\[
u(t)=(1/4,-1/4),\qquad
u(t)=(\tfrac12\sin t,\tfrac12\cos t).
\]

两者均满足 \(\|u\|_\infty\le1,\ \|u'\|_\infty\le1/2\)。离散格式使用 \(u(t_n)\) 的**精确实数左端点采样**；实际函数库和采样表的舍入另计。

令 \(s=\sigma(z)\)，转移率为 \(u_r=1+s/4,\ d=v=1+(1-s)/4,\ \nu=1\)。这里用 \(u_r\) 区别于外部输入 \(u(t)\)。生成元及连续方程是

\[
Q(z)=
\begin{pmatrix}
-u_r-d&u_r&d\\
v&-v&0\\
0&1&-1
\end{pmatrix},
\qquad
p_i'=p_iQ(z_i(t,X)),\quad q_{icm}'=-\lambda_mq_{icm}+y_{ic}.
\tag{1}
\]

基点位于

\[
\mathcal D=\Delta_3^2\times\prod_{i,c,m}[0,1/\lambda_m],
\qquad |W_{ijc}|\le1/16,\quad |H_{ijc}|\le1/32.
\tag{2}
\]

只对 \(p_0,q_0,W,H\) 求导。给定有限方向

\[
S_0=(\delta p_0,\delta q_0),\quad\delta W,\delta H,
\qquad \sum_r\delta p_{0,ir}=0\quad(i=0,1).
\tag{3}
\]

特征、外部输入及采样时刻、bias、谱、记忆权、\(T,N\) 不求导。每个概率切向行须零和。边界点上可以分析形式环境方向；要将其解释成可采用的约束参数族，还需检查该方向的可行半径。代码校验器、表示性及有理数位长门不属于可微映射。

采用

\[
\|S\|_\omega=
\max\left\{\max_i\|S_{p,i}\|_1,\
\max_{i,c,m}\lambda_m|S_{q,icm}|\right\}.
\tag{4}
\]

概率部分是 **L1，不除以 2**。由于零和，\(|S_{p,i}c_{\cdot c}|\le\frac12\|S_{p,i}\|_1\)。这里 \(1/2\) 是半振幅界，不是声称原始振幅至多 \(1/2\)。

数学格式可定义于任意 \(T>0,N\ge1\)。与现有入口绑定时，只取 \(0<T\le8,\ 1\le N\le256\)，\(h=T/N\)。下文没有额外的稳定性步长限制。

## 2. 显式定理

定义

\[
B=\max_i\sum_{j,c}
\left(|\delta W_{ijc}|+\frac{25}{16}|\delta H_{ijc}|\right),
\qquad K=\max\{\|S_0\|_\omega,B\}.
\tag{5}
\]

\(25/16=\sum_mw_m/\lambda_m\) 保留了完整记忆直流增益。设

\[
\gamma=\frac18,\quad a=\frac{41}{128},\quad\kappa=\frac{41}{1024},
\]

\[
\boxed{
C=\frac{27921}{327680}K+\frac{681}{2560}B,\qquad
R=\left(9+\frac{41}{512}\right)K+\frac14B.
}
\tag{6}
\]

令 \(S(t)\) 为 (1) 的完整切向，\(S_N\) 为以下同步映射的精确实数 Fréchet 切向，两者从同一 \(X_0,S_0\) 出发：

\[
p_{n+1,i}=p_{n,i}e^{hQ_{n,i}},\qquad
q_{n+1,icm}=e^{-\lambda_mh}q_{n,icm}
+\frac{1-e^{-\lambda_mh}}{\lambda_m}y_{n,ic}.
\tag{7}
\]

所有 \(Q_n,y_n\) 来自同一旧 \(p_n,q_n,u(t_n)\)。对 \(t\in[t_n,t_{n+1})\)，记 \(\tau_h(t)=t-t_n\)，并定义

\[
J_0(T,h)=\int_0^T e^{-\gamma(T-t)}\tau_h(t)\,dt,\qquad
J_1(T,h)=\int_0^T(T-t)e^{-\gamma(T-t)}\tau_h(t)\,dt.
\tag{8}
\]

则

\[
\boxed{
\|S(T)-S_N\|_\omega\le
\min\{2K,\ R J_0(T,h)+9C J_1(T,h)\}.
}
\tag{9}
\]

所有常数由声明域和本次 \(S_0,\delta W,\delta H,T,N\) 明确计算，不含未知解的导数上界。特别地，

\[
\boxed{
\|S(T)-S_N\|_\omega\le
h\left(\frac{RT}{2}+\frac{9CT^2}{4}\right).
}
\tag{10}
\]

这给出固定有限 \(T\) 的一阶切向误差界。\(K=0\) 时两切向都恒为零。

## 3. 独立增广系统证明

### 3.1 基本常数与零和齐次收缩

该有向三态生成元的瞬时零和 L1 收缩率为

\[
\alpha=\min\{u_r+v,\ d+\min(u_r,\nu),\ \nu\}=1.
\tag{11}
\]

所以对零和行向量 \(r\)，\(\|re^{tQ}\|_1\le e^{-t}\|r\|_1\)。近态退出率恒为 \(9/4\)，故 \(\|Q\|_\infty\le9/2\)。

由 \(\sigma'\le1/4\)、\(\max|\sigma''|=1/(6\sqrt3)\)，以及 \(Q\) 对 sigmoid 输出的线性矩阵行范数为 \(1/2\)，得到

\[
\|Q_z\|_\infty\le\frac18,\qquad
\|Q_{zz}\|_\infty\le\frac1{12\sqrt3}<\frac1{20}.
\tag{12}
\]

最后一个有理放宽由 \(400<432\) 得到，非数值拟合。

对同一时刻的两个域内状态，记 \(d_X=\|X-\widetilde X\|_\omega\)。用 (2)、半振幅和记忆权可得

\[
|z_i(X)-z_i(\widetilde X)|
\le\left[4\frac1{16}\frac12+
4\frac1{32}\frac{25}{16}\right]d_X
=a d_X.
\tag{13}
\]

故生成元反馈增益为 \(a/8=\kappa\)。完整 14 分量比较系统的概率行加权行积至多 \(-983/1024\)，记忆行归一后至多 \(-\lambda_m/2\le-1/8\)。对概率 L1 和记忆绝对值直接写 Dini 比较即可得：沿任何域内基轨道的齐次线性化传播子满足

\[
\|\mathcal U(t,s)V\|_\omega\le
e^{-\gamma(t-s)}\|V\|_\omega
\tag{14}
\]

对每个 \(V_p\) 行零和的方向成立。一般非零质量方向不在 (14) 内。

### 3.2 连续与离散切向的统一幅度界

固定基状态时，参数方向进入 logit 的项是

\[
b_i(X)=\sum_{j,c}\delta W_{ijc}y_{jc}
+\sum_{j,c}\delta H_{ijc}m_{jc}.
\]

由于 \(0\le y\le1,\ 0\le m\le25/16\)，有 \(|b_i|\le B\)，直接参数切向强迫的状态范数至多 \(G=B/8\)。因此

\[
\|S(t)\|_\omega\le
e^{-\gamma t}\|S_0\|_\omega+B(1-e^{-\gamma t})\le K.
\tag{15}
\]

对任意长度 \(r>0\) 的同步冻结映射，直接使用其 Fréchet 公式和 (11)，齐次状态切向的概率系数为
\(e^{-r}+\kappa(1-e^{-r})\)，记忆加权系数为
\((1+e^{-\lambda_mr})/2\)。共同上界是

\[
\rho(r)=\frac{1+e^{-r/4}}2.
\]

本步直接参数强迫仅进入概率更新，其 Duhamel 积分上界为 \(G(1-e^{-r})\)。故

\[
\|S^+\|_\omega\le
\rho(r)\|S^-\|_\omega+G(1-e^{-r}).
\tag{16}
\]

这里 \(H\delta q\) 已在齐次部分，\(\delta Hq\) 已在直接参数部分。本步记忆更新使用旧读出，所以它没有额外的本步直接参数项。恒等式

\[
\frac{1-e^{-r}}{1-\rho(r)}
=2(1+e^{-r/4}+e^{-r/2}+e^{-3r/4})\le8
\tag{17}
\]

说明 \(\|S^-\|_\omega\le K,\ B\le K\) 蕴含 \(\|S^+\|_\omega\le K\)。此结论对每个整步端点以及每个步内冻结插值都成立。由此连续与离散切向的差也至多 \(2K\)。

### 3.3 冻结状态与完整切向的连续插值

在第 \(n\) 步，\(0\le\tau\le h\)，定义

\[
\bar p_i(t_n+\tau)=p_{n,i}e^{\tau Q_{n,i}},\qquad
\bar q_{icm}(t_n+\tau)=e^{-\lambda_m\tau}q_{n,icm}
+\frac{1-e^{-\lambda_m\tau}}{\lambda_m}y_{n,ic}.
\tag{18}
\]

该插值全程在 \(\mathcal D\)，跨步连续、分段光滑，其端点就是 (7)。对 (18) 本身求 Fréchet 导数，得到

\[
\bar S_{p,i}'=\bar S_{p,i}Q_{n,i}+\bar p_iL_{n,i},
\qquad
\bar S_{q,icm}'=-\lambda_m\bar S_{q,icm}
+S_{p,n,i}c_{\cdot c},
\tag{19}
\]

\[
L_{n,i}=Q_z(z_{n,i})\zeta_{n,i},\qquad
\zeta_n=W(S_{p,n}c)+H\sum_mw_mS_{q,n,m}
+\delta W\,y_n+\delta H\,m_n.
\tag{20}
\]

四个项全部来自同一旧增广状态。尤其没有遗漏记忆反馈
\(H\delta q,\ \delta Hq\)。式 (19) 保持每个概率切向行零和。由 (16)–(17)，

\[
\|\bar S(t)\|_\omega\le K.
\tag{21}
\]

下文把 (18)–(19) 实际代入连续的状态与切向方程，独立计算加性缺陷。没有微分误差不等式。

### 3.4 状态插值缺陷不超过 \(9\tau\)

域不变性与 \(\|Q\|_\infty\le9/2\) 给出

\[
\|\bar p_i'\|_1\le9/2,\quad
|\bar y_{ic}'|\le9/4,\quad
|\bar q_{icm}'|\le1,\quad|\bar m_{ic}'|\le1.
\tag{22}
\]

把真实当前输入 \(u(t)\) 和当前插值状态代入 \(z\)，有

\[
|\bar z_i'|\le
\frac14\frac12+4\frac1{16}\frac94+4\frac1{32}
=\frac{13}{16}.
\tag{23}
\]

常数输入时第一项为零，共同上界仍有效。于是概率向量场缺陷满足

\[
\|\bar p_i(Q_{n,i}-Q(\bar z_i(t)))\|_1
\le\frac{13}{128}\tau.
\]

记忆向量场缺陷为 \(y_{n,ic}-\bar y_{ic}(t)\)，其加权范数至多 \(4(9/4)\tau=9\tau\)。写
\(\bar X'=f(t,\bar X)+r_X\)，即

\[
\|r_X(t)\|_\omega\le9\tau_h(t).
\tag{24}
\]

这是尚未积分的向量场缺陷；不是把一步状态误差当作切向误差。

### 3.5 完整切向插值缺陷不超过 \(R\tau\)

由 (19)–(21) 和 \(|\zeta_n|\le aK+B\)，

\[
\|\bar S_{p,i}'\|_1\le V_p,\qquad
V_p=\left(\frac92+\kappa\right)K+\frac18B.
\tag{25}
\]

同时

\[
|\bar S_{q,icm}'|\le\frac32K,\qquad
\left|\sum_mw_m\bar S_{q,icm}'\right|\le\frac32K.
\tag{26}
\]

定义真实当前增广 logit 切向

\[
\bar\zeta(t)=W(\bar S_pc)+H\sum_mw_m\bar S_{q,m}
+\delta W\bar y+\delta H\bar m.
\]

由 (22)、(25)、(26) 独立控制其导数：

\[
|\bar\zeta_i'|\le
\frac18V_p+\frac3{16}K+\frac94B
=\left(\frac34+\frac\kappa8\right)K+\frac{145}{64}B.
\tag{27}
\]

其中 \((9/4)\sum|\delta W|+\sum|\delta H|\le(9/4)B\)，没有把记忆直流增益设为 1。

记
\(\mathcal T(t,X,S)=D_Xf(t,X)S+
D_{W,H}f(t,X)[\delta W,\delta H]\)。
切向缺陷 \(r_S=\bar S'-\mathcal T(t,\bar X,\bar S)\) 的概率部分为

\[
\bar S_p(Q_n-Q(\bar z))+
\bar p\{Q_z(z_n)\zeta_n-Q_z(\bar z)\bar\zeta\}.
\tag{28}
\]

由 (12)、(23)、(27)，其 L1 范数不超过 \(R_p\tau\)，其中

\[
R_p=\frac{13}{128}K+\frac{13}{320}(aK+B)+
\frac18\left[\left(\frac34+\frac\kappa8\right)K+
\frac{145}{64}B\right].
\tag{29}
\]

因 \(B\le K,\ a<1/2\)，(27) 右端小于 \(4K\)；也可粗界
\(R_p\le(1/8+3/40+1/2)K<K\)。

记忆切向缺陷必须保留，它是

\[
(S_{p,n,i}-\bar S_{p,i}(t))c_{\cdot c}.
\]

其概率差零和，故由 (25) 加权后不超过

\[
2V_p\tau=
\left[\left(9+\frac{41}{512}\right)K+\frac14B\right]\tau
=R\tau.
\tag{30}
\]

因为 \(R\ge9K\)，(30) 覆盖概率部分 (29)。于是

\[
\boxed{\|r_S(t)\|_\omega\le R\tau_h(t).}
\tag{31}
\]

若改为新状态读出或遗漏记忆反馈，(19)、(27)、(30) 都会改变；本界不自动适用于那个不同格式。

### 3.6 基状态变化引起的混合导数项

还不能只累积 (31)：真实切向与离散切向沿不同基轨道。取同一时刻、同一参数、同一零和切向 \(S\)，且 \(\|S\|_\omega\le K\)。对 \(X,\widetilde X\in\mathcal D\)，\(D_Xz[S]\) 不依赖基状态，因为 \(z\) 对状态线性。只有显式参数项 \(b(X)\) 变化，并且

\[
|b_i(X)-b_i(\widetilde X)|
\le\max_i\left[\frac12\sum|\delta W_{ijc}|
+\frac{25}{16}\sum|\delta H_{ijc}|\right]d_X
\le Bd_X.
\tag{32}
\]

将
\(\mathcal T_p=S_pQ(z)+pQ_z(z)(D_Xz[S]+b(X))\)
按基状态差拆开，得到

\[
\begin{aligned}
\|\mathcal T_p(t,X,S)-\mathcal T_p(t,\widetilde X,S)\|_1
\le\bigg[
&\frac a8K+\frac18(aK+B)\\
&+\frac a{20}(aK+B)+\frac18B
\bigg]d_X .
\end{aligned}
\]

这些项分别来自 \(S_p\Delta Q\)、\(\Delta p\,Q_z\zeta\)、
\(Q_{zz}\Delta z\,\zeta\) 和 \(Q_z\Delta b\)。
记忆切向向量场 \(-\lambda S_q+S_pc\) 不依赖基状态，不增加项。化简得

\[
\boxed{
\|\mathcal T(t,X,S)-\mathcal T(t,\widetilde X,S)\|_\omega
\le C\|X-\widetilde X\|_\omega,
}
\tag{33}
\]

\[
C=\left(\frac a4+\frac{a^2}{20}\right)K+
\left(\frac14+\frac a{20}\right)B
=\frac{27921}{327680}K+\frac{681}{2560}B.
\]

这是独立显式混合导数控制，是仅有状态误差证明所不足以提供的部分。

### 3.7 增广误差比较与积分

令

\[
E_X(t)=\|X(t)-\bar X(t)\|_\omega,\qquad
E_S(t)=\|S(t)-\bar S(t)\|_\omega.
\]

两初值均为零。对状态使用完整非线性收缩和 (24)；对切向先沿真实基轨道用 (14) 比较齐次部分，再使用 (33)、(31)。得到几乎处处有效的 Dini 比较

\[
D^+E_X\le-\gamma E_X+9\tau_h(t),\qquad
D^+E_S\le-\gamma E_S+C E_X+R\tau_h(t).
\tag{34}
\]

跨步插值连续，导数有限跳变不影响积分形式。概率误差与切向误差逐行零和，故收缩的使用合法。

第一式给出
\(E_X(t)\le9\int_0^t e^{-\gamma(t-r)}\tau_h(r)\,dr\)。
代入第二式并交换非负积分，得到

\[
E_S(T)\le R\int_0^Te^{-\gamma(T-t)}\tau_h(t)\,dt+
9C\int_0^T(T-t)e^{-\gamma(T-t)}\tau_h(t)\,dt.
\tag{35}
\]

即 (9)。这里状态误差只控制**已独立求出的混合项**；没有对状态误差不等式求导。

## 4. 可计算形式与非空有效性

### 4.1 两个积分是显式有限几何和

令 \(r=e^{-\gamma h}\)、\(x=\gamma h\)，定义

\[
A_0=\int_0^h e^{-\gamma(h-v)}v\,dv
=\frac{x-1+r}{\gamma^2},
\]

\[
A_1=\int_0^h(h-v)e^{-\gamma(h-v)}v\,dv
=\frac{x-2+(x+2)r}{\gamma^3}.
\]

则

\[
J_0=A_0\sum_{j=0}^{N-1}r^j,\qquad
J_1=A_1\sum_{j=0}^{N-1}r^j+
hA_0\sum_{j=0}^{N-1}jr^j.
\tag{36}
\]

积分定义保证非负。小 \(h\) 下右侧存在相消；将来实现可计算的严格数值上界，须使用稳定级数、expm1 或有证明的向外舍入评估，不能直接把普通浮点代入称为包含界。本稿没有运行这些公式。

### 4.2 无需指数函数的简界

放宽 \(e^{-\gamma(T-t)}\le1\)，逐步积分得到

\[
J_0\le\frac{Th}{2},\qquad
J_1\le\frac{T^2h}{4}-\frac{Th^2}{12}\le\frac{T^2h}{4}.
\tag{37}
\]

这证明 (10) 的 \(O(h)\) 界。因 \(B\le K\)，还可用

\[
R\le\frac{4777}{512}K,\qquad
C\le\frac{115089}{327680}K.
\tag{38}
\]

对 \(0<T\le1\)，它们给出纯有理推论

\[
\|S(T)-S_N\|_\omega
\le\frac{7150361}{1310720}\frac K N
<\frac{6K}{N}.
\tag{39}
\]

例如允许的 \(N=256\) 给出 \(<3K/128\)。这只是解析推论，不是新增数值结果。

### 4.3 保留收缩的较紧界

每个反向时间小区间 \(v\in[0,h]\) 上，有

\[
\int_0^h(jh+v)(h-v)\,dv
\le\frac h2\int_0^h(jh+v)\,dv .
\]

将指数权与常数权比较，得到

\[
J_0\le\frac{h e^{\gamma h}}{2\gamma}(1-e^{-\gamma T}),\qquad
J_1\le\frac{h e^{\gamma h}}{2\gamma^2}
\{1-(1+\gamma T)e^{-\gamma T}\}.
\tag{40}
\]

因此 (9) 的第二项还可上界为

\[
\frac{h e^{\gamma h}}2
\left[
\frac R\gamma(1-e^{-\gamma T})+
\frac{9C}{\gamma^2}\{1-(1+\gamma T)e^{-\gamma T}\}
\right].
\tag{41}
\]

取最大允许时长 \(T=8,N=256\)。由 \(e<3\)、
\(e^{1/256}<256/255\)，(38)、(41) 直接给出

\[
\begin{aligned}
\|S(8)-S_{256}\|_\omega
&<\frac{256}{255}
\left(\frac{4777}{6144}+\frac{345267}{327680}\right)K\\
&=\frac{1800121}{979200}K<2K.
\end{aligned}
\tag{42}
\]

所以该界在实际资源域内不必退化为平凡 \(2K\)，适用范围非空。最坏域常数仍然保守；它不表示实际误差接近这个数值，也不替代协议中原始误差记录。

## 5. 范围与尚未闭合项

| 项目 | 本稿结论 |
| --- | --- |
| 连续切向 ODE vs 同步旧状态精确 Fréchet 切向 | 在 (2)–(5) 下得到显式有限 \(T\) 一阶界 (9)、(10) |
| 初始概率、初始记忆、W、H 方向 | 全部包含；概率方向每行须零和 |
| 完整记忆反馈 | 在齐次稳定性、参数强迫、切向缺陷、混合导数项中保留 |
| constant 与正弦/余弦输入 | 两者覆盖；精确左端点采样，统一导数上界 \(1/2\) |
| 边界形式方向 | 可分析线性化；约束参数族可行性仍由方向半径判断 |
| FP64 matrix_exp、autograd、乘加、h 和输入采样 | **没有舍入包络**；不能直接把 (9) 当成这些输出的严格包含界 |
| 金融特征构造误差 | 固定储存系数定义本模型；未推成金融解析公式的严格数值包络 |
| 任意损失梯度误差 | **未证明**；另需损失一阶/二阶导数界和定义域控制 |
| 学习 T、N、c、谱、记忆权、外部输入或变状态数 | 不在本合同内，需另推相应切向和误差 |
| 全网络训练、BP/GD 替代、任务泛化、架构排名 | 本稿不提供这些结论 |

本稿只补足已冻结有限闭环格式与对应连续动力学之间的切向误差接口。写作期间只读取源码、推导数学和记录身份，没有构造新特征、运行 ODE、调用 Torch/SciPy、执行资格或训练，没有改变原资格数量或阈值。原本地工作环境离线后，只在 root 指定的 ROG continuation_repo 新建本稿；已有冻结文件不变。
