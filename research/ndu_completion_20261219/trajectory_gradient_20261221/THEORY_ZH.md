# 固定菜单仿射 NDU 的单轨迹联合梯度

本稿只研究当前有限生成菜单、仿射终端回报 `quality − λ × cost`。它把已有 320 叶精确训练目标改写为可抽样的无偏一阶梯度，不声称解决一般递归 NDU、未知反馈模型、全局最优训练或 greedy 部署改进。后附 Fraction 检查使用独立有限合成模型，不读取任何训练、验证、测试或外部标签。

## G1：混合离散与连续计算图的完整梯度

记参数为 `ω=(θ,φ)`：θ 包括 encoder、heads、refiners，φ 包括 actor。ε 的分布不依赖 ω，表示固定输入及连续重参数化噪声；它不包含已经决定离散轨迹的 categorical 随机数。离散轨迹 `d=(d₁,…,d_K)` 包括实际抽取的 token、动作与 STOP。提前终止后可补确定性 STOP，使长度 K 固定；补项概率为 1、score 为 0。

在某参数开邻域内假设：有限合法轨迹集合不变；每个合法条件概率为正；沿固定 `(ε,d)` 的确定性计算与条件概率可微；期望与一阶导数可交换。固定架构费用和 used/budget mask 只依赖离散历史，满足第一条。参数控制硬阈值、支持集变化、无界停止以及 confidence 排序或 max 在平局处的不可微性不被这些假设自动覆盖；当前特征应在相应光滑区域使用命题。

定义

\[
J(ω)=\mathbb E_ε\sum_d p_ω(d\mid ε)F_ω(ε,d),\quad
A=\nabla_ωF_ω(ε,d),\quad S=\nabla_ω\log p_ω(d\mid ε).
\]

其中 A 保持所抽取的离散索引和 ε 不变，仍对全部连续路径求导。则

\[
\boxed{\nabla_ωJ=\mathbb E[A+FS]},\qquad
S=\sum_{t=1}^K\nabla_ω\log r_ω(d_t\mid ε,d_{<t}).
\]

证明：逐项对 `pF` 用乘积法则，再以 `∇p=p∇logp` 合并两项。有限集合允许交换求和；期望交换由上述假设保证。对每个条件分布求导还给出 `E[S_t | ε,d_<t]=0`，因而 `E[S]=0`。确定性补项没有额外贡献。这里的导数是整个条件计算图的导数，不是把状态当成外部常量后的局部参数导数。

### Encoder、连续载荷与 confidence 必须进入 actor 的 θ 链

设固定标准化坐标 `z=(x_θ−μ)/s`，actor logits 为 `ℓ=αᵀz+β`，其中 `α∈R^{96×3}`、μ 和正尺度 s 已冻结。在固定合法菜单上令 π 为 masked softmax，则

\[
\nabla_θ\log π_a=(D_θx_θ)^\top\operatorname{diag}(s^{-1})α(e_a-π),\qquad
\nabla_α\log π_a=z(e_a-π)^\top.
\]

`x_θ` 包含 encoder 隐状态、当前连续图片及当前 token 的概率、最大概率和 margin。这些项随 θ 变化。离散 token/used/spent 在该条已抽取路径上固定，但产生概率和载荷的网络不能 detach；可训练 token embedding 的参数也仍要求导。忽略上述状态链会漏掉生成器通过 actor 改变后续路线概率的贡献。

初始 token 和实际执行 T 时的新 token 各自贡献生成分布的 score。未执行的 refiner 不贡献该条样本的路径计算或 score；实现一个 categorical 分布时，其正常归一化所需的 logits 仍须计算。当前回报直接依赖生成器载荷而不直接依赖 actor 参数，所以 `A_φ=0`；这不使 `S_θ` 中的 actor 状态链消失。

### 费用与停止

令 `F=R_θ−λC(d)`。固定 d 后 `∇C(d)=0`，但 `−λC(d)S` 一般不为零，不能因 MAC 账本不可微而删去费用的概率梯度。当前动态 STOP/T/TI/I/IT 分别计 6,080/9,568/14,496/11,296/14,496 MAC，静态 T 为 8,992；这些数值来自已有固定实现，本稿不重新测量。

单轨迹估计可避免显式展开全部 320 叶，但增加方差；backward、优化器、baseline 和抽样的训练成本不在上述推理 MAC 中。无偏性不保证更低训练总成本、收敛速度或更优 greedy 输出。HIA 整数量化 argmax 也不是本命题的可微训练算子。

## G2：可预测 baseline 与一阶 surrogate

