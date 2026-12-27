# 已知系数随机 LQ 边界、参数过程与权重选择

日期：2026-12-27。本附录是独立数学推导，不包含模型调用、目标构造、数值矩阵样本、经验阈值或新科学实验。它区分有限终端惩罚、终点均值、终点分布和逐路径精确终点。

**主要结论。** 已知线性观测、代价度量和扩散系数时，最优控制由显式矩阵 Riccati 解给出；终点均值满足正则线性方程，协方差有显式积分及谱表达。这是在已知模型类中选择最优参数过程。对于一维固定非零扩散，任何适应漂移控制若要求确定终点，都不能同时保持有限期望二次能量；下文通过最优值下界证明，结论不限于某个 bridge 控制形式。

## 1. 问题、维度与适应性条件

固定有限时间 \(T>0\)。参数坐标 \(a_t\in\mathbb R^n\)，控制 \(u_t\in\mathbb R^n\)。设

\[
K\in\mathbb R^{m\times n},\quad
W=W^\top\succeq0,\quad R=R^\top\succ0,\quad
\Sigma\in\mathbb R^{n\times r}
\]

为已知常数矩阵，\(a_0\in\mathbb R^n\)、\(d\in\mathbb R^m\) 为已知确定向量。K 无须对称；若某个应用另要求 K 半正定，该应用也包含在内。记 \(\|x\|_W^2=x^\top Wx\)；W 奇异时它是半范数平方。

用 \(B_t\) 表示标准 \(r\) 维 Brownian motion，避免与权重 W 混淆。滤过取其通常增广自然滤过。控制须渐进可测，且

\[
\mathbb E\int_0^T u_t^\top R u_t\,dt<\infty.
\tag{1}
\]

R 正定使其等价于适应 \(L^2\) 控制。知道目标 d 不表示预先知道未来噪声。问题为

\[
da_t=u_t\,dt+\Sigma\,dB_t,\qquad a_{t=0}=a_0,
\tag{2}
\]

\[
J(u)=\mathbb E\left[
\frac12(Ka_T-d)^\top W(Ka_T-d)
+\frac12\int_0^T u_t^\top R u_t\,dt
\right].
\tag{3}
\]

这是全坐标漂移可控、扩散不受控制影响的特例。由
\(a_t=a_0+\int_0^t u_sds+\Sigma B_t\) 和式 (1) 可得所需二阶可积性。零控制可行且成本有限。定义

\[
H=K^\top WK\succeq0,\quad b=K^\top Wd,\quad
c=\frac12d^\top Wd,\quad S=R^{-1},\quad D=\Sigma\Sigma^\top.
\tag{4}
\]

终端成本 \(g(a)=\frac12a^\top Ha-b^\top a+c\)。不要求 H 可逆，也不要求 R、H、D 交换。

## 2. 最优 FBSDE：终端伴随是状态的函数

Hamiltonian 对 u 的相关部分为
\(\mathcal H(a,u,p)=\frac12u^\top Ru+p^\top u\)，唯一极小点满足 \(Ru+p=0\)。运行成本和漂移没有 a 依赖，扩散为常数，因此最优前后向系统是

\[
\boxed{
\begin{aligned}
da_t&=-S p_t\,dt+\Sigma\,dB_t,\\
dp_t&=Z_t\,dB_t,\\
a_{t=0}&=a_0,\qquad p_T=Ha_T-b.
\end{aligned}}
\tag{5}
\]

其中 \(p_t\in\mathbb R^n\)、\(Z_t\in\mathbb R^{n\times r}\)。平方可积解中 p 是鞅：

\[
p_t=\mathbb E[Ha_T-b\mid\mathcal F_t].
\tag{6}
\]

边界是随机的 \(p_T=\nabla g(a_T)\)。有限惩罚没有另行强制 \(Ka_T=d\)，更没有把未知权重的真值作为已知终态。下面构造解并验证全局最优性，不仅使用必要条件。

## 3. Riccati、线性项与最优值验证

设

