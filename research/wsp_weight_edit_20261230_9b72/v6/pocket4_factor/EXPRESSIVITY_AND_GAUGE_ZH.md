# Laya：真实标量 scorer、因子几何与直接编辑边界

日期：2026-12-30，America/New_York。本记录是固定源码分析、既有 checkpoint
元数据分析和九项标量浮点算术测试。没有重新读取 Pocket4 当前权重，没有
实际模型 forward、训练、候选发布或生产部署。

## 1. 先确认真实电路

HeptaTrader 固定源码为 `51bb798efd594d556bd13e6ba0c64b165986656a`。
其部署检查要求上游 Laya `common.py` Git blob 为
`45b5e2a43d437cb50e4ac41320c4c18181749cda`；本次从固定上游 commit
`a4a8921afebfd852bba0000475cfb6ab737a124c` 取得的文件恰好匹配这个 blob。

真实 scorer 为逐 option-marker 共用的

\[
\operatorname{LayerNorm}(768)\to\operatorname{Linear}(768,768)
\to\operatorname{GELU}\to\operatorname{Linear}(768,1).
\]

七个答案的 logits 来自七个不同 marker 上同一个标量函数的结果。末层
不是具有七个输出行的线性分类器。因此，不能根据“只编辑末层第零行”
推导它只能改变第一类，也不能从 rank-one 参数化推出七分类缺失固定
log-odds 方向。这里末层本来就只有一行。

当前 profile 修改前层第 0–3 行、rank 2；末层全部一个输出行、rank 1。
末层更新可写为 \(u=sba\)，其中 \(a\in\mathbb R^{768}\)，\(b\) 为
标量。源码没有额外 LoRA 缩放，故本例 \(s=1\)。任意 768 维有效更新行
都能用这种分解表示；约束来自范数预算、冻结特征、有限精度及优化过程，
而不是这个标量末层的 rank-one 标签本身。

ACT 分支仍是 ACT/ESCALATE，训练目标为冻结父模型答案是否正确，不能
解释为 BUY/SELL 或 Hepta Neuron 的 Call/Put。它在 256 维隐藏特征中只
使用前 64 列的 rank-one 更新。二分类的有效 log-odds 更新为
\((b_0-b_1)a\)，可覆盖任意这 64 维中的线性方向；它不能补回另外 192
列未获许可的更新。上游以 `logits.detach()` 构造置信度特征，所以 ACT
损失不能沿这条路径反传修正 scorer。这个边界由源码明确规定。

