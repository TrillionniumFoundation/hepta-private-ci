# Native full-public actor 的条件式二阶矩与倾斜占用转移

日期：2026-12-08。本文补充冻结生成器的 harmonic actor 辅助路径理论。结论是带明确前提的充分条件与源码审查；没有运行 Torch、神经模型、optimizer 或远端任务，也未验证真实部署时钟、外部反馈或学习 critic 的矩条件。

## 1. 结论与尚未覆盖的范围

对有限时域、固定完整 native state、固定生成参数和 actor 参数点：

1. 单层线性 softmax 的完整参数 score 平方可由 feature 平方控制；真实 V3 的 `Linear→tanh→Linear` actor 也有显式同类界。
2. sampled Hepta 的理想区间末 reset law 满足 `|voltage_next|≤|Gaussian_endpoint|`。冻结系数有界、时域有限时，电压具有可递推的二阶矩；其余 core content、event、adaptation 与模态 slots 有确定的有限时域界。
3. 真正的 harmonic 倾斜占用相对原策略路径的密度具有**望远镜恒等式**。在 `i=β=1/2`、终端与 STOP utility 位于 `[1,2]` 的声明 profile 中，密度上界带 `(8/9)^t`，无需粗略使用 `(M/m)^t`。
4. 近似 critic 若不满足 Bellman 一致性，不能继承该衰减。其精确额外因子是 `exp(ς_t)=Ū_t/V_t`；总候选预算截断只进一步减少 live 前缀质量。

`ControlContext` 与 external feedback 的“每个观测为有限数”不推出分布二阶矩有限。未定的时钟、外部反馈、数据尾部与数值失败 law 仍须声明。本文也不证明 generator 的 hitting score 或 transport gradient 有有限二阶矩：actor feature moment 与这些生成梯度是不同对象。

## 2. 真实源码依赖与 actor 架构

只读审计前缀为 `temporal_ai395_v3_candidate/source/experiments/multimodal_output_portfolio/joint_hepta_20261029/`，未修改其源码。

| 文件与相关定义 | SHA-256 |
| --- | --- |
| `model_v3.py`：constructor 83、features 181、policy 228、ControlContext 校验 46 | `edabac8d4050737483a87a13a47f0b76a5953c405866ac1c1d0236cf2e4fdc44` |
| `model.py`：encode 90、verify/advance 125 | `dcc20924b31d5bae40609c67b464f0662c0e6c492ba8500e14326b09ec29555e` |
| `sampled_model_v3.py`：advance 69，固定生成步长 `0.5` | `2dc415a04fe6e0d19bd4e13c5fa40182a7ce118c575d75652cc08eb0a49d4e74` |
| `sampled_hepta_core_v3.py`：`_layer_step` 96 | `6e9283f0bbc80dae83e5af2878a6ff5fa4dcdaa2f1ba138866a693b0c907990b` |
| `hepta_core.py`：初始 core state 227 | `54c2e9724f6cb924582451bea907d671fe510963879117dd5f00cf4e95f1e978` |

V3 full-public features 保留 context、shared、4 个独立 slots、每层 content/voltage/adaptation/event、完整原始 public media/masks、按位置 one-hot 的 token、长度，以及反馈、预算、时钟和 freshness。真实 actor 是 `Linear(feature_width,h)→tanh→Linear(h,7)`；不能将其误称为单层线性 softmax。其 critic 的最后一层本身无正值约束，本文的正值 critic 区间必须来自另行声明的 profile。

### 2.1 单层线性 softmax 的 score

固定 feature 向量 `x` 与可行动作 mask，令 logits 为 `W x+b`，策略为合法动作上的 softmax。对抽中的合法动作 `a`，令 `r=e_a−π`；非法坐标视为零。则

\[
\|r\|_2^2=1-2\pi_a+\sum_b\pi_b^2\le2,
\qquad
\|\nabla_{W,b}\log\pi(a\mid x)\|_2^2
=\|r\|_2^2(\|x\|_2^2+1)
\le2(\|x\|_2^2+1).
\]

因此 feature 二阶矩足够，不需 feature 处处有界。合法 mask 仍须在固定状态下不依赖本次所求导参数；本文不替动态 STOP 或参数相关可行集补导数。

### 2.2 真实两层 tanh actor 的完整参数 score

令 `h(x)=tanh(W₁x+b₁)`，维数为 `d_h`，logits 为 `W₂h+b₂`。令

\[
u=\operatorname{diag}(1-h^2)W_2^Tr.
\]

