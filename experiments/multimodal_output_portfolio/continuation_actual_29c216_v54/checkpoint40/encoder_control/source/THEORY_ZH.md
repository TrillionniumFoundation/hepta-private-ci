# Encoder 的控制充分性：NDU 组合策略的有限模型误差界

## 1. 要解决的具体问题

把文本、声音、图片和视频编码成 forward process 初值，在建模上成立。但一个表示能恢复内容或具有语义相似性，并不足以说明它保留了最优输出控制所需信息。这里补充一个可检查的有限模型条件：编码器必须同时保留合法动作、支付与资源状态、条件输出转移，以及评价输出的收益信息。满足这些条件时，可以定量控制压缩状态所导致的 NDU 策略损失。

本稿独立于连续时间极限推导，直接适用于有限 fuel、有限事件支持的离散模型。结论是条件定理和后续校准接口；没有新模型、目标或物理执行，不把现有两个输入上的实验当作条件已验证。

与仓库现有结论的关系：main `9733f3e4a13727dbd92070086aef744519ab544d` 的 `research/ndu_portfolio_continuation_20261229/continuous_ndu_portfolio_v2/MODEL_ERROR_AND_POLICY_REGRET_V1_ZH.md` 已证明同状态域、同动作集的条件核 TV 系数与模型误差到策略损失的传递；其 Git blob 为 `d3f4159eaff7d0d9bd7cdd51d7d9109ce5895619`。本稿重证相同的 TV 系数，增量在于原状态与 encoder 压缩状态间的 push-forward、精确资源/Reset 对齐、当前有限 fuel 的具体递推以及信息丢失反例。下述系数不作为首次发现或新的实际测量。

## 2. 相同条件概率下的算子

令 K=[L,U]、D=U−L，h>0、β≥0、βD≤1。对有限集合 Z 上的概率 p 和 v:Z→K，定义

\[
G_{h,\beta,p}(v)=p^Tv-h\beta\left(\sqrt{1+\operatorname{Var}_p(v)/h}-1\right).
\]

在共同值盒上，该算子保序、现金可加且 L∞ 非扩张。值方向的导数为

\[
q_j=p_j\left[1-\frac{\beta(v_j-p^Tv)}{S}\right],\qquad
S=\sqrt{1+\operatorname{Var}_p(v)/h},\qquad \sum_jq_j=1.
\]

这里研究另一个方向：固定未来值函数 v，而改变条件转移概率。它不是 q 的值方向误差，也不是通过改变初始任务分布提高目标。

## 3. Law 误差的总变差界

采用总变差约定

\[
\operatorname{TV}(p,\widetilde p)=\frac12\sum_{z\in Z}|p_z-\widetilde p_z|.
\]

**命题 1。** 对同一 v:Z→K，有

\[
|G_{h,\beta,p}(v)-G_{h,\beta,\widetilde p}(v)|
\le C_{law}(D,\beta)\operatorname{TV}(p,\widetilde p),\qquad
C_{law}(D,\beta)=D\left(1+\frac{\beta D}{2}\right).
\tag{1}
\]

证明。沿概率线段 p_s=(1−s)p+s p̃，记 μ_s=p_s^Tv、S_s=√(1+Var_{p_s}(v)/h)、δ=p̃−p。由于 Σδ=0，直接微分可得

\[
\frac{d}{ds}G_{h,\beta,p_s}(v)
=\sum_z\delta_z\psi_s(v_z),\qquad
\psi_s(x)=x-\frac{\beta}{2S_s}(x-\mu_s)^2.
\]

在 K 上，ψ_s′(x)=1−β(x−μ_s)/S_s≥1−βD≥0，所以 ψ_s 的振幅为端点差，并满足

\[
\operatorname{osc}_{K}\psi_s
=D\left[1-\frac{\beta}{2S_s}(U+L-2\mu_s)\right]
\le D(1+\beta D/2).
\]

对零和 δ，|Σδ_z a_z|≤TV(p,p̃) osc(a)。对 s 积分得到(1)。零概率列不需要除以概率；S_s≥1 保证这条线段上的导数有效。证毕。

因此同时改变值和 law 时，若 v,w 均在 K，

\[
|G_{p}(v)-G_{\widetilde p}(w)|
\le\|v-w\|_\infty+C_{law}\operatorname{TV}(p,\widetilde p).
\tag{2}
\]

