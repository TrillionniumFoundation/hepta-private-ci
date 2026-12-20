# 连续时间训练伴随：假设表与结论依赖

本表属于 ndu_continuous_training_adjoint_v1。它限定哪些命题已由附录推导，哪些只是将该模型用于项目时必须另行证明的准入。没有运行案例、模型、源码或数学程序。

## 1. 统一记号

- B：物理过程的标准 Brownian/innovation；W=delta V：参数敏感度函数，二者不是同一对象。
- theta_epsilon=theta+epsilon e：同一参数排列中的一个合法方向。边界参数可以只有单侧可行方向；不据此声称双侧可微。
- delta b、delta sigma、delta r、delta nu、delta R、delta g：在固定时间、当前状态和固定 mark 下的方向变分。
- I=[l,u]，D=u-l，alpha≥0，beta、eta≥0 为固定 profile。
- F_h(y)=y+h(beta y+eta y³)；A=sigma sigma^T 仅含连续 diffusion covariance。
- nu(t,x,dz)dt：基准可预测 jump compensator；w=1-2 alpha[V(t,R)-V(t,x)]；Q：线性化伴随的分析测度。

## 2. 核心假设与用途

| 编号 | 精确要求 | 支撑结论 | 未满足时的边界 |
|---|---|---|---|
| A01 公开信息 | 固定真实 F^pub；actor 对其可预测；输入、状态和 public feedback 的可访问性真实；额外噪声表示不扩大 actor 信息 | 条件期望、策略可实现性与 kernel 的语义 | 把 target/latent 标记加入控制会换问题；不能用所写 PDE 证明原 actor |
| A02 充分状态/同坐标 | 同一状态空间、同一坐标对所有邻近 theta 有效；当前状态是公开 kernel 的充分 Markov 表示；离散 mode 独立索引 | Markov PDE、theta 微分、encoder 外层链 | encoder 输出仅是特征并不证明充分；状态维度/语义改变需额外识别 |
| A03 物理过程 | 真实 Markov kernel 有给定 Itô 表示且有限时域不爆炸；标准 Brownian 协方差或已在 sigma 中白化；无边界时用 R^d/周期域，边界另给条件 | 物理条件矩、Girsanov 基准、Feynman–Kac 路径 | 未建立真实 transition 的 diffusion 近似时，本附录只是条件模型 |
| A04 平滑测试 | phi∈C^{1,2}；phi、时间导数、梯度、Hessian 有界；系数及这些量具足够局部一致连续性 | E 和 Var 的 o(h) 展开 | 不给 O(h²)；仅均值/covariance 条件不能消去偏斜/稀有跳残差 |
| A05 控制一致性 | 若取 sup，动作家族上的 h^{-1} remainder→0 局部一致；共同合法值域与 rate 门 | sup 的局部一致性残差 | 逐个 action 点态成立不够；没有自动控制收敛定理 |
| A06 值域/偏好 | 所有后继、reset 和 terminal 值在同一 I；l≤0≤u；2 alpha D≤1；beta、eta 固定非负且不依 theta/control | 单步单调，w≥0，discount c≥0 | w<0 时无正 jump kernel；不得 abs/clamp。改变 alpha 是新 profile |
| A07 RHS/rate | 每节点真实 h*r+CE∈F_h(I)；可用 uniform rate 区间保证；r 对当前分支结果确定且有界 | 合法逆根与共同域 | 均值化随机 edge reward 会漏方差/covariance；超界不裁剪 |
| A08 非线性解族 | 在参考 theta 的邻域/合法方向上，V_theta 为有界经典解；V、grad V、Hess V 具有所需统一界 | 将 PDE 作为可微对象 | 本文没有证明这族解存在或有 viscosity 唯一性 |
| A09 参数可微 | 差商收敛足以交换时间/空间导数和积分；coefficients、terminal 的方向导数有统一界或可积支配 | W=delta V 满足线性化方程 | 仅写出线性 PDE 不能反证可微解族存在；不可微 codec/partition 不自动涵盖 |
| A10 连续风险 tilt | zeta=-2 alpha sigma^T grad V 可预测且统一有界，T有限 | Brownian密度真 martingale，Q与P等价；风险 drift | 只有形式 exponential 不足；未作无限时域结论，不需要 A逆矩阵 |
| A11 有限 jump | nu 是基准可预测 compensator，nu(Z)逐时统一≤Lambda；简单 marked point process、连续时间 compensator；R及积分随局部状态/时间具一致性所需连续性 | 有限 jump 一阶均值/方差，至少两 jump 概率O(h²) | 无限 activity、补偿小跳截断或可预测原子时刻需新推导 |
| A12 Jump微分 | 固定 mark 空间；R_theta 在 V 光滑的像上可微，delta R 有界；nu_theta 的差商在 TV 中收敛为有限 signed delta nu；统一支配 | moving map 与 measure source 的交换微分 | 移动Dirac一般无TV导数；放入R而非同时写delta nu，避免双计 |
| A13 零强度 | 0≤w≤B_w、zeta有界、nu总强度有界；w可预测 | L²证明、Q≪P、Q-a.s.补偿w nu | w=0 时不宣称等价，不逐点除L，不重新归一marks |
| A14 正强度 | 若需等价，则可用 w≥epsilon>0 且上界有限的充分条件 | Q与P等价 | 零w路径若P概率正则等价失败；正下界是充分条件，不声称必要 |
| A15 Source可积 | delta r、delta b、delta A、delta R、delta nu、delta g在上述界下使s_delta+s_delta,J有界；W有界经典、局部化可去 | Feynman–Kac与正占用；线性有界经典解唯一性 | 不推出非线性PDE存在；若仅弱解需另述相应定理 |
| A16 Boundary | 固定first-passage/terminal/reset边界有自己的物理关系；停止可积、reset非爆炸；theta变边界另有shape/active-set条件 | 如使用stopped Feynman–Kac的边界版本 | 内点PDE与有限Poisson跳不解决首达/自由边界 |
| A17 类嵌入 | 原theta的全部实际kernel/反馈确嵌入同一个受控kernel/A | 任意feedback sup可称控制类放宽 | theta改变generator而无共同嵌入时，不连带得到任何上界关系 |

