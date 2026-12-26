# PoUW 的可识别性、重复轨迹与 foundation model 验收：明确的新重建稿

## 状态与证据范围

这是一份**新重建的理论报告**。此前临时盘上的同主题文档未能逐字恢复；旧 SHA f4b1bd40691133e154836c4bcb422db86063a2e0dfa68d1bcc33c53a11f163f4 只记录损失背景，本稿不复用该内容身份。本稿给出可手工复算的推导，没有重跑旧精确脚本，没有模型/API/GPU实验，也不把数学例子冒充 Rust native 复现。

源码边界按实际已读原生件固定：

- Neuron Stage4 的 qualified source tree 为 bee3a0bb3f8f9635eccdf076f7e69b9052b69211；24 Rust 的 final receipt SHA 为 85a8a3e113ceaf3df0216fe8ecf0553c4ebccba249c74bb70b559522382c99fb。它含真实 bounded ridge、strict SourceSet、完整 scalar/moment/row 绑定与持久 original-attempt owner。
- 后续 strict ModelUpdate 适配器组合 ready tree 为 1df6789f93b8aa5dcb50d927bfa5b41526a350b4。本稿写作时该组合的实际新测试 gate 正在推进；本文不宣称它已经通过。
- 下述 CellHead、ridge、SharedEncoder 数值 API 与 Circuit 固定基线 7b43 的相应 Git blob 一致。具体源码身份列在末节；另一个 Circuit recovery-v2/source-test-v3 切片尚不能继承旧测试资格。

要把系统称为可检验的 PoUW，需要同时给**执行正确性、真实需求、效用定义、来源许可和全部相关成本**提供证据。下面两个反例说明：即使执行过程完全正确，也不能仅由训练者提供的有限轨迹推出对任意未知未来用户分布的价值；增加轨迹副本也不能自动变成新增独立信息。

## 一、同一正确训练证明，未来效用可正可负

### 1. 设定一个无特征碰撞的精确 Q24 例子

令特征为 \(\phi(x)=(x,1)^\top\)，两个动作的 logits 为 \(W\phi(x)\)。取

\[
W_0=\begin{pmatrix}0&1/2\\1/2&1/4\end{pmatrix},
\qquad S=\{x=0,\ y=(1,0)^\top\},
\qquad \lambda=1.
\]

训练目标是当前 ridge 所用的“围绕原 parent”的平方目标：

\[
J(W)=\|W\phi(0)-y\|_2^2+\|W-W_0\|_F^2.
\]

这里

\[
G=\phi(0)\phi(0)^\top=
\begin{pmatrix}0&0\\0&1\end{pmatrix},\quad
H=G+I=\begin{pmatrix}1&0\\0&2\end{pmatrix},
\]

\[
W_*=(y\phi(0)^\top+W_0)H^{-1}
=\begin{pmatrix}0&3/4\\1/2&1/8\end{pmatrix}.
\]

训练 SSE 从 \(5/16\) 降为 \(5/64\)；正则项从 0 增为 \(5/64\)，真实目标从 \(5/16\) 降为 \(5/32\)。因此这不是一个伪造训练结果，而是该目标的唯一全局最优更新。

所有数值的分母均为 2 的幂，令 \(Q=2^{24}\)，权重、bias 与下表输入/输出都可由 Q24 整数精确表达。此处没有借助舍入误差或特征碰撞。

在输入域 \(x\in[0,2]\) 内，固定真实任务的正确动作在 \(x\le 17/16\) 时为 0，在 \(x>17/16\) 时为 1。这个真值规则本身可由同一线性特征表示。

| 输入 | 正确动作 | parent logits | candidate logits | parent/candidate 动作 |
| --- | --- | --- | --- | --- |
| \(s=0\) | 0 | \((1/2,1/4)\) | \((3/4,1/8)\) | 0 / 0 |
| \(a=1\) | 0 | \((1/2,3/4)\) | \((3/4,5/8)\) | 1 / 0 |
| \(c=9/8\) | 1 | \((1/2,13/16)\) | \((3/4,11/16)\) | 1 / 0 |

