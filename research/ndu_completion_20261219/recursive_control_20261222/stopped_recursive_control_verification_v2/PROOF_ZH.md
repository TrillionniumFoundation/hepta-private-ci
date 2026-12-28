# 带预算边界的递归 NDU 控制：验证定理与近似最优差距

## 1. 目的与来源

encoder → forward generation → backward NDU 可以构成严格的随机控制问题。要把控制器称为 optimal output portfolio，还需要定义可行动作、真实预算、停止边界、公共信息和最优差距。本稿给出限定连续 profile 的充分验证定理，并合并 HJB 残差、动作求解误差与终端误差。

这是随机控制/标量 BSDE 工具在 Hepta 输出组合问题上的明确推导，不主张发明 HJB 或伴随方法。数值实现、自然多模态收益、全仓默认启用和 HIA 端到端执行各自需要实际证据。

Merton 原模型先规定资产价格与财富预算方程，再求消费/持仓控制。多模态生成的质量、费用和延迟不会自动满足同一种自融资关系，不能直接套用协方差逆乘收益向量的持仓公式。来源：Merton (1971), Journal of Economic Theory 3(4), 373–413，DOI 10.1016/0022-0531(71)90038-X，原文第三、四节：
https://www.sfu.ca/~kkasa/Merton_71.pdf

边界必须进入验证。Sethi–Taksar (1988), Journal of Economic Theory 46(2), 395–401，DOI 10.1016/0022-0531(88)90138-X 的出版社摘要讨论了满足形式 HJB 却因零财富附近边界行为而不可行的情形。本稿未声称阅读全文，也不直接移植其结论。
https://www.sciencedirect.com/science/article/pii/002205318890138X

## 2. 固定问题与真实可行性

固定外部任务、评价身份和原始公共输入 x0。X0=eθ(x0) 是合法初值的一部分；预算、时钟、等待输出、偏好和公开 belief 另按真实语义初始化。X 必须足以描述所声明控制问题。

本验证还固定该模型的 encoder、系数 b/σ/f/G、物理law、信息时序和可行类；第(1)式中的初值 x 对所有比较控制相同。V*(x) 是这个固定问题内的 policy 最优值，不是对所有 encoder/权重联合取上确界。若共享参数同时改变上述对象，须另建相应问题并证明跨该完整可行族的统一界，不能由本稿的 policy optimum 自动推出。

在有限时域 [0,T]，每个可行公共控制 a 对应
\[
 dX_t^a=b(t,X_t^a,a_t)\,dt+
 \sigma(t,X_t^a,a_t)\,dW_t,\qquad X_0^a=x. \tag{1}
\]
所有过程使用同一物理概率与公共过滤。过滤有 W 的 martingale representation 性质，允许已公开初始 σ 域。实际存在未表示的 jump/额外 martingale 时不使用本 profile。

D 是明确的开继续生成域，停止时间为
\[
 \tau^a=T\wedge\inf\{t:X_t^a\notin D\}. \tag{2}
\]
这是本连续 profile 已声明的强制停止。可达停止边界包括空间退出面 [0,T)×∂D，以及到期终端面 {T}×闭包(D)；v(τ,Xτ) 始终指相应连续迹，特别包含 τ=T 而 Xτ 仍在 D 内的情形。终止收益 G(τ,Xτ) 必须在 Fτ 可测，使用真实完成/中止规则，已发生费用和输出价值只进入一次。

A_adm 是非空且事先声明的可行公共控制类。每个控制下的 SDE、停止时间、评价及后述矩界须成立，并满足真实预算和任务约束。a_t∈A(t,X_t) 只是必要的局部约束；额外全路径约束不能被它代替。最终选择器必须属于 A_adm。

物理轨迹上的标量递归效用为
\[
 U_t^a=G(\tau^a,X_{\tau^a}^a)+
 \int_t^{\tau^a}f(s,X_s^a,a_s,U_s^a,Z_s^a)\,ds
 -\int_t^{\tau^a}Z_s^a\,dW_s. \tag{3}
\]
记 J(a)=U0^a，E0=E[·|F0]。允许非平凡已公开 F0 时，V*(x)=ess sup_{a∈A_adm}J(a)，涉及时刻0条件值的比较按 F0 几乎处处解释，过程不等式仍按注明的 dt×P 范围解释；F0 平凡时退化为通常的数值 supremum。目标身份固定；改写拟合评分器不等于提高 J。

我们不预先假设 V* 光滑，而是验证一个给定候选 v 能否提供上界、由可行控制达到，以及近似误差多大。

## 3. 正则与可积条件

f 对 (u,z) 一次连续可微，沿所有比较值及噪声坐标的连线满足
\[
 |f_u|\le L,\quad \|f_z\|\le K,\quad L,K<\infty,\ L\ge0. \tag{4}
\]
系数适应公共信息，控制下的 SDE/BSDE 良定；v∈C^{1,2}([0,T)×D)，在声明的可达停止边界有连续迹。

