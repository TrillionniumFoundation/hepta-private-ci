# 持续学习目标与 Circuit 条件：移动 prior、受保护编辑及有限回路

日期：2026-12-29，America/New_York。本文为数学审查与可重复有理数核验，不是新增大模型训练结果，也不授予 useful-work 奖励。

## 0. 与已有工作的关系

本轮先核对了下列已有文件，再补充当前实现决策需要的条件：

|已有来源|已有内容|本文处理的具体缺口|
|---|---|---|
|[20261228 METHOD](../decentralized_cell_20261228/METHOD.md)，第 2–4、6 节|固定全局 prior、矩合并、RLS、hard-protection 剩余维度、重复样本问题|反复重置 prior 后究竟优化什么；完整的多编辑可解条件|
|[缓存 Cell 增长理论](../decentralized_cell_20261229/cached_cell_growth/THEORY_ZH.md) 与 [独立复核](../decentralized_cell_20261229/cached_cell_growth/independent_review/REVIEW_ZH.md)|Schur 补、对齐交叉统计、复制与正则变化、缓存目标绑定|本文不重做 Schur 实现；区分应提出新表示的信号与接纳证据|
|[Circuit growth theorems](../decentralized_cell_20261228/CIRCUIT_GROWTH_THEOREMS.md)，第 1–2 节|2ε 路由 regret/margin、共同加权范数、图级反馈条件|把编辑误差、状态误差和路由不变条件接起来|
|[Circuit 条件性定理](../decentralized_cell_20261229/circuit_theory/THEOREMS_ZH.md)|共同域、延迟 D、公平性 B、版本误差包络与切换反例|明确有限轮执行和在线改权重分别需要哪些前提|
|[组合理论](../decentralized_cell_20261229/COMPOSITION_THEORY.md) 与 [本轮表示诊断](diagnostics/THEORY_ZH.md)|固定表征拟合、完整系统评价、原始分数与概率风险的区别|避免把训练目标下降、可解性或稳定性提升为语义能力证明|

以下使用标准谱分解、二次目标的 proximal-point 递推、线性方程可解性和 small-gain 条件。它们不是新的通用学习定理。新增价值是对目前的 prior/generation、撤回、编辑预算与 Circuit 连接合同给出可检查的含义。

## 1. 固定数据、权重和 λ 的定义

有 n 行固定观测，X∈R^{n×d}、Y∈R^{n×k}，参数 W∈R^{d×k}，预测为 XW。特征坐标可以包含偏置列。令 Ω=diag(a_1,…,a_n)，a_i≥0，且总权重 S=Σa_i>0。定义

\[
L(W)=\frac{1}{2c}\|\Omega^{1/2}(XW-Y)\|_F^2,\quad
G=\frac{X^\top\Omega X}{c},\quad
B=\frac{X^\top\Omega Y}{c}.
\]

这里 G 为 d×d 对称半正定矩阵，B 为 d×k。sum-loss 取 c=1，weighted-mean-loss 取 c=S。λ>0，目标中的惩罚是 λ‖W−anchor‖²/2。因此在同一数据、同一 anchor 下，两个缩放的等价条件为

\[
\lambda_{\rm sum}=S\lambda_{\rm mean}.
\]

原始 row weight、目标单位或 normalization 变化都会改变目标，不能只比较 λ 字面值。本文的 I 惩罚**全部 d 个坐标**；若偏置不受惩罚，就不再是这里的 I 情形。固定正定惩罚 P 可通过 V=P^{1/2}W、\(\widetilde G=P^{-1/2}GP^{-1/2}\) 化到相同形式；半正定 P 不能直接套用这个可逆白化步骤。

有效的精确矩还满足 \(\operatorname{range}(B)\subseteq\operatorname{range}(G)\)：若 Gv=0，则 ‖Ω^{1/2}Xv‖²=0，故 vᵀB=0。该事实不需要 IID。它依赖 X、Y、权重确实对齐；任意上传的两个矩阵或带误差的矩不自动满足它。

## 2. 把上一轮 head 当 prior 的精确含义

固定 G、B、λ，从 W_0 开始，考虑

\[
W_{t+1}=(G+\lambda I)^{-1}(B+\lambda W_t).
\]

