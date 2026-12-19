# NDU 多模态输出组合：数学审查、反例与实现边界

审查日：2026-12-13（America/New_York）。

本文件是严格限定范围的数学审查，不是全仓完成度声明。第 2 节所审主分支快照固定为 b49ecb2b7b88c95a855572b815bc514ac8413ca2；第 6 节另审读分支提交 5c4834fb92b10d0baa9f8ab05c43b9b11136ee0a 的 output_portfolio 系列。本目录新增的 Python 参考实现及其证明见第 4、9 节；它们没有改写这两个历史快照的能力边界。这里的 Hepta 映射是本文提出的条件性模型，不能自动归属于 NDU 原论文。

## 1. 结论与准确问题表述

在下文明确的状态、效用与执行假设下，这个思想可以严格定义为受约束的递归效用随机控制问题，联合描述多模态生成、预算分配、继续精化、验证和停止。拟议架构由 Hepta Neuron 提供状态动力学与快速信号，NDU 提供主体偏好状态和递归效用，策略控制实际生成或计算动作。数学模型可定义、有限特例可求解，并不证明真实全模态生成能力或优于现有架构的效果。

需要作出三个严格区分：

1. **任务生成状态 X 与 NDU 偏好状态 P 不同。** Encoder 的输出可以初始化 X，但不能把任意生成过程的 forward pass 直接称作 NDU 的 preference forward process。
2. **组合控制量的物理含义必须先确定。** “抽取一个专家的概率”“每个专家的计算时间”“同时输出多个模态”“混合兼容 latent 的方向”“混合已完成输出”是不同的控制系统，其预算、方差和语义组合公式不同。
3. **最优控制不自动学习生成模型。** 已知动力学和效用后求策略，与从多模态数据学习 encoder、Hepta 状态转移和 decoder 是两个问题。控制器不能凭空产生底层模型不支持的语义或模态能力。

近期应验证的链路是：真实共享编码器 + 真实生成/精化操作 + 明确的资源账本 + 可观测反馈 + 有限候选集的 Bellman 参考解。已有部件应沿各自的实际执行边界接入；这里不预设这些部件已组成同一个合格运行链路。Merton 解析解适合作为具有已知答案的特殊测试，不是全模态大模型的一般解法。

## 2. 与现有仓库定义的对应

### 2.1 所审主分支快照中已确认的组件

| 直接审读文件 | 实际责任 | 不能由此推断 |
|---|---|---|
| docs/DEVELOPMENT.md §7 | NDU 的 forward 是资源受限主体内生偏好；backward 是递归效用；主体限 System/Domain/Agent/Episode | 一个 neuron 或任意 encoder 是一个 NDU 主体 |
| docs/learning/NDU_FBSDE_SPEC.md | 给出 P/U/Z、一般 martingale 协方差约定、冻结目标、联合行动与参数提案、训练与推理双时间 | 规格闭合意味着完整 learned FBSDE 或效用提升已经实现 |
| codex-rs/hepta-ndu/src/recursive.rs | 有限时域、标量、零噪声、Q32、有投影的反向递归 | 任意非线性或随机 NDU 的求解器 |
| codex-rs/hepta-ndu/src/conditional_moments.rs | 在外部给定 conditioning stratum 内估计居中样本矩 | 统计条件可识别性、未来特征无泄露或模态 portfolio risk 已获证明 |
| codex-rs/hepta-ndu/src/feedback_generation.rs | 接收外部 continuation value，选择 Emit/Refine，扣真实登记成本并等候新模型反馈 | owner 本身训练或求解 Bellman 方程 |
| codex-rs/hepta-ndu/src/modality_portfolio.rs | 固定 MP1 配置中选择 Emit/四模态 Refine，保持预算和反馈握手 | 通用连续组合优化、开放规模的多模态基础模型 |
| codex-rs/hepta-bellman-operator/src/lib.rs 及 reference.rs、learned.rs、world_model.rs | 已有 evaluate_bellman_reference、fit_tabular_operator 与 action-conditioned 表格转移/结果模型；参考算子计算给定 continuation 的 Bellman target 及动作选择 | 这些原语已自动组成真实多模态生成的预算状态、递归 CE 与 STOP 完整优化链路 |
| codex-rs/hepta-neuron/src/shared_encoder.rs | 一个具体 driver 调用生成一次共享 immutable feature batch | driver 接口本身就是训练完成的通用多模态 encoder |
| codex-rs/hepta-neuron/src/continuous_time.rs | 连续时间区间、微秒/秒、完整状态 digest 与执行确认的协议 | 数值 kernel 本身 |
| codex-rs/hepta-neuron/src/hcsn_qvi.rs | 固定研究 profile：166 参数、8 cell、active/age/escape/boundary 完整状态、CPU 推理 | 全模态生成器或任意 QVI 的数值求解器 |

NDU 的现有数学规格写作：

$$
dP_t=b_\theta(t,P_t,O_t,C_t,R_t,A_t)\,dt
      +\sigma_\theta(t,P_t,O_t,C_t,R_t,A_t)\,dM_t^P,
$$

$$
dU_t=-f_\phi(t,P_t,O_t,C_t,R_t,A_t,U_t,Z_t)\,dt
       +Z_t\,dM_t^U,\qquad
U_T=G(P_T,Y_T,J).
$$

J 是固定目标；Y_T 是独立观测的结果。该区别必须保留。尤其不能把优化后的内部效用估计当作自己的效果证明。

### 2.2 本目录新增的参考实现

[portfolio_qp.py](portfolio_qp.py) 解决至多四个物理上可分候选的精确有理数 LP/严格凹 QP；[finite_control.py](finite_control.py) 解决给定有限 Markov 转移与固定 entropic aggregator 的预算控制问题。新增工作针对多模态生成控制特例中的预算状态、递归 CE、反馈与 STOP 组合，不是声称整个仓库此前没有 Bellman 组件。

两份参考实现分别验证连续权重特例与离散反馈特例，不能将两份独立证明拼成一般非线性随机 NDU 的完整求解证明。它们没有调用真实 encoder、decoder 或 Hepta Neuron。第 9.5 节的独立桥接已调用 HIA 生成的原生标量动作选择 kernel；完整 Bellman 值仍由 Python 计算，该验证没有执行神经张量 kernel。

## 3. 建议采用的正式模型

### 3.1 初值、状态、信息与两个时间

令输入 x 包含文字、声音、图片和视频中当前实际存在的模态。先建立

