# 去中心化 Cell 学习系统：实现边界、推导与后续闭合条件

本记录对应 2026-12-02 的持续审计。它把可复查源码、实际资格结果、数学推导和仍待验证的研究命题分开记录。它不是“全仓语义审计完成”或“所有 blocker 已关闭”的声明，也不以机器持续运行时间计作研究进展。

后续核对的可编辑性、TTT、多个 teacher 与三因子 plasticity 实际入口，见[补充研究](LEARNING_RESEARCH_ADDENDUM.md)。

## 判断

用户使用其他 agent 时，利用经过授权的可观察输入、动作和结果训练本地 Cell，在工程上有可实现路径。当前最具体的路径是：稳定特征接口、共享一次编码、多个受限 readout、真实调用来源绑定、独立评估和显式采用。固定特征下的局部 readout 可以用闭式求解替代 BP。

从这条路径到“用户越多，自动形成更强的组织结构，最终成为独立 foundation model”，仍缺少经过验证的表示学习、跨来源语义对齐、有效贡献准入、路由学习和长期泛化机制。增加用户数、Cell 数或并发度，分别增加数据供给、容量和吞吐；它们本身没有给出质量单调上升的证明。

可追求的研究目标是：在明确任务分布及成本约束下，逐步提高系统自己的表现，并降低对外部 teacher 推理的依赖。是否形成独立基础模型，需要在外部 teacher 不参与推理的新任务上验证。

## 当前源码与证据

| 路径 | 已观察到的事实 | 资格边界 |
| --- | --- | --- |
| [ActionOnly 统计与证书](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/490a882379046996601a99d3c3b807f75becd921) | 320 项原生测试通过、0 跳过；固定父模型下只拟合真实 one-hot 动作标签，冻结 value/uncertainty 参数 | 不认证 teacher、授权或有用性；不同 run/principal 不能在 V1 下直接合并 |
| [Native Q24 目标证书](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/577634d402e8bed8c7e67c8d07b99b80752bb16f) | 329/329 原生测试通过、0 跳过；scoped Clippy/fmt 通过且源码不变；真实 evaluate 回放把 affine gap 延伸为有界 native 目标 gap | 同一训练行、实际 feature/owner/generation 与成功输出域内的证书；不认证 teacher truth、未见收益或新 encoder |
| [共享编码的批量动作接口](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/64b790b87e799adfa184652a9a32020ff10b4a1d) | 324 项原生测试通过、0 跳过；两个旧 port 两次实际编码，新组一次编码，逐 head 完整输出相同 | 已验证数值 adapter；Agentd 持久 group/member admission 接线另行推进，不能复制 N 份 encoder 费用 |
| [实际 Agentd Cell Circuit](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/768ab40a8d7df4b41b54ac8a8c17731006d51171) | 实际 Observe/Decide owner、先落 admission 后计算、保留原结果、未知调用不重派 | 289 pass/6 skip 的 Agentd 包证据；早先 focused run 有两次 fixture 重试；外部 CLI fixture 来自较旧源码，原最后 follow-up 仍 UNKNOWN |
| [终态回放组合](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6fac77b3e43ce8f285e882c0defb8c5e3c1acbd2) | 原 main 的 terminal receipt readback 与计算账本、恢复和时钟检查组合后，Automation 132/132 通过、0 跳过 | 仅资格化九个 Automation overlay 文件，不扩大为整个 Core/CLI/Agentd 重新资格化 |
| [工具终态输出观察](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e6bec50927b7dab246295225f93c8c825a0e331f) | 直接借用真实 handler 返回值；新原子修复仅承认本次 SQLite Inserted witness；Governance 5 项与 Core 真实 handler 1 项控制通过 | 最终 fmt 通过，scoped Clippy 已知超时，仍 OPEN；仅内存元数据、DENY_ALL，无训练许可；后续 provider origin 组合尚待原生资格 |
| [Shared Circuit 持久组合](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5051a3716bc002dd69b56b759c588c859af1b84d) | 全部成员原子准入、私有新 dispatch ticket、一次编码费用与独立成员完成；Automation 136/136 通过、0 跳过 | Agentd 在 600 秒总预算内停在依赖编译，三项新 owner 控制未运行；最终 fix/fmt OPEN，不复用旧包绿结果填补 |
| [跨用户贡献准入审计](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/4a8cbfc750e356f1a0c377efa3ddb1aee72d823d) | 32 个源码 pins；12 个有界控制；区分 family、固定父 cohort、逐行来源及两个身份键 | 诊断模型和源码审计，不是已实现的生产准入或全局反 Sybil 系统 |
| [物理调度可行性](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/244040f44ce302c5b893a965d0244369071c50f3) | 原四秒目标、16 workers、cold 0 保持；当前已观察主机缺原父 cgroup | 未启动 Node 重编译或压力运行，没有把 Cargo exit 0 当 finite_target_met |

