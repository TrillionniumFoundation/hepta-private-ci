# Cell 组合与 RSI 实验协议：公共生命周期、两类模板与七职责

日期：2026-12-21。状态：**接口和实验设计建议，未执行的新协议**。本文只新增研究文档；没有修改运行代码、冻结数据或既有协议，没有新增训练、HIA 调用、采纳或 RSI 结果。

主线类型参照固定提交 `7e6060e2290d126527565933ba74a50836990ed0`；七族研究基础参照 `feee57e21565ac71db95f61cb86b10a2c55580fc`。本轮新增 A5a、A5b 与 native head 参照同目录实际文件及各自执行记录。两个固定树的接口不能默认为已经合并。

本文深化 [实现审计](CELL_IMPLEMENTATION_AUDIT_ZH.md)、[架构审计](ARCHITECTURE_RSI_AUDIT_ZH.md) 与 [计算神经科学更新](NEUROSCIENCE_UPDATE_ZH.md)：前述报告回答“目前有什么”，本文回答“下一层接口如何连接、一个组合结论需要哪些前提、怎样用实验否定或支持细胞分化和递归改进”。

## 1. 建议定案：一套生命周期，两类初始模板，七个系统职责

公共“干细胞”首先是**可组合、可恢复、可评价的执行和学习合同**。初期允许两类可训练计算模板：S，条件表征/读出；T，具有明确时间语义的私有状态演化。事件存储、精确寄存、来源核验、资源计费、发布、选择和效应执行沿用确定性服务。一个 MEM 职责可以同时包含 T 的工作状态、S 的检索评分和精确记忆服务；它不必被迫成为一个遗忘所有历史的连续向量。

这一决策支持逐步增加真实计算和消费者，不要求重写 AppServer、journal 或 owner 主干。初始模板数量是待检验的工程选择，七职责也不是生物细胞分类或最佳计算单元数。[R1] [R2] [R3]

### 1.1 必须分开的六个数量

| 名称 | 本文中的对象 | 记录方式 |
| --- | --- | --- |
| 七职责 | PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN | 逻辑输入、输出、成功条件及责任归属 |
| 十一语义角色 | `CellRoleV1` 的 Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication | 保留现有 tag 0–10；作为描述元数据映射，不由 tag 产生权限 |
| HNMF 七 population | Sensory Trace、Episodic Binding、Semantic Concept、Procedural Skill、Predictive World、Utility/Salience、Meta-Memory | 记忆证据组织和检索的功能分区，不等于七个 agent 职责 |
| 两类模板 | S 条件读出、T 时序状态 | 可训练计算的数学与数值 family；不等于两个进程或两个基础模型 |
| 运行实例 | 一个 scope、run、cell identity 下的状态和运行定义 | 与参数共享关系分别记录 |
| `K_trainable` | 真正具有独立参数化的可训练模块数 | 同时报告实际更新数、总参数、私有状态、活跃计算及通信；不能靠重新包装 owner 改变 K |

`CellRoleV1` 明确是无权限描述；主线已有名为 `CellDefinitionV2` 的描述合同，因此下文建议的运行类型暂称 `RuntimeCellDescriptorVNext`，不能无意覆盖同名已有类型。HNMF 文档也明确它的七 population 是工程边界，不宣称解剖同构。[R1] [R2]

### 1.2 七职责如何消费模板和服务

下表是接口建议，不是七个学习单元已完成生产闭环的声明。

| 职责 → 现有语义角色 | 可训练部分 | 固定服务及禁止混合的含义 | 最先需要的任务证据 |
| --- | --- | --- | --- |
| PERC → Representation | S：输入适配、表征投影；有时序必要时消费 T | 模态解码、missing mask、来源/可用时间和 feature ABI；当前数值投影不等于完整语言/视觉 encoder | 同输入与同 encoder 下，表示是否改善后续任务，漂移是否破坏旧读出 |
| MEM → MemoryRead | S：写入价值/检索评分；T：有限时域工作记忆 | 有界事件存储、显式 write/hold/read、撤销与索引；保存字节不等于模型实际使用经验 | 首 cue、干扰、冲突、延迟检索；保留 history 和精确寄存强基线，做经验消融 |
| PRED → Predictor | T：动力学、drive；S：预测与不确定性读出 | 时间/标签可用性、冻结目标和误差计量 | 短训长测、未见调度、逐步与多步预测；分开报告校准、任务收益和 native 数值一致性 |
| CTRL → Value / Decision / Planner / Router | S：价值和候选排序；T：控制上下文 | 调度、预算和允许动作集合；可训练路由分数不能修改 owner 的准入规则 | 同信息/动作的单策略与固定路由对照；计入路由、排队和额外尝试成本 |
| VERIFY → Evaluator | S/T：预测错误、风险和复核需求 | 精确约束、独立评价数据、最终评分规则；候选自己的风险分数不是独立评价真值 | 漏检、误拒、校准、效应前发现率；真实独立任务的错误保持边界 |
| ACT → ActionProposal | S：动作 logits 和参数建议；必要时读取 T | 原 effect owner 执行、结果核对、幂等恢复；一个 action proposal 不是执行授权 | 精确选中 artifact 的真实消费、同动作空间任务完成与失败恢复 |
| LEARN → Plasticity | S/T 或已限定的改进程序：credit、参数、结构、更新规则候选 | 源数据准入、冻结材料、预算、独立评价和生命周期；不得自改确认集或评分规则 | 普通 replay/梯度、固定改进器和 no-update 对照；未来整次学习任务的净收益 |

Communication 是跨职责的类型化消息合同：scope、发送源版本、可用时间、顺序、大小及代价都要可见。一个消息通道不需要再命名成第八种生物细胞。树突局部学习、调质、稳态维护等也可以作为多个职责共享的机制；只有独立的接口与收益证据才支持新分化。[R1] [R2]

### 1.3 两类模板的最小可落地范围

**S：条件表征/读出模板。** 输入是经过原 owner 验证的只读 feature batch，加明确可见的职责/slot 条件和已有状态视图；输出是带类型的 logits、value、uncertainty、drive 或更新建议。单次计算无隐含跨步状态，scratch 不计作持久记忆。首个实现沿用现有 affine `CellHeadV1`、trainable mask 与本轮精确 Q24 前向；之后才比较小型非线性 adapter。共享 encoder 的身份和空间由 feature ABI 固定；共享不意味着所有 head 可无条件跨 generation 使用。[R4] [R5] [R6]

