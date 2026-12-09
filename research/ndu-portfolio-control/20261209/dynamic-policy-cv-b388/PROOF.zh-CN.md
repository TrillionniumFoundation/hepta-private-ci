# 随机停止和真实动作策略下的 joint proper-risk CV

## 研究边界与父实现

本候选把已经独立登记的 raw-media CV 接到原 `SampledJointGeneratorV3(full_public)` 的真实动作路径。原固定三次 shared 研究、原 8 个训练终点以及其已封存 protocol 均不修改。本候选不运行优化器；其资格只检验新的动作/预算/反馈/score 接口和固定参数估计器。它没有把 MMD² 改称递归 NDU，也不提供一般神经网络的全局最优证明。

使用父 `budget_v3.ServiceBudget`、`model_v3.ControlContext`、`sampled_model_v3.advance`、实际 sampled-v5 core、原 registered emission 与真实 codec 读回。7 个动作是 shared、image、audio、video、text、verify、STOP。原 verify 花 30 credits，计算当前 decoder 均值与**已可见公共输入**的一致性；它不是私有目标、未来交付或外部语义 oracle。其输出保留参数导数，并实际进入后续 actor 与 core。

动作 mask 只取决于已发生的离散动作、整数费用、verification freshness 和有限 horizon。在固定动作历史分支内，它不随连续参数移动。因此此处可以对固定非空合法集求导；未来若用 learned threshold、输出内容门或参数相关硬约束筛选动作，需要重新处理支持集边界，不能照搬本证明。所有合法非强制动作须有严格正且有限的 categorical 概率；数值失去支持时拒绝而不补抽。强制 STOP 不执行 actor，也不消费 policy RNG。

## 1. 正确的完整路径导数

固定公开输入 x 和参数 θ（包含 generator 与 actor）。一次完整路径包括随机动作 A、global hit H、条件存活电压 V，以及最后的 raw Gaussian 媒体和文字。沿已实现的离散动作与 H 分支，令 D 表示父 conditional-transport 表示的一阶总导数。它须贯穿 encoder、全部先前 state、adaptation/event、verification feedback、后续 actor 输入与终端 heads。

令 τ≤3 是非 STOP 决策次数，所有实际 stochastic 决策（包括非强制 STOP）上的 actor score 为

\[
S_i^A=\sum_{t\in\mathrm{stochastic\ decisions}}D\log\pi_\theta(A_{it}\mid\mathcal F_{it}).
\]

核心离散部分为父全局 H 的 score

\[
S_i^H=\sum_{t,\ell,j}D\log p_\theta(H_{it\ell j}\mid\mathcal F_{it},A_{it}),\qquad
S_i^{\rm pre}=S_i^A+S_i^H.
\]

父核心已经通过 conditional quantile transport 处理 V，不能再添加一个重复的 V-density score。动作 log probability 必须来自完整 masked log-softmax；只用选中 logit 不会保留归一化导数。不能把 generator 送入 actor 的 state detach：

\[
D_\beta\log\pi_\alpha(A\mid s_\beta)
=\nabla_s\log\pi_\alpha(A\mid s_\beta)D_\beta s_\beta.
\]

对动作抽样前的历史**以及 state 的 transport Jacobian**条件化，合法动作归一化给出该 actor 增量的条件均值零。global-H score 同样逐条件均值零。有限 horizon 下逐项条件塔求和，得到 `E[S_pre|x]=0`。随机停止已经包含在路径 likelihood 中；随机 STOP 需要它自己的 score，强制 STOP 的概率恒为 1；不需要添加虚构的停止后 score。

四个学生完整路径在给定 x、θ 后独立。每条路径有自己的 policy/core/emission 流。不能让整批四粒子共用一次随机日程，然后把 PP 项当成来自策略混合输出律的独立样本；那会改变被估计的 proper risk。共同参数和共同输入不破坏条件独立性，同一输出内四种模态则可以相关。

## 2. 完整 joint risk 与文字积分

