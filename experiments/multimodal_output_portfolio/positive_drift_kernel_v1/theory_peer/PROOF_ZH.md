# 正 Gaussian 漂移网格：一致性、平滑梯度与适用边界

本独立补充只审数学和原型源码；没有导入、执行或改写原型，没有运行新的 Gaussian、模型、原生 C0、目标、FD 或 VJP 实验。原 Gaussian/PSD 八案及勘误保持原样。本文的解析界不以未来 binary64 结果为证明。

## 1. 精确问题与结论

令

\[
u(x)=\tfrac12+\tfrac14\sin x+\tfrac18\cos 2x,\quad
H(z)=-\tfrac15\tanh^2z,\quad
\rho=\tfrac1{20},\ \kappa=\tfrac3{100},\ c=\tfrac1{100},\ L=\tfrac4{25}.
\]

证明域是全部 \(x\in\mathbb R,\ 0\leq\sigma\leq1,\ 0<h\leq1/4\)。预注册的 75 个组合是该域的子集。取有限 \(A_h\subset[-1/2,1/2]\)，填充半径至多 \(h/4\)；取有限 \(B\subset[-L,L]\)，包含 \(-L,0,L\)。本次网格含两端点，a 间距 \(h/2\)、个数 \(2/h+1\)，b 为 17 点，满足条件。仅规定相邻间距而不覆盖端点并不足够。

\[
Q_b=\mathbb E u(x+h\sigma b+\sqrt h\,\sigma\xi),\quad \xi\sim N(0,1),
\quad e_{ab}=Q_b+h[H(a)-ba],
\]
\[
S_h=\min_a\max_b e_{ab},\quad F_h(y)=y+h(\rho y+\kappa y^3),
\quad T_h=F_h^{-1}(S_h)-hc.
\]

