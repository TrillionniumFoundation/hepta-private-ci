# R356：固定联合律下的 Merton 型活跃集解

状态：条件化推导已完成独立逐式复核（aa1dc1e02e3d3f1e4e82e278f444b83f9e2f4962）；未执行本活跃集求解器，也未改旧实验。

固定可执行联合质量向量 $Q$、共同质量单位和外生线性费用 $p$。设 $\mu=\mathbb E Q$、$\Sigma=\operatorname{Cov}(Q)\succ0$、$m=\mu-p$、$\delta>0,\beta>0,\rho>\lambda\ge0$。组合是实际随机线性暴露 $w^\top Q$，$w\in\Delta_d=\{w\ge0,\mathbf1^\top w=1\}$。选择 decoder 的离散混合不自动等于这个线性暴露。

\[
H(u)=(1+\delta\rho)u+\delta\lambda\log\cosh u,\quad
\Phi(w)=m^\top w-\delta\beta(\sqrt{1+w^\top\Sigma w/\delta}-1)-c_0,\quad
U(w)=H^{-1}(\Phi(w)).
\]
$H'>0$，所以 $U$ 与 $\Phi$ 有相同最优权重；常数成本 $c_0$ 只影响价值。

## 1. 严格凹性

令 $r=\sqrt{1+w^\top\Sigma w/\delta}$。直接计算
\[
\nabla\Phi=m-\beta\Sigma w/r,\qquad
\nabla^2\Phi=-\beta\Sigma/r+\beta(\Sigma w)(\Sigma w)^\top/(\delta r^3).
\]
利用 $(v^\top\Sigma w)^2\le(v^\top\Sigma v)(w^\top\Sigma w)$，
\[
v^\top\nabla^2\Phi v\le-\beta v^\top\Sigma v/r^3<0\quad(v\ne0).
\]
故紧单纯形上存在唯一全局最优点。这是固定联合律的权重子问题；本结论不要求 $\beta B\le1$，也不推出神经网络参数的全局最优。

## 2. 每个支撑的唯一候选

对任意非空 $S$，令
\[
A=\Sigma_{SS}^{-1},\quad a=\mathbf1^\top A\mathbf1>0,\quad
b=\mathbf1^\top Am_S,\quad D=m_S^\top Am_S-b^2/a\ge0.
\]
$D$ 是 $A$ 内积下去掉常数方向后的平方范数。若 $\delta\beta^2>D$，定义
\[
k=\sqrt{\frac{\delta+1/a}{\delta\beta^2-D}},\qquad
w_S=\frac{A\mathbf1}{a}+kA(m_S-b\mathbf1/a),\quad w_{S^c}=0,\qquad
\nu=b/a-1/(ak).
\]
只保留 $w_S$ 所有分量严格为正的候选。

证明：支撑内部的 KKT 等式为 $m_S-\beta\Sigma_{SS}w_S/r=\nu\mathbf1$。解得 $w_S=(r/\beta)A(m_S-\nu\mathbf1)$；由预算约束得 $\nu=b/a-\beta/(ar)$。置 $k=r/\beta$，即得候选形式。两个组成方向在 $\Sigma_{SS}$ 内积下正交，故
\[
w_S^\top\Sigma_{SS}w_S=1/a+k^2D,\quad
k^2\beta^2=1+(1/a+k^2D)/\delta.
\]
整理得到 $k^2$。若 $\delta\beta^2\le D$，没有有限正解，因此该支撑的相对内部没有驻点；边界仍由较小支撑处理。

## 3. 完备性与四模态的 15 个支撑

对保留候选核验
\[
m_j-\Sigma_{jS}w_S/k\le\nu,\qquad j\notin S.
\]
这与支撑内等式共同构成单纯形最大化的全部 KKT 条件，因凹性而充分。真实唯一最优点取其正分量支撑，必满足第 2 节等式并出现在枚举中，所以枚举也完备。

非空支撑数为 $2^d-1$，$d\le4$ 时至多 15 个。这是活跃集求解的完备性，不是有限网格逼近的宣称。单元素支撑总有 $D=0$，但对应顶点仍需通过其他坐标的 KKT 不等式。

## 4. 线性资源约束下的面上公式

对紧多面体的一个面，将独立活跃等式写为 $Fw=b$，$F$ 满行秩。设
\[
A=\Sigma^{-1},\ M=FAF^\top,\ 
w_0=AF^\top M^{-1}b,\ 
z=A(m-F^\top M^{-1}FAm).
\]
有 $Fw_0=b,Fz=0,w_0^\top\Sigma z=0$。令 $e=b^\top M^{-1}b$、$D=m^\top z=z^\top\Sigma z\ge0$。若 $\delta\beta^2>D$，该面相对内部唯一可能的驻点为
\[
w=w_0+\sqrt{\frac{\delta+e}{\delta\beta^2-D}}\,z.
\]
把 KKT 投影到切空间得 $w=w_0+(r/\beta)z$，再代入方差恒等式即可证明。仍须检验相对内部条件、非活跃约束和法锥符号。一般多面体可能有超过 15 个面；15 只属于四维单纯形。

## 5. 实际可行点的误差界

正定性需要实际核验；对称和非负对角线并不足够。奇异协方差不能使用普通逆，但 PSD 情形的凹性与支持函数 gap 仍成立。对实际执行的可行 $\widetilde w$，令 $g=\nabla\Phi(\widetilde w)$：
\[
G=\max_{v\in\Delta_d}g^\top(v-\widetilde w)=\max_i g_i-g^\top\widetilde w,\qquad
0\le U(w^\star)-U(\widetilde w)\le\frac{G}{1+\delta(\rho-\lambda)}.
\]
前式来自凹性的一阶上界，后式来自 $H'$ 的全局下界。若 $g_i\in[\ell_i,u_i]$，可用
\[
\overline G=\max_i\{(1-\widetilde w_i)u_i-\sum_{j\ne i}\widetilde w_j\ell_j\}
\]
作为上界。舍入或投影产生新权重后，必须对新点重新算 gap。分母区间跨零、权重符号未决或 KKT 未决时保留未决；不能以浮点符号直接宣称精确最优。

## 6. 模型适用边界

固定边缘、非负线性权重与完整 Fréchet 联合律集合下，共同分位耦合同时最大化每项协方差，因此最小化本 NDU；若其协方差正定，上式求解相应固定最坏联合律的鲁棒组合。存在额外联合约束时，该耦合可能不可行，原等价需另证。

训练中的 $\mu_\theta,\Sigma_\theta$ 可以依赖 encoder、forward dynamics 和 decoder；内层精确最优值的参数导数只有满足 Danskin/包络定理前提时才可简化。有限 actor、变化的可行集、非线性长期 continuation 不自动适用；一般动态问题还需完整条件联合转移。

HIA 适合执行小矩阵、受控平方根、KKT 与误差上界，但既有 7-lane native kernel 的记录不覆盖本求解器或 13 原子新布局。新代码、数值资格与全模态训练结果分别验证。

背景：Merton (1971), “Optimum consumption and portfolio rules in a continuous-time model”, Journal of Economic Theory 3(4):373–413，[DOI](https://doi.org/10.1016/0022-0531(71)90038-X)。上述 scaled-sqrt 风险子问题和活跃集公式为本轮单独推导。
