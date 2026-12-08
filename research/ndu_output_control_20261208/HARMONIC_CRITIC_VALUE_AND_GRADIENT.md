# Conditional critic：value 校准、生成器梯度与完整目标必须分别证明

本附录给出下一训练阶段的数学边界与充分条件，不修改当前固定 canonical-kernel
payoff 的 D/K12 资格，不构造神经、随机或 optimizer 调用。

## 1. Uniform value/log-value 准确并不自动给出 state 梯度准确

取确定性 encoder/state `S_theta=theta`，真实 continuation 为 `V(s)=2`，近似为

\[
\widehat V(s)=2+\epsilon\sin(Ks),\qquad 0<\epsilon<1.
\]

两者均在 [1,3] 内，并满足

\[
\|\widehat V-V\|_\infty\le\epsilon,\qquad
\|\log\widehat V-\log V\|_\infty
\le-\log(1-\epsilon/2)\longrightarrow0.
\]

但在 theta=0，两个 value 恰好相等，而其参数梯度分别为 0 与 `epsilon*K`。
取 `K=epsilon^-2`，梯度误差趋于无穷。由于 state 是确定的，此处 harmonic CE
保持常数，真实 H=2，近似 Hhat=Vhat(theta)，不存在期望平滑自动消除该反例。

冻结 critic 的参数，不会冻结 `d Vhat/d state`；该 state Jacobian 正是对生成器
做 pathwise 反传时使用的对象。故 value/log-Q 的 uniform error 可用于有限动作
选择的 regret 证明，但不能仅凭同一证书声称生成器更新方向可靠。训练点上的
proper reciprocal-moment loss 甚至可以为精确最小值，而其 state Jacobian 仍错误。

## 2. 在合法 mixed-kernel 梯度表示下的 C1 充分条件

固定一个输入、动作/政策和数值 profile。假设实际 transition 对任意所需 smooth h
具有已经独立证明的理想一阶表示

\[
\nabla_\theta\mathbb E[h(S')]
=\mathbb E[J^\top\nabla h(S')+h(S')L],
\tag{1}
\]

其中 J 是合法的连续 transport Jacobian，L 是相应 complete score 向量，且
`E||J||_op` 与 `E||L||` 有限。J 不必是固定有限 PRNG trajectory 的字面导数；
Hepta conditional-survivor transport 就必须按其分布恒等式解释。

本节先假定 V 与 Vhat 是对本次生成器微分冻结的两个 state 函数：

\[
m\le V,\widehat V\le M,\quad
\|V-\widehat V\|_\infty\le\epsilon_0,\quad
\|\nabla V-\nabla\widehat V\|_\infty\le\epsilon_1,\quad
\|\nabla V\|_\infty\le B.
\]

对 X=1/V、Xhat=1/Vhat，有

\[
\|X-\widehat X\|_\infty\le\epsilon_0/m^2,
\quad
\|\nabla X-\nabla\widehat X\|_\infty
\le\epsilon_1/m^2+2B\epsilon_0/m^3.
\tag{2}
\]

证明只用 `grad(1/V)=-grad V/V²` 和函数 `x^-2` 在 `[m,∞)` 上的 Lipschitz
常数 `2/m³`。把(2)代入(1)，令 q=E[X]、qhat=E[Xhat]，得到

\[
\boxed{\|\nabla\widehat q-\nabla q\|
\le\mathbb E\|J\|_{op}
\left(\frac{\epsilon_1}{m^2}+\frac{2B\epsilon_0}{m^3}\right)
+\mathbb E\|L\|\frac{\epsilon_0}{m^2}.}
\tag{3}
\]

记右侧为 R。由于 q、qhat 在 `[1/M,1/m]` 内，相应 root H=1/q 满足

\[
\|\nabla\widehat H-\nabla H\|
\le M^2R+\frac{2M^3\epsilon_0}{m^2}\|\nabla q\|.
\tag{4}
\]

这是固定目标函数与合法 kernel 表示下的充分 mean-gradient 误差界；仍未控制
Monte Carlo 方差、浮点误差、critic 训练支持之外的行为或 optimizer 收敛。
只验证 epsilon_0 而未验证 epsilon_1，不能套用(3)。

## 3. 何时仅 value 误差也能控制 mean gradient

若另有一个对完整相关 state/output 的共同支配测度与可微 density p_theta，
微分/积分交换合法，且所有 theta 依赖都在这个 density 内，则可以使用

\[
\nabla q=\mathbb E[X L_{\rm full}],\qquad
L_{\rm full}=\nabla\log p_\theta.
\]

当两个 continuation 函数本身对 theta 冻结时，单靠 value 界便有

\[
\|\nabla\widehat q-\nabla q\|
\le\frac{\epsilon_0}{m^2}\mathbb E\|L_{\rm full}\|.
\tag{5}
\]

这不与§1矛盾：确定性移动 Dirac state 不满足这样的正则 density 表示。它也不
授权在现有 hybrid estimator 中直接删除 J 项；必须证明这个新 complete score
确实覆盖所有状态/事件 law、移动支持和直接参数依赖，并验证其可实施性与矩。

一个具体风险是，合法的一阶纯 LR 表示仍可能具有无穷二阶矩。以零 drift、初值
x<b、标准差 s>0 的单个 absorbed Brownian interval 为例，survivor 的未归一化
killed density 为

\[
k_b(y)=\varphi_s(y-x)-\varphi_s(y-(2b-x)),\qquad y<b.
\]

设 d=b-x、delta=b-y 向零趋近，`A=2d varphi_s(d)/s²>0`。则
`k_b(b-delta)=A*delta+O(delta³)`，而固定 y 的 `partial_b k_b(y)` 趋于 A。
因此 barrier 的 survivor LR score 约为 `1/delta`，并有

\[
\int^{b}\left(\partial_b\log k_b(y)\right)^2k_b(y)\,dy
\sim A\int_0\frac{d\delta}{\delta}=\infty.
\]

加入 hit atom 不消除此 survivor 项的发散。故“全部改为 score 就不用审 critic
Jacobian”不是自动可行的低方差方案。有界 payoff 本身也不证明该 score 的 L2。
此处说明解析边界，不新增实际 tail 实验或修改当前 conditional-transport 核。

## 4. 冻结 critic 与完整递归目标的导数是另一层区别

若真实下一层 continuation 也依赖正在训练的 theta，即 `V_theta(s')`，完整导数
还包含

\[
\mathbb E\left[\partial_\theta\{1/V_\theta(S')\}\right],
\]

其中偏导保持 s' 固定。冻结 target 只定义了一步 semigradient，不能仅以此操作
宣称完成整棵 recursive NDU 的 generator 导数。某些 policy-gradient/adjoint/
occupancy 恒等式可以把该项重新组织成各时步局部项，但必须另外推导并完整实现；
并非所有 critic 冻结都无效，也并非“freeze”本身就是省略该项的证明。

实际可分别推进三项证据：value/log-Q 用于推理动作选择；state/adjoint 误差用于
learned-critic pathwise 更新；真实 terminal mixed-law 梯度与合法 baseline 用于
独立交叉验证或不依赖 critic 导数的训练目标。当前已审固定 kernel payoff D 属于
最后一类局部接口，其资格不会自动闭合前两类或完整递归训练。