\[
v(t,a)=\frac12a^\top P_ta-\eta_t^\top a+\beta_t,\quad P_t=P_t^\top.
\tag{7}
\]

HJB 方程为

\[
\partial_t v+\frac12\operatorname{tr}(D\,D_a^2v)
-\frac12(\nabla_av)^\top S(\nabla_av)=0,\quad v(T,a)=g(a).
\tag{8}
\]

逐项比较得到

\[
\boxed{
\begin{aligned}
\dot P_t&=P_tSP_t,&P_T&=H,\\
\dot\eta_t&=P_tS\eta_t,&\eta_T&=b,\\
\dot\beta_t&=\frac12\eta_t^\top S\eta_t-\frac12\operatorname{tr}(DP_t),
&\beta_T&=c.
\end{aligned}}
\tag{9}
\]

点号对递增时间 t 求导；用剩余时间 \(\tau=T-t\) 时 Riccati 的导数符号相反。

### 3.1 非交换矩阵的显式解

令 \(\tau=T-t\)。则

\[
\boxed{
P_t=H(I+\tau SH)^{-1}=(I+\tau HS)^{-1}H,\qquad
\eta_t=(I+\tau HS)^{-1}b.
}
\tag{10}
\]

两种 P 表达式相等来自
\((I+\tau HS)H=H(I+\tau SH)\)，不依赖 \(HS=SH\)。

令 R 的平方根为对称正定平方根，并定义

\[
A=R^{-1/2}HR^{-1/2}\succeq0.
\tag{11}
\]

于是

\[
\begin{aligned}
I+\tau SH&=R^{-1/2}(I+\tau A)R^{1/2},\\
P_t&=R^{1/2}A(I+\tau A)^{-1}R^{1/2},\\
\eta_t&=R^{1/2}(I+\tau A)^{-1}R^{-1/2}b.
\end{aligned}
\tag{12}
\]

\(I+\tau A\) 对所有 \(\tau\ge0\) 正定，故逆矩阵存在，P 对称半正定；H 奇异也没有问题。对逆矩阵直接求导即可恢复式 (9)。常数项为

\[
\beta_t=c-\frac12\int_t^T\eta_s^\top S\eta_s\,ds
+\frac12\int_t^T\operatorname{tr}(DP_s)\,ds.
\tag{13}
\]

### 3.2 反馈与全控制类验证

最优反馈候选为

\[
\boxed{u_t^*=-S(P_ta_t^*-\eta_t).}
\tag{14}
\]

这些系数在有限区间连续有界，闭环线性 SDE 因而有唯一平方可积强解，控制满足式 (1)。

对任意可行 u 沿其状态应用 Itô 公式。\(\nabla v\) 对 a 仿射且系数有界，故随机积分期望为零。结合式 (8)，得到完整平方恒等式

\[
\boxed{
J(u)=v(0,a_0)+\frac12\mathbb E\int_0^T
\bigl(u_t+S\nabla_av(t,a_t)\bigr)^\top
R\bigl(u_t+S\nabla_av(t,a_t)\bigr)\,dt.
}
\tag{15}
\]

因此 \(J(u)\ge v(0,a_0)\)，式 (14) 达到等号。终端成本凸，运行能量对控制严格凸，状态又是控制的仿射映射，所以最优控制在 \(dt\otimes\mathbb P\) 意义下唯一。

令

\[
p_t=P_ta_t^*-\eta_t,\qquad Z_t=P_t\Sigma.
\tag{16}
\]

式 (9) 使 dp 漂移抵消，恢复式 (5)。FBSDE、HJB 与最优控制相一致。

FBSDE 唯一性也可直接验证。两解之差满足
\(d\Delta a=-S\Delta p\,dt\)、\(d\Delta p=\Delta Z\,dB\)、
\(\Delta a_0=0\)、\(\Delta p_T=H\Delta a_T\)。对
\(\Delta a^\top\Delta p\) 作 Itô 积分并取期望，

\[
\mathbb E[\Delta a_T^\top H\Delta a_T]
=-\mathbb E\int_0^T\Delta p_t^\top S\Delta p_t\,dt.
\tag{17}
\]

