# 严格 Q24 原目标独审与实际输出损失反例

状态：**符号推导与源码静态审查，未执行**。本目录冻结一个精确 10 行数值输入。没有 AST 检查、Python 科学运行、Rust 构建、native head forward、训练或发布采用；本目录不改变任何生产源码。

被审查版本：[2fa643f0b5462c01d9a7e6dbe3a8f85761d6dc25](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2fa643f0b5462c01d9a7e6dbe3a8f85761d6dc25)。这些 Neuron 文件包含在该版本中，不声称均由该单次提交引入。

## 1. 结论与精确范围

未发现阻断当前实现的确定缺陷。新增检查正确计算同一数据、同一语义契约和本次固定 source prior 下，候选 Q24 参数所表示的原 unit-weight sum-square 目标差。它先于真实推理的整行整数除法；模块开头已经明确这项范围。

严格负差值不保证实际截断输出的平方误差下降。本节冻结的反例中，原表示目标下降 \(11/(32Q^2)\)，实际 head 输出数据损失却从 0 增至 \(2/Q^2\)。这不是同一目标内的矛盾，也不是当前已声明 gate 的实现错误。

该 gate 不证明动作的语义质量、来源真实性、评价独立性、自然条件 law、owner adoption 或 useful-work 奖励。语义摘要绑定声明，不把任意非零 hash 变成许可。

## 2. 固定源码

下列链接均固定到被审查提交，blob 对应全文读取的对象。

| 文件 | Git blob |
|---|---|
| [cell_head_q24_objective.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2fa643f0b5462c01d9a7e6dbe3a8f85761d6dc25/codex-rs/hepta-neuron/src/cell_head_q24_objective.rs) | 43598f500a820b308c295b9844d7251e61fe82b5 |
| [cell_head_strict_q24_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2fa643f0b5462c01d9a7e6dbe3a8f85761d6dc25/codex-rs/hepta-neuron/src/cell_head_strict_q24_tests.rs) | cbdc8dab77f8f449f37f386a825c6b0a890d0cc8 |
| [head_learning_contract.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2fa643f0b5462c01d9a7e6dbe3a8f85761d6dc25/codex-rs/hepta-neuron/src/head_learning_contract.rs) | 31a310fb8922e8a5f681b837f6cf6d9a915ea73a |
| [anchored_head_ridge.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2fa643f0b5462c01d9a7e6dbe3a8f85761d6dc25/codex-rs/hepta-neuron/src/anchored_head_ridge.rs) | 4be075677ff500f9b8b4aeb9b46b282c9d5ebebd |
| [cell_head_ridge.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2fa643f0b5462c01d9a7e6dbe3a8f85761d6dc25/codex-rs/hepta-neuron/src/cell_head_ridge.rs) | 0a9b986b2d3a7dafd32afceb0ac0e390d17f21a4 |
| [cell_head_update_port.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2fa643f0b5462c01d9a7e6dbe3a8f85761d6dc25/codex-rs/hepta-neuron/src/cell_head_update_port.rs) | 3df5fa9da80cfa6a9025d339879c4c080a774c47 |
| [cell_head_update_port_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2fa643f0b5462c01d9a7e6dbe3a8f85761d6dc25/codex-rs/hepta-neuron/src/cell_head_update_port_tests.rs) | 9f54f367beb34f96ac451c30823e22bebd3e93c1 |
| [cell_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2fa643f0b5462c01d9a7e6dbe3a8f85761d6dc25/codex-rs/hepta-neuron/src/cell_head.rs) | 43e2259fd71a000c953cad69b85f024e506de1e3 |
| [shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2fa643f0b5462c01d9a7e6dbe3a8f85761d6dc25/codex-rs/hepta-neuron/src/shared_encoder.rs) | de693d7e60bbee25ce132f63c6c93d643e65f5a7 |

## 3. 原目标与精确差值