每一步都是

\[
W_{t+1}=\arg\min_W\left\{L(W)+\frac\lambda2\|W-W_t\|_F^2\right\}.
\]

这是在**同一个数据损失 L 上反复做近端优化**；每次惩罚的中心在移动。它不是不断增加独立观测，也不是每轮重解同一个原始 anchored-ridge 目标。

### 2.1 谱收敛与零空间

令 G=U diag(μ_i)Uᵀ，μ_i≥0，P_0 为 ker(G) 上的正交投影。对 μ_i>0 的方向，记 α_i=λ/(μ_i+λ)，则

\[
(U^\top W_t)_i
=\alpha_i^t(U^\top W_0)_i
 +(1-\alpha_i^t)\frac{(U^\top B)_i}{\mu_i}.
\]

对于 μ_i=0，有效矩满足该方向的 B 为零，所以该方向的 W_t 始终等于 W_0。设 M=λ(G+λI)^{-1}，便得到

\[
W_t=M^tW_0+(I-M^t)G^\dagger B,
\qquad
W_\infty=G^\dagger B+P_0W_0.
\]

证明只需逐特征方向解一阶仿射递推，或代入上述矩阵表达式。若 G 的秩非零，记最小正特征值为 μ_+，则

\[
\|W_t-W_\infty\|_F
\le\left(\frac\lambda{\lambda+\mu_+}\right)^t
\|(I-P_0)(W_0-G^\dagger B)\|_F.
\]

这只在被数据观测到的子空间上严格收缩。零空间上 M 的特征值是 1；不能宣称全参数空间严格收缩或忘掉了初始 prior。若 G=0，有效 B 也为零，所有参数保持原值。λ 控制收敛速度，但对固定有效 G、B 不改变上述极限。

若输入矩不一致，P_0B≠0，则零空间分量反而满足

\[
P_0W_t=P_0W_0+\frac t\lambda P_0B.
\]

它会线性漂移。这是为何统计来源、矩一致性与实际数值残差需要核验；不能把任意矩输入套入合法最小二乘的极限结论。

### 2.2 与固定 prior 目标的区别

固定原始 prior 的目标为

\[
J_0(W)=L(W)+\frac\lambda2\|W-W_0\|_F^2.
\]

它的唯一最优解就是第一步 W_1。对任何后续 W_t，精确平方配方给出

\[
J_0(W_t)-J_0(W_1)
=\frac12\operatorname{tr}\big[(W_t-W_1)^\top
 (G+\lambda I)(W_t-W_1)\big]\ge0.
\]

只要 W_t≠W_1，这一差严格为正。与此同时，同一数据损失可以继续下降。令 D_t=W_{t+1}−W_t，利用 ∇L(W_{t+1})=−λD_t，得到

\[
L(W_t)-L(W_{t+1})
=\lambda\|D_t\|_F^2
 +\tfrac12\operatorname{tr}(D_t^\top GD_t)\ge0.
\]

所以“训练误差继续下降”与“仍在改进原来的固定 prior 目标”是两件不同的事。

精确标量例：G=B=λ=1、W_0=0。递推为 1/2、3/4、7/8、15/16，极限为 1；固定 J_0 在 W_1 的值为 1/4，到了 W_2 却增为 5/16。它没有新增数据，只是在削弱初始 anchor 对已观测方向的影响。

更明确地，对 t≥1，W_t 还可写成原 anchor W_0 下、**按谱方向变化的正则**的最优解。对 μ>0，等效强度是

\[
\lambda_t(\mu)
=\frac{\mu\alpha(\mu)^t}{1-\alpha(\mu)^t}
=\frac{\mu}{(1+\mu/\lambda)^t-1}.
\]

在零方向可选其连续极限 λ/t，以保留 W_0。把这些数放到 G 的特征基中组成 Λ_t，即有 \(W_t=\arg\min_W L(W)+\tfrac12\operatorname{tr}((W-W_0)^\top\Lambda_t(W-W_0))\)。第一步 Λ_1=λI，随后被观测方向的强度趋零。通常不能把它等同于一个统一的 λ/t，也不能把这种递推等同于重复 t 次数据。

