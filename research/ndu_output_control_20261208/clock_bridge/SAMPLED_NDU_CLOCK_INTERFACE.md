# Sampled Hepta 与递归 NDU：真实动作核、时钟反例及独立候选接口

## 结论及本阶段范围

本阶段已经把组合控制推导接到冻结的 `SampledJointGeneratorV3`，并在四个真实祖先参数上运行了独立接口资格实验。现有 `shared/image/audio/video/text` 是一个共享随机核心的五种路由动作；每个动作都推进同一个核心 `dt=0.5`。这是可用于有限步 Bellman 递推的动作核，但不是四个可独立分配连续时间的生成器。

独立候选 `hepta.research.shared-core-duration-scaled-tensors.v1` 保留 `dt=0.5` 的原生结果，为 `dt=0` 提供全状态恒等，并把 shared/slot 写入按时长缩放。**它仍然只作为有限事件步的候选动作核使用。全状态连续时间极限、半群一致性、真实媒体质量改善、全网络递归 NDU 梯度均未被本次资格实验证明。**

本阶段没有训练，没有使用 TEST，没有修改冻结 source、输入清单、模型参数或原 24 个 temporal runs。正在处理的 logmass temporal v2 应继续保留旧 `dt=0.5` 与 slot gain `0.25`，不能混入此时钟候选，否则研究对比会改变。

## 可复核产物与实际执行

本目录中的以下文件构成一个独立研究候选：

- `sampled_control_bridge_v1.py`：动作、完整受控状态、原生核适配及费用/STOP 接口。
- `validate_sampled_control_bridge_v1.py`：四祖先接口检查、真实标量参数上的 harmonic 梯度资格、局部 driver 一致性。
- `clock_harmonic_qualification_v1.json`：实际 ai395 执行的原始结果；SHA256 `76d368602fa37373075e2273be22c44d106f8dfaa4122c1eb30719dd487173b1`。
- `sampled_control_bridge_v1_manifest.json`：源文件、结果、输入清单、四祖先身份、argv、运行环境及声明边界。

实际执行使用 HeptaRuntime `ai395`，Python `/home/qq/.venvs/rocm10/bin/python`，CPU FP64，Torch `2.13.0+rocm10.0.0`，NumPy `2.5.2`，线程数 1。稳定 key 为 `ndu-control-bridge-88bf4ebef313-qualification-v1`，job 为 `1a255e4fb29-e37d-1c7f2`，终态 `succeeded`、退出码 0。曾因返回上下文截断而查询原 key，返回 `reused=true`；没有另起重复运行。

路径前缀为 `/home/qq/HeptaRuntimeTasks/ndu-output-control-20261208-88bf4ebef313`。可复现命令对应于：

```bash
PYTHONDONTWRITEBYTECODE=1 /home/qq/.venvs/rocm10/bin/python \
  /home/qq/HeptaRuntimeTasks/ndu-output-control-20261208-88bf4ebef313/candidates/control_bridge_v1/validate_sampled_control_bridge_v1.py \
  --source-root /home/qq/HeptaRuntimeTasks/ndu-output-control-20261208-88bf4ebef313/experiments/multimodal_output_portfolio/temporal_fitting_20261208/source \
  --inputs /home/qq/HeptaRuntimeTasks/ndu-output-control-20261208-88bf4ebef313/experiments/multimodal_output_portfolio/temporal_fitting_20261208/inputs \
  --ancestor-root /home/qq/HeptaRuntimeTasks/ndu-output-control-20261208-88bf4ebef313/candidates/control_bridge_v1/ancestors \
  --output /home/qq/HeptaRuntimeTasks/ndu-output-control-20261208-88bf4ebef313/candidates/control_bridge_v1/clock_harmonic_qualification_v1.json
```

HeptaRuntime 启动参数另有 `nice=10`、`timeout_seconds=600`。结果文件 create-only；重新独立验证必须指定新的结果路径，不能覆盖原始证据。

四份祖先权重来自清单固定的仓库 commit `7db3b8347080326ded0cba037fc770df76c94a6a`。先校验下载字节与原模型身份，再沿既有 loader 以 `weights_only=True` 导入 sampled 模型参数。它们并没有在 sampled law 或本候选时钟下训练，结果明确记录 `trained_under_sampled_law=false`。