三个输入有不同特征。特别是 \(1\) 与 \(9/8\) 没有表示坍缩，真实标签规则也没有换成另一个世界的相反规则。

### 2. 两个世界只改变未来用户需求分布

对任意 \(0<\varepsilon<1\)，定义

\[
P_+=(1-\varepsilon)\delta_s+\varepsilon\delta_a,\qquad
P_-=(1-\varepsilon)\delta_s+\varepsilon\delta_c.
\]

训练数据、代码、parent、candidate、正确训练证明、已取得的来源许可、设备和已观察成本都可以完全相同。两个世界的真值函数也相同；只有未被观察到的未来用户分布不同。

以正确动作的概率为效用：

\[
\Delta U(P_+)=+\varepsilon,\qquad
\Delta U(P_-)=-\varepsilon.
\]

若计入同一已知成本惩罚 \(0\le C<\varepsilon\)，两个世界的净增益也仍一正一负；这个反例不需要伪造成本。

所以，只观察同一份有限 transcript 和正确训练证明的验证者，必须给这两个世界相同决定，却不能同时正确识别两者的效用符号。这排除了“对任意未知分布都正确且完备地判断有用”的普适判定器。它没有排除有明确任务、已知需求或额外独立证据时的有效协议。

总拒绝可以避免误接收，但不能成为对有益更新完备的奖励系统。特定受限任务若能证明整个输入域上的功能/成本支配，当然可以使用该额外证明；那已经增加了有限训练轨迹之外的假设与证据。

### 3. 声明 retention 的严格不退化仍不解决未知需求

可以给上面的单样本更新再配一个与训练输入不同的声明 retention 点 \(h=1/4\)、目标 \((1,0)\)。其 parent 输出为 \((1/2,3/8)\)，candidate 为 \((3/4,1/4)\)：

\[
L_h(W_0)=25/64,\qquad L_h(W_*)=1/8.
\]

因此该更新可在这个固定 group 上严格改善，同时仍在 \(P_-\) 上降低动作正确率。这个补充说明声明的 per-group SSE 门与未知需求效用之间的缺口；这里没有声称该 retention 点是来自 \(P_\pm\) 的独立抽样，也没有把它作为已运行的 Rust 测试。

数学例子的数值处于当前 action-only 允许的域内：one-hot action target，value/uncertainty 可保持冻结，参数变化上限取足够的已许可值即可。实际 private batch、grant、journal 和 native gate 的生产资格仍是另一个问题。

### 4. 若训练样本确为 IID，有限样本仍有统计不确定性

本小节是统计/实数理论，不声称已在当前受限 profile 中执行任意行数。

对 \(n\) 个真正来自 \(P_\pm\) 的 IID 训练输入，事件“全部为 \(s\)”在两个世界中的概率均为 \((1-\varepsilon)^n\)。在这个事件上，观测 transcript 仍完全相同。

重复的 \(n\) 行下，ridge 解的两个 action bias 分别为

\[
b_{0,n}=\frac{n+1/2}{n+1},\qquad b_{1,n}=\frac{1}{4(n+1)},
\]

另一个动作的斜率仍为 \(1/2\)。对所有 \(n\ge1\)，在 \(a=1\) 和 \(c=9/8\) 上都从 parent 的动作 1 改成动作 0，因此效用正负的差异保留。

若验证者在共同 transcript 上以概率 \(q\) 接受，则在有益世界的条件错误率为 \(1-q\)，在有害世界为 \(q\)，最大者至少 \(1/2\)。由此至少一个世界的无条件错误率不小于

\[
\frac{(1-\varepsilon)^n}{2}.
\]

这是针对这两个世界的有限样本下界，不是声称任何实际项目都应取这个数值，也不否认增加真正独立的样本可以降低风险。

