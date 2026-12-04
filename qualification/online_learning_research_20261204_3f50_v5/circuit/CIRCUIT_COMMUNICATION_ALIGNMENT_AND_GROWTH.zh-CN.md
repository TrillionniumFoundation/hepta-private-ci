# Cell 如何形成高效 Neural Circuit：通信、坐标对齐、组织增长与实际证据

状态：固定源码审查、原始论文核对与小规模精确数学检查。本文没有运行第三方模型、训练、网络基准或 35 次论文实验；没有把作者报告的性能计为 Hepta 的实测结果。研究核对截至 2026-12-04。当前生产接线候选与原生资格状态分开列出。

## 1. 可行的系统形态与尚未证明的目标

这个方向可以形成一个有用的分布式学习系统：用户授权采集其实际可见的 agent 输入、输出、工具调用及环境结果；本地 Cell 学习有限技能；通过独立评估的候选进入原采用路径；同一表示和完整父模型下的节点可交换明确绑定的更新。工程上已有真实的固定特征 ridge、候选 artifact、来源 owner、训练 journal 与任务 Circuit 作为组成部分。[H1–H4]

“用户越多、Cell 越多，就必然自发形成一个综合所有大模型长处的 foundation model”仍不是这些组成部分推出的定理。还缺少可学习的共享表示、跨任务能力对齐、稳定信用分配、组织结构选择与裁剪、独立分布上的效用证据，以及同质量条件下的完整资源成本。可以将这些变成具体研究目标，不能把节点数量、完成记录或链上奖励直接当成已经学到通用能力。

建议采用两个不同时间尺度：交互关键路径内，在同一设备或紧密互联设备组执行可融合的数值子图；较慢的训练周期中，交换经过身份和数值约束的候选、统计量或路由经验。把每一个小 Cell 都做成跨互联网 RPC，会把微秒级数值工作变成主要等待网络的程序。第三节给出明确假设下的算术比较，它不是 Hepta 性能测量。

| 边界 | 应承担的真实职责 | 当前证据 |
| --- | --- | --- |
| 轨迹捕获 | 采集用户实际允许且可观察的事件，区分教师建议与环境结果 | 有真实 agentd/mock-provider 路径上的有限输入捕获候选；不是任意外部 agent 通用适配已完成 |
| 本地训练 | 固定表示、真实目标、完整父模型下的有限更新 | 113391 的 action-only ridge 已存在；新增异步 owner 候选仍需同源原生门 |
| 本地数值 Circuit | 在统一数值 ABI 下组合、融合、验证相邻算子 | 现有 automation Circuit 主要管理任务状态；不能借其名称宣称数值组合已接通 |
| 远端学习组 | 相同坐标约定下聚合更新，或以实际任务评估选择独立技能 | 同父模型的统计量合并是数值库能力；生产 durable moments-only admission 未接通 |
| 采用与结算 | 验证当前来源、当前模型权限、评估改善与消费者资格 | 完成证明与效用证明必须分别消费；PQ/native 全链资格仍有未闭合项 |

这里的轨迹限于实际可见的数据。一个 provider 的最终回答与公开工具轨迹，不包含它未暴露的隐藏激活、logits 或内部推理过程。只观察到一次动作，也没有自动获得未选择动作的反事实奖励。对缺失信息应明确建模，而不是从日志字段名推定已经可用。

## 2. 原仓库中的 Circuit 到底是什么

本次已经完整读取固定主干 494689d10dde0883f9140b9ed6c42f1c97833fac 下五份相关源码，共 130,400 B，包括 circuit_v2.rs、neural_circuit.rs、对应测试、迁移及导出。另有独立复核回执；这里只重述带精确前提的结论，没有运行这些项目测试。[H1]

### 2.1 当前每个 run 只有一个待执行控制位置

令 U 为一个 run 中 ready 与 claimed activation 的总数。对所审 API 产生的已提交状态，排除外部直接改库：

- start 创建一个 ready，故 U=1。
- claim 将 ready 改为 claimed，不改变 U。
- 一次新的非终结 completion 在同一串行事务中移除一个 claimed，最多增加一个 successor ready。
- exit 移除一个 claimed。
- 精确 completed replay 不新增 activation。