令 `S_t=∇log r_ω(d_t|ε,d_<t)`。若 `b_t` 只依赖抽取 `d_t` 前的信息，且相关乘积可积，则条件归一化给出

\[
\mathbb E[b_tS_t]=0,\qquad
\nabla J=\mathbb E\left[A+\sum_t(F-b_t)S_t\right].
\]

baseline 可以依赖当前参数、已发生的训练历史或当前输入，但不能把当前或后续被估计的随机选择包含进来后仍直接援用这个条件独立结论。baseline 是训练控制变量；它的输入许可不等于部署 actor 可以读取隐藏标签。

记 `sg` 为停止梯度，一次梯度上升的 surrogate 可写为

\[
L=F+\sum_t\operatorname{sg}(F-b_t)\log r_ω(d_t\mid ε,d_{<t}).
\]

对固定样本自动微分得到 G2 的估计量。保留第一项 F 的连续路径图和 log-prob 的 θ 状态链；只停止系数 `F−b_t` 的梯度，抽样的离散索引视为常量。采用最小化优化器时使用 `−L`。若不停止系数梯度，将额外出现 `log r_t ∇(F−b_t)`，一般造成偏差。停止梯度只改变求导语义，不创造统计独立性。这是无偏一阶梯度构造，不能把对该 surrogate 再求导自动当成无偏 Hessian。

## G3：完整联合梯度的最小二阶矩常数 baseline

假设 `A,S,F S` 有限二阶矩，令 `G₀=A+FS`，`B=E||S||²`。若 B>0，在固定 θ/φ 坐标和欧氏范数下，所有常数 b 中唯一的最优值为

\[
\boxed{b_*={\mathbb E[(A+FS)\cdot S]\over\mathbb E\|S\|^2}}
={\mathbb E[A\cdot S]+\mathbb E[F\|S\|^2]\over B}.
\]

证明：`E||G₀−bS||²=E||G₀||²−2bE[G₀·S]+b²B`。完成平方即得，且所有 b 的均值相同，因此

\[
\operatorname{tr}\operatorname{Cov}(G_b)-\operatorname{tr}\operatorname{Cov}(G_{b_*})=B(b-b_*)^2.
\]

若 B=0，S 几乎处处为零，baseline 不产生作用。固定正定度量 M 下可把内积替换成 `uᵀMv`；参数缩放或 Adam 的几何会改变最优 b。因此本命题并非坐标不变的最优 baseline，也未声称每个坐标方差都同时最小。`E[F]` 通常既不是 score 加权最优值，也遗漏 `E[A·S]`。用同一批样本估计分子分母后回填，会再次引入相关性；独立 pilot、前一批或适当交叉拟合可保持无偏性，但不自动取得精确最优二阶矩。

### 精确反例：value baseline 把零方差或低方差变成方差 1

取 `P(A)=θ`、`P(B)=1−θ`，`F_A=1−θ−c`、`F_B=θ−c`。在 θ=1/2，`J=2θ(1−θ)−c` 的导数为 0，路径导数为 `A=(-1,+1)`，score 为 `S=(2,−2)`。于是

| baseline | 两种梯度取值 | 方差 |
|---|---|---|
| 0 | `(-2c,+2c)` | `4c²` |
| `E[F]=1/2−c` | `(-1,+1)` | `1` |
| `b_*=−c` | `(0,0)` | `0` |

对 `0≤c<1/2`，value baseline 严格增大方差；c=1/8 时分别为 1/16、1、0。原因不是 baseline 破坏无偏性，而是它破坏路径项 A 与 score 项原有的抵消。G3 中 `E[A·S]=−2`、B=4 正好给出遗漏的位移 −1/2。

## G4：包含自身的 batch 均值与 leave-one-out

在固定参数和固定批大小 n 下，设各条 `(F_i,A_i,S_i)` 条件独立同分布，`E[S_i]=0`。条件可固定当前输入或一个在采样前已确定的上下文，但不能包含当前待估的随机选择。令 `F̄=n⁻¹ΣF_i`，则

\[
\mathbb E\left[{1\over n}\sum_i\{A_i+(F_i-\bar F)S_i\}\right]
=\mathbb E[A]+(1-1/n)\mathbb E[FS]
=\nabla J-{1\over n}\mathbb E[FS].
\]

证明：`E[F̄ S_i]=E[F_iS_i]/n`，其余项由条件独立性和零 score 均值消失。缩小的是 score 项，不是整个联合梯度；因此把整个估计量乘 `n/(n−1)` 一般不正确。

对 n≥2，`b_{−i}=(Σ_{j≠i}F_j)/(n−1)` 条件独立于第 i 条轨迹，G2 给出无偏性。逐样本还有