### 5. 可行的协议必须把缺失假设写进契约

至少需要明确：谁代表真实需求、目标用户分布如何抽样、效用函数是什么、谁提供未被训练/调参见过的评估集、失败/弃权/重试如何计分、成本如何换成同一效用单位、身份和奖励预算怎样抵抗复制/重放，以及谁实际允许处理每个来源。

一个可复算的例子是：候选在看见评估集前已冻结，独立 IID 留出样本上的配对成功率差 \(D_i\in[-1,1]\)，相对于明确 baseline 的全部相关成本惩罚，在同一效用单位中有可信上界 \(C_{\rm upper}\)。由一侧 Hoeffding 界，

\[
\Delta U-C\ \ge\
\overline D-\sqrt{\frac{2\log(1/\delta)}n}-C_{\rm upper}
\]

以至少 \(1-\delta\) 的概率成立。只有在这些假设已满足时，正的下界才可用作一个有限置信准入条件。

这里的 \(C\) 不能把 bytes、seconds、joules 与成功率直接相减。必须事前规定换算/权重，并记录候选训练、获取数据、通信、所有试错、失败和部署的相关成本。若只预先固定比较 \(K\) 个候选，可把 \(\delta\) 替成 \(\delta/K\)；若候选已经按同一留出集反复调参，不能直接套这个 IID 固定候选界。当前 Circuit 描述性模块并没有实现这些统计/支付条件。

## 二、复制已知轨迹改变了什么

### 1. SUM ridge 下的复制等价于改变有效正则

取 \(\lambda>0\)，令 \(Z\) 为列特征、\(Y\) 为列目标，

\[
G=ZZ^\top,\quad B=YZ^\top,\quad
W_\lambda=(B+\lambda W_0)(G+\lambda I)^{-1}.
\]

把每条已知轨迹精确复制 \(k\) 次、保持 \(\lambda\) 不变，会得到 \(G_k=kG,B_k=kB\)，于是

\[
W_{\lambda,\text{copies}}
=(kB+\lambda W_0)(kG+\lambda I)^{-1}
=(B+(\lambda/k)W_0)(G+(\lambda/k)I)^{-1}.
\]

所以在这个 SUM 目标的实数代数里，复制只是把有效 regularization 变成 \(\lambda/k\)。若目标使用正确归一化的平均损失而非总和，结果又不同；不能不说明 normalization 就拿不同样本数的 objective 数值比较。

最小例子：只有 bias，parent 为 0，已知目标为 1，\(\lambda=1\)。一次样本给 \(b=1/2\)，同一条样本复制三次给 \(b=3/4\)，与不复制而直接取 \(\lambda=1/3\) 的解相同。该模型更新确实可能在留出集上改善，不能说它“完全没有效用”。但应与直接调 \(\lambda\) 的同预算基线比较，不能据此给“新增独立用户信息”额外溢价。

上述等价是实数目标的数学关系。当前实现经过 FP64 求解、Q24 量化、参数/保留门与预算检查，不能未经核验就把它升级为任何配置下逐 bit 相同的 native 结果。

### 2. 信息与人数要分别计量

若副本 \(C=f(S,R)\) 只依赖已知 transcript \(S\) 和与 \((\Theta,S)\) 独立的 ID/随机数 \(R\)，则

\[
I(\Theta;C\mid S)=0.
\]

新 ID、签名或用户账户可以证明一个不同主体做了某个动作，但不自动给已有数值轨迹添加独立任务信息。正确执行 \(k\) 次相同训练也不能据此变成 \(k\) 份新增数据贡献。若新用户身份确实携带新的需求/分布信息，那是需要单独验证的新增信息，不能归入这里的独立 ID 复制假设。

反过来，相同输入上的**真正独立随机输出或噪声观测**可能增加条件分布信息、降低均值估计方差，或改善罕见结果的估计。不能在数值核心一概禁止同 input。当前 strict cold scalar 验证保留不同 row ID 的重复 training input，这是合理的兼容边界；是否重复计权、重要性加权、按人/任务去重，应由明确的数据与奖励 profile 处理。

