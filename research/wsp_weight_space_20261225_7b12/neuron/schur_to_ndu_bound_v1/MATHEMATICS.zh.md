# 从 Schur 头重构到行动与 NDU：可验收的充分条件

## 0. 源码对象和未完成项

本说明针对已实际执行的 `root/neurocrispr_e6_v1/study.py`，不重新生成候选或运行 Actor。其固定特征为 48 维 tanh 输出 h；只改四行 W2，bias、W1、解析传播及环境 law 不变。部署 `joint_deploy.py::NumpyPolicy.predict` 的分数依动作序为

\[
q=(0,z_1,z_2,z_3,1-2p,2p-1),\quad z=Wh+b,
\quad p=\sigma(\operatorname{clip}(z_4,-700,700)).
\]

动作顺序为 STOP、WAIT、READ、REPAIR、SUBMIT_0、SUBMIT_1；先按合法 mask 过滤，再由 `argmax` 取首个最大项。后三个词中只有一个 belief logit，两个终端方向由其共同决定。该头没有通过任意独立的 Call/Put 两行扩域。

当前 NDU 来源为 `f622f20194c13ee831f7376ad4ae4e8c430f9033`。`NDU_FBSDE_SPEC.md` 明确区分递归优化规范、确定性基线和待另行资格的随机候选；`RECURSIVE_UTILITY.md` 仅实现有限有界路径的加法/折扣/clip 递推；`sngr_graph_shadow.rs::score` 使用 chance 加权和以及 `task_reward-compute_cost+next` 的合法动作最大值，没有非线性 NDU 生成器。本说明的非线性定理有明确假设，不把规范或源码名称当作已实现能力。

原 Schur 实验没有保存逐状态 h、逐状态 margin 或 leverage 数组。已有 Gram、参数、聚合诊断和完整 PMF 可以只读复用；缺失逐点量不能称为已测成立。下文所有尚未核验的条件都作为条件，不从小 MSE 推定通过。

## 1. 正定能量到逐点 logit 误差

令 D=W'−W，H 为任意对称正定矩阵，定义

\[
E_H=\operatorname{tr}(DHD^\top)=\sum_{j=1}^4 e_j,
\quad e_j=d_jHd_j^\top,\quad \ell_H(h)=h^\top H^{-1}h.
\]

逐行在 H 内积下应用 Cauchy–Schwarz：

\[
|d_jh|^2
=|d_jH^{1/2}H^{-1/2}h|^2
\le e_j\ell_H(h).
\]

求和即得

\[
\boxed{\|Dh\|_2^2\le E_H\ell_H(h).}
\]

这对每个实数 h 都成立，不要求其来自训练集；但 ℓ 随 h 变化，训练误差小并不限制域外 ℓ。若 H 半正定，只有 h 属于 H 的值域且处理好零空间时才可用伪逆版；不能直接用伪逆忽略不可见方向。

理想精确校准 Gram 为 G=AᵀA/n，原方案取 H=G+λdiag(G)，λ=2⁻²⁰。若每个 Gii>0，则 H≽λ min_i Gii I。于是对 |hi|≤1，有

\[
\ell_H(h)\le 48/(\lambda\min_iG_{ii}).
\]

这是不需重新生成 h 的全盒界，可能很松。实际保存 G、H 是 F64 矩阵，原 Cholesky 成功不是精确正定证书。后续有限审计将把**保存的每个字当作精确 dyadic**，明确检查对称与正定下界，再计算其对应能量；不会把它冒称由原 A 精确累加得到的 Gram。

原 `calibration_output_MSE` 对 n×4 输出求平均，理想实数下等于 tr(DGDᵀ)/4。E_H 还含正则项；不能把 4×MSE 直接代替 E_H，也不能把保存的 F64 MSE 当作精确上界。

## 2. 实际分数映射、合法 margin 与 tie

clip 是 1-Lipschitz，sigmoid 导数最大为 1/4，因此整个实数 belief 映射全局 1/4-Lipschitz。令

\[
\varepsilon_0=0,\quad
\varepsilon_j(h)=\sqrt{e_j\ell_H(h)}\ (j=1,2,3),\quad
\varepsilon_4(h)=\varepsilon_5(h)=\tfrac12\sqrt{e_4\ell_H(h)}.
\]

则每个合法分数的编辑误差不超过对应 ε。belief 本身误差不超过 √(e4ℓ)/4。共同分数界可取

\[
\varepsilon_\infty^2(h)
=\ell_H(h)\max\{e_1,e_2,e_3,e_4/4\}
\le E_H\ell_H(h).
\]

设父策略选 a*。若每个其他合法动作 a 都满足

\[
q_{a_*}-q_a>\varepsilon_{a_*}+\varepsilon_a,
\]