$$
h=E_\phi(x),\qquad X_0=I_\eta(h,\epsilon),
$$

其中 epsilon 是明确登记的随机初值；如果生成是随机的，也可以把随机性放入随后的噪声。初始化过程不能使用推理时未知的正确最终输出。

控制状态写成

$$
S_t=(h,X_t,H_t,P_t,B_t,R_t,A_t^{\rm align}),
$$

分别表示保留上下文、联合生成 latent、记忆/神经元完整状态、偏好、剩余资源、风险状态和跨模态对齐状态。输出时间轴与计算时间轴分开：一个音频片段的时间戳不是生成它消耗的 GPU 时间。训练更新再使用另一个时间/迭代索引；不能把 optimizer 演化与推理状态推进混为一个 SDE。

动作 a_t 可以包括：

- 为某个模态或候选继续计算；
- 更新某个允许的生成 latent 或 decoder 步骤；
- 获得新的验证或对齐观察；
- 接受一个输出片段、回滚候选、或停止；
- 选择一个合法的组合控制量 w_t。

a_t 必须只依赖当前可得的信息 F_t。令预算满足

$$
dB_t=-c(S_t,a_t)\,dt
$$

或实际离散 kernel 成本的精确扣减。必须保留最终解码、验证、同步和输出所需的资源；“平均不超支”与每次执行不超支不是同一要求。

Encoder 不必在实际神经网络中保存全部原始像素，但其状态必须对当前任务具有足够信息。若不同输入被编码为同一个状态而要求不同确定输出，之后的优化不可能恢复被彻底丢失的信息，见第 7 节。

### 3.2 保留 NDU 的递归语义

先考虑一个**已登记的标量化 profile**。在标准共同 Brownian 坐标中写

$$
dS_t=b(t,S_t,a_t)\,dt+G(t,S_t,a_t)\,dW_t,
$$

$$
dU_t=-f_J(t,S_t,a_t,U_t,Z_t)\,dt+Z_t^\top dW_t,
\qquad U_T=g_J(S_T).
$$

这段方程限定于连续扩散特例。若终值还依赖 S_T 未包含的外部结果 Y_T，应将有关信息纳入状态或明确终值的条件分布，不能直接用 latent 评分替代已观测结果。离散 token、spike 或其他跳跃机制还需要对应的生成元跳项与 backward martingale 项。

一般 martingale 下必须采用仓库已规定的 covariance/filtration 约定；不能不经证明把不同 forward/backward driver 当成一个标准 Brownian motion。若 martingale representation 不成立，需额外正交 martingale 或换模型。

在 Markov 闭合、适当 Lipschitz/可积性、标量 BSDE 比较原理、合法可测控制及正则性成立时，

$$
V(t,s)=\sup_\pi U_t^\pi
$$

对应递归控制方程

$$
0=\partial_tV+
\sup_{a\in\mathcal A(s)}
\left\{
\mathcal L^aV+
f_J\!\left(t,s,a,V,G(t,s,a)^\top\nabla V\right)
\right\},
\qquad V(T,s)=g_J(s).
$$

这里 L 是整个状态的受控生成元，包含 X/P 的交叉二阶项；预算耗用产生 -c partial_B V。偏好 P 是内生状态，不是任意可重写的目标。一般多维效用没有可以无条件套用的标量比较原理；应保留 Pareto 前沿，或先登记完整的标量化和递归规则。

若 f_J=r_J-delta U，该式退化为普通贴现奖励 HJB。若不是该特殊形式，不能把任意 TD target 或“当前打分加未来分数”当作完整 NDU 求解。

有停止动作时，应有 obstacle：

$$
\max\left\{
g_{\rm emit}(s)-V(t,s),\;
\partial_tV+
\sup_{a\in\mathcal A_{\rm continue}(s)}
\bigl[\mathcal L^aV+f_J(t,s,a,V,G_a^\top\nabla V)\bigr]
\right\}=0.
$$

g_emit 应评价已实际可解码、可交付的联合输出，而不是仅评价一个预测 latent。

### 3.3 first-passage 与 reset

Hepta 的 first-passage/reset 结构适合 event-driven 控制，但 hit 不一定等于任务结束。在登记的 additive impulse profile 下，强制 reset 的边界是

$$
V(t,s^-)=r_{\rm reset}(s^-)+
V\!\left(t,\mathcal R(s^-)\right)
$$

上式描述瞬时 reset，后续 refractory duration 必须包含在完整状态及其推进中；如果一个动作同时跨过等待时间，则须使用经过该时长的条件递归聚合，不能保持同一个 t 直接套式。预算和信息变化同样要计入。一般递归 profile 使用其对应的冲击效用聚合规则，不能一律相加。若 reset 是控制选择，则使用相应 intervention operator 和 QVI。丢弃 continuation value 会系统性误价可重复使用的神经元/生成分支。

active population、refractory age 与逃逸/边界状态可影响未来分布。仅发送一个 boundary 向量不自动产生 Markov-sufficient 的全局控制状态；可以是有用的近似，但要估计遗漏信息的误差。当前 hcsn_qvi 模型确实保留这些完整内部状态，其跨层 message 设计不能自动证明对任意全局任务充分。

### 3.4 何时可以称为“最优”

给定有限状态、有限动作、有限预算、固定递归 profile 和已知转移，反向 Bellman 可以获得该**明确模型的**最优值。若转移或 critic 是学习到的，最优性首先是相对于该模型，而不是未知真实生成系统。

标准有限时域期望、折扣不大于 1 的特例下，若每个有关阶段 h 及可达 state-action 都满足相对于真实最优行动价值的统一界

$$
|\widehat Q_h(s,a)-Q_h^*(s,a)|\le\epsilon,
$$

则按该估计选择贪心动作的 H 步损失可界为 2H epsilon。这个条件明确涉及 Q*，并非任意行为策略的 Q，也不是训练集平均误差。样本平均 Bellman residual 小，不建立该 uniform bound。一般递归 aggregator 需要其自身稳定性/比较常数，不能直接照搬此界。

### 3.5 Q32 动作选择的纯量化误差界

对于第 9 节的固定 entropic profile，可以给出更具体的证书。先在数学上的有限模型中令 Q_h*(s,a) 为包含当前效用、正确递归 continuation 以及 STOP 终值的完整最优行动值。假设 native 与参考解采用**完全相同的合法动作集合**，每个合法动作的传入量化值满足