**T：有界私有状态模板。** 明确 `x_next = F_theta(x, admitted_input, model_time)`、完整状态 schema、合法参数域、训练掩码和数值误差。首个直接候选是已有 HIA 对角/二维旋转 BE block；可训练对象分别登记为 drive、readout、衰减/频率，不能把只更新 drive 写成训练了全部动力学。持久 state 必须进共用 state owner 和恢复链，不能藏在 Python 对象或推断 worker 内。[R3] [R7]

状态空间论文提供结构化时间基底的研究动机，未证明一个模板能替代全部记忆。Hepta 本轮冻结实验已经显示：旋转有条件改善振荡任务，而跨网格读出和首 cue 保持仍会失败；显式首事件寄存保持强基线地位。故 T 作为可选时序机制，MEM 的精确持久服务独立保留。[P1] [R8]

## 2. 公共生命周期 ABI：先固定 owner 边界，再替换 kernel

### 2.1 从现有执行链扩展，不另建平行真相源

当前 `CellPopulationRunV1::step` 真实经过 `enter_cell_step → infer_cell_with_clock → decide_cell → commit_cell_step`。已有 journal 保存 dispatch 前的 admission，完成重试可直接返回原 receipt，pending recovery 只能读回原请求。共用执行类型仍直接携带 `SparseConfig`、`SparseCheckpoint` 和 `SparseTick`；异构 kernel 扩展必须覆盖这整组依赖，而非只加一个 kind 字段。[R3]

| 生命周期边界 | 输入与输出约束 | 写入者及恢复行为 |
| --- | --- | --- |
| prepare / admit | 精确 runtime definition、scope、source frontier、候选顺序、输入和旧 state revision → 私有构造的 prepared/admission | state owner 在 dispatch 前持久化原请求；相同 pending admission 不产生第二次 dispatch 权限 |
| infer / terminal readback | 按冻结 feature、model、kernel/profile 和截止时间执行 → 原 terminal output 或明确 pending/error | inference control 保留实际队列和调用代价；恢复取原结果，不用新 generation 重算旧请求 |
| decide / transition | 原 snapshot + 原 output + 明确 model time → 下一 state、建议决策和真实成本 | 数值 kernel 只给 proposal；超范围或不兼容是显式失败，不能静默 clip 成另一个模型 |
| commit | 完整 proposal + expected epoch/revision/frontier → 同一 state owner 的 state 与 receipt | 保留现有原子提交；不确定写入先 readback，同 operation 不重复计作新任务 |
| recover | 原定义表、原 journal、witness、clock epoch 与原 request | 读回原字节和决定；缺少队列测量仍为未知，不能填零 |
| propose update | 已准入训练材料、反馈、掩码和预算 → 完成来源明确的 candidate | 学习 journal 保存真实 attempt 与 completion；不直接改当前 live definition |

这是一套公共语义 ABI；不能把它误写成所有硬件的同一裸指针布局。CPU HIA 数值 ABI、Rust 类型边界、持久化 wire schema 各自版本化，并由同一运行描述关联。[R3] [R6] [R7]

### 2.2 建议的运行接口及谁有权构造

下列名字是设计占位，不宣称已存在导出 API。初期用明确的封闭 kernel enum 和逐项 adapter，避免用任意字节 blob 掩盖兼容性问题。

| 建议接口 | 最少冻结内容 | 所有者/消费者 |
| --- | --- | --- |
| `RuntimeCellDescriptorVNext` | 职责/role 映射、cell/scope、kernel、feature/output/state/time schema、encoder/head/bundle/generation、更新掩码、资源上限 | artifact/run owner 准入；一个 run 固定完整定义表 |
| `CellKernelSpecVNext` | kind、配置、代码/构建身份、数字尺度、舍入、溢出行为、输入输出界、可训练坐标 | 具体 kernel adapter 验证；数值库不自行选择“最新”模型 |
| `CellStateEnvelopeVNext` | 数值 payload 及其 schema、kernel/profile、scope、generation、revision、source frontier、model time、clock epoch、必要 RNG/延迟状态 | 单一 state owner；kernel 获得不可变视图，返回 proposal |
| `CellTimeContractVNext` | 模型时间单位、事件时间、可用时间、输入保持规则、积分分割/调度身份、零时长语义 | 输入 owner 和调度共同提供；kernel 检查可精确表示性 |
| `AdmittedFeatureViewVNext` | 原 request/input/feature/encoder 身份、宽度、尺度、generation、目标 cell 集合、缺失语义 | shared encoder owner 生成；不能靠手工改 generation 标签供另一 head 使用 |
| `CellKernelStepProposalVNext` | 原 state/request 的绑定、数值 output、next state、实际执行成本与状态 | 私有构造的 adapter 产物；state owner 最终核对并提交 |
| `AdmittedCompletedSourceVNext` | 原材料与 completion、真实 attempt/use、原 payload、可消费编码、语义桥接、源当前性 | 从具体真实 journal 的限定 constructor 产生，不提供“填几个 digest 即合法”的公开构造器 |
| `IndependentEvaluationHandleVNext` | 封存候选/基线、输入与标签来源、任务划分、评分规则、评价者及完整成本 | 独立 evaluator 的实际入口消费原样本；模型自身的 VERIFY score 不替代它 |
| selection / activation / consumer receipt | 精确 artifact、兼容 profile、目标 run、来源准入和原选择/激活事实 | 沿用既有 owner；实际运行消费者记录最终执行的版本和输出 |

`CellStateEnvelope` 不是把不可解释 bytes 包起来就结束。每个 kind 的 decoder 必须验证字段、尺寸、数值域、时钟和完整性；旧 sparse decoder 按旧 schema 继续读旧记录。S 无跨步数值状态也仍有 admission、revision 与运行记录；T 的所有演化变量都必须属于 envelope，隐藏 worker cache 不得成为恢复所依赖的唯一状态。

端口类型需要区分连续 drive/prediction、检索结果、动作建议、评价分数和学习建议；用一个任意 JSON 输出掩盖这些差异会使消费者绑定失效。当前 `FrozenCellActionHeadV1` 还要求自己的 feature/action 解释；数值 head 有效不等于能直接进入动作消费路径。A5b 因而从训练前已经绑定 action 含义的 parent 建立新 fixture，没有给旧二维 completion 补零。[R9] [R10]

### 2.3 三种 source-owner 关系必须分开

**输入来源。** feature、Memory/Ledger 数据及其可用时间由原 owner 准入。保留原 source frontier、撤销状态及 canonical payload；不同 source ID 只能排除部分已知重复，不能证明任务统计独立或无泄漏。

**学习完成来源。** 建议以带版本的 sum type 接 `SourceSetRidgeV1`、`TemporalCreditV1` 等真实完成路径，各 adapter 保持原构造前提。A5a 已提供 Completed→严格 HEPTACH1→native JSON 的语义桥接；A5b 使用实际 artifact owner 发布。不能为了兼容旧 consumer 而伪造 ridge receipt，也不能把 publication ACK 当作独立评价或 activation。[R5] [R9] [R10]