## 3. 从假设到结论的精确层级

### 层一：测试函数 local consistency

A01–A07，以及 jump 情形的 A11，给附录的一步 o(h) 残差。可先只讨论给定物理 kernel 的测试函数，不需要假定 V 已存在。这里没有得到迭代方案、最优策略或训练收敛。

### 层二：固定 policy 线性化

在层一模型之外，明确加入 A08–A09、A12，才可把 W 识别为真实的方向导数。否则线性 PDE 只是一个有意义的候选敏感度，不是可微性的证明。

共同 theta 的各个角色必须同时纳入：policy 改变 law；flow/decoder 改变 state/terminal；encoder 改变初值；rate 变化单列。不能在各节点独立求最优后拼出一个未证可实现的 neural 参数。

### 层三：分析测度与伴随占用

A10、A13、A15 支撑有限时域正占用表示；A14 仅在声称双向等价时添加。jump 为零的边界不是数学失败：分析测度可以绝对连续但不等价。该测度不是实际输出分布，不能取代原 quality/heldout 门。

### 层四：未证明的全局结果

viscosity 比较、非线性存在/唯一性、动态规划、稳定离散方案、多步梯度一致收敛、参数优化收敛、基础 encoder 训练及 HIA 实现，均不属于上述三层的自动推论。A17只是控制类包含关系，不把共享theta优化变为逐点最大化。

## 4. 两个容易混淆的 measure 导数

nu_theta 已在固定 marks 上变化时，delta nu 是该 mark intensity 的导数。R_theta 的运动则进入 grad V(R)·delta R。若直接把 nu 定义为 post-state law并令R恒等，运动可以全部表现为该law的广义导数；但它往往不属于这里要求的有限 signed TV 导数。不能混用两种表示。

例如一个点质量的位置随 theta 移动：其弱作用于光滑测试函数可以有导数，但不同位置的Dirac在TV距离上并不趋近。因此本附录采用固定 mark、moving R 的表示来处理这个常见情形。源项中不需要 delta nu/nu；在零基准强度处，score-function比值法也并非无条件可用。

## 5. 当前工程事实与本附录假设的关系

当前固定图 finite-DAG adjoint、三Jacobian bridge 和实际 full-theta one-step 实验属于离散对象。它们提供局部计算图与真实媒体验收记录，不证明 A02/A03/A05/A08/A09 已经在连续时间全模型上成立。

实际公开分组随 generator 改变时，fixed GraphSpec 的导数只对应冻结的代理图；codec/F32/allocator 的跳变仍按真实重生成门验收。signed 扩展保证负值定义的数学条件，不会修复质量不满足或追认候选选择。

本附录保留所有历史状态；没有新增实验输入、预算、PROCESS 或启动请求。