因此归纳得到 0≤U≤1。这说明一个 definition 能表示 DAG，并不意味着其当前 runtime 会并行执行所有满足依赖的节点。不同 run、外部 actor 或嵌套 child 是否并行，是另一层问题，不能被这个局部不变量否定；也不能反过来用多 run 并行证明单 run 已实现并行数值图。

### 2.2 类型与引用的实际保证

所审模块核对端口 schema hash、版本、局部引用、选择边、预算和 fence。它没有因此执行张量语义检查、学习器、实际模型决策概率验证或外部 AuthorityLeaseVerifier。公开 Fleet、Decision、Join、child ID 的一致性与格式检查，不等于对应算子或工具效果已经发生。这是模块边界，不是在没有外部调用证据时声称已发生越权执行。

结构约束也不自动产生学习规则。V1 的 successor 检查 ID、下一版本、parent digest 与 capability 子集；V2 注册具有自己的字节不可变和版本规则。两者不能互借完整语义。V1 转 V2 时，一些 retry/wait 字段没有同形保留，因此来源摘要相等不能作为全部运行语义精化的证明。

### 2.3 崩溃、重放和终止不能被略过

通过此前的非终态、Fleet 时间及 fence 门之后，只有 claimed 而没有 ready 时，claim 查询可返回 None；该分支不会持久化本次仅在内存更新的 fence。不能把 None 简写成“任务已完成”，也不能换新 ID 重跑一个结果未知的外部效果。

精确 completion replay 仍需要匹配 fence，随后才绕过新 completion 的时间检查。历史可读不产生新执行权。预算拒绝发生在 commit 前时，没有提交候选转换；若真正的 commit I/O 返回错误，单凭错误不能断言结果必未持久化。这两种状态必须分开。

静态可构造一个符合形状检查、带合法反馈边却没有退出节点的图；达到预算后，新转换被拒绝，但所审路径不自动将 run 改为 failed/cancelled。这个反例属于源码推导，没有新增执行失败记录。生产数值图接线还需明确停止、取消、未知完成的恢复和幂等消费。

这些现有能力适合管理候选与执行生命周期。要承担真正的 Neural Circuit，还需连接实际 tensor/feature 值、算子实现、数据依赖、调度、信用分配和候选采用，不能只增加图节点名称。

## 3. 先控制关键路径，再讨论分布式规模

对串行关键路径上的算子 i，设本地计算时间为 c_i，跨节点边 e 的启动延迟为 L_e，实际传输字节为 S_e，有效链路速率为 B_e。忽略重试与额外调度时，仍有相应的串行成本：

\[
T_{\mathrm{path}} \ge \sum_i c_i+\sum_{e\in\mathrm{remote}}
\left(L_e+\frac{S_e}{B_e}\right).
\]

若真实计算/传输能重叠，必须对实际依赖 DAG 的关键路径应用边界，不能把全部边都串加；这里的示例明确假定串行。身份验证、序列化、排队和失败恢复一般还会增加成本。

本次用精确有理数核算一个指定场景：64 个 Cell，每个数值计算 10 μs；每次 RPC 启动 20 ms，负载 1,024 B，速率 100 Mbit/s。逐 Cell 远端调用与一次融合调用使用的是分别声明的通信布局。

| 指定布局 | 算术总时间 |
| --- | ---: |
| 64 次串行 RPC，各携带 1,024 B | 1.28588288 s |
| 同设备融合 64 个 Cell，仅一次 1,024 B RPC | 0.02072192 s |
| 相同 64 个 Cell 的纯计算 | 0.00064 s |

这是架构敏感性例子，没有实测 RPC、排队、owner 或 HIA。一次融合负载仍为 1,024 B 是该例的明确假设；实际子图输入/输出可能更大。不能将上表比值写成项目 benchmark。

由此值得实施的方向是：

1. 将高频、低算术量、依赖紧密的 Cell 放进本地可融合子图，限制跨边界中间张量。
2. 远端节点承担足够粗的工作单元，按截止时间、可靠性及实际字节成本选择 placement。
3. 训练候选与模型状态尽量异步交换；交互服务使用已采用、可用且版本固定的快照。
4. 对需要共同适配的参数组采用一致的版本快照，避免新 router、旧 expert 或新 encoder、旧 head 被当成同一个模型。

这里没有规定所有系统都必须集中训练；它规定的是需要对真实通信布局记账。用户节点掉线、异构算力和恶意参与也不能从一个数据中心内模拟实验自动得到保证。

