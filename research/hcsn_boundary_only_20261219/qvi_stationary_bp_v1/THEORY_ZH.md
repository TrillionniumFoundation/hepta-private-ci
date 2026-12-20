# 驻态 QVI 网络的 Jacobian、JVP 与 VJP 误差包围

数学对象为 `b*=B(eta+W b*)`，`eta=u+beta`，`kappa=||W||_infinity<1`。
物理参数固定；实现输入表示其精确 binary64 数值。本扩展不处理动态网络伴随。

## 1. 切换面的一阶可微性

设 q=exp(−rho r)、epsilon=1−q>0，z=lambda(H−B(c))。
有符号根方程为

\[
g(z)=\epsilon z+q(z_++e^{-z_+}-1)=\delta(c),\quad
\delta'(c)=-\lambda\epsilon.
\]

括号函数在 0 两侧值和一阶导数相同，故 g 为 C1，且 g'>=epsilon。
隐函数定理给出全实轴 C1 边界函数，

\[
D(c)=B'(c)=\frac\epsilon{\epsilon+q(1-e^{-z_+})}\in[\epsilon,1].
\]

正间隙侧 B''=lambda q exp(−z)D³/epsilon>=0；另一侧 B'=1。
因此 D 对中心单调不减且连续，包含切换面；B 一般不为 C2。
逐坐标 B 为 1-Lipschitz，Banach 定理给出唯一固定点。
令 D*=diag(B_i'(c_i*))，则 ||D*W||∞<=kappa，
`I−D*W` 的逆范数不超过 1/(1−kappa)。网络隐函数定理因此给出
b* 对 eta、W 的联合 C1 依赖，包括多个 cell 同时处于切换面。

\[
\boxed{G:=\partial b^*/\partial\eta=(I-D^*W)^{-1}D^*,
\qquad\|G\|_\infty\le(1-\kappa)^{-1}.}
\tag{1}
\]

正物理参数开域内，标量根几何也为 C1，因此局部物理参数依赖存在；
本数值接口只包围固定物理下的 eta 导数，不包围物理参数导数列。
对 W 的实数变分有 db*=G[deta+(dW)b*]；本版本不自动包围 W 梯度外积的全部舍入误差。

## 2. 真实中心与真实导数的区间

已有 `enclosed_network.validate` 以完整向外残差给出 delta_b>=||bbar−b*||∞。
该误差包括中心乘加、标量几何、根求解和最终 float 表示；本接口要求它在声明预算内通过。
先向外计算 eta+W bbar 的区间 [cbar_i^−,cbar_i^+]，令 kappabar 为向外绝对行和上界，则

\[
c_i^*\in[cbar_i^- -\bar\kappa\delta_b,
          cbar_i^+ +\bar\kappa\delta_b].
\tag{2}
\]

所有加法与半径运算再次向外舍入，不能只用舍入后的中心点。
由 D_i 单调不减，在两个中心端点调用固定标量 v3，取
`[D_i(c_i^−).low, D_i(c_i^+).high]` 即包围真实 D_i(c_i*)。
端点保持精确 Decimal，直接进入已审阅内部区间入口，不先转为 float。
仍执行原 v3 的联合 B/B' 误差门；没有复制、更改或削弱标量源。

选有限 binary64 对角代表 dhat_i 后，再向外用完整导数区间减去该精确 float，
得到 eD>=max_i|dhat_i−D_i(c_i*)|。中点计算和最终 float 量化都被包含。
导数没有从已舍入的 bbar 重新计算。v3 对 B 的有限代表要求可能保守拒绝，但不会误接受导数。

## 3. 完整 Jacobian 的后验误差定理

Gbar 可以由普通 float 线性求解器产生，也可由调用者提供；求解器内部成功标志不作为证明。
以每个 Gbar 元素的精确 binary64 值为输入，真正向外计算

\[
R=\bar G-\widehat D(I+W\bar G),\qquad
\bar R\ge\|R\|_\infty,\quad\bar g\ge\|\bar G\|_\infty.
\]

乘、加、减、逐行绝对值之和均向外舍入，因而涵盖候选求解中产生的所有误差。
由 G=D*(I+WG)，E=Gbar−G 满足精确恒等式

\[
E=R+(\widehat D-D^*)(I+W\bar G)+D^*WE.
\]

取范数移项即得

\[
\boxed{\|\bar G-G\|_\infty\le
\frac{\|R\|_\infty+e_D(1+\kappa\|\bar G\|_\infty)}{1-\kappa}
\le\mathcal E_G.}
\tag{3}
\]

实现将 Rbar、kappabar、gbar 代入，分子向上算，分母用向下算出的 `1−kappabar`，最后向上除。
只有有限 E_G 不超过请求容差才通过。证明使用真实 D* 的范围，不依赖 Dhat 恰等于真实导数。
当 kappa 接近1、epsilon 很小或中心接近 seam，条件数会恶化。
额外 Decimal 精度不能消除给定 bbar 的真实状态误差，可能还需要更好的边界候选。
本验证器不重新训练、不修改 W，也不自动迭代 bbar。

## 4. JVP/VJP 的范数及最终乘法舍入

给定固定精确 binary64 输入方向 v，float 结果 jbar 的舍入残差为 sj=jbar−Gbar v，

\[
\boxed{\|\bar j-Gv\|_\infty\le\|s_j\|_\infty+\mathcal E_G\|v\|_\infty.}
\tag{4}
\]

给定固定精确输出 cotangent q，float 结果 kbar 的残差 sk=kbar−Gbar^T q，

\[
\boxed{\|\bar k-G^Tq\|_1\le\|s_k\|_1+\mathcal E_G\|q\|_1.}
\tag{5}
\]

因为 `||E^T||_1=||E||_infinity`。这个 L1 界也支配每坐标绝对误差。
不可把右侧 ||q||1 无条件换成 ||q||∞：E=epsilon I_n、q=1_n 时，
||E||∞=epsilon，但 ||E^T q||1=n epsilon。代码向外计算 sj、sk 及各自范数。

若 q 是从损失梯度在 bbar 处计算的近似，还必须另外加入 q 与真实损失梯度的误差。
例如可靠界 `||grad loss(bbar)−grad loss(b*)||1<=L_loss delta_b` 会额外贡献
`L_loss delta_b/(1−kappa)`；该 Lipschitz 常数及 q 计算的舍入需要独立证明。
串联多层、动态伴随和任意训练损失不由一个局部块的误差预算自动保证。

## 5. 拒绝、独立检查及可信基础

接口最多16个 cell，有有限精度与迭代预算。任一请求预算未通过即 `not_proved`；
这不证明网络无解、真实 Jacobian 错误或更高精度算法也不能通过。
保留全部尝试、成功/未完成端点数、已返回迭代、线性求解数和墙钟；失败源不返回的内部迭代不估计。

完整舍入保证以固定 Python Decimal 的定向四则运算、正确舍入 sqrt/exp 及其邻接包围契约为条件，
不是机器形式化证明。独立检查器用 Fraction 精确重算矩阵/向量残差、范数、中心传播和最终预算公式。
这检查真实有理算术关系，不用高精度近似对照替代证明。底层标量包含性沿用固定源的已有审阅与资格。
旧数据开发与发布后的新资格分开；新资格须先发布源和协议，再生成输入并保留全部失败与成本。