不要把(1)的常数与 q_j/p_j 的上界混用。当前 K=[−1/16,1] 下，Flow β=1/2 给 C_F=1377/1024；initial β=1/4 给 C_I=2465/2048。它们分别是 law 误差常数，不是已观察四模态 law 的实际误差测量。

## 4. Encoder 必须保留哪些状态

原完整状态 x 包含输入、生成器内部状态、已产生输出、缓存/随机 law 状态、现金、剩余 Flow 次数 t、剩余 Reset 次数 k、entry 是否已付，以及控制所需历史。允许用 E(x)=z 压缩其中的连续或高维部分，但以下条件不可省略。

1. **合法动作一致。** A(x)=Ā(E(x))。现金、t、k、entry 和必要 history/mask 可以作为精确离散字段直接传递，无需强迫它们经过有损 neural encoder。
2. **支付一致。** Stop、Flow、Reset、decision、entry、root fee 在对应状态上相同；或另外给出各项误差界，不能用训练后改费表代替表示精度。
3. **终端质量近似。** 对每个合法 Stop，|H(x)−Ḣ(E(x))|≤ε_H，两个模型的质量仍在[0,1]。
4. **条件转移近似。** 对每个合法 Flow a，原 kernel 经 E 推前的分布 P_E(·|x,a) 与压缩模型 P̄(·|E(x),a) 的 TV≤ε_P。它是以完整当前历史和同一个可实施动作为条件的联合分布界；仅比较每模态边缘不够。
5. **Reset 对齐。** 确定性 Reset 满足 E(Rx)=R̄(E(x))，并精确保留现金与 fuel 的更新。若 Reset 随机或仅近似，必须为它另加转移误差；本定理不暗中忽略。
6. **同一初始评价测度。** 外部请求测度 μ_task 固定。当前 learned ν、训练采样分布与 μ_task 各自记录，不能把改变 ν 造成的指标变化算成同一请求群体上的提升。

原/压缩模型都需有定义、后继 Stop 可负担，并各自具备不变值盒 K。压缩状态域在本稿取有限集合，所有动作集有限，故表格策略的选择和可测性没有额外困难。推广到连续 latent 或神经 actor 时，需要另证近似误差与可实施性。

## 5. 有限 fuel Bellman 比较

保留当前代码的收费顺序，γ=1/α∈(0,1]：

\[
F(x)=-d(x)+\max\left\{
H(x)-e(x),\quad
\gamma[G_{P_x}(F)-f(x)]-\iota(x),\quad
F(Rx)-r(x)
\right\}.
\tag{3}
\]

只对合法动作取 max。Flow 使 t 减一，Reset 使 k 减一，t=0 只 Stop。给定同一策略时，把 max 换成该策略实际选的动作；没有把 Reset 误乘 γ。

令 δ_{t,k} 同时上界原最优值与压缩最优值的误差，以及任何同一压缩策略在原/压缩模型间的值误差。按 t+k 归纳，有

\[
\delta_{0,k}=\varepsilon_H,
\]
\[
\delta_{t,0}=\max\{\varepsilon_H,\gamma(\delta_{t-1,0}+C_F\varepsilon_P)\},
\]
\[
\delta_{t,k}=\max\{\varepsilon_H,\gamma(\delta_{t-1,k}+C_F\varepsilon_P),\delta_{t,k-1}\}.
\tag{4}
\]

证明。Stop 的差由质量界控制；Flow 先在共同 law 下用 L∞ 非扩张，再用(1)比较 push-forward law，最后乘 γ；Reset 由精确对齐后继和 k 归纳控制。对应动作集合和费用相同，所以两个 max 的差不超过最大对应动作差。终端直接成立。全域 sup 无需由某个真实状态取得；只需误差界对所有对应状态成立。证毕。

便于使用的闭式上界是

\[
\delta_{t,k}\le\varepsilon_H+C_F\varepsilon_P\sum_{j=1}^{t}\gamma^j.
\tag{5}
\]

在本稿精确 Reset 对齐、没有 Reset 奖励误差的条件下，额外 Reset fuel 不增加(5)；不能据此推广到有 reset 误差的模型。当前 t≤2、γ=4/5 给

\[
\delta_{2,k}\le\varepsilon_H+\frac{12393}{6400}\varepsilon_P.
\tag{6}
\]

