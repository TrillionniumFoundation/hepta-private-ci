# 严格联合 CE 到连续控制的局部一致性

本文把已注册的联合 certainty equivalent（CE）语义写成受控扩散、有限强度 reset 和预算状态的短时生成元公式。这是标准生成元／链式法则在当前 profile 下的推导，不宣称新的一般 NDU 定理，也不改变任何已冻结实验或训练结果。已有有限递归、law 导数与误差链来源见 [DERIVATION.md](DERIVATION.md) 及文末固定版本。

[Merton 1971](https://www.sfu.ca/~kkasa/Merton_71.pdf) 提供连续状态、预算和动态控制的建模模板；其金融财富结构及特定效用下的闭式解不自动适用于生成质量。[Duffie–Epstein 1992](https://people.bu.edu/lepstein/files-research/SDU1992.pdf) 研究递归效用、相应性质的充分条件和光滑 Markov 情形的 HJB；引用该文不替代这里所需的正则性、存在性或比较原理证明。

## 1. 状态、费用与 reset 的约定

令 \(z=(s,B)\)，其中 \(s\) 是足够的控制信息状态，\(B\) 是剩余物理预算。真实生成器的 \(s\) 可能需要 latent、求解 cursor、缓存、已交付部分和隐状态的 belief；初始 encoder 向量本身是否足够，必须由条件转移的 Markov 性确认。给定可预测控制 \(a\)，考虑

\[
dS_t=b^a(t,Z_{t-})\,dt+\sigma^a(t,Z_{t-})\,dW_t
 +\int_E\!\left[R^a(t,Z_{t-},e)-S_{t-}\right]N^a(dt,de),
\qquad dB_t=-c_B^a(t,Z_t)\,dt .
\]

这里 \(N^a\) 使用**未补偿**计数测度，补偿子为 \(\nu^a(t,Z_{t-},de)dt\)，且总强度有限；\(b^a\) 是这一约定下的 drift。若改用补偿测度，必须同时调整 drift，不能重复加入 jump 的一阶项。此式 reset 只改变 \(S\)，不返还已经使用的预算。另有 reset 工作费时，必须在预算的 jump law 中显式加入，本文公式尚未包含这种额外费用。

阈值首次到达（first passage）触发的 reset 是 hitting-time／边界机制，通常不能直接当作上述具有有限强度 \(\nu^a dt\) 的 Poisson jump。它需要另外的传输、reset／renewal 边界条件或相应的扩大状态；式 (1) 的有限强度积分不能替代这些边界机制。

设 \(c_B^a\ge0\) 表示物理工作率，\(c_U^a\ge0\) 表示效用费用率，\(r^a=-c_U^a\)。两类费用不必同单位。折扣率 \(\delta^a\ge0\) 和风险图 \(\rho(t,z)\ge0\) 在当前前状态观察后固定，不能由当前步的未来噪声选择。

对确定控制 \(a\) 和小步长 \(\Delta>0\)，定义

\[
(\mathcal T_\Delta^a\phi)(t,z)
=r^a(t,z)\Delta+
 \operatorname{CE}_{\rho(t,z)}
 \left[e^{-\delta^a(t,z)\Delta}\phi(t+\Delta,Z_{t+\Delta}^a)\mid Z_t=z\right],
\quad
\operatorname{CE}_\rho(X)=-\rho^{-1}\log\mathbb E[e^{-\rho X}].
\]

\(\rho=0\) 按条件期望延拓。以下生成元记号 \(Z_\Delta\) 表示从当前时刻 \(t\)、状态 \(z\) 出发，经过 \(\Delta\) 的状态。可预测的当前费用在确定动作下可移出 CE；对随机动作应保留动作、费用、后状态的联合 law。确定折扣 \(d=e^{-\delta^a\Delta}\) 对应的内层风险仍是 \(\rho d\)：\(r^a\Delta+d\,\operatorname{CE}_{\rho d}(\phi_{\mathrm{next}})\)，而不是 \(r^a\Delta+d\,\operatorname{CE}_{\rho}(\phi_{\mathrm{next}})\)。

## 2. 局部一致性所需条件

下面是一个有条件的短时一致性陈述。它不先验断言真实值函数光滑。

1. 在一个预算可行域的内部紧集 \(K\) 上研究测试函数 \(\phi\)：时间至少 \(C^1\)，空间至少 \(C^3\)，相关导数局部有界；\(\phi\) 在可能到达的 reset 像上也有界。可直接采用全局有界光滑测试函数，或在足够大的局部化域上停止过程并控制退出余项。
2. 控制集合有限，或是具备下述**一致**条件的紧集合。\(b,\sigma,c_B,r,\delta,\rho\) 在所用域上有界，\(\rho\in[0,\bar\rho]\)，\(\nu^a(E)\le\Lambda<\infty\)。采用保证局部非爆炸 Markov 过程及其生成元展开的系数／reset 连续性、局部 Lipschitz 和可积性条件。
3. 明确要求转移满足生成元一致性：对本文出现的光滑指数测试函数族，\(\mathbb E_z[f(Z_\Delta^a)]=f(z)+\Delta L^af(z)+o(\Delta)\)，余项对 \(z\in K,a\) 一致；指数及时间展开可在期望下进行。全局有界测试函数、相应的 Feller／生成元域条件是一种充分设置。只得到逐动作点态余项时，不能未经证明把极限移过 \(\sup_a\)。
4. 当前讨论不跨越可行掩码或 STOP 边界；路径预算必须可行。例如有界工作率下，内部状态取足够小的 \(\Delta\)。边界由各自的状态约束和终止合约处理。

令 \(A^a=\sigma^a(\sigma^a)^\top\)，在固定的 \((t,z)\) 省略系数参数。空间生成元为

\[
L^af=b^a\!\cdot\nabla_s f-c_B^a\partial_B f+
\tfrac12\operatorname{tr}(A^aD^2_{ss}f)
+\int_E[f(R^a(s,e),B)-f(s,B)]\,\nu^a(de).
\]

风险和折扣在生成元作用于后状态时均是当前前状态的常数。

## 3. 局部一致性公式与证明

定义 \(\Delta_e\phi=\phi(t,R^a(s,e),B)-\phi(t,s,B)\)。在上述条件下，对每个固定前状态，

\[
\frac{\mathcal T_\Delta^a\phi-\phi}{\Delta}
\longrightarrow
\partial_t\phi+b^a\!\cdot\nabla_s\phi-c_B^a\partial_B\phi
+\tfrac12\operatorname{tr}(A^aD^2_{ss}\phi)-\delta^a\phi+r^a
-\frac{\rho}{2}\|(\sigma^a)^\top\nabla_s\phi\|^2
+\int_E J_\rho(\Delta_e\phi)\,\nu^a(de),
\tag{1}
\]

其中 \(J_\rho(x)=(1-e^{-\rho x})/\rho\)，且 \(J_0(x)=x\)。

**证明。** 先取 \(\rho>0\)，保持当前 \(\rho,\delta^a\) 固定。记
\(M=\partial_t\phi+b^a\cdot\nabla_s\phi-c_B^a\partial_B\phi+\frac12\operatorname{tr}(A^aD^2_{ss}\phi)-\delta^a\phi\)。
指数复合的空间导数为

\[
\nabla_s e^{-\rho\phi}=-\rho e^{-\rho\phi}\nabla_s\phi,\qquad
D^2_{ss}e^{-\rho\phi}
=e^{-\rho\phi}\left(\rho^2\nabla_s\phi\nabla_s\phi^\top-\rho D^2_{ss}\phi\right).
\]

将其代入生成元，同时展开时间和 \(e^{-\delta^a\Delta}\)，得到

\[
\mathbb E_z e^{-\rho e^{-\delta^a\Delta}\phi(t+\Delta,Z_\Delta^a)}
=e^{-\rho\phi(t,z)}
\left[1+\Delta\left\{-\rho M+
\tfrac{\rho^2}{2}\|(\sigma^a)^\top\nabla_s\phi\|^2
+\int_E(e^{-\rho\Delta_e\phi}-1)\nu^a(de)\right\}+o(\Delta)\right].
\]

对方括号取 \(\log(1+x)=x+o(x)\)，乘 \(-1/\rho\)，再加 \(r^a\Delta\)，即得 (1)。在 \(\rho=0\) 时直接对条件期望用生成元展开得到相同极限；有界 \(\phi\) 与有限强度也给出 \(J_\rho\to J_0\) 的支配收敛。若要求对接近零的 \(\rho\) 一致，需将指数／对数余项按该有界参数族统一控制，而不能仅把固定 \(\rho\) 的余项形式上除以 \(\rho\)。证毕。

两个符号检查不需要额外数值实验：扩散项中的风险修正非正；对所有实数 \(x\)，\(J_\rho(x)\le x\)，故 jump 风险修正也不超过对应的期望 jump 增量。有限强度的 jump 幅度可为 \(O(1)\)，其所有阶指数项都以 \(O(\Delta)\) 进入；不能把 reset 项统一截断成均值减方差。

这没有证明数值格式收敛、HJB 解存在唯一、BSDE 解存在、最优策略可实现，或神经网络优化全局收敛。证明这些还需要稳定性、边界处理、比较原理／可积性等额外条件。特别是原 [H4 协议](PROTOCOL.json) 和[固定转移协议](../LEARNING_PROTOCOL.json) 没有构造 \(\Delta\to0\) 的模型族：固定的成功／干扰概率不能不加缩放就解释为有限 jump 强度。

## 4. 连续控制与合法 STOP

令 \(\mathcal H^a[V]\) 表示 (1) 右边去掉 \(\partial_t V\) 的部分。若另有适用的动态规划原理及足够光滑值函数，则继续区域的形式 HJB 是

\[
\partial_tV+\sup_{a\in\mathcal A_{\rm adm}(t,z)}\mathcal H^a[V]=0.
\]

STOP 仅在当前包已满足交付合约、且剩余预算足以支付 emission 时可选，记该域为 \(\mathcal D\)。这里 emission 是有注册即时费用的终止动作；若还需随机运行时长，则应使用第 6 节的动作合约。设 \(G\) 已扣除 emission 的效用费用，物理 emission 费用由 \(\mathcal D\) 的预算条件检查。在 \(\mathcal D\) 内，最优停止条件是

\[
\max\left\{G-V,\ \partial_tV+\sup_a\mathcal H^a[V]\right\}=0.
\tag{2}
\]

因此 \(V\ge G\)，继续算子不大于零；严格继续区域 \(V>G\) 上继续算子为零。\(\mathcal D\) 外不施加不存在的 STOP 障碍，只使用可行动作方程。终时 \(V(T,z)=G(T,z)\) 只适用于允许终止交付的状态；其他状态应使用预先定义的失败合约或判为不可行。不能为了得到有界值而给不可交付状态虚构免费输出。

式 (1) 没有 \(\nabla\rho\) 或 \(\nabla\delta\)：它们是这一步的前状态参数。若把 \(\rho(t,Z_\Delta)\) 放进同一步指数，就改变了条件效用定义。下一步会使用下一步观察到的风险值，这是递归，而非在当前生成元里对外部风险图求空间导数。

若仅在继续动作间抽取 \(a\sim\pi(\cdot\mid z)\)，对严格联合 CE 展开得到一阶项 \(\sum_a\pi_a(\partial_tV+\mathcal H^a[V])\)。无额外约束或混合奖励时，对该 simplex 的最大化仍可取确定动作；不能凭“portfolio”名称推出最优内部混合比例。连续时间有限 STOP hazard 还要求相应每步停止概率为 \(\lambda_{\rm stop}\Delta+o(\Delta)\)；固定离散 softmax 的停止概率本身不是这一缩放结论。

## 5. 时间分配的协方差不等于金融持仓协方差

假设各模态有独立内部 Brownian 噪声，内部时间满足 \(d\tau_m=u_mdt\)、\(u_m\ge0\)、\(\sum_m u_m\le1\)。这一明确模型产生

\[
dS_t=\sum_m u_m b_m\,dt+\sum_m\sqrt{u_m}\,\sigma_m\,dW_t^m,\qquad
A(u)=\sum_m u_m\sigma_m\sigma_m^\top .
\]

Brownian 时间变化的方差按 \(u_mdt\) 缩放，所以扩散系数是 \(\sqrt{u_m}\)。有共同噪声时必须重新指定其交叉协方差；独立公式不能直接复用。相反，同一物理时间下线性金融敞口 \(w\) 对已定义资产收益的方差是 \(w^\top\Sigma w\)。随机路由、交替运行多个生成器、线性平均输出和金融持仓是不同动力学假设。

在独立噪声、线性时钟／成本系数的上述例子中，生成元对 \(u\) 可以是线性的，未必产生 Merton 式内部最优持仓。任何分散化收益、协同生成或内部最优解，都需要来自实际的耦合动力学、约束、费用或交付效用，不能预先把 \(u^\top\Sigma u\) 填进去作为结论。

## 6. 可变动作时长必须保留联合 law

若将持续随机时间 \(\tau\) 的整个动作定义为一个原子决策／效用结算区间，应使用它的联合条件 law
\((a,\tau,C_U,C_B,S',\text{reset/path events})\)。分支值是

\[
X=-C_U+D\,V(t+\tau,S',B-C_B),\qquad
D=\exp\!\left(-\int_0^\tau\delta(t+v,Z_v,a)\,dv\right),
\quad \operatorname{CE}_{\rho(t,z)}(X).
\]

\(C_U\) 是该原子动作合约规定的效用费用。若动作内部仍保留随状态变化的多步风险递归，端点 joint law 仍不足以把它折成一次 CE；还须保留其内部递归评价，不能把普通费用总和冒充递归结算结果。

随机 \(D\) 不能拉出 CE，也不能简单指定一个固定内层 \(\rho D\)。\(C_B\) 的路径可行性要按真实 joint law 检查。仅以 \(\mathbb E[\tau]\) 代替 \(\tau\) 一般错误：即使 \(\rho=0,V\equiv v>0\)、\(\tau\in\{0,2\}\) 等概率，\(\mathbb E[e^{-\delta\tau}]v=(1+e^{-2\delta})v/2>e^{-\delta}v\)（\(\delta>0\)）；平均时长为 1 也不能保证预算 1 不被某条时长 2 的路径超出。

不缩小的随机时长是 semi-Markov 递归问题。要转成 (1)，必须另外给出短时族、矩条件及生成元收敛；“用平均 NFE／平均延迟代替实际动作时钟”不是证明。

## 7. 训练参数的完整导数仍然服从链式法则

对固定参考表示下的有限原子 \(p_i(\theta),x_i(\theta)\)，或满足换微分积分条件的共同密度表示，定义

\[
Z=\sum_i p_ie^{-\rho x_i},\quad
\widetilde p_i=p_ie^{-\rho x_i}/Z,\quad C=\operatorname{CE}_\rho(x).
\]

固定 \(\rho>0\) 时的完整导数为

\[
\nabla_\theta C
=\sum_i\widetilde p_i\nabla_\theta x_i
-\frac1\rho\sum_i\frac{e^{-\rho x_i}}{Z}\nabla_\theta p_i.
\tag{3}
\]

正概率支撑上第二项也可写为 \(-\rho^{-1}\mathbb E_{\widetilde p}[\nabla_\theta\log p_i]\)。固定结构零使用未除以 \(p_i\) 的写法或限制到固定支撑；支撑／可行掩码变化处不能套用普通光滑公式。若同时采用 reparameterization，必须选定一致表示，不能把同一随机变化同时作为 law 导数和路径导数计两次。

若 encoder 或其他参数改变当前前状态，进而使外部风险图的复合值 \(\rho(\theta)\) 改变，还应在 (3) 加

\[
\frac{\mathbb E_{\widetilde p}[x]-C}{\rho}\,\nabla_\theta\rho.
\tag{4}
\]

这与“局部 HJB 没有 \(\nabla_s\rho\)”并不冲突：一个是给定前状态的短时生成元，另一个是改变该前状态的总参数微分。固定 \(\rho=0\) 时 (3) 的极限是 \(\sum_i p_i\nabla x_i+\sum_i x_i\nabla p_i\)；若也允许风险参数变化，其风险方向导数为 \(-\tfrac12\operatorname{Var}_p(x)\nabla\rho\)。当前已执行 H4 实验只训练 policy，固定前状态及风险／折扣表，所以没有遗漏这种 encoder 方向。

以第 6 节的可微分支为例，令 \(V_\theta'=V_\theta(t+\tau,S',B-C_B)\)，则

\[
\nabla_\theta x
=-\nabla C_U+(\nabla D)V_\theta'
+D\left[(\partial_\theta V_\theta)_{\rm fixed\ arguments}
 +\partial_tV_\theta'\nabla\tau
 +(D_\theta S')^\top\nabla_sV_\theta'
 +\partial_BV_\theta'(\nabla B-\nabla C_B)\right].
\]

若 \(S'=R_\theta(\Phi_\theta(E_\theta(\text{input}),a,\epsilon),e)\)，其导数包含 reset、生成动力学和 encoder 的全部相应 Jacobian；动作／事件 law 改变还由 (3) 的 law 项负责。不可微事件要用适用的有限枚举、有效 score 表示或合法 reparameterization，不能把真实依赖关系直接设为零。

对于有限递归中继续分支 \(x_i=-c_i+D_iV_{\rm next,i}\)，其 value adjoint 为 \(\partial C/\partial V_{\rm next,i}=\widetilde p_iD_i\)，停止分支不传递继续 value adjoint。物理路径质量仍按 \(p_i\) 传播，既不使用风险倾斜，也不以折扣返还工作量。显式 adjoint 是组织链式法则的一种方式；写出解析 adjoint、以 HIA 实现算子或替换部分自动微分，都不证明整个 encoder／生成器训练已不需要反向求导。

## 8. 可实现边界与前序来源

本文新交付的是当前 joint profile 的连续控制接口推导，未执行新训练或新的扩散实验。要接真实生成器，仍需冻结真实状态／交付定义、校准短时 drift/covariance/reset 与完整费用、提供合法动作／budget 边界，再验证离散算子的生成元一致性和 controller／encoder 的实际梯度。

- [既有单调 CE、state-dependent 参数及单步验证](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1d09b070c5e15400890483171d53275154f5d289/experiments/multimodal_output_portfolio/control_20261214)：MONOTONE_NDU_RECURSION_ZH.md、MONOTONE_CE_REPORT_ZH.md。
- [既有 law／风险／折扣梯度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1623d7d57460810f42101669b00e70ed435f0f16/experiments/multimodal_output_portfolio/control/recursive_ndu/LAW_GRADIENT_ZH.md) 与 [risk adjoint／physical occupancy 区分](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1623d7d57460810f42101669b00e70ed435f0f16/experiments/multimodal_output_portfolio/control/recursive_ndu/RECURSIVE_ADJOINT_ZH.md)。
- [既有控制误差链及预算掩码限制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1623d7d57460810f42101669b00e70ed435f0f16/experiments/multimodal_output_portfolio/control/continuation_20261217/CONTROL_ERROR_CHAIN_ZH.md)；本轮有限训练的 [DERIVATION.md](DERIVATION.md) 和 [RESULT_ANALYSIS.md](RESULT_ANALYSIS.md)。
- Merton, R. C. (1971), *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*, Journal of Economic Theory 3, 373–413；Duffie, D. & Epstein, L. G. (1992), *Stochastic Differential Utility*, Econometrica 60(2), 353–394。原文链接见开头；本文不把局部 CE 计算升级为这些文献全部公理／存在性结论。
