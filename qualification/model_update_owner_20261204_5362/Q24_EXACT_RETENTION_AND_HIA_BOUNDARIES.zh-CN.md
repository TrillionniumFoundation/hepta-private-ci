# Q24 精确保留、递推量化与 HIA 行核边界

本文件是本轮审计的新增推导与原件分析，不冒充临时环境重建前丢失的旧计算/通信报告。配套 Python 程序只使用精确整数、Fraction 和保留 HIA IR 的模型解释器；没有 native HIA、Rust 执行、训练或性能基准。

## 1. 新增且实际执行的检查

原 HIA candidate 完整 62,490 字节已分页只读取回，SHA256 为 **63c158690f57842b5a0474961ba0f03a73ea0fee00903a24899e6a1de4774c80**。artifact ID 是 a-50731321da7948d4a1380b7e37587d99，URI 是服务原发出的 hia://artifacts/db6b7abbf96e45b99a8d5deb93ccd7e2。这是原件取回，没有重发原来结局 UNKNOWN 的 native emit。

配套程序实际完成 row2 的 2,401 组边界笛卡尔截面、固定权重 row64 的 260 组完整向量、18 次越界 operand 的模型 trap，以及宽度 1、2、64、511、512、4096 的整数分解检查。程序还核对正、负、零输出的量化区间两端及相邻外点，并构造下面两项精确反例/可行解。

首次 Python witness 墙钟约 0.270 秒，CPU 约 0.253 秒；独审后增加最近值舍入反例的 v2 原始时间另见结果 JSON。计时只说明数学检查很小，不是任何训练或 native 性能比较。结果 JSON 记录脚本 SHA，程序固定随机 seed；全域结论来自下述代数，不来自样本数量。

## 2. 实际 Cell 的 Q24 算术

CellHeadV1::evaluate 的每一输出行先以 i128 计算：

\[
S=b_qQ+\sum_{j=1}^{d}w_{q,j}x_{q,j},\quad
Q=2^{24},\quad y_q=\operatorname{trunc}_0(S/Q).
\]

这里是最后一次朝零截断，不是向下取整，也不是逐乘法截断。合法输入特征、参数、bias 的绝对值至多 \(B=8Q=2^{27}\)，head 最大输入宽度为 4096。完整 Cell 还核 encoder、generation、Cell membership、宽度，最后要求所有输出落在 \([-B,B]\)，uncertainty 非负，才形成完整 action digest。

依据是本次实际读取的固定源码：[Cell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4/codex-rs/hepta-neuron/src/cell_head.rs)、[SharedEncoder 输入与实际输出边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4/codex-rs/hepta-neuron/src/shared_encoder.rs)。

### 2.1 量化后仍严格成立的保留条件

把一个保留输入写成增广整数向量 \(c_q=(x_{q,1},\ldots,x_{q,d},Q)^\top\)。若量化后的整数参数变化满足：

\[
\Delta\theta_q^\top c_q=0,
\]

则原始累加器 S 完全不变，最终输出也完全不变。对所有输出行、所有保留锚点列组成的矩阵 \(C_q\)，充分条件是：

\[
\Delta W_qC_q=0.
\]

关键是**整数更新本身**满足等式。先在实数 nullspace 求解，再逐系数量化，通常不会保持它。可实施路线是从完整授权锚点矩阵获得整数核基，在参数界和更新预算内搜索，再用原 kernel、原训练/retention 分区和每 source 判据验证所有候选。整数核可能需要较大的系数，不能保证总有非零可行更新。

这里保留的是指定输入上的数值输出，不是整个 head、generation、artifact 或 action digest 的身份。参数改变后，新 artifact 和其权限仍须按原协议重新绑定；不能把数值相同的输出改写为旧身份。

这个充分条件可能过强。保持输出 k 的原始整数累加器区间为：

| k | S 的允许区间，两端包含 |
|---|---|
| \(k>0\) | \([kQ,(k+1)Q-1]\) |
| \(k=0\) | \([-Q+1,Q-1]\) |
| \(k<0\) | \([(k-1)Q+1,kQ]\) |

所以 \(\Delta S\ne0\) 仍可能保持输出。满秩实数锚点排除的是非零“累加器完全不变”更新，不是所有 Q24 输出保持更新。利用这些区间会形成带参数界的整数优化，当前闭式 ridge 不自动解决它。

### 2.2 一个精确整数可行解

父模型两条 action 行是：

