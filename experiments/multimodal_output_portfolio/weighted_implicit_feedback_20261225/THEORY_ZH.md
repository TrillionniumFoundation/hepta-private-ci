# 原隐式 NDU 核的非均匀可见 Bernoulli 扩展

## 1. 本 profile 的确切对象

标识：`hepta.ndu.visible-bernoulli.implicit-h1.bounded-continuation.reference.v1`。

这是原 `innovation_driver.py` 的 h=1 隐式递归核在**实际可见结果概率不等于 1/2**时的新 profile。它与独立的 Epstein–Zin 参考有不同公式和标识，也没有修改原 QVI 的 driver、物理动力学、费用或既有资格结果。它补的是原核连接真实反馈条件律时的单调性、梯度和信息结构；不是已完成全模态训练的声明。

核验依据均固定在 `887c7e8139cacac1f154e58485311b3a47608164`：

- [innovation_driver.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/887c7e8139cacac1f154e58485311b3a47608164/experiments/multimodal_output_portfolio/hepta_innovation_ndu_20261225/innovation_driver.py)，Git blob `85a7ef46a0bb1e24f5753a4d8eefbaa7c3ee5f23`。
- [innovation_objective.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/887c7e8139cacac1f154e58485311b3a47608164/experiments/multimodal_output_portfolio/hepta_innovation_ndu_20261225/innovation_objective.py)，blob `225d8337134ef847571a853c734c41b58b84d88e`。当前边费在当前 driver 求值后扣除，未来费用已经在子值内；不能再次扣整个路径费用。
- [controlled_qvi.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/887c7e8139cacac1f154e58485311b3a47608164/experiments/multimodal_output_portfolio/hepta_controlled_training_20261225/controlled_qvi.py)，blob `df6aa785c4f14135ee46108f8dcd638b41baa36d`；`tanh_derivative(z)=4*sigmoid_derivative(2*z)`。
- [qvi_batch.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/887c7e8139cacac1f154e58485311b3a47608164/experiments/multimodal_output_portfolio/hepta_initial_state_20261225/qvi_batch.py)，blob `740f0f1cb1ce7e3231e62ab99c062a9fcda50e8a`；稳定 sigmoid 导数使用 `exp(-abs(x))/(1+exp(-abs(x)))^2`，不依赖已舍入为 1 的 sigmoid 输出。

原冻结偏好映射为 `BASE+SCALE*sigmoid(b @ WEIGHT+BIAS)`；八维输入、全部常量与原源一致。闭包域为

\[
\rho\in[.05,.125],\qquad \kappa\in[.02,.0625],\qquad A\in[.10,.25].
\]

数学上有限 raw 的 sigmoid 在开区间内；实现使用闭包以容纳浮点饱和。新的参考允许直接传入该闭包内的显式系数，也允许通过冻结八维映射产生系数。后者才返回特征梯度。资格文件单独说明只提取运行原数学函数，未运行完整物理依赖闭包。

## 2. 从真实可见条件律构造创新

在当前可见历史 \(\mathcal F_k\) 和已选动作 a 下，真正可观察的两个结果类记为 \(-,+\)，概率为 \(q=1-p,p\)，两个**同一递归效用尺度**的延续值为 \(v_-,v_+\)。内点 \(0<p<1\) 定义

\[
\Delta=v_+-v_-,\quad m=qv_-+pv_+,\quad
\Delta M={\mathbf1_{\{+\}}-p\over\sqrt{pq}},\quad
z=\sqrt{pq}\,\Delta.
\]

直接得到 \(E[\Delta M\mid\mathcal F_k,a]=0\)、\(E[(\Delta M)^2\mid\mathcal F_k,a]=1\)，以及 \(V_{k+1}=m+z\Delta M\)。所以 z 是真实条件律下的创新系数，不是把不等概率两点强当均匀后的半差，也不是看到了隐藏目标后的 oracle 残差。

单位条件方差是新 profile 明确选择的创新规范；它不是“任意重新缩放真实物理噪声而 g 不变”的结论。接入非标准化物理 martingale 时，必须一致转换 z、协方差与 driver；超出这个二元可见 span 的随机性也不能丢掉。这里的参考为标量效用、h=1，没有证明连续时间极限。

保留原 driver：

\[
g(y,z)=-\rho y-\kappa y^3-A\tanh^2z,
\qquad (1+\rho)y+\kappa y^3=m-A\tanh^2z.
\]

记 \(D=1+\rho+3\kappa y^2\)。因为 \(D\ge1.05\)，左侧严格递增且满射实数，所以每组合法有限输入存在唯一实根。代码使用带括区的二分求根；独立资格使用 Decimal Newton 方程求根。

