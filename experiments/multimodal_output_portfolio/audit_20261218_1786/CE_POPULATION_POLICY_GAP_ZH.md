# 从 CE 条件总体 excess loss 到单步策略误差

本文给出固定 target law 下的校准关系，衔接 `masked_ndu_targets_zh.md` 的 proper loss 与动作选择。所有总体风险、覆盖和统计偏差条件都是需要另外满足的假设；本文没有执行实验，也不将现有 fit 的训练损失或数值残差解释为这些条件已获验证。

## 1. 固定对象与可积性

令 H 为动作前可见的信息，合法动作集 A(H) 有限且非空，风险参数 0<=eta<=eta_max 可以包含在 H 中。固定目标、单位、策略/continuation 版本及条件分布 P(X|H,a)。比较不同预测器时，不能同时改变这份 target law。总体评估中的 q(H,a) 必须对动作前信息可测，不能读取待预测的未来标签；已由训练数据选出的预测器可先条件于训练过程，再讨论新的评价 target。

对 eta>0，假设条件 E|X| 和 E exp(-eta X) 有限，预测值有限；对 eta=0，假设条件二阶矩有限。有界 X 和有界 q 是简单的充分条件。定义

\[
\ell_\eta(q,x)=\frac{e^{\eta(q-x)}-1-\eta(q-x)}{\eta^2},\qquad
\ell_0(q,x)=\tfrac12(q-x)^2,
\]

以及条件总体风险 L_eta(q|H,a)=E[ell_eta(q,X)|H,a]。其无约束 Bayes 预测为

\[
q^*(H,a)=\mathrm{CE}_\eta[X|H,a]
=-\eta^{-1}\log E[e^{-\eta X}|H,a],\qquad
q^*_0(H,a)=E[X|H,a].
\tag{1}
\]

下文所有总体积分也须有限。若把条件观测值解释为更换动作后的受控价值，仍需相应的信息充分性、覆盖与条件 law 可识别性；签名或样本配对本身不建立这一解释。

## 2. 精确 excess 恒等式与平方下界

记 delta=q-q*，条件总体 excess 为 E_eta=L_eta(q|H,a)-L_eta(q*|H,a)。直接代入 exp(eta q*) E exp(-eta X)=1，得

\[
\mathcal E_\eta
=\frac{e^{\eta\delta}-1-\eta\delta}{\eta^2}
=\delta^2\int_0^1(1-t)e^{\eta t\delta}\,dt.
\tag{2}
\]

eta=0 时按平方损失的定义，E_0=delta^2/2；积分表达式同样成立。式 (2) 不需要 q* 可由所选有限参数类表示。

若所有相关 H,a 上 |delta|<=B，且 eta<=eta_max，则

\[
\mathcal E_\eta\ge\tfrac12 e^{-\eta_{\max}B}\delta^2.
\tag{3}
\]

证明是在 (2) 中用 exp(eta t delta)>=exp(-eta_max B)，再积分 1-t。若 X 与预测值 q 都在同一已知区间 [L,U]，则 CE 也在该区间，可取 B=U-L。若没有这样的范围或其他曲率下界，不能直接使用本文的统一常数。

## 3. 统一条件 excess 与近似 greedy

假设每个相关 H,a 都有 E_eta(H,a)<=epsilon，则由 (3)，

\[
|q(H,a)-q^*(H,a)|\le e,
\qquad e=\sqrt{2e^{\eta_{\max}B}\epsilon}.
\tag{4}
\]

令候选 actor 满足 q(H,ahat)>=max_a q(H,a)-tau(H)，其中 tau(H)>=0，所有动作均属同一合法集合。取 a* 为 q* 的最大化动作，逐项相减即得

\[
0\le q^*(H,a^*)-q^*(H,\widehat a)
\le |q^*(H,a^*)-q(H,a^*)|
+|q(H,\widehat a)-q^*(H,\widehat a)|+\tau(H)
\le 2e+\tau(H).
\tag{5}
\]

