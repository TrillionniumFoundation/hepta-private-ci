# 从设计边界到输入驱动 QVI 边界：隐式层与慢变反馈的性能界

日期：2026-12-19。本文新增两个不同层面的结果：由已验证的单元 QVI 边界构造可微的自洽边界层；在明确的连续慢变反馈类中，给出局部 QVI 阈值策略相对于完整耦合重置控制问题的显式次优界。它们没有把任意学习阈值重新命名为最优边界，也没有声称已求出一般非平稳耦合 QVI 的精确解。

## 1. 已有结论和当前实现

本稿依赖以下已有内容，不重复计为新成果：

- [`STATIONARY_RESET_QVI_THEORY_ZH.md`](../hcsn_audit_20261219/STATIONARY_RESET_QVI_THEORY_ZH.md)：固定物理参数、线性运行收益、固定重置及不应期的完整 QVI verification。
- [`TWO_REGIME_SEAM_INTERFACE_ZH.md`](../hcsn_audit_20261219/TWO_REGIME_SEAM_INTERFACE_ZH.md) 及 [`two_regime_v1/two_regime.py`](../hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py)：正 gap/立即循环两 regime 的 C¹ 边界、全状态原始值、真实事件梯度的拒绝面。
- [`CAUSAL_POPULATION_BOUNDARY_COMPOSITION_ZH.md`](../hcsn_audit_20261219/CAUSAL_POPULATION_BOUNDARY_COMPOSITION_ZH.md)：设计的概率流边界过滤器、同步反馈和有限离散 VJP。
- [`CONTINUOUS_FLOW_ACTIVITY_BOUNDS_ZH.md`](../hcsn_audit_20261219/CONTINUOUS_FLOW_ACTIVITY_BOUNDS_ZH.md)：适应性有界 margin 漂移下的持续事件量条件。
- [`feedback_continuum/FEEDBACK_THEORY_ZH.md`](../hcsn_continuation_20261218/causal_network/feedback_continuum/FEEDBACK_THEORY_ZH.md)：既有确定性群体自由边界/renewal 反馈适定性。

主线 [`hcsn_qvi.rs`](../../codex-rs/hepta-neuron/src/hcsn_qvi.rs) 的 `Model::step` 实际先计算
`target = LOW + SPAN * sigmoid(drive)`，再以 `RELAXATION * (target - boundary)` 推进边界。`phase_observations_with_fields` 使用 stationary 风格的 Call 和 `exp(-ks)*(2-exp(-ks))` 风险特征，但没有由固定正事件成本 K 和独立定义的运行收益中心 c 求解 target。`law_step` 正确使用相对漂移 `MU - velocity`。这些事实支持 moving-boundary 的有限推理语义，不单独证明 learned target 是该非平稳问题的最优自由边界。

以下新增机制必须定义自己的模型配置和目标；不能静默修改 HCSNQ001 checkpoint 的 166 参数语义。

## 2. 以运行收益中心作为输入：全局双 Lipschitz 的真实单元边界

固定 μ∈R、σ,ρ,r,a,K>0 及 reset H∈R。活动过程是
\(dX=\mu dt+\sigma dW\)，运行收益为 a(X−c)，每次重置支付 K，不应期 r 内无收益且不能再次重置，结束后回到 H；不允许免费永久退出。仅让 c∈R 改变。记其已证明的最优值为 U(x;c)，最优边界为 \(\mathfrak b(c)\)。定义

\[
\lambda=\frac{\mu+\sqrt{\mu^2+2\sigma^2\rho}}{\sigma^2}>0,
\quad q=e^{-\rho r},\quad \varepsilon=1-q,
\quad F(y)=y+e^{-y}-1.
\]

两 regime 给出如下**统一逆映射**：

\[
\boxed{\mathcal C(b)=b+\frac\mu\rho+\frac1\lambda
       +\frac{\rho K}{a\varepsilon}
       -\frac{q}{\lambda\varepsilon}
          F\!\left(\lambda(H-b)_+\right).}
\tag{1}
\]

它满足 \(\mathcal C(\mathfrak b(c))=c\)。b<H 时由原 value-matching 方程直接整理；b≥H 时退化为立即循环边界的线性逆。令 y=λ(H−b)_+、D=1−qe^(−y)，则