$$
|\widetilde Q_h(s,a)-Q_h^*(s,a)|\le\varepsilon,
\qquad
\widehat a_h(s)\in\arg\max_{a\in\mathcal A_h(s)}
\widetilde Q_h(s,a).
$$

令 a* 是原行动值的最大化动作。任意 tie-breaking 均有

$$
\begin{aligned}
V_h^*(s)-Q_h^*(s,\widehat a_h)
&=Q_h^*(s,a^*)-Q_h^*(s,\widehat a_h)\\
&\le[Q_h^*(s,a^*)-\widetilde Q_h(s,a^*)]
 +[\widetilde Q_h(s,\widehat a_h)-Q_h^*(s,\widehat a_h)]\\
&\le2\varepsilon.
\end{aligned}
$$

中间一步使用了量化值的最大化性质。这是单步选择的 true-Q regret 界；它要求量化的是 kernel 实际比较的同一分值。如果接口接收 continuation 后另扣效用成本，成本折算、单位和扣除次数也必须一致。

对条件聚合算子 C，单调性与现金平移不变性蕴含 supremum 范数非扩张：若 |v-w|<=delta，则

$$
\mathcal C(w)-\delta
\le\mathcal C(v)
\le\mathcal C(w)+\delta.
$$

固定风险系数的 entropic CE 及其 rho=0 的条件期望极限满足该条件。令 Delta_h 为采用量化选择策略相对于最优值的最大损失；相同转移、相同当前效用与上式给出

$$
\Delta_h\le2\varepsilon+\Delta_{h+1},
\qquad \Delta_H=0.
$$

因此至多 H 个可能产生选择误差的控制阶段有总损失不超过 2H epsilon；只有一个合法 STOP 的强制终止状态不产生选择误差。该结论适用于统一覆盖相关可达状态的界，不要求实际执行路径每次用满预算。

分辨率为 Delta 的最近邻量化，在无溢出、无饱和时有 epsilon<=Delta/2。第 9.5 节用 round(Q*2^32)，故针对被传入的数值分辨率为 2^-32。其 H<=6 的纯量化项为

$$
2H\varepsilon\le\frac{6}{2^{32}}
=1.3969838619232178\times10^{-9}.
$$

这里没有包含 learned critic、转移模型、浮点 Bellman 计算或近零风险近似的误差。实验实际量化的是浮点参考值；若它与数学上的 Q* 有额外一致误差 delta，上述证明需要把 epsilon 换为 epsilon+delta。没有这个额外误差界时，不能将纯量化项说成真实生成任务或精确数学最优值的总误差证书。若 native 改变了合法动作 mask、漏掉 STOP、漏扣资源、发生整数截断/饱和，或换用了不同的 utility profile，这个证明也不再适用。

## 4. Merton 结构：有用的特例与不可迁移部分

### 4.1 经典常系数特例

Merton 模型假设正财富 W 和可线性持有的收益：

$$
dW_t=W_t[r+\pi_t^\top(\mu-r{\bf1})]\,dt
       +W_t\pi_t^\top\sigma\,dW_t^{\rm noise}.
$$

常数系数、Sigma=sigma sigma^T 正定、CRRA 终值效用

$$
u(W)=\frac{W^{1-\gamma}}{1-\gamma},\quad \gamma>0,\ \gamma\ne1
$$

及标准 admissibility 条件下，最优风险资产权重为（gamma=1 时使用 log utility，权重公式取相同极限）

$$
\pi^*=\frac1\gamma\Sigma^{-1}(\mu-r{\bf1}).
$$

实现中应解线性方程，而不是显式求逆。该式来自二次目标

$$
\max_\pi\ \pi^\top(\mu-r{\bf1})
             -\frac{\gamma}{2}\pi^\top\Sigma\pi.
$$

约束为单纯形、上限、依赖或 hard budget 时，应解该受约束问题，通常不再有上述闭式权重；存在整数/不可分动作时甚至不再是普通凸 QP。

这段类比对 Hepta 的价值是：清楚建模边际收益、不确定性、资源机会成本和动态配置。它不证明文本/图像/声音能像资产收益一样线性相加。预算 B 通常单调消耗，不是通过生成“收益”自我增殖的 W；把 exp(NDU) 命名为 wealth 也不会自动继承 Merton 假设或保持原来的期望效用排序。

若可用收益和相关性随状态变化，最优组合还依赖 continuation value 与状态对冲项。即使仍是真实金融式模型，简单瞬时均值–方差排名也不等于一般动态最优策略。这里可以借用随机控制，不需要虚构可交易输出、风险中性定价或无套利复制。

### 4.1.1 偏好对冲与递归风险项：一个可精确复核的桥接特例

这里仍假定真正的正财富与可交易持仓，不将输出或计算预算改名为财富。令 alpha=mu-r1，W 表示财富，共同 Brownian 驱动记作 \(\mathcal B\)，并取

$$
dW=W(r+\pi^\top\alpha)\,dt+W\pi^\top\sigma\,d\mathcal B,\qquad
dP=b_P\,dt+A\,d\mathcal B.
$$

本小节的 b_P、A、sigma 不依赖 pi，Sigma=sigma sigma^T 严格正定。P 可以是内生演化的偏好状态；若其系数进一步受 pi 控制，下面的简式必须增加那些控制导数。对于给定的光滑标量价值函数 V(t,W,P)，

$$
Z=WV_W\sigma^\top\pi+A^\top\nabla_PV.
$$

Hamiltonian 中与 pi 有关的项为

$$
\mathcal H(\pi)
=WV_W\pi^\top\alpha
+\tfrac12W^2V_{WW}\pi^\top\Sigma\pi
+W\pi^\top\sigma A^\top\nabla_PV_W
+f(t,W,P,\pi,V,Z).
$$

因此无约束内点的一阶条件是

$$
0=WV_W\alpha+W^2V_{WW}\Sigma\pi
+W\sigma A^\top\nabla_PV_W
+f_\pi+WV_W\sigma f_Z,
$$

其中 f_pi 是保持 Z 不变的偏导；最后一项来自 Z 对持仓的依赖。不能只把 CRRA 的 gamma 换成一个预测标量，就删掉偏好对冲与递归 driver 项。

进一步限定

$$
f=r_0(t,W,P)-\delta V-\frac{\eta}{2}\lVert Z\rVert^2,\qquad \eta\ge0,
$$

