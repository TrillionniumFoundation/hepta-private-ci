# 固定策略 LSTD / 投影 Bellman 核查

日期：2026-12-31。本次仅只读核查源码与推导，未修改已冻结证据，未启动训练。

## 1. 精确源码结论

在自有 f7b7fde8da1ef3c96ef904e51eeef686faf538b6 与 cd0a961152013bdd93da42261c04750ce4fcb0ea 的 codex-rs 树中，搜索 LSTD/LSTDQ、projected Bellman、Bellman projection、least-squares temporal / temporal-difference，以及相关 critic/stationary/off-policy 词；没有检到明确 LSTD 或投影线性 Bellman critic 实现。进一步读关键实现后，现有能力为：

| 源码 | 实际内容 |
|---|---|
| hepta-bellman-operator/src/lib.rs | build_targets 使用调用者已提供的 next_value 构造 reward + gamma*next_value；train 只是兼容别名，不拟合 critic |
| hepta-bellman-operator/src/learned.rs | 对冻结 sensor×action 网格的目标取样本均值，是真实 tabular fit，但不是投影 TD 线性方程 |
| hepta-bellman-operator/src/stationary_ndu.rs | 对完整有限状态/动作模型反复做 moment-NDU backup 并取最佳动作，不使用 Φ、D 或 LSTD 统计；此处 stationary 不代表已验证行为采样分布的平稳性 |
| hepta-ndu/src/shadow_system2.rs | 明确没有 learned critic；是固定阈值的 bounded System2 shadow controller |
| hepta-memory/src/h7_feedback.rs | qualification-only、加权 reward 的 off-policy 估计，不是带 successor features 的 LSTD |

结论限定于这两份固定源码树及检查过的接口；不声称其它分支或研究归档绝无等价算法。已有 target builder 接受 gamma=1 是其独立合同，不能把这个边界继承到下面要求 gamma<1 的 critic 定理。

固定来源：[Bellman API](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd0a961152013bdd93da42261c04750ce4fcb0ea/codex-rs/hepta-bellman-operator/src/lib.rs)、[tabular fit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd0a961152013bdd93da42261c04750ce4fcb0ea/codex-rs/hepta-bellman-operator/src/learned.rs)、[stationary NDU](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd0a961152013bdd93da42261c04750ce4fcb0ea/codex-rs/hepta-bellman-operator/src/stationary_ndu.rs)、[shadow controller](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd0a961152013bdd93da42261c04750ce4fcb0ea/codex-rs/hepta-ndu/src/shadow_system2.rs)、[H7 feedback](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd0a961152013bdd93da42261c04750ce4fcb0ea/codex-rs/hepta-memory/src/h7_feedback.rs)。

## 2. Coercivity：所述定理成立，但需明确 weighted full rank

考虑固定策略的有限 Markov 链，P 为行随机矩阵，0≤γ<1，dᵀP=dᵀ，D=diag(d)。设 Φ 固定，并要求

\[
C=\Phi^\top D\Phi\succ0,\qquad
A=\Phi^\top D(I-\gamma P)\Phi.
\]

d 每项严格正且 Φ 满列秩足够。若某些 d_i=0，仅普通矩阵意义下 Φ 满列秩不够，必须另检查 C 正定。

对任意 x，Jensen 与 stationarity 给出

\[
\|Px\|_D^2
=\sum_i d_i\left(\sum_jP_{ij}x_j\right)^2
\le\sum_{ij}d_iP_{ij}x_j^2
=\sum_jd_jx_j^2.
\]

令 x=Φw，结合 Cauchy–Schwarz：

\[
w^\top Aw
=\|x\|_D^2-\gamma\langle x,Px\rangle_D
\ge(1-\gamma)\|x\|_D^2
=(1-\gamma)w^\top Cw.
\]

因此应写为

\[
\frac{A+A^\top}{2}\succeq(1-\gamma)C\succ0.
\]

A 一般不对称；无需 P reversible，不能直接把 A 当作对称 Gram 矩阵。以上保证 A 可逆。条件接近退化时，γ→1 或 C 的最小特征值很小，数值裕量也随之缩小。

令 b=ΦᵀDr，D-正交投影 Π_D=ΦC⁻¹ΦᵀD。Aw=b 等价于

\[
\Phi w=\Pi_D(r+\gamma P\Phi w).
\]