Itô 乘积和停止极限还要求统一可积性。一个足够范围是：有限 T，v及其所需导数/控制下的 b、σ 在所用域上一致有界；终值及 f(t,X,a,0,0)有四阶可积性；(U,Z)满足 S4×H4 估计。由(4)产生的随机指数有高阶矩，乘积局部化后可移除停时。这里 S4 与 H4 分别指 E sup_{t≤τ}|U_t|^4<∞ 与 E(∫_0^τ||Z_t||²dt)^2<∞；f(·,0,0) 的充分矩条件指 E(∫_0^τ|f(t,X,a,0,0)|dt)^4<∞，并对使用的控制类给出统一版本。用该 f(·,0,0) 条件控制 R 时，(4)还须覆盖从(0,0)到两条比较轨迹的连线；否则应直接验证相应 R 积分的矩界。一般增长系数须另给明确矩估计。

在若干采样轨迹上看到小残差，不等于证明全控制类的统一界。

## 4. 保留边界项的精确误差恒等式

固定 a∈A_adm，记
\[
 \bar U_t=v(t,X_t^a),\qquad
 \bar Z_t=\sigma(t,X_t^a,a_t)^\top\nabla_x v(t,X_t^a),
\]
\[
 R_t^a=v_t+\mathcal L^{a_t}v+
 f(t,X_t^a,a_t,\bar U_t,\bar Z_t),\quad
 \mathcal L^a v=b\cdot\nabla v+
 \tfrac12\operatorname{tr}(\sigma\sigma^\top D^2v). \tag{5}
\]
令 Δ=bar U−U^a、ΔZ=bar Z−Z^a，定义平均偏导
\[
 \alpha_t^a=\int_0^1 f_u(t,X_t^a,a_t,U_t^a+r\Delta_t,Z_t^a+r\Delta Z_t)\,dr,
\]
\[
 \beta_t^a=\int_0^1 f_z(t,X_t^a,a_t,U_t^a+r\Delta_t,Z_t^a+r\Delta Z_t)\,dr.
 \tag{6}
\]
由均值积分公式 f(bar U,bar Z)−f(U,Z)=αΔ+β·ΔZ，故
\[
 d\Delta_t=(-\alpha_t^a\Delta_t-\beta_t^a\cdot\Delta Z_t+R_t^a)\,dt
 +\Delta Z_t\,dW_t. \tag{7}
\]
定义正过程
\[
 d\Gamma_t^a=\Gamma_t^a\alpha_t^a\,dt+
 \Gamma_t^a\beta_t^a\,dW_t,\quad \Gamma_0^a=1. \tag{8}
\]
在 τ 后把 α、β 置0，将 Γ 延拓到 [0,T]。有界β对应的停止随机指数 M 是真鞅。确定时刻 E0Γt≤exp(Lt)，且 E0[1_{t<τ}Γt]≤exp(Lt)；对τ≤T也有 E0Γτ≤exp(LT)，因为 Γτ≤exp(LT)Mτ 且 E0Mτ=1。后一结论不是直接把确定时刻界代入随机时间，也不能换成 exp(L E0τ)。

Itô 交叉项抵消 −Γβ·ΔZ：
\[
 d(\Gamma^a\Delta)=\Gamma^aR^a\,dt+
 \Gamma^a(\Delta Z+\Delta\beta^a)\,dW.
\]
令 ξ^a=v(τ^a,Xτ^a)−G(τ^a,Xτ^a)，局部化后得到
\[
 \boxed{
 v(0,x)-J(a)=E_0\!\left[
 \Gamma_{\tau^a}^a\,\xi^a-
 \int_0^{\tau^a}\Gamma_t^aR_t^a\,dt\right].
 } \tag{9}
\]
此处 Γ 使用(6)的平均偏导，通常不同于参数伴随稿在一个 primal 上取 f_u/f_z 的 Γ，不能无条件混用。

## 5. 精确最优性的充分验证

若每个可行 a 都满足
\[
 \xi^a\ge0,\qquad R_t^a\le0\quad dt\times P\text{-a.e.}, \tag{10}
\]
则由(9)及Γ>0，v(0,x)≥J(a)，所以 v(0,x)≥V*(x)。

若还存在真正可行的 a*∈A_adm，其自己的轨迹上 ξ^{a*}=0、R^{a*}=0，那么同一恒等式给 v(0,x)=J(a*)。于是
\[
 J(a^*)=V^*(x)=v(0,x). \tag{11}
\]
这一验证不预先要求已知 V* 的 PDE 解。