批量动作接口的完整 scoped test 命令用时 47.740 秒，nextest 用时 23.824 秒，最终 fix/fmt 没有源码变化。这里没有把这项测试计为学习或模型泛化实验。[SOURCE_MAP.json](SOURCE_MAP.json) 保存本综合记录直接引用的 21 个源文件/证据对象的 exact commit、Git blob、SHA256 和可解析地址；它不是全仓语义覆盖率。

源码分支、源码快照和测试快照不能互换。部分文件因会话工作区重置而从真实原生归档恢复，恢复 commit 使用新身份；部分 publication commit 因连接器不支持原 author/committer 时间而具有新身份。相应记录保留精确 tree、原 commit bytes 和映射；没有把内容等价发布冒称为原 commit SHA。

## 在线轨迹必须来自哪个边界

可观察轨迹应绑定真实模型请求、模型发出的具体工具动作、执行 attempt 和结果。仅凭 UI 文本、终态消息、相同 call ID 或内容 hash，不能补出这些关系。

当前进一步检查发现：StepContext 的 store level 复用 turn ID，不能充当每次 sampling 的唯一标识；Responses Lite 的工具目录可位于 AdditionalTools 输入而非 request.tools；OutputItemDone 可先于 provider terminal receipt 到达，工具也可能已经执行。因此不能在工具结束时读取“最近一条 provider receipt”来认定其 teacher 来源。

这些结论对应 [client.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffe0c1ba74627e4c1ea4c12c60a563fc68d8976f/codex-rs/core/src/client.rs)、[provider binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffe0c1ba74627e4c1ea4c12c60a563fc68d8976f/codex-rs/core/src/model_provider_policy/binding.rs) 和 [sampling context](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffe0c1ba74627e4c1ea4c12c60a563fc68d8976f/codex-rs/core/src/session/mod.rs) 的固定版本。现完整 logical-request digest 已包含 Lite input；所发现的遗漏针对“新增目录投影只 hash request.tools”这一错误设计，不是声称旧完整请求摘要已有该遗漏。

需要在真实请求编码/发送边界冻结完整 typed tool catalog 和 logical request binding，再为每个 physical provider attempt 及其输出 item 关联不可变来源。结果先到、provider 证据后到时，join 保持 Pending；没有对应输出 item 就不产生 teacher 选择。CodeMode 的一个模型程序及其中多个嵌套调用，也应保留父子关系，不能把每个嵌套调用冒充一次独立 teacher 决策。

终态材料目前是 handler 在 PostToolUse 改写前的有界投影。它不必等于最终呈给模型的文本，也不说明整轮任务成功。模仿动作的 one-hot 标签、工具执行结果和任务成功/value 标签是不同监督来源；没有 value 标签时，当前 ActionOnly 路径冻结原参数，不合成零值或父模型伪标签。

## 跨用户聚合需要三层绑定和两个身份

| 层 | 必须绑定什么 | 用途 |
| --- | --- | --- |
| SemanticFamily | 特征坐标含义、动作目录与顺序、标签解释、目标和数值规则 | 判断不同来源是否在学习同一个问题 |
| FixedParentCohort | 实际 encoder/feature ABI、父 artifact、head 身份与 generation、正则化和权重规则 | 判断哪些充分统计量可以相加，确保 prior 只加入一次 |
| Per-row provenance | 原 source owner、源事件、执行 attempt、grant、源/结果收据、撤销状态 | 判断这一行是否真实、被允许使用，并保留其来源 |

