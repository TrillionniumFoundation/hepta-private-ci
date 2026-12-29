# 七类细胞、共同干细胞与 HIA：本轮研究和实现方向

日期：2026-12-27，America/New_York。源码观察固定于 `6f3fcda027cc4f8c5ee0e7d57b53cdac2c7501d6`，Rust 子树为 `1141229ec2b967bd37577889753cd2983f1e4e7a`。R4–R9 组合候选另有冻结源码和门禁；本文件不把待验证代码计为已通过，也不把研究分支视为 main 的部署状态。

## 一、三个核心判断

**Cell 可以成为 Hepta 的计算、状态和演化基本单位。** 当前 Cell 的准入、状态所有者、参数版本、持久意图、Worker 读回和预算机制已经提供可复用基础。真正的差异应体现为持续感知、持久状态、局部信用、参数采用、组织重构和跨任务经验积累，而不仅是给七个提示词或七个 affine head 更换名称。

**RSI 应当成为可检验的研究目标。** 本轮已经取得完整有限模型 forward/credit/update 的原生执行及连续端点下降证据，但由此不能推导任意任务上的收益、改进器自身进化或对所有 agent 的全面优势。下一阶段的关键是把有效更新送入真实采用路径，再证明后续任务中的能力和总成本有所改善。

**框架需要定点重构，适合保留现有运行时地基。** 需要改进的中心是可执行 kernel/状态/角色绑定、真实 outcome 到学习生产者的连接、异构数值格式、参数与组织版本采用，以及持久记忆的实际消费。继续使用原 Agentd、Cell/Memory/NDU/artifact owners、Worker 和恢复机制；新的 cell runtime 不应重新复制一套调度与数据所有权。

## 二、共同干细胞怎样选择

建议先统一一个生命周期，比较多种计算内核。共同单元应具有明确的输入、状态、参数、信用、输出及成本契约，复用原 `prepare -> infer -> decision -> owner commit` 路径。这里的“共同”是同一种可组合语义，不要求所有实例拥有相同权重、相同递推或相同更新速度。

可比较的起点是：共享编码器上的小型读出/adapter、可训练时序内核（HCSN 与 GRU/SSM 基线），以及通过原持久所有者提供的记忆读写。持久记忆是状态机制，不能简单当作第三个神经网络标签。应先在同一任务流和预算下选计算组合，再讨论规模化；目前没有实验能选出唯一最优的干细胞。

至少区分五种状态：短期推理状态、资格迹、持久记忆、已采用参数、版本/恢复记录。它们分别有不同的 reset、失效、撤回和保留语义。当前原生有限模型的两层连续状态在固定参数、相同外部事件下满足已推导的遗忘界，这使它适合作为受控的短期动力学候选；长期 MEM 还需要可被下一次推理真正读取的持久通道。

附带的 `COMMON_STEM_AND_MEMORY_BOUNDS.md` 给出三个直接适用的结果：相同记忆版本下的瞬时状态收缩，与不同记忆版本长期可区分可以并存；组合稳定性需要完整耦合增益条件；逐个稳定的模块在任意切换后仍可能不稳定。原生舍入则需要完整的一步误差界，不能仅由 Q40 字长断言精确遗忘。

## 三、最新神经科学怎样改变设计