左非负、右非正，故 \(\Delta p=\Delta a=0\)，随后 \(\Delta Z=0\)。平方可积性允许对乘积随机积分作标准局部化并取期望。

## 4. 终点均值的正则线性方程

令 \(\mu_t=\mathbb E a_t^*\)。由 p 的鞅性质，

\[
\mathbb E p_t=H\mu_T-b,\qquad
\mu_t=a_0-tS(H\mu_T-b).
\tag{18}
\]

代入 \(t=T\)，得

\[
(I+TSH)\mu_T=a_0+TSb,
\]

也就是

\[
\boxed{
\left(K^\top WK+\frac RT\right)\mu_T
=K^\top Wd+\frac RTa_0.
}
\tag{19}
\]

\(H+R/T\succ0\)，故即使 K 有零空间也有唯一解。其正确乘法顺序为

\[
\mu_T=(I+TSH)^{-1}(a_0+TSb)
=\left(H+\frac RT\right)^{-1}
\left(b+\frac RTa_0\right).
\tag{20}
\]

完整均值路径为
\(\mu_t=(1-t/T)a_0+(t/T)\mu_T\)。终点均值也恰好是

\[
\boxed{
\arg\min_m\left[g(m)+\frac1{2T}(m-a_0)^\top R(m-a_0)\right].
}
\tag{21}
\]

在这个常系数、加性噪声、风险中性二次成本的特殊模型中，P、\(\eta\) 与最优均值不依赖 \(\Sigma\)。噪声仍改变实际状态、协方差和最优成本。状态/控制相关扩散或未知表示不自动具有这个性质。

唯一性来自正定控制代价/先验度量；它选择一个终点均值，不代表数据 \(Ka=d\) 已识别唯一历史权重。



## 5. 终点协方差与完整分布

中心化状态 \(\xi_t=a_t^*-\mu_t\) 满足

\[
d\xi_t=-SP_t\xi_t\,dt+\Sigma\,dB_t,\qquad \xi_0=0.
\tag{22}
\]

不假设不同 \(P_t\) 交换；但是
\(SP_t=SH(I+(T-t)SH)^{-1}\) 是同一矩阵 SH 的有理函数。因此 \(0\le s\le t\le T\) 时，基本解矩阵为

\[
\boxed{
\Phi(t,s)=(I+(T-t)SH)(I+(T-s)SH)^{-1}.
}
\tag{23}
\]

直接求导验证
\(\partial_t\Phi=-SP_t\Phi\)、\(\Phi(s,s)=I\)。于是

\[
a_t^*=\mu_t+\int_0^t\Phi(t,s)\Sigma\,dB_s,\qquad
C_t=\int_0^t\Phi(t,s)D\Phi(t,s)^\top\,ds.
\tag{24}
\]

该协方差也满足

\[
\dot C_t=-SP_tC_t-C_tP_tS+D,\qquad C_0=0.
\tag{25}
\]

在终点换元 \(\tau=T-s\)：

\[
\boxed{
C_T=\int_0^T
(I+\tau SH)^{-1}D(I+\tau HS)^{-1}\,d\tau.
}
\tag{26}
\]

第二个逆矩阵是第一个的转置。非交换情形须保留这个顺序，D 无须与 H、R 交换。

初态确定、闭环系数确定，故

\[
\boxed{a_T^*\sim\mathcal N(\mu_T,C_T),}\qquad
Ka_T^*\sim\mathcal N(K\mu_T,KC_TK^\top).
\tag{27}
\]

允许退化 Gaussian。若 \(\Sigma\ne0\)，有限 H 下式 (26) 的 trace 为正：
每个被积矩阵的 trace 是
\(\|(I+\tau SH)^{-1}\Sigma\|_F^2>0\)。
故 \(C_T\ne0\)；若 D 正定，则 \(C_T\succ0\)。观测协方差 \(KC_TK^\top\) 不一定非零，噪声可能只落在未观察方向。

