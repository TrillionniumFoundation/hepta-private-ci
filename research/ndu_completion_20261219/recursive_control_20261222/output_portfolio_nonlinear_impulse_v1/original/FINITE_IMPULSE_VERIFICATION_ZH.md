# 有限次即时动作下的 canonical NDU 验证恒等式

## 1. 连续生成率与即时动作分层

连续动作 a 决定生成过程的 drift、共享噪声、完成强度和资源消耗率。其 Hamiltonian 与单位时间的价值变化同量纲。即时 stop、launch、reset、切换则改变状态或直接交付终止收益，必须在价值/障碍层比较，不能与未积分的率直接取最大。

本稿限定原 canonical driver
fκ(y)=κ y(1+y/4)，0≤κt≤κbar，
以及 U、价值近似 v、终止收益 g 均落在原 [-4,0] 域。费用按照项目合同写入状态和最终收益；若已在 reset 后状态中扣费，下面的即时价值差不再额外减一次费用。本稿不引入另一套效用或免费操作。

策略只使用已公开信息。实际停止 τ≤T；即时动作次数 Nτ≤Nmax，其中 Nmax 为已知确定上限。这个上限排除无限次同刻切换。物理随机事件与控制动作同刻发生时，状态约定须明确“物理事件/观测 → 公开决策 → 实际 reset/扣费 → 终止判断”的顺序；输入记录保留各阶段状态。尚未观测的 future mark 不能用于选择动作。

## 2. 过程与正比较乘子

在各即时动作之间，状态有原实际受控生成元 L^a。L^a 包含物理 jump 的补偿约定，不能遗漏随机完成或使用混合漂移。给定 v∈C^{1,2}（或满足同一广义 Itô 条件），定义

\[
\mathcal R^a_v(t,x)=\partial_t v(t,x)+\mathcal L^a v(t,x)+f_{\kappa_t}(v(t,x)).
\]

第 j 个即时动作在 σj≤τ 发生，xj− 为该次公开决策后、实际 reset 前的状态，xj+ 为实际 reset/费用记录后的状态。记
Dj=v(σj,xj+)−v(σj,xj−)。
这里的 xj− 是动作内事件顺序标记；存在同刻物理 jump 时，它不冒充整个 càdlàg 过程的左极限。

给定同一实际策略的 NDU 过程
dU=−fκ(U)dt+dM^U，
终值 Uτ=g(Xτ)。因为没有另外的即时 utility 扣款，控制动作的成本已进入 X 和终值。若某合同确实包含额外即时 utility 支付，则须先重写该 BSDE 和即时项，不能直接沿用此式。

定义 secant 系数

\[
\alpha_t=\kappa_t\left(1+\frac{U_t+v(t,X_t)}4\right),\qquad
\Gamma_t=\exp\left(\int_0^t\alpha_s\,ds\right).
\]

于是 fκ(U)−fκ(v)=α(U−v)，即使 U=v 该定义也成立，且
−κbar≤α≤κbar、e^(−κbar t)≤Γt≤e^(κbar t)。
Γ 连续、正且有界。所有随机积分仍须满足停止后的期望为零条件，例如相应加权局部鞅属于 UI 类；有界 Γ 不能单独代替其可积性前件。

## 3. 有限次即时动作的精确恒等式

设 v 在实际状态路径上的 Itô 分解为

\[
dv=(\partial_t v+\mathcal L^{a_t}v)\,dt+dM^v+
\sum_j D_j\,\delta_{\sigma_j}.
\]

这里 Mv 只表示物理连续噪声与物理 jump 的鞅项，即时动作的完整增量单列。按前述事件顺序，这一分解也允许物理事件和即时动作同刻发生；它要求使用物理 reset 后、控制 reset 前的中间状态来分解总增量。

对 D=U−v 乘 Γ，并使用 Γ 的连续有限变差性质，得
d(ΓD)=−Γ Rv dt+Γ d(MU−Mv)−Σj Γσj Dj δσj。
停止后取条件期望，得到

\[
\boxed{
J^\pi-v(0,X_0)=
\mathbb E\!\left[
\Gamma_\tau\bigl(g(X_\tau)-v(\tau,X_\tau)\bigr)
+\int_0^\tau\Gamma_t\mathcal R^{a_t}_v(t,X_t)\,dt
+\sum_{\sigma_j\le\tau}\Gamma_{\sigma_j}D_j
\,\middle|\,\mathcal F_0\right].
}
\]

Γ 依赖该策略本身；不同策略的 Γ 不应相互替代。恒等式是每一实际策略、实际停止、实际费用路径上的等式。所有停止/鞅前件、可达域和随机规律均属于其合同。

## 4. 同一策略类上的上界与实际选择的下界

对每个合法策略的实际停止，假设
g(Xτ)−v(τ,Xτ)≤εB+；
对所有可达连续动作，Rv^a≤εR+(t)；
对所有合法即时动作，Dj≤εI+。
这些上侧条件必须对整个被比较策略类成立。

对选择后的实际策略 πhat，沿其自己的实际停止及动作要求
g−v≥−εB−，
Rv^ahat≥−εR−(t)，
Djhat≥−εI−。
下侧条件只需沿该已选择策略实际达到的事件，但不能用另一个策略的停止时间代替。所有 ε 非负，εR±(t) 为确定时间包络或同等的统一可核界。

令 V 为这个共同策略类的条件 essential supremum。由精确恒等式及 Γ 上界，

\[
V-J^{\widehat\pi}
\le e^{\bar\kappa T}(\epsilon_B^++\epsilon_B^-)
+\int_0^T e^{\bar\kappa t}
 [\epsilon_R^+(t)+\epsilon_R^-(t)]\,dt
+N_{\max}e^{\bar\kappa T}(\epsilon_I^++\epsilon_I^-).
\]

常数残差时，积分系数为 (e^(κbar T)−1)/κbar；κbar=0 时为 T。即时动作误差按实际次数求和，上式使用 Nmax 的保守确定界。不能把该项无声吸收到一个连续时间误差率中。

上侧终止条件通常来自 v≥g 的 stop 障碍及终端条件；下侧终止条件需确认实际停止发生在 v 与 g 足够接近的位置。仅在固定 T 上检查 v(T)=g，不足以覆盖任意提前停止。

## 5. 对控制器与训练的意义

二次配置或非线性近似控制器给出的 Hamiltonian 选择缺口，只进入连续选择的 εR−。它不自动给出即时动作的 εI−，也不确认 stop 的 εB−。即时动作须比较同一状态/费用合同下的 reset 后价值；实际停止须核 stop 障碍。

一个形式上的混合 HJB/QVI 写法是
max{g−v, Mv−v, ∂tv+sup_a L^a v+fκ(v)}=0，
其中 Mv 使用完整实际 reset 和费用后的状态；若有随机即时结果，还须按原信息时序使用相应条件 continuation value。本稿没有凭该形式方程宣称已证明一般 QVI 的存在、唯一性或神经网络逼近收敛；上面的验证恒等式与误差界有明确独立前件。

若 v 恰为原策略价值，并且新策略实际终止项、连续残差和即时增量全都非负，恒等式给 Jnew≥v(0,X0)。只有其 Γ 加权总和的条件期望严格为正时才得到严格提升。有限样本 proxy 变好不能代替这些前件。

实现应分别保留 continuous selection gap、instant reset value gap、stop-boundary gap 和实际事件顺序；已在状态扣除的费用不重复扣除。固定候选和真实任务评价仍应共享同一 NDU、同一预算和同一任务规律。