连续目标为
\[
\mathcal Gu=\tfrac12\sigma^2u''+H(\sigma u')-\rho u-\kappa u^3-c.
\]

则
\[
\left|\frac{T_h-u}{h}-\mathcal Gu\right|
\leq\frac{135809899}{256000000}h
=0.53050741796875h<0.6h. \tag{1}
\]

采用本文 §6 的双层平滑后，上界为
\[
\frac{138369899}{256000000}h
=0.54050741796875h<0.61h. \tag{2}
\]

## 2. 函数和 Hamiltonian 的统一常数

置 \(s=\sin x\)，则 \(u=5/8+s/4-s^2/4\)，故
\[
\tfrac18\leq u\leq\tfrac{11}{16},\quad
\|u'\|_\infty\leq\tfrac12,\quad
\|u''\|_\infty\leq\tfrac34,\quad
\|u'''\|_\infty\leq\tfrac54,\quad
\|u^{(4)}\|_\infty\leq\tfrac94. \tag{3}
\]

若 \(t=\tanh z\)，则 \(|H'(z)|=2\nu|t|(1-t^2)\)，最大值为 \(4\nu/(3\sqrt3)\leq4\nu/5=L\)。又 \(z=\sigma u'(x)\in[-1/2,1/2]\)，所以
\[
H(z)=\min_{a\in[-1/2,1/2]}\{H(a)+L|z-a|\}. \tag{4}
\]
下界由 Lipschitz 性给出，上界取 \(a=z\)。此覆盖条件用于一致性，不由保序性自动推出。

## 3. 正 Gaussian 半群的余项

固定 b、sigma，生成元
\[
\mathcal A_b=\sigma b\,\partial_x+\tfrac12\sigma^2\partial_{xx}
\]
的 Gaussian 半群为正核并在 sup 范数下收缩。本处 u 光滑有界，故
\[
Q_b-u-h\mathcal A_bu
=\int_0^h(h-s)e^{s\mathcal A_b}\mathcal A_b^2u\,ds,
\]
\[
\mathcal A_b^2u=\sigma^2b^2u''+\sigma^3bu'''+\tfrac14\sigma^4u^{(4)}.
\]

用 (3) 得
\[
|Q_b-u-h(\tfrac12\sigma^2u''+bz)|\leq K_0h^2,
\]
\[
K_0=\tfrac12[(\tfrac4{25})^2\tfrac34+\tfrac4{25}\tfrac54+\tfrac14\tfrac94]
=\tfrac{7817}{20000}. \tag{5}
\]

## 4. 两层网格误差

B 含端点，所以对任意 a,z，
\[
\max_{b\in B}b(z-a)=L|z-a|. \tag{6}
\]
固定 17 点已精确表示一阶线性支撑函数，无需让 b 间距随 h 缩小。这不表示有限 h 下非线性 \(Q_b\) 的连续 b-sup 与网格 sup 相同；(5) 控制其一致性余项。

由 a 网格填充半径和 (4)，
\[
0\leq\min_{a\in A_h}[H(a)+L|z-a|]-H(z)\leq2L(h/4)=\tfrac2{25}h.
\]
min/max 对 payoff 的统一误差均为 1-Lipschitz。因此记
\[
M=\tfrac12\sigma^2u''+H(z),\quad K=\tfrac{9417}{20000},
\]
可写
\[
S_h=u+hM+\epsilon,\quad
-K_0h^2\leq\epsilon\leq(K_0+2/25)h^2,\quad |\epsilon|\leq Kh^2. \tag{7}
\]
若 z 不在 a 区间内，须另加 \(2L\,\operatorname{dist}(z,[-1/2,1/2])\) 的 Hamiltonian 误差。本处 \(|\sigma u'|\leq1/2\)，不存在该缺口。

## 5. 逆耗散的误差传播

令 \(g(y)=\rho y+\kappa y^3\)。F 在整个实轴严格递增且 \(F_h'\geq1+h\rho\)，逆函数的 Lipschitz 常数至多 \(1/(1+h\rho)\)。

先界定根的范围。每个 a 行可取 \(b=0\)，由 \(\tanh^2a\leq a^2\)，
\[
S_h\geq\tfrac18-h/20\geq9/80>0.
\]
每分支 \(Q_b\leq11/16,\ H(a)\leq0,\ -ba\leq L/2\)，故
\[
S_h\leq11/16+2h/25\leq283/400<3/4.
\]
因此 \(y=F_h^{-1}(S_h)\) 与 u 都在 \((0,3/4)\)。在此区间，
\[
g'\leq G:=161/1600,\quad
|M|\leq3/8+1/20=17/40,\quad
g(u)\leq g(3/4)=321/6400.
\]
于是
\[
|M-g(u)|\leq D:=3041/6400.
\]
比较 \(F_h(y)=S_h\) 与 \(F_h(u)=u+hg(u)\)，得到
\[
|y-u|\leq\frac{hD+Kh^2}{1+h\rho}\leq h(D+K/4). \tag{8}
\]

后置费用在两边均为 \(-c\)，相消：
\[
\frac{T_h-u}{h}-\mathcal Gu=\epsilon/h-[g(y)-g(u)].
\]
所以
\[
|\cdot|\leq[K+G(D+K/4)]h
=\frac{135809899}{256000000}h.
\]
这证明 (1)。rho、kappa、nu、费用全部固定，没有调低偏好或费用以制造改进；本文新标量 profile 的费用不自动等于历史 NDU profile 的计费。

## 6. 未归一双层平滑的界

设
\[
\tau_a=h^2/(100\log N_a),\qquad \tau_b=h^2/(100\log N_b),
\]
\[
I_a=\tau_b\log\sum_b e^{e_{ab}/\tau_b},\qquad
S_h^s=-\tau_a\log\sum_a e^{-I_a/\tau_a}.
\]
未对求和除以网格个数。令 \(m_a=\max_b e_{ab}\)，则
\[
m_a\leq I_a\leq m_a+h^2/100,\qquad
\min_a I_a-h^2/100\leq S_h^s\leq\min_a I_a.
\]
因此
\[
-h^2/100\leq S_h^s-S_h\leq h^2/100. \tag{9}
\]
两层误差方向相反；总误差不恒正，也无需扩大为双倍半宽。由 F 逆的 Lipschitz 界，
\[
|T_h^s-T_h|\leq h^2/[100(1+h\rho)].
\]
结合 (1)，常数至多
\[
\frac{135809899}{256000000}+\frac1{100}
=\frac{138369899}{256000000},
\]
得到 (2)。温度属于有限算法平滑，不替换风险参数 nu。

## 7. 精确 q 梯度、全域比较及稳定性

固定 h、网格、系数、费用，将每个 \(Q_b\) 视为独立变量：
\[
p(b|a)=\frac{e^{e_{ab}/\tau_b}}{\sum_j e^{e_{aj}/\tau_b}},\quad
p_a=\frac{e^{-I_a/\tau_a}}{\sum_k e^{-I_k/\tau_a}}.
\]
outer softmin 的两个负号抵消，故
\[
\frac{\partial S_h^s}{\partial Q_b}
=\sum_a p_a p(b|a)=:w_b,\quad w_b>0,\quad\sum_bw_b=1. \tag{10}
\]
经过隐式根：
\[
\frac{\partial T_h^s}{\partial Q_b}
=\frac{w_b}{1+h[\rho+3\kappa(y^s)^2]}. \tag{11}
\]
总和等于该分母的倒数，并不恒为 1；它至多 \(1/(1+h\rho)\)。若训练变量影响温度、网格、系数或费用，必须另加显式链式项。

对任何有界可测 \(u\leq v\)，固定正核给 \(Q_b(u)\leq Q_b(v)\)。加相同 payoff 常项、max、min、两层平滑和递增 F 逆都保序。因此 hard/soft 实数映射全域保序，sup-norm Lipschitz 常数都至多 \(1/(1+h\rho)\)。一致性证明的光滑性仅用于 Taylor 余项，比较定理不要求它。

一般 signed 方向不保证正变分，零方向为零。若每一个有限 b 核对 \(v-u\) 的期望严格正，有限个增量的最小值为正，从而 hard/soft score 都严格增加。不能把正权梯度表述成所有方向的导数均为正。

源码的固定 \([-4,4]\) 根括区只准入有限 score；全域数学逆函数存在不等于该实现接受所有有界 u。

## 8. bump 和标量符号检查

bump 案 \(h=\sigma=\nu=1,\rho=\kappa=c=0\)。增量 \(w(t)=e^{-(t-6)^2/2}/8\) 的 Gaussian 期望是
\[
\mathbb Ew(m+\sqrt v\,\xi)
=\frac{e^{-(m-6)^2/[2(1+v)]}}{8\sqrt{1+v}}>0.
\]
在 \(v=1,m\in[-.8,.8]\) 上，其最小值在 \(m=-.8\)。每个核增量都至少该正数，score 的平移协变性给 hard/soft 增益同一下界。此时 F 是恒等映射。该案展示保序性，不是旧直接扣风险算子的有限 h 等价证明或自然质量优势。

标量 sigma 变号时，将对称网格同时重排 \((a,b)\mapsto(-a,-b)\)。H 为偶函数，Gaussian 均值和方差重排后相同，故 hard/soft score 与 output 保持。这只是标量符号对称，不是高维任意旋转网格不变性或 PSD 可微性的证明。

## 9. binary64 与外推边界

本证明按所写精确有理常数和完整 Gaussian 积分解释。源码的 exp/log/sin/cos/tanh/sqrt 及全部普通 binary64 算术没有严格向外包络。未来浮点观察不替代本证明，本证明也不自动认证其整个机器图。

F64 softmax 权重可下溢为零，报告应为非负而非严格正；归一和需以实际容差或另行误差证书核验。返回的梯度是实数 soft/隐式根映射在数值求得点的公式，不是 64 次分支二分程序本身的处处机器导数。

若以后独立证得 \(|\widehat S-S|\leq\epsilon_S\) 且 \(|F_h(\widehat y)-\widehat S|\leq\epsilon_R\)，则
\[
|\widehat y-F_h^{-1}(S)|\leq(\epsilon_S+\epsilon_R)/(1+h\rho).
\]
输入常数、相减及生成元计算的舍入仍要另算。

本片不证明有限 h 等价于旧 \(Q-h\nu R(Z)\)，不证明 PSD 边界导数、全部控制最优、共享神经网络全局最优或生产质量改善。由局部一致性推出全局时间阶还须经典解的统一光滑性、稳定性、边界/终端条件和完整单调递推；不能对 max 后不光滑的离散值函数自动套用四阶界。