这里 \(a_0\) 已明确为确定向量；随机初态需要另加传播后的初始协方差，并核对其与噪声的关系，不能直接套用零初始协方差的式 (26)。

### 5.1 非交换协方差的显式谱表达

令

\[
\widetilde D=R^{1/2}DR^{1/2},\qquad
A=Q\operatorname{diag}(\lambda_1,\ldots,\lambda_n)Q^\top,\quad
\lambda_i\ge0,\qquad E=Q^\top\widetilde DQ,
\]

其中 Q 正交。式 (26) 等价于

\[
C_T=R^{-1/2}QGQ^\top R^{-1/2},\qquad
G_{ij}=E_{ij}I_{ij}(T),
\tag{28}
\]

\[
I_{ij}(T)=
\begin{cases}
\displaystyle
\frac{\log(1+T\lambda_i)-\log(1+T\lambda_j)}
{\lambda_i-\lambda_j},&\lambda_i\ne\lambda_j,\\[1em]
\displaystyle\frac{T}{1+T\lambda_i},&\lambda_i=\lambda_j.
\end{cases}
\tag{29}
\]

这是逐项积分
\(\int_0^T[(1+\tau\lambda_i)(1+\tau\lambda_j)]^{-1}d\tau\)
的结果，包含零特征值和重根。不要求 \(\widetilde D\) 与 A 共用特征向量。

## 6. 最优值：确定性选择成本加噪声成本

扩散只进入式 (9) 的常数项。确定性问题中，给定终点 m，

\[
\int_0^T u_t^\top Ru_t\,dt
\ge\frac1T(m-a_0)^\top R(m-a_0),
\]

等号由常控制 \(u_t=(m-a_0)/T\) 达到。因此确定性最优值是式 (21) 的最小值。由式 (13)，加入噪声后的最优值为

\[
\boxed{
J^*=g(\mu_T)+\frac1{2T}\|\mu_T-a_0\|_R^2
+\frac12\int_0^T\operatorname{tr}(DP_t)\,dt.
}
\tag{30}
\]

该附加项已包含最优反馈的随机控制成本效应，不能再与式 (3) 的终端协方差成本重复相加。

利用对称变换和 trace 循环性质，

\[
\begin{aligned}
\int_0^T\operatorname{tr}(DP_t)\,dt
&=\int_0^T\operatorname{tr}
\left[\widetilde D A(I+\tau A)^{-1}\right]d\tau\\
&=\operatorname{tr}\left[\widetilde D\log(I+TA)\right].
\end{aligned}
\]

因此

\[
\boxed{
J^*=g(\mu_T)+\frac1{2T}\|\mu_T-a_0\|_R^2
+\frac12\operatorname{tr}\left[
R^{1/2}\Sigma\Sigma^\top R^{1/2}
\log\left(I+TR^{-1/2}HR^{-1/2}\right)
\right].
}
\tag{31}
\]

矩阵 log 由对称正定矩阵的谱定义。不要求 \(\widetilde D\) 与 A 交换；先积分矩阵函数，再与固定矩阵相乘取 trace 即可。附加项非负，但噪声完全处于未惩罚方向时可以为零。


## 7. 严格标量障碍：固定非零扩散与确定终点

### 7.1 命题与范围

固定 \(T>0\)、\(\rho>0\)、\(\sigma\ne0\)，考虑

\[
da_t=u_t\,dt+\sigma\,dB_t,\qquad a_0\in\mathbb R.
\tag{32}
\]

对任何确定 \(d\in\mathbb R\)，**不存在**渐进可测控制同时满足

\[
a_T=d\quad\text{几乎必然},\qquad
\mathbb E\int_0^T u_t^2\,dt<\infty.
\tag{33}
\]

允许任意非线性、历史依赖和适应反馈，没有把控制限制为线性或某一种 bridge。扩散固定，控制只进入漂移。

### 7.2 终端惩罚的显式最优值

对每个有限 \(\lambda>0\)，考虑辅助问题