## 4. 最新 DiLoCo–MoE 研究给了什么实质信息

2026-12-01 的原论文 Distributed MoE Pretraining with DiLoCo: Routing Stability Under Infrequent Synchronization 研究同初始化的 8-expert/top-2 小模型，2 或 4 个 worker，稀疏同步间隔 16–256。作者报告的模型约 78M 总参数、17M 非 embedding 活跃参数。结果不能简单概括成“MoE 只多损失 0.02”：该数字比较的是相对于 dense 的额外惩罚，不是相对于同步 MoE 的总退化。[P1]

| 作者导出的配置 | validation loss | 作者脚本投影的每 worker 通信量 |
| --- | ---: | ---: |
| 同步 MoE | 3.6773 | 此表未提供同口径数值 |
| all-H64 | 3.9290 | 30.0692 GB |
| expert-slow-H64 | 4.1418 | 13.7618 GB |
| all-H256 | 4.0642 | 7.5173 GB |
| expert-slow-H256 | 5.0118 | 对本段结论不必补算 |

尤其值得注意的是，all-H256 在这组作者导出结果中同时比 expert-slow-H64 的投影字节更少、loss 更低。单独让 expert 更慢同步并非在这些设置中免费节省通信。作者范围中的晚期 router 对齐，不能直接外推为独立初始化、不同用户数据和不同教师的 expert 自动对齐。[P1][P2]

### 4.1 我们实际核过作者代码，而不只看摘要

固定作者仓库 ethxin0011/DiLoCoMoE_Parallelism 的提交 7b397c94ac5b10ab21430bee39bb1af5c4a0af7b，tree c3e655290d10f9ca8bba6e15b5ad1a0e8835dcc0。本次完整读取 16 份选定文件，共 77,554 B，逐个按 Git blob、大小和 SHA-256 核对；没有 import、运行模型、准备数据或执行训练。[P2]

原 trainer 的 inner step 调用 backward 和 AdamW；outer merge 使用 SGD/Nesterov。每个 worker 持有同一个完整模型架构，训练在同一 GPU 上按 worker 顺序模拟。park-workers 可把未运行的参数和 optimizer state 移到 CPU，但不把它变成真实互联网去中心化训练。

每个 worker 从同一 train.bin 通过不同随机流取样。它不是跨用户任务分布各异的实验。所有 worker 起始参数对应，uniform merge 按相同 parameter index 平均；token-weighted merge 使用各 expert 的 token 计数。这不是独立模型的语义对齐算法。

MoE expert 使用按最大 expert load 补齐的 batched 运算，实际 E×C 工作可大于有效 N×top-k。输出词表 head 仍计算完整分布；“活跃非 embedding 参数”不能替代 FLOPs 或完整资源成本。下面以源码配置的直接算术说明差别，没有构造 Torch 模型：8 experts/top-2 下，活跃 expert 占比小，并不意味着 embedding、输出 head、路由和 padded expert 计算按同样比例减少。

### 4.2 通信与计时字段不能过度解释

paper_digest.py 使用各参数组的 numel×4×同步次数求 comm_GB_per_worker。它是投影的参数发送量，未测网络；没有完整计入接收/广播、拓扑、token 计数、认证、审计、checkpoint 传输。论文的单 GPU 模拟也无法验证真实网络 wall-time 优势。

trainer 的 tok_s 采样发生在当前 merge/probe/snapshot 之前，下一段又可能含上一段开销；它不是完整端到端吞吐口径。DONE.wall_hours 也不覆盖数据准备、环境建立与所有离线评估。我们没有使用这些字段推导 Hepta 加速率。

specialization 指标把 top-1 expert 与 token-frequency bucket 作归一化互信息。data_prep 把最常见的 255 个 token 单列，其余放进一个 bucket。它能描述此路由统计关系，不能直接证明形成了数学、编码、规划等任务组织。

当前 repo 的 README 部分目录描述与实际 src/及平铺 results 结构不一致；公开导出表没有包含所有逐步日志和 checkpoint。该观察限制可复现范围，不据此否定作者结果。没有把 35 条作者实验报告写成我们复现了 35 次。

### 4.3 其他稀疏同步结果应如何使用