当 \(p=1/2\)，\(m=(v_-+v_+)/2\)、\(z=(v_+-v_-)/2\)，完整恢复原 driver 的方程与局部导数。该退化只在新 profile 声明的受限区间内成立为 API 相容性；原均匀核在更宽值域仍可能单调，新 profile 没有声称两者接受域完全相同。

## 3. 新的单调性条件与有限动态规划证明

**命题。** 固定当前偏好系数、真实概率及预声明区间 \([\ell,u]\)，令 \(R=u-\ell\)。若 \(v_-,v_+\in[\ell,u]\) 且 \(2AR<1\)，上述非均匀隐式聚合器对子值严格递增，并在上确界范数下具有 Lipschitz 常数至多 \((1+\rho)^{-1}\)。这个条件充分，不声称必要。

证明：

\[
g_z=-2A\tanh z\,\operatorname{sech}^2z,
\quad
y_{v_-}={q-g_z\sqrt{pq}\over D},\qquad
y_{v_+}={p+g_z\sqrt{pq}\over D}.
\]

由 \(|\tanh z|\le|z|\)、\(\operatorname{sech}^2z\le1\)，有

\[
|g_z|\sqrt{pq}\le2A pq|\Delta|\le2A pqR.
\]

因而

\[
y_{v_-}\ge {q(1-2ApR)\over D}\ge {q(1-2AR)\over D}>0,
\quad
y_{v_+}\ge {p(1-2AqR)\over D}\ge {p(1-2AR)\over D}>0.
\]

两导数之和恰好为 \(1/D\le1/(1+\rho)\)。沿区间内线段积分即得收缩界。系数由当前状态决定时，该结论对**固定当前状态、动作和核**成立；不能把它扩展成“任意改变偏好状态也提高价值”。

原来仅凭 \(|g_z|<1\) 的均匀核论证对稀有分支不够。资格中给出来自原零特征映射的实际 A，取 p=.001、子值差 20，可得到 \(|g_z|<1\) 但 \(p+g_z\sqrt{pq}<0\)。新 API 根据预声明区间拒绝这类配置，而不是在结果出现负梯度后截断。

在有限历史树上，给定真实可见反馈核、硬预算、确定边费、STOP 终端律，所有策略都只能依赖当前可见状态。对每个动作，其所有合法后继的最优子值同时可由后继策略实现。聚合器的逐坐标单调性因此允许逐层取最大，后向归纳证明 Bellman 值等于这个**有限预声明策略集**的最优值。STOP 值误差和每层局部求解误差满足

\[
E_k\le\max\{\epsilon_{\rm stop,k},\epsilon_{\rm local,k}+
(1+\rho_{\min,k})^{-1}E_{k+1}\}.
\]

这是子值/局部算子误差传播；未知目标律、观测核或偏好参数改变引入的误差必须另加相应项。它不是对训练后任意神经策略的全局最优保证。

## 4. 稀有事件、端点和局部梯度

代码将 p 与 q 分别从同一个 Fraction 转为浮点，计算 \(\sqrt p\sqrt q\)，避免先算 pq 下溢；真实尾部 \(10^{-300}\) 和 \(1-10^{-300}\) 均有资格覆盖。若调用方先用 binary64 算 `1-1e-300`，信息已丢失，本模块不能恢复，必须从 Fraction/准确条件律传入。正概率转换为零时明确拒绝，不进行概率钳制。

令 \(t(z)=\tanh(z)/z\)，在 z=0 取连续延拓 1。内点概率导数的稳定表达式是

\[
y_p={\Delta-A(q-p)\Delta^2t(z)\operatorname{sech}^2z\over D}.
\]

它避免把 \(dz/dp\) 的 \(1/\sqrt{pq}\) 直接计算出来再乘趋零的 \(g_z\)。子值导数也使用代数等价的非消去形式，令 \(c=2A\Delta t(z)\operatorname{sech}^2z\)：

\[
y_{v_-}=q(1+pc)/D,\qquad y_{v_+}=p(1-qc)/D.
\]

概率偏导固定两个子值与当前系数；若核、后验或偏好由参数驱动，训练时还必须沿它们各自的计算图链式求导。这里没有把这个局部 VJP 声称为全模型 belief 梯度。

**端点。** p=0 或 p=1 时，缺失观测类的 posterior/continuation 没有定义。API 强制该位置为 `None`，只对真实存在的子值求确定性根，活跃子梯度为 \(1/D\)，不可能子梯度为 0；`probability_derivative` 与相应 VJP 返回 `None`。传入伪造的零概率子值会被拒绝。若另有完整反事实两子值的参数族，可以研究其单侧概率导数；本 API 没有假定或构造这个额外对象。

当两个真实可见分支具有相同延续值时 z=0，合并成一个类给出相同值。这里也不允许给同一实际结果类附上两个依赖私有创新标签的不同子值。