\[
J_\lambda(u)=\frac{\lambda}{2}\mathbb E(a_T-d)^2
+\frac{\rho}{2}\mathbb E\int_0^T u_t^2\,dt.
\tag{34}
\]

这是 \(K=1,\ W=\lambda,\ R=\rho,\ \Sigma=\sigma\) 的严格特例。由上文已验证的全控制类最优性，

\[
P_t=\frac{\rho\lambda}{\rho+\lambda(T-t)},\quad
\eta_t=P_td,\quad
u_t^\lambda=-\frac{\lambda}{\rho+\lambda(T-t)}(a_t^\lambda-d),
\tag{35}
\]

\[
\mu_T^\lambda=\frac{\rho a_0+\lambda Td}{\rho+\lambda T},
\qquad
C_T^\lambda=\frac{\sigma^2\rho T}{\rho+\lambda T},
\tag{36}
\]

\[
\boxed{
\inf_uJ_\lambda(u)=
\frac{\rho\lambda}{2(\rho+\lambda T)}(a_0-d)^2
+\frac{\rho\sigma^2}{2}
\log\left(1+\frac{\lambda T}{\rho}\right).
}
\tag{37}
\]

这些是解析表达式，没有进行一组增大惩罚的数值试跑。

### 7.3 对所有有限能量适应控制的反证

假设某个 u 满足式 (33)，有限能量为
\(E_u=\mathbb E\int_0^T u_t^2dt\)。它对每个软惩罚问题都可行，且
\(J_\lambda(u)=\rho E_u/2\) 不依赖 \(\lambda\)。式 (37) 因而要求

\[
\boxed{
\frac{\rho}{2}E_u
\ge\inf_vJ_\lambda(v)
\ge\frac{\rho\sigma^2}{2}
\log\left(1+\frac{\lambda T}{\rho}\right)
\quad\text{对每个 }\lambda>0.
}
\tag{38}
\]

令 \(\lambda\to\infty\)，右端发散，左端有限，矛盾。命题得证。

这里使用的是对全部可行适应控制成立的最优值下界，不是从一个显式 bridge 的能量发散外推普遍结论。

### 7.4 终点逼近与能量发散同时成立

由式 (36)，

\[
\mathbb E(a_T^\lambda-d)^2=
\frac{\rho^2(a_0-d)^2}{(\rho+\lambda T)^2}
+\frac{\sigma^2\rho T}{\rho+\lambda T}\longrightarrow0.
\tag{39}
\]

所以终点均方误差趋零，终点分布趋于点质量 \(\delta_d\)。但用总最优成本减去实际终端惩罚，得到

\[
\boxed{
\mathbb E\int_0^T(u_t^\lambda)^2dt
=
\frac{\lambda^2T(a_0-d)^2}{(\rho+\lambda T)^2}
+\sigma^2\left[
\log\left(1+\frac{\lambda T}{\rho}\right)
-\frac{\lambda T}{\rho+\lambda T}
\right]\longrightarrow\infty.
}
\tag{40}
\]

终点的均方收敛不提供有限能量的控制极限。

还可以直接量化近似命中的成本。对任意可行控制，记
\(\varepsilon=\mathbb E(a_T-d)^2\)。式 (37) 给出

\[
\mathbb E\int_0^T u_t^2dt
\ge\sigma^2\log(1+\lambda T/\rho)-(\lambda/\rho)\varepsilon.
\]

当 \(0<\varepsilon<\sigma^2T\) 时，取解析极大点
\(\lambda=\rho(\sigma^2/\varepsilon-1/T)\)，得

\[
\boxed{
\mathbb E\int_0^T u_t^2dt
\ge\sigma^2\left[
\log\left(\frac{\sigma^2T}{\varepsilon}\right)-1
+\frac{\varepsilon}{\sigma^2T}
\right].
}
\tag{41}
\]

这是理论成本下界，不是经验容差。推导舍弃了非负的初态偏移成本，因此对任意 a₀、d 都有效。

### 7.5 不可省略的适用边界