编辑后仍选 a*。更粗条件是父合法第一、第二分数差 g>2ε∞。如果要利用 `argmax` 的首项 tie，可对 a<a* 维持严格大于，对 a>a* 允许大于等于；本次充分证书默认所有比较严格，避免模糊数值平局。非法动作不进入 margin。STOP 的分数没有编辑误差。

**该条件证明保留行动，不证明改善。** 若全部可达状态的行动都不变，且环境、初始分布和记账相同，则所有完整路径和指标相同；严格 J 改善门不会因此自动成立。

## 3. 均方误差与分布外问题

在与校准完全相同的状态概率测度 μ 下，假设精确实数头且任取 τ>0，行动变化只可能发生在 g≤τ 或 ||Dh||∞≥τ/2。因此

\[
\Pr_\mu(\pi'\ne\pi)
\le\Pr_\mu(g\le\tau)+4\mathbb E_\mu\|Dh\|_2^2/\tau^2.
\]

这是概率上界，不是逐点保证。实际校准把不同世界的所有状态拼接后等权，既不等于每世界等权，也不等于父策略占用分布。若另有经验证的归一化占用分布 ν≤Cμ，且最多 T 次决策，才可用 union bound 得首次分歧概率不超过 T C 倍右边并截到 1。域外状态若 μ=0，C 可以无限；没有这个覆盖证据不能迁移该均方界。

一个精确反例说明 leverage 的作用：校准特征 (1/2,0)、(0,ε)，编辑行 D=(0,1)。校准均方误差 ε²/2 可任意小，但新特征 h=(0,1) 的误差仍为 1。正则 H 的小方向也使其 leverage 相应变大。

此外，未经校准的行动分数不一定等于实际效用 Q*。可以让某 continuation 的父分数为 ε、STOP 为 0，编辑后变成 −ε；分数变化趋零，行动却翻转，而环境真实的 continuation 收益可以为 1。没有分数到外部效用的校准假设，J 不能对任意 head 编辑满足统一的小 Lipschitz 常数。只有在已有 Q* 误差证书时，才可采用贪心行动局部损失≤2ε 的定理。

## 4. F64、exp 与数学头必须分账

上面的 D、H、h 定理是实数代数。可把某次已经保存的 F64 h 当作精确输入来应用；不需要证明它等于理想 tanh。但两个模型必须使用相同 h、bias、mask 和语义，不能默认为不同设备、不同归一化也相同。

设保存字所定义的实数 logit 为 z，实际 dot/add 输出为 ẑ，已验证误差为 ρj(W,h,b)。则实际 logit 差可保守界为

\[
|\widehat z'_j-\widehat z_j|
\le\sqrt{e_j\ell_H(h)}+\rho_j(W',h,b)+\rho_j(W,h,b).
\]

若还存在实际 sigmoid 相对实数 clip/sigmoid 的绝对误差 τσ，以及终端 ±(2p−1) 的舍入误差 τmap，则终端分数界另加 2(τσ'+τσ)+τmap'+τmap，不能把 sigmoid 的数学 1/4 常数当作 `np.exp` 的实现精度证明。

在已确认 IEEE binary64、无溢出、舍入模式和下溢处理、受界乘加次序下，可以用 γm=mu/(1−mu)、Σ|wi hi|、bias 和下溢项构造 ρ；m 必须来自实际执行类。这里不凭 NumPy 名称认证任意 BLAS 或 exp 核。原实验对已实现分数差和 gap 做一次 `nextafter` 外向包围，再用 Fraction 比较，这是**已观察分数的数值检查**，不是本节理论误差已在整个状态域获证。

## 5. 首次行动分歧到有限尾风险与研究 J

固定完整环境 law，使用共享随机性耦合两策略；首次行动分歧之前路径完全相同。令 d 是发生首次分歧的概率。须使用含累计费用、pending/reset 等必要信息的同一完整状态语义；丢失费用的别名不能直接作为 Markov 状态。

若总收益位于同一区间、宽度为 B_R，调用数区间宽度为 B_N，则

\[
\operatorname{TV}(P_R,P_{R'})\le d,\quad
\mathbb E|R-R'|\le B_Rd,\quad
\mathbb E|N-N'|\le B_Nd.
\]

对于任意耦合，记 eR=E|R−R'|、eN=E|N−N'|。利用正部函数 1-Lipschitz 和双向交换 CVaR 的阈值最小化，有

\[
|\operatorname{CVaR}_\alpha(-R)-\operatorname{CVaR}_\alpha(-R')|
\le e_R/(1-\alpha).
\]

同时有有界域上限 B_R；若有路径逐点误差界 δR，还可取 δR。因此本次 γ=1/4、α=.95、c=.01 的研究目标满足

\[
|J'-J|\le6e_R+0.01e_N,
\]

或首次分歧形式

\[
|J'-J|\le B_Rd+\tfrac14B_R\min(1,20d)+0.01B_Nd.
\]

这些是最坏差异界，不提供改善方向。对于一个已验证优于 E6 的 teacher，若其均值、风险、调用、J 安全余量分别大于候选相对 teacher 的 eR、风险界、eN 和上述 J 界，才得到四门通过的充分条件。若 teacher 就是 E6，余量为零，重构接近本身不能证明严格增益。

`joint_task.py` 每次非终止调用使 tick 加 1，tick 6 仅有终止动作，故从根至多 7 次调用，B_N≤6。该通用源码只要求费用非负有限，没有统一费用上限。对一具体世界可预先取

\[
F_{\max}=\text{三项最大 read_price 之和}
+6\,repair\_price
+latency\_price\sum_{t=0}^{5}duration_t,
\]

从而 R∈[−1−Fmax,1]、B_R=2+Fmax。不能把某个旧实验的费用≤2直接扩展成所有合法世界的源码保证。更紧的原图支持界须另行绑定证据。

## 6. 有限时域单调 Lipschitz 递归效用

对固定合法控制/状态语义，设真实递归算子 T_t 单调，并在已声明域上满足

\[
\|T_t(v)-T_t(w)\|_\infty\le L_t\|v-w\|_\infty.
\]

近似递推 \(\widehat U_t=\widehat T_t(\widehat U_{t+1})\)，若局部算子残差有统一界
\(\|\widehat T_t(v)-T_t(v)\|_\infty\le\eta_t\)，终点误差≤eT，则

\[
e_t\le\eta_t+L_te_{t+1},\qquad
e_0\le\sum_{t=0}^{T-1}\eta_t\prod_{j<t}L_j
+e_T\prod_{j<T}L_j.
\]

证明逐步加减 T_t(Ût+1) 并归纳。有限时域不要求 L<1；但 L>1 会放大误差，clip 或迭代上限本身不证明收敛。单调性允许把外向上下界直接传播；该绝对范数不等式本身只需 Lipschitz。max 不会放大共同 sup 误差，已知概率的期望也是 1-Lipschitz。

确定性源码的 `clip(instant+discount*next)` 在 fixed instant/discount 下有 L=discount（clip 为 1-Lipschitz）；量化、instant 估计、discount 误差都分别进入 η，不能漏记或重复扣当前费用。`sngr_graph_shadow.rs` 的加法 chance/max 算子属于 L=1 的特殊类。

对于规范的随机 backward-Euler 候选，若同一 filtration、条件核、投影域，以及 f 对 U、Z、P 的局部 Lipschitz 常数均已获证，则可形式上得到

\[
e_t\le(1+\Delta t L_U)e_{t+1}
+\Delta t(L_Ze_Z+L_Pe_P+\cdots)+\eta_t.
\]

Z 来自带条件协方差的求解，还需要相应误差与正定下界；不能直接把它当参数梯度或忽略 covariance。当前 Schur W2 是任务行动/Belief 头，不是该随机生成器或 Z 头；本轮没有这些常数、过滤误差或随机求解器资格，故上述条件式不构成其实现证明。

若要从近似价值传到**实际贪心策略损失**，令精确最优动作价值为 Q*，且编辑后分数对每个合法动作满足 |q̂−Q*|≤εt。则局部动作后悔值满足

\[
0\le V_t^*(s)-Q_t^*(s,\widehat\pi(s))\le2\varepsilon_t.
\]

同一单调 Lipschitz 算子给出实际策略全局后悔界

\[
0\le V_0^*-V_0^{\widehat\pi}
\le\sum_{t<T}2\varepsilon_t\prod_{j<t}L_j,
\]

两策略使用相同真实终点。证明将局部动作后悔与后续价值差分开，再按单调性和 Lipschitz 归纳。若另知父网络对 Q* 的误差≤bt，Schur 额外分数误差≤st，才可令 εt=bt+st；**Schur 只控制 st，不提供 bt**。原分数若使用归一化尺度，NDU 的 Q* 使用价值尺度，还须证明同尺度动作映射。本次不报告任何 bt 或完整域 εt 已获证。

## 7. 本次目标不等于任意非线性 FBSDE

本次 J 是终局收益分布的均值、CVaR95 和期望调用数的预承诺组合。一般 CVaR 不具有把每个局部状态 CVaR 逐层替换就保持根目标的性质。固定 η 时才可写为可加期望的 lower-bound 目标，再在完整固定策略类中处理共同 η；这也不是任意非线性 recursive aggregator。

因此，“Schur 重构误差小”“数值递推正确”“固定 η 优化”“整个 NDU 系统效果提升”是不同结论。本次已有 r1 OOD J 下降、r8 调用增加的结果没有被新界否定。下一有限审计只检查保存矩阵定义下的正定能量和保守全盒界，逐状态 leverage、占用密度、行动 margin 域覆盖、非线性生成器常数均继续标为 unavailable。
