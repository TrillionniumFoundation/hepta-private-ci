# Hepta 细胞系统全仓结构审计、研究判断与 HIA 开发方案

日期：2026-12-23，America/New_York。第五版更新覆盖研究分支14e217d1及修复分支34d1d920；后续冻结稿明确标记未执行。本文区分固定版本源码事实、本次实际验证、条件性数学结论与待执行研究。完成时间和运行时长以原始回执为准。

## 一、结论与推荐路线

Hepta 有建设以 cell 为基本单位的仿生 AI 系统的可行基础。现有私有状态、持久 owner、原请求恢复、版本采用、实际训练和学习协调可以承载这条路线。推荐目标是：让计算单元具有自己的状态、时间尺度、可塑规则、消息合同与资源约束，并让组织结构在独立任务收益驱动下演化。

目前的证据支持“已实现若干可执行部件并形成研究原型”，还不足以确认七谱系共同学习、改进器的多代递归增强，或全面超过现存 agent。下一步最有价值的工作是让不同状态语义的真实 HIA 核进入同一生产恢复链，再以同信息、同总预算的独立未来任务检验收益。

基本设计建议为 **一套共同执行 stem、四种初始内核家族、七个功能谱系、动态实例数量**。共同执行 stem 是合同和生命周期；共享 encoder 是须测量成本与迁移效果的实现选项。七个谱系不要求七份大模型或七个常驻进程。现有框架应围绕状态、内核、日志和实际消费者做针对性重构，保留已经有效的 owner 和恢复基础。

## 二、审计基线、覆盖范围与分支关系

| 对象 | 固定身份／观测 | 用途 |
|---|---|---|
| 初始 main | `e55140041978c97454b0ba0d66f7b6b833e97850` | 主线架构、代码与文档审阅 |
| 中间 main 观测 | `17568f4011b1947a3731dbc764689244b6ef0ac5` | 两项后续提交、150 文件变化均在 HCSN 研究路径；当时 Rust/docs 路径不变 |
| 后续 main 观测 | `8ff72549f6972c29fa4466e1b77be918ad353b83` | 相对17568f4新增10提交、62路径，其中9个Rust路径；联合预测/风险敏感控制已另行审阅，未改变本轮Agentd/neuron/worker-host路径 |
| 七谱系数值研究源 | `cbae9bf26407225452148539dc1cacf6b4ceea1c` | population、数值核、持久 MEM transport/owner、旧学习实验 |
| 本轮 cell 研究审阅起点 | `c7828c267f05a406269b9a65d7851ec73241ce02`，PR #8781 | gate-pair、joint belief、风险核、rollout、Uniform 后验 |
| HIA 集成候选 | PR #8667，head `2855028ae10a302f6a0a193601bb501bdbdbd4ef` | 候选集成状态；不是已进入 main 的生产完成证据 |
| HIA 产品候选 | PR #8733，head `93f49478b7056c33f1dd11ef837af70db24594f6` | 产品与生命周期候选；仍未合并 |
| 旧 canary 修复线 | PR #8779，head `7f89575044851c99995b9eb6ac28e84c8e0b8629` | 与 #8781 的研究发布线分开核对 |

初始 main 完整树清单含 18,174 个路径，其中 codex-rs 10,417、research 4,987、tools 1,047、docs 244、scripts 191；定位到 49 个 hepta crate。远端分支清单包含 5,878 个 heads、5,852 个不同 head 对象。以上是结构盘点，不是逐行读完所有历史分支的声明。

本轮深入审阅覆盖：全仓开发主线和模块组织、Cell 生命周期与调用链、Sparse 状态与 journal、原生 sequence bridge、实际训练/采用、角色合同、七谱系研究源码、最新研究及负面结果、HIA 编译与持久恢复证据、云端计算通道。现有数千分支不能按名称统计研发完成率；未合并候选、源码实现、独立功能资格和产品启用须分别记录。

审阅起点c7828c2的研究根目录没有 `scripts/hepta_cells`，当时通过固定源和归档保存实现。其 `native_gate_pair/summaries/SOURCE_FREEZE.json` 固定 runtime blob `828cd1e867d228f3a6353a70ae0acfd31a8aed7b`，与本次修复的旧 runtime 完全一致。因此该缺口适用于该研究实际采用的冻结源码；不同PR的目录差异不代表研究丢失。本轮后续已实际新增公开HIA消费者脚本，不能把起点目录状态继续当作当前树状态。

## 三、已有系统基础与真实阻塞点

### 3.1 项目远景与架构层次

从当前源码组织与 canonical 开发文档看，Hepta 的长期价值在于把语言／运行时、可恢复状态单元、任务级控制和学习采用接成一套系统。建议保持四层清晰分工：HIA 提供可核对数值语义与原生执行；cell/organ 层管理私有状态、时间尺度和通信；NDU/任务层分配目标、信用和资源；学习与版本层训练候选、独立评估并在下一代采用。组织结构、状态表示和改进器也可以成为候选，但评价规则和完整成本必须可追溯。

V8 canonical 远景是 local-first 的模块化长期学习系统，明确连接请求目标编译、NDU 多尺度偏好与效用、DecisionCell/organ 组合、prompt intervention、Bellman/operator learning、因果学习账本和下一版本采用。注册表里的 40 个模块是源码/数据所有权边界，24 个 CNS organ 是组合职责，七谱系是计算/学习分工；三种数量属于不同层，均不代表这些能力已完成产品验证。建议继续保留 App Server 的真实 session/tool 执行主干，以及每个持久事实的唯一 writer，让新的细胞计算进入已有可恢复调用链。来源：[canonical V8 开发方向](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/docs/DEVELOPMENT.md)。

当前 main 是 Rust/Codex 主干和 Hepta crate 的实际实现，HIA 集成／产品候选尚未合入该固定主线。因此近期路线是沿真实消费者补齐 HIA 内核和恢复语义，逐项替换已获数值与产品资格的部件。对照标准应从“能调用一个工具／输出一个摘要”提升为“状态在真实任务中被消费，错误可恢复，未来收益可测”。单独的 opcode 数、研究文件数、agent wrapper 数或候选分支数均不等于这一闭环。

### 3.2 可以直接保留的基础

`CellPopulationRunV1` 有固定 definition table 和私有作用域，实际步骤经过 enter→infer→decide→commit；已完成请求读取原 receipt，未定请求走恢复。`SequenceReaderHostV2::dispatch_prepared_cell` 是已经实现的 staged native bridge，能够记录 pending、异步运行原生计算并通过 readback/commit。但桥存在不等于 Agentd 已启用该完整生产路径。

`SharedTerminal` 已有训练、发布、加载和预测方法；`LearningIterationCoordinatorV1` 明确分开 Experience、Dataset、Training、Evaluation、Proposal、Selection、NextUse。这是可继续发展的学习执行合同。LEARN 还存在 eligibility 与 modulator 的投影、组限幅／全局限幅、动作反馈配对及四类真实时间尺度，不需要换名字重写一套。

### 3.3 状态与日志是异构分化的主要结构障碍

`CellDefinitionV1.native` 仍为 `SparseConfig`，request、snapshot 和 proposal 使用 `SparseCheckpoint`；prepare 检验 Sparse frontier，decide 构造 `SparseTick` 并调用 `sparse_tick`。换一个模型端口只改变 drive/prediction 来源，不能令持久 pair、ring、SSM 或 GRU 自动成为独立状态核。

更深一层，`CellOwnerJournalV1` 的旧提交记录存 SparseTick，冷恢复重新执行 Sparse 转移以重建 checkpoint。新内核必须有真实的 typed admission、commit 和 replay 语义。仅增加 enum 或把任意 bytes 填入旧字段会破坏旧记录含义。

全 codex-rs 的 `CellRoleV1`、`CellDefinitionV2`、`CellStepReceiptV1` 命中集中在 hepta-types；未发现普通 neuron/agentd 路径依据这些角色合同完成七谱系分派。`PopulationSparseV2` 的存在同样不能充当已启用消费者的证明。名为 cell-population 的参考 CLI 也不能替代真实 owner 消费链。

### 3.4 固定主线的两个消费断点与本轮修复边界

在审计固定主线，Agentd 的 `collect_neural_signal` 直接调用 `sparse_tick` 后丢弃下一 checkpoint，只返回摘要；没有经过 Cell journal。另一个断点是 intuition request 在 neural stage 前被克隆，后续评分仍来自预构造的候选分数。仅改变 envelope 中的摘要，无法证明 cell 的数值输出参与了真实决策。

第一切口应让实际 ObjectiveStart 经既有 NDU continuation 进入普通 inference owner、SequenceReader、Cell journal/readback，再由真正 scoring owner 依据已提交输出生成绑定的评分证据。保持原请求身份与绝对截止时间。Agentd 对 worker-host 目前仅有开发依赖，不能直接提升为普通依赖形成环；组合放在既有上层宿主边界。接通该消费者之后，再加新 journal 版本与真实 MEM 状态；旧 CJ03 保持原义。

本轮 owner 适配候选已经把可配置 ObjectiveStart、真实文件 Cell owner、提交后 checkpoint 和宿主评分端口接入实际 canonical runner，并让普通调用者消费返回的 request；后选择评估候选进一步实现为实际选中 B 的候选及其 context 请求独立评估材料。后选择评估及截止时间修复已通过16项定向检查、Agentd全crate337/337（6默认跳过），最终十二源已推送81f3876；A→B由真实Cell输出决定，旧候选/旧context/provider失败无fallback。原16项属于337项子集。两片内部开发代号 P1/P2 均属于第十一节优先级 P1 的生产接入，不等于该节的信用链优先级 P2。默认宿主 provider、合格的真实 scorer、最终产品准入与第二种持久状态进入Agentd消费者仍有独立出口，不能因测试 fixture 能返回材料而登记为默认产品已经启用。

### 3.5 多细胞组合必须记录实际因果读集

CTRL 可能读取 PRED 第 r 版、MEM 第 s 版，再形成动作。评价必须绑定这组当时实际可用的输出，不能事后用最新状态替换。各 cell 独立 CAS 不构成七细胞原子事务。建议第一版采用有界串行 macro-step，冻结 producer 版本、可用时间、子调用、成本预留与最终提交关系；未知原生结果保留原 intent，等待原请求核对。

## 四、基本 stem 与分化数量

### 4.1 执行 stem 的最小内容

统一记录身份、谱系、profile、kernel/state ABI、参数版本、owner epoch/revision、前驱状态、输入可用时间、状态与消息上限、预算和允许更新范围。内核提交输出和下一状态提案，由现有 owner 负责验证和采用。状态格式升级使用显式映射和新版本，保留旧 V1 编码的可解释性。

四种初始内核家族可延续研究源码已有划分：共享语义小头、时序状态核、持久记忆核、确定性服务。它们共用执行合同，但不必共用同一状态结构或训练算法。

PERC/CTRL 的候选可以包括冻结共享 encoder 加私有小头、共享表示的受控解冻，以及当前开发文档列出的 Laya 候选。旧 421M 方案只是历史设计候选，不应当作当前部署事实。选择依据应包含输入质量、实际共享关系、冷启动、峰值内存、推理和训练成本；不能只比模型参数量。

### 4.2 七是功能谱系数，实例数由实验选择

| 研究谱系 | 当前 `CellRoleV1` 的对应职责 |
|---|---|
| PERC | Representation |
| MEM | MemoryRead |
| PRED | Predictor |
| CTRL | Value、Decision、Planner、Router |
| VERIFY | Evaluator |
| ACT | ActionProposal |
| LEARN | Plasticity |

Communication 为跨谱系职责。一个谱系可以由可训练 DecisionCell 和固定服务组成；确定性检查和外部效果 owner 无须为了仿生而强行训练。

研究 `PopulationPlan` 的 7–128 实例范围、默认 2 个／最多 3 个可塑实例，是特定实验合同。主线另一生命周期实现允许最多 1,024 实例。这些数字属于不同层的资源边界，均不是推荐生产规模或最优数量。

应比较四臂：一个通用计算体承载七个类型端口；固定七谱系；谱系内连续 profile；连续 profile 加受限 split/merge。四臂保持相同信息、工具边界和预先固定的参数、状态 bytes、带宽、总搜索资源上限，同时报告实际消耗；不为凑同预算增加无用计算。记录职责数、逻辑实例数、可训练参数化数与进程数，避免用七个 wrapper 共享一个模型冒充七种已分化能力。

