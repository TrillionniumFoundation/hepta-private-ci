# 信息价值、状态反馈与付费计算：有限条件 NDU 参考

本文件回答“新的查询何时可能值得付费”，不把当前神经实验中很小的后续反馈收益推广成所有反馈都无用。实现见 [information_value.py](information_value.py)，独立终端策略/90 位 Decimal 见证见 [verify_information_value.py](verify_information_value.py) 和 [实际结果](information_value_witness.json)。CE 与 TV 敏感度复用 [belief_robustness.py](belief_robustness.py)、[其证明](BELIEF_ZH.md)，没有重写该内层算法。

## 1. 三种不同的“得到信息”

固定当前完整可用信息 F。H 是同一请求中不变的隐藏目标。

1. **生成状态改变**：S′=G(S,ξ)，且 ξ 条件独立于 H。新 S′ 不产生关于 H 的额外统计证据，但未来动作的收益可以依赖 S′。观察并回应 S′ 可能有价值。
2. **真实新观测**：得到一个给定 H 仍非退化的外部信号 Z，使用预先定义的 K(z|H,F) 更新同一个 H 的 posterior。新的模态观测、外部测量或带已知可靠性的外部反馈可以属于此类。
3. **额外计算**：对已有完整输入计算中间特征、解码摘要或 critic。它可能扩大受限 actor 的可实现函数类，或减少求值近似误差。即使统计上的新信息为零，计算价值仍可能为正。

若 Z 是 F 和独立生成随机数的可测函数，则 I(H;Z|F)=0。这个结论要求 F 包含所有已知原始输入和已知模型信息；若 actor 只保留有损 latent，另读原始输入可能相对这个受限状态提供信息，不能据此声称突破了完整信息下的独立性。

若输出/奖励本身依赖新状态 K，正确的 payoff-relevant hidden state 应为 Ω=(H,K)，而非只取 H。独立 H、K 且 U(a,H,K)=1{a=K} 时，I(H;K)=0，但观察 K 可令输出收益恒为 1。这与当前递归神经协议完全相容：其实际 D−C 是该任务的定量结果，不是独立 latent noise 的一般零价值定理。

## 2. 固定 eta、同一效用表的精确信息价值

给定有限动作 A、隐藏状态 H、先验 β、观测核 K(z|h)，且查询不改变效用函数或动作集合。U_a(h) 已包括已知的动作费用，所有终端净收益位于人口范围 [L,U]。查询费 c 是当前已知的确定量，最后另减。风险参数 eta≥0 固定。

只对正概率信号定义

\[
p_z=\sum_h\beta_hK(z|h),\qquad
\beta_z(h)=\beta_hK(z|h)/p_z,\qquad
\mathcal R_{\eta,p}(X)=-\eta^{-1}\log E_p e^{-\eta X}.
\]

eta=0 取均值极限。无查询和免费查询的最优值分别为

\[
V_0=\max_a\mathcal R_{\eta,\beta}(U_a),\quad
V_Z=\mathcal R_{\eta,p_z}\left(\max_a\mathcal R_{\eta,\beta_z}(U_a)\right).
\]

固定 eta 的 tower 性使后者等于在联合分布 β_h K(z|h) 上，对所有确定性策略 a(z) 的完整终端 CE 取最大值。随机混合动作的指数矩是各动作指数矩的线性组合，因此在这个目标中不优于某个确定动作。无查询动作是查询策略的子集，所以 V_Z≥V_0。

**精确零价值判据：** 免费信息价值 VOI=V_Z−V_0 为零，当且仅当所有正概率 posterior 的最优动作集合有公共元素：

\[
\bigcap_{z:p_z>0}\arg\max_a\mathcal R_{\eta,\beta_z}(U_a)\ne\varnothing.
\]

证明取无查询最优 a₀。各信号下的改进 g_z≥0；第 4 节的正权重倾斜恒等式表明 VOI=0 当且仅当 g_z=0 对全部正概率 z 成立。反向若存在共同最优动作，则 tower 性说明它已实现 V_Z。因而对这个固定收益表，I(H;Z)>0 是严格正信息价值的必要条件，但不是充分条件；有信息的信号也可能完全不改变最优决策。

付费查询净增益为 VOI−c。以下上界提供充分拒绝条件，正上界本身不证明应该查询。

本节优化的是观测后的确定动作。如果增加 stochastic actor，动作随机化位于 CE 内或 CE 外是不同目标；上述指数矩混合说明不替代 upstream NDU-RL 的 V=ΣπQ 及其 actor 梯度语义。

