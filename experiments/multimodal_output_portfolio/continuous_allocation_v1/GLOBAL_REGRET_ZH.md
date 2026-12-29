# 连续反馈的局部误差如何进入整个 NDU 策略值

本稿沿用 PROOF_ZH.md 的状态、完整终止价值 G、允许策略、有限时域 T、真实动力学及 Riccati driver f，且 0≤r≤rbar。以下结论需要声明的全路径条件；单点二次最优解或经验 critic loss 不自动满足它们。

令

\[
 A_{\bar r}(H)=\int_0^H e^{\bar r s}ds
 =\begin{cases}(e^{\bar r H}-1)/\bar r,&\bar r>0,\\H,&\bar r=0.\end{cases}
\]

## 1. 真实值函数下的量化反馈

**推论 6。** 假设主稿定理 1 的真实 V 及允许反馈存在。以可行反馈 \hat u 替换精确反馈，并在沿 \hat u 的轨迹首次满足 V=G 时停止。要求这个状态解、停止时间及工作资源仍允许。若在继续域所有可达状态的 Hamiltonian 满足

\[
 0\le H(u^*)-H(\hat u)\le\bar\epsilon,
\]

则

\[
 0\le V(t,S)-Y_t^{\hat u,\hat\sigma}
 \le A_{\bar r}(T-t)\bar\epsilon.\tag{G1}
\]

证明。主稿式 (6) 中的残差 δ_s 恰为该 Hamiltonian 差，停止时终值差为0。差商 |a_s|≤rbar，所以积分因子 exp(∫_t^s a)≤exp(rbar(s-t))；对残差积分取期望即得 (G1)。若主稿命题 4 的 ν≤νbar、λ_max(K)≤Lbar 在所有这些状态成立，可取 εbar=4νbar·δ+2Lbar·δ²。单点测得的 ν、L 不能代替全路径统一界。证毕。

## 2. 近似 critic 的双重残差界

**定理 7。** 在原真实动力学、相同目标和相同停止域下，设一个固定 W∈[-4,0] 具有主稿定理 1 的可积正则性。要求 W≥G，并在 T/强制退出边界 W=G。定义真实系数下的残差

\[
 R_W=W_t+\sup_u\mathcal L^uW+f(t,S,W).
\]

假设在所有允许策略的整个可达域 R_W≤ε_H，在继续域 {W>G} 还有 R_W≥-ε_H，其中 ε_H≥0 为统一常数。上界必须覆盖随后取 supremum 的全部策略，不能只检查 \hat u 的轨迹。令允许反馈 \hat u 满足继续域中的

\[
 \sup_u\mathcal L^uW-\mathcal L^{\hat u}W\le\epsilon_u,
 \qquad\epsilon_u\ge0,
\]

并在 W=G 首次接触时停止，或在强制边界停止。假设该闭环和停止时间确实允许。则

\[
 0\le V(t,S)-Y_t^{\hat u,\hat\sigma}
 \le A_{\bar r}(T-t)(2\epsilon_H+\epsilon_u).\tag{G2}
\]

证明。对任意允许 (u,σ)，对 W 应用主稿式 (6) 的积分因子恒等式；该恒等式本身不要求残差非负。此时终值差 W_σ-G≥0，且

\[
 \delta^u=-R_W+\sup_v\mathcal L^vW-\mathcal L^uW\ge-\epsilon_H.
\]

正积分因子及其上界给 W-Y^{u,σ}≥-A_{rbar}(T-t)ε_H。对全部策略取 supremum 得 V≤W+A_{rbar}ε_H。对指定 \hat u，在停止前 δ^{\hat u}≤ε_H+ε_u，停止处 W=G，因此 W-Y^{\hat u,\hatσ}≤A_{rbar}(ε_H+ε_u)。两式相加得到 (G2)；下界来自 V 的 supremum 定义。证毕。

## 3. 可计算项与尚需校准的项

若用 W 的导数建立正定二次子问题，主稿 (12) 或 (13) 可为 ε_u 提供界；这些界仍必须覆盖所有可达状态。反馈量化、误差界和真实账户的允许性需要同时成立，不能只用实数单纯形可行性替代资源准入。

ε_H 是**真实状态系数和完整合法菜单下的统一 PDE 残差界**，不是训练样本平均 residual、经验回报差或单条已存轨迹的最大值。若只有统计/模型误差界，必须先把其共同事件、系数误差和全部漏项纳入 ε_H；本定理没有替实际数据建立这一界。障碍或终止价值不准确时还要另行加入相应边界误差。

本节沿用主稿控制无关 r 的基本模型。如果 r 随控制变化，应将 f^u 一并纳入 supremum 和策略 gap；不能只保留 L^u 的差而声称 (G2) 自动覆盖该扩展。

这给出近似全局延续值、局部组合分配误差与最终 NDU 损失之间的条件联系；没有执行 PDE 求解、模型训练、旧参考或新的数值入口。
