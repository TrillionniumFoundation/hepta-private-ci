# Critic 值域条件：精确反例、修复与误差传播

SOURCE_ONLY。审阅对象为 MODEL_ERROR_AND_POLICY_REGRET_V1_ZH.md。V1 的条件缺失保留，V2 的新增条件已独立核对。没有执行模型、求根、数值实验或候选源码。

## 1. 原式缺少什么

收缩常数 \(c_\delta=[1+\delta(\rho-\lambda)]^{-1}\) 的证明要求两个后继值在同一满足 \(\beta\cdot\text{宽度}\le1\) 的区间中。精确值 \(V\in[-M,0]\) 且 \(\|f-V\|_\infty\le d\)，并不自动保证未经约束的 critic \(f\) 也在这个区间。

该缺陷不影响已正确推导的 TV 均值/方差界、核误差 \(\zeta\)、两模型精确价值的 \(E_k\) 界，也不影响以精确近似模型价值定义 \(\eta\) 时的 \(2E+\eta\) 策略损失界。

## 2. 两动作的一步精确反例

取 \(M=\beta=\rho=1,\lambda=0,\delta=4\)，则 \(h_\delta(u)=5u,c_\delta=1/5\)。三个终端状态取

\[
V=(0,-1,-1/2),\qquad f=(1,-2,1/2).
\]

\(V\in[-1,0]\) 且 \(\|f-V\|_\infty=1\)。真实与近似模型完全相同，动作如下：

\[
P_A=(1/4,3/4,0),\quad r_A=0;\qquad
P_B=(0,0,1),\quad r_B=-3/5.
\]

原精确模型满足 \(\beta M=1\) 和稳定条件 \(R=3/5\le(\rho-\lambda)M=1\)，动作与核不依赖待评价值。

A 对 V 的均值、方差为 \(-3/4,3/16\)，B 的后继为常量 \(-1/2\)。因此

\[
Q_A(V)=\frac{13-2\sqrt{67}}{20},\qquad Q_B(V)=-\frac{29}{50}.
\]

A 对 f 的均值、方差为 \(-5/4,27/16\)，B 的后继为常量 \(1/2\)。所以

\[
Q_A(f)=\frac{11-2\sqrt{91}}{20},\qquad Q_B(f)=-\frac{19}{50}.
\]

由于 \(91>(93/10)^2\)，

\[
Q_B(f)-Q_A(f)=\frac{10\sqrt{91}-93}{100}>0.
\]

精确 critic-greedy 选择 B，搜索误差 \(\xi=0\)。但 \(67<(83/10)^2\)，故

\[
\eta=Q_A(V)-Q_B(V)=\frac{123-10\sqrt{67}}{100}>\frac25
=2c_\delta d+\xi.
\]

这里 \(E_0=0\)，不能将问题归入模型估计误差。上述均为精确代数比较，没有计算任何数值根。

## 3. V2 最小修复为何充分

令部署时用于动作比较的 critic 为

\[
\bar f=\Pi_{[-M,0]}f.
\]

对盒内精确值 V，投影非扩张，故 \(\|\bar f-V\|_\infty\le d\)。要求搜索相对于 \(\widehat T^a\bar f\) 达到 \(\xi\) 近优。记 \(a^*\) 对 V 最优，\(a^\pi\) 为选中动作，则

\[
\begin{aligned}
\widehat T^{a^*}V-\widehat T^{a^\pi}V
&=(\widehat T^{a^*}V-\widehat T^{a^*}\bar f)\\
&\quad+(\widehat T^{a^*}\bar f-\widehat T^{a^\pi}\bar f)\\
&\quad+(\widehat T^{a^\pi}\bar f-\widehat T^{a^\pi}V)\\
&\le c_\delta d+\xi+c_\delta d.
\end{aligned}
\]

有限动作集保证 \(a^*\) 取得；只有上确界时可用逼近最优动作后令逼近误差趋零。也可以不投影，而直接证明 f 与 V 处于另一共同合法盒内。仅观察有限训练样本上的值域不构成该统一条件的证明。

## 4. 数值动作评价误差

若实际搜索使用 \(\widetilde Q_a(\bar f)\)，并已另行证明

\[
|\widetilde Q_a(\bar f)-\widehat T^a\bar f|\le\varepsilon_{\mathrm{eval}}
\quad\text{对全部合法动作},
\]

且 \(\xi\) 是对这些数值值的搜索误差，则精确动作近优差增至

\[
\eta_k\le2c_\delta d_{k+1}+2\varepsilon_{\mathrm{eval},k}+\xi_k.
\]

代入原已正确成立的递推，

\[
0\le V_0^*-V_0^\pi\le
2E_0+\sum_{k=0}^{N-1}c_\delta^k
\bigl(2c_\delta d_{k+1}+2\varepsilon_{\mathrm{eval},k}+\xi_k\bigr).
\]

若 \(\xi\) 已针对精确动作值并包含数值影响，不重复计算同一误差。浮点残差观测不自动给出上述全算术评价误差界。

## 5. 修订取证

V1 4545B，SHA-256：
0a62d006e8450340a585f86a939937c7b39a6f100f06663668882db043b518ac。

V2 4897B，SHA-256：
cf0fb7d1a17e85809af5fb2a200a4eb8ae630f06e874104ca2bf6fc54e53610f。

1683B 修订 patch，SHA-256：
ddf6f9e63ab44720fd1284475272f7e38d0e5f568a7da80e45ded7fbca71f7d7。

已独立重生成 patch 并逐字比较，历史原件等于 V1。V2 明确投影、精确动作备份以及独立数值评价误差，关闭本次条件缺失；没有将原 V1 改写成已通过。