| 祖先 | 权重文件 SHA256 | 原模型 SHA256 |
|---|---|---|
| hepta-17-32 | `61e71dc1f4923a6a8941592a769b857bbd2396d607c19e2f006fe3af4ea4076c` | `7c740314e09f9e6a95115b0abff4eeb8330587e08a08afe3cae4f36d08e342a6` |
| ordinary-17-32 | `7be4502a00063321358734340b85fafd87ca2e13df2eaba5341e362f0c2ab98f` | `1992575803eb04dc886432ea06b273ac2cdf9bb02f2c7e64a8eeac68215fd2cd` |
| hepta-29-32 | `9cb8143bce026ef0fc56cd7d5b2a1c1ab2591bf132de5aa12cf37622f885af78` | `6040e176c634c95d118570b1a9d8479efb89d71d1455d07f245eef94e05a4de9` |
| ordinary-29-32 | `338c09aab1fa35370936aac53c93868ae86f6c8d0d69e3fe23d666ff89a522ac` | `15d8d9da02d376f7dab7c747da24b8d602df5ea58243c12f915ebad1e04b15b3` |

## 一、冻结实现实际控制了什么

冻结包中的 `sampled_model_v3.py::SampledJointGeneratorV3.advance` 先构造

\[
\mathrm{signal}=T(\mathrm{context},\mathrm{shared},\operatorname{mean}(\mathrm{slots}))
 +e_{\mathrm{route}}+F(\mathrm{feedback}),
\]

然后对五种内容动作均调用同一个 `core.step(signal, state.core, 0.5)`。动作 embedding 改变漂移的条件输入；route 决定更新全部 slot 还是一个 slot。shared 总会更新，因此即使动作名为 `image`，其他三个 decoder 读到的 shared 也会改变。这不能解释成 image 独占计算时间、其他模态状态冻结。

核心层状态是 `content/voltage/adaptation/event`。每层使用给定过去状态下独立的 Gaussian 与 uniform 创新；层间因为信号依赖前层结果，不能把终端模态误差相关性直接当成瞬时协方差矩阵。

`verify` 更新公开输入重建反馈及 freshness 记录，不推进 core。`stop` 不推进 core。执行真实文件交付、观察返回、CPU/wall 费用计量属于既有 runtime，候选接口没有重复实现这些已存在功能。

### 完整 Markov 状态与可观测信息

控制状态至少包括：编码 context、shared、各 slot、各层全部 core 字段、不可变 public input 及 hash、feedback、content/verified revision、verified step、steps、core transition count、STOP 标志、剩余服务预算、剩余事件步数、内部累计时间、外部偏好状态及固定 objective/profile 身份。若评价或控制使用尚未包含的历史，必须增广状态或使用 belief state。

控制 filtration 仅包含已观察的输入、过去动作、真实交付/verify 结果及已实现状态。未来 RNG 创新、unreset hit endpoint、研究 target 不能作为政策可见信息。固定 PRNG seed 可用于审计重放，但不能一边向政策透露全部未来抽样，一边声称是标准未知创新下的最优控制。

本候选只存储一个**固定的**四维 preference snapshot；它没有实现新的随机偏好动力学，也没有证明现有 public observation 对未来价值充分。

## 二、dt=0 与 dt→0 的两个不同反例

### 仅把 core 的 dt 暴露出来，不会得到完整恒等变换

旧模型的外围转移为 shared 的 `tanh(core_output)` 替换，以及 selected slot 的 `slot + 0.25*adapter(...)`。即使核心 dt=0、core 字段不变，core 输出仍包含 `signal + layer.output(content)`，因此外围写入仍有 O(1) 改变。

四祖先、同一独立公开资格输入、初始 prefix、shared 路由的实测结果如下。数值是 tensor/原始 decoder 输出差，不是交付媒体质量分数。

| 祖先 | 仅改 dt、dt=0 全 tensor L2 | dt=0 text 最大绝对差 | 候选 dt=0 全 tensor L2 | 候选 dt=.0005 shared L2 |
|---|---:|---:|---:|---:|
| hepta-17-32 | 2.840651 | .792530 | 0 | .002194 |
| hepta-29-32 | 4.042582 | 1.019350 | 0 | .003611 |
| ordinary-17-32 | 3.279141 | .716503 | 0 | .002640 |
| ordinary-29-32 | 3.524132 | .753931 | 0 | .003019 |