常用充分条件是：v在全部相关停止边界等于G，并满足
\[
 v_t+\sup_{a\in A(t,x)}
 \{\mathcal L^a v+f(t,x,a,v,\sigma^\top\nabla v)\}=0. \tag{12}
\]
如果存在可测最大化选择器，且其反馈 SDE 良定、满足所有约束并属于 A_adm，那么它使(10)取等号。一个局部驻点、不可行点态最大化器或未验证的拟合函数，不能完成(11)。

## 6. 近似最优差距

以下 εB 为非负确定常数，εH、εP、δA 为 [0,T] 上非负可测且可积的确定函数。设所有可行比较轨迹的真实边界差和残差都有统一确定界
\[
 \xi^a\ge-\varepsilon_B,\qquad
 R_t^a\le\varepsilon_H(t), \tag{13}
\]
其中εB、εH均非负。由(9)有
\[
 V^*(x)\le v(0,x)+e^{LT}\varepsilon_B+
 \int_0^T e^{Lt}\varepsilon_H(t)\,dt. \tag{14}
\]
若实际候选 \hat a 可行，并满足
\[
 \xi^{\hat a}\le\varepsilon_B,\qquad
 R_t^{\hat a}\ge-\varepsilon_P(t), \tag{15}
\]
则
\[
 J(\hat a)\ge v(0,x)-e^{LT}\varepsilon_B-
 \int_0^T e^{Lt}\varepsilon_P(t)\,dt. \tag{16}
\]
因此
\[
 \boxed{
 0\le V^*(x)-J(\hat a)\le
 2e^{LT}\varepsilon_B+
 \int_0^T e^{Lt}[\varepsilon_H(t)+\varepsilon_P(t)]\,dt.
 } \tag{17}
\]

若完整点态 Hamiltonian sup 残差的绝对值≤εH(t)，而候选动作的 Hamiltonian 比其 sup 低至多δA(t)，则 R^{hat a}≥−εH−δA。取εP=εH+δA：
\[
 V^*(x)-J(\hat a)\le2e^{LT}\varepsilon_B+
 \int_0^T e^{Lt}[2\varepsilon_H(t)+\delta_A(t)]\,dt. \tag{18}
\]
δA包含实际动作求解器的全局最优差距。神经策略梯度为0不使δA自动为0；共享θ策略类也未必能逐状态实现独立最大化。

## 7. 表示误差与真实生成器

若已另外证明在同一个真实可行控制类上
\[
 \operatorname*{ess\,sup}_a|J_{\rm real}(a)-J_{\rm model}(a)|\le d_0, \tag{19}
\]
则候选的真实最优差距至多为(17)右端加2d0。分别对最优值和候选值应用一次(19)即得，不需把真实最优策略代换成模型最优策略。

(19)在同一初始公开条件及共同 policy 索引上比较可对齐的条件值；F0 平凡时其中 ess sup 即普通 sup。(19)须保持动作语义、公共信息、联合结果law和可行性。漏掉timeout、censoring、相关失败、费用或披露时序不能当成可任意忽略的小误差。若模型和真实预算可行集合不一致，先修复或明确共同可行类，再做差距转移。

## 8. 训练、推理与 HIA 接口

| 环节 | 必需对象 | 验收内容 |
|---|---|---|
| encoder | eθ与精确预算/时钟 | 初值seed完整；编码不等于状态充分性 |
| forward | b、σ、公共噪声与物理law | 真实生成器适配、联合律、可行性 |
| critic | v、梯度/曲率、递归终值 | 残差覆盖范围，统一界的依据 |
| portfolio actor | 可行动作与δA | 配额/费用/任务约束，合法完整策略 |
| inference | 已发生状态与剩余预算 | 重规划不重置费用、pending输出或时钟 |
| HIA/runtime | 数值核、VJP、计量与调度 | 同源算术及实际资源计量 |

可选Stop属于额外最优停止问题，通常需要障碍条件。reset、token、Done jump和信息披露需要混合/事件生成元及匹配条件。本稿只证明第2节固定连续退出域的命题。当前cohort的原始Done/Still分区与费用语义仍由事件图处理，不能以平均完成时间或连续终点分布替代。

## 9. 当前证据状态

这是 Root 推导、经 ep11_peer 独立全文审阅后修订的符号验证稿。原稿 eea433c5cb57b5af94903955d8bedf6391131c23 与独立审阅包 25137e2dda70aa1f57d7ab561f301f424a4183f1 均保留；本版采用其明确范围与可积性补充，并清理两处公式框的转义排版。四个符号回归已完成手工推导，尚未数值执行。未执行 Monte Carlo、PDE、训练、HIA 或 Rust 入口，未改 canonical NDU_FBSDE_SPEC.md、评价身份或运行控制。

与参数伴随稿94e13dad12158f383b8726d080b7864eb4dc0db8的分工：该稿求同一可微模型的参数梯度；本稿判断一个可行控制相对声明问题最优值的差距。两者的假设与Γ定义需分别核对。
