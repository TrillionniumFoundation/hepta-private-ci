# 真实首达时刻重置：Hepta 连续时钟的可解算子与接入条件

## 1. 本次增量及已有成果

本稿在 `dd44d7bd6eb811ca3c69efed3040c65b7625bdae` 已有有限历史控制、递归效用及条件输出分布求解之后，处理一个仍然独立的问题：怎样给连续时间的输出组合控制提供满足半群律的真实神经元转移。先前 `88fb37945a3a0771c182a34bf475314651e59fb6` 的 `research/ndu_output_control_20261208/clock_bridge/SAMPLED_NDU_CLOCK_INTERFACE.md` 已证明 native interval-end reset 不具备任意时长半群律，且 `previous_event` 的区间布尔状态在正时长趋于零时不连续。

这里完成三个具体结果：常系数首达重置过程的显式转移核与一次抽样法；当前 interval-end 核与该事件核之间精确的总变差距离；一般状态依赖过程的 renewal 接口和不改旧离散核的时钟增广。新公式的作用域是明确的标量 primitive。它不会自动重定义已有神经实验，现有 learned drift、adaptation、content 与 decoder 仍需另接入。

理论背景可参照 Liu、Wang、Zhang、Zhou，*SIAM Journal on Mathematical Analysis* 54(1), 1270–1312, 2022，关于 integrate-and-fire 的事件计数展开与密度方程的严密联系：[正式论文](https://epubs.siam.org/doi/10.1137/20M1338368)。下面的常系数公式、与 Hepta interval-end 核的距离以及接口推导均在本文给出，不将该论文的结论移作完整 Hepta 网络的证明。

## 2. 精确定义：固定幅度、常系数、即时重置

固定阈值 b、重置点 r<b、初始电压 x<b、常数漂移 μ、常数 σ>0，记 d=b−r>0。每次电压第一次到达 b，立即从 b 跳到 r，余下时间继续服从相同的漂移与扩散。无 refractory 持有、无阈值移动、无事件后系数切换。

令未重置过程与其 running maximum 为

\[
Y_t=x+\mu t+\sigma B_t,\qquad M_t=\sup_{0\le s\le t}Y_s.
\]

定义

\[
N_t=\begin{cases}0,&M_t<b,\\
1+\left\lfloor(M_t-b)/d\right\rfloor,&M_t\ge b,
\end{cases}\qquad V_t=Y_t-dN_t.
\tag{1}
\]

第 n 次重置恰发生在 Y 首次到达 b+(n−1)d 的时刻。两次相邻首达之间 N 固定，故 V 具有所需 μ、σ；首达时 V 从 b 减去 d，恰好变为 r。Brownian 连续路径在紧时间区间上的最大值有限，因此 N_t<∞ 几乎必然，过程无爆炸。这给出了路径构造与唯一性，而非仅匹配一个末端分布。

从任意当前电压重新启动，未来 Brownian 增量独立于过去；未来重置次数只由这个电压和未来路径决定。故 V 是强 Markov 过程，其核 P_t 满足

\[
P_0=I,\qquad P_{s+t}=P_sP_t.
\tag{2}
\]

如需累计事件数，则增广 (V,N)；新事件数作为增量相加。对每个内点 x<b 和有界连续 f，有 P_tf(x)→f(x)。边界处发生确定的重置，生成元的边界条件须相容；不能把普通闭半直线上的任意连续函数都直接放进同一个强生成元定义域。

## 3. 一次 endpoint 与 bridge maximum 抽样

给定 h>0，独立抽 Z∼Normal(μh,σ²h)、E∼Exp(1)。Brownian bridge 的条件最大值分布满足，对 m≥max(0,z)，

\[
\Pr(\max_{u\le h}(\mu u+\sigma B_u)\le m\mid Z=z)
=1-\exp\{-2m(m-z)/(\sigma^2h)\}.
\]

反解得到

\[
A=\frac{Z+\sqrt{Z^2+2\sigma^2hE}}2,\qquad
N=\max\{0,1+\lfloor(A-(b-x))/d\rfloor\},\qquad
V=x+Z-dN.
\tag{3}
\]

条件 bridge 与漂移无关；漂移已进入 endpoint Z。由上一节的路径构造，式 (3) 给出精确的联合末态律 (V_h,N_h)，不需要按事件数循环。浮点程序是该精确变换的数值实现，PRNG、floor 临界点与算术误差仍需要通常的数值检查。

**适用条件。** 固定 b、固定 r、固定重置幅度 d，以及整段内不随电压、次数、时间或其他状态改变的 μ、σ是必要结构。事件发生后更改 adaptation、从而更改漂移时，单个未重置 Brownian 路径不能再表示未来全部演化。相关神经元相互改变系数、移动阈值、随机 reset 幅度也不满足式 (1)。这些情形必须使用第 7 节的事件核。

式 (3) 返回末态和次数，不返回每次首达的时刻。若需要更新衰减事件 trace 或 refractory age，只有次数还不够。它也不是通用 pathwise 参数梯度：对 floor 直接自动微分会丢失跨计数边界的概率变化。可从下面的联合密度导出 score 或固定计数后的输运项，或用合格的首达时间／条件桥导数。

## 4. 联合密度、事件尾概率与可计算截断

令 s=σ√h，φ_s 为均值零、标准差 s 的 Gaussian 密度。对 distance a>0，reflection 给出被上界 a 杀死的位移密度

\[
k_a(h,z)=\mathbf1_{z<a}\{
\phi_s(z-\mu h)-e^{2\mu a/\sigma^2}\phi_s(z-2a-\mu h)\}.
\tag{4}
\]

第 n 次首达距离为 a_n=b−x+(n−1)d。对 n=0，p_0(h,x,v)=k_{a_1}(h,v−x)。对 n≥1，令 z=v−x+nd，有

\[
p_n(h,x,v)=k_{a_{n+1}}(h,z)-k_{a_n}(h,z),\qquad v<b.
\tag{5}
\]

两个 k 在同一个 endpoint z 上取差，等价于 running maximum 落在 [a_n,a_{n+1})。因此 p_n 是非负的真实联合密度。实现分 v<r 与 r≤v<b 两段，并用 log-difference 避免抵消。

首达概率为

\[
F_h(a)=\Phi((\mu h-a)/s)+e^{2\mu a/\sigma^2}
\Phi((-\mu h-a)/s),\qquad
\Pr(N_h\ge n)=F_h(a_n).
\tag{6}
\]

所以 ∫p_0=1−F_h(a_1)，∫p_n=F_h(a_n)−F_h(a_{n+1})。只保留 n=0,…,J 的总遗漏质量**恰好**为 F_h(a_{J+1})。对有界 payoff 的积分可按其范围直接控制这部分误差。

另外 E[N_h]=∑_{n≥1}F_h(a_n)，故 E[V_h]=x+μh−dE[N_h]。若 a_{J+1}>μ_+h，μ_+=max(μ,0)，指数超鞅给出

\[
\sum_{n>J}F_h(a_n)\le
\frac{\exp[-(a_{J+1}-\mu_+h)^2/(2\sigma^2h)]}
{1-\exp[-(2(a_{J+1}-\mu_+h)d+d^2)/(2\sigma^2h)]}.
\tag{7}
\]

证明：以 μ_+ 上界漂移，Doob 指数界逐项给出分子形式；相邻上界的比率随 n 递减，首项与首比率的几何级数界即可求和。h=0 单独返回零次事件及原状态。

## 5. 与当前 interval-end reset 的精确距离

当前 scalar interval-end 核保留没有首达的 endpoint，一旦区间内首达就等到区间末返回 r。因此

\[
K_h^{end}(x,dv)=p_0(h,x,v)dv+F_h(b-x)\delta_r(dv).
\]

事件核为 P_h(x,dv)=p_0(h,x,v)dv+∑_{n≥1}p_n(h,x,v)dv。两者共享相同的 killed-survivor 子概率，其余两部分质量同为 F_h(b−x)：一者为单点原子，一者对 Lebesgue 测度绝对连续。因此按 TV(P,Q)=sup_A|P(A)−Q(A)| 的约定，

\[
\boxed{\operatorname{TV}(K_h^{end}(x,\cdot),P_h(x,\cdot))=F_h(b-x).}
\tag{8}
\]

这是全电压分布上的精确恒等式。对于任意界于 [m,M] 的 continuation W，算子差满足

\[
|K_h^{end}W-P_hW|\le(M-m)F_h(b-x).
\tag{9}
\]

没有边界裕量时，sup_{x<b}F_h(b−x)=1 对每个 h>0 都成立。因此不能只凭 h 很小取得整个状态域的统一 TV 小误差。若承诺 b−x≥a_0>0，则可用 F_h(a_0) 作为统一界；事件后从 r 启动，a_0 可以取 d，但控制过程其他时刻未必有该裕量。

固定仓内真实参数 x=r=0、b=.9946691033408503、μ=1.219724278906761、σ=.7115645187340334、h=.5，复算得到：

| 量 | 数值 |
| --- | ---: |
| 精确 TV 公式的浮点值 | 0.3082800857846035 |
| P(N≥2) | 0.004796425105791908 |
| P(N≥3) | 0.0000019897561952042366 |
| interval-end 平均电压 | 0.25060650717531635 |
| event-time 平均电压 | 0.29845262792131577 |

在同一固定有界终值 G(v,n)=2+.2tanh(v)+.15·1{n>0} 和 Q=.1+.9/E[1/G] 下，两核 Q 分别为 1.9794925458568542、1.986635951449787。这只是指定 scalar 终值的算子比较，未评价自然媒体质量、训练收益或完整模型吞吐。

## 6. 从真正半群到 harmonic NDU

若正终值 g 有界且离零有正距离，没有 running flow、discount 或中途控制，定义

\[
\mathcal H_hg=(P_h(1/g))^{-1}.
\]

由式 (2)，直接计算可得 H_s(H_tg)=H_{s+t}g。这是 pure harmonic 的时间分割一致性。给每个任意人为步添加固定即时效用 i 或固定折扣 β，会改变偏好；状态半群本身无法修复这种分割依赖。

保留既有连续 harmonic profile 的即时效用率 ℓ≥0、折现率 δ≥0时，逆值 W=1/U 在内点满足

\[
W_t+\mu W_v+\tfrac12\sigma^2W_{vv}+\delta W-\ell W^2=0.
\tag{10}
\]

无额外 reset 费用／时长／效用事件时，边界为 W(t,b)=W(t,r)。该边界使价值在可预测的首达重置时刻相容；不可给这类边界事件人为添加独立 Poisson 强度。若 reset 另有确定资源消耗 c，则用 W(t,b,B)=W(t,r,B−c) 并实施真实的预算边界；有独立即时效用和 continuation 系数时，用该 profile 的确定性／随机边界算子。

固定政策下，P_h 使式 (10) 有对应的 mild formulation；正值区间上的 Lipschitz extension、comparison 和已有 harmonic barriers 可按原证明使用。存在控制时，取同一真实边界与合法政策类上的 Hamiltonian，不能用重新命名的旧 K_h 代替 P_h。

如果每次事件收取正费用 c，任何有限预算都无法保证无截断的固定正时长扩散从不超支：对任意有限 n，P(N_h>n)>0。实际接口必须规定达到预算前的停止时刻、备用模式或预定义失败；不能在超支样本上免费重抽。若只使用式 (3) 的常数成本 count primitive，也应据真实执行计价，不虚构逐事件的物理耗时。

## 7. 状态依赖系数的一般 renewal 接口

令 S 包含 voltage、content、adaptation、事件 trace／age、共享记忆、偏好和剩余预算。固定一个可实现的 Markov 政策后，定义停止于下一次边界事件的 killed 核 Q_t，以及联合首达核 H_s(dτ,dz)=P_s(τ∈dτ,S_{τ-}∈dz)。R(z,ds') 是包含真实 reset、资源变化和标记的边界转移。则

\[
P_tf(s)=Q_tf(s)+\int_0^t\!\int H_s(d\tau,dz)
\int R(z,ds')P_{t-\tau}f(s').
\tag{11}
\]

这是在第一次首达处分解路径并用强 Markov 性得到的 renewal 方程。固定 μ、σ、r 的情形用式 (4)–(6)显式求解；一般状态依赖情形仍然成立，只要完整状态的 stopped diffusion、边界映射和非爆炸条件实际满足。时间非齐次政策应改用两参数转移族，保留绝对时刻。

如果 reset 后 μ 或 σ 改变，应从新状态重新求下一段 H，而不是把式 (3) 的 N 次事件当成 N 次新网络更新。对 refractory 模式，把 mode、剩余持有时间和真实耗时加入 S；对固定反应延迟，也可使用等价半马尔可夫核。充分的非爆炸机制包括严格正 refractory 下界，或在每次 reset 后有统一的正阈值距离、局部漂移／扩散界及相应的短期不首达概率下界。

建议用 dE_t=−κE_tdt+αdN_t 或 age_t=t−τ_last 表示过去事件对未来的影响。它们在两事件之间有明确的连续演化；“上一任意采样区间是否命中”没有这种不依赖分段方式的含义。采用新 trace 会改变模型，应另建参数 profile 并做同目标、同预算对照。

## 8. 保留旧离散核的精确时钟增广

如果当前目标是完整保持已训练的 native Δ=.5 转移 K_Δ，可增广剩余 phase a∈[0,Δ)，只在完整 tick 边界执行一次旧核。令 n=⌊(a+t)/Δ⌋、a'=(a+t)−nΔ，

\[
\overline P_tf(x,a)=K_\Delta^n[f(\cdot,a')](x).
\tag{12}
\]

由整数 tick 计数可加和 K 的组合，Pbar_{s+t}=Pbar_sPbar_t。previous_event 在完整 tick 之间保持；因此不会在任意很小正 dt 时被重写。动作在 tick 内若需固定，pending action 必须进入状态；切换动作的规则应在实际 tick 边界执行。

这个嵌入保留旧模型的每个完整事件步与输出 law。它提供真实的连续外部时钟／半马尔可夫控制接口，允许按完整步安排计算；它没有把 K_h 对任意 h 的源码参数变成同一个扩散半群，也没有建立可任意分数化的 Merton 资产噪声暴露。

## 9. 源码、复算和下一项真正实验

`event_time_reset.py` 含式 (3) 抽样器、式 (5) 联合密度、式 (6) 计数 law、式 (7) 截断界及 deterministic verification。默认命令只做一维积分，0 随机抽样、0 neural、0 optimizer。15 组正／零／负漂移的密度质量对照最大差 2.22e−16；独立核复合的计数恒等式数值差为 1.67e−16。其意义是复算这些公式的实现，半群证明来自第 2 节。

```bash
python -B event_time_reset.py --output NEW_RESULT.json
```

浮点 quadrature 返回的误差是数值估计，结果 JSON 没有把它写成严格向外区间。公式 (7)–(9) 是解析界；打印出的十进制值若用于严格门槛，需要额外区间算术。

### 有限精度资格的边界

式 (3) 的精确抽样结论属于理想实数算术。当前 NumPy 实现限定于 qualification 中的三组有限、非退化参数及其数量级，并未建立任意 binary64 输入的统一正确性。极小 gap、极大漂移／时长、normal square 溢出、指数样本舍入为零、平方根或末次 reset 相减的取消，都可能要求专门的区间处理或拒绝该参数域。源码的事件计数上限与电压检查只检测部分异常；它们不是完整的浮点证明。32,768 个样本的有界观测量检查即使通过，也只提供这些配置的数值资格，不能证明尾部所有浮点情形或一般神经模型的半群。

`seal-v0` 保留首次封存的源码、确定性结果和 manifest。修订 v1 仅移除了仓库 `AGENTS.md` 禁止的 `from __future__ import annotations` 并补充本段数值适用域说明；抽样公式与实验参数没有变化。v1 在任何随机 qualification 前重新产生确定性结果并封存；因此旧版本没有被事后用新抽样结果替代。

接下来真正有价值的接线，是选定第 7 节的事件 trace 与 adaptation law，或第 8 节的精确旧 tick 嵌入，然后对相同四个祖先同时报告完整状态、真实成本、输出 law 与 NDU：原 native tick、合法 clock augmentation、新 event-time candidate。只有新的完整模型通过条件矩／边界／梯度核对，才进入训练。改变核后必须重新估计 continuation 和策略；旧 law 下的最优权重及训练结果不自动转移。