\[
\mathcal C'(b)=D/\varepsilon\in[1,1/\varepsilon],\qquad
\boxed{\mathfrak b'(c)=\varepsilon/D\in[\varepsilon,1].}
\tag{2}
\]

两侧在 b=H 接为导数 1。由于 \(\mathcal C\) 连续严格递增且两端趋于正负无穷，它是 R 上的 C¹ 双射，(2) 给出全局双 Lipschitz 界。这样输入通过**固定目标函数中的 c** 改变最优边界，不会遭遇只读取 U 的 smooth-pasting 零状态斜率。

逆式可用来设计允许范围：想把 b 保持在 [b_lo,b_hi]，就把 c 保持在 [C(b_lo),C(b_hi)]。它不能证明一个事先任意选出的 threshold 原本就有独立的优化语义；先定义目标/参数，再验证其解是必要的。

数值实现宜用 F 的 expm1/小量级数，负 μ 时 λ 宜用有理化正根。原 two-regime API 另有有限精度域门；实数域定理不取消这些门。

## 3. 冻结当前本地状态的自洽边界层

第 i 个 cell 使用固定的本地物理参数及函数 \(\mathfrak b_i\)。把当前外生输入和本地状态汇为 s_i；这里 s_i 不读取远端内部状态。定义

\[
\boxed{b_i=\mathfrak b_i\!\left(s_i+\sum_jW_{ij}b_j\right).}
\tag{3}
\]

如果存在 h_i>0 和 γ<1 使 |W|h≤γh，则按加权 sup 范数，右端由 (2) 为 γ-contraction。因而任意 s 有唯一自洽解，固定点迭代全局收敛。条件等价于非负矩阵 |W| 的谱半径小于 1；常用的充分门是最大绝对行和小于 1。

令 D_c=diag(\(\mathfrak b_i'(c_i)\))。对固定物理参数，精确微分为

\[
\boxed{db=(I-D_cW)^{-1}D_c\,[ds+(dW)b].}
\tag{4}
\]

逆的加权范数≤1/(1−γ)。若 ε_min=min_i ε_i，则由反解 s=C(b)−Wb，进一步有

\[
\frac{\|\Delta s\|_h}{\varepsilon_{\min}^{-1}+\gamma}
\le\|\Delta b\|_h
\le\frac{\|\Delta s\|_h}{1-\gamma}.
\tag{5}
\]

因此这一输入到边界的代数层是有条件数界的可微信息通道。对于 DAG，可按拓扑顺序求值，唯一性不需要收缩门；Jacobian 的三角结构使相应 Neumann 展开有限，但大权重仍可放大误差。

这里的 s_i 在该次求解中必须冻结。如果在每轮候选 b_i 下重新计算本地 Call/Risk，从而把输入改成 s_i+φ_i(b_i)，就须把映射的本地反馈一起计入：若 |φ_i′|≤ℓ_i 且 \(\rho(|W|+\operatorname{diag}(\ell_i))<1\)，同样的加权 contraction 证明成立；精确微分中的逆应改成 \([I-D_c(W+\operatorname{diag}(\phi_i'))]^{-1}\)，右端还应加入本地 φ 参数变化。仅冻结 s 的式 (4) 不代表这个重新计算通道的梯度。

在边界目标、局部状态特征和其他物理参数均已知时，式 (1) 还给出精确的线性权重方程：

\[
\mathcal C_i(b_i^{(k)})=
\beta_i+U_i u^{(k)}+z_i^\top m_i^{(k)}+
\sum_jW_{ij}b_j^{(k)}.
\tag{6}
\]

其唯一直接求解需要设计矩阵满列秩；收缩预算和其他参数约束还须在求解/采用时满足。没有内部边界目标和可用本地状态时，(6) 不会由最终任务标签自动提供。它也不把自生成轨迹的恒等回归变成新学习信号。

式 (3) 是**互相一致的冻结单元最优边界**。它没有包含未来 s 的演化或策略改变 s 的后果，因此不能单凭 contraction 就称为完整非平稳网络的最优控制解。

## 4. 把 Call/Risk 变成有物理符号的边界反馈

另一条因果路线是不在每步解 (3)，而是把 c_i 保存为本地连续状态：

\[
\dot c_i=L_i\tanh\left(\beta_i-w_{C,i}C_i+w_{P,i}P_i
                      +\sum_jW_{ij}b_j+U_i u\right),
\quad b_i=\mathfrak b_i(c_i),
\quad w_{C,i},w_{P,i}\ge0.
\tag{7}
\]

C_i、P_i 只读本地活动/不应期状态；跨 cell 只传 b_j。c_i 在重置和释放时保留且连续，驱动可以跳变但不使 c_i 跳变。若初值问题适定，则 |ċ_i|≤L_i、|ḃ_i|≤L_i。

物理 X 的 μ_i、σ_i 保持固定，活动 margin S_i=X_i−b_i 的漂移为

\[
m_i=\mu_i-\mathfrak b_i'(c_i)\dot c_i.
\tag{8}
\]

保持其他瞬时变量固定，对驱动中的两个本地读出有

\[
\partial_{C_i}m_i=
L_i\mathfrak b_i'(c_i)w_{C,i}\operatorname{sech}^2(g_i)\ge0,
\quad
\partial_{P_i}m_i=
-L_i\mathfrak b_i'(c_i)w_{P,i}\operatorname{sech}^2(g_i)\le0.
\tag{9}
\]

所以 Call 抑制边界上升、恢复安全 margin；Risk 推高边界、减小 margin。这是通过运动边界产生的两种反馈作用，没有把“价值”直接当作未定义的力，也没有改掉单元 frozen QVI 的物理生成元。

如需固定有限网格允许范围，可将 (7) 改成
\(\dot c_i=\kappa_i[\widehat c_i(g_i)-c_i]\)，其中 \(\widehat c_i\) 平滑映入 [c_lo,c_hi]、初值也在该区间。区间不变且 |ċ_i|≤κ_i(c_hi−c_lo)；(1) 给出相应边界盒。新速度界仍须用于运动坐标 transport 的非负性/CFL 检查。

## 5. 连续慢变反馈下，相对于完整耦合控制的次优界

### 5.1 完整假设与目标

考虑有限个 cell，使用**共同固定折现率 ρ>0**。第 i 个物理参数 μ_i,σ_i,r_i,H_i,a_i,K_i 固定，σ_i,r_i,a_i,K_i>0；只有活动时 X_i 按常系数 Brownian 动力学演化。各 Brownian 可以相关，但在共同过滤下仍是 Brownian。控制动作仅为适应性的干预时机，每次支付 K_i，等待固定 r_i 后重置 H_i；不应期内不允许再次干预或取得运行收益，不允许免费永久退出。

所有比较策略使用**同一固定的 c 反馈模型、同一初态和外生输入**。对每个合法策略，c_i 必须适应、连续、绝对连续，在所有时间（包括不应期）满足统一的 |ċ_i|≤L_i，且 reset/release 不使任何 c_i 跳变。可由 (7) 或上面的有界目标过滤器保证；还要求相应受控过程适定。固定的 W/driver 属于模型，不在本定理的优化变量内。

目标是

\[
J^\pi=\mathbb E\left[\sum_i\int_0^\infty e^{-\rho t}
a_i(X_{i,t}-c_{i,t})1_{i,\mathrm{active}}dt
-\sum_i\sum_k e^{-\rho\tau_{i,k}}K_i\right],\qquad
V^*=\sup_\pi J^\pi.
\tag{10}
\]

它是一个明确的耦合重置控制目标，不是下游分类损失、语言建模损失或网络权重最优性。

### 5.2 关键的全两-regime 导数界

已有 U 对 c 的导数可以化为

\[
\partial_cU(x;c)=\frac a\rho
\left[e^{-\lambda(x-\mathfrak b(c))_+}\mathfrak b'(c)-1\right].
\]

结合 (2)，在两 regime 及状态阈值处统一有

\[
\boxed{-a/\rho\le\partial_cU(x;c)\le0.}
\tag{11}
\]

这是值函数的一阶导数；不需要声称真实 hitting/count 读出在接缝处存在普通导数。

### 5.3 必须保留不应期状态的候选函数

当前活动时取 Φ_i=U_i(X_i;c_i)；若还剩 d_i∈[0,r_i] 的不应期，则取

\[
\Phi_i=e^{-\rho d_i}U_i(H_i;c_i),\qquad \Phi=\sum_i\Phi_i.
\tag{12}
\]

活动期原 stationary QVI 的继续残差≤0，新增项只有 ċ_i∂_cU_i。等待期 ḋ_i=−1，恰有

\[
(\partial_t-\partial_{d_i}-\rho)
\big[e^{-\rho d_i}U_i(H_i;c_i(t))\big]
=e^{-\rho d_i}\dot c_i\partial_cU_i(H_i;c_i).
\tag{13}
\]

式 (13) 中 \(\partial_t\) 只表示 c(t) 的变化。它说明不应期也贡献受控的同阶残差，不能将等待阶段删掉。每 cell 任意阶段的新增残差绝对值≤a_iL_i/ρ。

干预时 c 连续，因原 obstacle 不等式，有
\(-K_i+e^{-\rho r_i}U_i(H_i;c_i)-U_i(X_i;c_i)\le0\)；在 X_i≤b_i(c_i) 时等号成立。释放时 d_i=0，候选值与 active X_i=H_i 完全匹配。这里没有另加未来 c(t+r) 的 jump 误差：它已由等待期残差 (13) 完整计入。

### 5.4 可积性、终端项与性能结论

固定正 r_i 排除单 cell 的 Zeno 干预；有限 cell 数使有限时间内总干预数有限。c_i(t) 至多线性增长。明确令
\[
M_{i,t}=\int_0^t\sigma_i1_{i,\mathrm{active}}(s-)\,dW_{i,s},
\qquad \langle M_i\rangle_t\le\sigma_i^2t.
\]
在当前活动区间，X_i 从 x_i,0 或最后释放的固定 H_i 出发；两者之间只累积该区间的漂移和 M_i 增量。因此逐路径有
\[
|X_{i,t}|\le\max(|x_{i,0}|,|H_i|)+|\mu_i|t+
2\sup_{s\le t}|M_{i,s}|.
\]
不应期的 X 可按记账约定置于 H_i；奖励和候选函数不读取其冻结的旧值。由 Doob 的 L² 不等式，\(\mathbb E\sup_{s\le t}|M_{i,s}|\le2\sigma_i\sqrt t\)，故对任意合法策略有
\(\mathbb E|X_{i,t}|\le\max(|x_{i,0}|,|H_i|)+|\mu_i|t+4\sigma_i\sqrt t\)。随机初态时相应要求有限一阶矩。
U_i 在 x 和 c 上至多线性增长：其 x 导数在 [0,a_i/ρ]，c 导数由 (11) 控制。故折现绝对收益可积，成本和由 r_i 的正间距控制，且
\(e^{-\rho T}\mathbb E|\Phi_T|\to0\)。
活动期空间导数有界，使有限时间局部 martingale 项可在期望下消去。U 在运动阈值处整体 C¹、分段 C²；smooth fit 消除空间 local-time 项。c 是有限变差，故没有额外的 c 二次变差或 X–c 交叉变差项。

将广义 Itô 公式逐 active/refractory 区间相加，加入干预成本并令 T→∞。任意策略的 stationary 残差及干预差≤0，而新残差积分至多

\[
E:=\sum_i\frac{a_iL_i}{\rho^2}.
\]

因此 \(V^*\le\Phi_0+E\)。选择策略 π_Q：每个 cell 活动时等到 X_i≤\(\mathfrak b_i(c_i)\) 即重置，不应期结束后按同一规则行动。在其等待区原 stationary 残差为 0，干预 matching 为等号，故 \(J^{\pi_Q}\ge\Phi_0-E\)。得到

\[
\boxed{0\le V^*-J^{\pi_Q}\le
2\sum_i\frac{a_iL_i}{\rho^2}.}
\tag{14}
\]

这是一条真正涉及内生耦合反馈的**有条件近最优界**；相同策略下 c 的未来可以随完整网络状态改变。它要求速度界对所有被比较的控制策略统一成立，而不仅沿一次训练 rollout 成立。L_i=0 时恢复已知 stationary 最优性；有限 L_i 时不宣布精确最优。减小 L_i 会改善该上界，也会限制输入响应速度，不能据此免费获得任务性能优势。

如果 c 有跳跃、直接带 Brownian 噪声、在重置时同时更新，或输入改变 μ/σ/r/H/a/K，上述残差分析须增加相应项。普通瞬时 c=f(X) 通常具有随机二次变差，不满足这里的假设。

## 6. 对开发与 BP 的准确含义

式 (4) 闭合的是代数边界层的梯度；式 (14) 给出固定目标下动态阈值策略的性能界。两者不是同一层面的结论。直接组合时应分别记录 frozen 最优边界、实际采用的运动边界和 c 状态；对边界再作额外滞后会破坏 π_Q 的精确 matching，需要另估策略误差。

连续 c 和 C¹ 的 b(c) 不保证单条 Brownian 首达时刻/重置路径对参数有普通逐路径导数。当前已验证的 population VJP 是**有限离散概率流**的导数；要解释为连续随机控制目标的梯度，还需正确的期望、moving-boundary 概率流/伴随及数值梯度收敛论证。若 c 由个体随机状态驱动，跨 cell 联合分布和相关性也不能由独立边缘均值自动闭合。

本文只新增解析推导；未改变现有 HCSNQ001 模型、未运行新训练、未宣称通用 BP 替代或全模态优势。下一步可独立验证 (1)–(6) 的数值层，再在明确的慢变 c 子类中实现 (7)、保留不应期状态，并检查实际速度/CFL 和目标残差。