| 一手研究 | 能支持的设计依据 | 在 Hepta 中的具体处理 |
|---|---|---|
| [Yaeger 等，Nature，2026-12-23](https://www.nature.com/articles/s41586-026-11327-4)；[Xiao 等，Nature，2026-12-23](https://www.nature.com/articles/s41586-026-11435-1) | 小鼠视觉皮层 L5 的树突平台电位与快速表征变化、行为学习有关；后一研究观察到新奖励刺激下快速的群体和单细胞变化 | 快慢学习不能按 PERC/MEM 标签硬编码。分别表达资格迹时间窗、教学信号、允许修改的参数块和更新频率；对受保护表征与可塑 adapter 做明确区分 |
| [Francioni 等，Nature，2026-02-25](https://www.nature.com/articles/s41586-026-10190-7) | 树突教学信号反映单个神经元在特定任务中的作用，干预影响学习 | 全局 NDU 定义价值，逐坐标/逐 cell 信用决定方向。分别对照精确信用、对角近似、低秩反馈和标量广播，固定总预算。不能把一个真实 reward 标量当作方向正确性的证明 |
| [Spens 与 Burgess，Nature Communications，2026-06-25](https://www.nature.com/articles/s41467-026-74357-6) | 计算模型将压缩情节、检索和生成网络巩固相结合 | 区分精确事实、压缩摘要与模型重构。MEM 保留原来源和消费版本，PRED 输出推断与不确定性；压缩是否值得取决于写入、检索、生成的总成本与重构错误 |
| [程序记忆重放研究，Nature Neuroscience，2026-07-23](https://www.nature.com/articles/s41593-026-02362-5) | 在所研究的小鼠程序学习任务中，纹状体重放在双侧海马损伤后仍存在；重放内容与后续表现相关 | 允许各 organ 维护自己的合法 replay 提案和预算；原所有者仍记录提交。无需从生物类比推出一个不可替代的全局 MEM 重放调度器 |
| [Panini，ICML 2026](https://proceedings.mlr.press/v306/rajesh26a.html) | 固定基模型、更新外部结构化语义记忆是一条已实证研究的持续适应路线 | 把 exact-key、普通检索和结构化记忆列为强基线，记录写时构造/合并成本，不能只比较回答上下文 token |
| [Modular Memory 立场论文，ICML 2026](https://proceedings.mlr.press/v306/dorovatas26a.html) | 提出结合参数学习与上下文学习的模块化记忆研究方向 | 可作为架构假设；它是立场论文，不充当 Hepta 的训练或部署结果 |
| [Vock 与 Meisel，Nature Communications，2026-12-18](https://www.nature.com/articles/s41467-026-79645-9) | 在研究的网络及任务上，动力学调节与新任务学习表现有关 | 将临界性指标作为候选诊断变量。原文持续学习实验并未由较好新任务表现推出旧任务保留；Hepta 必须分别测两者，且不能混同该文网络输入输出指标与本项目连续时间状态的收缩界 |

这些是研究事实与工程推论的对应关系。它们既不证明七类是生物学最优分类，也不证明 Hepta 已获得相同能力。本轮读取出版者页面、摘要及可检索正文片段；没有复现这些论文的实验。

## 四、七类的实际进度与下一项开发

全参数原生更新已经覆盖冻结模型中的七组输出头；它们尚不是七种已训练成熟的认知功能。当前角色与执行代码分别为 [`cell_role.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f3fcda027cc4f8c5ee0e7d57b53cdac2c7501d6/codex-rs/hepta-types/src/cell_role.rs)、[`cell_types.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f3fcda027cc4f8c5ee0e7d57b53cdac2c7501d6/codex-rs/hepta-neuron/src/cell_types.rs)。

| 家族 | 现有 11-role 映射 | 本轮能确认的基础 | 下一项开发和验收 |
|---|---|---|---|
| PERC | Representation | 共享编码、输入字节成本与 Q24 表征契约；原生输入投影和时序计算 | 绑定 encoder、事件/可见时间、缺失 mask 和量化。让原 encoder 的真实输出进入冻结 kernel，再比较共享/专用 adapter 的同预算收益 |
| MEM | MemoryRead | 持久所有者与版本读回；固定 HCSN 状态的遗忘界已明确 | 实际推理消费原来源的持久记忆版本；比较 exact-key、普通检索和结构化记忆，检查删除、过期、冷重开、保留及错误重构。HIA 承担打分/压缩，写入归原 owner |
| PRED | Predictor | 有限事件模型的原生 forward/credit/update 与连续端点下降 | 将真实延迟反馈绑定到预测时的可见信息，输出校准预测；比较线性/缓存/GRU/SSM/HCSN，分别评价未来预测损失和行动收益 |
| CTRL | Value/Decision/Planner/Router | 原 NDU、候选与预算；R6–R9 连接真实选定结果和原 Cell 状态的候选在资格验证中 | 完成向量信用、scale 与目标身份；HIA 计算动作价值和路由分数，采用前检查原 policy、source 和预算 |
| VERIFY | Evaluator | 原签名评价路径；独立区间求值和二进制复核 | 区分 learned critic、数值验证和独立任务评价。critic 只给建议；记录失败、拒绝、过期和未知，检验校准与真实错误率 |
| ACT | ActionProposal | Advisory Cell 决策；原 Worker、FinalUse、持久意图和读回 | 非零学习后取得真实下一次使用；HIA 输出动作建议，原执行器承担效果。保留幂等、取消、截止、崩溃恢复和成本 |
| LEARN | Plasticity | 原生模型有 37,212 参数、36,992 可写坐标；R9 已审代码连接原 Parameter 队列与持有的 Cell/NDU | 合法非零提案→原 signed Product→typed artifact 采用→新版本 pin→冷重开使用；再做未来任务保留、总成本和改进器交换实验 |

Communication 是所有家族都可使用的横切机制。七类适合作为当前的功能划分和消融起点，不能推导必须恰有七种 kernel、七份基础模型或七个进程。功能家族数、数值内核种类、参数组数、实例数和权限主体数应分别统计。

## 五、需要落实到实际入口的架构改动

1. **版本化可执行绑定。** 七家族映射到既有 role，并绑定 kernel、参数布局/尺度、输入输出 schema、状态 schema、目标、owner、资源预算与 epoch。现有 `CellDefinitionV2` 是描述层，原 `CellDefinitionV1` 仍持有 `SparseConfig`；新描述只有被执行入口实际检查和消费，才算接通。
2. **异构数值 ABI。** Cell 表征通道、eligibility/group、head 参数数目、Reader 文件大小是不同约束。Q40 的 37,212 参数不能按 Q24 重解释，也不能按一个模糊的“256上限”处理。每个 decoder 和 buffer 都明确尺寸、符号、尺度、溢出与拒绝语义；版本不匹配在 dispatch 前拒绝。
3. **原所有者内的学习采用。** ordinary request 的结果进入原有有界队列；同一原 Cell/NDU 状态支撑提案，原签名和评价路径决定接受。持久候选、选择、实际采用和下次使用分别记录，避免把文件写入成功当成模型已经生效。
4. **冷启动与热切换分开。** 已 pin 参数和映射的旧 run 保持其原版本。新 epoch/incarnation 通过新的 prepare 获得新版；冷重开读取原提交和同一参数字节。不能在运行中的对象内换几个 digest 就声称完成热更新。
5. **组织演化复用既有迁移。** split/merge/rewire 需要父状态、参数、路由和恢复语义的联合一致性；复用既有 journal/handoff/rollback。结构改变后的组合稳定性、效果和通信成本都要测，不能只用单个 cell 的测试通过率决定。

当前最短的实质路径是：R4–R9 组合门禁 → 原约束内的非零学习 → typed artifact 的原 owner 采用 → 冷重开真实下一次使用 → MEM/PRED 的未来任务与保留实验。Q40 artifact 适配与原 Q24 非零学习路径并行推进，分别记录资格范围。

## 六、如何决定分化数量与组织规模

七类是当前有依据的工程起点；最优类别数和实例数需要数据决定。以完整配置 `C`（kernel、实例、参数、路由和记忆机制）为比较对象，事前声明任务分布、可见信息与总资源预算。任务价值应来自原评价 owner；训练、检索、评价、通信、重试、恢复和存储都计入成本。

对增加、合并或删除某类/某实例的候选，检查其相对父配置的未来净收益与旧任务退化。功能分工能否带来收益，应使用角色消融、匹配参数/计算预算、打乱连接和局部干预分别验证。一个更大的配置获胜不能单独证明“七类分化”有效；较少通信也不能单独证明组织更聪明。

首个任务组合可围绕 MEM/PRED/CTRL：有可审计来源的持续观测、带延迟反馈的预测，以及有明确读取/计算费用的行动选择。先保留冻结父代、never/no-change、exact-key cache、简单规则和小型模型强基线；确认普通采用路径确实执行，再扩大任务族、kernel 数量和结构搜索。

## 七、怎样把持续学习推进到可检验的 RSI

把父系统版本 `P` 与改进器版本 `I` 分开冻结，评价四种组合 `P0/I0`、`P0/I1`、`P1/I0`、`P1/I1`。每个组合使用同一总预算和相同可见信息，记录候选生成、拒绝、采用及恢复开销，在未参与候选选择的未来任务上比较结果。

改进器贡献可用 `J(P,I1)-J(P,I0)` 分别在两个父版本上度量；交互差分用于诊断特化，不能把正交互当作所有递归改进的必要条件。还要保留不更新、固定更新、状态 reset、参数 reset 和同预算展开搜索对照。两代均取得可迁移的收益并保留旧能力，是有意义的阶段目标；它仍不构成无限自改进或全面超越所有 agent 的证明。

`I1` 的产生必须有真实的父代改进过程和版本记录。人手修改代码、固定选择器换一个分支、增加并发数或延长运行时间，都不能自动计为改进器自身进化。自我修改的对象、采用者和评价依据各自保持可追溯身份，才有可能判断改进来自哪里。

## 八、本次证据入口

- [完整原生更新证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6f3fcda027cc4f8c5ee0e7d57b53cdac2c7501d6/research/cell_system_review_20261227/continuation_r3_f8053/temporal_full_update_v1/native_execution_0001)：385 文件、50 次调用，拒绝案例全部保留。
- [独立连续端点结论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b6f53d4e409dc45beed9c743426395670b256411/research/cell_system_review_20261227/continuation_r3_f8053/temporal_full_update_v1/RESULT_REVIEW_ZH.md)：5 个正步严格下降、14 个零步恒等；限定冻结模型与目标。
- [连续 cascade 遗忘界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5730b47bc2a876d3a8592cfd3639712e2ba4b3e3/research/cell_system_review_20261227/continuation_r3_f8053/stem_state_theory_v1/STEM_CASCADE_FORGETTING.md)：共同固定输入、参数与耦合条件下的解析结果。
- 本目录 `COMMON_STEM_AND_MEMORY_BOUNDS.md` 与 `COMMON_STEM_STATIC_REVIEW.json`：记忆分区、组合稳定性条件、切换反例及 12 项精确代数检查，新增模型/梯度/原生调用均为零。