## 3. 可验证上界与 query-cost reject

### 3.1 完全信息上界

任何 a(Z) 都有 U_{a(Z)}(H)≤max_a U_a(H)。由单调性，

\[
0\le\operatorname{VOI}
\le B_{\rm PI}
:=\mathcal R_{\eta,\beta}(\max_aU_a)-V_0.
\]

若 B_PI≤c，任何这个观测核都无法在同一动作/效用合同下支付查询费。正的 B_PI 只代表一个理论上限，不代表该信息实际可取得、可学习或廉价。

### 3.2 posterior 移动量、TV 与互信息

记 R=U−L，并定义信息导致的 posterior 移动量

\[
\delta_z=\operatorname{TV}(\beta_z,\beta),\quad
\bar\delta=\sum_zp_z\delta_z
=\operatorname{TV}(P_{HZ},P_H\otimes P_Z).
\]

这里的 δ 是给定真实观测核下的更新幅度，不是模型校准误差。用已有 CE 敏感度函数

\[
\ell_\eta(R,d)=
\begin{cases}
Rd,&\eta=0,\\
\min\{R,\eta^{-1}\log[1+(e^{\eta R}-1)d]\},&\eta>0,
\end{cases}
\]

得到

\[
\boxed{\operatorname{VOI}\le\ell_\eta(R,\bar\delta)
\le\ell_\eta\left(R,\min\{1,\sqrt{I(H;Z)/2}\}\right).}
\]

第一步证明：取真实联合分布下最优策略 a*(Z)。在乘积分布 P_H⊗P_Z 下，它只是与 H 无关的动作混合，值不超过 V₀。因此真实 VOI 不超过同一个终端随机收益在两个分布下的 CE 差；应用 TV 敏感度界即可。