### 2.3 重复数据、真正追加数据和撤回

在 weighted mean 中保持总相对权重、均匀重复全部行，G、B 不变；固定 anchor 的解完全不变。在 sum-loss 中把同一批行重复 m 次而 λ 不变，实际解等价于原目标把 λ 改成 λ/m。两种情形都没有产生新的样本信息。

因此，同一数据/统计合同的重放、已经完成的同目标求解，或仅靠移动 prior 得到的训练数值下降，**不能按新 useful work 重复计数**。新候选若确有独立任务与完整成本上的收益，应按事先确定的候选评价合同验证；“又运行了一轮”或“又写了一个 generation”不是收益证据。数据身份检查本身也不证明不同身份的事件独立。

真正累计新数据、仍保留原始 anchor 时，应维护 G_t、B_t 和原 W_0。令 A_t=G_t+λI，则追加真实 ΔG、ΔB 的代数更新为

\[
W_{t+1}=(A_t+\Delta G)^{-1}(A_tW_t+\Delta B).
\]

这里继承的精度矩阵是 A_t，通常不是每轮重置为 λI；这正是已有 RLS/矩合并目标的区别，本文不再重做 RLS 实现。这个身份要求 W_t 确实解当前固定目标；数值残差和版本不一致都须另计。

撤回的最小反例采用 sum-loss，避免“空集均值”的未定义情形。第一轮 G=B=λ=1、原 W_0=0 得到 W_1=1/2；然后撤回全部观测，使 G=B=0。若继续拿 W_1 当 prior，下一个解仍是 1/2；若恢复原固定 prior，解为 0。**统计块被删掉并不意味着它的影响也从移动后的 prior 消失。** 若原始 prior 或 encoder 本身也包含被撤回信息，还要另外处理；固定 prior 同样不是完整模型删除证明。

当前 native window 的固定 generation/prior 契约可支持兼容统计块滚动。跨 generation 持续训练必须明确采用“固定目标重新求解”“明确近端优化”还是“带累计精度的新数据学习”，不能在同一接口里悄悄切换语义。

## 3. 同时保护旧键并精确写入新残差，何时可解

为采用 head 的列键约定，令 V=Wᵀ∈R^{k×d}，编辑量 Δ=V_new−V_old∈R^{k×d}。旧保护键 K_0∈R^{d×n_0}，编辑键 K_e∈R^{d×n_e}，希望新增的输出残差 R∈R^{k×n_e}。要求

\[
\Delta K_0=0,\qquad \Delta K_e=R.
\]

这些等式指固定 encoder、固定键、固定线性输出；如果编辑同时改变 encoder，实际需要比较 V_new K_{0,new} 与 V_old K_{0,old}，不能继续用原来的 ΔK_0=0 作为全模型保持证明。

### 3.1 精确必要充分条件

取 N∈R^{d×r} 的列为 ker(K_0ᵀ) 的标准正交基，其中 r=d−rank(K_0)。令

\[
P=NN^\top=I-K_0K_0^\dagger,\qquad
A=N^\top K_e\in\mathbb R^{r\times n_e}.
\]

保护条件等价于 Δ=ZNᵀ，其中 Z∈R^{k×r}，因此问题化为 ZA=R。以下三个条件等价：

\[
\boxed{R(I-A^\dagger A)=0}
\quad\Longleftrightarrow\quad
\operatorname{row}(R)\subseteq\operatorname{row}(A)
\quad\Longleftrightarrow\quad
\ker(A)\subseteq\ker(R).
\]

必要性：若 Av=0，则 Rv=ZAv=0。充分性：A†A 是 A 的行空间投影，满足条件时取 Z=RA† 即得 ZA=R。等价地，任何满足 K_0u+K_ev=0 的旧/新键线性关系，都必须满足 Rv=0。

仅检查 rank(R)≤r 不够；要求的是残差所处的具体行空间一致。r=0 时只允许 R=0；若 A 满列秩，则可以拟合任意 R，但必须有 n_e≤r。

全部解可写为

\[
\Delta=\left[RA^\dagger+Z_0(I_r-AA^\dagger)\right]N^\top,
\]