记 \(Q=2^{24}\)。原始整数特征增广为 \(x=(x_1,\ldots,x_d,Q)\)，原始整数目标为 \(y\)，候选行动参数为 \(z\)，固定 source 参数为 \(a\)，正则系数为 \(\lambda=\lambda_{\rm raw}/Q\)。

实际参数值为 \(z/Q\)，实际输入值为 \(x_j/Q\)。在整数截断之前，表示的预测值为 \(x^\top z/Q^2\)，所以

\[
L(z)=\sum_{\text{row,action}}
  \left(\frac{x^\top z-Qy}{Q^2}\right)^2
 +\frac{\lambda_{\rm raw}}{Q}
  \sum_{\text{action,coordinate}}\left(\frac{z-a}{Q}\right)^2.
\]

这是单位行权重的原 sum-square 目标，没有除以样本数，也没有 \(1/2\)。偏置在正则项内。于是

\[
Q^4L(z)=\sum (x^\top z-Qy)^2
       +\lambda_{\rm raw}Q\sum(z-a)^2.
\]

令 \(G=\sum xx^\top\)、\(R=\sum xy\)、\(d=z-a\)，对所有行动相加后

\[
Q^4\{L(z)-L(a)\}
=d^\top G(z+a)-2Qd^\top R+\lambda_{\rm raw}Qd^\top d.
\]

同一批目标的平方和常数完全抵消，因此此差值可由原始 Gram/RHS 确定。该结论不延伸到经过非线性整数除法的输出损失。

本次 prior 是本代 source head。跨代把每代 source 都作为新 prior，不是固定初始 anchor 的同一 campaign 目标；不能借此声称跨代全局单调或数据撤回后可保留旧参数。

## 4. 算术和绑定检查

cell_head_q24_objective.rs 第 78–109 行检查 source、contract、statistics、objective、由 source 与实际 lambda 重建的 prior、candidate solution、cell/encoder/width/action-width、下一代 generation，以及未改变的阈值、value/uncertainty 参数。

原始参数绝对值不超过 \(8Q=2^{27}\)，因此 delta 与 pair 的绝对值不超过 \(2^{28}\)，单个 delta 的 u128 平方安全。平方编辑和使用 checked addition，最大 L2 预算的 u64 平方也能由 u128 表示。

Gram/RHS 的原始界是 \(2^{70}\)。第 114–137 行对 penalty、RHS 系数、Gram 乘积、bracket、delta 乘积和总差值使用 checked i128 算术。合法输入上的完整差值仍可能超过 i128；实现以容量错误关闭，不饱和、不按溢出后的符号接受，也不使用连续浮点 residual 作替代。

中间项溢出时，即使数学最终和可能因抵消回到 i128，也会拒绝。这是明确的保守容量限制，不是无损大整数算法。实际 solver 仍用二进制浮点提出参数；gate 的差值符号不依赖该浮点解的连续目标估计。

私有字段的结果对象绑定 contract、statistics、source head、candidate head 和 candidate identity，authority 为 DENY_ALL。原数字契约还固定 feature schema、normalization、target units 与 action 顺序；它们的真实性仍由既有宿主 owner 核实。

## 5. Update port 与现有测试的覆盖

new_strict_q24 是显式模式，旧 new 保留旧语义。实际 prepare 路径先做 scope/frontier/base/generation/dataset/mask/budget 检查，再提出原 ridge 候选，核对允许改变的行，最后计算精确目标差。

非负差返回 NoUpdate；算术容量错误和绑定错误分别拒绝。检查发生在编码、保留新候选之前。原 payload 字节不变，strict binding 增加目标结果绑定。相同 proposal/request 的精确 replay 返回原 receipt、保留原检查结果但新 solver/check 次数为 0；不同 request 的同 proposal 拒绝冲突。这些行为仍不等于当前 owner 已采用候选。

新增 7 项测试静态上覆盖：