r0 对 pi、Z 无额外依赖。若有效曲率 V_WW-eta*V_W^2<0，则 Hamiltonian Hessian 为 W^2*(V_WW-eta*V_W^2)*Sigma，严格负定，给定 V 后的唯一无约束最大点是

$$
\pi^*
=-\frac{\Sigma^{-1}
\left[
V_W\alpha+
\sigma A^\top\left(\nabla_PV_W-\eta V_W\nabla_PV\right)
\right]}
{W\left(V_{WW}-\eta V_W^2\right)}.
$$

这是依赖未知 V 及其导数的隐式控制公式；尚未求解 V、检验全局 admissibility 或完成原随机控制问题。若有 portfolio 约束，需要 KKT 或相应 Sigma 度量投影，逐坐标截断一般不正确。

精确有理数 witness 取 W=2、V_W=3、V_WW=-4、V_P=2、V_WP=1/4、alpha=sigma=A=1、eta=1/2。此时

$$
\mathcal H(\pi)=-17\pi^2+\frac12\pi-1+\text{其他与 pi 无关的项},
\qquad \pi^*=\frac1{68}.
$$

严格凹性与恒等式 H(pi)-H(1/68)=-17*(pi-1/68)^2 给出该 Hamiltonian 的全局证书。仅去掉递归风险项时最大点为 13/32；再去掉偏好对冲项才得到 3/8。这三个数比较的是不同 driver/状态假设下、给定同一个局部 value jet 的 Hamiltonian，不是三个已解控制问题的性能。

[verify_portfolio_semantics.py](verify_portfolio_semantics.py) 的第九项使用 Fraction 检验上述系数、零梯度、严格曲率及平方差恒等式；结果另存 [semantics_v3.json](results/semantics_v3.json)，保留早期八项收据。该推导解释 NDU 与 Merton 的结构联系，不扩大生成系统可交易性或全局最优性的主张。

### 4.2 本目录精确求解器的完整问题域

[portfolio_qp.py](portfolio_qp.py) 使用 Fraction，求解

$$
\max_{w\in\mathcal P} F(w)
=\mu^\top w-\frac{\gamma}{2}w^\top\Sigma w,
$$

$$
\mathcal P=
\{w:0\le w_i\le u_i,\ \mathbf1^\top w\le1,\ Cw\le b\}.
$$

支持域为：1 至 4 个变量，0<=u_i<=1，gamma>=0，对称严格正定的 Sigma，至多两个额外资源约束，且 C、b 元素非负。未分配份额 1-sum(w) 是零成本、零增量效用的 idle 基线。零向量始终可行；上界使 P 紧。计算还在 gamma=0 时执行同一 SPD 输入检查；这是实现的保守域限制，并非 LP 理论需要 covariance 正定。

资源线性缩放及候选可分性是建模假设。这个问题没有基数约束、固定启动费用或完整输出的整数选择。变量数至多四个，不表示能够在任意多候选中精确选择最优的四个。文本、音频、图像或视频只有在真实操作可按这些权重和成本组合时才能使用此模型。

有理输入按其本值计算；浮点输入经过 Fraction(str(value))，证书针对该十进制字符串所代表的有理数。它不是原 IEEE 浮点位模式的符号证书，也不证明实际测量的收益和 covariance 无估计误差。

### 4.3 gamma>0：KKT 证书的充分性与枚举完整性

把全部不等式记成 Aw<=d，令 H=gamma Sigma。H 严格正定，故 F 严格凹。对一个选定活跃集 I，程序精确解：

$$
\begin{pmatrix}
H&A_I^\top\\
A_I&0
\end{pmatrix}
\begin{pmatrix}w\\\lambda_I\end{pmatrix}
=
\begin{pmatrix}\mu\\d_I\end{pmatrix}.
$$

只接受满足全部原约束、lambda_I>=0 的解，其余乘子设为零。任意可行 v 满足

$$
\begin{aligned}
F(v)-F(w)
&=(\mu-Hw)^\top(v-w)
  -\tfrac12(v-w)^\top H(v-w)\\
&=\lambda_I^\top A_I(v-w)
  -\tfrac12(v-w)^\top H(v-w)
\le0.
\end{aligned}
$$

最后一个不等式来自 A_I w=d_I、A_I v<=d_I 与非负乘子。v!=w 时二次项严格负，因此接受点是唯一全局最优解；找到第一个有效 KKT 点即可返回，无需再比较其他候选。

还需证明枚举不会遗漏全部证书。紧可行域保证最优点 w* 存在。多面体的一阶最优性条件给出

$$
\mu-Hw^*\in
\operatorname{cone}\{a_i:i\text{ 在 }w^*\text{ 处活跃}\}.
$$

该向量可以由至多 n 个线性独立的活跃法向量作非负组合表示：若某个表示的正系数支持线性相关，可沿依赖关系调整系数，在保持非负及向量不变的同时消去至少一项，直至独立。对所余满行秩的 A_I，SPD 的 H 保证上式 KKT 矩阵非奇异。程序枚举大小 0 至 n 的全部活跃集，因而包含这样的一个证书。零 cap、零资源上限和重复约束不要求额外的严格内部可行点；导致奇异的候选集合被跳过，但独立证书仍在枚举中。

这里使用精确对称 LDL 主元检查 SPD，而非把对角占优当作必要条件。这既允许第 6.3 节的强相关正定矩阵，也明确拒绝尚未支持的半正定零空间情形。

### 4.4 gamma=0：完整顶点枚举的证书

gamma=0 时目标线性。非空紧多面体上的线性函数在至少一个顶点达到最大，每个顶点的活跃约束中可取 n 个线性独立法向量。因此，枚举所有 n 项约束组合、跳过奇异线性系统、检查完整可行性并比较精确目标值，覆盖了至少一个全局最优顶点。低维退化可行域同样适用。

返回的 active_sets_checked 统计尝试的约束子集，包括奇异或不可行子集，不是不同顶点数。QP 路径找到证书后提前返回；LP 路径完成枚举。二者都没有对未知高维问题给出多项式时间或大模型性能保证。

第 6.2 节的单候选反例在此模型的 gamma=0、Sigma=[1] 配置下得到 w=1/2，而不是回退为零。这个结果补上该受限数学问题的求解缺口，并不表示历史 Rust 分支已被自动替换、所有组合约束已被支持，或第 3 节的一般随机控制问题已经求解。

## 5. 最关键的执行语义反例：混合收益不等于分配计算时间

### 5.1 同时钟增量的线性混合