其中 Z_0 任意。两个方括号项在 Frobenius 内积中正交，N 的列也正交，故唯一最小 Frobenius 范数解为

\[
\Delta_{\min}=RA^\dagger N^\top.
\]

若另有固定单位下的编辑半径 ‖Δ‖_F≤ρ，精确可行当且仅当前述空间条件成立且 ‖Δ_min‖_F≤ρ。设 A 的非零奇异值为 σ_i、对应右奇异向量为 v_i，则

\[
\|\Delta_{\min}\|_F^2
=\sum_{i:\sigma_i>0}\frac{\|Rv_i\|_2^2}{\sigma_i^2}.
\]

所以“还有一个可编辑维度”不意味着在预算内能完成编辑；很小的可用奇异值会放大必要改动。参数重缩放会改变欧氏范数，编辑半径必须与特征 normalization、输出单位及版本一起固定。

### 3.2 加权、软目标和不可行证据

若编辑误差使用正权重 D=diag(b_j)，b_j>0，令 H=AD^{1/2}、E=RD^{1/2}，则

\[
\min_Z\|(ZA-R)D^{1/2}\|_F^2
=\|E(I-H^\dagger H)\|_F^2.
\]

正权重不改变“能否全部精确满足”的答案；它改变不可行时的近似折中。零权重意味着该列被排除，不能再声称保持了全部原约束。相同道理适用于给旧保护列乘正权重：其张成空间不变。

若再加 τ‖Z‖²（τ>0），最优解变为 \(Z_\tau=EH^\top(HH^\top+\tau I)^{-1}\)。通过 N 参数化仍能在精确算术中保持旧键，但一般不再精确满足编辑键。τ 是这个编辑目标的正则，与前面的 λ 不可不经缩放地互换。把旧保护本身改成有限惩罚则连 ΔK_0=0 也不再由目标保证。

一个可独立核验的不可行例：d=2、K_0=e_1，K_e 的两列为 e_2、2e_2，R=(1,3)。可用 A=(1,2)，向量 v=(−2,1) 满足 Av=0，但 Rv=1，因此没有精确编辑。最佳残差为 (−2/5,1/5)，平方范数为 1/5。换成 R=(1,2) 可用 Δ=(0,1) 精确实现，但半径 ρ=1/2 仍会拒绝它。

这里的必要充分条件是精确实数命题。浮点伪逆的秩截断、Q24 舍入、饱和及实际执行误差必须单独核验；不能仅用一次数值 rank 判定宣称一般不可能性。已有精确量化残差和本轮 Fraction 诊断可以承担小规模核验，但不自动认证大矩阵的所有数值前提。

## 4. 哪些信号应该触发新增 Cell 提案

下列情况能触发**表示/结构提案**，不能直接触发奖励或接纳：

1. 精确空间冲突 R(I−A†A)≠0，现有受保护的线性参数类无法实现目标。
2. 精确可解，但必要最小编辑范数超过预算，或近零奇异方向导致不可接受的数值/保持风险。
3. 独立任务分组中持续存在可解释残差，当前表征不能稳定区分任务；这里的“独立”需要真实采样/曝光合同，不能由分区名称推出。

新增 r_new 个特征时，需在**同一批对齐观测**上得到 F_0∈R^{r_new×n_0}、F_e∈R^{r_new×n_e}，然后对

\[
\widetilde K_0=\begin{bmatrix}K_0\\F_0\end{bmatrix},\quad
\widetilde K_e=\begin{bmatrix}K_e\\F_e\end{bmatrix}
\]

重新检查第 3 节的完整条件。已有 Schur 实现能处理固定二次目标的块求解；是否引入足够的新可观测结构是另一个问题。

一个简单充分构造是 F_0=0，并让新特征行空间覆盖旧受保护解无法表示的残差；新 Cell 的输出即可补足这一部分且不改变有限保护键。更一般地，可以联合重新求解旧/新读出，直接检查增广条件，而不要求保留旧最小二乘系数。上述不可行例新增特征 f(k)=max(0,k_2−1)，得到 F_0=0、F_e=(0,1)，使用增广编辑 (0,1,1) 就能输出 (1,3)。这是一个明确的代数夹具，不是已学得真实 Cell 的结果。

