# 递归 NDU 的终值伴随与真实参数链

## 1. 本轮闭合的对象

本目录给出固定策略、固定概率、固定偏好与费用下的递归条件确定性等价（CE）终值梯度。它把「一个终值表对应一个递归 NDU」推进为「每个终值变化如何影响根 NDU」的可执行参考。真实 73 节点、60 隐藏状态的全部 10368 个请求策略已经执行；6912 个常风险参数策略通过独立扁平分布核验，324 个预定方向通过差分核验。完整运行见本文件第 8 节和 `neural_adjoint_runtime_receipt.json`。

这仍不是神经网络参数梯度的完整执行：真正的训练还需要将这里的终值权重传回真实 encoder、递归状态、refiner、decoder 和质量函数。本轮提供一个共享参数的合成全链见证，保留只微分 decoder 会反号的反例，不把它称为真实 checkpoint 训练。

本轮沿用显式 H=2 的固定终止时刻协议。STOP 冻结当前输出并在深度 2 以终局 eta 结算；等待不产生新信息，也没有模型中未声明的等待费。该最优性范围只覆盖声明的 H=2 策略类。即使一项物理预算还能容纳更多更新，也不能据此把 H=2 最优策略称为预算内所有生成策略的全局最优。原始「STOP 立即结算」结果保留在原报告中，未被覆盖。

## 2. 有限树上的目标

隐藏目标为 h，已知输入条件后验为 p(h)。节点 i 保存生成状态、深度、剩余预算等充分信息；动作与后继图由冻结确定性策略指定。生成噪声分支概率 q_i(k) 与隐藏目标条件独立，后验在本轮树中不因生成噪声更新。记：

\[
C_\eta^p(x)=-\eta^{-1}\log\sum_jp_j e^{-\eta x_j},
\qquad C_0^p(x)=\sum_jp_jx_j .
\]

终止节点的真实效用表为 U_i(h)，共同终局参数为 eta_T。非终止节点的偏好参数为 eta_i，所选动作的声明 MAC 为 m_i，效用价格为 lambda：

\[
V_i=\begin{cases}
 C_{\eta_T}^{p}(U_i),&i\text{ 为 STOP};\\
 C_{\eta_i}^{q_i}((V_{ik})_k)-\lambda m_i,&i\text{ 继续}.
\end{cases}
\quad J=V_0-\lambda m_{\rm initial}.
\]

p、q、eta、策略、费用与硬预算在这次微分中固定。约束必须在每个正概率到达路径上成立；平均费用未超预算不足以替代逐路径可行性。零概率分支不为梯度贡献质量，也不应触发不实际到达路径的虚假可行性失败。

`recursive_adjoint.py` 验证有根、无合并、严格递增深度的树和有限效用。它在已到达图上计算目标，保留不可达哨兵，不把所有图节点都当作策略实际访问的状态。DAG 合流、循环、概率依赖历史但未进入状态等情况需要另外的语义和实现。

## 3. 局部倾斜权重和伴随守恒

对固定 p 和 eta 求导，有

\[
\frac{\partial C_\eta^p(x)}{\partial x_j}
 =\omega_j
 =\frac{p_j e^{-\eta x_j}}{\sum_\ell p_\ell e^{-\eta x_\ell}},
\quad\omega_j\ge0,\quad\sum_j\omega_j=1.
\]

eta=0 时取 omega=p。这是效用空间的导数，不是关于模型参数的定义。实现复用 `risk_reference.ce_value_gradient` 的数值稳定指数移位；零概率质量的权重为零。

令 alpha_0=1。每个继续节点将其伴随传给后继：

\[
\alpha_{ik}=\alpha_i\omega_{ik},\qquad
\omega_{ik}=
\frac{q_i(k)e^{-\eta_i V_{ik}}}{\sum_\ell q_i(\ell)e^{-\eta_iV_{i\ell}}}.
\]

每个终止节点进一步倾斜隐藏目标：

\[
\nu_{ih}=
\frac{p(h)e^{-\eta_TU_i(h)}}{\sum_g p(g)e^{-\eta_TU_i(g)}},
\qquad
w_{ih}:=\frac{\partial J}{\partial U_i(h)}
 =\alpha_i\nu_{ih}.
\]