### 3. 固定特征下，重复不增加可表达方向

\[
\operatorname{rank}(kG)=\operatorname{rank}(G)\le\min(n,p).
\]

复制已知轨迹不扩展特征张成空间。许多相关用户也不能单凭人数推导信息线性增长。例如仅对等方差、共同相关系数 \(\rho\) 的均值估计模型，

\[
\operatorname{Var}(\bar X)
=\frac{\sigma^2}{n}[1+(n-1)\rho],
\qquad
n_{\rm eff}=\frac{n}{1+(n-1)\rho}.
\]

这只是该协方差模型下的有效样本量公式，不是 foundation model 的普适 scaling law，更不是某个 grant/用户的独立性证书。

若还要求对保护特征矩阵 \(Z_{\rm protect}\) 保持实数线性输出完全不变，则编辑需满足

\[
\Delta W Z_{\rm protect}=0.
\]

当其列张成整个 \(p\) 维空间时，只能有 \(\Delta W=0\)。这是对精确实数输出保护的命题。Q24 推理只观察量化/整数运算输出时，可能存在参数不同而观察值相同的格点区间；不能把该实数满秩结论直接说成量化参数唯一。

## 三、当前 finite-action head 与自由文本 teacher 之间的真实缺口

当前接口允许一般 head 输入宽度最多 4096、action width 最多 16；该 bounded ridge/SourceSet 路径进一步限制数值拟合宽度、行数与最多 1024 个 trainable 参数。不是每个最大宽度/动作数的笛卡尔组合都合法。action-only profile 只更新 action 行，value、uncertainty 与阈值保持冻结。

这已经能表达有意义的局部行动器与固定特征后的读出层更新。但把其他 agent 的自然语言/工具轨迹接入，还需要具体实现以下映射，而不是给轨迹文本取 hash 后就视为训练样本：

| 所需映射 | 当前 bounded head 所需的具体对象 | 必须补的证据 |
| --- | --- | --- |
| teacher 的 state/context | 实际 owner 产出的 private feature batch、稳定 encoder ABI | 来源、权限、上下文截断/时间与未来泄露边界 |
| teacher 的动作 | 固定顺序 candidate IDs 与 action semantics | 工具名、参数、自由文本输出如何解码及何时可执行 |
| target | action-only one-hot 或该 profile 明确支持的目标 | 谁判断对错、多个教师冲突如何处理、teacher 置信如何用 |
| 后续效果 | 真实可关联的 outcome/utility | 原次执行、失败/重试/弃权、因果预约与 FinalUse |
| 持续训练 | 原 parent、完整材料、预算、当前真实 grants 与 ModelUpdate consumer | 有效读取与训练许可、撤销、持久 UNKNOWN 与原 attempt 路由 |
| 新模型能力 | 脱离教师后的实际 rollout 与跨任务评估 | 独立 heldout、计算/通信预算及持续学习能力 |

有限动作字母表并不在数学上禁止表达复杂语言：循环、记忆、decoder 和合适的状态系统可以组合复杂行为。但不能据这个一般可能性，声称当前一个固定宽度 action head 已具备这些实现或能力。增加 cells 也需要真实路由、共享语义、信用分配和容量分配机制。

另一个独立的表示反例是：若两个真实状态 \(x_1,x_2\) 被固定 encoder 映为相同 \(\phi\)，而正确动作不同，则任何确定性 readout 都不能同时答对；等概率时最好的准确率至多 \(1/2\)。这与前面的无碰撞两世界反例是两个不同障碍：一个是表示不足，一个是缺失未来需求的信息。

一种统一 DSL/IR 可以帮助明确状态、动作 schema、数据/许可边界、cell 调用与成本，HIA 的价值可以沿这些可测指标评估。但语言或神经算子结构本身不会消除上述可识别性问题，也不会自动提供 source grants、学习信号或需求分布。应以真实跨 agent 轨迹的语义保持、可回放性、权限保留与实际执行成本检验，而不只看语法能表达多少层。

