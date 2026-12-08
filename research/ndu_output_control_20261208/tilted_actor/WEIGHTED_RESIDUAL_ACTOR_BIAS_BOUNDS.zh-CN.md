# 用物理占用加权残差界定 harmonic actor 梯度偏差

日期：2026-12-08。独立推导；尚无新的神经或 provider 执行。本文给出一种不要求在全部连续状态上验证 uniform critic error 的充分条件。它依赖冻结策略的数据 law、声明的信息状态、独立新验证样本和完整计费；不能由训练 MSE 或现有固定 target 的梯度资格直接推出。

## 1. 固定 profile 与目标

有限时域 `0,...,H`。冻结生成器、encoder、当前 actor 参数点 `φ`、critic 参数和可行动作规则。原联合核为 `ν_t=π_φ K_t`。STOP 边界固定；终端和 STOP utility 已知且在 `[1,2]`，critic 在这些边界等于真值。非 STOP 节点规定

\[
U_t=\frac12+\frac1{2q_t},\qquad
q_t=E_{\nu_t}[1/U_{t+1}],\qquad1\le V_t\le2.
\]

因此非 STOP `U_t∈[1,3/2]`。目标是固定初始信息状态的 `∇_φ log U₀`，或在另外明确的外生初态 law 下平均这个条件梯度；不是未经修改的 global inverse-data aggregator。虚拟数据根、learned STOP 或不同 lifted utility 区间需重新推常数。

若初始状态本身已经是固定 STOP，固定边界 utility 与 actor 参数无关，故 `g₀=0`；下文使用 `U₀≤3/2` 的非平凡偏差推导均针对根非 STOP 的情形。

假设同一 actor score 在所有相关合法 state/action 上满足 `‖S_t‖≤B`。实际 `Linear→tanh→Linear` actor **仅训练最后一层**时可取 `B=√(2(d_h+1))`；这是必须声明的新训练 scope。完整 MLP 不自动满足此统一 bound。

信息状态可以取完整 observed history 或已证明充分的 Markov state。仅因为神经 feature 维数固定，不得把它当成已证明充分的信息状态。actor/critic 可以是该完整状态的受限函数；本定理不要求它们的 features 本身充分。

## 2. reciprocal 坐标中的可积残差

记

\[
x_t=1/U_t,\quad w_t=1/V_t,\quad
F(q)=\frac{2q}{1+q},\quad\bar q_t=E_{\nu_t}w_{t+1}.
\]

`x,w∈[1/2,1]`。在非 STOP 节点，真值满足 `x_t=F(Eν x_next)`。定义 reciprocal Bellman 残差

\[
e_t(s)=|x_t(s)-w_t(s)|,\qquad
r_t(s)=|w_t(s)-F(\bar q_t(s))|.
\]

固定 STOP/终端误差为零。令 `μ_t` 为原物理策略未条件化的占用 law；已 STOP 的轨迹之后进入 dummy cemetery，所有残差记零，不丢弃或重抽它们。设

\[
D_t=E_{\mu_t}e_t,\qquad R_t=E_{\mu_t}r_t,
\qquad r=8/9.
\]

因 `F'(q)=2/(1+q)²≤r` 在 `[1/2,1]` 上成立，逐行有

\[
e_t\le r_t+rE_\nu e_{t+1},\qquad
\boxed{D_t\le R_t+rD_{t+1}.}
\]

这只用物理占用下的期望误差，不要求所有状态的 uniform bound。边界 exact 给 `D_H=0`。若边界 utility 或 critic 不能精确得到，必须另加边界误差项；不能省略它。

## 3. 完整 killed row 对 continuation L1 误差的界

对于一行原核 `ν`，令 `x,y∈[1/2,1]`，`q=Eνx`。其 auxiliary live 密度与 kill 质量为

\[
L_x=\frac{x}{q(1+q)},\qquad d_x=\frac q{1+q}.
\]