未终止和不可达节点的 U 项权重为零。链式法则给出上述公式；树的每个局部权重都非负且和为 1，因此每次把一个活跃节点的质量替换为子节点质量时总量守恒。有限树最终全部到达终止节点，从而

\[
w_{ih}\ge0,\qquad \sum_{i\in{\cal T}}\sum_hw_{ih}=1.
\]

这个守恒也是平移等变性的微分形式：所有终局效用加同一常数 c，根价值也加 c。它不能说明风险权重是生成数据的真实频率，不能说明已经得到一个校准的后验。

对选中节点的独立动作费用，保持可行集合不变时：

\[
\frac{\partial J}{\partial m_i}=-\lambda\alpha_i,\qquad
\frac{\partial J}{\partial m_{\rm initial}}=-\lambda.
\]

若改变共同价格而保持费用与路径合法性不变，则
\(\partial_\lambda J=-m_{\rm initial}-\sum_i\alpha_i m_i\)。
这里的 alpha 是风险敏感的伴随。物理期望 MAC 应使用原始 q 的到达概率 r_i：
\(E[M]=m_{\rm initial}+\sum_i r_i m_i\)。两者通常不同。预算改变导致动作合法性改变时存在离散边界，上述费用导数不承诺跨越边界后的导数。

合成见证中，价格导数为 -3.9647971866005953，中心差分为 -3.964797186589708；同一策略的物理期望 MAC 为 4。把前者改写成负物理期望费用会丢掉风险效应。

## 4. 常 eta 的扁平核对，变化 eta 的非扁平性

所有内部和终局 eta 相等时，条件 CE 的塔性质和现金平移性质给出：对每条终止路径 t 及隐藏状态 h，

\[
J=C_\eta^{P}(U_{t}(h)-\lambda M_t),\qquad
w_{ih}=\sum_{t:\operatorname{terminal}(t)=i}
\frac{P(t)p(h)e^{-\eta(U_i(h)-\lambda M_t)}}
{\sum_{s,g}P(s)p(g)e^{-\eta(U_s(g)-\lambda M_s)}} .
\]

必须保留分支相关的总费用 M_t。忽略它会改变路径风险倾斜。提前 STOP 可以补上无影响的后续噪声硬币；聚合重复终止节点后的权重应相同。

变化 eta 时，每条路径沿途使用不同的局部指数倾斜，其乘积一般不能写成某一个 eta 对最终 U 减费用的一次倾斜。七节点见证中，(2,4,8) 的权重与使用根 eta=2 扁平的最大差为 0.2441234957，与使用终局 eta=8 扁平的差为 0.08277882364。真实神经树上的对应差见第 8 节。特殊退化情形可以相等，例如噪声幅度为零、沿两个硬币后继的价值相同；这不构成一般扁平化定理。

## 5. 从终值权重到真实神经参数梯度

若 theta 仅通过真实生成效用 U(theta) 进入目标，所有概率、偏好、策略和费用保持固定，则有限维链式法则是

\[
\nabla_\theta J
 =\sum_{i,h} w_{ih}\nabla_\theta U_i(h).
\]

例如 \(z_0=E_\theta(x)\)，\(s_{ik}=F_\theta(s_i,a_i,\epsilon_k)\)，
\(y_i=D_\theta(s_i)\)，\(U_i(h)=u(y_i,y_h^\star)\)。此时
\(\nabla_\theta U_i(h)\) 必须包括 encoder、所有到达该节点的递归状态和 transition、decoder、真实质量 u 的全部路径。共享参数在不同节点的贡献相加，不能只对根、当前输出层或某个独立代理 reward 求导。

计算一阶梯度时，可以将当前数值 w 作为已评估系数，对
\(\sum_{i,h}\operatorname{stopgradient}(w_{ih})\,U_i(h)\)
执行 VJP。若在这个替代标量里再次对 w 求导，就多算一遍权重依赖项。这个替代标量的数值不是原始 NDU；它也不自动提供正确 Hessian。高阶微分应直接微分完整嵌套目标或明确实现二阶伴随。若训练目标是 N 个输入的均值，还须乘 1/N。