**实际消费来源。** consumer 在原 run 的定义表内核对选中 artifact、feature ABI、generation、action 候选顺序和 state profile，留下被执行版本的回执。新 payload 在仓库中存在、成功载入或拥有相同 semantic digest，都不足以证明新任务实际使用了它。现有严格 Agentd consumer 的 temporal adapter 仍须沿实际类型路径完成。[R10]

跨 owner 的 precheck、发布与 postcheck 是顺序观察；除非确有原子协议，不能写成一个跨 owner 事务。A5b 保留 writer result、历史 ACK、source postcheck 和 artifact postcheck 的独立结果，是后续接口也应保持的语义。[R9]

## 3. State、Time 与版本迁移：定义新行为，也保存旧行为

### 3.1 两种时间不能复用一个整数而不说明单位

`monotonic_micros`/deadline 用于实际执行和截止时间；模型时间决定状态演化。当前 HIA temporal 的 `delta = T/256`，最小正步长是 `1/256` 模型时间单位，BE 也不具有精确时间流的分割等价性。若把单位解释为秒，该步长为 3906.25 微秒，不能静默舍入成 3906 或 3907 微秒。[R3] [R7]

建议时间合同包含正有理数 tick 单位 `p/q`、有界整数 tick、输入 zero-order hold/插值规则、每次积分分割的身份；转换使用精确整除，不能表示时显式拒绝或使用另一个有误差预算的新 profile。调度 deadline 仍使用原 monotonic clock，跨进程恢复保留其原 epoch，不将不同机器的 monotonic 值直接相减。

`T=0` 可以校验并返回原数值 state；这不意味着 journal operation 或实际校验成本消失。确认定义“相同总时长”时还应固定事件和输入信息；更多积分 microsteps 不是更多独立观测，其调用成本仍须计入。严格的逐步收缩定理也不能把无限次零时间调用算成物理时间推进。

### 3.2 每种变更的默认处理

| 变更 | 建议处理 | 不能借用的结论 |
| --- | --- | --- |
| 同 kind/schema，只更新合法参数 | 生成新 artifact 与 runtime definition；只对新 epoch/run 生效 | 旧 journal 不自动读取新参数，旧 request 不重新 dispatch |
| 相同语义但换编码或后端 | 独立保留 old/new payload 和共同语义，验证精确或有界差异及 ABI | 字节 digest 不同不能被统一改写；CPU 数值 parity 不等于 owner/recovery parity |
| state 维度、含义、encoder 或时间 profile 改变 | 显式迁移映射 T、独立验证、生成新 state envelope | 不能直接将不同空间的状态相减；shape 匹配也不证明语义兼容 |
| 无可靠迁移 | 创建清楚标记的新 run，按协议重新初始化/重放获准数据 | 空 state 冷启动不是旧 state 的迁移或恢复 |
| 尚有 pending operation | 先按原定义读回或保持 pending，遵守原恢复边界 | 不能清空 pending 来换模型，不能把未知 queue cost 当作零 |

迁移记录最少绑定：原 checkpoint 的完整身份、from/to runtime definition、两个 state/time schema、encoder/profile/generation、迁移程序及构建身份、允许来源、映射输出、原 writer epoch/revision 和迁移结果。若要求函数保持，且输入/时间 ABI 不变，应给出 `T(F_old(x,u))` 与 `F_new(T(x),u)` 的等式或明确误差；若 encoder 或 tick profile 也改变，还须提供输入/时间映射 S，比较 `T(F_old(x,u))` 与 `F_new(T(x),S(u))`，并核对该映射的信息与误差。只拷贝权重不足以处理 optimizer state、状态坐标和路由变化。

第一阶段优先“旧 run 读旧表，新 run 读新表”，复用现有 `CellPopulationRunV1` 的设计。若后续增加 live migration，先冻结一致的源 snapshot，解决原 pending，再以原 owner 的提交/恢复机制安装新状态；旧字节不可变。多 owner 安装和失效若没有统一事务，应记录中间状态和可恢复步骤，而非在报告中宣布一次性原子切换。[R3] [R9]

## 4. 一个可核验的组合引理：冻结连续值子网络的误差与输入状态界

本节是为上述接口给出的**条件性推导**。它属于小增益/收缩估计的简单线性比较形式，相关的一般网络 ISS 理论见 [P2]；这里完整列出所需假设和推导，不声称证明了整个 agent 的稳定性、长期记忆或任务正确性。

### 4.1 对象与前提

取 n 个连续值 state block，`x_i ∈ R^{d_i}`，每个 block 使用事先指定的范数。它们可以来自连续时间模型的离散化，但本节讨论同步、离散的更新：

\[
x_{i,t+1}=F_i(x_t,u_t),\qquad
\widehat x_{i,t+1}=F_i(\widehat x_t,\widehat u_t)+r_{i,t}.
\]

第一条是未量化参考轨迹，第二条是同一个冻结数值方法的量化轨迹。要求：

1. kernel、参数、连接、输入语义、状态维度和更新次序在评价 epoch 内固定；同步步骤无未声明的队列延迟。存在延迟时，先把所需历史并入 state，并重新验证条件。
2. 在明确域 `D × U` 上，对所有比较点都有非负常数 `A_ij`、`B_i`：

\[
\|F_i(x,u)-F_i(y,v)\|_i
\leq\sum_j A_{ij}\|x_j-y_j\|_j+B_i\|u-v\|.
\]

3. 原生执行不溢出、不触发拒绝分支，且一步残差满足 `||r_i,t||_i ≤ epsilon_i`。残差必须覆盖所比较对象实际包含的舍入、系数量化等误差；不能只记录最后一次 store 的舍入而遗漏前面的误差。
4. 两条轨迹都留在 D 中。局部 Lipschitz 常数只在 D 上成立时，需要下一小节的独立不变域检查；先假设轨迹有界再宣称已证明有界会循环论证。
5. 找到可直接核验的正权重 `w_i > 0` 和 `0 ≤ rho < 1`，使

\[
Aw\leq\rho w\quad\text{逐分量成立。}
\]

权重和范数属于 state schema 的尺度约定。估计样本上的 Jacobian 最大值不能确立全域 Lipschitz 界；可以作为诊断，但不能替代第 2 项。

### 4.2 量化轨迹与参考轨迹的误差

定义

\[
E_t=\max_i\frac{\|\widehat x_{i,t}-x_{i,t}\|_i}{w_i},\qquad
\beta=\max_i\frac{B_i}{w_i},\qquad
\epsilon=\max_i\frac{\epsilon_i}{w_i}.
\]