这是由 ε_H、ε_P 假设推导的误差系数，现有实验尚未提供这两个统一误差值。某几个已见状态误差很小，不足以填入全状态条件。

## 6. 从压缩最优策略到原问题的后悔界

令 π̄ 在压缩模型中达到 η 最优，η≥0，且它只使用压缩可见状态、精确资源字段和此前历史。需要历史的控制器将相同的可见历史显式增广到两个模型的状态，并将这个历史坐标原样包含在 E 中；以下 π(x)=π̄(E(x)) 针对该共同信息状态。原/压缩模型的条件核也必须以同一可见历史条件化，不能给压缩策略另行透露丢失的输入或未来目标。由合法动作一致，提升策略在原问题可实施。若对应初始值误差上界为 Δ，则

\[
U^*_{full}-U^{\pi}_{full}
\le |U^*_{full}-\overline U^*|+
(\overline U^*-\overline U^{\overline\pi})+
|\overline U^{\overline\pi}-U^{\pi}_{full}|
\le2\Delta+\eta.
\tag{7}
\]

两个模型使用同一 initial law 时，由 initial G 的 L∞ 非扩张，可取 Δ=δ（另加明确的 root fee 误差）。若 initial law 也只近似且 TV≤ε_0，则 Δ≤δ+C_I ε_0。这里(7)需要实际实现了 π̄；不能用一个不属于 shared actor 类的离线表替代它，再宣称神经 actor 已达到该界。

初态 TV 的两个分布须在同一 task 索引域上，或比较原初态分布经 E 推前后的分布与压缩初态分布；不同样本空间上的向量不能直接相减。initial G 的实际输入，包括此前已经扣除的 root 费用，须仍在同一合法值盒 K。逐请求不同但两模型相同的费用可在对应差中抵消，仍需逐项检查扣费后的值域。

若 actor 对压缩策略还有统一价值实现误差 η_actor，则单独加到右侧。用动作分类准确率代替价值误差需要另外控制误分类处的行动差距和访问分布。本稿不做这一替换。

## 7. 一个不能省略的反例

考虑一轮选择的有限输出控制问题，选择后不再取得新观察。两个等概率输入 x₀、x₁ 被同一个 encoder 映成同一 z；两个动作 a₀、a₁ 都合法、成本相同，终端压缩状态仅保留(z,a)。质量分别是 H(x₀,a₀)=H(x₁,a₁)=1，H(x₀,a₁)=H(x₁,a₀)=0。保留输入信息的策略总能得 1；只看 z 的共同策略对两个请求的平均质量最多 1/2。即使随机化，均值上限仍为1/2，而本风险厌恶 G 不超过均值，所以 NDU 差距至少1/2（共同确定性费用平移不改变差距）。这是信息不足的一般有限控制反例，不是现有9e运行中的新样本。

两个输入的编码误差可以为零、latent距离也为零，但控制后悔仍为正。反例违反本定理的同一 z 上收益近似条件：任何共同 Ḣ 都至少有1/2的统一误差。它说明需要验证控制充分性，而不是从 reconstruction 或 semantic similarity 自动推出。

## 8. 实现上的直接后果

最小闭环应把 encoder state 与精确 cash/fuel/mask 字段分开传入策略；forward model 提供同一动作下的联合条件 law；critic/质量模型提供冻结评价合同下的收益预测；actor 在固定外部请求测度上学习，只能读取目标释放前可见信息。这样才能把表示误差、law误差、Bellman/优化误差和 actor 实现误差分别放入(7)。

当前 9e 仍是固定 quarter 的四模态离线表与共享投影 W 实验；7727 给固定 W 的完整 rectangular 上界。这些可以提供可复核训练/评估数据和上界，但没有给出本稿 ε_H、ε_P 或 shared actor 实现。HIA 可以承载状态/资源 ABI、精确离散字段、scalar 算子和调用边界；语言实现正确性本身不证明 encoder 的控制充分性。

下一实验合同需预先固定 E、输入评价测度、资源字段、候选动作、law误差与质量误差的统计估计对象、数据划分、actor冻结时间，以及目标释放顺序。若只能估计分布内误差，就另证明相应 occupancy 加权界，不能把它标成这里的统一 sup/TV 界。

本稿建立了“encoder→forward 初值→输出控制”的一个定量连接，保留实际校准与 actor 构造为待完成项。没有新增外部任务、模型调用或虚构实验结果。