若实际执行是对同一时钟上的 M 个增量作线性混合，

$$
dR^w=\sum_i w_i(\mu_i\,dt+\sigma_i\,dW_i),
$$

则瞬时方差为 w^T Sigma w。它可能有真正的分散化效果，但必须说明这种线性组合在 latent/utility/执行层是否合法。

### 5.2 独立过程的计算时间分配

若 w_i 是处理器给第 i 个过程的时间份额，令

$$
\tau_i(t)=\int_0^t w_i(s)\,ds,\qquad
Z_i(t)=\widetilde Z_i(\tau_i(t)).
$$

独立 Brownian clock 的等价表示为

$$
dZ_i=w_i b_i\,dt+\sqrt{w_i}\sigma_i\,dW_i.
$$

因此生成元为

$$
\mathcal L^w V=\sum_i w_i\mathcal L_iV.
$$

**命题。** 在 additive/affine reward、上述独立时钟、固定当前 value function、无额外协同/熵/切换/公平约束的特例中，Hamiltonian 对 w 线性。在单纯形上至少有一个最优解位于顶点。

**证明。** 记 h_i=r_i+L_i V，则 Hamiltonian 为 sum_i w_i h_i，是 h_i 的凸组合，不超过 max_i h_i；把全部权重给达到最大值的一项可取等号。

该命题不排除一般递归 NDU、非线性收益、并行硬件饱和、跨模态互补或约束产生内点最优。它要求实验明确是哪一种机制产生了多模态分配。

**可计算反例。** 两个相同独立过程，单位 drift=1、单位 variance=1，考察一个单位的外部时钟。时间分配模型的总可用过程计算时长为 1。半对半配置：

- 同时钟线性增量混合的方差为 1/4+1/4=1/2；
- 各运行半单位时间后把进度相加的方差为 1/2+1/2=1。

第一种通常需要取得两个完整单位时长的过程增量，再各乘一半；其真实计算成本未必等于第二种。若物理运行属于第二种，却用第一种公式评价，就凭公式注入了不存在的 50% 风险降低。这个反例是执行模型辨识，不是两个等成本真实算法的性能基准，只需精确代数即可验证。

## 6. 对分支 output_portfolio 实现的数学审查

审读对象是分支提交 5c4834fb92b10d0baa9f8ab05c43b9b11136ee0a；它不在所审 main 快照中。

### 6.1 它没有实现动态规划

select_output_portfolio_v1 先计算每个候选的调整分数，按分数排序；逐一尝试 weight_cap 或剩余全部权重；若资源、延迟或 proxy risk 不满足，整项丢弃；余量回填 no-change。没有 transition kernel、horizon、未来状态或 Bellman backward recursion。

函数注释已经称为 intentional greedy，并否认 Merton 闭式解。因此应准确称“受约束建议选择启发式”；不能因为出现 covariance 或 MPC 字样就计作动态最优组合求解器。

### 6.2 一个变量即可证明不是连续组合最优

设唯一非基线候选：

$$
\Delta U=1,\quad c=2,\quad {\rm weight\_cap}=1,\quad B=1,
$$

风险、影子价格和切换成本全为零，允许至少一个候选。现实现试 w=1，因为成本 2>1 而完全拒绝，回到 U=0。合法的可分方案 w=1/2 成本为 1，效用为 1/2。

该失败与 covariance estimation 或高维非凸性无关，是 cap 后全拒绝逻辑本身的结果。至少需要搜索剩余可行权重；即使修复这一点，也仍需证明整个启发式是否有 approximation bound，不能因此变成通用 QP 或 DP。

### 6.3 “indefinite” 检查实际是更窄的充分条件

代码要求对称、非负对角、逐行对角占优。这是正半定的充分条件，但不是必要条件。例如

$$
\Sigma=\begin{pmatrix}
1&0.9&0.9\\
0.9&1&0.9\\
0.9&0.9&1
\end{pmatrix}
$$

特征值为 2.8、0.1、0.1，严格正定，却不满足 diagonal>=sum(abs(off_diagonal))，会被报为 indefinite。

这是一种保守的模型域限制，不是会接收坏矩阵的数值漏洞。可以保留该 profile 并准确命名；若要覆盖强相关模态，需正式的带容差 PSD/PD 分解、条件数、量化与边界测试。

### 6.4 风险与成本仍是 proxy

- soft ranking 使用单候选 scalar risk；covariance 只进入合计 hard proxy，不等于完整的二次目标最优化。
- 同名 semantic_covariance 的变量是候选损失协方差；NDU conditional_moments 的 Sigma 是 utility martingale driver 增量协方差。二者不能因类型相似而直接互换。
- CVaR、failure_probability 与 inconsistency 可以形成登记的 proxy，但这不等于联合输出的精确 CVaR 或真实失败概率保证。需要共同风险水平、时间窗、估计误差和组合含义。
- sum_i w_i c_i 只在工作可按 w 缩放时表示真实成本。若必须先完整运行各头再混合输出，成本至少包含所有实际运行头的成本；并行 latency 也不一般等于加权平均。
- ToolAction 被限制为 whole candidate，这个边界有意义。但 TextLogit/AudioLatent/VideoLatent 的 enum 不足以证明这些对象共享可组合的维度、坐标系、时间线和解码语义。
- 输出 frontier 是单候选、忽略 covariance 组合效应的 Pareto 集，而且风险权重未使用某个 budget 的 soft weights。它不应叫整个动态 portfolio feasible set 的精确有效前沿。

## 7. 另外四个必须保留的反例与命题

### 7.1 平均预算的凸化不能证明硬预算最优

两个不可分动作的 (cost, utility) 分别为 (1,0)、(3,1)，预算 B=2。逐次执行硬预算仅允许第一个动作，因此最优值 0。随机化一半选第二个动作能使期望成本等于 2、期望效用等于 1/2，但有 1/2 概率超支。

其 Lagrange dual 在 lambda=1/2 时也达到 1/2。零 duality gap 只能对应适当的随机/期望预算可行集，不能证明原确定性硬预算问题。实际 kernel 成本账本应使用逐步硬预算或整数/有限状态动态规划。

### 7.2 Encoder 充分性下界

输入 x_a、x_b 等概率，要求不同确定输出 y_a、y_b，但 E(x_a)=E(x_b)。若下游只看该共同编码和独立随机数，无论控制器如何优化，它给两类输入的输出分布相同。平均正确率不超过 1/2。