由三角不等式、上面的 Lipschitz 条件和 `Aw ≤ rho w`，逐 block 有

\[
\frac{\|\widehat x_{i,t+1}-x_{i,t+1}\|_i}{w_i}
\leq\frac{\sum_jA_{ij}w_j}{w_i}E_t
+\frac{B_i}{w_i}\|\widehat u_t-u_t\|+\frac{\epsilon_i}{w_i}.
\]

取最大值并迭代：

\[
E_{t+1}\leq\rho E_t+\beta\|\widehat u_t-u_t\|+\epsilon,
\]

\[
E_t\leq\rho^tE_0+
\sum_{s=0}^{t-1}\rho^{t-1-s}
\bigl(\beta\|\widehat u_s-u_s\|+\epsilon\bigr).
\]

若输入差不超过 `delta_u`，则

\[
E_t\leq\rho^tE_0+
\frac{1-\rho^t}{1-\rho}(\beta\delta_u+\epsilon).
\]

这是离散输入状态/误差界，不是输出任务误差界。若另有固定读出 `g` 在该域的加权 Lipschitz 常数 `L_g`，才有 `||g(x_hat)-g(x)|| ≤ L_g E_t`；分类阈值、argmax 和外部效应不自动继承连续界。

**两侧都量化时要改残差项。** 上式的 epsilon 对应理想轨迹与单侧量化轨迹。比较两个不同的量化轨迹，一般需要 `||r_hat-r|| ≤ 2 epsilon_i`，因此使用 `2 epsilon`；只有另行证明了更紧的残差差界才能减少它。完全相同原输入的确定性字节回放可直接验证相等，但它是另一种命题。

### 4.3 绝对状态界与不变域检查

增量收缩不排除很大的常数驱动。还需 `0 ∈ D`、`0 ∈ U`，令 `c_i=||F_i(0,0)||_i`、`c=max_i c_i/w_i`，以及 `||u_hat_t|| ≤ U_max`。定义 `V_t=max_i||x_hat_i,t||_i/w_i`，得到

\[
V_{t+1}\leq\rho V_t+c+\beta U_{\max}+\epsilon,
\]

\[
V_t\leq\rho^tV_0+
\frac{1-\rho^t}{1-\rho}(c+\beta U_{\max}+\epsilon).
\]

可核验的不变域方案是找到 R，使整个加权 ball `D_R={x:max_i||x_i||_i/w_i≤R}` 落在合法执行域内，且

\[
V_0\leq R,\qquad
\rho R+c+\beta U_{\max}+\epsilon\leq R.
\]

用 `D_R` 上已经成立的常数归纳，才得到 `x_hat_t ∈ D_R`。若计算出的 R 超过 profile 的 state 界，这些不变域条件不成立；不能自动 clipping 后继续引用原模型的证明。不同 block 使用欧氏球还是逐坐标界也必须按真实 ABI 区分。[R6] [R7]

### 4.4 如何从局部 kernel 得到 A，以及一个手算例子

例如固定组合

\[
x_i^+=\Psi_i\!\left(x_i,V_i u+\sum_jW_{ij}g_j(x_j)\right)
\]

中，若 `Psi_i` 对自身 state 的 Lipschitz 常数为 q_i、对 drive 为 l_i，`g_j` 为 l_gj，则可取

\[
A_{ij}=q_i\mathbf1_{i=j}+l_i\|W_{ij}\|l_{gj},\qquad B_i=l_i\|V_i\|.
\]

自反馈也必须纳入 `A_ii`。每个 q_i 小于 1 并不够：比较矩阵 `[[0.8,0.3],[0.3,0.8]]` 在 `(1,1)` 方向的增益是 1.1，局部衰减不能证明反馈网络收缩。

相反，令

\[
A=\begin{pmatrix}0.6&0.6\\0.1&0.5\end{pmatrix},\quad
w=\begin{pmatrix}2\\1\end{pmatrix}.
\]

则 `Aw=(1.8,0.7)`，逐分量比值为 `(0.9,0.7)`，可取 rho=0.9。普通未加权第一行和为 1.2，而加权界仍能成立。同输入且初始误差为零时得到 `E_t≤10 epsilon(1−0.9^t)`。这个例子只检查代数，不是新的 Hepta 实验结果。

HIA BE 二维块在固定正 delta 下的 q 为

\[
q=\big((1+\lambda\delta)^2+(\omega\delta)^2\big)^{-1/2}.
\]

它只提供局部自身状态增益；实际组合还需 drive、读出和反馈边。纯末端 Q24 nearest rounding 在 block 二范数中至多 `sqrt(d)/(2·2^24)`；affine head 的 toward-zero 则使用自己的误差合同。native 与 Rust 整数逐位相同，不意味着相对于未量化实数模型的误差为零。BE 与精确 ODE 的离散误差也不包含在“同 BE 方法”的量化比较里。[R6] [R7]

### 4.5 明确不在这个定理内的对象

| 对象 | 为什么不能套用 | 应另做什么 |
| --- | --- | --- |
| q=1 的精确持久 MEM | hold 操作不严格收缩；一般几何误差界的 `1−rho` 分母不可用 | 检查精确 write/hold/read、干扰、容量、撤销及行为使用；精确 copy 可以保持信息，不代表它不稳定 |
| 离散 ACT、top-k 路由、阈值切换 | 决定和外部环境不满足此连续 Lipschitz 假设 | 行为边界、错误/弃权、效应与结果的独立验证；不能以连续状态有界代替 |
| online changing kernel/权重/拓扑 | F、A、范数或维度可能变化，旧界不能跨代继承 | 每个 epoch 单独验证；若未来研究时变定理，需共同 w、统一 rho 和明确切换/迁移条件 |
| 任意异步/延迟网络 | 当前 t 的含义及状态完整性已改变 | 将延迟并入状态并重做组合界，或另用适合该调度的定理 |
| 完整 agent 的学习与环境闭环 | MEM、ACT、学习器及外部输入生成不在当前冻结子网络里 | 独立任务、成本、保持及实际 consumer 证据 |

即使每个时刻分别找到某个 rho_t<1，也不保证存在同一个权重和统一收缩界。迁移到不同状态空间时，应先用显式 T 把旧状态送入新域、界定新的初始误差；不能把两个不同语义的向量直接相减。

rho 接近 1 时，本界的误差放大因子增大；rho 很小时又可能迅速丢失任务需要的历史。持续可塑性论文关注的 layer-wise Jacobian 奇异值，与这里 recurrent state 的收缩增益不是一个指标。两者都需要测，但不能把“更收缩”当作所有细胞更好的统一目标。[P3] [R8]