OriginEventId 标识原用户事件或其明确子事件；ExecutionAttemptId 标识一次真实执行。只按 attempt 去重会允许同一事件的 retry 多次取得贡献额度；只按原 call/事件去重又不能防止把新输出贴到旧执行收据上。task_id 中的 payer nonce、包含 demand_id 的 output meter 和 caller 自填 row_id，都不能直接替代全局原事件身份。

现 Memory API 支持不同 source owner 分别向同一 consumer/workspace 授予 Replay，但当前 Agentd SharedReplay host 持有一个 store，bound training 的来源关系也针对单一 source。私有 SharedExperienceUse 的 clone 只是快照，使用时仍要由实际 store 检查当前 Memory 与 policy。CognitiveAccess 或 consumer access 构造器不认证用户；不能用别人 ID 构造对象来制造授权。

最小下一步是有界的多源消费组合：每行从其真实 owner 取得可验证的 Replay/use 及原 Generator 关系，再进入共同目标 Cell 的实际 encoder。网络上传来的 feature 数组或 moments 不能重建私有 SharedFeatureBatch 权限。生产 grant 签发、原 Generator 签名、模型 item/attempt 来源和动作标签解释，仍需分别接线。

现 [DecisionReplayBindingV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2ad2026e5cd25a2349fc2ff9cb9f593187024263/codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs) 的签名绑定整个 dataset digest；加入新 Decision 或改变 snapshot/cuts 后，不能沿用旧 relation 作为新 dataset 的签名。新协议宜区分原 Generator 的不可变事件事实、source owner 的精确用途许可、admission owner 的本次 cohort membership。事实复用不等于许可无限复用，也不等于免费重新验签。即使只有一个诚实 owner，同一事件在不同 parent/cohort 可各有合法 membership；贡献 credit 仍需独立、跨 cohort 稳定的 program/purpose/benefit-use 身份。

## 固定特征的 BP 替代范围

令 z 包含偏置坐标，目标矩阵为 Y，固定父 readout 为 P，正则化矩阵为正定 Λ。目标为：

\[
J(W)=\sum_i a_i\lVert Wz_i-y_i\rVert^2+
\operatorname{tr}((W-P)\Lambda(W-P)^T).
\]

定义数据统计量 S=Σ a_i z_i z_i^T、T=Σ a_i y_i z_i^T，则：

\[
H=\Lambda+S,\quad B=P\Lambda+T,\quad W^*=BH^{-1}.
\]

相同固定坐标、父模型、目标和权重规则下，互不重叠样本的 S/T 可相加；父 prior 在最后加入一次。平均各 shard 的已正则化参数或 posterior 通常不等价。现 ActionOnly 实现是受限的 unit-weight、scalar ridge、Q24 输入/参数、i128 moments 与 FP64 solve profile；此处更一般的公式不是对现 API 新功能的宣称。

逐样本维护逆矩阵或 Cholesky 因子可以避免每次完整求解，但也需要约 O(d²) 更新及数值稳定处理。单步只训练线性 head 的 SGD 约为 O(ad)。闭式解省去迭代收敛过程，并不意味着每条样本的任何更新都更便宜。

完整速度比较需要把特征计算、程序搜索、数据准入、统计构建、求解、验证、通信和失败恢复全部计入。复用一次编码的直接关系是：

\[
T_{separate}=N E+\sum_j H_j,\qquad
T_{shared}=E+\sum_j H_j+\delta,
\]

其中 E 是实际 encoder 成本、H_j 是各 head 成本、δ 是组装与账本开销。节省条件为 (N−1)E>δ。当前 identity encoder 控制证明调用复用和数值等价，没有测出真实预训练 encoder 的整体加速倍数。

传 moments 也并非总比传样本小：稠密 Gram 为 O(d²)，小 shard 可能产生比原特征更多的字节。跨节点聚合应先验证语义和授权，再选择缓存、批量与编码形式，不能把 hash 或“小模型”当成零开销。

## 六个精确推导决定了哪些捷径不可用