令 `d=Eν|x−y|`。沿线段 `x_τ=(1−τ)x+τy`，`q_τ=Eνx_τ`。写 `h(q)=1/[q(1+q)]`，则 TV 路径导数不超过

\[
\frac12\left[h(q)+q|h'(q)|+\frac1{(1+q)^2}\right]d
=\frac{1+2q}{q(1+q)^2}d
\le\frac{16}{9}d.
\]

积分得到

\[
\boxed{\operatorname{TV}((L_x\nu,d_x),(L_y\nu,d_y))
\le\min\{1,\tfrac{16}{9}E_\nu|x-y|\}.}
\]

这比较的是完整 live-plus-kill 核；没有把未知 true occupancy 作为待估计数据分布。它还给出同常数的 `Eν|log V−log U|` 松界，因为 `x,y≤1`。

## 4. 从物理残差到 actor 梯度偏差

记 true auxiliary 的 live 占用为 `η_t`。已有 telescoping 恒等式给出

\[
\frac{d\eta_t}{d\mu_t}\le U_0 r^t\le\tfrac32r^t.
\]

两个辅助核的所有非 STOP 存活概率均不超过 `κ_max=2/3`。对共享总候选 cap `R≥1` 的 critic 核，额外 kill TV 不超过 `2^{-R}`。设两行完整核 TV 为 `δ_t(s)`，则

\[
E_{\eta_t}\delta_t
\le\frac{16}{9}U_0r^tD_{t+1}+2^{-R}(2/3)^t.
\]

令 `g_t` 与 `ĝ_t` 是 true 与 critic/capped auxiliary 路径的负 actor-score 期望。每个尾过程的均值范数不超过 `B κ_max/(1−κ_max)=2B`。把两个 Bellman 递推相减，局部测试函数 `−S_t+ĝ_next` 的范数不超过 `3B`，故

\[
\|g_0-\hat g_0\|\le6B\sum_{t=0}^{H-1}E_{\eta_t}\delta_t.
\]

这也可由首次分歧后的两条路径耦合证明；正即时效用引入的 killing 使此处不必再乘剩余时域 `H−t`。

递推第 2 节的 `D`，定义

\[
\omega_k=kr^{k-1}\ (1\le k\le H-1),\quad
A=\sum_{k=1}^{H-1}\omega_kR_k,
\quad W=\sum_{k=1}^{H-1}\omega_k\le81.
\]

可得可计算误差界所需的确定性 bound：

\[
\boxed{\|E\widehat G-\nabla_\phi\log U_0\|
\le\min\{4B,\;16B A+18B\,2^{-R}\}.}
\]

较紧的未简化常数为 `(32/3)B U₀ A+18B[1−(2/3)^H]2^{-R}`。`4B` 是两个尾梯度均值分别不超过 `2B` 的域上界。

`R₀` 未出现在此式：该辅助采样器只用 continuation `V₁,...` 构造核，没有使用任意当前 `V₀` 作错误 normalizer。若添加一个 virtual input root，则它的 continuation 包含 `V₀`，权重与常数需要相应移动。

## 5. 不知道精确 q̄ 时怎样验证 A

### 5.1 条件独立 double-sample identity

在一个验证信息状态 `s`，计算

\[
m=F^{-1}(w)=\frac{w}{2-w}=\frac1{2V-1}\in[1/3,1].
\]

从同一条件原核 `ν(·|s)` 抽两个**条件独立** child，令 `Y_j=1/V_next(S'_j)∈[1/2,1]`。两条分支的 action、生成创新、环境/反馈随机量都须按声明的条件 law 独立。定义

\[
Z=(m-Y_1)(m-Y_2).
\]

则

\[
E[Z\mid s]=(m-\bar q(s))^2.
\]

并且有比单独因子范围更紧的共同 `m` 界

\[
\boxed{-1/16\le Z\le4/9,\qquad \text{range}=73/144.}
\]

负极值在 `m=3/4,Y₁=1/2,Y₂=1` 达到；正极值在 `m=1/3,Y₁=Y₂=1` 达到。

无需用松的 `F'≤9/8`：由

\[
|F(m)-F(\bar q)|
=\frac{2|m-\bar q|}{(1+m)(1+\bar q)}
\le|m-\bar q|
\]

直接得到 `r_t(s)≤|m−q̄|`。这里用了 `m≥1/3,q̄≥1/2`；该常数一可达到。

### 5.2 固定人口、按权重抽验证时刻

若 `H≥2`，预先规定 `P(T=k)=ω_k/W`。独立于 trajectory 的原始随机量抽 `T`，按固定原策略从声明初态 law 推进到该时刻。若已经到固定 STOP/terminal，则该次记录 `Z=0`；它仍占一个验证样本，不能因没有活跃状态而重抽。

否则从完整条件状态生成上述两个 child 并计算 `Z`。重复 `N` 次独立原 episode，冻结的 actor/critic 与数据 law 在验证期间不变。令

\[
I=\sum_k\frac{\omega_k}{W}E_{\mu_k}(m_k-\bar q_k)^2,
\quad \bar Z=N^{-1}\sum_{j=1}^N Z_j.
\]

由 Cauchy–Schwarz，`A≤W√I`。对预登记失败概率 `α∈(0,1)`，定义

\[
I_{up}=\min\left\{\frac49,\ \max\left[0,
\bar Z+\frac{73}{144}\sqrt{\frac{\log(1/\alpha)}{2N}}\right]\right\}.
\]

以至少 `1−α` 的概率，`I≤I_up`。因此

\[
\boxed{\|E\widehat G-\nabla_\phi\log U_0\|
\le B\min\{4,\;16W\sqrt{I_{up}}+18\,2^{-R}\}.}
\]

置信度来自**独立新验证样本**。不能把训练 MSE、训练期间调参选出的最小验证值、或发生失败后删减的人口直接填进该式。若反复选择 actor/critic/checkpoint，需要另行处理重复使用数据和多重选择；本误差界只对冻结的这一对模型和声明 law 有效。

有界集中步骤可自包含证明：对于范围宽度 `L` 的随机变量，中心化 log-MGF 的二阶导数不超过 `L²/4`，从零积分得 `log E exp(λ(Z−EZ))≤λ²L²/8`；对独立样本相乘并最小化 Chernoff 参数即得上述一侧半径。这里 `L=73/144`。个别 `Z` 可以为负；不得把它错误地称为一次测得的非负残差平方。

### 5.3 预算与统计效率的实际限制

每个验证样本最多用 `H−1` 个原 prefix transitions 加两个原 child transitions，总原核调用硬界为 `N(H+1)`。固定 STOP 会减少调用但不减少样本分母。按上述时刻 law，`E T≤17`，故期望原核调用至多 `19N`；每个核内部的媒体、环境和 verifier 工作按实际 cost 单独计。

这里不存在嵌套的整棵 continuation rollout tree：child 后只读冻结 critic，终端则用已知终端 utility。若某个 action 的原核本身含完整媒体交付，它仍是必须保留的真实工作，不能省掉后继续声称相同 law。

误差界可能为空泛。即使真实 `I=0`，一般 child 噪声仍使 paired product 有非零方差；最坏情况下平方风险 UCB 的 `N^{-1/2}` 半径进入外层平方根，形成 `N^{-1/4}` 误差尺度。`W` 也可能接近 81。没有足够样本和足够小的实际验证 residual 时，只能报告域上界 `4B`，不能把“有一个可计算 bound”说成已经证实 native 梯度准确。

## 6. hidden target 与条件独立性

如果 terminal utility 依赖未被 observed history 确定的 hidden target `T`，仅让 core/emission RNG 独立、但复用同一个 hidden `T`，**不满足第 5.1 节的条件独立 identity**。下列情形必须区分：

1. 条件状态显式包含固定 `T`：可证 target-conditioned profile，但它改变 utility/filtration，不能冒称原用户所需 observed-information global NDU。
2. 条件状态为 observed history：exact paired identity 要求从正确 posterior/environment suffix law 独立抽两个分支，或证明 `T` 已由 history 决定。当前旧固定-target资格不提供这个 oracle。
3. 若 original episode 来自正确 joint data/environment law，保留其 hidden latent `L`，两分支在 `(observed history,L)` 条件下 IID，且 `m` 只依赖 observed history，则可**另声明保守上界**，无需冒称两分支在 observed history 下独立。

第三种的推导是：令 `q_L=E[Y|history,L]`、`q=E[q_L|history]`，则

\[
E[Z\mid history]
=E[(m-q_L)^2\mid history]
=(m-q)^2+\operatorname{Var}(q_L\mid history)
\ge(m-q)^2.
\]

因此同一一侧 concentration 上界仍保守覆盖所需 `I`，但它估计的是带额外 latent variance 的上界风险。该方差可能使误差界永久无用。前提是 original prefix 的 latent posterior law 正确、两 child 在其完整 latent 条件下 IID、二者单支 marginal 等于所声明 original kernel；不能从人为固定同一个 training target 推出这些条件。

任意相关 coupling 不安全。精确反例：`Y∈{1/2,1}` 等概率，`m=4/5,q=3/4`，目标平方误差为 `1/400`。独立 pair 的期望是 `1/400`；完全共享同一个 `Y` 的期望为 `13/200`；antithetic pair `Y₂=3/2−Y₁` 的期望却为 `−3/50`，可以给出虚假的零风险误差界。

## 7. Native 准入时仍须明确的对象

必须冻结并记录：actor 的实际训练参数块；critic 的正值范围与 known-boundary 规则；原始 observation/latent/data law；完整条件状态或 history；两个 child 的独立关系；所有 prefix/child 的 RNG 与版本；原 kernel 的 action 成本、媒体路径和 observer；固定 `N,H,R,α` 及其全部 attempted keys。

若原 kernel 的 numerical failure、超时或不可用环境没有预先定义成合法吸收状态及有界 utility，则一个未完成 child 不能当成 `Z=0`，也不能删掉重抽后保留旧置信声明。缺失人口须保留为无法完成这次置信误差界。

此方案将 uniform 高维状态误差要求换成了可验证的 on-policy 加权风险及明确统计假设。它没有消除数据/latent oracle、条件状态、边界 utility、失败 law 和实际成本这几项 native blocker；也没有证明当前学习 critic 已满足一个非空泛的界。

## 8. 独立精确参考执行

执行命令：`python -B weighted_residual_actor_reference.py --output WEIGHTED_RESIDUAL_ACTOR_REFERENCE_RESULTS.json`。

- 源码 168 行，SHA `3925520f3f891b5dffe9617b920cb1908fad358edf58d663994418eada6bcaac`。
- 结果 2,800 bytes，SHA `e969eadd7f8ffac881d1f807b791f6fad8b5e1fc5b7384aa0ce19903a6406d96`。
- 一个三步、两状态、两动作且含固定 STOP 的有限模型；两个 critic profile；10 个非 STOP 行、160 个完整 independent pair outcomes，4 个 actor/cap cases 全部通过。
- 真梯度通过 reciprocal recurrence 对一个实际 policy 参数方向直接求导，再独立比较 auxiliary negative-score 递推。参考另核完整 killed row TV、残差传播、加权 Cauchy–Schwarz、paired identity、sharp product 区间以及 shared/antithetic 反例。

这里未抽取任何 holdout 样本；没有随机数、Torch、神经构造、optimizer 或 native confidence certificate。它是有限 law 下的精确实现核对，概率集中保证来自第 5 节的独立样本假设与解析证明。