候选令 `fraction=dt/0.5`，shared 线性插值到 proposed，slot gain 为 `0.25*fraction`。dt=0 直接返回同一状态对象，不调用 core，不消耗 RNG，不计费用，不增加计数器。dt=.5 完全保留 native 算法。四祖先 × 两个 prefix × 五个路由，得到 40 个 native .5 逐字节相同检查及 40 个 dt0 identity/RNG 不变检查。

### 完整 state 在正 dt→0 时仍不连续

已有 core 把 `event` 存成**上一离散区间**是否命中的 Bernoulli。dt=0 时保留旧 event；任意正 dt 都写入当前区间的新 event。取某个合法状态，上一轮 `event=1`、当前 voltage 位于 barrier 以下，则在 dt↓0 时，本轮命中概率趋于 0，故新 event 以趋于 1 的概率变为 0。因此

\[
K_0(s,\cdot)=\delta_s,\qquad
K_h(s,\{s':e'=0\})\longrightarrow1\quad(e=1),
\]

在包含 event 的通常离散/欧氏状态拓扑上，`K_h(s,·)` 不趋于 `δ_s`。这不是通过把 shared/slot 插值缩小就能修复的问题；去掉 event 也不能直接解决，因为下一步漂移含 `regeneration*previous_event`。

真实结果也出现此障碍。先运行一个 shared prefix 后，两个 Hepta 祖先在 dt=.0005 的候选 shared L2 分别约 `.00031818/.00031744`，text 最大差约 `.00052713/.00070183`，但**全 tensor L2 仍为 `2.001887/2.001757`**。普通对照分别为 `4.299169/3.335245`；普通独立 Bernoulli gate 还允许未命中的 endpoint 位于 barrier 以上，使下一极短步存在额外 reset 行为。

正 dt 仍令整数 steps/revision 增加 1，也是事件步语义，不能当作连续物理时钟。此处的 dt=0 恒等是必要接口性质，不是充分的生成器/半群证书。

## 三、native reset 核也不自动具有半群性质

冻结 kernel 的行为是：在区间中首次触发 barrier 则于**区间结束**返回 reset 值，否则保留 survivor endpoint。一次长度 h 的核与两次 h/2 的核不同：两段版本在中点 reset 后还能在剩余半段演化，单段版本的 reset 一直保留到末端。

在从真实 Hepta 参数抽出的一个标量坐标上，各 65,536 条独立样本得到：

| 约定 | 最终 voltage 均值 | reset 原子比例 |
|---|---:|---:|
| 一个 .5 区间 | .251060 | .308304 |
| 两个 .25 区间 | .262466 | .267685 |

这是对不同 interval convention 的数值展示，不能当作高精度分布距离证书。即使未运行这个展示，重置时机的定义已经足以说明不能无条件假定 `K_h=K_(h/2)K_(h/2)`。

## 四、可以直接成立的有限步 harmonic Bellman 接口

令 `a=(route, internal_dt)`。候选仅提供三个正时长 `.125/.25/.5`；dt0 是资格用恒等操作，不进入可选规划动作。将真实下一状态、物理耗时、服务/CPU/wall 费用、媒体结果及观察合在同一个条件转移核中：

