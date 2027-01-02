# 联合输出组合：协方差、凹性与可执行语义

## 已有结论与新增部分

仓内 `CONTINUOUS_NDU_CONTROL_THEOREM_V1_ZH.md` 第 6 节已证明共同槽、共同 profile 下私有随机路由不提高最优值。原 Git blob 为 `3ba27e8240873d0db00aa8b40b0c69c0878e112f`；本轮从已读缓存恢复原件，没有重跑。这里新增联合交付的协方差组合问题、凹性、最优性条件和执行要求，没有模型调用或真实质量结果。

沿用 [原 unscaled 节点](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/909a431d13d597e5a6c3a880148f8ea487484cf2)：

\[
H_h(u)=(1+h\rho)u+h\lambda\log\cosh u,\qquad
\Phi_\beta(Y)=EY-\beta(\sqrt{1+\operatorname{Var}Y}-1).
\]

h>0、ρ≥λ≥0、β≥0 时，H 严格递增。共同 H 与相同确定费用下，节点效用排序等价于 Φ 排序；动作确定费用不同则比较完整的 Φ−cost。期望、方差均条件于同一个合法可见状态；随机费用先进入净 atom。

## 1. 随机路由与联合输出

在看到后继结果以前随机选择一个动作，条件律确为混合律时，

\[
\mu_{mix}=\sum_a\alpha_a\mu_a,\quad
v_{mix}=\sum_a\alpha_a v_a+\operatorname{Var}_\alpha(\mu_a).
\]

平方根递增且凹，故 Φ(Y_mix)≤Σα_aΦ(Y_a)≤max_aΦ(Y_a)。这是已有论证在完整净 atom 合同下的表达。新观察后改变动作使用了不同信息集；不同 H、付款时钟和停止时刻也不属于这个共同节点。

真正联合组合需要同一条件场景的向量 R。仅当物理执行与固定任务评分支持 Y_w=wᵀR 时，才有

\[
EY_w=\mu^Tw,\qquad \operatorname{Var}Y_w=w^T\Sigma w,
\qquad \Sigma=\operatorname{Cov}(R\mid\mathcal F_t).
\]

w 表示可执行的资源或输出贡献配比；评分权重由任务固定，不能由控制器把困难模态权重调零。必要输出、最低帧数、离散 chunk、预算和跨模态一致性进入可行域或动力学。不同任务或模型版本的边际 loss 列表不唯一确定配对协方差；原始 token、pixel、sample 直接加权通常也不是合法输出。

## 2. 固定节点的凹组合问题

假定可行域非空、紧且凸，Σ 半正定。共同节点上的确定线性费用 kᵀw 从均值扣除，令 m=μ−k：

本次配比优化中，条件联合 R 的律、μ、Σ 均固定；若资源配比改变生成动力学和 R 的条件律，还须加入这些依赖，不能套用以下固定律导数。

\[
F(w)=m^Tw-\beta(\sqrt{1+w^T\Sigma w}-1),\qquad s=\sqrt{1+w^T\Sigma w}.
\]

该线性费用在给定 w 时确定，不替换事件费用或不同付款时钟。直接求导得

\[
\nabla F=m-\beta\Sigma w/s,\qquad
\nabla^2(-F)=\beta\left(\Sigma/s-(\Sigma w)(\Sigma w)^T/s^3\right).
\]

由半正定型的 Cauchy–Schwarz 不等式，任意 v 满足

\[
v^T\nabla^2(-F)v
=\frac{\beta[(1+w^T\Sigma w)v^T\Sigma v-(v^T\Sigma w)^2]}{s^3}
\ge\frac{\beta v^T\Sigma v}{s^3}\ge0.
\]

所以 F 凹，最优值存在；β>0 且 Σ 在可行集合的非零差方向上正定时，最优点唯一。因 H''=hλsech²u≥0，H 的逆函数递增且凹，H⁻¹(F−hc) 也凹，并与 F 有相同最优配比。共同 ρ、λ 改变节点值与跨期递推，但在这个固定节点不改变配比排序。

对多面体 W={w≥0,1ᵀw=1,Aw≤b}，全局最优性等价于原可行性与相应 KKT 乘子条件：

\[
\nabla F(w)=\nu\mathbf1+A^T\eta-\zeta,\quad\eta,\zeta\ge0,
\quad\eta_j((Aw)_j-b_j)=0,\quad\zeta_iw_i=0.
\]

充分性由凹性得到，必要性由多面体法锥表示得到；不推广到非凸输出约束。标准 simplex 上另有全局值差上界

\[
F(w_*)-F(w)\le\max_i\partial_iF(w)-w^T\nabla F(w)=G(w).
\]

证明：凹性给 F(v)−F(w)≤∇F(w)ᵀ(v−w)，再对 simplex 最大化右边。报告 ε 最优需要 G 的严格上界，浮点点值近零不够。预算 W 是 simplex 子集时，这仍是有效但可能较松的放松上界；更紧的预算 gap 为 max_{v∈W}∇F(w)ᵀ(v−w)，实际动作必须保持可行。

## 3. 二输出的严格例子

两个等概率配对场景 R=(-1,0) 或 (0,-1)，β=1。每个单独动作及观察前随机二选一的混合律都有 μ=−1/2、v=1/4、Φ=1/2−√5/2。

若执行合同允许按 w=(1/2,1/2) 同时交付两项线性贡献，每个场景的结果都是 −1/2，方差零、Φ=−1/2，增益为 √5/2−1>0。一般 w=(t,1−t) 的方差为 (t−1/2)²，因此 t=1/2 唯一最优。收益来自联合输出的负相关抵消；实际额外费用与交付可行性必须另验。此例不是已观察的多模态质量改善。

若同时运行两条完整生成路线，实际费用通常是两条路线的执行费用之和；不能因为最终贡献各乘 1/2，就把已发生的计算费用也减半。上述 kᵀw 仅适用于真正支持相应资源分配和线性计费的执行合同。

配套检查另比较一次额外 1/8 的联合交付费用，足以逆转未计此费时的组合收益。这是两个执行菜单的独立收费比较，不声称“两个端点费用零、中点费用 1/8”属于同一线性 k 模型。

## 4. 接入 HCSN / Cell

联合场景记录绑定 context、合法观察时间、任务评分版本、模型版本、候选动作、逐场景净回报和付款时点。缺少配对项时不能补零构造协方差。执行层把 w 翻译成真实动作序列，记录预算、输出、提交和恢复状态。

[Cell advisory 接口](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e8696780039a2e15dbb26ac5eea307be3b4f717c) 提供快照与候选排序的绑定边界；还须接真实 solver、完整费用、owner 提交与恢复读回。协方差字段不能替代这些执行环节。

训练阶段改善 encoder、HCSN 动力学、decoder 与条件联合律，再用完整递归 NDU 比较有成本的候选。非线性 decoder、语义互补或轨迹评分应进入联合状态和固定 terminal score，不能强套线性贡献假设。Bellman 的单调性、不变域与信息时钟条件仍需满足，配比凹性不代替它们，也不代表整个 foundation model 的训练是凸问题。

配套有限算术检查仅验证指定联合律、混合律、协方差和严格排序，额外逆解与神经调用均为零。真实配对数据、可交付组合目录、带成本的输出改善与全局 solver 接线仍按各自证据验收。