## 四、只模仿教师轨迹还缺学生自己的状态分布

考虑长度 \(T\) 的任务。教师一直处在“good”状态；学生在 good 状态每步以概率 \(\epsilon\) 采取错误动作，一旦错误便进入教师数据从未覆盖的 absorbing bad 状态。令第一次错误当步及其后的每步损失为 1。

第 \(t\) 步已进入 bad 的概率为 \(1-(1-\epsilon)^t\)，因此

\[
L_T=\sum_{t=1}^T[1-(1-\epsilon)^t]
=T-\frac{(1-\epsilon)[1-(1-\epsilon)^T]}{\epsilon}.
\]

当 \(\epsilon T\ll1\) 时，

\[
L_T=\frac{\epsilon T(T+1)}2+O(\epsilon^2T^3),
\]

并且始终 \(L_T\le\min(T,\epsilon T(T+1)/2)\)。例如 \(T=2\) 的精确值为 \(3\epsilon-\epsilon^2\)。

这个构造说明 teacher-distribution 上的小单步模仿误差不能直接变成 student long-horizon 成功保证。它没有证明每个 agent 必然出现该最坏情形。要闭合实际任务，需取得学生可能进入状态的覆盖：自己的受控 rollout、足够真实且已验证的环境模型、或其它能证明覆盖的机制。不能把“必须覆盖学生状态”偷换成“只能用唯一某种算法”。

自有 rollout 也不是免费收益：真实工具的风险、权限、失败成本、恢复行为和最终任务效果都要记入。禁止给未发生的 Decision 补签来源关系，不能用 cold observation 重铸 live execution permit，正是这里需要因果/权限协议的原因。

## 五、可测的 foundation model 验收条件

以下是建议给本项目预注册的工程验收条件，不是一个已有公认定义，也不是宣称现已满足。

| 维度 | 可检验要求 | 有意义的对照 |
| --- | --- | --- |
| 脱离教师执行 | 冻结 student 后，测试时无未声明 teacher/大模型 fallback，实际完成工具/文本任务，保留完整调用成本 | 同预算的 parent、蒸馏学生、直接调用教师 |
| 跨域迁移 | 未进入训练/调参的多个任务域和用户群；报告平均与最差群体，不只易任务 | 各域最强单教师、路由器、ensemble |
| 自主长轨迹 | 学生自身 rollout 的成功率、恢复率、累计成本和失败类型 | 仅 teacher-state 模仿与有学生覆盖的训练 |
| 持续学习 | 顺序新任务后的旧任务保留、forward/backward transfer、来源撤回影响 | 固定模型、同容量集中式更新、简单正则/重放 |
| 独立需求扩展 | 随真正新需求/用户扩大，测固定预算或明确增长预算下的效用曲线 | 复制轨迹、只调 \(\lambda\)、集中式同数据/计算 |
| Circuit 效率 | NoChange、Direct、固定 ReLU 或其它候选在独立 heldout 上比较全部成功/失败和全部相关成本 | 无结构变更、手工/随机路由、中央训练 |
| 多教师整合 | 明确冲突语义、数据许可与教师监督质量；在共同预算下优于可用 teacher/ensemble 基线 | 单教师、最强教师、合规路由/检索组合 |
| 权限与采用 | 来源 owner、训练许可、ModelUpdate、原 attempt、部署 adoption 与 FinalUse 全链可审 | 不能仅以公开摘要/readback 或 Replay grant 代替 |
| PoUW 奖励 | 有真实需求方/预算、预先承诺评估协议、防复制/重放与正确归因 | 相同数据直接计算、调参或集中式求解的成本 |