令 \(\bar k_{ij}\) 是在真实交付的整数媒体上、对两端文字头精确积分后的 joint kernel，\(q_i=E_{Y\sim Q_x}\bar k(i,Y)\)，K=4。目标为

\[
\widehat R=\frac{2}{K(K-1)}\sum_{i<j}\bar k_{ij}
-\frac{2}{K}\sum_iq_i+k(Q_x,Q_x).
\]

每条路径的 likelihood 系数为

\[
c_i=\frac{2}{K(K-1)}\sum_{j\ne i}\bar k_{ij}-\frac{2}{K}q_i.
\]

原 `proper_joint_rb_v1.loss` 已计算完整 literal-head-mass 多项式、完整目标权重、每对**两个学生端点**及全部终端文字直接导数。它的历史 `kernel_score` 只包含 H；本实现保持该语义，并显式增加

\[
\sum_i\operatorname{sg}(c_i)(L_i^A-\operatorname{sg}L_i^A)
\]

到原零前向 surrogate。于是完整梯度包含 explicit text、actor、core 与 Gaussian media 四部分；没有暗把 action 当外生固定值。

文字积分在此仍合法，因为所有策略决策发生在 terminal 两文字头抽样之前，抽到的文字不会影响前缀。actor 读取原公共文本和已实现 core state 是允许的。将生成 token、草稿或中间媒体再次反馈到未来动作的自回归模型不满足这个条件；届时只能对条件于真正观测历史之后的未来文字做合法积分，不能把已经控制过后续动作的 token 从路径中消掉。

## 3. 同 raw Gaussian CV 的扩展

最后媒体 augmentation 为 `Z_i=μ_i+σ ε_i`，σ=0.035 固定，原整数 codec 与 likelihood 不变。令 C 是同一 joint kernel 的连续 pre-quantization proxy，包含同样的 literal 两文字头、多模态缩放、目标 Q 与学生两端。`C_fixed` 固定实际 raw Z，`C_transport` 使同一个 raw 数值有 D Z=D μ；两者的文字头与显式参数路径相同。所有 proxy 系数均停止梯度。

在完整已到达前缀、state Jacobian 以及其他独立 Gaussian 条件下，Gaussian 分部积分给出

\[
E\left[D C_{\rm transport}-D C_{\rm fixed}
-\sum_i\widetilde c_iD L_i^G\mid\text{prefixes and Jacobians}\right]=0.
\]

`C_fixed` 不能省略，否则显式文字/参数导数重复。不能只处理 PP 的一个端点。σ 若改为可学习，还须添加 scale 的 transport 导数，本资格没有这项扩展。

用其余三个**完整**粒子构造停止梯度的 baseline

\[
b_i=\frac{2}{K}\left[
\frac{2}{(K-1)(K-2)}\!\sum_{j<k;\,j,k\ne i}\!\widetilde k_{jk}
-\frac1{K-1}\sum_{j\ne i}\widetilde q_j\right].
\]

条件于 x、θ 和其他完整路径，b_i 与第 i 条完整路径独立，而 `E[S_pre_i|x]=0`，所以 `E[b_i S_pre_i|x]=0`。这不意味着 actor 可以读取其它粒子的未来结果：baseline 是全部交付后的**离线梯度估计器**，从未传入任何 actor。模型共享 θ 时 b_i 也依赖 θ，但 stop-gradient 只取当前值，未加入其导数；所加入的一阶梯度修正在每个固定 θ 上有零均值。

完整修正为

\[
\Delta=D C_{\rm transport}-D C_{\rm fixed}
-\sum_i\widetilde c_iD L_i^G-\sum_i b_i S_i^{\rm pre}.
\]

已有 CV 源处理 media 和 core baseline；`objective.py` 额外把 raw actor 系数设为 c_i、CV actor 系数设为 c_i−b_i。因此不需要替换或篡改父 proper-loss 的 core score 字段。