exact greedy 对应 tau=0；常数近似误差加 tau，状态相关误差在取期望后加相应 E[tau(H)]。这是同一 target/continuation 下的单步动作价值差，不自动等于整个新策略的多步 NDU 差。

## 4. Action 加权总体风险与状态分布变化

令 mu 为评价 H 的分布，nu(a|H) 为固定、归一化的动作权重。假设对全部相关动作 nu(a|H)>=nu_min>0，且

\[
E_{H\sim\mu}\sum_a\nu(a|H)\mathcal E_\eta(H,a)\le\epsilon.
\tag{6}
\]

由 (3)，max_a |delta_a|^2<=sum_a nu(a|H) delta_a^2/nu_min。对 (5) 的前两项用 2 max_a |delta_a|，再用 Cauchy/Jensen，得到

\[
E_\mu[q^*(H,a^*)-q^*(H,\widehat a)]
\le 2\sqrt{\frac{2e^{\eta_{\max}B}\epsilon}{\nu_{\min}}}
+E_\mu[\tau(H)].
\tag{7}
\]

nu 可以是行为动作分布；也可以在真实 propensity、支持与加权条件满足时是另行声明的分布。只知道一个 action 有若干样本，不能据此断言逐状态 nu_min>0，更不能填造未选动作的标签。

若部署状态分布 mu' 满足 dmu'/dmu<=C，且目标 law、合法动作、范围与 nu_min 条件在部署支持上仍成立，则非负 excess 在 mu' 下至多 C epsilon。因此 (7) 中 epsilon 换为 C epsilon，近似 actor 项换为 E_mu'[tau(H)]。没有绝对连续性及有界密度比时，训练/行为状态分布的平均界不能直接转给部署 occupancy；多步部署还需逐步条件及相应递归误差传播。

## 5. 受限参数类、经验风险与 ridge 的不同误差

定义未正则化的总体风险

\[
L(q)=E_\mu\sum_a\nu(a|H)L_\eta(q(H,a)|H,a),\qquad L^*=L(q^*).
\]

若 qhat 属于受限类 F，则

\[
L(\widehat q)-L^*
=\bigl[L(\widehat q)-\inf_{q\in\mathcal F}L(q)\bigr]
+\bigl[\inf_{q\in\mathcal F}L(q)-L^*\bigr].
\tag{8}
\]

第二项是表示/approximation gap；只有类内优化 gap 小，不能把它省略。式 (2) 是相对无约束 CE 的恒等式，并不声称共享有限特征类可实现该 CE。

更具体地，设同一固定目标下的经验风险为 Lhat。若在一个已明确的统计事件上，sup_{q in F}|Lhat(q)-L(q)|<=delta_gen，并且 qhat in F 对 Lhat+lambda Omega 的优化 gap 至多 epsilon_opt，lambda>=0，则对任意 q in F，

\[
L(\widehat q)-L^*
\le L(q)-L^*
+\lambda[\Omega(q)-\Omega(\widehat q)]
+\epsilon_{\rm opt}+2\delta_{\rm gen}.
\tag{9}
\]

证明依次使用 L(qhat)<=Lhat(qhat)+delta_gen、正则经验比较条件，以及 Lhat(q)<=L(q)+delta_gen。若 Omega>=0，可进一步丢去 -lambda Omega(qhat)，得到更松的非负正则代价 lambda Omega(q)。需要用于 (7) 的 epsilon 时，应使用 (9) 给出的未正则总体 excess 上界，而不是直接代入 ridge objective gap。

这里的统一统计偏差事件必须由实际采样、数据依赖、复杂度和可积性条件另行建立；若数据适应采集，也需要适合该过程的论证。经验损失、Cholesky/梯度残差、部署后整数参数残差、正则经验优化 gap、无正则总体 excess 是不同的量。本文没有为已收件的固定 law 拟合或自然生成任务证明 delta_gen、统一条件 excess、部署覆盖或多步改善。一般 NDU driver 也需要自身的监督与校准关系，不能直接套用熵 profile 的式 (2)。