若新特征只是旧特征的确定线性变换 F=TK，那么增广输出仍是旧键的线性函数，无法消除原来的线性关系冲突。不同完整输入上的非线性新特征可能有用；同一**完整可观察状态**却要求不同确定标签时，任何只读取该状态的确定性新 Cell 或 router 都不能消除冲突。需要真实可用的任务信息、状态信息或概率目标，不能把未来标签/唯一答案编号作为输入制造成功。

F_0=0 也可以来自 gate，但前提是它确实在受保护域上不激活。有限保护样本没有覆盖的输入、路由改动以及共享 encoder 漂移仍需评价。新增 Cell 的候选生成、拟合、选择和最终评价应使用明确的数据角色；存储、发现、路由、同步、评估和未来使用成本都要计入完整系统比较。已有全局复制正则修正并不自动证明任意新 Cell 有用。

## 5. 路由 margin 与有限循环的条件如何衔接

### 5.1 路由决策保持

固定可用候选集合，以分数 s_j(h) 做 argmax。参考赢家为唯一的 j*，对每个 j≠j* 定义 γ_j=s_{j*}(h)−s_j(h)>0。若实际分数满足

\[
|\widetilde s_j(\widetilde h)-s_j(h)|\le\varepsilon_j,
\]

则 \(\gamma_j>\varepsilon_{j*}+\varepsilon_j\) 对所有竞争者成立，是保持赢家的充分条件。因为最坏情况下赢家下降 ε_{j*}，竞争者上升 ε_j。统一 ε 时即已有的 γ>2ε；等号允许打平，不能给任意 tie rule 保证。

一种可检查的误差拆分为

\[
\varepsilon_j\le\eta_j+L_j\|\widetilde h-h\|+\nu_j,
\]

其中 η_j 约束相同输入下的模型编辑差，L_j 是参考分数在共同域上的 Lipschitz 常数，ν_j 另计执行舍入等未包含误差。三项的定义不能重复计费。对仿射 router，可以用参数差与输入范数导出 η_j；原训练样本上的分数残差不能代替共同可达域上的界。

增加新候选会改变竞争集合，所以旧目录上的 margin 不能直接沿用。候选失联或权限变化也不只是一个小的数值误差；需要冻结可用性合同或显式分析 fallback。

hard routing、阈值和 reset 可能使完整状态映射不连续。若先在固定路由路径下导出误差管，再逐时刻证明该管内的 score/guard margin 足够，就可归纳证明实际路径保持，继而使用该路径的误差界。不能未经这种闭合论证就假定路径不变。

### 5.2 有限个 Cell 构成的回路

以下直接采用已有 [Circuit 条件性定理](../decentralized_cell_20261229/circuit_theory/THEOREMS_ZH.md) 的共同合同，不作为新定理宣称。固定外部输入，有限个状态块处于完备、闭、不变的乘积域 K=Π_iK_i。参考更新 F:K→K 满足

\[
\|F_i(s)-F_i(t)\|_i\le\sum_j C_{ij}\|s_j-t_j\|_j,
\quad C_{ij}\ge0,
\quad Cv\le qv,
\]

其中 v_i>0、0≤q<1。在 \(\|s\|_v=\max_i\|s_i\|_i/v_i\) 下，逐块除以 v_i 就得到整体收缩率 q。该条件在明确的比较矩阵上可由 ρ(C)<1 保证；它不是任意非线性网络稳定的必要条件。

若实际第 t 步更新相对参考 F 的一致加权误差不超过 β_t，且两条轨迹一直在 K 内、路由/guard 合同已成立，则同步执行 T 轮的差满足

\[
E_T\le q^T E_0+\sum_{t=0}^{T-1}q^{T-1-t}\beta_t.
\]

证明是对 E_{t+1}≤qE_t+β_t 反复代入。β_t≤β 时得到

\[
E_T\le q^TE_0+\frac{1-q^T}{1-q}\beta.
\]

这给出了有限轮误差和持续扰动半径 β/(1−q)。β>0 或版本不断变化时，它不证明实际轨迹有共同极限；唯一固定点结论属于固定映射 F。外部输入变化时，其效应也必须进入 β_t 或单独的输入稳定性合同。