“综合所有大模型的长处”必须落成具体任务、预算和统计判据。两个教师若针对同一可见状态优化相互冲突的目标，单一动作无法同时满足两者；提供目标/任务 context 后可以路由，但这已经需要额外表示与选择规则。模型合并或权重编辑不能替代该定义。

每组严格零 SSE 退化是一个明确策略，不保证始终存在同时有益的候选。增加来源会增加约束和可能冲突，系统需要可审的拒绝、分化、扩容或任务条件化机制。当前拒绝一个候选可以是正确行为，不能把它包装成训练没有进行，也不能为了“所有 blocker 已闭合”放宽真实权限/保留条件。

## 六、与正在推进的实现如何对应

已存在/正在合入的真实 source-set 数值、持久 journal、ModelUpdate token/consumer 和三路径 heldout 描述性记录，能把局部实验变成有内容身份、有失败记录、有原 attempt 边界的可审步骤。它们分别改善不同工程环节。

这些环节不自动提供独立需求、完整来源许可、正确 label、全部训练成本或 student 自主泛化。SourceSet 中的 contexts 不是用户/rights holders；一份 grant 可跨 context，一个 context 可能需要多个共同授权者。正确计算 moments 与具备这些原始数据的训练许可必须同时成立，后签的 model lease 不能追认此前未被许可的预处理。

因此下一可实施的验证应把新增独立数据、纯复制/重加权、\(\lambda\) 调整与结构变化分开，以相同资源核实际任务净效用，并保留 NoChange 及所有失败候选。此处提出可证伪的协议要求，不额外启动长实验，也不以手工 |x| 或有限动作例子宣布 foundation model 已形成。

## 固定源码引据

本稿数值接口事实来自已读取的原源码，而非外部传言；推导是本稿给出的代数证明。

- codex-rs/hepta-neuron/src/cell_head.rs：Git blob 262a6c05683efccb30f416cda614493c39a5bec8；SHA256 2d61547d8d36cbb19a4972435c2a2ca4e070f43cf4069d91c249c436a42b26fd。定义 4096/16、Q24 范围、实际 evaluate 与 abstain。
- cell_head_ridge.rs：Git blob cf02e265626b5677796f86f569d16b6558987222；SHA256 b93056ee5e798f062678f223521d50c57f8edc1839f5bc0f7025c9385857b509。固定特征 ridge 与资源/参数变化约束。
- shared_encoder.rs：Git blob 598a42a83df65c920d05923ab717a0b7337661b8；SHA256 2d0cc4833ea13c2c804796dc158312fd3e38e9e7347ac6eef592b0ee7cda2000。真实 private batch/owner、输入编码与一次 owner 调用。
- cell_head_source_set_training_material.rs：SHA256 1ca7205e04ed3145b6a2f40bd1e7de3627cc0521ae761d61b1f9f6896698464b。完整 scalar/moments/context/group 冷验与预算分域。
- cell_head_source_set_training_rows.rs：SHA256 0799ac36fc15a82d1034613f62244f27b3c45d16b088c4a075f21ebde270b760。row/input/target 数值边界与 training/retention 排除规则。
- cell_head_source_set_training_grants.rs：SHA256 59fdb7b682199225bc11573b2da3208ee96ba8c087d8801f80cb8c942cbdb5e2。独立 grant 列表、规范化与声明覆盖；覆盖本身不是来源授权真实性。
- cell_head_source_set_training.rs：SHA256 57d0e608a9968ed0875957cd037776242f1d47554bb765ae06cfca8f02ba3120。private Preview/Use、持久 UNKNOWN、实际拟合与 completion 位于必选 ModelUpdate consumer 内。
- Circuit recovery-v2/source-test-v3 当前 manifest SHA d8387bbe7a58f5e00fc2f68c6891f1c07f07c925411709719c335dd6f5135623，production SHA 61139ead8229d8bed0545b6f6266e913a6abbe27b9ab261ede09496c9827d69e；这是新的未继承资格的恢复候选。不能把其数值控制当作真实独立用户 benchmark。
