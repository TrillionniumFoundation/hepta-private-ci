# 共同历史硬预算的量词与阈值界补充

本文件补充原 DESIGN_DRAFT，不改变任何已执行实验，0 新 DP/LP/传播。known-law 有限 η LP 的完备性见 KNOWN_LAW_COMPLETENESS；下面保留未知 law 的不同量词。

## 1. 固定策略下的两次极小极大

令 x 为同一完整公共历史上的行为策略 realization，而非两 law 分别求出的 occupation。η 与风险阈值 t 都限制在所有可能终端 loss 的最小/最大值之间；这些区间紧且凸。γ=1/4、κ=20、λ=5、c=1/100 保持原合同。

风险函数 Rθ(x,t)=t+20Eθ[(L−t)+] 对 t 凸、对 θ 仿射。目标 Fθ(x,η)=Eθ[R−5(L−η)+−cN]−η/4 对 η 凹、对 θ 仿射。对这个固定 x，Sion 条件成立，分别给出

\[
\max_\theta CVaR_\theta(x)=\min_t\max_lR_l(x,t),
\qquad\min_\theta J_\theta(x)=\max_\eta\min_lF_l(x,\eta).
\]

因此，在父风险全 θ 为常数 C 的前提下，风险预算需存在一个共同 t，而目标优化可用另一个共同 η。两个极值的最坏 θ 可能不同，不能无证明将 t 与 η 合并。若父风险并非全 θ 常数，绝对风险上限 C 不能直接代替原相对父风险门。

## 2. 直接对齐相对父 J 门

若父 CVaR 为常数，则父 Jθ 对 θ 仿射。固定 x 的最坏相对增益也满足

\[
\min_\theta[J_\theta(x)-J_\theta(E6)]
=\max_\eta\min_l[F_l(x,\eta)-J_l(E6)].
\]

因此可以把固定 `(t,η)` realization LP 的目标约束写成 `z≤F_l(x,η)−J_l(E6)`。数值合同必须事前在最坏绝对 J 与最坏相对增益之间选定一项，不能看结果后选有利者。后者更直接对应四门中的 J 严格改善；known-law 上界要相应减去该 law 的父 J。

原父策略在共同尾条件通过后，可用 t=C 作风险可行见证。同一个原父在两个 law 的 mean/calls 比较上均取等。对当前完整图 N≤7，若父 E[N]=7，calls 门结构上冗余但仍保留。

## 3. 有方向的阈值矩形上界

对所有概率分布，R 关于 t 的斜率在 [−19,1]，F 关于 η 的斜率在 [−1/4,19/4]。在矩形 `[t_lo,t_hi]×[η_lo,η_hi]` 内，选择参考 `(t0,η0)`，则

\[
R_l(x,t_0)\le R_l(x,t)+\varepsilon_R,\quad
\varepsilon_R=\max\{t_0-t_{lo},19(t_{hi}-t_0)\},
\]

\[
F_l(x,\eta)\le F_l(x,\eta_0)+\varepsilon_F,\quad
\varepsilon_F=\max\{(\eta_0-\eta_{lo})/4,19(\eta_{hi}-\eta_0)/4\}.
\]

所以参考点 LP 把风险预算放宽至 C+ε_R 后的有效 dual 上界 B，加 ε_F 就覆盖整个矩形。该 LP 域更大，所得只是上界；可采用下界仍须在原 C 下证明完整共同策略可行。

纯误差项最小的参考点为 `(lo+19hi)/20`：风险余量为 `19(t_hi−t_lo)/20`，目标余量为 `19(η_hi−η_lo)/80`。它们来自单边斜率，不是看数据选尺度。max-policy 后的 η 目标一般不凹，此界不依赖凹性。

## 4. 原根彩票映射

旧 safe/global 的完整策略表和固定 q 可给公共历史 realization：x_h=(1−q)·1[safe 与过去动作相容]+q·1[global 与过去动作相容]；y_(h,a) 再要求对应策略当前取 a。两个 law 共用此 x/y，机会质量只进入 p_l(h)。这描述一次根抽样，不在后验更新时重新抽样，也不把历史 posterior 重新当 likelihood 乘一次。

映射尚未执行，必须另冻结历史树规模、字长与费用。旧根彩票的有效 PMF 或 Q32 门只证明原已绑定对象；不能单凭该公式授予新 owner 域。有限分裂或不完整 LP 菜单只能报告 gap/unknown，不能提前关闭硬预算最优性。