允许延迟和异步更新时，不能直接沿用每轮 q^T。已有证明要求读取延迟≤D，任意连续 B 个槽每块至少更新一次，所有版本共用 K、v、q。令 R_β=β/(1−q)，初始历史误差≤E_0，则已有包络为

\[
E_t\le R_\beta+q^{\lfloor t/(D+B)\rfloor}\max(0,E_0-R_\beta).
\]

实际部署必须给出最坏延迟、公平性、版本与状态坐标条件。只证明各版本分别稳定、各自用不同范数，并不足以支撑任意切换；已有文件保存了两个幂零矩阵交替却指数增长的精确反例。

一个专门说明 hard gate 的小例子是 \(F(x)=x/2+1\)（x≥0）和 \(F(x)=x/2−1\)（x<0），域为 [−2,2]。每个分支的斜率都是 1/2，但完整映射在零处跳变，同时有 −2、2 两个固定点；两侧 x=±1/100 的输出距离/输入距离为 201/2。它缺失的是跨 guard 的共同收缩条件，不否定满足该条件的理论。

### 5.3 对增长和 HIA 的含义

单个 Cell 稳定或 finite fuel 能保证执行结束，都不等于完整回路稳定、准确或有语义收益。有限 T 下，q≥1 也能写出有限几何级数，但误差可能快速放大；它没有上述长期鲁棒性。跨增长阶段若 q_N 趋近 1，即使每个有限图分别满足 q_N<1，误差放大量 1/(1−q_N) 仍会发散，需要统一稳定余量或随规模变化的明确预算。

受保护编辑只在给定 K_0 上限制输出，不自动保持 C、q 或 guard margin；每次候选改权重和连边都应重新核对这些合同。HIA 可以承载固定 ABI、坐标/单位/版本、资源与调度约束，不能凭语言或类型正确性生成缺失的观测信息、精确编辑解、全域 Lipschitz 常数或 foundation-model 泛化保证。量化、多重固定点、reset 和饱和的实际行为仍须按原实现核验。

## 6. 本轮实际核验及下一步边界

本轮仅新增本文。没有改 diagnostics 的 12 个文件，没有训练新模型或替换真实数据。六组 `fractions.Fraction` 检查已在当前环境实际执行，完整代码与真实输出附后。它们覆盖目标变化、零空间、撤回、加权 λ、编辑冲突/增广以及路由/有限回路反例；不把代数夹具算作任务性能或生产证明。

下一步实现应把 objective identity 固定到 baseline generation、原 anchor、权重归一化与样本窗口；明确每次动作是新数据、撤回、重优化还是表示变化。编辑拒绝理由应区分空间冲突与预算不足，Cell 增长提案再按对齐特征和独立任务评价验证。Circuit 接纳需要真实执行的共同域、误差/路由、调度及成本证据。本文关闭的是这些问题的数学歧义，未关闭实际未知表征成长、跨代删除、任意拓扑稳定或基础模型能力的研究问题。

## 附录：实际执行的精确核验

以下脚本只需 Python 3 标准库；所有判定都使用有理数，不使用浮点容差。可从代码块保存后直接运行。

