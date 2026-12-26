# 两个固定 hinge LP 的单次有理策略构造与预算修复

本文补充已独立审阅的 `TERMINAL_DEFECT_BOUNDS_AND_LP_DESIGN.zh.md`（SHA256 `5932538412a37a4e9f8ca01d246f54b615ec24e2c791ba674eac9e64eb27faca`）。此前潜势诊断及五处残差完全保留。本协议仍只研究第一源世界、两个已曝光 law、共同可观测 state+精确累计 fee 的 Markov 策略；不添加 law 标签、隐藏回合记忆或历史展开。eta 固定为 (1,1)，两个 LP 的目标是相对各 law 自己的根 SUBMIT_0 基线的最小固定 hinge 增益。

## 1. 求解与精确证据的边界

U11 和 L11 各有 1453 个 primary 占用变量 x、15 个终端组成变量 z、一个自由目标变量 tau；401 个等式和 39 个不等式。保留全 437 条原边和五个严格非零 Fraction 残差。两套独立终端后验分别生成系数，不能用非终端势移植收益分布。

U11 是所有满足固定 hinge 预算的共同策略的外放松。L11 在 secondary mean、hinge 风险、共同增益中分别收紧 2D、40D、12D，calls 不收紧。这个证明适用于精确可行点，不会使一个浮点求解结果自动可行。本实现采用一次数值 L11 输出构造一个合法策略，再在原两 law 上验收。它不恢复精确 LP basis，也不宣称构造后的策略达到 L11 浮点目标。

两个浮点求解固定使用 `scipy.optimize.linprog(method="highs-ds")`，固定容差、单线程和时限。数值矩阵由原 Fraction 转成 binary64，HiGHS 可能忽略很小的系数；这只能影响提议质量。严格上界用原 Fraction 矩阵核验，候选预算用原 law 的 Fraction 概率核验，不采用数值 residual 容差。

在求解前，用已有根 SUBMIT_0 占用（x(0,4)=1，其他 x/z/tau=0）精确核两个矩阵的全部 880 个等式或不等式。这是已有基线的矩阵恒等检查，既不是第三个 LP，也不是新候选或图分布计算。

## 2. U11 对偶的预声明修复

primal 最大化 tau，x/z 非负而 tau 自由。SciPy 返回最小化 -tau 的 marginals，因此先取反并将其每个有限 binary64 值精确转成 Fraction。等式 dual y 可任意符号；不等式 dual w 取 `max(-marginal,0)`。

两个 gain 不等式是唯一含 tau 的行。将其非负权重除以两者之和；若和为零，固定取 (1/2,1/2)。这只构造证书，不更改候选。随后自由 tau 列严格满足 w0+w1=1。

用原矩阵计算所有 1469 列的 `A_eq^T y + A_ub^T w`。令 r 为 1468 个非负列最负 slack 的相反数与零的较大者。向已证明的 `sum(x,z)<=8` 行 dual 加 r，再完整核验一遍所有列。非负列必须均不小于 0，tau 列必须严格等于 1。证书的上界为 `b_eq^T y+b_ub^T w`，质量行修复增加 8r。单次证书核验最多 2938 个列计算，不对 gain 权重做搜索。

该质量行有严格依据：所有动作使 tick 增一或终止，所以每条路径最多七次动作；五个缺陷父节点互不相同且同为 tick5，故缺陷事件互斥、sum z=sum t<=1。此行覆盖 x 和新增 z，不能把旧的 x-only call 行用于 z 修复。tau 自由条件单独满足，不能由质量行修补。

若没有有限且完整的数值 marginals，保留既有 primary 全 eta 上界的 Q64 上端减去 primary 根基线 J：`76318651300390019/2^64-B_primary`。共同 min gain 不超过 primary gain，因此它是有效继承上界。若本次 U11 exact dual 更紧，取两者较小者；任何小于已证可行零增益的上界视为实现错误，停止而不改结果。

## 3. 唯一 u32 提议的构造

只有 L11 返回 status=0、success=true、完整有限解向量时，才构造一个策略。每个节点使用其合法 action 的 x 提议，不使用 law 标签、z 或验收结果。将 binary64 x 精确转成 Fraction，负值取零。这个截断只定义策略，不证明原 LP primal 可行。

若整行质量为零，固定 SUBMIT_0（action 4）概率为 1。该动作在全部原节点合法。否则归一化为 p_a，令 Q=2^32，先取 k_a=floor(Q p_a)，将剩余整数质量依小数余数降序、action ID 升序分配。由于 sum Qp_a=Q，剩余个数严格小于该行合法动作数，最终 k_a 非负且和为 Q。导出的概率是精确 k_a/Q，零概率项省略。