源码依据：[HeptaTrader profile 与 RowLoRA](https://github.com/TrillionniumFoundation/heptatrader/blob/51bb798efd594d556bd13e6ba0c64b165986656a/research/neuron_learning/laya_cell/model.py)、
[ACT 目标与掩码](https://github.com/TrillionniumFoundation/heptatrader/blob/51bb798efd594d556bd13e6ba0c64b165986656a/research/neuron_learning/laya_cell/resident_model.py)、
[固定上游 DecisionModel](https://github.com/NandhaKishorM/laya/blob/a4a8921afebfd852bba0000475cfb6ab737a124c/laya/common.py)。

## 2. 有效权重的 SGD 切向度量

对以有效行 \(u=sba\) 为变量的损失，令 \(g=\nabla_u L\)。链式法则给出

\[
\nabla_a L=sb g,\qquad \nabla_bL=s a^Tg.
\]

使用同一学习率的普通 SGD 更新两个因子，有

\[
u_{new}-u=-\eta\underbrace{s^2(b^2I+aa^T)}_M g
+\eta^2s^3b(a^Tg)g.
\]

这里 \(M\) 是一阶有效更新的切向度量；公式显式保留有限步长二阶项。
当 \(b\ne0\) 且维度大于一时，最小与最大特征值分别为
\(s^2b^2\) 与 \(s^2(b^2+\|a\|^2)\)，所以

\[
\kappa(M)=1+\|a\|^2/b^2.
\]

先前 2026-12-30 10:08:46 纽约时间的只读审计，保留 adapter SHA
`94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，
其中 scorer.3 的 A 范数为 0.3129663226919341、B 绝对值为
0.007111467886716127。由这两个统计量得到 **约 1937.764** 的普通 SGD
切向条件数估计。它说明因子坐标可能非常不均衡，不能据此断言实际
AdamW 训练的条件数、收敛速度、损失或收益。AdamW 的逐坐标预处理、
epsilon、权重衰减、投影和有限步长均改变更新规律。

这次只拥有已审计元数据，没有可读取的实际 A/B 全部 payload。因此
没有据此生成实际候选，也没有把这个诊断说成质量改善。

## 3. 平衡 gauge 的正确最优性范围

对任意 \(c>0\)，实数运算下 \(a'=ca,b'=b/c\) 保持 \(u\) 不变。
因子 Frobenius 平方和为

\[
F(c)=c^2\|a\|^2+b^2/c^2.
\]

在两因子均非零时，其最小值位于
\(c^2=|b|/\|a\|\)，使 \(\|a'\|=|b'|=\sqrt{|b|\|a\|}\)，
最小平方和为 \(2|b|\|a\|\)。这时普通 SGD 的切向条件数为 2。
**这只是最小因子 Frobenius 范数的 gauge，不是全局最小条件数 gauge。**
因为

\[
\kappa(M_c)=1+c^4\|a\|^2/b^2\to1\quad(c\to0),
\]

但此时 B 无界增长，整体步长尺度和数值范围也随之改变。不能只追求
条件数更小而忽略这些代价。元数据给出的平衡因子范数约为 0.0471768；
这只是实数坐标建议，不能证明 FP32 重新分解保持原参数乘积。

若 B=0 或 A=0，乘法 gauge 不会解除退化；把两因子同时归零还会让
全部一阶导数为零。自动平衡应拒绝这些情况，除非有单独声明的零更新
处理协议。初始化、学习率变化与新的训练候选必须独立计账。

## 4. 2 的幂缩放：参数精确不等于前向精确

源码型审计器 `gauge_audit.py` 检查
\(A'=2^kA,B'=2^{-k}B\)。它拒绝非 F32 形状、非有限词、溢出、下溢
失位、非法指数和不能逐位 roundtrip 的转换，并用 `Fraction` 核验
每个有效行乘积在实数域完全相同。它只接收内存字节，不读取 checkpoint，
不写候选文件，并始终返回“factorized floating inference equivalence:
UNPROVED”。

即使每个参数都能精确有限缩放，嵌套 FP32 前向仍可能不同：

* 下溢反例：A=2^-149、B=2^100、x=1/2，k=1。原内部乘法得到
  2^-150，最近偶数舍入为零；缩放后的内部乘法得到可表示的 2^-149。
  原最终输出为零，新输出为 2^-50。两边有效 BA 的实数乘积完全相同。
* 溢出反例：A=B=1、x=F32_MAX，k=1。所有缩放参数有限且精确，
  但新中间结果为 2*x 并溢出，最终输出变为无穷。

这两个反例以及参数拒绝、signed zero、普通有限工作负载、输入字节
保持等共 **九项新标量算术测试已实际通过**。它们不是模型 forward，
也没有复跑 F64 原有九项单元测试。FP64 可精确容纳两个有限 FP32 值的
实数乘积，测试再按 FP32 打包得到单次 IEEE 舍入，因此能够独立展示
上述极小标量反例。

实际推理资格还需要约束输入、所有乘法/累加中间量、舍入与 flush 模式、
GEMM 实现和执行路径。一次冻结工作负载的逐位前向对比只证明该工作负载；
“对所有输入不变”需要相应逐操作证明。不能从参数乘积不变跳过这一层。

## 5. 优化器状态不能按原样继续

换坐标后梯度变为 \(g'_a=g_a/c,g'_b=cg_b\)。若只变权重而保留原
AdamW moments，状态的坐标含义立即不一致。即便一阶 moment 按上述比例、
二阶 moment 按比例平方变换，固定 epsilon、逐组学习率、衰减与投影仍
不自动产生同一有效训练轨迹。

因此当前可审查路径应声明 inference-only，或从已验证候选开启明确的
stateless-fresh 训练对照。重置优化器会产生新的训练轨迹，必须登记为
新 arm，不能称为原请求恢复或无差别 continuation。没有为旧优化器状态
实施迁移，没有修改生产 hold 或训练 profile。

## 6. 可减少无效重训的下一步

冻结 scorer.1 后，每个样本的每个选项有固定隐藏向量 \(\phi_{ik}\)。
直接编辑末层有效行时，logit 为 \((w+\Delta w)^T\phi_{ik}+b\)。共同
标量 bias 在 softmax 中严格抵消，末层可在这个固定特征库上优化，避免
每次重复执行冻结 encoder。带 \(\lambda\|\Delta w\|^2/2\) 的真实
交叉熵对有效行是强凸问题；Gram/ridge 则是可解析求解但目标不同的代理。
若使用 Newton，必须承认其使用解析梯度/Hessian，不能称为完全无导数。

令 V 为所有 \(\phi_{ik}-\phi_{i0}\) 张成的空间。数据损失只依赖
\(P_V\Delta w\)，正则化最优解没有额外正交分量。因此精确问题的
有效维度至多 \(\min(768,N(K-1))\)。32 条独立行、7 个选项时上界为
192，不能据此假设当前 65 维 HIA LDL 内核已经覆盖完整 Laya 问题。

这给出有意义的首个 blocker 检查：在同一冻结特征上估计中心化设计的
秩、查看同特征异标签冲突，区分可由末层修复的校准误差与冻结表示缺失。
同一特征表示的不同标签无法靠任何末层权重编辑分离。现有元数据不包含
这些逐样本特征，所以该检验和实际收益对比仍未执行。

候选必须继续受原 profile 的有效权重范数、数据身份、父模型身份和
前向窗口约束，并与同一数据、同一目标的传统训练及零/常量基线比较。
目前的贡献是明确正确优化坐标、建立 gauge 拒绝条件并消除错误容量归因，
不是声称 Pocket4 的表示或收益 blocker 已闭合。