持续分化变量可包含时间常数、eligibility 长度、私有 head rank、稀疏度、回放比例、路由扇出和更新频率。允许拆分、维持、合并和退役；采用取决于未来质量与全生命周期成本。最新发育研究支持多种分化轨迹，但不推出软件系统必须固定七类或不断增殖。[Gao 2025](https://doi.org/10.1038/s41586-025-09644-1)，[Liu 2026](https://doi.org/10.1038/s41593-026-02387-w)。

### 4.3 最新细胞计算研究支持什么设计

2026年7月的[Smart cellular bricks正式论文](https://www.nature.com/articles/s41467-026-75166-7)已经把局部相互作用用于物理模块的形状识别与损伤定位；其模拟分类NCA为98.97%，简单分布式WL基线为100%，因此应比较通信组织、恢复能力及总成本，而非只比较生物命名。2026年9月的[Reasoning with Neural Cellular Automata预印本](https://arxiv.org/abs/2609.36126)和[作者实现](https://github.com/paradigms-of-intelligence/reasoning-nca)进一步支持“共享局部规则＋私有动态状态”的计算单位，但它仍使用BPTT、replay及扰动训练。这里明确保留正式发表与预印本的区别，本轮未复现这两个外部系统。

对于每轮读取前一轮快照、邻域半径至多r的固定图，在相同规则/参数、调度与时间输入及耦合随机量下，可归纳证明T轮后的本地状态只依赖初始半径rT及相应外生输入因果锥。远端发生改变的cell到输出cell的有向距离为d且r≥1时，局部传播至少需ceil(d/r)轮；该结论要求调度/外部通道没有提前泄露远端输入。对Hepta的直接推论是：私有小状态和共享规则可降低参数重复，但严格局部通信仍可能需要更多迭代。受预算约束的长程边、汇聚及广播应作为可比较的组织选项；动态图必须按实际版本与时间记录读取路径。新增推导见研究目录 `CELL_STEM_AND_LOCALITY_ZH.md`。

## 五、七谱系的源码进展与下一步 HIA 开发

| 谱系 | 已核实的进展 | 下一开发切片与验收 |
|---|---|---|
| PERC | 数值化共享语义小头、Q24 仿射投影、missing mask 与版本合同 | 接真实 encoder ABI，测共享载入／缓存；冻结表示、私有小头、受控解冻对照；以未见任务质量和完整 encoder 成本验收 |
| MEM | first/latest pair已进入共同CJ04 owner；真实HIA完成帧、完整结果冷回读与原提交路径已完成资格；另有first-cue、ring-delay和学习型memory研究 | 接入Agentd真实消费者及评分读集；处理原生完成到结果材料同步之间的丢失窗口；关闭／随机／相关／顺序打乱回放同读取预算对照 |
| PRED | GRU/BPTT、对角 SSM；HIA rot2 backward-Euler、参数 profile、受控 temporal cold consumer | 显式 dt、可用性时间、多 horizon 与校准；不规则时间、缺失输入、延迟标签；比较 GRU、SSM、冻结核和完整历史强基线 |
| CTRL | affine/margin 记忆控制；joint belief、state-risk、有限 rollout；有限 HIA 风险核 | 先解决真实生成器模型误差与有界 posterior；同 belief／payload／own-state 下比较 MAP、margin、myopic risk、rollout；再接真实 MEM 和生产 owner |
| VERIFY | 固定检查、独立数值／owner checker、评估尝试账本 | 将完整转移检查接入 admission；故障与合法边界同时验证；测误报成本，保持未来终评规则独立 |
| ACT | host invoke/readback、请求身份、pending、replay/reconcile | 以真实授权任务连接 action 与 outcome；重试／重启不重复执行；正常与打乱反馈归因对照 |
| LEARN | MEM/PRED 参数更新；完整/对角信用差异的9,916项核对及新Q24 HIA核1,306次原生调用；主线资格投影及时间尺度机制 | 局部向量信用绑定原动作／参数；小模型真梯度参考；标量／向量／打乱信用对照；同时测适应、保持和反馈训练总成本 |

`joint_continual_support.py` 最初构造七个 frozen dot 实例，只把 MEM/PRED 替换为实际学习模块。因此不能把七实例清单当作七种能力已经共同训练。

每个 HIA 核先冻结形状、定点格式、舍入、溢出、时间单位、state codec 和完整输入／输出变更合同，再与独立参考比较。原生数值一致、owner 集成和科学收益分别验收。本文中的接口划分是开发方案，不是新增已发布 opcode 的声明。

### 5.1 将七谱系开发落实为四种内核合同

共同 stem 应只承诺有界输入、私有状态、版本化转移和可核对输出；实际计算按四种家族实现。语义小头接 encoder 的真实输出 ABI，并记录共享权重/缓存是否真的共享。时序核接实际 dt、前驱状态和离散更新规则，eligibility 与正向状态分别计量。持久核保留 WRITE/HOLD/READ/RESET 的完整语义及实际读出来源。确定性服务承担转移判定、预算、效果提交和日志恢复。

对 PERC，真实Q24 SequenceReader输出现已进入Agentd的owner和提交后评分，完成跨crate功能资格；输入仍是明确的数值Reader材料，通用encoder接入和感知收益另验。对 MEM，共同CJ04 owner已同时承载Sparse与持久first/latest pair，新增完整结果材料可在冷进程经原commit路径消费。下一片是将这一真实MEM状态接入Agentd消费者；原生完成到材料同步之间的丢失窗口仍保留pending。对 PRED，应优先选已有离散语义清楚的对角/块状态核，再把完整 `(x,v,b)` HCSN 作为另一种profile，独立验证时间步、reset和反向资格。

对 CTRL，下一步要显式区分观测不确定性、动作导致的状态变化和未来查询价值。当前新尺度混合改善部分预测和 margin 收益，但 myopic risk 在同一 D 上更差，说明下一步重点是有限未来值与保首写语义，不能直接把更复杂的 belief 解释成更好的控制。对 VERIFY，应把现有完整纯转移检查作为 owner 准入的共享路径，并保留独立评分、原始失败和合法边界。对 ACT，先在真实授权任务中证明一个效果的提交/读回/重启不重复，再扩展并发。

对 LEARN，先实现可以与完整小模型梯度逐坐标核对的局部向量信用，再研究低秩/稀疏近似和直接编辑。训练对象包括参数、局部规则和组织结构，但每类更新都要绑定原轨迹及其成本。七谱系之间首先使用可恢复的有界串行 macro-step；存在真实异构状态和稳定收益后，再用同预算实验判断异步并行、split/merge 和组织演化是否值得其额外开销。

## 六、最新研究结果：进展与尚未解决的收益问题

### 6.1 已接通的 gate-pair

最新研究保留 18,305 次真实 native 调用（3,072 次共享 head、15,233 次 MEM）、6,144 个 owner 宏事件、12 次冷重放且零新增调用。这是实际执行与恢复资格。实验沿用一个 seed／episode，六条件配对；轨迹、宏事件和时间步不能充当独立科学重复。原批次没有新拟合和新编译，本次重新编译与修复后的资格另行记录。

### 6.2 Joint belief 有算法进展，但选择结果未胜强基线

联合 observer 为每个假设保留权重与条件 first/latest 矩，修复概率状态关联的丢失。v2 的 T 为 1,536 样本，C 为 12,288 事件，S 为 98,304 事件、16 臂；E=0。

| S 上目标，越低越好 | 原始均值 |
|---|---:|
| 强有状态 margin | 0.010703933 |
| Joint MAP | 0.010717673 |
| Joint-risk | 0.010728386 |

joint-risk 相对强 margin 的配对差为 +0.00002445246840；noise_shift_shared 条件退化更明显。删去历史或 own-state 会恶化，只能说明状态有用，不能证明当前风险头更优。该实验实际 native=0，且模型假设与真实 Uniform 生成器仍有差异。保留这些负面结果是下一轮改进的依据。

### 6.3 HIA 风险核、rollout 与精确 Uniform 参考的不同范围

风险核已完成 262,148 次正常 native 调用、10 个预期 SIGABRT 边界进程，16,384 事件的矩、风险和动作精确对齐。40,281 次 MEM 是投影计数，并未实际执行这些 MEM 原语；joint belief 和生产 owner 仍未由这项资格接通。该后端为现有 Python 实现的直接 codegen，不能据此称编译器已 HIA 自举。

Rollout v3 在指定正确模型、完整状态和完整剩余时域条件下有策略改进论证；每步两步 rollout 不自动推出 512 步整体改进。最新 Uniform/Q24 后验使用八假设与精确有理数、最多 8 步和每分量 4096 段，适合作为有界近似的 golden oracle。它尚不是 512 步有界精度实时 observer。

旧实验也保留了重要反例：formal-v2 的 regularized Jacobi NLL 0.646860 仍弱于 ordinary26 的 0.599521；pure-hold learned-Q24 错误 0.298996 高于 centroid 的 0.254761；同槽数并未使动态低通在所有任务上获益。这些结果要求同信息、完整成本的强基线，不能靠更换平均方式消除。

### 6.4 最新 HCSN 的可复用成果

固定 main 17568f4 的文档已记录三状态共享时钟移动网络、全 52 坐标离散反向及因果／分块一致性资格；Q30 边界子核记录 402 工具用例与 28,672 次真实原生反馈调用。这使 HCSN 适合成为 PRED 的另一种时间内核、LEARN 的受限局部编辑算子。完整状态是 `(x,v,b)`，两个输出消息不包含全部可恢复状态；Q30 边界也不能重解释为现有 Q24 checkpoint。

固定特征下的 ridge/RLS、已知内部目标下的编辑均有利用价值，但表示变化后旧充分统计量可能失效；内部目标发现、时序信用、保留评估和失败成本仍须计算。新的 moving 四读出、五种子任务实验在该提交仍是 `sealed_before_new_fitting`。历史 HCSN 48 维准确率 81.33% ± 1.01 个百分点，弱于同维 reservoir 的 86.17% ± 1.22；这些是既有开发结果，不是本轮重跑，也不是独立未来评价。来源：[移动网络](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_moving_network_20261222/README.md)、[移动探针协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_moving_feature_probe_20261222/PROTOCOL.json)、[累计 HCSN 审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/research/hcsn_audit_20261222/README.md)。

### 6.5 本轮新增：固定状态、512 步 Uniform 联合矩候选

本轮实现了八假设有限 bin 观察器，每个 `(假设,bin)` 保存概率质量及 first/latest 两槽各三个联合矩。完整 Uniform/Q24 似然按全部分段积分；shared 保留 bin 级关联，IID 重铺 nuisance 并保留目标边际；外层采用 log 权重。状态绑定模型、bin 数与步数，校验质量、归一化、矩锥和两槽有效概率，没有使用概率 floor 掩盖失败。

最终短资格通过 **128 次精确参考前缀对照和 12 类拒绝**，包括 log evidence、模型权重、事件概率及六矩；原版本和四轮输出保留。指定一维 shared 八步例子的最大矩误差，从 B=2 的 0.1244633 降至 B=64 的 0.000179079；全 IID 对照达到浮点舍入量级。该结果不是所有 512 步历史的统一后验误差保证。

第二个 HeptaRuntime Colab CPU 任务完成固定 **2 seeds × 6 families × 512 steps**、四观察器各三策略，共 12 臂。不同输入事件为 6,144 个，策略决策为 73,728 个，独立 seed 仍只有两个。开发运行 wall 44.5336 秒、CPU 44.0496 秒；最大实测不变量违反 1.8652e-14，无可表示 evidence 归零拒绝为 0。产物已完整取回，runtime 已释放。新训练、native 与科学 E 均为 0。

| 观察器／策略 | 开发目标，越低越好 | 记忆误差 | 观察器数组 bytes | 观察器 CPU／步 |
|---|---:|---:|---:|---:|
| 冻结 Gaussian／已选 margin 0.100 | 0.011442008 | 0.006580685 | 1,008 | 996.1 μs |
| Uniform B=2／风险 | 0.007567224 | 0.002867684 | 960 | 1,118.5 μs |
| Uniform B=16／风险 | 0.006347459 | 0.001647268 | 7,232 | 1,171.5 μs |
| Uniform B=64／风险 | 0.006277380 | 0.001578491 | 28,736 | 1,381.6 μs |

CPU 是同次 Colab 的 Python 参考实测，每观察器共享给三策略；数组排除 Python 对象、模型常数、工作区和轨迹。Uniform 使用声明生成常数及不同假设集合，Gaussian 使用先前拟合参数。**有界候选在这批 D 上降低损失，但这不能归因成同信息、同总预算的仿生架构优势。**

独立复核器不导入被测策略／风险／记忆实现，从空态重放 73,728 个动作与 6,144 个真事件，核对全部值、flags 和调用数，并以整数累积及 Fraction 重算 144 条逐流分数。全部通过，最大分数差 1.735e-18；11 个源身份与 TRACE 也一致。

同一 Uniform B=64 内，MAP 的目标 0.006343756、记忆误差 0.001502940、投影调用 2.42041/步；风险策略目标降至 0.006277380，记忆误差增至 0.001578491，调用降至 2.34945/步。它交换了质量与成本，没有改善全部指标。总体收益主要来自两个 noise-shift family；两个 HOLD-suffix family 无差异，正常 mixed 的记忆误差略升。

两个 seed 内对 Gaussian margin 的平均目标差分别为 -0.00733813 和 -0.00299112，没有据此报告显著性或置信区间。B=16 与 B=64 的目标接近而状态相差四倍，下一轮应保留预算臂，并控制先验来源、假设空间与数值格式。

本轮闭合了固定存储候选运行 512 步的实现缺口。学习参数、全程精度界、同预算未来收益、HIA 后端和产品 owner 接入仍需各自验收。

### 6.6 同一训练信息下重新比较：原先的优势反转

为控制上一轮的参数来源差异，本轮另行实现 Uniform/Gaussian 两种观察器，共用同一批 1,536 条平衡训练样本、相同四种时间假设、16 个 bin 和相同的污染背景。类别均值及两个方差由同一份训练数据估计；非正方差显式拒绝。Q24 有限域之外的概率进入 OVERFLOW，不通过截断重归一化制造证据。训练集身份为 `a58c068e66cf84090d76a5d93feeb98ce97db4aa3bb7fd690bf37f7ea4430efe`；参数和训练统计均保留。

随后在新 seeds 2026122303/04、六个 family、每条 512 步上实际执行 D，共 6,144 个事件、六臂、36,864 个动作、72 条分数。训练 wall 0.05268 秒；D wall 24.07882 秒、CPU 23.44826 秒。两观察器数组均为 3,616 bytes。结果是 **Uniform margin 0.04825823，Gaussian margin 0.01908113；Uniform myopic risk 0.05650117，Gaussian myopic risk 0.01936373**，目标均越低越好。Uniform MAP 和 margin 在该次均值相同。

这是必要的负面结果：上一轮使用已知生成常数的 Uniform 优势，不能外推为同信息条件下的优势。匹配训练后的有限支持观察器在尺度变化时频繁进入背景分量；其 outlier 后验超过 0.5 的比例为 20.7357%，Gaussian 为 0。后者的高斯尾部也不保证真实校准，只说明当前声明模型的适应方式不同。

独立检查共 **112,091 项 PASS**，从空态重放全部动作、核对 73,728 个状态值和对应 flags，使用整数/Fraction 重算 72 条分数且最大差为 0；训练矩也独立核对。完整成功、初始检查器字段错误、修正版本和云端回执均保留。此轮 E/native 仍为 0，两个 seed 不是足够的普适收益证据。来源：[完整同训练信息结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5ba8741ca521273739d0b98518b2bcde2efe4745/research/cell_system_audit_20261223/matched_training_v1)。

### 6.7 冻结尺度混合后使用另一批新 D

针对上一轮开发结果，增加 episode 内固定的尺度潜变量 `λ∈{1,2,4}`，先验各 1/3。Uniform 和 Gaussian 使用相同潜变量集合、同一份已冻结参数和原有时间假设；三分量依据观测 evidence 混合。没有重新读取新训练数据拟合参数，也没有使用 D 的真实 noise-shift 标签选尺度。源码及协议在新 D 前推到 `64248c8`，有限资格随后推到 `c758f11`；实际运行使用新 seeds 2026122305/06。

这次 HeptaRuntime Colab CPU 任务完成 6,144 个事件、12 臂、73,728 个动作和 144 条分数；D wall **81.59744 秒**、CPU **80.84525 秒**。runtime 已实际回收并确认释放。四观察器的同批结果为：

| 观察器 | MAP 目标 | margin 目标 | myopic risk 目标 | 数组 bytes | 观察器 CPU／6,144 事件 |
|---|---:|---:|---:|---:|---:|
| Uniform nominal | 0.03947080 | 0.03947017 | 0.05317930 | 3,616 | 7.12239 秒 |
| Gaussian nominal | 0.01104795 | 0.00947898 | 0.01120091 | 3,616 | 8.31466 秒 |
| Uniform scale mixture | 0.00901469 | **0.00787101** | 0.01880307 | 10,872 | 19.93802 秒 |
| Gaussian scale mixture | 0.01118333 | **0.00862873** | 0.01490426 | 10,872 | 30.50451 秒 |

表中 CPU 是观察器一次更新供三个策略共享的实际消耗，不应乘三；状态数组不包括 Python 对象、工作区和三策略另计的 54 bytes。两个新 seed 上，Uniform mixture margin 对 Gaussian mixture margin 的目标差分别为 −0.00068275 和 −0.00083269。Uniform 的 outlier 后验超过 0.5 的比例从 19.7428% 降至 0.2930%。结果支持继续研究尺度不确定性，但不能据两个开发 seed 宣称优势已普遍成立。

成本同样改变。相对 Gaussian nominal margin，Uniform mixture margin 的目标降低 0.00160797，每事件多用约 1.89182 毫秒观察器 CPU，多存 7,256 bytes。若仅临时把目标写成 `J+λ_CPU·CPU秒/步`，不计其他成本的交点约为 λ_CPU=0.84996；这只是局部敏感性分析，不能代替完整 NDU。myopic risk 在两种 mixture 上均弱于各自 margin，并且 Gaussian mixture risk 比 Gaussian nominal risk 更差。

混合模型具有一个精确但范围有限的性质：`P_mix=Σπ_kP_k`，故任意声明分量的累计预测负对数损失满足 `L_mix−L_k≤−logπ_k`，均匀三分量为 `log3`。它不推出记忆控制损失、任务回报或 CPU 成本的同类界。确定性小规模资格检查 432 条独立潜变量路径、126 项比较和 12 类拒绝；新 D 的独立重放完成 **222,139 项检查**，144 条分数最大差为 0，全部 source/参数身份一致。完整结果与压缩轨迹：[e0195c7](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e0195c74ec913a3c4c412e1e07fc636fa9c35589/research/cell_system_audit_20261223/scale_mixture_v1)。

本轮科学推进依次完成了假设提出、同信息反证、模型修订前冻结、新 D 实验和独立重放。它没有打开未来 E，也没有把依据 D 作出的修订重新称为预先独立的最终评价。

### 6.8 从既有轨迹定位控制损失的持续机制

对已冻结 trace 做只读分解，Uniform/Gaussian mixture 的 risk 相对 margin 的目标分别增加 0.01093206/0.00627553；投影调用罚项反而减少 0.00005501/0.00009342，节省远小于新增记忆损失。差距主要来自 noise-shift，四条 hold-suffix 流的两策略动作完全一致。

Uniform mixture 的 first 错误步数由 margin 的 124 增为 risk 的 745，Gaussian 由 137 增为 542；最长错误段达到 72 步。两核 risk 的 first 错误起点分别有 41/47、24/31 次是在真实 HOLD 时执行 RESET。随后即使真 WRITE 且执行动作也为 WRITE，保首写语义仍只能修复 latest，不能替换错误 first；完整轨迹分别有 162/134 个这样的已观察步。

这确认了实际损失分解和确定性 MEM 持续机制，没有把所有差距归结为短视：trace 未保存完整后验与三动作风险表，模型失配和未来信息价值仍混杂。本轮没有替换动作重跑的闭环反事实。下一最小参考把当前动作之后的可见观测分支纳入有限 Bellman 计算；同可见分支的潜在路径必须先合并，再选择未来动作，避免让 controller 看见隐藏真事件。完整有限 belief 与当前七矩布局的适配另行证明，不能直接宣称已有尺度模型多步控制器。

完整只读分析、逐流表及代码：[9ecea28](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9ecea288092ba8acf5acf889f2c69ca7efc37318/research/cell_system_audit_20261223/scale_mixture_v1/diagnosis)。

### 6.9 有限未来值已完成可见信息资格

新参考使用完整有限后验，对当前之外 0、1、2 个阶段计算精确 Bellman 分数。它在未来潜在路径具有相同可见 `(observation,payload)` 时先合并，再取最小值；实际 MEM 只沿所选假设动作更新，环境转移核保持被动。h=0 在数学上退化为原两槽矩风险和投影 calls，未声称 NumPy 近同分时逐 bit 相同。

三个小模型共九个 case、27 个根动作分数，与独立穷举的 2,529 棵可见历史策略树和 38 条累计潜在路径逐项精确相等；另有十类非法输入或预算耗尽拒绝且原输入不变。在保首值例，h=0 选 RESET，有后续区分信息时 h=1 选 HOLD；将两隐状态的未来观测合并后仍选 RESET。因此参考没有把不可见真事件泄漏给 controller。

实测最大为 43 个决策节点、16 个逻辑 live posterior atoms、30-bit 检查点标量。4,096-bit 约束只覆盖明确检查点/输入与存储值，不代表所有 Fraction 临时运算；work_units 也不是 CPU 指令数或硬 wall 上限。这次没有新 D、训练或 native 调用。源码、独立复核及实际格式回执已推：[c885356](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c8853564a298f6bac51355b40e613d5bea040715/research/cell_system_audit_20261223/finite_future_v1)。

### 6.10 七矩可闭合有限未来值，但必须按标签保存

前一完整后验参考已进一步压缩为每个隐藏标签的一行七矩：`(w,v_first,m_first,s_first,v_latest,m_latest,s_latest)`，分别记录标签质量、有效质量、一阶与二阶未归一化矩。两个有效质量在当前 MEM 合同下相等，保留七个槽位是接口选择，不是最小维度定理，也与七种细胞谱系的数量无关。

成立条件明确：外部核 `K(g',event,payload,observation|g)` 只能依赖已保存的标签；实际 MEM 动作不能改变该外部核；损失为两个槽的平方误差及有效位误差之和。WRITE 对 first 的矩变换是 `(v,m,s)→(w,m+p(w−v),s+p²(w−v))`，对 latest 是 `(v,m,s)→(w,pw,p²w)`。这些变换线性；先按未来可见 `(observation,payload)` 合并并归一化后，再选择后续动作。由即时损失只依赖这些矩、可见分支概率和后继矩也只依赖这些矩，可逐层归纳得到有限 Bellman 值相同。

实现使用精确 Fraction，当前只接受当前之外 h=0/1/2、至多8个标签、64条模型边、16个观测符号。冻结后的实际资格 **22个 case、66个根动作成本与完整后验逐项相等**，14项非法输入/预算拒绝，原输入修改数为0。两组不同协方差或高阶结构但同矩的后验，在三种 horizon 下动作值仍相等；这六个配对复用前述 case，不另算独立实验。资格进程 wall约0.265秒，内部约0.150秒，未据此报告加速比。

两个反例限制该结论：仅存全局七矩会丢失标签与记忆的关联；若未来观测取决于理想记忆是否等于零，则相同一二阶矩仍可产生不同观测分布。因此当前带连续 nuisance 相关性的尺度观察器不能直接套用。规划树增长、Fraction 临时值开销、真实 wall/RSS 上限也没有被七矩闭包消除。当前没有新的 D/E、HIA 调用或持久 owner 提交。

源码、条件证明、冻结材料与实际资格已推：[b9daa71](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b9daa713ff8ed179f4bb7a64b9ce795798dcc913/research/cell_system_audit_20261223/moment_future_v1)。根审阅特别核对了整数 payload 的可实现二阶矩范围、有效位同步、先合并再取最小值以及反例与实现输入域的分离。

### 6.11 未归一化矩保持有限动作值，消去分支条件归一化

进一步保留每个可见子分支的原始质量。若根质量为w、子质量为s_z，则条件可见概率为π_z=s_z/w；把即时损失和调用成本都按当前质量计量后，未来项直接累加各可见分支的未归一化最优成本，不再乘一次s_z或π_z。仍须先合并同一可见观测/payload的隐藏来源，再取最小值。有限horizon归纳给出 `Qbar(αμ)=αQbar(μ)`；正质量保持动作与同分顺序，零质量按约定返回全零成本/HOLD，不能当作正常生产后验。

六源冻结后只执行一次资格：原22基准乘四个正质量得到88个情形，加上ε=2^-80且根质量1/17的3个稀有分支和3个零质量情形，合计 **94个情形、282个动作值对照、18类拒绝**。完整后验/原条件矩参考各实际调用25次，成本精确误差与动作分歧均为0；旧22基准同时匹配原封存结果。拒绝包括合法4096-bit输入经计算变成4097-bit时明确报预算不足，不返回近似动作。所有科学源及七个固定引用前后不变。

这消除了对应参考中的10,332个条件矩标量归一化位置，但固定损失除法、Fraction约分、整数矩输入验证仍存在。内部raw root/branch矩的峰值98个标量不包括调用方原belief、Python对象或日志，不是RSS。总功能wall300.988561ms、CPU298.233202ms；没有受控性能试验，不据此报告加速比。

原始75,663-byte包40成员全部保留，扩充118,509-byte包增加4项取回/冻结回执。只读回收核对全部282成本、91个正质量情形的结构计数、3个零质量与18拒绝，没有重跑规划器。该片没有新T/D/E、训练、native或owner提交；随后独立冻结并执行的HIA h=0整数动作值核见6.12。源与完整记录位于研究分支 `unnormalized_moment_v1/`。

### 6.12 当前动作值已落成真实HIA整数核

在上述被动、可分损失合同内，h=0只需当前全局矩；未来转移仍须保留标签。新增核把有限有理原子测度表示为总质量与七个整数未归一化矩，而非要求权重是整数样本计数。输入120 bytes、输出64 bytes、workspace为0；范围固定为质量0至4096、尺度L为1至2048，以及分子不超过分母、分母不超过2²²的非负调用成本。整数网格矩下界使用固定12位商展开；没有新增汇编器除法实现。

三动作输出共同分母和各自非负分子，平局顺序为HOLD、WRITE、RESET。逐项推导控制中间量范围，并在写出前验证输入合同；正常返回的拒绝路径不写输出。零质量按数学约定返回HOLD和positive_mass=false，不代表可作为正常生产后验采用。缓冲区仍有可访问、稳定和不相交的调用前提，零写拒绝不是进程崩溃时的硬件事务原子性。

十个科学源及八个固定引用冻结后，在ROG只执行一次B3构建和一次原生资格：**2,549次真实f0调用，其中2,492合法、57拒绝**。合法情形包括1,620个L=1穷举项、600个边界组合、256个固定生成器情形及16个分数均值的整数凸包端点。全部整帧和外围guard与独立有符号整数参考一致；2,402个正质量向量同时对照条件矩和未归一化Fraction参考，另90个零质量向量对照未归一化参考，合计**14,682个精确标量比较，差异为0**。57个拒绝全部零写。

共享库25,384 bytes，SHA-256 `5dff95df60c484f85f0b041b43ce68196e2aa666642ef6a4c5683b7d0a0b4d31`。B3构建wall120.587058ms、资格wall383.577193ms/CPU381.899457ms、ctypes调用区间总计3,138,152ns；这是一轮功能资格，不是受控性能或相对加速结果。无观察器运行、新T/D/E、训练、真实MEM调用或owner提交。

原始213,540-byte归档的71个成员完整保留；扩充294,711-byte归档增加8个取回与审阅记录。主代理独立核对70个清单成员、5,098条输入/输出记录及全部原比较计数，没有重跑原生核。实际just fmt通过且19个文本保持不变。21文件分四个小提交发布至[07c87f7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/07c87f71d09e785555c014192ddd5b13ee22497b)，原件与范围在 `moment_h0_native_v1/`。这关闭了当前步精确动作值的HIA数值出口；有界未来搜索和真实消费另有验收。

### 6.13 区间规划可以依据误差界提前停止

在相同h=0/1/2有限模型内，以单步上界C=4/5+cost构造未展开部分的原始质量区间。展开后，下界不降、上界不升；可见分支合并后再取后继最小值，不重复乘概率。若一个动作的上界已经小于其他动作下界，并按既定同分顺序处理严格不等式，则可提前返回精确选择；允许误差分支单独报告单位质量后悔界；其余预算耗尽情形明确返回action=None。

本轮按执行前六源冻结和独立审阅，在HeptaRuntime Colab CPU只执行一次：**882次合法调用、2,646个精确成本包含比较、21类拒绝、1,800个字面阶段上界检查全部通过**。其中380次未决、490次精确动作、3次允许误差动作、9次形式零质量。91条预算前缀全部单调；固定最大预算使原25个有限情形完全展开。输入、六源和五个引用均保持不变。远程查询曾超时，恢复后查回原作业，未重派发；产物完整收齐且runtime已释放。

同25个情形，完整展开合计1,087个节点步骤，精确提前停止降为832；14/25个情形少展开。允许误差1/100时为826，15/25少展开；两组在本批固定情形上的实际后悔均为0，但允许误差合同不能因此改称精确。专门保留epsilon=1的零展开反例：选择HOLD而完整参考为RESET，真实后悔9/100，报告界4/5；它仍有16个逻辑初始化work单位。

资格wall7.036355398s、CPU7.021077290s；169峰值节点和182行引用是逻辑计数，子进程25,156 KiB峰值包含参考和记录，不是planner独占状态。无受控wall加速比较。原始129,054-byte云包23成员，完整1,390,889-byte资格JSON保留所有882条记录；主代理取回时只读核对，没有重跑规划器。研究源码和证据见 `bounded_action_v1/`。未使用新T/D/E、训练、native或owner调用；折扣尾项、真实模型偏差和实际宿主成本继续单独纳入下一资格。

### 6.14 模型误差已纳入有限动作与无限折扣的条件界

有限规划在声明模型内成立，还需计入 PRED 的模型偏差。设两模型在相同完整策略可见历史与动作上，条件期望阶段代价差至多 \(e_c\)，下一可见联合核的总变差距离至多 \(e_p\)，阶段代价位于 \([0,C]\)，且可用策略类相同。条件必须统一覆盖相关历史与动作；如果代价或 reward 向策略可见，它也必须纳入该联合核，不能仅以观测均方误差或开发集平均误差替代。

当前阶段后还有 \(H\) 步，令 \(S_H(q)=\sum_{t=0}^{H}q^t\)。按共同可见前缀的概率递推，有

\[
B_H=C S_H(\gamma)-(C-e_c)S_H\!\left(\gamma(1-e_p)\right).
\]

固定策略、最优值与固定首动作值的模型偏差均不超过 \(B_H\)。名义有限 \(\delta\) 次优动作的真实有限后悔界需要 **\(\delta+2B_H\)**；只加一次模型误差会在已保留的两动作同分例失败。对 \(\gamma<1\)，无限值偏差为 \(C/(1-\gamma)-(C-e_c)/(1-\gamma(1-e_p))\)。真实阶段另有共同下界 \(m\) 时，有限首动作到无限首动作还需尾宽 \(\gamma^{H+1}(C-m)/(1-\gamma)\)。每次实际到达的历史都满足同一无限动作误差，且真实状态转移已确认，才可再给出闭环累计界。

七个科学源先冻结后，在 HeptaRuntime Colab CPU 执行一次：**4,320 个网格情形、72,900 个独立递推阶段、3,456 个无限余项与 3,456 个动作组合公式核对全部通过**；另有 12 个两倍误差反例、2 个零代价上界及26类输入／位数拒绝。两无限接口各拒绝864个 \(\gamma=1\) 情形。完整4,360条原始记录与19成员云归档均已只读重核，未重跑科学资格；实例已释放。

冻结网格中，线性上界与上述精确条件界的最大比值为100；这是界的紧度比较，不是模型预测或任务控制的实测改善。good/bad 递推见证位于 \([0,C]\)，不能把它与额外 MEM 阶段下界的公式核对拼成一次实际 MEM 控制实验。资格 wall 5.152154579秒、CPU 5.147774009秒；辅助函数接受至多4096-bit精确有理检查点、\(H\le64\)，既不估计实际 \(e_c/e_p\)，也不输出动作或扩大原 planner 的 h=0/1/2 资源合同。

19个源码／证明／原始证据文件已分五个小提交发布至 [4932d2a](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4932d2a97683f3d96569fbd01364cbb1274b2a82/research/cell_system_audit_20261223/model_error_bounds_v1)。原始云包2,665,138 bytes，SHA-256 `6cf83c891dd6034dd76782bb2c658a2a53be715365eb8797c467c12bd712eee0`。实际仓库格式化成功，17个文本文件保持字节不变。真实模型误差的测量、未来任务和生产消费者仍是后续实证工作。

### 6.15 无限折扣动作区间已执行，较高折扣下仍大量未决

新增一次性折扣尾项适配。令每步成本上限C=4/5+c，最小调用成本m=2c/5，原始质量W，折扣0≤γ<1。每个当前动作的无限成本下界，是有限下界与有限最小调用成本的较大者，再加Wmγ^(h+1)/(1−γ)；上界是有限上界加WCγ^(h+1)/(1−γ)。适配依据完整无限成本重新判断动作。相同模型、belief、实际memory、payload、h、折扣和成本共同构成语义上下文，有限规划与适配共用逻辑work预算。W=0仅返回形式零测度结果；未决时`action=None`。

真实HeptaRuntime Colab CPU资格包含 **2,641次合法调用、7,815个正质量动作包含检查、1,728个预算前缀检查、1,440个质量缩放检查、288个horizon检查、48个反复采用恒等式检查和15个拒绝**。四个冻结小型机制产生48组无限期参考，合计1,512个固定小状态策略检查；运行时不读取这些参考。主代理在原始2,752行记录上独立只读核对区间、动作、上下文和资源统计。

实际分类为 **1,960未决、558精确动作、87 epsilon动作、36形式零质量**。γ=0.9和0.99各648个正质量调用全部未决；γ=0.5为556未决、18精确、87 epsilon，另9形式零。因此几何尾界虽正确，仍不能满足这批较高折扣case的实际控制需求。645个已返回的正质量动作在四个参考机制中实际regret均为0，只是本批资格的结果。

资格进程wall为3.428548939秒、CPU为3.425338465秒，包含全部参考与检查，不是规划器速度比较。原始包211,397字节、28成员；先前无可用runtime及Kaggle只读HTTP错误均保留，后续使用合法可用qiqian账户完成唯一执行并释放runtime，另一个仅规划request没有执行。16份文本经实际`just fmt`保持字节不变。下一步以合法后续策略收紧上界，并继续校准模型误差；源码与全部结果已推至 [703efcb](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/703efcb632d65f343531c801ef8463cd78fe2485/research/cell_system_audit_20261223/discounted_tail_v1)。

### 6.16 固定HOLD策略可收紧高折扣上界，但存在明确预算代价

新增一个可解析评价的合法继续策略：先执行当前候选动作，随后一直HOLD。外部tag/event/payload仍按原被动核演化。三个至多8×8的标准精确线性系统求出折扣occupancy矩，再按固定实际MEM状态计算无限损失。根动作的额外调用成本只在根修正一次；γ=0回到当前动作成本。当前零质量但以后可达的tag仍在系统中，合法负均值和valid-zero保持。

设原同context动作区间为[L_a,U_a]、根动作后永远HOLD的精确值为U_H(a)，则新上界取min(U_a,U_H(a))，原下界不变。它收紧的是同一次原子调用的区间；额外解析工作会占用总预算，所以不推出相同总预算下优于原planner。未证实的动作仍为None，γ=1在无限API中拒绝。

唯一一轮HeptaRuntime Colab CPU执行已成功收回原始产物并释放。共保留3,261条记录：312次HOLD解析评价与90个独立完整状态参考，48个固定小类无限最优参考，共1,512个stationary policy；另有2,748次正常adapter、20对同预算比较、37个拒绝及固定变体记录。独立参考最多40个状态，声明上限48；不存在通用部分可观测策略求解或新训练。

正常2,748次adapter结果为**1,191精确、51 epsilon、1,362未决、144形式零质量**。RESULT总计另含同预算比较中成功返回的12次HOLD调用，故其计数是1,194/51/1,371/144，共2,760；两种统计口径不能混为一组。主代理从原始记录核对26,236项矩、9,216项固定HOLD成本及8,280项动作包含关系；共5,988个动作上界严格收紧。

同预算实验保留了直接负结果：B=256时，旧generic四个fixture均返回合法但未决区间，而新解析优先adapter四个均因预算不足拒绝。B≥512时，旧generic实际逻辑工作212，新方法为345或348；新方法的精确动作只出现在部分fixture。这支持后续研究“先保留完整generic结果，再用真实剩余预算尝试收紧”，不支持把新增解析值写成免费收益。

整轮wrapper墙钟7.644116380秒、子进程CPU7.578492秒、峰值RSS30,000KiB；这些包括全部资格与证据写入，不能当作planner单次性能。没有native、owner、D/E或训练更新。主代理只读检查器先后三次因不可达tag的零行对齐、精确动作regret口径、同预算成功子组计数而拒绝；保留全部错误版本和traceback后，在同一份未改动科学输出上完成第四次PASS，未重跑实验。[理论、协议、全部负结果及原始归档](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/14e217d1c7a80e47543a5449b60fd082cce982a7/research/cell_system_audit_20261223/hold_policy_tail_v1)。

### 6.17 主分支新增PRED/CTRL成果的实际含义

对后续main 8ff7254的24个相关文件、201,872字节按Git blob核对，新增工作主要是保留next-state/outcome联合经验分布及其风险敏感控制。联合分布对非线性确定性等价有必要；旧线性期望接口并不因此被证明错误。经验风险值用正η的指数效用和稳定的数值计算，支持固定经验规律下的梯度。零样本/覆盖不足与正值下溢均不能被静默当作可靠预测。

动作表预检限制1至64个唯一动作、联合表至多16,384行/1,024原子；完整预算不够则整次拒绝。逻辑计数没有涵盖全部克隆、哈希与实际CPU，合作式取消也不等于抢占。固定未来值、独立阶段样本及有限覆盖下的条件误差证明成立，不是对自适应自然训练的自动保证。

公开记录的49→58→65项测试来自连续版本，不能相加。合成实验使用41个context、2,048次重复及四种样本量；N=512时经验CE约−0.16192054，参考约−0.16095965，固定停止约−0.2。原始本地fallback和先前运行具有相同七个输出hash，不能计成另一轮独立样本。主代理只读复核已刊材料，没有把历史checker的335,872行等计数冒充本轮新执行。其多模态接口中的通道次序也需按显式名称映射，不能仅凭位置接线。

这批成果增强了PRED到CTRL的数值基础；当前仍需实际outcome语义绑定、在线联合规律学习和消费者验证。dataset membership本身不能签发outcome语义，推理接口的DETACHED/DENY_ALL约束也不证明ACT已执行。一个无关既有云任务仍因public resource contract mismatch阻塞，本轮未修改其账本或推断已释放。[完整增量审阅及精确来源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/80454e5117e41942f895ede3480c23ca03775581/research/cell_system_audit_20261223/main_delta_8ff_v1)。

## 七、计算神经科学如何转成下一轮可执行干预

下面的工程应用为本次推论，文献本身没有证明 Hepta 的收益。

| 原始研究 | 可借鉴机制 | Hepta 的实验要求 |
|---|---|---|
| [Vectorized instructive signals，Nature 2026](https://doi.org/10.1038/s41586-026-10190-7) | 定向树突教学信号 | 比较广播 NDU 标量、正确局部向量、对象／符号／时间打乱；单个广播数值本身不能恢复全部参数方向，仍需局部敏感度、eligibility 或其他方向信息 |
| [GLE，Nature Communications 2026](https://doi.org/10.1038/s41467-025-66666-z) | 在线近似时序反传 | 与截断 BPTT、简单 eligibility 以同状态／计算预算比较；不把近似误差传播描述为已完全取代梯度训练 |
| [E/I local errors，2026-12-08 在线发表的接受稿版本](https://doi.org/10.1038/s41467-026-79423-7) | 抑制反馈携带局部误差 | 解析反馈与离线学习反馈分开；计算 controller、噪声、滤波、反馈训练和归一化成本 |
| [Human hippocampal ripples，Nature Neuroscience 2026](https://doi.org/10.1038/s41593-026-02291-3) | 回放与组合规划的关联 | 任务相关／随机／顺序打乱回放，保持相同读取次数；软件因果收益须自己测量 |
| [Loss of plasticity，Nature 2024](https://doi.org/10.1038/s41586-024-07711-7) | 持续学习中的可塑性退化 | 低利用单元选择与随机单元选择对照，匹配刷新数量和初始化分布；同时测新任务适应和旧任务保持 |
| [Critical dynamics，2026-12-18](https://doi.org/10.1038/s41467-026-79645-9) | 动力学指标作为调节信号 | 独立加入扰动探测与调节臂，计探测成本；临界附近并不替代全异步图的稳定性条件 |
| [BrainTrace，Nature Communications 2026](https://doi.org/10.1038/s41467-026-68453-w)及[当前官方算法文档](https://brainx.chaobrain.com/braintrace/tutorials/drtrl.html) | 可编译的在线 eligibility；对角/因子化近似 | 先用同一离散核核对完整梯度和近似偏差，再比较总状态与 wall time；不能将时间维度节省等同全部参数零成本 |
| [gBTSP，2026-11-14 在线接受稿](https://doi.org/10.1038/s41467-026-79000-y) | 行为时间尺度的 plateau 信用 | 对慢 eligibility、多时间常数与触发事件做消融；把深度/循环造成的信用传播限制列为实验变量 |
| [Amygdala astrocytes，Nature 2026](https://doi.org/10.1038/s41586-025-10068-0) | 慢调节与记忆表征的交互 | 作为 MEM/PRED/LEARN 的可选慢 profile，比较有/无调节和相同额外状态预算；不凭生物细胞名称直接新增第八种软件谱系 |

参数场、NDU 和 Hepta Neuron 可统一到“状态如何演化、局部信用如何形成、候选为何采用”三个可检验问题。全局 NDU 用于统一目标和资源分配，局部向量信用与 eligibility 提供方向和归属；两层职责不能互相代替。

本轮还补全了一个局部信息反例。在 θ=0，`U₊(θ)=−‖θ−a‖²/2` 与 `U₋(θ)=−‖θ+a‖²/2` 给出相同当前 NDU；仅依赖该标量及相同当前位置的更新器给出同一个 v，两种改进量之和为 `−‖v‖²`。所以仅有当前标量不能保证任意高维编辑都正确。对随机动作模型，局部 score 可在共同支持和可交换微分等条件下提供方向；减去的 baseline 必须对动作前历史可测。对可微时序 cell，精确局部 eligibility 满足 `E[t+1]=A[t]E[t]+B[t]`，但参数相关输入还需计入跨细胞路径，且一般状态成本为 state_dimension×parameter_dimension。这使下一步 LEARN 的信息需求和近似成本可被直接测试。来源：[局部信用推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0195c74ec913a3c4c412e1e07fc636fa9c35589/research/cell_system_audit_20261223/learning_credit/CREDIT_ZH.md)。

进一步实现了冻结参数的小型完整/对角 eligibility 对照。误差恒等式为 `Δ[t+1]=J[t]Δ[t]+(J[t]−D[t])Ê[t]`，可沿实际核的增益与省略项递推上界；若梯度误差上界小于近似梯度的欧氏长度，便有充分下降方向判据。不同数学路径的矩阵幂及独立二次损失有理数导数检查覆盖 108 组动力学、2,916 个参数/目标组合，共 **9,916 项 PASS**。其中 384 个组合的近似梯度为零而真实梯度非零。两状态例具有完整四元素、压缩对角两元素的逻辑布局，同时明确暴露跨状态信用的丢失；当前 Python 核对器仍保存完整元组与前缀，未测压缩运行时内存。这组纯实数资格未运行外部学习库或 HIA，也未进行训练。随后独立完成的 HIA 切片采用下面明确的整数递推合同。

精确来源：[推导与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc4c23545b28164606dde2b759c1bc4c89ec5c48/research/cell_system_audit_20261223/learning_credit/TRACE_APPROXIMATION_ZH.md)、[实际资格记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc4c23545b28164606dde2b759c1bc4c89ec5c48/research/cell_system_audit_20261223/learning_credit/TRACE_QUALIFICATION.json)。初版表述、独立审阅及精确化记录保留，最后 `just fmt` 成功且所有已测源码字节不变。

### 7.1 局部信用已新增真实 HIA Q24 更新核

本轮把两状态下三角动力系统的前向状态、完整四项 eligibility 与压缩两项对角 eligibility 放入同一 HIA 原生调用。固定 `A=[[a,0],[c,d]]`，`|a|,|d|≤1/2`、`|c|≤1/4`，参数及外生输入的绝对值至多1，各状态/trace槽至多4。采用偏置 signed Q24 编码，完整点积形成后统一向负无穷取整；代数闭域保证合法输入的 unsigned 中间量不溢出。全部输入与输出范围先完成检查，最后才进入唯一写出 block。

真实 B3 编译、ELF object、链接库和 ctypes 执行均已完成。**1,306次原生调用通过：1,264个合法整帧输出与独立 signed 整数参考及 Fraction 矩阵表达式逐字相同；42个非法输入拒绝且输出保持原字节。**多步资格把实际 native 返回状态接回下一步，并逐次检查输入、workspace与guard保持不变。两步交叉路径得到 `E=[[1/2,0],[1/4,0]]`，而对角近似重建为 `[[1/2,0],[0,0]]`，把遗漏信用路径从纯实数例落实到原生整数执行。

输入128 bytes、输出64 bytes、workspace0；输出的64 bytes包括前向状态16、完整trace32及对角trace16。这是ABI量，不是进程总内存，也没有在生产系统测量换用压缩trace后的节约。资格wall约58.1 ms，1,306次FFI调用区间合计约1.015 ms，仅记录单次功能运行成本。它实现声明的整数递推，不是整数映射的普通精确实梯度；拒绝零写入也不等于任意指针安全、线程原子性或崩溃事务。

独立审查核对了偏置恒等式、八个输出闭域、最大中间量、两个参考计算路径、调用计数和唯一写出位置。十项科学源在构建前冻结，构建、资格、取回与实际 `just fmt` 后均保持字节不变，未在格式化后重跑测试。链接库21,288 bytes，SHA-256 `78fd826f6950773e375338c9b9a6fb685f0704695e93dbddb9ef26075954650f`；完整发布证据171,906 bytes，SHA-256 `e09afe6dbfdd31719764fb92366c203e708fe6ca0178fbe7d6ce5116af48241b`。源码及证据已推：[a6987f7](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a6987f7aef91eda2a70a3589b7cf6980e98c836c/research/cell_system_audit_20261223/learning_credit/native_q24)。

该原生核切片只验证声明的整数递推。随后独立冻结的有限编辑切片已完成下面的真实候选前向重放；生产学习消费仍需版本事务与任务评价接线。

### 7.2 有限权重编辑已经实际执行，完整 trace 仍有离散盲点

每个 episode 固定初态、外生 A/u 序列、目标和参数版本。完整与对角策略分别读取自己的终端 trace 视图，以同一预先固定的 `η=(1,1/4,1/16)` 生成三个候选；参数向下取整并裁剪后，每个候选都从同一初态重新调用原生库。三个候选全部评完后，选择固定顺序中第一个严格降低整数损失 `J=(x_latest−target)²` 的候选，否则保留基线。零编辑与重复候选在这一版也真实执行。

实际执行 **163次原生调用：23次基线步、138次候选步、2次事前声明的诊断 witness 步**。十个固定机制 episode 共60次候选评价、61项精确有限编辑界核对；三类 context/版本/参数域错误均在原生调用前拒绝。候选结果包括25次严格下降、21次零提案、2次损失增加、2次损失相等、4次参数舍入无变化和6次裁剪无变化。完整策略在5/10个 episode 选中下降，对角策略4/10；这些是构造性机制资格，不是随机任务上的效果估计。

返回规则保证同一上下文内实际损失不增加；它不要求提案梯度正确。令量化单位为 `1/Q`，`S[t+1]=q[t]S[t]+1`、`q[t]≤3/4`，实际参数改变量为 δ，则完整 trace 给出的终端线性预测 d 与实际输出变化 Δ 满足 `|Δ−d|≤S[T](1+‖δ‖₁)/Q`。资格以 Fraction 检查全部候选和 witness 的状态界与损失界；δ 始终使用实际舍入和裁剪后的值，未把未裁剪步长代入小误差界。

最关键的负例是：一个两步系统的完整与对角终端 trace 都为零，两策略因此只提出零编辑，但预先声明的参数 `+1 LSB` witness 使输出从0变为−1 LSB，整数损失从1降为0。该 witness 没有加入选择器。因此即使完整量化 trace 也不能保证发现离散邻域中的改善；重新执行同一零提案无法消除这一盲点。另一例显示大步长确实增加损失，另一个显示参数变动后输出仍停留在量化平台。

提案与接受规则目前由 Python 执行，前向及 trace 为实际 B3 原生调用。两策略使用同一同时输出完整/对角 trace 的库，未测独立压缩实现的内存或速度优势。返回的参数选择也不是生产 owner 的提交。接下来可分别验证确定性结果复用所减少的实际调用，以及另行冻结的离散探索规则；这两个改动不能混入已冻结 V1 或被当作新的独立评价结果。

源码、理论、完整调用记录、独立审阅及103,657-byte证据归档已推：[428c08d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/428c08d858befe4da724da653a762a855d6ed1d7/research/cell_system_audit_20261223/learning_credit/finite_edit_v1)。随后统一实际 `just fmt` 成功，有限编辑、七矩参考、共同 stem 与审阅共27个文本文件字节未变，未在格式化后复测；共同 stem 的因果局部性假设也已推至 [5f011b7](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5f011b74d8e510a2217dc3e9c16ab0142e943152/research/cell_system_audit_20261223)。

### 7.3 确定性回放缓存保留原选择，核心调用从163降至88

对同一个冻结纯数值原生库、完整episode上下文和实际参数向量，完整回放结果可以复用。缓存key包含内核身份、episode版本/初态/目标/A/u/基准参数及实际候选θ，保存不可变轨迹；调用者取得新的结果容器，不能修改共享缓存。仅在真实原生回放完整成功且调用计数匹配后插入；日志或外围封装随后失败，不被误说成全事务回滚。缓存不用于owner授权、工具副作用或不确定宿主调用。

预注册V2资格中，原71次评价、60次候选评价、20次最终选择全部与冻结V1精确一致；完整策略5/10、对角4/10及零trace离散盲点均原样保留。核心路径为32次真实回放、39次命中，共 **88次原生调用（23基线＋63候选＋2诊断witness）**，相对V1的163次减少75次，即46.0%。另有14次专门边界调用，整次资格总数为 **102**。三个非法绑定在原生调用前拒绝；跨内核/上下文隔离、容量与返回容器变更都有独立检查。

资格总wall为36.016349ms、CPU为34.319731ms，ctypes原生区间累计0.130228ms。旧V1的25.971156ms来自另一工作负载/进程，不能据此作因果加速或减速判断。本次证明相同候选/结果下的实际调用减少；key构造、身份核对、对象分配和日志成本仍需计量。核心缓存704个u64轨迹标量为5,632字节payload，不等于Python总RAM。

六源和八项结果/审阅/格式文件已分两项提交推送，最终为 [43d7b92](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/43d7b92c1cf59c8f7948cc0c9ad98c611dbaaea8/research/cell_system_audit_20261223/learning_credit/memoized_edit_v1)。资格只执行一次；初稿V1未执行，修订源与差异保留。原始45成员归档保留于扩展135,660-byte归档；全工作负载81次服务=39次真实回放＋42次命中，与核心32/39分别记录。最后实际仓库格式化通过，12个既有文本与原工作树修改均未变化，未在格式化后复跑原生资格。

## 八、本次补全的条件性稳定性推导

设各动态状态块满足同输入的增量界

\[
\|F_i(x)-F_i(y)\|_i\leq\sum_j A_{ij}\|x_j-y_j\|_j,
\qquad A\geq0,\quad Aw\leq qw,\quad w>0,\quad 0\leq q<1.
\]

比较轨迹具有相同外部输入、核／参数版本、更新调度和读取版本，给定初始历史 [-D,0]。假设整数最大读延迟 D>=0，任意连续整数 M>=1 步覆盖每个动态块的一次实际更新。令

\[
E(k)=\max_i\frac{\|h_i(k)-g_i(k)\|_i}{w_i},\quad
V(k)=\max_{k-D\leq s\leq k} E(s),\quad L=M+D.
\]

则

\[
V(k+L)\leq qV(k),\qquad
E(k)\leq q^{\lfloor(k+D)/L\rfloor}V(0).
\]

证明先让 M 步内所有分量落入 q 倍旧界，再等 D 步排空旧读取；首次状态收缩在 k=M。若两条更新的总残差差界为 epsilon_i，取 epsilon=max_i epsilon_i/w_i 和 R=epsilon/(1-q)，则

\[
E(k)\leq R+q^{\lfloor(k+D)/L\rfloor}[V(0)-R]_+.
\]

该推导已由另一代理独立复核；混合旧快照必须位于增益有效域，实际状态不变域同时满足 ABI 数值限制。q 是统一增益上界，不等同文献的临界性指标。q 接近 1 时最坏扰动地板变大；本合同下 D/M 降低保证的收缩速度，不另行放大固定 epsilon 下的稳态半径。数值实现仍须测量量化与时延。

还构造并执行精确 Fraction 资格：381 条轨迹、46,479 项检查全部通过；包括最旧读取紧例、批量更新、单侧舍入和双侧扰动。一个反例严格否定“每个 epoch 只加一次 epsilon”：两独立 cell、q=1/2、调度 (1,1,2)、每次扰动 1、零初值，三步误差 3/2，大于错误公式的 1。

永久 MEM HOLD 保持不同合法历史的距离；非退化乘积域上其自增益至少 1，不能纳入全状态严格收缩。应对动态子图证明条件收缩，MEM 独立维护精确持久语义。有限数学资格没有运行生产 Hepta，也不替代实现中 A、D、M 等前提的核实。

### 8.1 在线参数采用与内核切换

进一步构造了两个各自严格收缩的截断线性核，却在逐步交替时维持非零二周期。这直接否定“各冻结版本分别稳定，所以任意在线采用也稳定”。如果所有可采用核共用同一组正权 w 和统一 q<1，上述异步界仍成立；两条轨迹选择不同内核时，跨核差必须加入残差，不能略去。分块残差 e_m 变化时，安全递推为 `V_(m+1)≤max(qV_m+e_m,e_m/(1−q))`。

没有共同度量时，可在同一状态含义和全版本共用历史窗口下给出驻留条件。换度量系数 κ 与旧核的完整收缩块数 n 要满足 `κq^n<1`；切换前旧 pending 完成，权重与固定参考度量统一等价。反例中 q=3/4、κ=8，同步无延迟驻留八步满足 `8(3/4)^8=6561/8192<1`；共同最大读龄为二时，充分驻留变为八个三步块，即二十四步。这是充分条件，并非最短必要等待。

扩展精确资格完成 **432 条轨迹、14,208 次更新、69,879 项检查**。随后使用固定 B3 实际编译 Q24 HIA 核，并完成 **695 次真实 native 调用**，包括合法网格、随机边界、非法输入零写入、逐步切换二周期、驻留以及延迟轨迹。新共享库 13,096 bytes，SHA-256 `1098795a821c3e4bab1e1b03ac7d55521633666c5ff8d2688656b1fa7e18b1a8`；完整构建身份以原始 `BUILD_RESULT.json` 为准。原始失败、修正的共同历史窗口条件及独立源码复核保留。上述实验验证有限定点实例，没有声称七谱系生产图已自动满足增益条件。来源：[439cbf2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/439cbf270947220e4388290d65ac10b5b698c793/research/cell_system_audit_20261223/asynchronous_stability/switched_extension)。

## 九、如何可识别地验证 RSI

已有自改代码与 archive 搜索范式，例如 [Darwin Gödel Machine，ICLR 2026](https://openreview.net/pdf?id=pUpzQZTvGY)。Hepta 的比较目标应是单位总成本下更好的改进能力、持续适应和可靠执行。

定义 target M、改进器 I。固定 I 训练出更好的 M 属于普通学习；要识别递归改进，还需记录 I_g 真实产生 I_(g+1) 的过程，并比较后者产生后代的能力。此次外部审计者写出的补丁不能登记成 Hepta 自主 RSI。

对每个未来任务批次 b，给所有改进器克隆相同 M_b、相同合法数据和预算 B，定义

\[
G(I,M_b,B)=Q(M'_{I,b})-Q(M_b),\qquad
D_{g,b}=G(I_g,M_b,B)-G(I_0,M_b,B).
\]

保留四种改进器：冻结 I_0；同累计开发数据／meta 算力下固定初始架构和更新规则的标准再训练；强 archive／预算搜索；递归产生的 I_g。先完成两个明确开发代次 I_0→I_1→I_2，是最小工程链，并非普适 RSI 充分证明。

训练 T、校准 C、选择 S、未来评价 E 分开；任何回馈给候选的分数都成为选择信息。当前 E=0 必须继续记为未评价。按完整 seed／episode／meta-run 划分；一条改进器谱系上的很多 target 为簇内样本。先用新 pilot 估计配对方差和成本，再在打开 E 前固定样本量、最小效应、多重比较和停止规则。

成本分别报告部署期改进与全生命周期开发。包括共享 encoder、反馈拟合、候选提案、失败、选择、独立检查、迁移、回滚及实际训练。云端 SKU 不同的秒数不能直接等同算力；对准备成本的摊销必须有明确复用次数。

## 十、本次实际关闭的缺口与发布

### 10.1 结构 canary 的累计回归统计

旧代码会把容忍范围内的回归观测仍算为成功，并允许累计回归数回退。修复要求 0<=R_(k-1)<=R_k<=k，正常成功数为 k-R_k；终止故障不给当前步成功信用，并保留保守下界。迟到的多项回归可以重新分类已有成功。

旧实现运行新增六项测试：6/6 FAIL。固定 Rust 1.96.0 下修复后 `just test -p codex-hepta-plasticity`：86/86 PASS。随后 `just fix`、`just fmt` 均 exit0；无关 generator clone lint 未发布。最终生产文件与测试时字节相同，测试文件仅删一个多余尾部空行。遵守仓库要求，未在 fix/fmt 后重复运行测试。

源码提交：[57a3fc0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/57a3fc058e7bee9c1f2fb4f20ead65072feb8dcf)。规范提交：[b0d63e3](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b0d63e3f72579e2064818f3fd18fbc3a35720f7f)。主线 PR：[8792](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8792)。实际产品消费规范进一步提交为 [b6113f5](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b6113f52681674272d70dad36bacda76f2aa50ab)。发布时 required CI 仍排队，未合入 main。

### 10.2 持久 MEM 完成帧语义

旧 transport 检查结构和计数，却未独立比较完整 WRITE/HOLD/READ/RESET 转移；错误值、present、读出或未清空状态可通过。修复验证全部命令字段和真实返回帧，保持原 native 输出，不生成替代状态。HIA 核、ABI、checkpoint schema 未改。

旧基线暴露 16 个故障子例；修复后 7 测试 PASS，43 边界／173 次真实 native 调用 PASS，34 次拒绝均不写输出。四进程 live/cold/pending-kill/pending-cold 退出 0/0/79/0，独立 owner checker 核对 15 已提交 intent、12 已提交调用和 1 次崩溃前无 receipt 的原生调用。真实 WRITE 后故意篡改返回值，owner 拒绝提交，保留 pending、原状态与预算预留，不重发。

在 ROG 使用固定 B3 与源码重新编译，真实 exit0；新 `.so` 为 33,576 bytes，SHA-256 `22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8`，与历史库逐字节相同。修复的是宿主校验，原 HIA 程序不变，因此该一致符合预期。

源码已推原研究分支，提交：[bddd9d8](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bddd9d85a454f11894f0993520ab036b4c86fdea)。历史固定源、原失败结果和 archive 保留。

### 10.3 实际云端复核

通过 ROG 的 HeptaRuntime router 实际分配本任务 Colab CPU，运行 3 组故障测试及 22 次真实 native 调用，结果 PASS。四个声明产物及两个日志已按原始大小／哈希取回，router `COLLECTED`、`compute_succeeded=true`，本任务 runtime 已释放。

该运行使用 Python 3.13.18／Linux x86-64，payload 无第三方依赖。它复核 transport 功能，没有执行云端编译、完整 SQLite owner 或模型训练。本轮没有以持续占用云资源代替研究；也不把短功能任务写成已完成 20 小时持续优化。

### 10.4 Journal 提交与恢复一致性

旧 journal 对八类不一致提案返回提交成功：六类随后冷恢复报 `JournalCorrupt`；替换 proposal checkpoint 会让 live 与冷恢复状态不同；错误 receipt scope 则在重启时被原 spec 静默替换。原版新增测试分两次实际执行，5/5 与 3/3 全部失败。首次测试文件导入错误的编译日志单独保留，不计入故障复现。

修复把旧冷重放的完整转移校验抽为共享纯函数，在 settlement 后、append 前执行，并比较完整 checkpoint。旧 `HPTACJ03` 编码、精确历史 receipt 提前返回、未知原请求保留的语义不变。新增拒绝路径不写 journal，不推进 witness/snapshot，也不丢弃 pending。

固定 Rust 1.96.0 下 `just test -p codex-hepta-neuron` 实际 330/330 PASS、0 skipped；随后 fix/fmt 与 diff 检查全部 exit0。五个最终文件与测试时及独立审查时逐字节一致，没有格式化后重复测试。新提交多做一次有界 Sparse 转移及完整 checkpoint 比较；未测延迟，不能宣称零成本。

实现已推送：[4ff2b138](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4ff2b13822bfeeb76068e0aafe6472462f2bdfe7)，追加到 PR #8792。独立源码审查未发现阻断问题。

### 10.5 发布所需的格式与拼写检查修复

CI 中的格式选择器曾把研究输出 `BUILD.json` 按 Starlark 构建文件处理。修复使用明确的 BUILD、BUILD.bazel、WORKSPACE、WORKSPACE.bazel、MODULE.bazel 文件名和原有后缀规则。新回归在旧实现暴露五个断言失败；修复后 34 个范围检查及 5 个真实 rustfmt 检查通过。实际 `just fmt` 成功，最终两源与测试字节一致。提交：[f0a6bed](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f0a6bed3a22f72d8d12ca9b5ccf98bed40cf116f)。

另逐条审阅了固定基线已有的 169 条 Codespell 命中、共 40 个文件，包括二进制 ZIP、编码串、数学/API 名称、多语言和应保留的文献字面内容。发布的处理固定整文件 blob、逐行内容哈希和清单身份，只对已审阅行生成文本投影；三份 ZIP 采用精确路径排除。没有全局忽略单词或通用正则。源文件变动即失去该豁免，新增行仍正常扫描。

九个真实 Codespell 2.4.3 单测全部通过；完整 40 文件原始语料实际重现 169 条、退出 65，经审阅投影后零命中、退出 0，原文件字节均未修改。官方固定 action 的实际容器挂载路径另有原始核对。最后 `just fmt` 成功，四个提交文件逐字节不变，未在 fix/fmt 后重跑测试。提交：[4a61877](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4a618773bd78323eda27fa4fd128e576c8c09522)。这些局部验证不能替代 GitHub 上尚待完成的 required gates。

### 10.6 已推送真实 owner 到提交后评分的适配

新增 `AgentdCellPopulationStageV1` 使用真实 `CellPopulationRunV1`，读取已见证的当前 checkpoint 后才调用宿主 scorer；普通 runner 消费其返回的实际 request/policy。提交身份绑定 canonical context、source、原完整模板及 state 已核实的固定 scope。重复和过期请求只走原请求读回/恢复，不用新 identity 重发。普通配置的 ObjectiveStart 调用者须提供 Cell stage，缺失时明确失败，不能用旧摘要路径替代这项条件。

该片经历三版审阅。V3 定向 **10/10 PASS**；第一次完整构建被系统 oomd 终止，原 runtime 没有确定终止状态，未虚构退出码。单并发重试两包共执行 **661 项，658 PASS、3 FAIL、6 个默认跳过**：其中 Agentd 执行 331 项（328 PASS、3 FAIL），neuron 执行 330 项且全部通过。658 是两包通过数之和；三项失败都是缺少真实 `codex` 二进制。随后从同一源码构建 CLI 成功（978.251 秒），只复测这三项 native-capture 集成测试，**3/3 PASS**，其含构建耗时 682.569 秒、实际 nextest 1.517 秒。原 658/661 的失败结果没有改写成全绿；CLI 初次不明来源取消也单独保留。

之后 scoped `just fix`、`just fmt`、diff 检查均 exit0。Clippy 自动修改了一个非约定文件的两处旧闭包，范围检查拒绝收档；该补丁和失败回执已保留，仅在专用工作树恢复该无关文件，再格式化并收档最终十个路径。没有格式化后重跑 Rust。十源中七个因格式变化而字节不同；静态差异及词法核对确认 literal/import 不变，剩余为排版、尾逗号和等价表达式 block，未发现新的实现变更。该核对不冒充 Rust AST 证明。

最终十源以三项小提交推送，最终为 [c560a21](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c560a21b87a55ca109e3434bca9becc8941dca8c)，保持此前格式、拼写和 journal 修复。原始证据归档 256,620 bytes，SHA-256 `7cc1ccd881b1e94b274f89703f6c392469a84d2b7099e9a08d120e16146f008c`，72 个归档成员及十源身份已核对。

实际回归使用文件 journal、独立 witness IO、Sparse 转移及普通消费者，但 inference/scorer 的测试材料仍是 fixture。它关闭了可配置 owner 输出被丢弃、真实评分消费及上下文绑定这一片；默认宿主、合格生产 scorer、最终 V3 产品准入、异构 native 状态及多细胞事务仍未因此完成。后选择评估材料和时间转换修复另有独立代码与测试阶段。

### 10.7 Matrix SDK依赖与接口升级

在SDK wrapper/daemon的实际Rust验证过程中，本轮把Matrix SDK从0.19.1升级到0.20.1，并适配新版默认开启的event cache可用性API。三个session activation路径均保留cache存在性要求。实际Cargo解析得到统一SQLite底层依赖；保留SQLx兼容补丁及历史vendor文件，移除已不再被解析选择的旧MatrixSQLite/imbl/anymap2补丁入口。Cargo.lock与MODULE.bazel.lock来自实际解析及 `just bazel-lock-update`，没有手工伪造锁文件。

两包实际 `just test` 为 **134/134 PASS、0 skipped**；同CI版本的cargo-deny检查、既有guard、定向 `just fix`、`just fmt` 和diff检查均通过。最初两次编译因隔离检出缺少MODULES.json与共享UI源而失败，补入同一baseline的准确Git blobs后完成第三次测试，原失败均保留。Clippy触及的一处无关baseline改动已保留补丁后恢复；最终SDK只有两处额外换行变化，按仓库要求未在fix/fmt后重跑测试。

root实际从发布父版本c560a21取得四个旧blob，逐项核对等于已测基线，然后发布四个最终blob至 [0dda316](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0dda3165e9521e8198e5d3eb90fd42ddca2c6359)。既有P1、journal、格式和拼写修复保留。完整原始证据1,971,496 bytes，SHA-256 `9e3ff5eea7bafdd3bdab0374722de4ad6e5ff561dfd4101945e52979825e26fd`，70个归档成员已核对。

当前证据覆盖源码依赖、SDK wrapper与daemon功能；没有运行真实Synapse E2E、Bazel编译或生产数据库迁移。SDK升级可能重新填充其event cache；这不能直接推出生产数据迁移或无损回滚已经验证。P2随后以这个已发布版本及最终锁文件作为组合验证基线。

### 10.8 公开HIA三缓冲消费已实际通过，默认部署仍需独立完成

早期默认hia_describe(manifest)不可用的exit127保留；10:55–11:02 UTC的后续只读观察已成功读取普通manifest/target/backend/nativeguide/self-hosting说明。默认catalog仍是标量v1–v8、self_hosted=false，另一个profile描述B0→B3固定点。读取说明不等于执行自举，后续公开字节ABI资格也未改变默认安装。

本片新增明确的H0消费者，通过普通公开候选、artifact、lease和slot API读取真实结果，使用120-byte输入、64-byte输出、零workspace和128-byte wrapper上限。它核对schema、成功状态、完整输出和拒绝时零写，显式区分valid-zero与形式零质量。五次实际adopt、十次emit和十次reemission使用同一artifact字节；这是复用行为验证，不是代码优化收益。

完整成功轮覆盖2,549个冻结case的双batch，共5,098次实际f0；另十次真实lease调用，合计**5,108次本片成功轮原生调用**。八项host/API拒绝和六个保留响应故障不增加native。五个slot结束时inflight均为0；候选blob、三buffer和租约返回全部留存。原root已有的2,549次直接核资格是另一个执行，不能在本片内部重复计数。

第一次外层任务将wall timeout误设为30秒而终止，保留exit124和至少1,024次已确认调用；下一请求有发出记录但没有返回，追加调用数未知。确认原任务结束后，未改科学V2源码，修正外层timeout完成成功轮。两轮已确认下限为6,132，不能把未知追加量写成零，也不能称两轮总计正好6,132。成功轮墙钟105.972374175秒；没有同工作量性能对照。

主代理对成功原包的1,775个文件、180条artifact引用、459项源前后guard、5,098个batch完整观测及十次lease三buffer进行独立核对；原失败包和最后未完成请求同时保留。最终8,558,473字节交付包SHA-256为04f86f2c4f292cb71635bfff1833fb10fbea537716da9c5075330772e84d1f20。[原始公开API资格及独立检查器](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/18ef1e6044cc7fa5b50085a4cdf899fb8488f25f/research/cell_system_audit_20261223/moment_h0_hia_consumer_v1)。

实际just fmt初因Pocket4缺少uv而失败，所有候选字节保持；在任务专用virtual environment安装固定uv0.14.0、沿用仓库锁定ruff0.15.13后通过。49个输入文件中48个不变，只有消费者脚本格式改变，完整AST除位置外相同。原执行V2脚本SHA 38c3cf4d…及源码包保持；发布格式版为f50422a5…，差分与两次格式记录明确关联，未在fmt后补跑实验。[格式与源身份记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/86d327c9875653bf84f0ab7bbf9e88f1ec39f3f3/research/cell_system_audit_20261223/format_round5_v1)。

这一片关闭“显式三缓冲H0 artifact无法通过公开宿主API消费”的功能缺口。它没有执行D/E、训练、MEM owner调用或自举资格，也没有安装成默认Agentd provider；这些仍由相应真实组合出口验收。

### 10.9 后选择评估与截止时间已通过并推送

实际ContextCompiled之后，宿主端口接收当前选中candidate及run/objective/snapshot/context/candidate-set完整绑定，再返回该候选已有独立资格的本次使用材料。结果继续由既有activated trust、当前owner和资格规则验证。端口失败不回退；没有安装端口的预制A路径只能在实际仍选A时成立。当前owner与verifier配置在宿主回调前冻结；既有签发payload及验证语义保持。

截止时间转换先取monotonic anchor，再取wall sample，wall纳秒向上取微秒，保留原毫秒截止边界。采样暂停与亚微秒余量不会扩大原窗口；到时拒绝返回结果。这不等于强制抢占任意阻塞回调，也不撤销此前owner已完成的提交。

V2首次定向编译因测试模块引用未声明的pretty_assertions而exit101，尚无测试执行；V3仅删除该导入与无用测试别名。随后 **16/16定向PASS，Agentd全crate337/337 PASS、6默认跳过**。16项属于337项子集，不计成353。全crate命令25.606395秒、nextest23.187秒；scoped fix325.157154秒、fmt0.294598秒及diff检查均exit0。非约定compaction旧闭包的自动变化已保留并恢复；格式后仅静态差异/词法复核，没有Rust重跑。

三项native-terminal互操作使用前一片真实构建的P1 CLI（二进制SHA e5fef817…、原Matrix0.19.1锁）；当前Agentd测试使用Matrix0.20.1锁。没有声称重建了Matrix0.20 CLI或验证生产Matrix服务。最终十二文件、677行差分已推送 [81f3876](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/81f3876a1720ca84ba42bc2e25d46923963f7607)，两项未变源码没有覆盖。330,755-byte原始包含82成员、81项manifest及十四最终源码，全部逐字节核对。

### 10.10 规范更新与真实文档门禁

共同stem/四内核家族、P1/P2消费合同、局部依赖前提、在线eligibility/有限编辑复放与七矩闭包条件，已并入原canonical `NEURAL_BIOMIMICRY_SPEC.md`，提交 [cc6a67b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cc6a67b8004a748c3451dfa04a5dd16304ab5676)。没有新增平行全局计划。

development和algorithm文档门禁均真实PASS，随后实际 `just fmt` 与 `git diff --check` exit0，候选字节及既有改动保持。稀疏树最初缺少docs/qualification/apps等原仓库依赖；本轮按固定HEAD恢复准确baseline文件，逐项保留原失败，未写占位证据或降低规则。最后development记录40modules、24organs、91workPackages，同时仍有54项文档readiness gap；PASS表示文档结构约束通过，不是产品就绪。

完整门禁原始包86,704字节、105成员/104项manifest，SHA-256 `a833e4cebefb9af5118e783d97d3431f08faf50691fe4ada5578e5ab521785f8`。验证基线为隔离e5514004树，检查脚本来源与当前修复线相同；没有把恢复的历史evidence登记为本次重做实验。

### 10.11 共同owner已实际承载Sparse与HIA持久MEM

新增显式CJ04入口，固定有序typed partition表；Sparse与first/latest MEM共用文件锁、全局frame序号、witness及pending容量预留。旧CJ03/open/readback含义保持。完整scope＋operation ID是请求命名空间；不同scope可有相同裸operation名称，同一scope不能重复归属两种状态。MEM定义绑定ABI、原生库身份和两个register generation。

MEM先完整预检宏操作，再写入并见证admission，返回一次性native dispatch token。每个微步实际读68-byte源/命令、完整验证88-byte返回；提交保存真实返回帧，cold恢复重验全部语义。HOLD=2次、WRITE=4次加首次写1次、RESET=4次，合法零值与空槽分开。中途失败留下pending，不能从intent重建派发许可。历史Sparse查询重放全部MEM后缀，并与cold恢复共用混合容量规则。

V1编译失败来自新函数与旧测试helper导入同名，保留原件后改为明确限定生产调用。V2完整执行349项，348 PASS、1 FAIL；失败因空journal先触发既有“无已确认历史”，未抵达测试要求的CJ04版本拒绝。V3只修fixture，先写实际见证MEM HOLD，再单独复核该项 **1/1 PASS**，其他348不重复。正好容量与越界历史、第2/3/4原生微步失败、返回帧错误、过期prepared、冷pending及丢失commit确认等边界均保留。

真实四进程全部exit0：正常进程完成2次Sparse commit及6次MEM宏，共 **22次真实HIA调用**；冷进程核对所有8个receipt且0native；故障进程先保存1次真实HIA原帧，再在宿主边界显式改单字节，结果0commit/原pending保留；第二冷进程仍0native。两个冷进程传入不存在的桥/库路径，未构造原生port。Sparse模型明确为fixture，MEM使用固定库 `22eb4b16…`。

独立核对22帧与literal ABI、journal的6个MEM commit返回一致；正常journal16帧，拒绝journal只有1条admission。正常22次f0区间合计270001ns，六个已提交host dispatch合计486322412ns，后者含Python启动与传输但不含全部owner持久I/O，两者均非性能比较。拒绝阶段另1次f0为9799ns。scoped fix、fmt及diff检查通过；未采用未执行的Box候选，保留非阻断1072/216-byte enum warning。最终只有3处测试借用清理及格式变化，没有fix/fmt后重测。

19个最终源逐SHA和Git blob核对，以6个小提交推送，组合终点为 [8e2af71](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8e2af71d0399ab66a8505cb26529a4353899bae7)。各小提交不是6次独立资格。原始包375,860字节/61成员，扩充852,002字节/75成员，保存36份MCP原回执与全部失败。它关闭共同owner的第二状态种类；完整native返回尚未持久交回前的丢失仍停留pending，默认Agentd组合、七谱系事务与真实学习收益未据此完成。

### 10.12 真实SequenceReader已进入Agentd共同消费链

新增`AgentdSequenceCellStageV1`，持有原population、冻结Reader材料、host、ordinary control、原Cell clock和scorer。实际调用进入`prepare_deferred_step → dispatch_prepared_cell → recover_cell_step`。完成阶段要求原请求的精确committed replay，再要求当前witnessed checkpoint，最后进入既有提交后评分；任意调用者传来的checkpoint不能构造完成结果。真实Q24 Reader输出`[10485760,0,0,0,0]`已被该链路消费，并在明确fixture下改变评分confidence。

公开`AgentdPreparedCellRunV1`为不可外部构造的只读准备对象，绑定原record、scope、objective、epoch、generation、profile、principal和deadline；它不产生认证、V3准入或效果授权。原线程绑定token在持permit的worker内部生成，外层timeout不能释放仍在执行的原owner future的permit。真正阻塞backend的资格验证了该行为；迟到结果在owner返回后拒绝。

Reader定向 **4/4 PASS**、消费定向 **17/17 PASS**，随后Agentd与worker-host完整 **529/529 PASS**（338＋191，另6项默认跳过）。V2 Reader的clock字面量类型编译错误、V3 Agentd的旧类型导入编译错误均保留；对应失败阶段没有运行测试。V4仅修测试导入后完成上述资格。scoped fix移除五个fixture的unused import；两处越界自动修改保留前后材料并恢复。随后fmt和diff检查通过，未在fix/fmt后重测。

最终冻结28文件，其中一个Bazel lock未改变，实际发布27路径；八个小提交组合终点 [17d4b6a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/17d4b6a3626680597c9a4161ef5f53a132971a5f)。原CLI fixture仍为先前Matrix0.19.1构建。3,072,458字节原始包保留155成员、全部失败、锁文件和日志，主代理独立核对154个清单文件、28个最终文件及529条PASS记录。冷重开属于同一测试进程内重新打开原文件，丢失结果保持pending；默认provider、合格真实scorer和HIA MEM stage继续另验。[完整消费证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3c3892b38633fb3a19a094c59a57806acf40f670/research/cell_system_audit_20261223/validation/sequence_agentd)。

### 10.13 完整MEM原生结果可持久保存并由冷进程提交

新增有界`HPTAMR01`材料，绑定CJ04原header、完整输入、原请求digest、原CommitV1 payload及全部返回帧/elapsed，逻辑单槽上限16KiB。解码不产生派发权；当前owner核对原pending或已提交receipt后进入原commit路径。重复已完成结果，即使目标已有新的pending，也返回原receipt，保持当前状态、pending、witness和journal逐字节不变。

完整neuron资格 **358/358 PASS、0 skipped**。八个独立宿主进程均exit0，f0增量依次 **5/0/0/0/0/0/5/0，共10次**。两个producer各执行首次WRITE的五个微步；冷提交、重复、拒绝和缺失材料冷读均未再次构造原生port。材料实际2,233字节，原commit payload为1,230字节；冷提交追加1,266字节，完整原返回帧和receipt保持。

外层native job实际 **exit1**：八阶段及检查器完成后，命令回执与检查器结果同名，create-only写入碰撞。原失败、V2 runner和原PASS保留。V3仅修回执文件名，完整V3未执行；只对既有产物运行未改动检查器，新job明确exit0，101个原文件字节不变，输出与原PASS相同，增加Rust/native调用均为0。

scoped fix未改变九源，fmt及diff检查通过，未在其后重测。四个小提交组合head为 [c2ca640](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c2ca640cd7ddf63952439b3b9cbf8c80852a3ec7)，同时包含Sequence片。实际MEM资格基于8e2af71加独立冻结九源，不能写成组合head的全仓重测。主代理独立核验4,895,138字节原包的197成员、九最终源、358条PASS、两条原生链10帧，以及材料/原commit/receipt和冷阶段字节不变性。快照JSONL是累计五帧，不能将八份快照计为40次调用；第一次只读核对因此拒绝错误计数假设，随后在同一原包上修正核对。

已成功保存并同步的完整原结果可以冷提交。原生完成到材料同步之间仍有丢失窗口；本轮以空侧文件模拟，冷进程保持pending，不自动abort/redispatch。16KiB不是物理磁盘预留，掉电与默认产品部署尚未据此完成。[完整MEM回读证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/05441829124f62b1f35ff52c794cc40d9b95902c/research/cell_system_audit_20261223/validation/mem_result_readback)。

### 10.14 启动前runner/provider配对检查已完成并推送

Agentd的实际run入口现先检查intelligence runner与InvocationProvider是否同时存在。只有一侧配置时，在创建owner、启动子任务或打开socket前拒绝；两侧都缺省或都配置保持原有行为，独立policy host仍可单独配置。五个定向测试覆盖真实Config入口、保持Fleet Starting状态、原文件字节不变、无socket以及writer锁释放；合法组合继续抵达既有AuthBus trust检查，而不是声称整台daemon已启动成功。

首个定向任务以cancelled/−15终止，原回执没有识别取消者或原因，不能改写成OOM或断言失败。确认该任务终止后，使用同一冻结源完成**5/5定向PASS**；随后完整Agentd **343/343 PASS、6默认跳过**，五项属于343项子集。原CLI仍为先前P1/Matrix0.19.1构建的1,456,851,760字节文件，本片没有重建它。

scoped fix命令本身exit0，但初次外层范围guard发现两处既有非目标文件被自动改写，故外层exit1。保留准确diff和前后hash后，只恢复这两处已知baseline；三项候选源码没有借此改变语义。最终just fmt、diff与范围检查exit0，没有之后重跑测试。

三源299行差分已发布到[34d1d92](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/34d1d920b9f34a1f9f912f4bc323b19be99e0ef1)。191,780字节原始包的75个清单文件和全部PASS日志经主代理独立核对。此片关闭“不完整intelligence组合已经打开runtime资源”的入口缺口，并未安装默认provider或合格scorer。[完整原失败、原始回执和最终源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d4d4952fda0b98e249ec13db2a621bffe637342c/research/cell_system_audit_20261223/provider_preflight_v1)。

### 10.15 当前冻结中的MEM消费、两步HIA与有限编辑切片

MEM到Agentd的首个25路径源码版本已完成主代理静审，尚未执行Rust或native资格。新增边界先纯检查完整原结果与canonical输入，再允许原journal的提交及必要的原材料恢复；消费要求目标无pending、receipt.after等于完整当前snapshot和独立witness一致。完成对象保留在owner工作前映射的私有monotonic expiry，不能由宿主缓存后重新延长；消费端本身没有native dispatch port。

计划的真实A/B资格使用同一template/context/profile、两组新HIA first/latest状态，经实际v4选择与当前候选的独立使用评估；生产scorer、签发者仍明确为另行安装的接口。静审要求补齐native子进程在响应损坏或异常退出时的尝试日志，保留V1后冻结V2，再开始执行；尚未发生的18次计划调用不能加入已完成统计。

另两片同样保持“先冻结再执行”：HIA有限h=1/2采用显式两个tag、两个可见分支和dyadic转移概率的新432/96/0字节ABI，未来分支先按可见信息汇总再取最小，γ=1只在有限h内合法；原H0消费者与三套Fraction参考保持。LEARN固定两参数的八位置小编辑完成了完整候选集与失败预算审查，20个固定episode、32个预留阶段及975次native上限是计划约束，尚无新实验结果。两片都不借用较宽旧Python定义域或此前native成功数作为自己的资格。

## 十一、下一阶段的实际验收顺序

| 优先顺序 | 可交付切片 | 完成判据 |
|---|---|---|
| P0 | live 与 cold 使用相同完整转移判定 | 错误状态／receipt 在写入前拒绝，journal 不被污染；合法路径与旧编码保持 |
| P1 | 实际 Agentd neural slot → owner → 真正评分消费，再接真实第二状态 | 原 Objective/NDU 身份和截止时间不变；真实 scorer 使用已提交 cell 输出；同一消费者运行 Sparse 与 HIA MEM，冷恢复与未知状态通过 |
| P2 | CTRL→MEM→后续查询损失→局部信用 | 复合读集、实际子调用和成本可重建；故意打乱归因会被识别 |
| P3 | 有界 belief 的学习参数／HIA 与 PRED/LEARN 收益 | 固定状态候选已完成512步D；继续控制先验／假设／成本，新T/C/S与未来E独立 |
| P4 | 七谱系与分化数量 | 四臂同信息同完整预算，保留负结果，质量／成本曲线明确 |
| P5 | 改进器的递归增强 | 同 target、冻结评价器、多代谱系、独立 meta-run、再训练与 archive 对照 |

P0代码修复、P1真实owner/评分消费、后选择评估、SequenceReader与Agentd真实组合，以及CJ04异构MEM和完整原生结果冷回读，均已完成各自功能资格并推送。启动前runner/provider成对检查与HIA三borrow公开服务消费已分别完成真实资格并推送。正在接续的具体片是原始MEM到Agentd选择/独立评估的读集、有限h=1/2的HIA整数核，以及保留完整候选预算的有限权重编辑。默认产品provider、独立合格scorer、跨细胞组合和高折扣控制仍有明确未完成项。P2–P5保留独立科学出口；源码树／合同数量、测试计数和持续运行时长不能替代任务收益或全面RSI。

开发文档与算法文档检查均已再次真实通过。研究与原始证据已接续推至 [1ef932f](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1ef932f9c5d25c2c7d5b7c46ca58876aee1cc6d2) 和 [8cbcd50](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8cbcd5051c41bf25e5f414aad842525b86ae62b6)，分别保存初轮实验／推导与 journal、真实消费者、HCSN 复核。旧失败结果及归档保留。

## 十二、源码与证据入口

- [主线开发方向](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/docs/DEVELOPMENT.md)
- [Cell 类型与 Sparse 耦合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-neuron/src/cell_types.rs)
- [Cell 生命周期](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-neuron/src/cell_population.rs)
- [Native sequence bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)
- [学习协调](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs)
- [七谱系数值研究源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells)
- [最新 20261221 研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c7828c267f05a406269b9a65d7851ec73241ce02/research/cell_system_audit_20261221)
- [最新 20261222 研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c7828c267f05a406269b9a65d7851ec73241ce02/research/cell_system_audit_20261222)

完整交付同时保留：精确树与分支清单、canary 旧失败／新通过日志、持久帧补丁与新构建／owner 原始记录、云执行字节与 router 回执、异步和切换证明及精确有理资格、同信息负面结果、尺度混合全轨迹、独立复核与实际生产调用链勘察。早期部分研究回执使用投影；本轮同训练信息和尺度混合实验在该私有仓库保留原始路由元数据及实际释放记录。报告不包含凭据，原始文件身份以归档清单为准。