这个规则没有 seed、候选池或验证后调整。完整 396 行 policy 身份和所引用的 Fraction 字典在第一次 PMF 计算前持久保存。随后在原 primary 和 secondary 图上各执行一次精确概率传播，共两次。它们使用同一个 policy 字节，不各自拟合或重新选行。

## 4. 根 SUBMIT_0 的闭式预算修复

设 q0 是根立即 SUBMIT_0 的已有基线，pi 是上述唯一提议。各 law 自己的 q0 指标分别为 m_b、F_b、N_b，其中 F_b=CVaR_b=1，N_b=1；源输入先证明其 mean、风险和 calls 满足原 E6 三预算。基线不是显式 STOP action 0。

考虑 P_lambda=(1-lambda)P_q0+lambda P_pi，0<=lambda<=1。它可由同一个无隐藏记忆的 Markov 策略实现：只将根动作概率改为 `lambda*pi(root,a)+(1-lambda)*1{a=4}`，其余所有行保持。因为 q0 在根终止，没有 q0 的后续隐状态需要区分。这个性质不能推广到任意两个有持续状态的 Markov policy 混合。

对于每个 law，mean、固定 eta=1 hinge 和 calls 随 lambda 线性：

`m(lambda)=m_b+lambda*(m_pi-m_b)`，

`F(lambda)=F_b+lambda*(F_pi-F_b)`，

`N(lambda)=N_b+lambda*(N_pi-N_b)`。

令原预算为 m>=M、F<=R、N<=C。只在提议相对基线向违反方向移动时加入上界：

* m_pi<m_b 时，lambda <= (m_b-M)/(m_b-m_pi)。
* F_pi>F_b 时，lambda <= (R-F_b)/(F_pi-F_b)。
* N_pi>N_b 时，lambda <= (C-N_b)/(N_pi-N_b)。

所有分子由基线可行性非负。两个 law 的全部上界与 1 取最小，即唯一的最大预算安全 lambda。完整计算使用 Fraction，不设 epsilon、不做网格或二分、不按收益符号重新选择 lambda。若没有激活上界则取 1；若任一上界为 0 则取 0。

最终两 law 分布直接由各自已算 PMF 和 q0 原终端原子做两次精确字典混合，不再次传播图。对混合分布重新精确计算真 CVaR，并验证线性 mean/hinge/calls 恒等式。最终三预算以及真 CVaR<=hinge 必须成立。

lambda 可以是任意有理数。初始提议为 u32 行概率，不代表最终根也能只用一个 u32 比较器实现；本轮没有原生采样实现、159 权重可实现性或实际随机源独立性结论。

## 5. 预算修复不会修复负的共同增益

在根基线 eta=1 恰为 CVaR 优化值，因此各 law 固定 hinge gain 满足

`G_i(lambda)=lambda*[m_pi-F_pi/4-N_pi/100-B_i]`。

正 lambda 不会改变负增益符号，lambda=0 只回到零。报告保存原提议及修复后候选，即使二者没有正共同收益。没有第二个候选、改 seed、改量化位宽或验证后续行搜索。

固定 eta 子问题的可行下界是 `max(0,min_i G_i(lambda))`。这里的零来自已有可行 q0，不是把失败候选改成成功。实际 CVaR 的 J 也单列，但它可能高于固定 hinge J，不能将它与 U11 固定 hinge 上界直接相减宣称 gap。固定 hinge lower 必须不超过严格 upper，否则视为矛盾并停止。

## 6. 次数、失败与适用范围

一次实验最多两个数值 LP、一个 u32 提议、两次原 law 图 PMF、一次闭式 root lambda、两次解析 PMF 混合。另有两份已有 E6 PMF 解码、两份已有根终端原子计算和 880 个基线矩阵检查。原 law 条件后验/边的重新解码是输入绑定；不重新生成 closure，不运行旧 potential 搜索或旧 276 eta LP。

每次数值 dispatch 前保存 intent；source、protocol、输入完整身份在运行前验证。分阶段输出使用独立文件并 fsync。求解异常、超时、过大 Fraction 或工件空间不足均保留已完成输出，不自动重试。所有 stage 受总 120/125 CPU 秒、180 wall 秒、单 CPU、1 GiB 地址空间及 128 MiB 工件限制。求解的每次 time limit 为 30 秒；外部 durable supervisor 另设限。

两个 law 都已曝光，本轮是源图上的精确有限模型推导与计算，不是独立 holdout，不估计真实市场 law 身份或混合权重。state+fee 表策略不能自动迁移到新 world，更不能视作真实 checkpoint 的模型能力提升。既有 K32、159 参数、PMF 与原实验结果保持原字节；本轮不进行 checkpoint 写入、native adoption 或交易。
