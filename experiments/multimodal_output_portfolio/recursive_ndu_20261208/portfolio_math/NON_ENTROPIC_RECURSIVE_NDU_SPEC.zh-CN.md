# 超出固定指数风险：一个可执行、可证明的有限递归 NDU 子模型

## 1. 本次实际完成了什么

本规范给出一个**正值效用域上的非指数递归控制 profile**，并附有只用 `Fraction` 的可执行参考 `finite_recursive_ndu.py`。它逐一枚举 80 个完整 Markov 动作表、20 棵根观察历史树，核对 Bellman 最优值；另对明确声明的一次根策略抽签类验证 400 条约束对偶不等式。参考调用神经网络、媒体编码器和 optimizer 的次数均为 0。

结果 `FINITE_RECURSIVE_NDU_RESULT.json` 的 SHA256 为 `0d7299f92b90d6a0f896bb1a34824ea7e03b99acb37142be9647bf2bf384e4f5`；原始源码 SHA256 为 `681141ac378d14a82151e3394b87460f4517d53c46ae3709eb5b4bf1f703a0aa`；本发布格式版 v2 源码 SHA256 为 `894900216be9d86b20d4b6ba0b010d1d767ee77342710766530fb66748440634`。两版 AST 相同；原候审镜像完整保存在 `provenance/original_v1/`，格式化与独立复核记录见 `formatting/`。这是一项独立数学参考，没有更改已冻结的 temporal、原 sampled-NDU 或 media-CV 神经实验。

闭合的具体缺口是：递归组合控制不必局限于常数 entropic CE；存在一个与主线零噪声递推有清楚接口、对风险与时间聚合分别声明、能够精确求解和独立检查的非 entropic profile。未闭合的是任意 NDU 的存在唯一性、真实模型联合核校准、神经参数全局优化、此 profile 的实证收益和一般部分可观测连续混合系统。

## 2. 与固定主线原文的对应关系

源码基准是 commit `494689d10dde0883f9140b9ed6c42f1c97833fac`。