- 若 \(\sigma=0\)，常控制 \((d-a_0)/T\) 精确命中，能量为 \((d-a_0)^2/T\)。
- 只要求 \(\mathbb E a_T=d\) 时，同一常控制在 \(\sigma\ne0\) 下也可行且能量有限，但终点方差为 \(\sigma^2T\)。
- 高维部分观测 \(Ka_T=d\) 需要单独检查噪声方向，不能仅凭 \(\Sigma\ne0\) 宣称观测端点不可能。
- 改变扩散、使用未来噪声的非适应控制、改变能量代价或允许无限能量，都会改变式 (32)–(33) 的问题。
- d 在命题中是确定目标；与噪声相关的随机终端变量须另作分析。

此反例限制特定随机控制模型的硬终点要求，不是所有确定性神经网络训练任务的不可行性定理。

## 8. 边界类型与“反推权重”的关系

| 边界类型 | 数学含义 | 本附录的结果 |
|---|---|---|
| 软终端成本 | 惩罚 \(\mathbb E\|Ka_T-d\|_W^2\)，不强制零误差 | 唯一最优控制、FBSDE、Riccati、均值、协方差与最优值 |
| 终点均值 | 指定或研究 \(\mathbb E a_T\) / \(K\mathbb E a_T\) | 最优均值满足正则方程；均值命中不消除方差 |
| 终点分布 | 指定整个 law，例如某个 Gaussian 或点质量 | LQ 最优 law 为式 (27)，不自动满足任意预先指定分布 |
| 逐路径精确终点 | \(a_T=d\) 几乎必然 | 固定非零标量扩散与有限适应能量下不可能，式 (38) 给出反证 |

应用到大模型权重时，需要明确以下信息条件：

1. 本文 \(a_0\) 是**已知参数初态**。文本 initial input 是网络输入 x，二者不是同一个状态；只知道 x 不能代替已知 \(a_0\)。
2. K 是已知线性参数到观测映射，W、R、Σ 也已给定。对真实 Transformer，构造这种映射或局部近似、计算导数与验证有效域仍是实际工作。
3. solution d 定义终端代价。式 (5) 依据它选择最优过程，不从这条边界条件额外恢复未知 K、Σ 或全部历史权重。
4. \(H+R/T\) 正定可以使所选均值唯一，即使数据映射不单射；这是代价/先验补足选择规则，不是数据可辨识性增强。
5. 在固定共同坐标下，H 与 b 的相应局部统计量可相加；构造 K、实现反馈、共享状态、通信与质量验收仍有成本，本解析式不直接证明去中心化净收益。
6. 对逐路径硬边界，除了可达值域和保护条件，还要核对噪声与控制能量。形式上令终端惩罚无穷大不能绕过式 (38)。

**已知线性随机参数模型中，可以通过前后向边界选择可执行的最优参数过程；已知文本端点本身，不会把一般未知权重辨识自动变成这个已知系数问题。**

## 9. 顺序自检与既有论文关系

本推导按以下关系交叉核对非交换矩阵顺序：

- 恒等式 \((I+\tau HS)H=H(I+\tau SH)\) 给出 P 的两种等价形式。
- R 的对称平方根变换保证 Riccati 解对称半正定及全部逆矩阵存在。
- 对式 (10)、(23) 直接求导，恢复 Riccati、线性项与状态基本解方程。
- 终点协方差的右因子是左因子的转置，并与 Lyapunov 方程 (25) 一致。
- 标量最优值由一般公式特化；能量式 (40) 再由总成本扣去终端惩罚取得，没有漏记噪声或控制成本。

另一次独立纸面复核核对了 P、η、Φ、协方差和矩阵 log 成本的乘法顺序；没有使用数值矩阵样本。初态确定这一条件已显式写入，未外推为任意随机初态公式。

控制背景可对照已固定的 [JMLR 稿控制章节](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/sections/05_feedback_control.tex)。这里的结论来自本附录对常系数、全漂移控制、加性 Brownian 噪声特例的独立推导。本附录没有重新审阅论文，也没有声称原文给出了未知大模型权重识别定理，没有改动任何既有实验。