1. 单代舍入使原表示目标上升，计入真实求解和检查成本并返回 NoUpdate。
2. 参数变化而目标恰好相等，同样返回 NoUpdate。
3. 严格下降候选保持旧 payload，新增 strict binding、冷解码、精确 replay 与冲突拒绝。
4. 24 组多行动、分数特征数据，使用原始逐行 primal 和实际 head words 独立核对 Gram/RHS 差值。
5. 改变 lambda、样本身份或 source generation 时拒绝；相同 moments、不同 sample identity 的数值差相同而绑定不同。
6. 预算预检拒绝时不声称已求解或已检查。
7. 大幅值、8 特征、16384 行的 i128 容量关闭，保留已实际发生的 solver/check 成本。

独立 primal 从原始行直接计算未截断残差平方与 prior，未调用 Gram/RHS 或 gate 公式。其 24 组数值正例都使用 \(\lambda_{\rm raw}=Q\)。非单位 lambda 的符号比例已独审；现有新测试中的 \(2Q\) 只用于错误 prior 绑定拒绝，不等于非单位 lambda 数值 oracle 已覆盖。该 oracle 在其小型输入中使用 i128 普通算术，容量反例不调用它。

以上是源码覆盖范围；本独审没有运行这些测试。

## 6. 冻结的 10 行反例

一个特征、一个行动。旧 raw 参数 \((w,b)=(2,0)\)，候选为 \((1,0)\)，\(\lambda_{\rm raw}=Q\)，prior 固定为旧参数。

| 行 | \(x_{\rm raw}\) | \(y_{\rm raw}\) | 数量 |
|---|---:|---:|---:|
| r01 | \(5Q/8\) | \(1\) | 1 |
| r02 | \(-5Q/8\) | \(-1\) | 1 |
| r03、r05、r07、r09 | \(Q/4\) | 0 | 4 |
| r04、r06、r08、r10 | \(-Q/4\) | 0 | 4 |

INPUTS.json 明列全部十行，数字以十进制整数字符串保存。行标签不是被授权的 sample receipt。

增广矩和 RHS 为

\[
G=\begin{pmatrix}41Q^2/32&0\\0&10Q^2\end{pmatrix},
\qquad R=(5Q/4,0)^\top.
\]

对称性使偏置最优值为 0。正则化后的 raw 权重满足

\[
\left(\frac{41}{32}+1\right)w=\frac54+2,
\quad w_{\rm continuous}=\frac{104}{73}.
\]

由于 \(1/2<104/73<3/2\)，最近整数舍入得到 \(w=1\)，且远离 ties-even 边界。该数学候选来自原 ridge 目标，不是任意指定的不可达到离散参数。原 native solver 是否确实给出这些 words，仍待实际执行确认。

### 6.1 原表示目标的完整计算

为减少比例混淆，以下先以 \(Q^4L/Q^2\) 为表格单位。

| 项目 | source \(w=2\) | candidate \(w=1\) |
|---|---:|---:|
| 两个 critical 行的未截断残差平方和 | \(2(5/4-1)^2=1/8\) | \(2(5/8-1)^2=9/32\) |
| 其余八行的未截断残差平方和 | \(8(1/2)^2=2\) | \(8(1/4)^2=1/2\) |
| 固定 source prior | 0 | \((1-2)^2=1\) |
| 总计 | \(17/8=68/32\) | \(57/32\) |

因此

\[
Q^4L(a)=68Q^2/32,\quad Q^4L(z)=57Q^2/32,
\quad Q^4\Delta L=-11Q^2/32=-96757023244288<0.
\]

在其余真实 binding、预算和 owner 前提均成立时，当前 strict 原目标 gate 应接受这个负差值。这里的“应”是待执行的符号期望。

### 6.2 真实整行向零除法输出的完整计算

CellHeadV1::evaluate 对每一整行先累加 raw products 与 bias，然后做一次 Rust 有符号整数除法：

\[
s_{\rm raw}(x;w,b)=
 \operatorname{trunc}_0\!\left(\frac{wx+bQ}{Q}\right).
\]