Google DeepMind 的 Decoupled DiLoCo 和 MaxText 的 streaming DiLoCo 提供了稀疏同步的两类工程证据。P3 官方 Figure 2 前两个资源图明确使用模拟训练，准确性图使用真实训练；P4 则说明了通过 tc 限制带宽的实际受控网络实验。两者仍使用本地 BP，必须保留各自模型、设备与测量条件，不能把模拟资源图写成跨个人节点的实测加速。[P3][P4]

对 Hepta 的直接启发是记录真实模型状态、同步组、负载、网络路径和完整成本，优先使本地训练与通信重叠。不能把数据中心数 Gbit/s 的实验比例复制给个人节点，也不能将这些论文当作权重编辑已普遍取代 BP 的证据。

## 5. 两个等价模型，直接平均也可能彻底破坏能力

下面是本次独立构造并用 Fraction 算术核验的有限反例。它针对不做坐标对齐的参数平均，不是否定所有模型合并方法。

模型 A 的两个 expert 分别是 f₁(x)=x、f₂(x)=−x，router logits 为 (x,−x)。hard top-1 输出 |x|。模型 B 交换两个 expert 及对应 router 列：expert 为 (−x,x)，router logits 为 (−x,x)。B 同样输出 |x|。

逐坐标等权平均 A 与 B：

\[
\overline f_1=\overline f_2=0,\qquad
\overline r_1=\overline r_2=0.
\]

平均模型对任意 tie-breaking 都输出 0。在 x∈{−1,+1} 的均匀评估上，A/B 的 MSE 为 0，直接平均后的 MSE 为 1。先将 B 的专家和 router 坐标换回 A 再平均，则保留原函数。只重新校准 router 无法从两个已经变成零函数的 expert 恢复输出。

这个问题不限于 expert permutation。单个双线性表示中，两个模型 (u,v)=(2,1/2) 与 (1/2,2) 都满足 uv=1，逐坐标平均却得到 (5/4)²=25/16。相同维度、名称和数据格式并不保证坐标相容。

因此跨 Cell 合并至少需要区分：

- 同一父模型、同一 encoder 坐标、同一目标顺序中的更新：可以讨论直接统计量或更新聚合。
- 语义相近但坐标不同的技能：需要实际 anchor 输入/输出、对齐算法与保持评估。
- 架构/分词/表示完全不同的教师：更适合以真实输出与任务反馈进行蒸馏或选择，不能把参数当同坐标数组平均。

digest/版本绑定可以拒绝不相同的来源；它不是把两个不同来源对齐的算法。新的对齐候选本身还需要保留集、成本和能力退化检查。

## 6. 当前小批量中，充分统计量不天然更省通信

固定表示的 ridge 可以交换 Gram 与交叉项，这是有用的数学结构。但必须比较真正的表示、精度和 batch。

令 d=64，含 bias 后 p=65，动作输出 k=2。若额外设计理想的对称矩阵传输，并假定每个标量 8 B，则数值字节为

\[
8\left(\frac{p(p+1)}2+pk\right)=18,200\ \mathrm{B}.
\]

原 Q24 feature 与 one-hot target 若按同样 8 B 标量传输、bias 由协议隐含，则每行是

\[
8(d+k)=528\ \mathrm{B}.
\]

只有 n≥35 时，这个理想 stats 数值布局才比原始数值行更小。当前冻结 adapter 要求训练/保持两组非空且总量≤32，故训练行 n≤31，数值行最多 16,368 B。对这个实际小批量边界，完整 Gram 交换不节省字节。

而现有私有 stats 实现使用完整矩阵与 checked i128；仅 p²+kp 两个数组就是 69,680 B。18,200 B 是另一种理想布局的比较，不是现有 codec，不代表 FP64 或 64 位整数累积已获相同精度资格。[H3]

以上都未计来源身份、父模型、目标平方项、协议、认证、证明或隐私成本。更大合法聚合批次、已缓存 stats 的增量、稀疏/低秩表达和压缩会改变比较，但必须明确适用条件。不能把“只发统计量”作为普遍省流量的口号。

### 6.1 Stats 本身不是隐私机制

单行 z 含公开固定 bias 坐标 z_last=1，目标 y。若公开

\[
G=zz^T,\qquad C=zy^T,
\]