因此“从 encoder 初值直接求最优终值”要求对任务充分的状态。把原上下文作为后续条件保留，可以避免这个特定信息丢失；不能由一个瓶颈大小或 latent 统一命名推断充分性。

### 7.3 有反馈的动态配置可以严格优于预先承诺

设任务真正需要 text 或 audio，概率各半。第一单位成本获得精确类型观察，第二单位成本精化一个模态，匹配就得效用 1。固定日程无论选哪个精化模态，期望效用 1/2；根据第一步观察选择精化模态，期望效用 1。二者实际成本同为 2。

这证明动态多输出控制在一个明确模型中有价值。它没有证明真实多模态模型具备同样的观察质量或提升幅度；实验应把信息增益、模型能力和调度增益分开。

### 7.4 内生偏好不能成为逃避任务的控制旋钮

若目标要求文字与音频都正确，但 performance=(1,0)，允许优化器任意把偏好权重改为 (1,0) 会使内部 scalar utility 达到 1，任务仍然失败。固定 J、成功标准和模态最低要求必须在偏好调整之外。

这与仓库已有“preferences 可改变资源分配，不可改变成功标准”一致。无论使用何种 NDU aggregator，最终报告须用固定外部指标和独立结果观测。

## 8. 可实际实施的学习与推理路径

### 8.1 先训练真实生成基础

共享 encoder、条件初始化器、Hepta 状态转移和每个模态的 decoder 均需真实监督/自监督信号。可以采用任务适合的 likelihood、flow/score 或重建目标，但要明确哪个 loss 学习 conditional output law，哪个 loss 学习 utility/control。

多模态对应关系应包含身份、物体、事件、时间戳、语音内容与唇形等实际任务要求。低 covariance 不是跨模态一致性；一致性需要联合状态、显式约束或经过校准的联合奖励。

### 8.2 再训练递归 critic 和控制策略

从固定任务、不可变数据与真实执行轨迹估计 continuation U/Q；若使用 Z，遵守 Z Sigma=B 的条件协方差回归定义。U 与 Z 不是参数梯度。

更新 encoder/动力学/decoder 参数需要另行证明适用的路径导数、adjoint 或 likelihood-ratio estimator；有限可微 toy 的解析控制解并不消除一般模型的训练需要。可以对局部可微参数组用直接编辑或闭式拟合，但应以等资源实验判断能否替代某部分梯度训练。

critic 与训练它的候选策略分离或 cross-fit；最终评价使用独立样本。部分观测、选择偏差、共用教师或评估器误差会让貌似合理的 portfolio covariance 失真，需要 paired/counterfactual rollout 和分组统计，而不是收集一个混合样本协方差就结束。

### 8.2.1 推理内层与训练外层必须分开

令 theta 包含 encoder、初始化器、生成动态和 decoder 的可训练参数；psi 表示 value/critic 参数。固定 theta 时，内层问题是

$$
V_\theta(x)=\sup_{\pi\in\Pi_{\rm feasible}}U^{\theta,\pi}_0(x;J).
$$

它选择怎样使用已有生成能力，不能自动得到新的 theta。可登记一个外层研究目标，例如

$$
\min_{\theta,\pi}\quad
\mathcal L_{\rm gen}(\theta)
-\lambda E_{x\sim\mathcal D}[U^{\theta,\pi}_0(x;J)]
+\beta C_{\rm train}(\theta,\pi),
$$

同时保留各模态最低质量、逐请求推理预算和固定外部任务定义。这里 L_gen 学习条件输出分布，U 学习任务价值，C_train 记录实际训练开销；系数和单位须预先确定。C_train 必须绑定训练算法、数据遍历次数和实际执行轨迹，式中省略了这些协议参数；它不能仅由最终权重 theta 唯一确定。这个式子是待求解的研究目标，不是闭式算法或全局收敛定理。

近似 value 可用于 actor 更新、受约束搜索或 teacher 蒸馏。离散动作和采样路径可能要求 score-function estimator；可微连续生成可以采用路径导数或 adjoint。对 argmax 的微分、交替训练稳定性、分布偏移及 critic 误差都需单独处理。求解内层 HJB、得到 U/Z，或者编译一个 argmax kernel，均不等于已经解出训练外层。

### 8.3 首个真正的可比实验

建议至少对比相同底座、相同输入和实际总成本下的：

1. 固定资源分配；
2. 固定时刻/固定数量精化；
3. 当前效用贪心；
4. 兼容 latent 方向混合的受约束局部 QP；
5. 有限状态完整 Bellman 参考；
6. learned continuation controller；
7. 去掉共享上下文、联合一致性或中途反馈的消融。

记录任务质量、每模态质量、联合一致性、实际 kernel 成本、延迟、失败率和不确定性校准。若 HIA 与 Rust/Python 的算法与精度不同，先分离算法改动与运行时速度，不把低精度或较弱模型的成本下降直接归因于语言。

### 8.4 HIA 有用的位置

HIA 的扩展目标可以包括已定义的 bounded kernel：状态推进、First-Passage/Reset、受限矩阵运算、协方差分解、候选可行性、递归 value 更新和控制分派。本轮实际验证的是第 9.5 节的整数可行性与动作选择；上述其他数值 kernel 还需要对应实现及后端证据。它的潜在优势是表达/融合这些结构、减少跨 runtime 数据移动和使数值契约可检查。

语言本身不保证 Markov 闭合、BSDE well-posedness、条件统计识别或大模型输出质量；也不会降低一般高维 HJB 的维数灾难。首先应验证相同算法的数值一致性、内存、实测吞吐和端到端效果，再扩大原生实现。

## 9. 本稿交付的可运行核验

### 9.1 精确代数与执行语义见证

verify_portfolio_semantics.py 仅使用 Python 标准库，以 Fraction 精确代数与有限枚举核验：

- Merton 常系数 CRRA 特例的一阶条件和严格凹性证书；
- 给定 value jet 时，偏好对冲与递归风险改变 Hamiltonian 最大点的精确证书；
- 增量混合与计算时间分配的不同方差；
- 分支 greedy “满 cap 失败则全拒绝”的严格次优输入；
- 正定但不对角占优的 covariance；
- 期望预算与硬预算的差异；
- 中途信息反馈的价值；
- encoder 信息混叠下界；
- 先对隐藏真值取未来最大再回归所产生的特权前瞻偏差。

脚本没有执行 Rust binary，也没有训练神经网络。其结果可以关闭这些**模型与代数**问题，不能关闭真实多模态训练、HIA 运行时接入或规模扩展问题。