\[
f_0(x)=-\tfrac34x+\tfrac34,\qquad
f_1(x)=\tfrac34x+\tfrac14.
\]

训练为三次 \(x=-1/2\) 标注 action 1、三次 \(x=1/2\) 标注 action 0，ridge 系数为 2。来源 A retention 是 \(x=0\)、action 0；来源 B 是 \(x=1\)、action 0。

固定 A 的输出，选择 \(g_0(x)=3/4,\ g_1(x)=1/4\)。两条 delta 的 bias 都是零，在 A 的增广整数锚点上严格零内积；所有参数都能由 Q24 精确表示。实际整数公式得到：

| 指标 | 父模型 | 候选 |
|---|---:|---:|
| 六行训练 action SSE | \(159/16\) | \(15/4\) |
| 来源 A retention SSE | \(1/8\) | \(1/8\) |
| 来源 B retention SSE | \(2\) | \(1/8\) |
| 训练 SSE + 原父参数 ridge 代价 | \(159/16\) | \(6\) |

这个固定 bias 子问题的 \(H_{slope,slope}=7/2\)，两行 RHS 为 \(\pm21/8\)，故最优 slope delta 恰为 \(\pm3/4\)，属于 Q24 整数格。

因此某条候选插值线被 strict retention 拒绝，不意味着整个参数空间没有可行改进。来源 B 的改善必须实际重放验证，不能从只保护 A 推出。此例也不保证未知用户分布、冲突标签或任意保留任务下的改进。

## 3. 递推闭式更新与量化不是可交换操作

固定特征、固定先验 \(W_0\)、固定 \(\lambda>0\) 的目标是：

\[
\min_W\sum_i\|y_i-Wz_i\|_2^2+\lambda\|W-W_0\|_F^2.
\]

设 \(P_n=(\lambda I+\sum_{i\le n}z_iz_i^\top)^{-1}\)，精确递推为：

\[
v=P_nz,\quad c=1+z^\top v,\quad
P_{n+1}=P_n-vv^\top/c,
\]
\[
W_{n+1}=W_n+(y-W_nz)v^\top/c.
\]

精确实数算术、同一先验和同一数据下，它与一次性求解相同。重新把上一轮量化结果当新先验，或在递推中丢掉量化残差，会改变问题。

一个标量、两行就足以反驳采用朝零状态冻结时的逐步 Q24 等价性：

- \(\lambda=1,\ W_0=0,\ z_1=z_2=1\)。
- \(y_{1,q}=3,\ y_{2,q}=0\)，即 \(y_1=3/Q\)。
- 第一步 \(W_1Q=3/2\)，先朝零量化得到 1。
- 用这个已量化值递推第二步，最后 Q24 结果是 0。
- 两行直接求解再量化，\(W_2Q=(3+0)/3=1\)。

必须区分推理与参数冻结：当前 ridge 系数使用 f64::round，即最近值、恰半值时远离零；它不同于推理最终除法的朝零截断。[当前参数冻结源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4/codex-rs/hepta-neuron/src/cell_head_ridge.rs)。上一组数值不能被冒称当前系数冻结策略的同一反例。

对当前最近值策略，取相同先验和 z，但令 y1_q=1、y2_q=0。第一步的半单位最近舍入为 1；第二步从该整数状态得到 2/3 单位，最近舍入仍为 1；一次性求解则是 1/3 单位，最近舍入为 0。v2 脚本另以 Fraction 精确验证了这组数值。

两组都是通用实值/合法 value 目标的标量 ridge，可嵌入零 feature 的 bias 子问题，不把这些微小 value 冒称 one-hot action target。它们也不意味着现有生产实现已有 RLS 或存在该漏洞，而是未来递推快路径的具体设计约束。在线快路径应保留 sufficient statistics、保留高精度固定先验状态并定期重新求解，或者以独立近似 profile 明确误差和 retention 验收。

## 4. 保留 HIA candidate 的实际接口限制

### 4.1 row64 的权重是常量

原件中 row2 接收 \(x_0,w_0,x_1,w_1,b\) 五个参数；row64 只有 65 个参数，即 64 个 feature 和 bias。其 64 个 weight 都是 IR 常量，绝对值之和为 **2,365,587,484 个 Q24 单位**。

因此此 artifact 不能直接接收任意新训练出的 64 个 weight。在线改权重需要重新 specialization/codegen，或另设计动态权重 ABI。这只是此 candidate 的限制，不是 HIA 语言不支持动态权重；row2 已接受标量 weight。