则 G_{i,last}=z_i，C_{last,j}=y_j，直接恢复该行 feature 与 target。本次数值例 z_nonbias=(3/8,1/4)、y=(1,0) 精确恢复。

这证明该发布方式泄露这些数值；没有声称从非可逆固定 encoder 的 feature 一定恢复完整用户 prompt。多行聚合也没有自动隐私保证，尤其在小组、相邻轮差分或已知其他行时。若加入安全聚合、差分隐私或保密执行，需要把它们作为真实协议与成本，不是换一个统计字段名。

### 6.2 撤回与同父模型条件仍然存在

现有统计库对完整 parent、来源行身份和实际贡献有检查，并能合并或减去真正匹配的贡献。原 durable training owner 的当前 profile 不接受 moments-backed learner；不能用一个 dataset digest 替代完整输入 admission。旧 stats 跨 generation 或换 prior 后，也不能仅重贴标签继续使用。[H3][H4]

删除训练材料、拒绝新使用和消除既有模型影响是三件不同的事。已采用模型若需遗忘某个来源，还需对实际 retained contributions、影响范围或重新训练方案给出证据。历史 journal 可读不赋予新的训练权。

## 7. 更多用户何时增加有效学习量

用户数和 Cell 数可以扩大数据与算力来源，但收益取决于至少三个不同量：新增信息、实际可用计算、以及通过独立评估的改进。

一个简单的均值估计例子说明“样本个数”与“有效信息”并不相同。若 n 个观测具有相同方差 σ²，任意两者相关系数为 ρ，则

\[
\operatorname{Var}(\bar X)=
\frac{\sigma^2}{n}\,[1+(n-1)\rho].
\]

在满足该等相关协方差可行条件且分母为正时，对应 n_eff=n/[1+(n−1)ρ]。n>1 的极端负相关边界 ρ=−1/(n−1) 使均值方差为零，此时这个有限有效样本数表达式未定义，可按极限记为无穷；它不是通常用户轨迹的假设。这是均值估计恒等式，不是 LLM scaling law。它说明大量高度相关的重复教师输出，可能远不如同样数量的独立新信息；不能从网络成员数直接推出有效训练规模。

### 7.1 可观察轨迹与目标必须匹配

行为模仿需要学习 p(a|observed context)。任务优化需要环境结果或足够可靠的评价；未选择动作的反事实结果通常不可见。如果已有路由只选择自身偏好的 expert，单凭这些被选择的日志会产生覆盖缺口。采用 importance weighting 还要求实际已知的选择概率与支持覆盖；记录一个未经实际策略绑定的 propensity 字段不满足此前提。

多个教师也可能在同一输入上冲突。应按可复核的任务结果、约束及保持集决定取舍，不能把“来自更大模型”当作真值。涉及不同 tokenizer、工具语义和上下文可见范围时，还需要实际转换与缺失值处理。

### 7.2 组织形成要有选择、保留与淘汰规则

可以把一个组织表示为已采用的数值图及其资源契约，用被固定的目标评价图的候选改动：新增/合并/拆分 Cell，修改路由或边，改变 placement。然后用未参与本轮候选选择的评估材料比较 incumbent 与 candidate，并保留旧任务约束。

信用分配不能只按调用次数或训练次数。一个候选的贡献可以在明确上下文中比较“有该候选”和“使用 incumbent”时的结果；多节点协同会有交互项，不能把所有单节点边际分数简单相加。全量组合评估过贵时可用预先限定的抽样设计，但它给出的是有条件的统计结论。

这是一条可实现的组织搜索路线，不是现有 Circuit 已完成该算法的声明。用户增长增加候选供给，采用标准决定哪些改变能留下；没有淘汰和全图保持约束，增长也会增加成本、冲突和遗忘。

### 7.3 综合多个教师不等于已获得便宜的单一学生

对同一输出空间上的教师分布 p_k，权重 w_k>0 且和为 1，混合分布满足 p_mix(y|x)≥w_k p_k(y|x)，故

\[
-\log p_{\mathrm{mix}}(y|x)
\le-\log p_k(y|x)+\log(1/w_k).
\]

这只是混合分布的点态 log-loss 界。通常要计算对应教师概率；它不保证每个任务都等于最佳教师，不证明零额外推理成本，也不保证把混合蒸馏成有限学生后保留该界。它具体说明“组合服务”“技能路由”“单个独立 foundation model”需要不同的验收对象。