\[
F_i-b_{-i}={n\over n-1}(F_i-\bar F).
\]

因此只校正 score 部分，正好等于 leave-one-out 估计；n=1 没有这种定义。共享当前抽样随机数、把第 i 个回报放进 baseline 拟合、批内更新参数或按当前结果自适应停止批次，都不能直接援用本结论。即使对 batch mean 作 stop-gradient，包含自身引起的统计偏差仍然存在。条件独立但异分布也可用相应的逐项零均值证明；本稿资格只检验上述同分布模型。

### 精确反例：θ=1/3、n=2

取 `F_A=θ`、`F_B=1−θ`，`P(A)=θ`。此时 `J'=4θ−2=−2/3`，`E[A]=E[FS]=−1/3`。

| 有序 batch | 概率 | 包含自身的均值 baseline | leave-one-out |
|---|---|---|---|
| AA | 1/9 | 1 | 1 |
| AB | 2/9 | −3/8 | −3/4 |
| BA | 2/9 | −3/8 | −3/4 |
| BB | 4/9 | −1 | −1 |

前者期望为 −1/2，偏差 +1/6；后者期望为 −2/3。错误地把前者整个梯度乘 2 得 −1，仍非真实梯度。

## 合成资格的独立对照

附带有限模型令 `e∈{0,1}`、`P(e=1)=2/3`，初始 token `i~Bernoulli(θ)`，隐藏表示 `h=θ`，选中 token 的 confidence `c_i=iθ+(1−i)(1−θ)`，连续载荷 `y=θ²+e/4+i/8`。第二个离散动作 `a~Bernoulli(ρ)`，其中

\[
ρ={1+φ+h+c_i+y\over8},\qquad
F={y+aθ+i\over3}-λ(1+2a).
\]

该模型同时包含 token score、encoder/confidence/payload 到 actor 的 θ 链、直接 payload 导数和路线费用，独立于仓库训练实现。先解析积分 a、i、e 得到

\[
\barρ={2+φ-7θ/8+3θ^2+1/6\over8},\quad δ=θ/3-2λ,\quad
J=θ^2/3+1/18+3θ/8-λ+δ\barρ,
\]
\[
\partial_θJ=2θ/3+3/8+\barρ/3+δ(-7/8+6θ)/8,\qquad
\partial_φJ=δ/8.
\]

资格再独立枚举八个 `(e,i,a)` 叶，对照这些闭式值及梯度。它还故意删除 actor 的 θ 状态链，预期漏项 `δθ/2`；删除 token score，预期漏项 `3/8+δ(2θ−7/8)/8`；删除 A，预期漏项 `E[A]`。所有负对照必须按精确有理数发现偏差。

为检查停止梯度的求导合同而无需近似 log，使用在锚点 ω 附近的一阶等价 ratio surrogate：`F_{ω̃}+sg(F_ω−b) p_{ω̃}(d)/sg(p_ω(d))`。锚点导数同为 `A+(F−b)S`。每个坐标上的被检表达式为三次以下多项式，因此四点中心差分是该有限多项式的精确导数恒等式；资格使用 Fraction 与固定步长，不将浮点误差容差当成证明。

这些检查只验证指定有限模型和反例，不能代替 G1–G4 的一般证明，也不能估计真实大模型方差、收敛或训练收益。任何后续实际单轨迹训练需另行冻结 protocol，并先验证梯度链、合法停止和成本记录。

## 公开文献与本稿增量

- Schulman、Heess、Weber、Abbeel，2015，[Gradient Estimation Using Stochastic Computation Graphs](https://proceedings.neurips.cc/paper/2015/file/de03beffeed9da5f3639a621bcab5dd4-Paper.pdf)：混合确定性/随机计算图、surrogate 与可预测 baseline 的公开基础。本稿将这些原则具体落实到当前 θ 相关 actor 状态和固定菜单，不把框架本身当作新定理。
- Greensmith、Bartlett、Baxter，2004，[Variance Reduction Techniques for Gradient Estimates in Reinforcement Learning](https://jmlr.org/papers/volume5/greensmith04a/greensmith04a.pdf)：公开讨论最优 baseline、二阶矩和普通 value baseline 的局限。其 POMDP/平均回报设定不同于本稿；含 `A·S` 的有限联合梯度公式、两个精确反例和合成耦合模型在本稿独立推导，不冒充原论文原句或原定理。

本稿的研究价值是给出下一项可实施的抽样梯度合同及会使其偏差的具体删项，尚未取得新的训练或生成质量实测。