性能比较必须对齐 specialization：固定权重 HIA 对比同样固定权重、同样可优化的 Rust/C；动态权重则两边都传动态权重。不能用常量折叠优势冒充通用训练速度优势。

### 4.2 行算术返回值不是完整 Cell 接受结果

这两个 export 检查 operand 边界，但返回前不执行完整 Cell 的输出范围和 uncertainty 检查。模型解释器对合法 operands 给出：

| 输入 | 行核返回 | Cell 的绝对输出上界 |
|---|---:|---:|
| row2：两对 \(x=w=8Q\)，bias \(=8Q\) | 2,281,701,376，即 \(136Q\) | 134,217,728 |
| row64：每个 x 按对应 weight 符号取 \(8Q\)，bias \(=8Q\) | 19,058,917,600 | 134,217,728 |

完整 Rust Cell 应拒绝这些输出，行核返回原算术值本身可以合法。直接以行核替换完整 Cell 函数则会改变协议语义。宿主必须继续检查原 encoder/generation/Cell/width/参数身份、输出界、uncertainty、abstain 和 action digest。

验收必须比较成功值与拒绝集合。这里是 IR 模型解释与原源码分支的比较，不冒充尚未取得的 native codegen 正确性。

## 5. 可覆盖 4096 宽度的 i64 分解

对 \(p_j=w_{q,j}x_{q,j}\)，取：

\[
q_j=\lfloor p_j/Q\rfloor,\quad r_j=p_j-q_jQ,\quad0\le r_j<Q.
\]

令：

\[
F=b_q+\sum_jq_j+\lfloor(\sum_jr_j)/Q\rfloor,\quad
R=(\sum_jr_j)\bmod Q.
\]

则精确的朝零结果是：

\[
\operatorname{trunc}_0(S/Q)=F+\mathbf1[F<0\land R\ne0].
\]

负非整除数必须做最后的朝零修正。仅 arithmetic shift 会返回 floor。

在 \(d\le4096\) 和上述 B 界下，单乘积绝对值至多 \(2^{54}\)；carry 前 quotient sum 绝对值至多 **4,398,180,728,832**；residue sum 至多 **68,719,472,640**。全部可放入 i64，因此此受限域内可以不用宽整数而保持行算术精确等价。

这是等价证明，不是性能证明。shift/mask/两条累加链可能比优化过的 i128 更慢；调用和边界检查开销也必须计入。现有生产 kernel 没有被本推导直接替换。

若只用单一 i64 累加器，包含最大 bias 时对所有合法输入安全的最大宽度是 511：

\[
511B^2+BQ=9,207,609,438,158,979,072<2^{63}-1,
\]
\[
512B^2+BQ=9,225,623,836,668,461,056>2^{63}-1.
\]

当前 Cell 允许 4096 宽度，不能机械地把 i128 改为 i64。另一个可测候选是有界 block raw-dot，再以宽整数聚合；每 block 必须返回未量化原始和，不能各自截断后相加。

## 6. 对去掉 BP 和训练时间优势的含义

固定特征的线性 Cell head 局部 ridge 问题可以去掉迭代梯度，前提是目标、先验、数据和约束一致。当前 solver 使用 Cholesky，另外对所有单位列求解，检查 condition 与 inverse residual，仍包含 \(O(p^3)\) 工作：[实际 solver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4/codex-rs/hepta-neuron/src/cell_head_ridge_solver.rs)。

合理的短实验必须分别计量授权/特征、统计量及跨 source 检查、求解/condition 诊断、Q24 与 retention 重放、持久化/冷验证/采用/独立评估，以及 HIA specialization 的编译和参数更新重编译。它们可能是不同瓶颈。

闭式 head 更新不会自动训练共享 encoder、产生任意新 token、解决长程信用分配或 transformer 多层非凸组合。近期参数编辑工作有价值，但写入更新闭式，不意味着生成编辑目标、优化潜变量或搜索 proposal 完全不用梯度。参考原始材料：[WSP](https://rikiyat.github.io/blog/weight-space-programming/)、[Exploring WSP](https://arxiv.org/abs/2611.09382)、[WeightCode v2](https://arxiv.org/html/2611.25476v2)、[FedAlphaEdit](https://arxiv.org/abs/2610.11033)。

下一步应对独立命名的有界候选采用相同原数据、成功值、拒绝语义与完整成本口径做短 native 对照。原 HIA emit UNKNOWN 仍保持 UNKNOWN，不能由本模型解释器成功或重发同一逻辑消除。