**不能把 actor/prefix 系数改成 c_i−C_i。** 同路径 proxy 依赖动作与已实现前缀，`E[C_i S_i^A]` 一般不为零。Gaussian CV 的条件零均值不能自动变成 actor 的条件零均值；要减少 actor 方差，可使用这里独立的 leave-other-path baseline，或单独证明带完整补偿的 action-conditional critic。后者不包含在本资格中。

这些恒等式要求相应可积性及微分/积分交换；方差比较还需要平方可积。有限 PRNG、浮点概率和 numerical rejection 不会因此自动满足理想分布结论。CV 不保证每个参数组或完整联合梯度的方差下降，也不保证 clip/Adam 后的学习收益。

## 4. 服务成本与 NDU 的差别

当前资格主目标仍是固定硬预算下的 proper risk，cost_weight=0。全部实际 service 与物理耗时均保留，不把多走一步隐藏为免费。

接口另实现固定 λ 的线性 service 项 `R+λ E[C]`，但本资格未启用。C 在 STOP/交付计价时已由离散动作确定，均值梯度使用 `(C_i/K)S_pre_i`；它可能通过未来策略依赖早期 core，因此不能只留 actor。最后媒体 Gaussian 不改变已发生的 service charges，无需给成本乘它的 score。成本 baseline 也仅从其他完整路径求值并 detach。这里没有 physical-clock 的可微概率模型，真实 CPU/wall 时间只测量，不声称求出其全目标梯度。

递归 harmonic NDU 的条件非线性与 `E[terminal proper risk]` 不同；将一条 continuation 代入 reciprocal 或其它非线性函数通常有偏。若进一步优化该 NDU，应使用已经定义的条件子树/有偏界/独立证书接口，重新登记值估计、score 权重与约束目标，不能仅把本文件里的 R 改名。一般非凸 generator 与 policy 的联合全局最优仍未由上述一阶恒等式解决。

## 5. 可执行组件与下一资格

`components.py` 已用 Fraction 双数独立枚举两个参数点、每点 5 个随机停止终端路径及 625 个四粒子世界，完整 raw 与 leave-own-out 梯度逐有理数相等。它明确区分漏 actor、detach generator→actor state、漏随机 STOP、依赖本粒子的错误 baseline 四个反例。另对每个停止前缀用精确积分三次多项式的双点 Gaussian 公式，验证 fixed/transport 与 media score 抵消，区分漏 fixed 显式导数和把 proxy 从 prefix 系数里减去的两个错误。此处没有 Torch、随机样本或神经调用。

`fixed_family.py` 完整枚举原 budget=65/115/190 下的 1/23/247 个合法固定动作字；包括初始 STOP、所有五种内容动作以及合法付费 verify，拒绝相邻重复 verify。选择器要求每个候选都具有完整的同一 FIT case 人口，拒绝成功子集和 TEST 行，按预声明顺序打破并列。这是强固定族的可执行定义，尚未运行其神经 FIT 或确认评价。

新神经资格源将运行 72 个四粒子 case：3 个固定公开输入、3 个预算、每格 8 次独立创新；144 个完整 raw/CV 梯度，actor+generator 共 59 块/978,071 标量，零裁剪、零优化器。另在预先固定的 budget=190、mask=15、replicate=0 上计算一个完整 actor-score 分量梯度，保留全部向量并要求 actor 与 generator 两组路径均非零，总共145次完整 autograd。这一个连接性检查不是新的风险或方差样本。另有 3 组原 shared×3 路径 parity 对照和 2 条付费 verify 结构路径，共 296 条完整路径、1,184 件媒体。core 和 actor 数量由实际选择决定并完整计数，最大分别 501 和 480。最小预算强制 STOP，某些参数无导数路径时保留 None；只有计算协方差时才将其数学嵌入为零，不把 None 改写为已执行的参数路径。

上述固定参数资格、全部有限 fixed-word 的 FIT 选择、真正 policy/generator 更新与新确认质量是不同阶段。本 protocol 没有准许从资格方差或风险结果中挑选 mask、预算、seed、学习率或最佳终点。