四个参数块的 score 为 `r hᵀ,r,u xᵀ,u`。用 `‖h‖²≤d_h` 与 `‖u‖²≤2‖W₂‖op²`，得到

\[
\boxed{\|S(x,a)\|_2^2
\le2\{d_h+1+\|W_2\|_{op}^2(\|x\|_2^2+1)\}.}
\]

这是当前固定 actor 参数点的 bound。跨优化过程要求额外控制 `W₂`，不能由某一次有限权重断言所有未来 update 的统一常数。

若**显式只训练最后一层** `(W₂,b₂)`，则可用统一 `B=√(2(d_h+1))`，即使 voltage 未截断也成立。但这属于新声明的 actor 训练 scope，不是当前全 MLP 更新自动拥有的保证。完整 MLP 无一般统一 bound：例如 `W₁=0` 且 `W₂` 非退化时，第一层 weight score 可随 `x` 线性增长。

## 3. sampled native core 的理想有限时域 moment

下面描述源码代表的理想随机 law，不把浮点 domain guard 或超时失败的未定义行为偷偷改成条件化后的成功 law。

每个生成动作使所有 shared core 层前进一步，当前固定 `Δ=1/2`。每层、每坐标在自身新高斯创新之前可写

\[
\mu=b+\tanh(\text{drift input})-r v+g e-A,
\]

其中 `0≤r≤R=softplus(raw_recovery)`、`0≤g≤G=softplus(raw_regeneration)`、旧 event `e∈{0,1}`，`σ=softplus(raw_diffusion)+10⁻⁴` 为该坐标冻结有限常数。single 模式的 `G` 项为零。不同层的当前信号可以依赖先前层的创新；在本层新高斯之前仍可预测。

以完整前置状态为条件，新 endpoint 为

\[
E=(1-\Delta r)v+\Delta\xi+\sigma\sqrt\Delta Z,
\quad \xi=b+\tanh(\cdot)+g e-A,
\quad Z\sim N(0,1).
\]

两种 sampled first-passage/ordinary law 均返回 hit 时的零电压或 survivor endpoint，故逐点 `|v⁺|≤|E|`。无需假设 hit 与 `Z` 独立。

### 3.1 adaptation 与其他有界状态

初始 voltage、adaptation、event 为零；初始 content 经过 tanh。令 adaptation 增量上界 `A_gain=softplus(raw_adaptation)`，decay `δ=softplus(raw_adaptation_decay)`。经历 `n` 次生成更新后

\[
0\le A_n\le nA_{gain},
\]

若 `δ>0` 且每次 `Δ` 固定，还可用

\[
A_n\le A_{gain}\frac{1-e^{-n\delta\Delta}}{1-e^{-\delta\Delta}}.
\]

no-adaptation 模式保持初始零值。verify/STOP 不增加 core 生成计数；若按全部决策步数 `t` 上界，使用 `n≤t` 即可。

write 为 `[0,1]` 内的权重，candidate 为 tanh，因此每个 content 始终在 `[-1,1]`。shared 和 context 均经过 tanh。每个 slot 初值在 `[-1,1]`，每次实际被更新的增量绝对值不超过 `1/4`，故 `|slot_t|≤1+t/4`。event 为零或一。

### 3.2 电压的显式 L2 递推

令 `M_n=E[v_n²]`，`L=max(1,|1−ΔR|)`，并取

\[
B_n=|b|+1+G+A_n^{max}.
\]

本层高斯创新条件均值为零、方差为一，故

\[
E[(v^+)^2]\le E[E^2]
\le (L\sqrt{M_n}+\Delta B_n)^2+\sigma^2\Delta.
\]

从 `M₀=0` 递推，在任意固定有限 `H` 上得到有限常数，且上述 coefficient bound 不依赖 adaptive actor 的具体选动作概率。若不想使用平方根，也可对任何 `η>0` 使用

\[
M_{n+1}\le(1+\eta)L^2M_n
+(1+\eta^{-1})\Delta^2B_n^2+\sigma^2\Delta.
\]

若已另核 `ΔR≤2`，则 `L=1`；若 adaptation decay 有正下界，`B_n` 可统一有界，得到比一般指数估计更好的有限时域增长。这里未读取实际 checkpoint 数值去声明任何具体 `R,δ,σ` 常数。

## 4. feature L2 的可检查条件与反例

固定有限 public 输入且不注入外部反馈时，原 verify 对 image/video 使用 sigmoid，对 audio 使用 tanh，其逐项误差有 `|bounded_output−public|≤1+|public|`。因此 verify 反馈被对应固定 public 的平均 `(1+|public|)²` 确定地界住。此结论不依赖 voltage 大小。