### 9.2 有限反馈控制的状态、目标和成本

[finite_control.py](finite_control.py) 的声明状态是 s=(q,B,u)：q 为 1 至 4 个模态槽的整数质量，统一上限 K 在 1 至 4 之间；B 为不超过 32 的整数剩余预算；u 属于 {0,1,2}，是预先规定规则下变化的 urgency 状态。它是偏好状态机制的有限特例，没有训练真实 NDU preference filter。

每个动作 i 有已知成功率 p_i 属于 (0,1] 和正整数成本 c_i。成功令 q_i 增 1、u 减 1 到最低 0；失败不增加质量，u 增 1 到最高 2；两种结果都扣 c_i。达到质量上限的模态不再允许精化。STOP 始终可选；只在 B-c_i>=D 时允许精化，D 是正整数 decode_cost。

终值与精化即时效用明确为：

$$
g(q)=(1-\omega)\frac1n\sum_{i=1}^n\frac{q_i}{K}
      +\omega\prod_{i=1}^n\frac{q_i}{K},
$$

$$
r(s,i)=-\eta(1+\xi u)c_i.
$$

omega、eta、xi 由固定 profile 给出。decode 的 D 个单位在每条路径的成本账本中计入一次，且在每次精化前保留，**但没有另外从终值效用扣除 decode 价格**。所以本实验优化的是“终局质量减去 urgency 计价的精化成本”的递归效用，不能称为“全部已消耗资源都已计入 utility”。这是明确的模型定义；后续改变计价规则应形成新的 profile。

这些成本是有限合成模型中已声明的抽象单位。结果字段 physical_cost 是由该模型的实际选择路径与声明成本推导的分布，不是对真实 GPU kernel、音视频解码或端到端 wall time 的测量。

### 9.3 固定 entropic profile 的 Bellman 证明与数值范围

给定固定 rho>=0，定义

$$
\mathcal E_\rho(X\mid s)=
\begin{cases}
-\rho^{-1}\log E[\exp(-\rho X)\mid s],&\rho>0,\\
E[X\mid s],&\rho=0.
\end{cases}
$$

参考求解器逐状态计算