```python
from fractions import Fraction as F
import json

report = {}
w, trajectory = F(0), []
for t in range(1, 5):
    w = (1 + w) / 2
    effective = F(1, 2 ** t - 1)
    assert w == 1 / (1 + effective)
    trajectory.append(str(w))
assert trajectory == ["1/2", "3/4", "7/8", "15/16"]
objective = lambda z: ((z - 1) ** 2 + z ** 2) / 2
assert objective(F(1, 2)) == F(1, 4)
assert objective(F(3, 4)) == F(5, 16)
report["moving_prior"] = {"trajectory": trajectory, "fixed_objective_first": "1/4", "fixed_objective_second": "5/16"}

seen, unseen, inconsistent = F(0), F(7), F(7)
for t in range(1, 3):
    seen = (2 + seen) / 3
    unseen = unseen
    inconsistent += 1
assert (seen, unseen, inconsistent) == (F(8, 9), F(7), F(9))
report["nullspace"] = {"valid_step_two": [str(seen), str(unseen)], "inconsistent_null_component_step_two": str(inconsistent)}

previous = F(1, 2)
assert (0 + previous) / 1 == F(1, 2)
assert (0 + F(0)) / 1 == 0
report["withdrawal"] = {"moving_anchor": "1/2", "original_anchor": "0"}

weight, gram, cross, anchor, lambda_mean = F(4), F(13), F(1), F(1), F(1, 2)
lambda_sum = weight * lambda_mean
sum_solution = (cross + lambda_sum * anchor) / (gram + lambda_sum)
mean_solution = (cross / weight + lambda_mean * anchor) / (gram / weight + lambda_mean)
wrong = (cross + lambda_mean * anchor) / (gram + lambda_mean)
assert sum_solution == mean_solution == F(1, 5) and wrong == F(1, 9)
report["weighted_scaling"] = {"matched_solution": str(sum_solution), "unmatched_solution": str(wrong)}

dot = lambda a, b: sum(x * y for x, y in zip(a, b))
a, residual, witness = [F(1), F(2)], [F(1), F(3)], [F(-2), F(1)]
assert dot(a, witness) == 0 and dot(residual, witness) == 1
best = dot(a, residual) / dot(a, a)
missing = [r - best * k for r, k in zip(residual, a)]
assert missing == [F(-2, 5), F(1, 5)] and dot(missing, missing) == F(1, 5)
delta, protected = [F(0), F(1), F(1)], [F(1), F(0), F(0)]
new_keys = [[F(0), F(1), F(0)], [F(0), F(2), F(1)]]
assert dot(delta, protected) == 0 and [dot(delta, k) for k in new_keys] == residual
assert dot([F(0), F(1)], [F(0), F(1)]) > F(1, 2) ** 2
report["protected_edit_and_extension"] = {"infeasible_witness_residual": "1", "least_squares_missing": list(map(str, missing)), "missing_squared_norm": "1/5", "extended_delta": list(map(str, delta))}

q, beta, reference, perturbed = F(1, 2), F(1, 10), F(1), F(1)
for _ in range(4):
    reference, perturbed = q * reference, q * perturbed + beta
error = abs(perturbed - reference)
assert error == beta * (1 - q ** 4) / (1 - q) == F(3, 16)
assert F(1, 2) > 2 * error
switched = lambda z: z / 2 + (1 if z >= 0 else -1)
assert switched(F(2)) == 2 and switched(F(-2)) == -2
ratio = abs(switched(F(1, 100)) - switched(F(-1, 100))) / F(2, 100)
assert ratio == F(201, 2)
report["routing_and_finite_cycle"] = {"step_four_error": str(error), "margin": "1/2", "two_fixed_points": ["-2", "2"], "cross_guard_gain": str(ratio)}
print(json.dumps({"passed_groups": len(report), "results": report}, ensure_ascii=False, indent=2))
```

脚本 UTF-8 内容 SHA-256：`e475c65b1d3ecf30f9fad9aba20bc3692350741e9ba4da3655df0c59cd3e1214`。本轮实际标准输出：

```json
{
  "passed_groups": 6,
  "results": {
    "moving_prior": {
      "trajectory": [
        "1/2",
        "3/4",
        "7/8",
        "15/16"
      ],
      "fixed_objective_first": "1/4",
      "fixed_objective_second": "5/16"
    },
    "nullspace": {
      "valid_step_two": [
        "8/9",
        "7"
      ],
      "inconsistent_null_component_step_two": "9"
    },
    "withdrawal": {
      "moving_anchor": "1/2",
      "original_anchor": "0"
    },
    "weighted_scaling": {
      "matched_solution": "1/5",
      "unmatched_solution": "1/9"
    },
    "protected_edit_and_extension": {
      "infeasible_witness_residual": "1",
      "least_squares_missing": [
        "-2/5",
        "1/5"
      ],
      "missing_squared_norm": "1/5",
      "extended_delta": [
        "0",
        "1",
        "1"
      ]
    },
    "routing_and_finite_cycle": {
      "step_four_error": "3/16",
      "margin": "1/2",
      "two_fixed_points": [
        "-2",
        "2"
      ],
      "cross_guard_gain": "201/2"
    }
  }
}
```