原系数梯度仍为

\[
(y_\rho,y_\kappa,y_A)=(-y,-y^3,-\tanh^2z)/D.
\]

冻结偏好映射的权重不训练，但输入特征的梯度不能截断；代码保留该输入 VJP，并使用原稳定 sigmoid 导数。

## 5. 费用、真实后验和终端信息时序

新参考严格沿用原当前边费 convention：

\[
Q(s,a)=F_{p(s,a),b(s,a)}(V(s_-),V(s_+))-c(s,a).
\]

其中 \(c(s,a)\) 当前可测且确定；未来已发生或将发生的费用按递归约定在未来子值中进入。\(F\) 没有现金平移不变性，因此 \(F(v-c)\) 通常不等于 \(F(v)-c\)。资格保存这两个计算的反例。当前随机费用若在动作后才实现，需要重新注册其时序、与结果的联合律及效用聚合位置；本 profile 拒绝数组形式的当前随机费用，也没有用均值费用替代它。

有限可复现例中未知目标 Y 固定为 0/1，信号核为 \(K(e\mid Y)\)。同一轨迹重复反馈仍条件于**同一个** Y，不能每次重新抽目标。给定 belief \(\beta=P(Y=1\mid H_k)\)：

\[
P(e\mid H_k)=\sum_y\beta_k(y)K(e\mid y),\qquad
\beta_{k+1}(y)={\beta_k(y)K(e\mid y)\over P(e\mid H_k)}.
\]

只对正概率且真的可见的 e 建后继节点；独立自生成噪声满足 \(K(e\mid0)=K(e\mid1)\)，后验严格等于先验。

STOP 先固定输出 d，再按尚未知的目标律整合实际 0/1 正确性，终端风险参数固定 eta=4：

\[
S(\beta,d)=-\tfrac14\log\sum_y\beta(y)e^{-4\mathbf1_{d=y}}-c_{\rm stop}.
\]

当先验 1/2 时，其未扣费终端值约 .168749，而已知隐藏目标后选正确 d 得到 1；两者在 API 和信息结构上明确分开。终端为 CE，不妨碍中间仍使用原非熵隐式 NDU 核；这里没有把单一终端 CE 改名为递归 NDU。

查询与 STOP 各消耗一个物理预算单位；总预算 1..3，必须保留 STOP 单位。费用各在 [0,.1]，输出正确性在 [0,1]。对最多三步完整策略，由单调性和常量子值根向零收缩可归纳得其值在 [-.3,1]，因此预声明子值盒 [-.35,1] 覆盖全部资格子问题。该盒对全系数域满足 \(2AR\le.675<1\)。预算是抽象单位，不是测得的 FLOPs/延迟。

例中偏好特征可保持全零，或由可见 belief、上一观测、历史长度与剩余预算决定。它只是合成可见状态代理；没有运行原完整 all8 物理状态。比较这两种映射得到的效用变化不等于生成能力变化。

新有限参考允许确定动作，完整枚举每个可见历史上的 STOP0、STOP1、QUERY。原 QVI 的随机 actor 有 floor 约束并使用动作 CE；这里保留的是原隐式创新核和费用时序，**没有声称两套控制可行域相同**。在新有限策略集上的最优性由上节证明，不能直接移植成原受约束 actor 的最优性。

## 6. 可执行资格与实现边界

执行：`PYTHONDONTWRITEBYTECODE=1 python verify_weighted_implicit_feedback.py --output qualification.json`。核实现只依赖标准库；资格在提取运行原数学函数时额外用 NumPy。

- 二分结果与 100 位 Decimal Newton 根比较；极稀有概率采用 400 位。
- 子值、概率、rho/kappa/A、八维特征输入做独立中心差分；端点不伪造概率导数。
- q=1/2 与逐字节核验的原 `implicit_pair` 数学函数比对；数学助手摘录有来源 blob，完整物理加载器没有被宣称运行。
- 真实反馈 Bellman 与从原始 joint target/history law 独立计算的所有有限策略比对；实现 posterior helper 不参与 oracle 计算。
- 覆盖独立噪声、真实信息、完美信号、非对称信号、确定结果类、目标先验端点、预算与费用。
- 非法参数、负梯度风险值域、虚构零概率子值、缺失可行子值、随机当前费用均有拒绝回归。

`qualification.json` 是实测数值范围与确切哈希的来源。证明针对精确实数模型；这些浮点测试没有建立 directed-rounding 证明。未读取 benchmark，没有训练真实媒体模型，没有评估新方法的真实任务收益。当前闭合的是原离散核接入真实二元可见反馈的数学与参考实现。接入实际 QVI 状态、真实媒体条件律、可观测联合信号、学习核的全链梯度、受约束 actor 和预注册未来样本评估，仍须各自完成。