本轮共享 theta 的合成见证使用
\(z_0=\tanh(0.7\theta)\)，
\(z_{\rm child}=\tanh(\theta z_{\rm parent}+0.12\,\operatorname{sign})\)，
\(y=\tanh(1.2z+0.2\theta)\)，
\(U(h)=\exp[-(y-y_h^\star)^2]\)。
所有递归状态共享同一 theta。常 eta=4 时：

| 计算 | 导数 |
| --- | ---: |
| 完整质量路径 VJP | -0.008842398800381512 |
| 独立标量中心差分 | -0.00884239881315807 |
| 错误地冻结 encoder/transition，只微分 decoder | +0.01830837502632588 |

变化 eta=(2,4,8) 的完整导数为 -0.1527905271611356，差分为 -0.1527905272302732；错误的 decoder 局部导数为 -0.020999295015123112。前一例反号说明「存在一个能反传的 loss」不足以证明它是原 NDU 的梯度。

当前真实 73 节点实验保存了 U 和策略，没有保存所有节点的可微神经状态链。故其输出是精确有限模型的 dJ/dU，不是实际 checkpoint 的 dJ/dtheta。后续真实参数审计必须保存或者重新产生与冻结协议一致的节点状态；仅用初始 z 做 STOP 末层梯度，只能闭合 STOP 局部接口。

## 6. 概率、策略和偏好变化时的附加项

若离散概率 q_theta 也变化，并且当前支持中的正概率在邻域内保持正，单个 CE 的总微分为

\[
dC_\eta^q(V)
 =\sum_k\omega_k\,dV_k
   -\frac1\eta\sum_k\omega_k\,d\log q_k
\quad(\eta>0).
\]

风险中性极限为
\[
dC_0^q(V)=\sum_kq_k\,dV_k+\sum_kq_kV_k\,d\log q_k.
\]
第二项是概率 law 的 score 项。它不能用终值权重乘 dU 替代。隐藏目标后验 p_theta 同理；费用、eta 的变化还有自己的导数。零概率进入支持、硬掩码改变和政策分支切换需要单独处理，不应用上述固定支持公式直接跨越。

见证固定效用为 (-0.1,0.8)，仅改变 sigmoid 概率。dU/dtheta=0，但 eta=0 时真实梯度为 -0.225，eta=2 时为 -0.1790744675497561，差分吻合。只看 dU 会错误报告零梯度。

连续可重参数化噪声可用 pathwise 方法通过生成状态微分；离散 law 可以使用 score。两者必须对应同一实际概率模型，不能对同一变化重复计分。数据采样概率、行为策略修正概率、风险倾斜权重、learned belief 和生成 logits 分别承担不同语义。

对条件 CE 而言，学习 eta 会改变目标偏好本身，不自动意味着外部质量提升。关于 entropic log-score 不能直接校准 belief 的独立推导见 `RISK_CALIBRATION_ZH.md`：真 law p 固定时，最大化 \(C_\eta^p(\log q)\) 的全 simplex 解为 \(q_h\propto p_h^{1/(1+\eta)}\)，通常不是 p。不能把训练出的风险敏感生成分布或本文件的 w 当作后验概率。

### 6.1 与上游 NDU-RL 的 actor 合同对齐