### 4.6 推论：统一收缩下，早期 cue 的可读取差异会衰减

取两条仅在早期 cue 不同的历史，在该 cue 结束时的加权 state 差为 Delta。此后两条轨迹使用相同输入、同一冻结更新映射，cue 不通过外部记忆、输入或其他隐藏通道重新注入。对满足上述统一收缩条件的未量化轨迹，直接由第 4.2 节取输入差与残差为零，得到

\[
\|x_n^{(a)}-x_n^{(b)}\|_w\leq\rho^n\Delta,\qquad
\|g(x_n^{(a)})-g(x_n^{(b)})\|\leq L_g\rho^n\Delta.
\]

若要在第 n 步仍有固定正输出分辨率 d，并保持有限初始 state 域，则对 `Delta>0`、`0<rho<1` 必须有 `L_g ≥ d/(rho^n Delta)`，或改变上述假设。固定有界的 Lipschitz 读出不能在任意长时段保留该分辨率；增大读出常数则允许更大的最坏情况噪声放大。工程上的替代是非衰减持久 state、明确的外部写入/读取，或另有经过说明的 cue 再注入。单纯延长同一个严格收缩状态的运行时间不会解决这个问题。

这不是对所有 RNN 或全部连续 state 记忆的否定。q=1 寄存、多稳态、非统一收缩系统、重新注入 cue、无界/不连续读出不满足本推论的前提。两个量化轨迹一般只能套用第 4.2 节的双侧残差界 `D_hat_n ≤ rho^n D_hat_0 + 2 epsilon(1−rho^n)/(1−rho)`；误差平台既不能当作可读取 cue 的证明，也不能用于断言量化 state 必然逐字相同。有限位信息保持仍需单独检验。

## 5. `K_trainable = 1/2/4/7/14`：保持七职责的可解释消融

### 5.1 比较参数分化，不偷换职责、信息或状态容量

所有 K 保留相同的七个逻辑职责、encoder、事件及其可用时间、Memory 服务、工具/动作集合、确定性检查、训练反馈和评价器。不能让 K=1 没有记忆或验证、K=7 却额外获得它们；也不能让多模块多试几次，再只记录最好结果。

建议先固定一套可直接实施的共享/解除共享实验族。为七职责各保留两个**逻辑计算 slot**，所有组都是同样 14 个 slot；它们不是 14 个新增职责或持久状态 owner。按职责编号 `r=0..6`、slot 编号 `b=0,1` 定义 `s=r+7b`，各 slot 消费相同约定的本职责输入 `z_r`、职责条件和 slot 条件：

\[
k(s)=s\bmod K,\qquad v_{r,b}=f_{\theta_{k(s)}}(z_r,r,b).
\]

每个职责通过预先固定的类型投影和固定聚合，例如两个连续建议的等权平均，形成相同输出端口；离散选择始终由共同的后续规则完成。K=1 是一个带职责条件的共享模块，K=7 是每职责一个独立参数模块、职责内两个 slot 共享，K=14 是每 slot 独立。K=2/4 的共享分组由同一公式提前固定，不看结果挑分组。

这确实改变计算中的参数共享关系；仅把原来 14 套互不相干的参数塞进一个结构体，不算 K=1。固定共享 encoder、T 的私有 state 位置和总容量，以及可训练坐标集合；各 K 可以消费 S 的读出/drive 端口，只有已明确定义的同一 T 参数掩码才允许进入全部组。所有 slot 必须遵守原输入 ABI，不能对历史完成材料补零改义。

训练使用同一个冻结目标，例如 `L=(1/14)Σ_s loss_s`，同一 optimizer 更新时钟和反馈释放规则。共享模块对各 slot 的贡献按上述规则聚合；不能随 K 增加 optimizer steps 或在循环内重复使用同一新标签。每个 slot 的目标来源、credit 延迟、trainable mask、实际非零更新及被拒更新均需记录。若某职责尚无真实学习入口，只能报告它仍是固定服务/固定模块，不能为凑 K 把它写成可训练细胞。

这是一项**建议的参数共享消融**，不是已经完成的 HIA native 14-slot 实现。当前部分职责的学习/消费链尚未闭合；应先补真实端口和小型流程 qualification，再启动任务评价。

### 5.2 三种预算匹配分别回答问题

| 匹配实验 | 固定项目 | 必须额外报告 |
| --- | --- | --- |
| 总可训练参数匹配 | `Σ_k dim(theta_k) = P`，固定 encoder 不计入可训练 P 但记录其加载/执行成本 | 调整 rank/width 后的真实整数参数数和匹配误差；不能把小头与多个完整基础模型当同预算 |
| 活跃计算匹配 | 每次任务允许的实测调用/算术预算、相同动作/反馈次数 | batch/cache 是否减少物理调用、通信/排队和 wall latency；固定 14 逻辑 slot 不等于 14 次独立物理调用 |
| 全流程预算匹配 | 候选搜索、超参数、训练、评价、编译、迁移和确认的预算向量 | 所有失败候选与选择次数；发现最佳 K 的成本不能从胜出组账本中消失 |

三者不一定能同时严格相等，不能事后用最有利的口径挑结论。应先固定主要匹配目标，再报告其它维度的质量—成本曲线。初始状态容量、记忆可见信息和动作空间在三种实验中都保持相同；独立参数数、实际被更新模块数、state bytes、同时活跃数和部署进程数分别列出。

第二阶段才固定合适的 K，依次比较私有 T 状态、显式寄存/检索、固定与学习路由、局部 credit。不要一次改变 K、记忆、encoder、时间网格和搜索预算后把总差异归于“细胞分化”。各阶段保留 no-update、普通 replay learner、单个条件模块，以及任务适用的 history8/首事件寄存等强基线；ordinary26 仅在其对应的数值任务上比较，不能跨任务直接当成完整 agent 基线。[R8] [P4]

**分化成功判据：** 在未参与分组/超参数选择的任务上，达到预先指定的实际效用增益，且成本、保持和错误约束同时满足。若 K=1 或 K=2 更优，应采用更简单的共享方式；七职责仍然保留，并不因为独立参数模块较少而“失去仿生性”。K 的最佳结果本身不证明 RSI。

## 6. 真正可归因的 RSI 实验：`M/M' × S0/St`

### 6.1 实验对象与四个格子

令 M 为旧改进器，M' 为候选改进器。改进器包括真实使用的更新规则、候选生成/筛选程序及其允许的内部记忆；其产物和调用必须能在后续学习 trace 中观察到。S0 是共同参考起点，St 是已经历前序学习的系统起点。S 包含任务模型参数、encoder、私有 state、允许保留的经验和输出解释，全部以可恢复 snapshot 固定。M 专属 optimizer/cache 的初始化规则应预先规定；不能让 M' 多拿一批历史经验，或隐藏地将其 optimizer reset 收益归于新更新规则。

