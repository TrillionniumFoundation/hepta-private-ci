# 有序公开输入直接进入内容初值：独立生成 profile

## 1. 本次修改解决什么

原 sampled generator 的文本内容编码为 embedding 的均值。其 `full_public` 控制器能观察完整词序，但内容核主要通过选择的有限动作接收这部分信息。`ACTION_CHANNEL_ENCODER_BOTTLENECK.zh-CN.md` 已给出在内容初态相同、输入只能通过动作进入后续生成时的信息上界。只扩大控制器观察范围并没有移除这个结构限制。

新增 `ordered_public_initial_v1.py` 构造一个独立的初值 profile。它保留原 sampled 内容转移和 decoder，把完整公开输入额外接到内容初始 context。既有研究的源码、episode、ancestor 身份、优化器与冻结协议不变；新 wrapper 有自己的状态 schema 和 checkpoint 参数名。它不作为旧资格的替代实现，也不宣称兼容旧执行状态。

本次目标是一个可审查、可训练的最小初态改动。它不是长序列 attention 实现，不是完整大模型架构，也没有证明有限宽 context 是任意输入的充分统计量。

## 2. 明确的初值映射

设原 encoder 输出为 (c_0^{old}(o))。使用原 V3 的完整公开 feature 构造 (F(o))：图像及 mask、声音及 mask、视频及 mask 按原位置展开，文本使用每个位置的 128 类 one-hot，超过实际长度的预留位置填零，另外保留长度。输入 schema 不接受 target、source id、member id、效用或评分。

在当前 width32、token_limit16、四帧 16×16 视频的有限任务上，(F) 的维数是 11,777；12,120 是完整 actor observation 的宽度，不能混用。新映射为

\[
c_0(o)=c_0^{old}(o)+\eta\tanh(WF(o)+b),\qquad \eta=1/4.
\]

随后以这个 (c_0) 同时设置 context、shared、原 `initial_slots(c_0)` 和原 `core.initial_state(content=c_0)`。公开输入原件仍保留在内层 state 中；后续内容动作继续读取这个新 context。因此新增通路不经过动作选择。

构造时 (W=b=0)。在实数公式上，新初始值还原为原值，并且在零点

\[
\frac{\partial c_{0,j}}{\partial W_{jk}}=\eta F_k(o),\qquad
\frac{\partial c_{0,j}}{\partial b_j}=\eta.
\]

这让 adapter 可以从零初始化学习。浮点 signed-zero 位模式可能变化；不能把实数恒等式说成对所有输入的逐字节等价。新资格将分别记录实际数值相等、状态哈希和媒体字节相等。

原 `tanh` context 每个坐标绝对值不超过 1 时，新 context 绝对值不超过 (5/4)。对连续公开 feature 向量的残差 Jacobian 有

\[
\|J_F\|_{op}\le\eta\|W\|_{op}\le\eta\|W\|_F.
\]

这个导数不把离散 token index 当连续坐标，也不是整个生成器的 Lipschitz 或梯度方差界。若公开连续模态每个坐标绝对值至多 1，则当前任务的 feature 平方范数至多 (9728+16+16^2=10,000)；代码的基础公开验证只保证有限值与 mask 范围，所以该额外数据范围必须实际核实，不能无条件引用。

## 3. 有序通路的可构造见证

固定其他输入，比较同长度的 `[1,2,0,…]` 与 `[2,1,0,…]`。令 (W) 仅在“首位置、token1”对应的一列和 context 第一个坐标上取非零值 (a)，其余权重与 bias 为零。新增 residual 的首坐标差严格为 (eta\tanh(a))。这个见证无需动作选择，因此原动作通道上界的关键前提不再是整个新架构的必然约束。

原 embedding mean 的浮点归约可能留下小的顺序舍入差。见证将直接核对两个新增 residual，完整 context 差则保留并减去实际原 context 差；不把未执行的理想算术等式当实际基线证据。默认零 adapter 仍可能满足旧的信息限制；新增表达能力不等于训练已经使用了它。

有限维投影依然可能合并其他输入。不同顺序在这个见证下可区分，不证明所有序列可区分，也不证明真实语义质量、跨模态对齐或长上下文能力。

## 4. 状态与训练边界

外层 `OrderedInitialState` 有独立 schema，明确携带原内容核的内层 state。wrapper 调用原模型的结构、公共快照和时钟验证，但禁止把旧 episode 或旧 state 字典直接当新 episode。旧参数可以明确作为 base 子模块导入；新 checkpoint 同时包含 `base.*` 和 `public_residual.*`。

`encode` 只读公开输入。后续 `advance` 保留原核允许的 `feedback_override` 接口；其 receipt 会单独说明是否使用继承的外部反馈。初始 adapter 不接受私有字段这一事实不证明整个有外部反馈的 episode 无私有信息。首个资格方案固定内容动作，不使用 verify 或外部反馈。

构造器显式把新增 Linear 放在 CPU float64，并在 CPU RNG fork 内初始化，随后把参数置零。仅检查 base 为 CPU 并不能保证新增模块跟随 CPU，因为环境可能改变 default device；这一缺陷已经在静审中修复，原草稿和 diff 保留。

本实现不强制调用方只训练 actor 或只训练 adapter。后续实验必须固定 trainable parameter scope。此前 frozen-generator actor 梯度证明不能在同时训练这个 adapter 后直接沿用；generator/encoder 的 proper-pair 梯度路径、native sampled-kernel score 及参数导数都需要新接口资格。

## 5. 完整成本，而不是仅数新增 Linear

当前 adapter 有 376,896 个参数，每个初始化的新增 Linear 有 376,864 次 dense MAC。它还产生完整公开 feature、执行 tanh、保留公开快照，并重复原 slots 和 core 初值构造。当前代码每次新初始化实际执行：一次 base.encode、一次 adapter、两次 initial_slots、两次 core.initial_state。验证、hash、复制和序列化也是真实工作。

后续可重构原 encoder 以减少重复初值构造，但这会是另一版本，不能把尚未实现的节约写入本版成本。base 编码器、actor 和 decoder 的原成本仍需另外登记。

## 6. 首个原生资格的预期范围

正式 protocol 尚未封存，以下是要实现和审查的草案，不是已执行实验：

1. 从四个原祖先明确导入同一 frozen base source，保留完整模型、配置、buffer、requires_grad、模块模式和 RNG 原件。
2. 对一个完整公开 case 构造上述两种固定文本排列，原连续模态与 mask 全部保留；完整原 source 与改变后的 public 都留存。不会使用 target 选择见证或参数。
3. 在零 adapter 下，按预声明的同一创新序列分别实际运行原模型与 wrapper，核初态、每步 native state、完整 core trace 和四种实际媒体。这里明确是资格用同创新配对，不是两条独立统计观测。
4. 把一个预声明权重置为 (a=1/4)，实际运行两种文本排列的固定两步内容路径；检查新增 residual 的解析见证，保留全部生成结果，不要求质量提高。
5. 在这个新参数点核 context 对全部 adapter 参数的解析梯度，确认 encode、state 重建与验证没有切断梯度；它不能替代完整训练目标梯度的资格。
6. 拒绝旧 state schema、非法公开字段与变化的公开快照；只读检查及故障都不补抽样。原始失败保留。

所有模型、encoder、core、emission、文件、codec 和配对重算必须逐项登记。正式 protocol、runner、完整原件准入和四个原任务均通过后，才能称这个有限 profile 获得原生实现资格。训练收益、与同参数/同成本的顺序不变对照比较、全局神经最优、长上下文架构和连续时间极限仍是后续问题。