对 width `w`、depth `d`，定义 `R_public²` 为完整原始 media/mask、token one-hot 与长度的平方和。one-hot token 部分平方和等于实际 token 长度，另加 length feature 的平方。若时钟 metadata 平方和有界于 `C_clock,t²`，feedback 平方和有界于 `C_feedback,t²`，则有一个直接的 feature 上界：

\[
E\|x_t\|^2\le 2w+4w(1+t/4)^2+2dw
+\sum_{\ell,k}\{(A_{\ell k,t}^{max})^2+M_{\ell k,t}\}
+R_{public}^2+C_{clock,t}^2+C_{feedback,t}^2+3.
\]

最后的 `3` 是 mask coverage。此处预算、freshness、step/horizon 是有限维 metadata；应明确哪些时钟来自 runtime、是否有实际硬界或二阶矩证书。

不能省略以下边界：

- `ControlContext.__post_init__` 只验证 elapsed CPU/wall 为有限非负数；有限随机变量可有无限二阶矩。例如有限几乎处处的 Pareto clock，尾指数小于或等于二，不能通过该校验自动获得 L2。
- `feedback_override` 只校验有限值和形状；同样不能据此假设 L2。应声明有界/有二阶矩的外部反馈，或明示该 profile 不使用 override。
- 若把输入从固定有限样本推广为随机数据 law，full-public 原始媒体需要相应二阶矩；verify 中的平方误差作为 actor feature 后再平方，一般还需要原始媒体四阶矩等足够条件。固定有界数据域可直接满足，但“schema 中有限”不足以代替该假设。
- 源码的 `isfinite`、strict kernel guard、provider 超时并没有定义一个完整的失败吸收 utility。数学 law 的 moment 不等于二进制实现的所有尾部与失败事件已资格通过。

## 5. 真正倾斜路径的 telescoping 密度

记原物理联合核为 `ν=πK`，非 STOP 节点 utility 为 `U=i+β/q`，`q=Eν[1/U_next]`。用固定 STOP 规则把原物理路径和辅助路径都扩展为吸收过程。以下比较**仍存活的前缀子概率质量**，不条件化于“已经存活”。

辅助 live 转移密度满足

\[
\frac{d(\kappa P)}{d\nu}
=\frac\kappa{qU_{next}}
=\frac{\kappa^2}{\beta}\frac U{U_{next}},
\quad\kappa=\frac\beta{qU}.
\]

沿 `n` 条 live edges，记原物理前缀 law 为 `P_n`、辅助 live 子 law 为 `Q_n`，则

\[
\boxed{\frac{dQ_n}{dP_n}
=\frac{U_0(s_0)}{U_n(s_n)}
\prod_{j=0}^{n-1}\frac{\kappa_j(s_j)^2}{\beta_j(s_j)}.}
\]

这是一条精确恒等式，不是独立逐步最坏比的乘积近似。若 `U_n≥m_n` 且每层 `κ_j²/β_j≤r_j`，则密度不超过 `U₀/m_n·∏r_j`。对任意非负前缀函数 `F`，有 `E_Q[F]≤(U₀/m_n)∏r_j E_P[F]`。

### 5.1 i=β=1/2 的具体改善

声明终端与全部固定 STOP utility 均在 `[1,2]`，非 STOP 即时/continuation 系数均为 `1/2`。反向归纳得所有 `U∈[1,2]`，非 STOP `U∈[1,3/2]`。于是

\[
\kappa=\frac{H(U_{next})}{1+H(U_{next})}\le\frac23,
\quad\frac{\kappa^2}{\beta}\le\frac89.
\]

若根非 STOP，

\[
\boxed{\frac{dQ_n}{dP_n}\le U_0(8/9)^n\le\tfrac32(8/9)^n.}
\]

这可将原策略下的 feature/actor-score 二阶矩转为**未条件化存活的**倾斜阶段奖励矩。对第 `t` 条 edge 的 actor reward（kill 后为零）可用 `n=t+1` 的前缀密度界。固定 STOP 直接终止不破坏恒等式；并不把 STOP 选择改成可训练 policy action。

若改为条件于存活后再归一化占用，还须除以 `Q_n(whole space)`；不能直接沿用上式常数。此区别与 actor 路径估计量是否保留 kill 后的零贡献有关。

## 6. 近似 critic 的 Bellman residual 与 cap