[exact_obstructions.py](exact_obstructions.py) 使用有理数和实际 Q24 截断规则；[EXACT_OBSTRUCTIONS.json](EXACT_OBSTRUCTIONS.json) 保存执行结果。六项控制耗时低于 1 ms，没有执行模型、GPU、远端压力或 Rust 原生资格。它们是新可复现推导，不是对已丢失旧 commit bytes 的恢复。

| 命题 | 精确反例 | 对设计的含义 |
| --- | --- | --- |
| 同一数据每次换成新 prior 仍在优化原目标 | 参数 1/2→3/4→7/8；原固定目标从 1/2 变成 5/8 | prior revision 要显式改变 cohort；没有产生新数据贡献 |
| 新 row ID 就是新信息 | 同一行复制一份/三份，解为 1/2、3/4，各自 normal residual 都为零 | 数学证书不能验证数据独立性或事件新鲜度 |
| 新 ReLU 列可以完全由旧 Gram/RHS 推出 | 两组旧 Gram/RHS 相同，新列平方和分别 10、8 | 非线性生长一般需要重新取得允许使用的数据或新特征计算 |
| 实数线性变换公式也能无条件搬运 Q24 moments | 同一旧 Gram，经向零截断的 x/2 后，偏置 cross moment 为 −Q、+Q | 精确传输必须另外证明格点/舍入条件 |
| 训练目标下降就说明结构增加了新表达能力 | 重复常量列让目标 1/2→1/3，函数 span 不变 | 改变了诱导正则化；不能把 1/6 当成新能力证据 |
| 减掉当前统计量就消除了所有旧数据影响 | 若 parent 已含 1/2，空当前数据的正则化最优仍为 1/2 | 祖先影响要有相应重算、回滚或其他 unlearning 策略 |

这里比较相同的是数值 Gram/RHS，完整对象中的 row/source/input commitments 可以不同。重复列反例不否认正则化变化可能有泛化收益；它限定的是“新函数空间”的推断。空数据例是数学边界，现 Hepta fit 拒绝空样本，不是该 API 的实际空数据运行。最后一例也不证明 unlearning 不可能。

## 如何形成高效 Neural Circuit

当前 CellEdgeSelector 比较的是预先声明的 direct 或一个 immutable upstream ReLU edge，且分数来自训练目标。当前实际 Agentd route 是冻结的 Observe→Decide。这些是可用组件；自动拓扑发现还需要自己的候选生成、选择和独立采用规则。

[建设性的正交连接生长推导](CONSTRUCTIVE_CIRCUIT_GROWTH.md) 给出一个可复核方案：把候选实际特征在旧训练 span 上的投影去掉，按固定规则规范化，再以闭式 readout 增加连接。它保留旧参数的 prior，精确计算训练增量，并在训练前沿上排除重复列、缩放和加旧特征造成的假创新。七组 Fraction 控制覆盖完整联合解、75 个等价候选、49 个旧 span 候选、非零 prior、分片统计、实际 Q24 刻度破坏正交，以及 rank-deficient 数据不能证明全域函数等价的反例。它尚未作为 Hepta production encoder/profile 接线，也不以训练增量代替 held-out 收益。

[分箱学习器的建设性一致性证明](../constructive_learning_17dd/PROOF.md) 则回答更基础的存在性问题：固定有限维表示、iid 的真实样本、固定 one-hot 语义下，仅用每个 bin 的计数 N 和标签和 S，解 S/(N+1)，就能建立期望超额平方风险 ≤ Aℓ+2^(dℓ)/(n+1)。适当缓慢增加分辨率后，实数版本的风险趋近该表示下的 Bayes 风险。完整有限控制用时约 0.267 秒，明确区分统计假设、维度代价、Q24 精度底、不能从粗 moments 恢复细分，以及无覆盖日志不能识别未选动作收益。

这两个构造不能直接合并定理：分箱目标给每个 child bin 独立的零 prior，正交生长保留旧坐标的原 penalty。把两个 child 系数写成 wL=c+a、wR=c−a 时，其 ridge 为 2λ‖c‖²+2λ‖a‖²，不是旧 λ‖c‖² 加新 λ‖a‖²。要把一致性结论转给具体生长实现，必须额外证明其目标、坐标 metric、样本与精度条件相符。两个小脚本均未执行 Rust 或真实模型，也不产生 PoUW 资格。