每个新的评价任务 i，从各自完全相同的起点副本做四次配对运行；预算 B、可用反馈、动作、工具和基础模型固定：

| 起点 | 旧改进器 M | 候选改进器 M' |
| --- | --- | --- |
| S0 | `Y_i(M,S0;B)` | `Y_i(M',S0;B)` |
| St | `Y_i(M,St;B)` | `Y_i(M',St;B)` |

`Y` 是事先定义的任务效用，归一化到 `[0,1]`，例如完整预算内完成学习后在独立任务评价上的成功率。原始错误、损失、代价和失败幅度也必须保存，不能只留下截断后的效用。若用学习曲线面积，评价检查点及其反馈是否可见也须提前固定并计费。

同一任务内尽可能共享问题实例和外生随机条件，四格运行顺序预先平衡；结果不跨格回灌。计算 snapshot 可以复制到隔离评价 run，真实 owner 的 lease/selection 不能靠复制 snapshot 伪造。不同 optimizer/state 语义若需要初始化或迁移，要进入该改进器定义和成本账本，并另有 reset 对照。

定义主要配对效应和交互：

\[
\Delta_0=\mathbb E[Y(M',S0)-Y(M,S0)],\qquad
\Delta_t=\mathbb E[Y(M',St)-Y(M,St)],\qquad
I=\Delta_t-\Delta_0.
\]

首先检验共同起点的 `Delta_0` 是否超过预定最小实际增益；`Delta_t` 检查对已演化系统的适用性和保持。I 可诊断候选是否只适合当前 St。只比较 `M'(St)` 和 `M(S0)` 同时改变方法与起点，无法归因于“更会学习”。交互样本落在 `[-2,2]`，不能误套配对差 `[-1,1]` 的同一个置信宽度。

### 6.2 发现、确认与真正的递归消费

1. 在 discovery 任务上让当前改进器产生候选 M'；保存全部提案、父代、实际生成调用、失败、搜索与人工介入。候选空间可以先限于 credit/optimizer 或记忆设计，不能把任意代码编辑直接当作有效改进。
2. 在 development 任务上选择一个主要候选和阈值/预算；随后封存 M、M'、S0、St、任务生成器/划分、评分代码、成本合同、n、alpha 分配、失败和停机规则。
3. 由独立 evaluator 执行四格确认。它与可训练 VERIFY 职责分开；字符串不同、不同 row ID 或候选自报一个 digest，不构成独立评价者或独立任务证明。
4. 满足预声明条件后沿原 selection/activation 链实际消费精确 M'；旧请求和旧 run 继续原版本，新 run 留下实际执行回执。失败候选保留，未通过不能为了闭合流程而改标签或换基线。
5. 下一代由已经消费的 M' 实际参与产生 M''，在新的确认任务上重复；每代既与父代也与冻结初始方法作可解释比较，记录跨代累计成本。上一轮任务可以转入历史开发材料，但不得再冒充下一轮未见确认样本。

若改动由仓库外工程助手手写，或者只是提前写好的三段学习率日程，成果是项目工程升级/固定训练日程。要报告 Hepta 的递归改进，需要 trace 证明：上代改进器确实生成下一代候选、实际改动了后续学习过程，并通过独立任务确认和真实消费。三代 pilot 可以检查这条数据流，但“三代”或“运行 20 小时”都不是科学充分条件。[R11] [P5]

Hyperagents 将任务程序与改进程序共同纳入可修改对象，ALMA 将记忆 schema、检索、更新程序纳入搜索；它们分别提供方法改进和 MEM/LEARN 的对照动机。Hepta 应与同预算的固定改进器、普通搜索/训练和简单记忆设计比较；引用论文不是本项目已经超过它们的证据。[P5] [P6]

### 6.3 独立任务才是统计单位

一个外层样本包含完整未来学习任务：获准训练反馈、规定的适应预算、独立评价和必要的冷恢复。四格构成同一配对 block；其 token、时间步、cell updates、native calls 和多个指标均不增加独立样本数。

同一底层任务的多次 optimizer seed、不同 horizon、不同网格或同一长轨迹前缀属于内部重复，应先按固定规则聚合为该任务的 `Y_i`。若多个样本共享无法重置的持续状态，则把整条任务序列作为一个单位，并在独立序列间重置。若目标是推广到新任务族，应按独立族或来源分组留出，并据该层次推断；很多同一生成器内实例最多支持该生成器分布的结论。

本轮 temporal-resolution 的不同测试时长共享最长测试序列前缀，四个目标也都经过短窗监督。其八个训练 seed、不同网格、horizon 和目标不能相乘成为更多“独立未来任务”，也不能作为本节 RSI 确认样本。原均值/seed SD 是机制研究的描述性结果。[R8]

MEM 的额外诊断应包含预声明的经验移除、时间错配或内容替换对照，检验行为是否依赖应当使用的经验。它与字节保留和检索成功分别计量。经验忠实性论文说明这一区分具有实际研究价值，但不能把其中有限框架结果扩展为所有 agent 的统一结论。[P7]

### 6.4 固定样本的成功判据与错误预算

对已封存候选，令独立任务级配对差 `X_i=Y_i(M',S0)-Y_i(M,S0) ∈ [-1,1]`。假设在给定此前所有发现历史后，本轮任务按规定独立抽取，n 在结果出现前固定。Hoeffding 界给出保守单侧下界：[P8] [R11]

\[
L_0=\overline X-\sqrt{\frac{2\log(1/\alpha_0)}{n}}.
\]

这是将取值区间长度 2 代入 `Pr(mean(X)−E mean(X)≥h)≤exp(−n h²/2)`；不是新发现的统计定理。本式对应等权任务均值。若使用不等任务权重或更高层的相关任务簇，必须先按实际统计单位重写估计量与界。

一种明确的确认规则为：`L_0 > eta_gain > 0`；St 配对下界 `L_t > -eta_retention`；以及预先列出的成本、重要任务保持和错误上限全部通过。`eta_gain`、允许退化量、归一化函数和主要任务权重在 discovery/development 阶段固定，不能看本轮结果后调整。

同样 n 下，若要对交互 I 作推断，其取值范围宽度是 4，对应半宽为 `sqrt(8 log(1/alpha_I)/n)`。若本轮只把 I 作为诊断，应明确不报告显著性结论。多个 K、指标和跨代声明都要分配错误预算；可沿用总 alpha 的跨代分配 `alpha_t=alpha/[t(t+1)]`，再在当轮各项声明间划分。发现阶段可自适应，确认阶段不能看一眼均值就临时停止并继续使用固定 n 的界；若需要序贯停止，先冻结适合该停止规则的另一套统计协议。

成本规模要事先算清：单个声明取 alpha=0.05，要求上述半宽不超过 0.10，需要至少 600 个独立任务；不超过 0.05，需要至少 2397 个。这里是 `ceil(2 log(1/alpha)/h²)` 的代数结果，**不是功效保证**，也没有包含跨代/多项声明分配带来的额外样本要求。pilot 用于验证流程和估计资源，不能把很多相关步数包装成这些任务。

有限 RSI 主张至少需要同时满足：方法效应通过、预算与保持通过、生成谱系可核验、精确候选被后续学习真实消费，并在后继代的 fresh task 上再次测量。即便通过，也只支持已声明分布和预算下的递归方法改进，不支持无界自加速、所有未来分布或“完全超越所有 agent”。

## 7. 成本与失败：把被选择之前和之后的距离都记账

### 7.1 分阶段成本账本

| 阶段 | 最少记录 | 避免误报 |
| --- | --- | --- |
| discovery / search | 全部候选、父代、proposal 调用、人工介入、失败编译/运行、选择次数 | 不只记录获胜候选，不把外部工程修复算成 Hepta 自身学习 |
| 训练 | 样本/标签来源、可用时间、重复使用次数、optimizer steps、实际更新坐标、MAC/设备秒、token 和调用 | 同样样本量不等于同算力；积分 microsteps 和新反馈分开 |
| 独立评价 | 外层任务数、内部 seeds、每候选评价次数、真实评分成本、未完成项 | native 调用/冷读次数不变成科学任务数，评价者开销不免费 |
| build / qualification | 编译器、依赖、对象与 library 身份、构建时间、数值检查与功能验证 | native 编译成功不等于方法质量改善；保留失败尝试 |
| publication / migration | writer、ACK、postcheck、state 迁移、持久化和冷加载成本 | publish、selection、activation 和实际使用分别记录 |
| 部署任务 | encoder/head/kernel 调用、通信 bytes、队列、实际 wall/process/device 时间、peak resident/state/checkpoint bytes | 逻辑 slot、物理调用和并发加速分别记录；并发不消除总成本 |
| 保持 / 回退 | 旧任务退化、回退触发、恢复读取、丢弃工作和停用候选 | 回退成功不能擦除失败成本，未知测量不能填零 |

总预算应为可核对的向量，例如 `(tokens, device_seconds, CPU_seconds, native_calls, labels, storage_bytes, wall_deadline)`，不是没有单位的一个“计算量”数字。若转成货币或能耗，使用真实账单/计量和明确价格时点；没有测量时记录 unavailable。不同硬件的 device seconds 不自动可加成等价算力。一次性发现成本与在明确部署任务数 N 下的摊销成本同时报告，不能默认 N 无限大。

执行时按用户要求优先使用 heptaruntime 的 Colab/Kaggle；记录实际取得的后端、硬件、启动失败、排队和回退，不把期望平台写成已使用平台。本文没有申请资源或启动作业。

### 7.2 失败、超时和重复执行的处理

候选的编译失败、数值 profile 拒绝、任务超时、预算耗尽、无有效输出和真实错误都进入完整 attempt 表。确认前固定相应效用，例如任务失败记 0，并同时保存原因及原始度量。基础设施中断不能伪造一个任务真值；应按预定规则保留该未完成 block，必要时整组四格重做，原尝试和费用仍在。不得只对候选失败的一格换 seed，或只丢弃不利任务。

同一 operation 的 cold readback 是恢复验证，不是新训练或独立重复；真实重新 dispatch 则是新物理成本，并且须符合原 operation 合同。源码修正、协议更改、阈值改变后使用新结果目录和身份，不覆写旧失败。轮次停止依据预声明预算、有效样本数和功能边界；持续运行的时长本身不充当“全部 blocker 闭合”的证据。

## 8. 下一轮最小闭合单元与接受条件

下面按依赖排列；可以并行准备，接受结论仍逐项独立。本文没有将未完成项标成 PASS。

| 单元 | 具体推进 | 可以关闭该单元的证据 |
| --- | --- | --- |
| 运行描述和旧版本读回 | 从 `CellDefinitionV1` 的 Sparse 绑定抽出版本化 kernel/state/time 描述，保留旧分支和 role tag | 原字节/原 receipt 的旧版本冷读继续成立；不兼容定义在 dispatch 前明确拒绝 |
| 第二个 owned state kernel | 让实际 T kernel 通过同一 prepare/infer/transition/commit 路径，并将完整 state/time 保存到 owner | 独立进程恢复使用原 journal、witness、定义和实际原输入；无 hidden state；不是只调用 `.so` 的数值测试 |
| 完成来源到真实 consumer | 基于真实 A5a/A5b 增加 temporal 的严格 consumer adapter，复用独立评价/选择/激活 | 真实精确 artifact 被新任务消费；旧 run 保持旧版本；拒绝候选不进入运行。当前示例候选更差时保留拒绝，不强行采用 |
| 七职责端口与可训练模块登记 | 绑定职责、role、实例、kernel、参数共享和反馈目标；记录实际更新模块数 | 每个被称为可训练的模块有真实 source、更新和后续消费；其余仍如实标为固定服务 |
| K 消融和任务确认 | 固定上述共同接口/预算和参数共享矩阵，完成 pilot 后封存独立任务确认 | 公开全部 K、强基线、成本/保持及失败；不能按结果再改变模块计数 |
| RSI 跨代确认 | M/M' × S0/St、上代生成谱系、新任务与实际递归消费 | 预声明方法增益和保持门槛通过，费用完整；下一代继续用新改进器并重新确认 |

每个实现切片需要一个明确的失败分支和真实消费者。源码存在、类型通过、数值 parity、durable 恢复、工件发布、统计质量和递归改进是不同接受条件；各自完成后在结果台账中单独更新。

真正执行第 5–6 节前，还需把目前符号形式的 `P/B/n/eta/alpha` 和任务来源填成具体值，形成新冻结协议；本文不冒称已经预注册了尚未选择的预算或任务。核心下一步仍是让已存在的数值与学习能力进入真实 owned state 和 consumer，而非再增加生物学名称。

## 9. 来源与复核范围

### 仓库实现和本轮记录

下列固定提交链接用于区分既有实现与本文建议；本轮新增文件使用相对链接，最终提交身份由集成记录提供。本文没有将历史实验重跑一遍。

| 编号 | 可核对入口 |
| --- | --- |
| R1 | 主线 [cell_role.rs][R1]：十一角色、无权限 capability 描述、`CellDefinitionV2`。 |
| R2 | 主线 [HNMF TECHNICAL.md][R2] §5：七种 functional engram population。 |
| R3 | 研究基线 [cell_population.rs][R3] 的 `open/step/recover_step`；[cell_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-neuron/src/cell_types.rs) 的 Sparse 类型与 `CellStateOwnerV1`；[cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-neuron/src/cell.rs) 的实际 transition。 |
| R4 | [shared_encoder.rs][R4]：不可变 batch、cell membership、encoder 和 generation；[cell_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-neuron/src/cell_head.rs) 的真实 evaluate 与数值范围。 |
| R5 | 本轮 [temporal/handoff.rs][R5] 和 [专用测试](../seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/handoff_tests.rs)：严格完成来源、双编码和描述性评价。 |
| R6 | 本轮 [native head 合同][R6]、[整数 reference](native_head/reference.py)、[交叉复核](native_head/REVIEW_ZH.md)：原整数语义、舍入和数值资格边界。 |
| R7 | 固定 [HIA temporal CONTRACT.md][R7]：二维 BE、Q24、精确时间网格、state 域、误差及零时长语义。 |
| R8 | 本轮 [冻结时间机制协议](temporal_resolution_study/PROTOCOL_ZH.md)、[结果报告][R8]、[全部原指标](temporal_resolution_study/evidence_v1/aggregate_metrics.csv)；[科学图与统计说明](temporal_resolution_study/figures/README_ZH.md)。 |
| R9 | 本轮 [temporal publication adapter][R9]、[lineage](../seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/publication_lineage.rs)、[fixture](../seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/publication_fixture.rs)、[交叉复核](native_head/REVIEW_ZH.md)。 |
| R10 | 固定 [Agentd publication][R10]、[cold-start](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-agentd/src/cell_learning_cold_start.rs)、[cold score](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-agentd/src/cell_learning_cold_score.rs)、[cell_action_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-neuron/src/cell_action_head.rs)：现有消费者的来源和 action 解释约束。 |
| R11 | 固定 [RSI_ACCEPTANCE_CONTRACT_ZH.md][R11]：未来学习任务、共同预算、统计边界；本文补充四格实验和组合接口。 |

### 已核验的主文献

仅将论文作为机制与评价方法的来源；本文接口、消融分组和接受条件是 Hepta 的设计建议，不声称由论文直接证明。以下出版商、作者论文或作者项目页面已在本轮再次打开或通过出版商索引核对。Nature P1 及 Hoeffding P8 的直接全文页未能打开；P1 的引用限定于返回的出版商摘要，P8 以原论文书目信息和标准有界独立变量界的显式代入为限，不声称读完其全部证明或附录。

| 编号 | 主来源 | 本文使用范围 |
| --- | --- | --- |
| P1 | Lu et al., *State space models naturally produce time cell and oscillatory behaviors and scale to abstract cognitive functions*, Nature Communications，2026-11-02。[出版商/DOI][P1] | 结构化多时标旋转基底的研究动机；不能替 Hepta 证明持久记忆和跨网格适用性。 |
| P2 | Dashkovskiy, Rüffer, Wirth, *An ISS Small-Gain Theorem for General Networks*, MCSS 19:93–122 (2007)。[作者预印本][P2]；[DOI](https://doi.org/10.1007/s00498-007-0014-8) | 网络增益与 ISS 的一般背景。§4 是本文逐步写出的更简单、前提限定的线性比较推导。 |
| P3 | Rosseau, Müller, Nowe, *Preserving Plasticity in Continual Learning via Dynamical Isometry*, ICML 2026，PMLR 306:105718–105755。[正式 proceedings][P3] | layer-wise Jacobian 与可塑性；明确区别于 recurrent state 的收缩常数。 |
| P4 | Jwalapuram et al., *The Illusion of Automatically Orchestrated Multi-Agent Advantage*, NeurIPS 2026。[作者 camera-ready 项目][P4] | 保留简单强基线、上下文分离和搜索/验证完整成本；不把论文所测结果外推为全部多 agent 无效。 |
| P5 | Zhang et al., *Hyperagents*, arXiv:2603.19461v2，2026-11-01。[作者论文][P5] | 任务程序与改进程序共同可编辑；有限实验不代表无界 RSI。 |
| P6 | Xiong, Hu, Clune, *Learning to Continually Learn via Meta-learning Agentic Memory Designs*，ALMA，NeurIPS 2026。[作者项目][P6] | 把 memory schema/retrieval/update 纳入可搜索方法，与 MEM/LEARN 的普通设计比较。 |
| P7 | Zhao et al., *Large Language Model Agents Are Not Always Faithful Self-Evolvers*, ICML 2026，PMLR 306:162243–162268。[正式 proceedings][P7] | 通过经验干预区分“保留信息”与“行为使用信息”。 |
| P8 | Hoeffding, *Probability Inequalities for Sums of Bounded Random Variables*, JASA 58(301):13–30 (1963)。[出版商 DOI][P8] | §6 的固定样本、独立有界任务差之单侧保守下界。 |

架构审阅代理独立核对了 §1–4，未发现数学阻塞；其中两侧量化残差与变更输入/时间 ABI 的迁移映射已按复核意见明确。该检查是代数与合同的静态交叉审阅，不是机械化证明，也没有新增 Rust、HIA 或学习实验。

[R1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-types/src/cell_role.rs
[R2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/docs/hnmf/TECHNICAL.md
[R3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-neuron/src/cell_population.rs
[R4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-neuron/src/shared_encoder.rs
[R5]: ../seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/handoff.rs
[R6]: native_head/CONTRACT_ZH.md
[R7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/hia_temporal/CONTRACT.md
[R8]: temporal_resolution_study/RESULT_ZH.md
[R9]: ../seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/publication.rs
[R10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/codex-rs/hepta-agentd/src/cell_head_artifact_publication.rs
[R11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/feee57e21565ac71db95f61cb86b10a2c55580fc/research/seven_cell_audit_20261220_continuation/RSI_ACCEPTANCE_CONTRACT_ZH.md
[P1]: https://www.nature.com/articles/s41467-026-79286-y
[P2]: https://arxiv.org/abs/math/0506434
[P3]: https://proceedings.mlr.press/v306/rosseau26a.html
[P4]: https://multi-agent-eval.github.io/
[P5]: https://arxiv.org/abs/2603.19461v2
[P6]: https://yimingxiong.me/alma
[P7]: https://proceedings.mlr.press/v306/zhao26aw.html
[P8]: https://doi.org/10.1080/01621459.1963.10500830