最终学生必须在关闭教师调用后，在固定独立任务、成本与保持协议下评估；否则可能只是运行时仍依赖教师的服务层。

## 8. HIA 应承担的角色

HIA 若能表达实际算子、数据布局、依赖、精度、内存和资源边界，就适合成为 Cell 数值子图的编译与验证接口。尤其可帮助常见小算子的融合、固定输入下的等价检查、整数溢出约束，以及同一 artifact 的可重复执行。其收益必须由生成后的真实执行证明。

建议的最小数值契约应包含 encoder 的实际身份与 generation、完整 parent head、feature 布局和 target 顺序、数值 profile、缩放/舍入/溢出规则、边界尺寸、资源约束、实现 artifact 和调用结果身份。来源授权仍由实际 owner 提供，不能因为某个 HIA 表达式能运行就自动允许使用对应材料。

HIA 不会自动提供缺失的标签，不会消除跨互联网延迟，不会把参数坐标自动对齐，也不会把局部算子等价升级为全图任务效用。当前 HIA 原生 job 的结果仍为 UNKNOWN，原 job 元数据缺失的观察不能写成成功、失败或可安全重跑；没有另开替代 job 来覆盖该事实。

既有 Q24 推导和有限整数检查是源级/数学证据。没有原生 backend 完成回执之前，不宣称已有 HIA 加速率、机器级全域等价或训练时间优势。

## 9. 权重编辑与无 BP 的结论应限定到真实目标

固定合法特征下的 affine action head，原 ridge 目标有闭式线性代数解，不需要 BP。这是实质能力。原实现已经对多个动作共享一个 Gram 和一次 Cholesky；重复声称“改为共享分解”不能产生新的收益。[H2]

当前进一步的窄优化是减少单位权重 one-hot 路径的重复矩阵形成。原完整 condition/residual、Q24 冻结和保持门均需保留。小批量 dual solve 也有数学机会，但原无穷范数逆诊断、浮点舍入与 Q24 接受集合必须另行限定 profile；不能把实数恒等式当作现有 native profile 的逐 bit 替换。

对整个 foundation model，表示学习与长期信用分配仍存在。DUST 官方代码确实提供 forward-only 的全参数估计，但大量扰动前向和通信是成本的一部分；其公开实现、论文外推与 BP 基线必须按完整口径比较。WeightCode、WSP、SkillVec 等不同方法也有预训练父模型、教师输出、目标优化或表示条件。此前分别固定了作者源码和范围，不能将“某个更新公式不含 backward”推成“总训练比 BP 快且综合所有模型能力”。

应比较达到同一独立质量阈值的总成本：

\[
C_{\mathrm{total}}=
C_{\mathrm{acquire}}+C_{\mathrm{encode}}+C_{\mathrm{train}}
+C_{\mathrm{retain}}+C_{\mathrm{coordinate}}
+C_{\mathrm{verify}}+C_{\mathrm{persist}}+C_{\mathrm{serve}}.
\]

此式是分类账；有重叠计时的阶段不能重复相加。总资源工作还要和实际关键路径 wall time 分开。小矩阵拟合更快可能有价值，但必须看它在真实完整使用中的比例。

## 10. 与当前工程推进的对应

| 项目 | 此次得到的实质结果 | 未由该结果闭合的部分 |
| --- | --- | --- |
| 当前 Circuit | 源码状态不变量、引用边界、恢复/预算约束已明确并独立复核 | 并行数值数据流、实际授权消费者、学习与效用选择 |
| teacher 轨迹接入 | 已固定私有 pre-send 输入、真实 Memory 来源、独立 ModelUpdate lease 与原 journal 的 A/B 候选 | 同源原生资格、生产许可发行路径、通用 agent 适配 |
| 无 BP 局部训练 | 原 ridge/整数 stats/真实保持门已定位；形成优化有可核范围 | 全模型表示学习、完整 wall-time 优势 |
| Cell 通信 | 小 batch stats 字节边界与泄露反例；串行 RPC 关键路径算术 | 实际网络 benchmark、保密聚合、跨节点容错 |
| 跨教师/跨 Cell | 直接参数平均的 permutation 与 gauge 反例 | 可验证对齐算法、独立任务质量和组织搜索 |
| PoUW | checkpoint 计算、过程一致性、相对 incumbent 效用需分离 | 全成本、独立贡献归属、当前采用与结算条件 |
| HIA | 明确有价值的数值契约及融合用途 | 原生 UNKNOWN 的真实结果和可重复加速证据 |