本轮已经读取一手仓库 [TrillionniumFoundation/NDU](https://github.com/TrillionniumFoundation/NDU/tree/a9bb347c1f957faebfce0bca1f161de121d80f28/NDU-RL)，固定 ref 为 a9bb347c1f957faebfce0bca1f161de121d80f28：

- [SEMANTICS.md](https://github.com/TrillionniumFoundation/NDU/blob/a9bb347c1f957faebfce0bca1f161de121d80f28/NDU-RL/docs/SEMANTICS.md)，Git blob 24cd0773e2d4c1730cda38085bbf8d4c5a7edcf0。
- [SHARED_ACTOR.md](https://github.com/TrillionniumFoundation/NDU/blob/a9bb347c1f957faebfce0bca1f161de121d80f28/NDU-RL/docs/SHARED_ACTOR.md)，Git blob edacc9f24f8254bf37303caa8a1882a68a6d2a36。

其合同对每个动作的完整 reward/payment/duration/next 联合原子取条件 CE，然后令
\(V(s)=\sum_a\pi(a\mid s)Q(s,a)\)。动作随机化在 CE **外部**。
因此当前状态对动作 logit 的项为
\(w(s)\pi(a\mid s)[Q(s,a)-V(s)]\)，其中 w(s) 是由先前转移传来的风险和折现伴随；共享 actor 必须对所有状态执行 VJP。当前转移的风险倾斜影响后继伴随，不能提前错误地用它改写当前外部动作混合。

若另行定义动作也在指数期望之内，那是不同目标，其 action score 含 CE 内部倾斜和上一节的概率项。不能把两种公式混用。这里固定确定性动作的终值伴随兼容其条件风险递归的链式计算，却不宣称已经实现上游的随机 shared actor 梯度。上游已实现的完整共享 actor 链式法则也不应被重复包装成这里的新定理。

## 7. 最大化策略、可微性和 BSDE Z 的边界

设声明有限策略集为 P，每个固定策略目标 \(J_\pi(\theta)\) 在当前邻域可微；\(J^\star(\theta)=\max_{\pi\in P}J_\pi(\theta)\)。若存在唯一活跃策略，或所有并列活跃策略梯度相同，最大目标的梯度等于该活跃梯度。有限集合和严格值差保证唯一策略在足够小邻域不变。

一般并列时，方向导数是
\[
D J^\star(\theta)[d]
 =\max_{\pi\in\arg\max J_\pi(\theta)}
 \langle\nabla J_\pi(\theta),d\rangle .
\]
选择一个确定性 tie-break 的固定策略权重，只给出这个策略的梯度；它属于有限光滑最大值的 Clarke 广义梯度集合，不能称为任意方向的目标导数，也不能在非凸情形不加说明地称为全局凸次梯度。

见证 \(J^\star(\theta)=\max(\theta,-\theta)=|\theta|\) 在 theta=0 的向左、向右方向导数都为 1，而选中 +theta 分支后其梯度乘左方向为 -1。这个反例保留在 `verify_recursive_adjoint.py`。本轮 324 个方向差分固定了已选策略，没有在微小扰动后重新跑最大化；它验证的是固定策略导数。

即使有限控制树上的 DP 是精确的，关于共享神经参数 theta 的目标仍可能非凸。控制策略的全局最优、神经权重的全局最优、有限样本误差与真实任务泛化分别是独立问题。存在性结果不提供可用训练步长，也不自动提供参数可微性或收敛率。

在足够光滑的连续状态 Markov 扩散/BSDE 表示中，Z 可能对应 \(\nabla_s V\,\sigma\) 等状态噪声敏感度。它不等于 \(\nabla_\theta J\)。这里的 w 和 alpha 是有限树伴随，若接入 BSDE 求解器仍须声明连续模型、驱动、状态正则性及状态到参数的链式关系，不能用一个名称替代这些条件。

## 8. 实际执行与证据边界

### 8.1 独立小模型见证

`verify_recursive_adjoint.py` 实际运行 7 个测试，Python 3.12.16，耗时约 0.0292 秒，失败和错误均为 0。它包含 56 个坐标方向中心差分、90 位 Decimal 的常 eta 扁平权重、变化 eta 反例、零概率与预算/循环边界、价格敏感度、共享参数全质量链、概率 score 项、最大策略并列边界。最大坐标差分误差 8.758008207543355e-11，常 eta 权重差 1.1102230246251565e-16。

这些是相互独立的公式/反例验证，不是 7 次训练，也不是独立性能样本。见 `recursive_adjoint_witness.json`。

### 8.2 冻结神经树的完整终值伴随

在 ROG 持久工作区实际执行：
`recursive-adjoint-theory-20261214/actual_v1`。
job 1a27546e7ce-10ced-19edc 已确认 succeeded、exit 0、output_complete 和 output_durable 均为 true。Python 3.14.4、NumPy 2.3.5，执行约 10.5643 秒。

覆盖全部 12 模型 × 3 噪声 × 3 eta 配置 × 3 预算 × 32 请求，共 10368 个请求策略；没有筛去失败、没有新增训练、没有新增神经前向。输入绑定原始及 fixed-T 共 75 个 manifest 成员的字节数与 SHA256。输出保留 36 个压缩梯度数组，总计 9819544 字节。

| 核验项目 | 规模 | 最大绝对误差 |
| --- | ---: | ---: |
| 常 eta 全矩阵独立扁平权重 | 6912 策略 | 4.440892098500626e-16 |
| 固定策略预定方向中心差分 | 324 组 | 7.163022952560993e-11 |
| 权重总和为 1 | 全部策略 | 2.220446049250313e-16 |
| 与已存 fixed-T 根价值一致 | 全部策略 | 4.440892098500626e-16 |
| 物理期望和最大 MAC | 全部策略 | 0 |
| 非负权重、终止节点和逐路径预算 | 全部策略 | 全部通过 |

方向不是按结果选择的：每组固定请求 0，效用表方向
\(\cos((i+1)(h+1)/7)\)，步长 1e-6。差分直接扰动终值表，未宣称这种扰动一定可以由某个神经参数实现。

在增加 eta=(2,4,8) 时，与强制扁平化的最大权重差为：

| 生成噪声范数 | 强制根 eta=2 | 强制终局 eta=8 |
| --- | ---: | ---: |
| 0 | 0.1380064934999639 | 5.551115123125783e-16 |
| 0.05 | 0.1380064934999639 | 0.0021513879230457 |
| 0.20 | 0.1380064934999639 | 0.00857415246736537 |

噪声为零时对终局 eta 的退化一致性，与有随机后继时的非扁平性同时保留。不能只展示符合预期的一行，也不能把不同 eta 的原始 NDU 数值横向当作统一质量排名。

每个数组保存终值权重、节点伴随、节点值、可达性、原概率到达频率、动作费用导数、根价值、权重和、物理 MAC 和两种错误扁平化的差异。源表与 fixed-T 策略表的哈希写入输出 manifest，方便从保留结果重新核验。

### 8.3 主要哈希

| 文件或原始输入 | SHA256 |
| --- | --- |
| recursive_adjoint.py | ae228ee9057389905bfe0ea8ef293161b439e54c21abf5d22f50de3ddf600c87 |
| audit_neural_adjoint.py | 45bc2349eb3fbe5b4a0a7fbe63f6da109c9f736db59651712009bd344aa81401 |
| NEURAL_ADJOINT_PROTOCOL.md | 367034a2e96edffff2ff362073f8bea7debfcf443df81bef94292d7f6a0ec86d |
| 原 recursive result.json | 61980a77e711e395d1a2118851f5e5f94af5f0cfd761c8cecf9e821393128091 |
| fixed-T analysis.json | 92da24f2810eb76441ee492030d6db107b70a72718400839024df5b5827fbef8 |
| 本轮 analysis.json（211541 B） | 99357f3aa01fb694a1a5912b48d967d3a839de1afbea1e4ef82116e23e682661 |
| 本轮 summary.json（5212 B） | f8053e9dda4deb378d8d7ae318932525dfcf46154029020658900433fb0e0c23 |
| 本轮 artifact-manifest.json（6762 B） | 7de68908888324f3f532f94ae039102c6fef7ef5daf71da5589e7e524d342fe9 |

## 9. 对训练方法下一步的具体要求

一个可审查的完整训练实现应把同一目标的五个部分接起来：真实条件状态和概率 law、固定合同下的递归 CE、控制器的动作语义、终值伴随、真实生成质量的参数 VJP。训练时还须保留已发生的查询与梯度费用，不能因为本轮离线求导很便宜就把原始 73 节点枚举 planner 的成本删除。

可先用已保存的初始 latent 与真实末层 affine 权重完成 STOP 参数梯度核验，再为完整 H2 导出每个节点的 latent/core 以及完整前向重放信息。应分别核对固定策略参数差分、actor 概率项、transition 概率或 reparameterization 项；只有这些接口与实际生成器一致之后，才进入预先冻结数据和步长规则的训练比较。

本轮闭合了有限固定策略递归 NDU 的终值梯度及其真实神经效用表执行；尚未闭合完整真实生成器参数反传、有效训练收益、部署控制计算费、未知真实任务的 belief 校准和开放域多模态质量。文中的浮点见证不是有向舍入的形式化数值证书，也没有把有限图枚举的最优性扩大为通用大模型最优训练保证。