Π_D 非扩张、P 在 D 范数非扩张，因此这个固定策略投影 Bellman 映射在特征子空间上是 γ 收缩。直接求解线性系统可得到该 projected critic，无须对参数做 BP。

## 3. 分布式统计可加，但它不是普通监督 Gram/RHS

对同一固定合同下的 transition (s_t,r_t,s'_t)，写 φ_t=φ(s_t)，φ'_t=φ(s'_t)。各 shard 累计

\[
\widehat A_k=\sum_{t\in k}\phi_t(\phi_t-\gamma\phi'_t)^\top,
\qquad
\widehat b_k=\sum_{t\in k}\phi_t r_t.
\]

合并 A=Σ_k A_k、b=Σ_k b_k 与集中处理同一批 transition 完全一致。若保存 shard 均值，必须按样本数/实际权重加权，不可直接平均各 shard 的局部 w。需固定 policy、encoder、reward units、discount、terminal/bootstrap 语义、state/environment 语义和样本身份；不要跨来源重复计数。

这说明一个可行的无 BP critic 路径，不自动证明有限样本矩阵正定或泛化。总体 A 的平稳分布定理不能不加条件地转记给有限的 \(\widehat A\)；后者可能奇异或非 coercive，需要采样条件、误差分析或明确数值拒绝。仅用每动作 importance ratio 纠正行为策略，通常仍保留行为状态分布 D_μ，并不自动得到目标策略的 stationary D_π。

也不能把 \(\phi-\gamma\phi'\) 当作普通监督特征直接交给现有 Gram/RHS 后声称同一算法。普通 Bellman-residual least squares 使用 \(\sum zz^\top,\sum zr\)，而这里是 \(\sum\phi z^\top,\sum\phi r\)；二者一般不同。现有 HeadStatistics 的对称 Gram 与本轮 centered-score QR bridge 不是现成 LSTD 实现。

## 4. 指定 off-policy 反例：精确成立

\[
P=\begin{pmatrix}0&1\\0&1\end{pmatrix},\quad
D=\operatorname{diag}(99/100,1/100),\quad
\Phi=\binom12,\quad\gamma=9/10.
\]

这里 dᵀP=(0,1)，所以 D **不是** P 的 stationary distribution。计算：

\[
C=\Phi^\top D\Phi=103/100,\qquad
M=\Phi^\top DP\Phi=101/50,
\]

\[
A=C-\gamma M=-197/250=-0.788,
\qquad
\alpha=\gamma C^{-1}M
=\frac{909}{515}\approx1.76504854>1.
\]

投影迭代为 \(w_{n+1}=C^{-1}b+\alpha w_n\)。即使 γ=0.9，仍不是收缩；若 r=0，则任何非零初值都发散。这也直接否定对此 D 套用正下界 (1−γ)C=103/1000 的做法。

注意 A≠0，因此这个一维例子的**直接线性求解仍有唯一解**；反例证明的是 off-policy 下不能仅凭 γ<1 声称投影迭代收缩/coercivity，不是证明所有 off-policy critic 都无解。上述数值已用 Fraction 精确核对，没有运行训练。

## 5. 对 NDU / Control Cell 的边界

可将此作为固定策略、固定表征、加性期望 discounted-return critic 的明确研究合同。它没有证明 actor 学习、任意 greedy 策略改善、encoder 学习、长期信用分配的普适优势，或不同用户/teacher 策略混合后仍成立。每次 policy/encoder 改变都要重新核对数据合同与平稳性。

仓库中的 moment/entropic/risk NDU 算子和最优动作 max 有各自非线性结构，不能直接改名为 r+γPV 并继承本定理。episode reset/terminal 也需明确定义，不能把 continuing-chain 的 stationary 证明直接套用任意截断轨迹。下一步若实现，应新增清晰的 transition 统计与求解边界，并用固定 policy 的功能证据验收；本次不实现、不训练、不修改已冻结证据。


## 6. 方法来源

LSTD/RLS-TD 为已有方法，本文件给出对 Hepta 固定策略接口的适用条件核查，而非声称提出新算法。经典一手来源：[Bradtke and Barto (1996), Linear Least-Squares Algorithms for Temporal Difference Learning, Machine Learning 22, 33–57](https://all.cs.umass.edu/pubs/1995_96/bradtke_b_ML96.pdf)。