这些未闭合项不是定时续研任务，也不通过拉长实验时长处理。当前真实编译/原测试与各冻结源的审查按实际依赖推进；模型研究优先做能区分假设的最小实验。只有原门或独立证据通过，才把对应项改为已闭合。

## 证据身份与恢复说明

本次小规模 Fraction 算术产生 ALIGNMENT_AND_TRANSPORT_EXACT_RESULTS.json，2,040 B，SHA-256 e7fbcf211bdeac13e52d3f1bd22435cdda8f91b09e5b6d5a2dd062995d7853f4。它检查 expert permutation、双线性坐标平均、单行 moments、静态通信字节及指定串行 RPC 算术；自身算术 wall time 为约 0.000422 s。这不是训练或网络性能。临时目录重置后，依据完整原生成输入、已捕获结果与原计时恢复相同字节，并验证相同 SHA；EXACT_RESULT_RESTORATION.json 明确记录此过程，没有把恢复当作重测。

16 份 DiLoCo 作者源码的完整读取索引 SOURCE_IDENTITIES_FULL_READ_V2.json，SHA-256 5e830850a4326d982c1325f62310b6aa30e3ee63f38face9825db48e145bfb40。源码从既有只读响应恢复并重新校验实际 Git blob；没有重复训练。此前 Circuit V1/V2 报告原正文在临时目录重置后未确认完整存留，本报告没有冒用其文件身份；两份独立 review 原文件已经按原 SHA 恢复，本文的源码结论保留其三个措辞修正。

原论文本次作者结果、源码分析、本次数学检查、未执行提案分别标明。任何名为 reported、projected、source-only 或 UNKNOWN 的记录都不升级为原生 PASS。

## 一手来源

- [H1] 固定 Hepta automation [circuit_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-automation/src/circuit_v2.rs)、[neural_circuit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-automation/src/neural_circuit.rs)、[原 integration tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-automation/tests/circuit_v2.rs)。独立 review SHA-256 0460d4acfc1ef47e972fce7f30e62b74b06374c2c67802226913f7c66de750b7；V2 精度 addendum 5d961fddf40d9b83a8526064d80d63b940e1df3f51493b8db17fb943ef682b9c。
- [H2] 固定 113391 的 [cell_head_ridge.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_ridge.rs) 与 [cell_head_ridge_solver.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_ridge_solver.rs)。
- [H3] 同版本 [cell_head_ridge_statistics_core.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_ridge_statistics_core.rs)、[cell_head_action_only_statistics.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_action_only_statistics.rs)。
- [H4] 同版本 [cell_head_training.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113391e5bb2a6e11f70c9f3fd8f470ab622f3acc/codex-rs/hepta-neuron/src/cell_head_training.rs)。A/B 尚未取得同源原生资格，固定 Bv2 manifest SHA-256 6d9bbd3be21581e0fec3a92438575bb948524fc62f88ea90c36e790c74910c8a。
- [P1] [原论文 2612.01273v1](https://arxiv.org/html/2612.01273v1)，作者设置、结果与限制。文中表格另核作者固定 CSV。
- [P2] [作者固定仓库](https://github.com/ethxin0011/DiLoCoMoE_Parallelism/tree/7b397c94ac5b10ab21430bee39bb1af5c4a0af7b)，尤其 src/diloco_trainer.py、src/model.py、src/metrics.py、src/data_prep.py、src/paper_digest.py 与 results/*.csv。16 文件完整读界见索引，其他源文件不冒称已经全读。
- [P3] [Google DeepMind: Decoupled DiLoCo](https://deepmind.google/blog/decoupled-diloco/)，以及其链接的 [原技术报告 2604.21428](https://arxiv.org/abs/2604.21428)。本次直接读官方说明，没有把未读报告全文作为已核来源。
- [P4] [Google Developers: Streaming DiLoCo in MaxText](https://developers.googleblog.com/distributed-llm-training-across-metros-streaming-diloco-in-maxtext/)。本次直接读取此官方实验说明；本文未引用其数字为项目加速率。