第二步使用自然对数和 TV=半 L1 的 Pinsker 不等式。归一化可对照 [Sason 与 Verdú 原论文的式 (1)–(5)](https://webee.technion.ac.il/people/sason/ISSV-ITW15-Korea-paper.pdf)：该文使用完整 L1 作为 variation distance，换成这里的 TV 得 D_KL≥2 TV²。更直接的有限证明：对集合 {p>q} 应用 log-sum，把 KL 下界为 Bernoulli KL；后二阶导数 1/[r(1−r)]≥4，在 r=q 处函数和一阶导数为 0，积分两次得 KL≥2(r−q)²。对 joint 和 product 应用即可。没有从 TV 反向推有限 KL 上界。

### 3.3 利用已知 baseline 的更紧指数矩界

eta>0 时令 r=e^(−eta R)、M₀=e^(−eta(V₀−L))。对各动作的移位指数损失，其范围为 [r,1]。逐信号最小指数矩至少为 M₀−(1−r)δ_z，且至少为 r。取平均得

\[
\boxed{\operatorname{VOI}\le
B_{\rm moment}
=\eta^{-1}\log
\frac{M_0}{\max\{r,\ M_0-(1-r)\bar\delta\}}.}
\]

它也不超过 U−V₀。eta→0 时得到 min{U−V₀,R δ̄}。最大化这个界对 M₀ 的可能取值恰好恢复上一节的 ℓ_eta，因此它不弱于只用 TV 的统一界。

代码用 expm1/log1p 计算小 eta 情形，并在极小指数矩下返回人口收益上限 U−V₀；不对尾部做经验截断。正 joint 质量发生浮点下溢的输入被明确拒绝，不能无声删掉稀有信号。

### 3.4 费用、可行集合与不确定模型

取任何已建立的上界 B；若 B≤c，则查询不能严格改善。查询还会消耗硬预算时，允许其继续使用原来的完整 A 是乐观松弛：缩小真实可行集不能推翻拒绝结论。若查询同时创造新输出、改变 payoff 或新增可用动作，则必须把这些效果纳入 Ω、动作集合和效用表，不能直接套用一个“纯信息”界。

确定费用必须是在当前信息下已知的量。随机费用 C(Z) 应放在相应条件风险映射内；如果只知道 C≥c_min，则可用最低费用得到保守拒绝条件。后验、gate、critic 和计算本上界本身也有费用，本参考是离线已知模型推导，不提供免费在线查询。

若另有真实 population 合同保证查询最优值误差≤ε_Z、无查询最优值误差≤ε₀，则

\[
\operatorname{VOI}_{\rm true}-c
\le B_{\rm nominal}+\varepsilon_Z+\varepsilon_0-c.
\]

例如固定 eta、固定终端收益表、所有策略共同的 joint 分布 TV 误差≤ρ 时，可由已有敏感度界给出每项≤ℓ_eta(R,ρ)。模型结构/动作可行集/费用错配不能藏进该结论。当前没有证明 learned belief 的 ρ 已校准；训练误差或模型声称的熵下降不能替代它。代码将这项外部假设明确保留，数值 allowance 也不冒充向外舍入证明。

## 4. 随机 baseline 必须倾斜，动作间隔还能收紧上界

令 a₀ 是无查询最优动作，b_z=R_eta,βz(U_a₀)，g_z=max_a R_eta,βz(U_a)−b_z≥0。固定 eta 的 tower 给出 R_eta,pz(b)=V₀。定义

\[
q_z=\frac{p_z e^{-\eta b_z}}{\sum_jp_j e^{-\eta b_j}}.
\]

则

\[
\boxed{V_Z-V_0=\mathcal R_{\eta,q}(g).}
\]

所以普通 p_z 下的平均条件改进不一定是 VOI 上界。实际见证取 eta=4、两状态等概率、动作收益 (0,1) 与 (0.1,0)、完全揭示 H：真实 VOI=0.09779820872740042，而普通平均条件改进仅 0.05。正确倾斜质量约为 (0.982014,0.017986)。

记先验动作间隔 m_a=V₀−R_eta,β(U_a)，以及 s_a=max_h(U_a−U_a₀)。同一个 payoff 表下，

\[
g_z\le
B_z=\max\left\{0,\max_a\min\{2\ell_\eta(R,\delta_z)-m_a,\ s_a\}\right\}.
\]

第一项来自两次 CE 分布敏感度，第二项来自逐状态收益支配与现金平移。故 VOI≤R_eta,q(B)≤E_qB；实现保留了 q，未误用 p。

还有更直接的零收益充分条件。令指数损失 l_a(h)=exp[−eta(U_a(h)−L)]，d_a=l_a−l_a₀。若每个正概率信号和动作都满足

\[
E_\beta d_a\ge(\max d_a-\min d_a)\delta_z,
\]

则 E_βz d_a≥0，无查询动作在每个 posterior 下仍最优，VOI=0。eta=0 改用损失 l_a=−U_a。逐状态支配是特例。代码中的严格数值 margin 使用额外 allowance；通用定理依赖上述实数不等式，有限运行不构成所有浮点输入的形式证明。

## 5. 变化 eta：信息到达本身改变合同

观察风险系数 eta_S 与最终结算系数 eta_T 不同时，设

\[
B_a(z)=\mathcal R_{\eta_T,\beta_z}(U_a),\quad
V_{\rm ignore}=\max_a\mathcal R_{\eta_S,p_z}(B_a(z)),\quad
V_{\rm adapt}=\mathcal R_{\eta_S,p_z}(\max_aB_a(z)).
\]

无信号值为 V_no=max_a R_etaT,β(U_a)。精确分解为

\[
V_{\rm adapt}-V_{\rm no}
=(V_{\rm adapt}-V_{\rm ignore})
 +(V_{\rm ignore}-V_{\rm no}).
\]

第一项是同一已到达信息树内的动作适配收益，非负；第二项是信息揭示时序引起的合同重定价，可正可负，也可能改变最好的常数动作。V_ignore 是“信号已到达但动作不许响应”的比较合同，不能伪装成现实中没有收到信号。

只有一个动作、收益 Bernoulli(1/2)、信号完全揭示 H 时，根本没有动作适配：eta_S=2、eta_T=8 的总增益仍为 +0.19650811298510515；交换两者变为 −0.19650811298510515。common eta=4 时恰为 0。这可以是显式声明的递归偏好，不是模型能力增加。第 3 节的 common-eta Shannon/TV 界不能不加修改地套到这个跨合同差值。

当前 fixed T 神经诊断保持 H posterior 不变，生成 coin 独立于 H；其 fixed T 修正解决了 STOP 提前结算。未来真正有新 H 观测时，还需明确上述信息揭示时序，固定最终 eta 并不自动消除它。

## 6. 计算价值不能被“零新信息”抹去

### 6.1 XOR 的严格反例

输入 X=(x₁,x₂) 已完整给出，目标 H=x₁ XOR x₂。额外计算 t=XOR(X) 是输入的确定函数，所以 I(H;t|X)=0。假设当前 actor 只能用仿射阈值 1{a x₁+b x₂+c>0}，四个输入等概率。

若四个都正确，就必须同时有 c≤0、a+c>0、b+c>0、a+b+c≤0。中间两式相加给 a+b+c>−c≥0，与最后一式矛盾。因此任意实数仿射权重都不能达到 4/4。a=b=1、c=−1/2 达到 3/4。付费计算 t 后，对 t−1/2 取阈值即可达到 4/4；假设已声明的计算费为 0.1 个效用单位，净值从 0.75 提高到 0.9，尽管新增条件 Shannon 信息为 0。

实现额外枚举了 343 个整数仿射参数组，得到最多 3/4，并验证特征后 4/4。这个枚举只是见证；对所有实数权重的结论来自上述不等式证明。0.1 是反例中的给定费用，不是硬件测量。

### 6.2 当前 D−C ceiling 的正确比较对象

当前神经实验中的 C 是免费、准确的输入条件路径 oracle。设真实便宜的、先承诺路径的 actor B 尚未实现 C，在同一效用、费用和可行集合同下，

\[
D-V_B=(D-C)+(C-V_B).
\]

所以小 D−C 只限制“在已达到 C 后再靠未来状态适配”的增量空间；C−V_B 的近似/计算缺口也可能支付反馈计算。不能据此排除付费反馈胜过实际便宜 B。若更改 decoder 执行方式或动作费用，就必须先在新合同中重算这些值，不能直接搬用旧账本的 ceiling。

确定性 forward 下，中间 latent 特征可能在受限函数类中很有用。v2 text_feedback 与 text_open 同时改变特征、函数类、查询时点和费用，二者的性能差不能纯归因于新的随机信息。应分开做同函数类/同信息/同费用对照，或明确比较的是整个有偿计算系统。

同样，本文件固定 U 表的界不是对训练收益的上界。训练更新 theta 会改变 U_theta、posterior 近似和可实现策略类。下一步的递归 adjoint 必须计算真实终端质量到 theta 的路径梯度；用价值过程的 Z、conditional-CE 权重或任意平均终端 U 替代全部参数梯度都不成立。

## 7. 何时可作为实际 gate，何时只是离线参照

真正的外部观察实验应预先写明 K(z|H,F)、观察费、信息到达时点、硬预算和终端效用；由这些量形成 Bayes 一致的同一 H posterior。不要沿每个生成分支重新挑选一个更有利的隐藏目标分布。

自产解码、self-critic 或模型内部置信分数不是自动获得真实 H 的新证据。若它们只读已有输入/latent/模型参数，就先按计算价值研究；若声称是外部信息，必须验证相应 observation kernel 及其 population 误差。

可在语言/执行合同中区分 Generate（改变状态）、Observe（带已声明核的 Bayes 更新）、Compute（已有信息上的有偿计算）和仅用于评估的 Reveal（真实隐藏目标）。这是一项语义设计要求，不声称 HIA 已自动实现这些证明或校准。

当前参考实现求的是有限已知模型，完整求值本身可能昂贵。只有通过离线预计算、经过验证的上界器或受限 cheap gate，且把额外费用纳入账本，才能进一步讨论部署。对真实 learned belief 的误差和范围保证仍开放。

## 8. 本轮实际见证

实际本地 Python 执行 9 个语义测试，0 failure、0 error，0.6025431889938773 秒。见证包括：

- 60 个有限模型/eta 配置，用 90 位 Decimal 直接枚举 1620 个完整终端策略，不复用 posterior 或递归求值；最大值误差 1.1102230246251565e−16。
- 全部上界均无观察到的超界；garbling、tower 与倾斜恒等式最大误差 1.1102230246251565e−16。
- 真正有信息的二元观察、无信息观察、信息与动作无关、超过上界的付费查询。
- I(H;Z)=0 但 I(Ω;Z)=log 2 且状态反馈增益为 0.8312506868394661 的反例。
- 非恒定 eta 的单动作正/负信息重定价；XOR 的正计算价值。
- 接近独立时 I≈2.0000000089968067e−16，与 90 位 Decimal 比较一致；eta→0 界的连续性。
- 7 个非法输入拒绝、零概率信号剔除，以及仅在外部误差合同下成立的拒绝条件。

有限数值见证不替代第 2–6 节的证明，不校准真实 posterior，不构成神经训练或廉价在线控制器。分析器与 verifier 的实际 SHA256 记录在 information_value_witness.json 中。