$$
V(s)=\max\left\{
g(q),\;
\max_{i\in\mathcal A_{\rm refine}(s)}
\bigl[r(s,i)+\mathcal E_\rho(V(S')\mid s,i)\bigr]
\right\}.
$$

每个 continuation 都严格降低正整数预算，所以反向递归在至多 floor((B-D)/min_i c_i) 次精化后终止。解码预留条件给出逐路径成本不超过初始预算，不依赖仅在期望意义上满足约束。

该条件聚合具有单调性和现金平移不变性。对固定 rho，条件期望的 tower property 进一步给出嵌套 entropic CE 的时间一致性；当前已知的 r 可以通过现金平移并入累计 return。由剩余预算反向归纳，完整合法动作枚举得到此已知 Markov 模型、此效用和此终止规则的最优值。随机混合当前动作的 entropic 值不会超过其中最大的动作值，所以此特例无需靠动作随机化获得更高值。

这不是对终值 mean–variance 目标的一般证明；后者不能无条件套用同一普通 Bellman 递归。也不是对 learned transition、隐藏真实生成状态或任意 NDU aggregator 的证明。

实现中的概率和 entropic 函数使用浮点计算，与第 4 节的 Fraction 证书不同。接近零风险时采用均值减 rho*variance/2 的累积量展开，省略项为 O(rho^2*span^3)，并限定 rho*span<1e-8；较小尺度使用 expm1/log1p，其他情况使用稳定的 log-sum-exp。因此这里“精确有限模型参考”的含义是完整状态/动作递归，数值结果仍受浮点与已说明的小风险截断误差约束。

### 9.4 基线的确切集合和比较口径

[finite_benchmark.py](finite_benchmark.py) 当前比较四模态、总预算 7（包含 decode 的 1）、最多六次单位成本精化的模型。其基线范围为：

| 方法 | 枚举或控制范围 | 必须保留的限制 |
|---|---|---|
| 有限 Bellman | 每个状态的全部合法动作及 STOP | 转移概率和效用已知，状态按构造是 Markov |
| 一步 greedy | 以一次精化后的终值为 continuation，比选合法动作及 STOP | 不估计更深的互补收益 |
| 固定六项日程 | (0,1,2,3,0,1)，完成模态跳过 | 不是所有均匀预算策略 |
| 最佳长度受限计划 | 长度 0 至 6 的全部列表，共 sum(k=0..6) 4^k=5461 项 | 完成项免费跳过；不覆盖所有可在六次实际精化内执行的更长列表 |
| 最佳静态优先级 | 四模态全部 4!=24 种固定优先顺序，选择首个可行未完成项 | 使用 completion feedback，但没有一般的价值驱动提前停止 |

5461 计数的是列表，而非不同诱导策略。免费跳过完成项意味着列表长度不能由实际执行次数直接界定。例如两模态、p=1/2、纯联合终值、零价格与零风险、三次精化预算时，所有长度<=3 的计划最佳值为 3/8，而更长列表 (0,0,1,1) 在同一硬预算下可达到 1/2。故长度受限基线必须保留其名字中的限制。

静态优先级基线已经允许完成反馈；Bellman 相对它的优势可能同时来自失败后的重分配与主动停止，不能把全部差额归因于 Merton 式分散化。实验使用相同硬预算上限，并分别报告 Bellman、greedy、最佳优先级策略的声明成本分布；这些策略的期望实际消耗可以不同，不能把预算上限相同写成实际消耗相同。

这些合成环境没有训练集或测试标签输入，控制器直接知道转移 kernel 是模型前提。其结果验证的是该模型中的控制机制，不是训练后的泛化、真实多模态质量或 Hepta Neuron 相对其他神经架构的优势。真实任务阶段仍须独立估计转移/critic，并按时间与相关任务分组隔离训练、验证和最终评价。

### 9.5 有限 Bellman 到实际 HIA 原生选择器的桥接

[validate_hia_bridge.py](validate_hia_bridge.py) 载入冻结 SHA-256 的 HIA 原生共享库，执行其 select_action 导出函数；[hia_bellman_bridge.json](results/hia_bellman_bridge.json) 保存本次运行收据。调用链是 Python 完整 Bellman 行动值 → Q32 分数 → HIA 原生可行 argmax → 原有限模型中的策略评价。原生选择器使用输入的完整行动值，不再次扣除效用成本。

桥接对三个成功概率配置与两个 joint_weight 共六个模型，从同一预算 7、decode 预留 1、四个单位成本动作的初始状态出发，沿全部合法精化及正概率后继遍历，而不仅沿最优策略轨迹抽样。每个模型检查 163 个可达状态，共 978 个模型—状态对。收据记录：量化 oracle 动作差异为 0，与未量化浮点 Bellman 的动作差异为 0，六个初态的计算效用差均为 0。该结果是这六个有限模型的执行一致性证据，不是未知状态空间上的性能外推。

动作集合的一致性有具体实现依据。Python 的合法动作是 STOP 加上未完成且 cost<=remaining-decode 的模态；已完成或其他不合法模态送入 remaining+1 的不可负担成本，合法模态保留真实模型成本。原生 kernel 先检查 budget>=reserved_emit，再检查 cost<=budget-reserved_emit。此有限域预算最多 32，因此 mask 成本最多 33，无 unsigned 成本溢出；这六个模型的分数也处于 signed 64-bit Q32 的安全范围。两端都依 STOP、0、1、2、3 顺序，仅在严格更大分数时更新，所以 tie-breaking 一致。

该桥接闭合的是外部 continuation 到真实 native 控制选择的一个有限接口环节。HIA 没有在这次验证中求解完整 Bellman 递归、训练 critic、运行多模态 decoder 或执行 Hepta 神经动力学。收据中的零差使用同一浮点环境计算；第 3.5 节给出的 6/2^32 是条件成立时的纯量化上界，不能把它替代尚未给出的真实生成模型误差界或运行时加速测量。

### 9.6 训练标签的未来最优不能偷换可执行 continuation

冻结神经机制脚本 neural/run_neural_portfolio.py 使用训练样本的 clean target，枚举两步生成路径，再对每个样本取未来最大终值作为回归标签。它没有读取测试答案；但“标签只来自训练集”不足以让这些标签成为可执行策略的 Bellman Q。

设 H 是未来决策实际能观察的信息，Y 是到交付后才用于评价的目标，合法动作集在 H 下已知。一般只有

$$
E[\max_a R(a,Y)\mid H]\;\ge\;\max_a E[R(a,Y)\mid H].
$$

左侧允许逐样本知道 Y 后选动作，右侧在相同观察条件下作决策。若未来确有新观察 H1，正确 continuation 应使用以 H1 为条件的未来决策，再在当前信息 H0 下积分；不能直接用 Y 替代 H1。两式相等需要额外条件，例如条件支持上的最优动作相同，或真实反馈已揭示决定最优动作所需的信息。

一个精确反例：隐藏公平比特永不揭示，继续消耗 3/4 效用，最后猜对得 1、猜错得 0，立即 STOP 得 0。逐样本最大标签为 1-3/4=1/4，因此会鼓励继续；任何可执行确定或随机猜测的期望奖励都是 1/2，继续的真实值为 -1/4，正确选择是 STOP。verify_portfolio_semantics.py 用 Fraction 完整核验该例。这是信息结构错误，不是测试集泄露的指控。

单独的修正实验采用后向策略评价：先以终局训练标签拟合最后一步的各动作条件价值，冻结这个不读取 target 的策略；再用它从当前模拟状态选择未来动作，最后才用训练 target 评价已经选定的路径。根控制器和末步控制器分开保存，避免训练根控制器时改变其标签所假设的末步策略。条件回归若一致，估计的是这个固定后续策略的价值；它不保证后续策略或压缩表示已经最优，也不消除有限样本和函数逼近误差。

为隔离标签修正的作用，另设相同两阶段网络、相同参数量、相同训练步数、相同初始化/批次和相同末步策略的 privileged 对照，仅让根标签采用逐样本未来最大。原单网络控制器另列，不能把增加容量或训练步骤的差额归因于修正。部署成本分别计真实调用；训练费用包含训练教师和两阶段拟合。新评价使用另外冻结的噪声种子；原实验记录保留。

神经脚本目前给 critic 的特征只包含各模态 latent、预测摘要、执行次数、剩余预算和价格，没有完整 c/v/a/event 状态。因此“无未来标签输入”与“Markov 充分状态”仍是两个不同条件；这项修正只处理可执行未来决策与 privileged maximum 的区别。

## 10. 来源

仓库链接均固定到实际审读提交：

- [主分支 NDU 规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/docs/learning/NDU_FBSDE_SPEC.md)
- [主分支整体开发文档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/docs/DEVELOPMENT.md)
- [主分支 modality owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-ndu/src/modality_portfolio.rs)
- [主分支 feedback owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-ndu/src/feedback_generation.rs)
- [主分支 Bellman operator 导出与已有实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-bellman-operator/src/lib.rs)
- [分支组合启发式](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5c4834fb92b10d0baa9f8ab05c43b9b11136ee0a/codex-rs/hepta-ndu/src/output_portfolio.rs)
- [分支组合类型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5c4834fb92b10d0baa9f8ab05c43b9b11136ee0a/codex-rs/hepta-ndu/src/output_portfolio_types.rs)

外部主源，用于校对既有理论背景；本文的 Hepta 映射、控制语义区分与反例为独立推导：

- Robert C. Merton, *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*, Journal of Economic Theory 3 (1971), 373–413. [期刊](https://www.sciencedirect.com/science/article/abs/pii/002205317190038X)；[MIT 工作论文版本](https://dspace.mit.edu/entities/publication/45b93de3-551e-475d-9d42-4724ecd84484)。
- Tomas Björk 的 stochastic control 课程，verification theorem 说明 HJB 解、admissibility 和可积性须共同满足。[KTH 讲义](https://www.math.kth.se/matstat/fofu/Equilibrium%20Course%20Lecture%20Notes.pdf)。
- Tomas Björk, Mariana Khapko, Agatha Murgoci, *Time Inconsistent Stochastic Control in Continuous Time: Theory and Examples*. [arXiv:1612.03650](https://arxiv.org/abs/1612.03650)。动态终值 mean–variance 和非指数贴现并不一般服从普通 Bellman 原理，需单独规定 precommitment 或 equilibrium 等问题。

备注：若在后续报告引述同行的最新 adaptive allocation 或 reward-controlled flow 文献，应分别核验原文具体版本和定理假设，不能仅凭标题把本稿的数学假设归于某篇论文。