建议把同一 feature ABI 和同一输入来源的 head 放在同一执行组中，局部用私有 Arc batch 复用编码。在机器之间交换有语义版本和预算的 Cell 级消息，而不是每个标量神经元一次网络往返。邻接度、队列、组宽和工作集应有硬上限；不同 feature generation 不能重贴标签进入旧缓存。

候选 edge/组织结构的采用需要同时看未参与选择的数据上的任务收益、端到端成本、原能力保持和来源资格。新增 Cell、改变名字、换 key 或重启，不会自动取得新的检验额度。当前 first-argmax 路由没有记录选择 propensity；不能拿这种日志直接声称已经得到无偏的反事实路由收益。

公开的 reservoir/echo-state 理论为“动态状态加线性 readout”的可行性提供了有限而有用的支持：[2018 原文](https://arxiv.org/abs/1806.00797)、[2020 后续结果](https://arxiv.org/abs/2010.12047)。定理讨论特定输入/滤波器类别及适当构造的网络族。它不是当前有界 Q24、hard top-k、阈值稳态与局部 plasticity 实现的自动资格，更没有给出实际任务的样本、容量或训练时间上界。当前代码需单独建立其表示与稳定性条件。

[当前状态算子的逐式推导](POPULATION_MEMORY_BOUNDARY.md) 给出两个源代码允许的反例：decay=1 可永久保留一次脉冲；decay=1/2 也可因向零截断而在相同后续输入下保留一格 Q24 状态差。对 temporal 子状态能建立带量化误差底的界，但不能把它直接扩大为 hard top-k/抑制/阈值联合系统的收缩证明。保留记忆可以是需要的功能；这里明确的是每个理论适用的假设。

## HIA 的实际用途

[HIA_READBACK.json](HIA_READBACK.json) 绑定 PR #949 的 exact head 和 migration blob。当前清单列 433 个组件：432 个有限内核已实现、1 个 candidate；111 个 native foundations；26 个旧包全部部分迁移，0 个允许退役。所有 component/foundation 的 Node integration 标记为 false，九个全项目 gate 均 OPEN。

HIA 可以承载确定性算子、数值和 ABI 约束、编译及原生行为验证。它适合成为 Cell/Circuit 的受约束计算表达与执行层；这项判断是架构推论，不是全链 HIA 已投产的事实。清单同时包含 integer-training-backward、fused loss/gradient/optimizer 和 momentum/weight update，因而语言使用本身不能证明没有 BP。

是否在训练上更快，要比较同算法、同输入、同数值语义和同资源条件下的实际运行。当前九个 whole-project gate 不应成为每次研究都重跑完整迁移的理由；也不能为加速而删除原 Node/四秒/共识资格要求。

## 最新权重编程证据应怎样使用

- [WeightCode v2，2026-11-26](https://arxiv.org/html/2611.25476v2) 展示了在指定任务及保留约束下，程序可构造新计算并迁移到兼容网络。论文将首次程序构造与复用分开：构造会话约 30–130 分钟，所报告部分会话 API 成本约 5–13 美元。它支持研究可复用编辑程序，不支持将编辑视作免费瞬时更新。其主协议还排除了 label-derived solver；本仓 ridge 学习不能冒称已符合该论文的同一协议。
- [语言模型 WSP/ICL，2026-11-23 v2](https://arxiv.org/html/2611.26841v2) 报告六任务、四编辑器、三模型族，部分结果达到同示例微调表现；同时说明 wording 变化和未完成运行影响结论。它支持有条件的上下文能力编译，不给出跨全部模型/任务的统一替代结论。
- [Weights & Caches，2026-11](https://arxiv.org/abs/2611.20174) 的摘要报告从零初始化编程 nanoTabPFN、修复及 KV-cache 编程。20 个 TabArena 数据集的平均 AUC 为 0.849，对照预训练基线 0.876。这是构造统计计算的积极证据；此处仅使用其已读摘要，不声称复核完整实验协议。
- [Edits Without Abilities，2026-11-29](https://arxiv.org/abs/2611.39858) 在十二次小 VLM 编辑中观察到 OCR 输出改善，同时记录技能缺失、评分代理和 held-out 退化问题。其失败范围不能推广成所有权重编程均不可能；它要求我们验证真正目标与未见数据。

权重编辑、闭式 readout、局部 plasticity 和一般表示学习是不同路径。当前最可落地的 BP 替代集中在固定特征的受限 head；对 backbone 的新知识和能力获取，要另立实际对照。去中心化通信本身也有独立技术路线，例如 [DiLoCo](https://arxiv.org/abs/2311.08105)；减少通信并不自动解决恶意参与者、数据授权或有用性奖励。

## Proof of useful work 还缺哪个证明

必须分别回答：真实执行过什么、执行花了什么、结果是否改善声明的任务、这个贡献是否已经计过奖。内容 hash、数值残差证书、真实费用结算和独立效用检验分别处理不同问题。

原整数 residual certificate 约束特定 real-affine ridge 目标的最优性 gap；新 [native Q24 证书及推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/577634d402e8bed8c7e67c8d07b99b80752bb16f/qualification/cell_native_q24_certificate_17dd/PROOF.md) 已增加实际整数 evaluate 回放和向上舍入界，限定成功执行的有界 Q24 head 比较类。它仍不认证 teacher truth、未见任务表现或支付资格。原 Chain 的受资金支持任务费用也不能改称已发行学习奖励。

该新证书的唯一通过快照是 `6778e7d579ee6b7e6fcfe15ade036ac7f8e71c26`；329 项测试、Clippy 和 fmt 的完整四份源码 inventory 相同，整条门约 43.26 秒。首轮缺少显式测试宏 import 的编译失败及全部原始日志也保留。六个本地 commit 以原身份发布，远端 head/tree 与 ref ACK/readback 一致，见 [PUBLICATION_NATIVE_Q24_577634D.json](PUBLICATION_NATIVE_Q24_577634D.json)。发布不是另一次模型或 Rust 实验。

已发布的[序贯效用推导](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/8c5187b132a7fad664268ed963d2bb4747680055) 给出一个可用检验骨架：在明确条件均值零假设、适当有界评分和可预测下注规则下，E-process 支持可选停止；全局候选目录分配总 α 预算。它不能代替数据采样、独立来源、真实成本和全局目录的实际实现。复制数据库、换身份或新 Cell 不应重置该预算。

物理执行也需单独闭合：相同数据库中的一次 admission 不等于跨离线副本的全局唯一执行；超时且无结果时，不能推断未执行、零成本或允许换 ID 重跑。backend 必须提供其自身可验证的原操作读回或 quiescence 机制。

## 接下来可检验的闭合条件

1. **真实 teacher 来源**：normal/Lite 请求目录、logical binding、physical attempt 和每个 item 的来源经真实 streaming→tool dispatch 路径保持；逆序终态、缺失 item 和同 call 重试不能错配。
2. **真实数据使用资格**：各 source owner 的 Replay grant 和原 Generator relation 经实际 currentness owner 验证，生产签发入口不再只有定义；不得靠调用者构造身份。
3. **高效执行**：同源组一次真实 encoder 调用，逐 head 完整结果和边际成本可读回，失败与 unknown 不触发隐式重派；冷恢复和持久 admission 另验。
4. **能力改善**：冻结候选、目标分布、评价和成本规则后，在未用于训练及选择的新任务上取得可重复收益，同时满足保持约束。代码测试数量不替代这一门。
5. **结构生长**：新连接带来的数据/表示变化有真实来源，旧统计不能恢复的量重新计算；采用不只看训练目标下降。
6. **奖励和全局唯一性**：实际贡献目录与反复制/Sybil 边界运行起来，所有尝试成本都能归属，不确定成本不置零；原资金、共识和四秒服务门保持。
7. **独立模型**：系统在外部 teacher 不参与推理时，跨预先声明的新任务族展示能力；更多用户/Cells 的质量与成本变化由有限、预注册的增量实验支持。

这些条件可拆成短的、能区分成功与失败的源码控制和实验。持续研究以问题得到解答、补丁得到验证或反例排除错误路线为进展，不以 20/24 小时跑满某个实验为进展。