它不是分别截断各乘积。实际输出数据损失定义为

\[
L_{\rm runtime,data}
=\sum_{\rm row}\left(\frac{s_{\rm raw}-y_{\rm raw}}{Q}\right)^2.
\]

| 行类 | 旧截断输出 | 新截断输出 | raw 目标 | 旧 raw SSE | 新 raw SSE |
|---|---|---|---|---:|---:|
| critical 正行 | trunc0(\(5/4\)) = 1 | trunc0(\(5/8\)) = 0 | 1 | 0 | 1 |
| critical 负行 | trunc0(\(-5/4\)) = −1 | trunc0(\(-5/8\)) = 0 | −1 | 0 | 1 |
| 其余八行 | trunc0(\(\pm1/2\)) = 0 | trunc0(\(\pm1/4\)) = 0 | 0 | 0 | 0 |

所以旧实际数据损失为 0，新实际数据损失为 \(2/Q^2\)。若给实际输出目标再加同一 prior 项，新 prior 为 \(1/Q^2\)，而旧 prior 为 0，因此

\[
Q^4\Delta L_{\rm runtime,regularized}=3Q^2>0.
\]

不存在溢出或输出范围问题：相关 action 输出只有 −1、0、1 raw。真实 native head 可以保留恒定有效 value/uncertainty 行，例如 value \(Q/4\)、uncertainty \(Q/8\)、阈值 \(Q/2\)；这只是未来 fixture 的构造要求，不声称本目录已实例化或运行它们。

## 7. 为什么仅有 G/RHS 不足以核验实际输出损失

截断误差取决于每行 \(x^\top z\) 穿过的整数边界、符号、余数及其与逐行目标的关系。二阶 moments 聚合不保留这些逐行信息。原目标中可抵消的目标平方常数，并不能消除截断后的交叉项与逐行余数。

一个独立的符号见证是两个 4 行数据集：raw 特征分别为 \(A=(0,0,3,3)\)、\(B=(0,1,1,4)\)，所有 raw 目标为 0。两者均有样本数 4、特征和 6、特征平方和 18，故增广 Gram 都是

\[
G_A=G_B=\begin{pmatrix}18&6Q\\6Q&4Q^2\end{pmatrix},
\qquad R_A=R_B=0.
\]

对同一 raw head \(w=Q/2,b=0\)，未截断原数据目标相同，为 \(9/(2Q^2)\)。真实 raw 输出却分别为 \((0,0,1,1)\) 和 \((0,0,0,2)\)，实际数据损失为 \(2/Q^2\) 与 \(4/Q^2\)。因此没有仅以 G/RHS 为输入、对所有合法原始数据都精确返回该实际损失的函数。这里没有声称不同来源的授权摘要相同；hash 绑定也不能充当从 moments 恢复原始行的算法。

要增加实际输出检查，应复用原训练数据持有者保留的原始 features、targets、sample identities，以及真实 SharedFeatureBatch/CellHead 推理入口。必须对同一批原始行分别绑定 source 与 candidate 的真实 generation；不能复制一个 source-generation batch 给下一代 head，也不能从 hash 或 Gram/RHS 编造原始行。

本目录不新增平行 owner、不改变 strict gate，也不假造新的训练授权。现有 TrajectoryHeadDataset/SharedFeatureBatch 的最小接入位置将独立只读审查；当前结论仅说明需要哪些不可从 moments 恢复的信息。

## 8. 尚未完成的验证

未来若加入 native 回归，应冻结源与输入后，分别核对实际原 ridge words、原目标负差、CellHeadV1::evaluate 的十行输出与实际输出损失正差，并走原 fixture 的真实绑定、generation、预算、owner 路径。不能只用第二套手写截断公式冒充真实 head forward。

即使完成该回归，实际输出训练 SSE 也仍不是独立评价、真实任务质量、NDU 增益或全系统性能。新的数值拒绝条件必须明确是否检查数据损失、正则目标或两者，保留已有用途与授权边界。