| 原文 | 已核原字节 | 本规范使用的事实 |
|---|---|---|
| [`codex-rs/hepta-ndu/src/recursive.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-ndu/src/recursive.rs) | SHA256 `8f5b71cbbc217d4b07a0d4797944eedf5d3c3bd3884cd6fbcb304a48318102fb` | 有限时域、scalar、zero-noise；`U[k]=project(instant[k]+discount[k]*U[k+1])`；discount 在 `[0,1]`；Q32 乘法 nearest/ties-to-even；投影可观察 |
| [`docs/learning/NDU_FBSDE_SPEC.md`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/docs/learning/NDU_FBSDE_SPEC.md) | SHA256 `199c18d5cbee45434128b0511e4f5a1de103a85e39d1ada44849f920621d9c17`，Git blob `d7ecc62df03eb1cf9456787b5cc7d916c414b258` | 独立 `J` 与 `Y_T`；一般控制写成 `U_k=R_J(S_k,u_k,Law(U_next|F_k))`；表示定理、Z 回归、迭代收敛和实证能力均须另外验证 |

原 Rust 函数对已给定的一条确定性路径回推，既没有估计条件收益分布，也没有选择控制。它验证的 digest 也不能替代上游 observer、合法动作与真实执行的认证。

这里延用其确定性聚合形状，补上明确的条件风险聚合。零噪声时新公式在**实数数学层面**退化为同一 `instant+discount×continuation`。本参考使用有理数，未运行 Rust；没有宣称通用 Q32 逐字节数值一致。以后接入原函数时，仍须另报 Q32 舍入误差、projection 计数、profile/单位转换与完整 goldens。

理论出处只承担它实际证明的范围。Duffie–Epstein 将时间聚合与未来效用的 certainty equivalent 分开，并在适当条件下研究递归效用的存在、时间一致性和控制。其归一化生成元的一个充分条件是 utility 方向 Lipschitz 加可积增长；该条件不能由本项目的网络名称或 clamp 自动推出。以下有限证明、具体有理数例子及 Hepta 接口是本次自己的构造与推导。[原论文：Duffie–Epstein, *Stochastic Differential Utility*, Econometrica 60(2), 1992, 353–394，Theorem 1、Sections 2、5、6](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。

## 3. 明确选择的递归 profile

对严格正的有限条件效用分布定义

\[
H(p,v)=\left(\sum_j\frac{p_j}{v_j}\right)^{-1},\qquad
p_j\ge0,\quad\sum_jp_j=1,\quad v_j>0\ (p_j>0).
\]

它是 increasing concave 静态效用 `h(v)=-1/v` 的 certainty equivalent，即 `h^{-1}(E h(V))`。定义每个事件的递归算子

\[
\boxed{\mathcal R_{s,a}(v)=\Pi_{[L,M]}
       \{i(s,a)+\beta(s,a)H(K_{s,a},v)\}.}
\]

`i`、`β`、投影、正值 operating domain、终局映射 `G_J` 和事件边界均在训练或观察新 TEST 前固定。`β∈[0,1]` 是注册的 continuation 系数；只有另有 duration 规范时才可写成某个 `gamma**dt`。不得把所有 recursive utility 的时间聚合都改写成一个通用折扣。

本子模型不接受 continuation 等于 0 或穿过 0。现有服务 return 的范围含负数，不能直接放入倒数。把旧 return 全部加一个常数后改用这个 profile，通常会改变偏好和最优策略，必须作为新的目标声明，不能称为旧 entropic 目标的等价实现。正值终局映射必须由固定外部目标和独立 observer 定义；不能让模型通过增大自己的 utility 标签完成“优化”。

完整状态至少需要请求目标 J、实际输入/encoder 初值、可读内部 core/memory、当前 preference 状态 P、已交付 prefix、剩余硬资源、剩余真实时间、模型版本及本 profile 需要的历史量。P 可以在已声明且有界的动态下变化；J、observer 和硬成功标准不属于可修改的 P。使用压缩状态前须证明其充分性。有限验证阶段直接保留全部实际可见历史是一种有代价但明确的选择。

联合核的一条 outcome 同时携带 observation、successor、duration、真实费用、是否交付以及终局观察。硬约束按全部正概率支持逐路径检查。STOP 只有在能够完成所需交付、支付其费用且满足剩余时间时才合法。

上式的 `i,β` 是在当前决策时已知的 profile 字段。若要把随机实际成本计入 utility，必须另外声明一个正值域内、单调且使用**同一次联合 outcome**的算子，例如把 `v_j-κc_j` 放入 H 的输入，并证明它始终正值。不能以 `E c` 替换随机成本后仍声称同一风险目标。新事件边界、随机成本的处理位置及 utility 单位会影响递归偏好，不能临时重排。

本次有理数例子把 cost 全部计入硬资源约束，另外使用注册的 action-dependent continuation 系数；没有额外的 monetary utility penalty。它没有冒充真实神经实验的 service-return 或 full-physical-return profile。

本特例可以更具体地实现。设 `Y=-1/U<0`，在没有触发 projection 的位置，令 `z=E[Y_next|F]`，则精确离散变换是

\[
Y_k=\frac{z}{\beta-i z}.
\]

因此固定 i、β 的这个 profile 只需要一个正确校准的**条件 transformed-continuation 均值**，不要求保存任意完整分布；它并不等于 `world_model.mean_outcome`，也不是一次终局均值。若 i、β、费用或 positivity domain 随未观测 outcome 变化，必须重做该压缩推导。`z/(β−iz)` 的非线性仍然存在，不能把它改成主线的线性零噪声递推而不修改目标。

## 4. 有限可解性和时间一致性

设事件树有限、合法动作有限、所有终局效用与每层递归值都处于严格正的已知有界区间，所有条件概率归一化，状态/历史对控制器真实可见。每条合法路径在有限步内交付或进入明确不可行状态。

终局定义为独立 `G_J(Y)`。对剩余 h 层，

\[
V_h(s)=\max_{a\in\mathcal A_J(s)}
\mathcal R_{s,a}\bigl(V_{h-1}(s'_j)\bigr).
\]

单调性由

\[
\frac{\partial H}{\partial v_j}=H^2\frac{p_j}{v_j^2}\ge0
\]

给出；非负 β 与单调 projection 保持它。任意合法策略的每条后继值不超过对应 `V_{h-1}`，故其当前值不超过右侧；选择达到每个有限最大值的后续动作又能实际构造一棵合法策略。归纳即得 Bellman 值等于完整有限策略枚举最优值。无需无限时域 contraction，也无需假定 oracle 神经 critic 已经准确。

若两条可行策略有相同的已发生前缀，且在某个真实观察边界后，替换策略在每个条件分支的 continuation utility 都不低，则单调递归使此前的 utility 也不低。这是本 profile 的时间一致性。下游的偏好状态、预算和可行集合都必须是已声明状态的一部分；不能在重算时更换 risk 参数、目标映射或允许的动作。

时间一致性不等于“utility 仅依赖终局分布”，也不等于“提前知道随机数没有价值”。下面的信息时序反例恰好同时满足本递归定义和时间一致性。

若允许随机行动，先声明控制 coin 在哪一个信息边界被解析、如何评价其条件 continuation 值。对于本参考可增加一个没有时间/费用的 root coin，并用 H 评价被选中策略的条件 utility。没有软约束时 H 总在支持值的最小与最大之间，因此此类随机化不能超过最佳支持策略。约束存在时可以有用，但它并非一般递归偏好下所有随机化时序的等价代表。

负 continuation 权重破坏归纳：若子问题在值 1、2 中局部选 2，而父聚合是 `-u`，父值变成 -2，实际上全局更愿意选子值 1 得 -1。程序明确拒绝负 discount；这个反例说明“递归”和“learned f”本身不足以保证 Bellman 原理。

## 5. 实际 Fraction 实例与精确证书

三个可见状态是 `unknown/type0/type1`；unknown 中隐藏目标类型各半。两个已知状态只在真正支付 QUERY 后可用。每个终止动作都交付文字与图片组成的完整 bundle，名称 TEXT/IMAGE 表示额外资源的侧重，不是随机只输出一种模态。

每次动作成本为 1 credit、duration 为 1。初始硬预算 2、时限 2。STOP 的 utility 为 1。其余终止动作的聚合为 `1/2+(1/2)H(G)`。BALANCED 的终局 G 恒为 2。偏重正确模态时 G=9 的概率 3/4，否则 G=1；偏重错误模态时高值概率 1/4。在 unknown 中直接侧重任一模态，高值概率都是 1/2。QUERY 按各半概率观察真实类型，其聚合为 `(7/8)H(U_child)`。

| 决策 | unknown 的精确 utility | 成本/时限性质 |
|---|---:|---|
| STOP | 1 | 已交付并付费 |
| 直接偏重文字或图片后交付 | 7/5 | 一次付费交付 |
| BALANCED 后交付 | 3/2 | 一次付费交付 |
| QUERY 后依实际类型偏重正确模态并交付 | 7/4 | QUERY 与交付分别付费，总成本 2 |

已知类型下正确侧重的 `H(9,1;3/4,1/4)=3`，故子值为 2，QUERY 根值为 7/4。所有 80 个全域动作表均被评价，最佳值与逐状态 Bellman 结果完全一致；只有 1 credit 时 QUERY 被硬可行性拒绝，最优值回到 3/2。20 棵根观察树与 80 个全域动作表是不同计数，后者含不可达节点上的选择。

### 明确限制的软约束例子

令短缺为实际终局 `1{G<2}`，按普通概率要求 `A≤b`。在请求开始前，一次独立 coin 选择完整确定性策略 π，并按 H 评价 `U_π`。该特定类的根值为

\[
U(w)=\left(\sum_\pi\frac{w_\pi}{U_\pi}\right)^{-1}.
\]

因此在已计算好每棵递归策略树的 U 后，可最小化 `Σw/U`，约束 `ΣwA≤b, Σw=1`。这仍是一个 LP，但其系数是**递归树效用的倒数**，不是某个完整终局 payoff 的指数矩。这是本 profile 和根 coin 约定下的特殊可解性，不能推广到任意 recursive aggregator 或任意 coin 时序。

BALANCED 有 `(A,U)=(0,3/2)`；最优 QUERY 树有 `(1/4,7/4)`。对 `0≤b≤1/4`，

\[
\min\sum w/U=\frac23-\frac8{21}b,\qquad
U^*(b)=\left(\frac23-\frac8{21}b\right)^{-1}.
\]

在 b=1/8 时两者各半，得到 `U=21/13`，不是线性平均 `13/8`。5 个 cap 的 80×5=400 条逐策略对偶不等式均由 Fraction 核验，gap=0；相应 dual 单位是 `inverse utility`，不是 entropic-moment 单位。

coin 后的分支短缺预算可以大于 coin 前 cap，仍须使用此前证明的 `F^-→F^+` 两阶段普通概率预算账。此结果没有求解所有后续随机化位置，也没有证明它们均等价于一次根抽签。递归偏好会区分信息解析时序，故不能无证明套用传统的完整终局 law 凸包论证。

## 6. 不能从 entropic 特例照搬的结论

**相同终局分布不保证相同递归值。** 终局 G 为 1、9 各半，中间期同样具有 `i=1/2, β=1/2`。若到中间期已观察到 G，两个条件 continuation 值为 1、5，根 H 值为 `5/3`。若中间期仍未观察到 G，各分支 continuation 都为 `1/2+(1/2)H(1,9)=7/5`，根值为 `7/5`。完整终局 G 分布和中间瞬时 utility 没有变化，只有信息解析时刻不同。一次 terminal exponential-moment 不能同时代表这两个值。

**均值不足。** G=1、9 各半和 G恒为5，均值都是5，H却分别为9/5和5。保存 `world_model.mean_outcome` 无法识别本风险项。

**混合的 utility 不线性。** 对确定条件值1、4各半，根 H 为8/5，算术平均为5/2。前述特殊 LP 依赖倒数变换和已经完整求出的树值，不提供一般的线性动态 `(A,Z)` 前沿递推。

**平移不等价。** `H(2,5)=20/7`，而 `H(1,4)+1=13/5`。因此不能把现有有负值 return 平移到正值后，悄悄声称只是数值处理。

**风险敏感度不是概率 tilt。** 在 p=(1/2,1/2)、v=(1,4) 时，两个 continuation 导数为32/25、2/25，和为34/25。不能直接搬用固定 entropic CE 的归一化 tilted-gradient 或其 covariance Hessian 公式。

**π/q 指数压缩也不是一般结论。** 先前 `(π,q,m)` 推导依赖固定指数对累计加性收益的因式分解。这里的未来值通过 `i+βH` 多次非线性进入上游，不能把同一对指数 beliefs 当通用充分统计量。反过来，也不能宣称所有递归 POMDP 必须保存更多 beliefs：在特定可观察即时 utility、已知 Markov 条件核下，普通 posterior 与 profile/budget 等状态可能已足够。充分性必须针对实际模型证明；有限完整观察历史是本参考的安全边界。

**凹性不能错用变量。** H 对正 continuation 向量 v 凹；对分布权重 p，则是正线性函数的倒数，通常凸。神经参数、行动概率、可变状态与 projection 又会增加非线性。因此不能从 H 对 v 的凹性推出网络训练或 portfolio-control 参数的全局凹性；激活的下界 clamp 也不自动保留凹性。

前一个凹性可直接核验：令 `a_j=p_j/v_j²`，Hessian 为

\[
\nabla^2H=2H^3aa^\top-2H^2\operatorname{diag}(p_j/v_j^3).
\]

对任意方向 d，Cauchy–Schwarz 给出 `(Σp_jd_j/v_j²)²≤(Σp_j/v_j)(Σp_jd_j²/v_j³)`，所以该二次型非正。这个证明确认的是固定 p 下的 continuation 坐标，不能据此把 actuator/network 权重当成同一个凸子问题。

## 7. 有限数据、近似值与策略改进的界

在统一正值区间 `ε≤v≤M` 上，令 `D=1/ε−1/M`。由倒数差直接得

\[
|H_p(v)-H_p(w)|\le(M/\varepsilon)^2\|v-w\|_\infty,
\]

\[
|H_p(v)-H_q(v)|\le M^2D\,\mathrm{TV}(p,q).
\]

第二式用 `TV=1/2 Σ|p−q|`；p、q 都必须是完整归一概率。加上已知 i、β 后，continuation 误差系数可取 `L=β_max(M/ε)^2`，模型核误差项可取 `β_max M²D TV`；projection 是非扩张的。若 i、β、终局 observer 也有误差，分别增加 `|Δi|`、`M|Δβ|` 和终局误差。遗漏的动作/支持、不可见结果泄漏和违反硬预算不能由一个小 residual 弥补。

有限时域定义每层总单步误差 `d_t`，包括真实核与估计核差、数值误差和 Bellman residual，而不是把 fitted residual 当全部误差。令终局误差 `E_H=e_H`，则

\[
E_t=d_t+L_tE_{t+1}
\]

给出 root-value 误差上界。若选择动作在估计 Bellman 表中有额外 search gap `s_t`，其策略残差可界为 `d_t+s_t`；分别计算最优值与执行策略的两个误差递推，相加即可给出 regret 上界。这里的常数可能很宽；宽界就是信息不足，不能事后缩小。

无限时域不能仅凭 `β<1` 宣称 contraction；这个 sup-norm 证明要求例如 `β_max(M/ε)^2<1` 并且同一区间为 invariant。有限时域存在性不需要此强条件。

### 条件 Monte Carlo 不能冒充无偏 H

对固定条件状态/动作，若独立粒子 `V_i∈[ε,M]`，令 `a=E(1/V)`。先估计线性量 a，再用它的 confidence interval 做 reciprocal 变换：对候选总数 A 和固定样本数 K，可用

\[
d=D\sqrt{\log(2A/\alpha)/(2K)},\qquad
[a_-,a_+]=[\bar a-d,\bar a+d]\cap[1/M,1/\varepsilon],
\]

得到 `H∈[1/a_+,1/a_-]` 的同时界。前提包括真实条件 iid、预先固定候选/样本/费用口径；相关source簇、adaptive stopping、模型外推或同TEST调阈值不能套此式。未来 critic 的误差仍须另传入上述递推。

直接训练 target `1/mean(1/V_i)` 有有限 K 偏差。Jensen 给出其期望一般高于真实 H。G=1、9 各半时，真实 H=9/5，K=1 的平均 plug-in 值为5，K=2为17/5，程序逐项精确计算。这不是网络能力提高，也不是现有 raw-media moment 控制变量自动解决的问题。

部署可沿用“查询前比较完整候选 policy 与强 baseline”的决策原则，但区间必须绑定新的 objective、harmonic profile、正值 domain、预算和全部费用。应比较完整策略下界与 baseline 上界，包含规划费用后再决定是否付费 QUERY；不能复用绑定 entropic eta 的旧 interval 对象来给新目标背书。

## 8. 真正的参数梯度与训练接口

在固定有限 branch 标签、可微 `p_j(θ)>0`、可微 `v_j(θ)>0` 下，

\[
\nabla H=H^2\sum_jp_j\left[
\frac{\nabla v_j}{v_j^2}
-\frac{\nabla\log p_j}{v_j}
\right].
\]

完整一阶梯度还包括 `∇i+H∇β+β∇H`，再穿过实际投影/已声明的边界处理。这个公式同时包含 continuation 路径和离散概率 law 的 score 路径。共享 generator 参数进入 actor 概率的路径必须保留；不能用 detach 方便地消除。连续变量若采用 reparameterization，则须据其实际参数化重新分配 path/score 项，避免把同一个概率变化算两次。

当前原子 kernel、hit/reset、codec 的合法一阶 estimator 可以成为叶子执行器，但整棵递归目标的 adjoint/score 权重必须重新推导。`Z` 是状态噪声敏感度，仍不是 `dU/dθ`。现有 entropic-moment、text RB、media-CV loss 不能仅换一个 value 标签后直接宣称实现了这里的 NDU 梯度。

一个可执行的神经推进顺序是：先在已知有限核上完成 value/policy/约束 parity；再固定输入/observer/profile，以独立条件粒子学习 conditional reciprocal moment 或完整分布；给 value 网络施加受审的正值域约束，记录跨域失败；对 critic 使用冻结版本或cross-fit；对 full joint actor/generator 图做一阶 oracle 对照及预算完整的独立评估。正值输出头不是校准证明，训练 loss 下降也不是策略 utility 上升证明。

### 与仓内条件矩 Z 合同的有限接口

若一次真正的条件核恰有 K 个完整、可观察的正概率 outcome，可用前 K−1 个 centered one-hot 作为 martingale increment：`m_j=1{o=j}−p_j`。其 covariance 是 `Σ=diag(p_1,...,p_(K−1))−p p^T`，在全部 K 个概率正时正定。对任意下一步 scalar utility `u_j`，精确表示系数为 `Z_j=u_j−u_K`，从而 `u−E u=Z m`，也满足原 spec 的 `ZΣ=B`。

不能使用完整 K 维 centered one-hot 后忽略其必然 singular covariance。预测 U 的 Z 与预测 `Y=-1/U` 的 Z 也要分别绑定；有限跳变下二者不是简单乘一个导数，连续 Itô 变换的 `Z_Y=Z/U²` 不能冒充离散跳变的精确坐标转换。

这个构造说明有限核能够提供真实可检查的 martingale 表示和满秩回归。它不意味着几条采样粒子就代表真实高维媒体 law，也不意味着 K−1 超出原 pilot 维度上限后仍受原证书支持。神经条件核的未表示噪声、支持缺失、observer 不可见分支及 orthogonal martingale 仍须按仓内 spec 单独处理。

## 9. 一个严格限定的连续非 entropic 对应

此节是独立数学条件，不是对当前离散 first-passage/reset kernel 的扩散收敛证明。

在满足 usual conditions（完备、右连续）且具有所需 Brownian martingale 表示的过滤下，给定一条已存在的非预见可行控制策略。令瞬时 utility rate `ℓ_t` 与 discount rate `δ_t` progressively measurable，终局 `G_J` 为 `F_T`-measurable。取 `i=ℓ dt`、`β=1−δ dt+o(dt)`，并设正值的连续 utility 足够可积且可用 Itô 展开。由 `h(u)=-1/u` 有 `h''/h'=-2/u`，故形式一阶递归给出

\[
dU_t=-\left[\ell_t-\delta_tU_t-
          \frac{\|Z_t\|^2}{U_t}\right]dt+Z_t\,dW_t,
\qquad U_T=G_J>0.
\]

因此 BSDE generator 是 `f=ℓ−δU−||Z||²/U`。它的风险项依赖 utility 水平，不能等同固定 eta 的 entropic quadratic generator。光滑 Markov 与可实现反馈假设下，相应候选 HJB 为

\[
V_t+\sup_a\left[\mathcal L^a V+\ell^a-\delta^aV
-\frac{\|\Sigma_a^T\nabla V\|^2}{V}\right]=0.
\]

### 给定控制策略的一组可核充分条件

若 `0<g_min≤G≤g_max`、`0≤ℓ≤L`、`0≤δ≤D`、T有限，且 Brownian filtration 满足需要的表示条件，令 `Y=-1/U`、`Z_Y=Z/U²`。Itô 公式精确消去 quadratic-Z 项：

\[
dY_t=-[\ell_tY_t^2+\delta_tY_t]dt+Z_{Y,t}dW_t,
\qquad Y_T=-1/G.
\]

在有界负区间上，这个生成元对 Y Lipschitz。先把 Y 截到包含下述 barrier 的固定紧区间来得到全局 Lipschitz extension，再应用标准有限时域 Lipschitz-BSDE 存在唯一性与比较。确定性上下 barrier 给出

\[
g_{min}e^{-D(T-t)}\le U_t\le g_{max}+L(T-t).
\]

下 barrier 的归一化生成元为 `D·Y`，实际生成元不小于它；上 barrier 为 `L·Y²`，实际生成元不大于它。比较使解留在扩展前的 operating interval，故扩展没有改变解。U 有界且离0有正距离，逆变换与 Z 的平方可积性合法。这是一组具体、可检查的给定策略充分条件，不是仅写“bounded network”代替证明。

唯一性在这个已声明的 bounded-positive admissible class 中成立；其中 transformed process 满足相应平方可积条件。这里没有排除所有未受界约束、可能贴近0或不具备合法逆变换可积性的形式解。

若实际即时 utility 可为负，应重新证明正值 barrier；若 preference 动态与 backward value 全耦合、过滤有不可表示噪声，或有真实 jump/reset，上述结论不能直接套用。把固定 curvature 换成随 P 变化的 curvature 还会在变量变换中产生 P 的导数和协变差项，不能直接把 `2/U` 换成一个网络输出就声称相同证明仍成立。控制的存在/可实现反馈、HJB比较和离散算法收敛也各有额外条件。

## 10. 后续验收边界

本次 reference 已建立：一个真正非 entropic 的有限递归 objective、合法可观察动态控制、hard-budget/真实STOP执行约束、精确全策略对照、限定根coin类的软约束证书、信息时序/均值/混合/有限粒子偏差反例，以及一个严格正值 Brownian 给定策略 profile 的可核 well-posedness 路径。

要将它用于 Hepta 全模态模型，还需决定正值 utility 的固定外部语义，支持独立终局观察与完整成本口径；证明压缩状态与联合核的适用范围；在真实 kernel/codec 上核完整递归梯度；以新冻结 protocol 做资源匹配、强baseline与独立时间窗口验证。已有实验仍按其原 entropic-moment-plus-anchor 目标解释，不能借这个新有限证明把它们改名为一般 NDU 训练已经成功。