\[
K_\theta(ds',dd,dc,do\mid s,a).
\]

内部 dt 不能代替物理耗时 d。真实耗时与输出质量可能相关，不能分别取两个边缘期望后拼接成并不存在的联合核。

在既有正值 harmonic profile、固定合法动作集合、有限事件 horizon 下，可以定义

\[
Q_n(s,a)=i_n(s,a)+\beta_n(s,a)
\left[\mathbb E_{K_\theta}\!\left[V_{n+1}(S')^{-1}\mid s,a\right]\right]^{-1},
\]

\[
V_n(s)=\max\{G_n(s),\max_{a\in\mathcal A_n(s)}Q_n(s,a)\}.
\]

此式须使所有被取倒数的值和所有用于下一层的输出严格正。若随机物理耗时产生随机折扣，必须先冻结递归约定，例如把 `exp(-δD)V(S')` 整体放入同一个条件 CE，不能随意把随机折扣移到 harmonic CE 外。费用如何改变正值 utility、下界与 offset 也必须事先固定，policy 不能通过改评价标尺提高自己的 NDU。

若 STOP 包含随机 codec/媒体交付，其 `G_n` 也是相应终端 law 的条件价值；不能直接把 decode 前 surrogate 当作真实文件返回值。

给定**已知的有限核**，逆向递推得到该离散模型的最优政策；这不是对未知高维实际生成器的全局最优证明。实际部署需要估计 conditional continuation value，旧的单步回报预测或固定 schedule 不能自动完成多步递归控制。

### 费用与必须停止的边界

既有服务费为 encode10、shared40、单模态25、verify30、stop5、delivery50 credits。运行小 dt 仍执行同一套 dense 网络算子，本候选三个时长的 shared 费用均是40，实测通过。预算不足、horizon 用尽或 STOP 后继续都被拒绝，STOP+delivery 的55 credits 保留。

这只是服务 credit 可行性；不是实际 CPU/wall 的路径级上界。实际 runtime 必须在 dispatch 前持久登记费用，失败也不能免费重抽。本候选只验证成功动作的不可变 budget 对象与 STOP/reserve 契约，**没有实现失败时外部账本的持久化或实际 delivery**。未来连接 runtime 时必须继续使用其权威 ledger 与异常记账规则。

数值域/transport guard 失败必须保留为失败，不能删样本、重抽到成功或静默截断。小 dt 的 no-grad forward 可有饱和概率诊断，而训练 backward 的 strict domain 可能拒绝 F 下溢；本次小 dt 输出检查只在 no-grad 下进行，不能声称这些小 dt 全部支持训练梯度。

## 五、条件 reciprocal critic、actor、generator 三种梯度

正确 continuation target 是 `Y=1/V_next(S')`。若预测 `m_ψ=exp(q_ψ)>0`，既有 proper 条件 moment loss 的同型形式

\[
\ell(q,Y)=e^q-Yq
\]

在固定条件下的最小值满足 `e^q=E[Y]`。因此 harmonic action value 是 `1/m_ψ`。拟合 `E[log(1/V)]` 后再取 exp 会得到几何聚合，改变了 profile；同一批有限样本的倒数均值再倒数一般也不是无偏 harmonic estimator。

**Critic 更新**拟合冻结的 positive continuation target，并验证条件校准及支持域。**Actor 更新**保持 generator/critic 及外部 utility 固定；若使用随机政策，必须按政策抽签发生在 CE 之前还是之后的既定信息时序定义目标，不能把 `Σπ Q_a` 与对联合 `(A,S')` 的 harmonic CE 混用。有限动作下可以直接比较 action value。

**Generator 更新**在 critic 参数冻结但 critic 对下一状态导数保留时，令 `m=E[Y]`，则

\[
\nabla_\theta Q=-\beta H^2\nabla_\theta m+\nabla_\theta i+(\nabla_\theta\beta)H,
\qquad H=m^{-1}.
\]

对 native 一步 `(H_hit,V)` 核，`∇m` 包括 conditional survivor transport 的 pathwise 项和 global-H 的 score 项。baseline 必须在整个核抽样前可测；不能用本轮未重置 Gaussian endpoint 作 baseline。若 actor 的 action law 依赖 generator 特征，完整计算图还要含 action score；codec 的离散采样、STOP 选择也各有自己的项。真实机器 wall time 不是内部 dt 的可微函数，不能把 `∂/∂dt` 冒充机器费用梯度。

### 本次真实标量核增量资格

从 hepta-17 真实转换参数抽取

`x=0, b=.9946691033408503, mu=1.219724278906761, sigma=.7115645187340334, dt=.5, reset=0`，

取冻结的严格正 critic `G=2+.2*tanh(V)+.15*H_hit ∈ (1.8,2.35)`。对 `Q=.1+.9/E[1/G]`，用131,072个 native样本的完整 score+transport 导数，与独立 killed-density+hit-atom 积分的参数有限差分对照。归一化 `H²` 来自独立确定性积分，未声称同批 plug-in 无偏。六参数均通过预定误差容差，积分步长减半差约1e−11量级。

| 参数 | 独立积分导数 | 完整梯度估计 | MC 标准误 | 只留 pathwise |
|---|---:|---:|---:|---:|
| x | .112533 | .112849 | .000488 | .052465 |
| b | −.009177 | −.009703 | .000638 | **+.050680** |
| mu | .055202 | .055330 | .000209 | .028770 |
| sigma | −.039771 | −.039249 | .000488 | −.078129 |
| dt | .106362 | .107046 | .000798 | .014588 |
| reset | .052352 | .052565 | .000217 | .052565 |

barrier 参数甚至出现错误符号，说明 discrete hit score 必须保留。这个结果资格的是**冻结标量 first-passage 核上的 harmonic 聚合增量**，不是全网络、多步策略、真实 codec 或根 NDU 的完整梯度。

## 六、连续 HJB 的正确条件及下一架构接口

若将来完整状态转移核真正满足对合适测试函数的弱生成器展开 `K_h φ=φ+hL^aφ+o(h)`，则正值 harmonic CE 的基本展开是

\[
H(K_h,V)=V-hV^2 L^a(1/V)+o(h).
\]

对无跳扩散，这等于

\[
V+h\left(L^aV-\frac{\|(\Sigma^a)^\top\nabla V\|^2}{V}\right)+o(h).
\]

于是 `i=ℓh`、`β=e^{−δh}` 对应的 driver 是 `ℓ−δV−||Z||²/V`，其中 `Z=(Σ^a)^T∇V`。含 reset jumps 时必须使用非局部 `L(1/V)` 或相应递归 jump driver，不能只把 Brownian 局部项照抄过去。

本次固定标量 interior 上的离散增量率与该公式的误差从 h=.02 的 `.0024809` 降至 h=.0025 的 `.00031155`。这只验证局部 interior，一般网络、边界、reset、event记忆和队列的连续极限均未覆盖。

### 可构造的连续 reset 网络，而不是对旧事件位做缩放

一个可进一步研究的连续 profile 应把上一离散区间的 event bit 换成：连续衰减的 synaptic/adaptation trace、reset counting process，以及每个神经元的 last-reset time/refractory 状态。事件发生时更新 trace；两事件之间按明确 ODE/SDE 演化。必须在 first-hit **时刻** reset，再演化区间剩余部分，不能只在外部采样区间末端 reset。

可先证明如下有限时域构造命题，而不立即宣称能够训练出全局最优模型：设神经元数 N 有限，控制在紧集取值；给定 admissible 控制后，各活动/refractory 模式内的 drift 与 diffusion 对连续状态满足统一 Lipschitz 及线性增长条件；使用同一已声明联合 Brownian 噪声；障碍/模式切换由状态可测定义；每次 reset 后该神经元至少 refractory `τ_min>0`。规定确定的同时 reset 批次规则和 reset map；若一个批次使其他活动神经元立即越界，则在同一时刻继续批处理，每个神经元在该时刻至多一次，刚 reset 的神经元进入 refractory。

在这些条件以及一致给定的初始状态下，可在相邻停止时刻之间用标准 Lipschitz SDE 强解构造，到第一个 hitting/release 时刻按确定规则更新，再递归。每个神经元在 `[0,T]` 的 reset 次数至多 `1+floor(T/τ_min)`，因此总 reset 次数至多 `N(1+floor(T/τ_min))`，release 次数亦有限；同一时刻的 cascade 至多 N 次，排除有限时域 Zeno。分段强唯一性和确定 reset 规则给出整个区间的路径唯一性。

该命题对反馈政策还要求闭环系数保留所需解条件；任意不连续反馈不自动满足强唯一性。外部 jump 若存在，也须有非爆炸条件。该构造没有给出最优控制存在性、HJB 光滑解、学习收敛或真实媒体效用保证。

联合噪声必须按完整状态指定。共享偏好/环境噪声与生成状态之间的交叉协方差不能遗漏；独立标量 first-passage 抽样只能用于其确实成立的条件独立情形。旧 scalar frozen-coefficient hit kernel 不能直接充当任意连续耦合网络的精确 hitting-time solver。

26+2 phase 的固定 dt=.025 队列同样是一个已定义离散 profile。若每步 shift 一格而改变 dt，物理延迟随之改变；继承旧权重/旧实验证据不能证明新时钟模型。要保持固定物理延迟，须明确连续历史状态或随网格变化的队列/插值规则，并另行分析。

## 本阶段状态清单

已经完成：固定源码审查、四祖先 identity 验证、原生动作与 duration 候选的区别、dt0 O(1) 反例、候选40项原生 parity及40项 identity、prefix后 event记忆的连续极限反例、标量 harmonic score+transport资格、服务credit/STOP契约检查、不可变执行证据回收。

仍需完成后才能提出更强结论：新的连续 reset/trace 架构及训练域、完整联合 transition law、条件 reciprocal critic校准、多步递归 actor/generator图、实际codec/成本/STOP端到端梯度或估计器、独立选择及真实交付比较。现有低层 helper `harmonic_value` 只做给定分布的代数计算；调用方必须确保递归结果仍严格正，负 instant 导致的非正值不能进入下一层倒数。上述项目不包含在本次资格通过范围内。