冻结任意正 critic `V_t`，令

\[
\bar q_t=E_\nu[1/V_{t+1}],\quad
\bar U_t=i_t+\beta_t/\bar q_t,\quad
\bar\kappa_t=\beta_t/(\bar q_t\bar U_t),\quad
\varsigma_t=\log(\bar U_t/V_t).
\]

`V_t` 不用于错误地构造存活概率，只用于以下代数势函数。令

\[
\gamma_t=\frac{\bar\kappa_t^2}{\beta_t}e^{\varsigma_t}.
\]

则近似 auxiliary live 前缀有精确密度

\[
\boxed{\frac{d\bar Q_n}{dP_n}
=\frac{V_0(s_0)}{V_n(s_n)}\prod_{j=0}^{n-1}\gamma_j(s_j).}
\]

对 `n≥1`，也可用更紧的初始锚点写成

\[
\frac{\bar U_0}{V_n}
\prod_{j=0}^{n-1}\frac{\bar\kappa_j^2}{\beta_j}
\prod_{j=1}^{n-1}e^{\varsigma_j}.
\]

在 `i=β=1/2,V∈[1,2]` 时，`κ̄²/β≤8/9`。若已证明 `sup ς_t≤log(9/8)`，则 `γ_t≤1`；严格小于时有几何衰减。一般只知 `V∈[1,2]` 不足：某节点 `V_t=1` 且所有 child `V=2` 时，`Ū_t=3/2,κ̄=2/3,γ_t=4/3>1`。

若真值与 critic 均满足该 `[1,2]` 区间，且已有逐层对数误差 `ε_t`，正流效用聚合器在此区间的 log Lipschitz 常数不超过 `2/3`，故

\[
|\varsigma_t|\le\varepsilon_t+\tfrac23\varepsilon_{t+1}.
\]

这是校准假设导出的 residual 证书；不是仅凭正值 parametrization 得到的事实。

总候选数 cap 的 live 核为 `c_R P̄`，所以其前缀密度再乘每层 `c_R/κ̄∈[0,1]`。它不会增大任何非负 live 前缀函数的未条件化期望，包括 actor 阶段奖励平方。不能把这种矩下降误写成梯度没有偏差：cap 已改变路径均值。

## 7. 如何接到 actor bias 的 L2 证书

第 `t` 条 edge 的 score 平方，用第 2 节的 feature bound 得到原物理 law 下的有限 `L_t`。再以第 5/6 节的密度上界 `D_{t+1}` 转移，得到

\[
E_Q\|G_t\|^2\le D_{t+1}L_t,
\qquad C_t=\sqrt{D_{t+1}L_t}.
\]

对近似/capped law 单独用其 `D̄_{t+1}`，得到 `C̄_t`。这两个常数代入已有最大耦合界

\[
\|E\widehat G-\nabla_\phi\log U_0\|
\le\sum_t(C_t+\bar C_t)\sqrt{p_t}.
\]

因而无需假设 full-public score 处处有界；但要检查原状态 moment、clock/feedback/data 范围、actor 参数块与范数、critic 校准/residual，不能把所有条件合并成“模型输入已通过有限值校验”。

## 8. 小型精确参考与下一真实 gate

执行 `python -B tilted_actor_moment_transfer_reference.py --output TILTED_ACTOR_MOMENT_TRANSFER_REFERENCE_RESULTS.json`。源码 134 行，SHA `82d4678aa42649bf552e4b5805562f112b67ce4242f2db4e713aea335e7de7c3`；结果 3,190 bytes，SHA `ba96ba0449af9acf774a31e4d5632914bd0f28ab2f811bcc4afdf8ba70d70695`。

该纯 Fraction 参考在一个三步、两状态、两动作的固定模型中，对 exact 与不自洽 critic 两个 profile 的 168 个完整 live 前缀独立累乘原/辅助概率，再核对 telescoping 密度、cap domination、线性 softmax score 的二阶矩转移，并保存 `γ=4/3` 的一致性反例。它不是新的神经、模型训练或 critic calibration 实验。概率 cap 的分布公式由另行已执行的 race/alive automaton 参考核验，本文件不重复扩展该网格。

真实接入前仍需冻结一个明确 actor scope；保存完整 state、wall/CPU clock、external feedback 与 public 域；为失败/超时定义原控制 law 的边界；准入正 critic 的上下界和校准证书；逐次保留全部 proposal 的费用。上述条件未在本文中通过新的原生运行验证，现有模型的 generator-gradient qualification 也没有被本文替代。
