# Hepta 细胞系统全仓结构审计、研究判断与 HIA 开发方案

日期：2026-12-23，America/New_York。本文区分固定版本源码事实、本次实际验证、条件性数学结论与待执行研究。完成时间和运行时长以原始回执为准。

## 一、结论与推荐路线

Hepta 有建设以 cell 为基本单位的仿生 AI 系统的可行基础。现有私有状态、持久 owner、原请求恢复、版本采用、实际训练和学习协调可以承载这条路线。推荐目标是：让计算单元具有自己的状态、时间尺度、可塑规则、消息合同与资源约束，并让组织结构在独立任务收益驱动下演化。

目前的证据支持“已实现若干可执行部件并形成研究原型”，还不足以确认七谱系共同学习、改进器的多代递归增强，或全面超过现存 agent。下一步最有价值的工作是让不同状态语义的真实 HIA 核进入同一生产恢复链，再以同信息、同总预算的独立未来任务检验收益。

基本设计建议为 **一套共同执行 stem、四种初始内核家族、七个功能谱系、动态实例数量**。共同执行 stem 是合同和生命周期；共享 encoder 是须测量成本与迁移效果的实现选项。七个谱系不要求七份大模型或七个常驻进程。现有框架应围绕状态、内核、日志和实际消费者做针对性重构，保留已经有效的 owner 和恢复基础。

## 二、审计基线、覆盖范围与分支关系

| 对象 | 固定身份／观测 | 用途 |
|---|---|---|
| 初始 main | `e55140041978c97454b0ba0d66f7b6b833e97850` | 主线架构、代码与文档审阅 |
| 发布前 main | `17568f4011b1947a3731dbc764689244b6ef0ac5` | 两项后续提交、150 文件变化均在 HCSN 研究路径；本轮 Rust/docs 路径不变 |
| 七谱系数值研究源 | `cbae9bf26407225452148539dc1cacf6b4ceea1c` | population、数值核、持久 MEM transport/owner、旧学习实验 |
| 本轮 cell 研究审阅起点 | `c7828c267f05a406269b9a65d7851ec73241ce02`，PR #8781 | gate-pair、joint belief、风险核、rollout、Uniform 后验 |
| HIA 集成候选 | PR #8667，head `2855028ae10a302f6a0a193601bb501bdbdbd4ef` | 候选集成状态；不是已进入 main 的生产完成证据 |
| HIA 产品候选 | PR #8733，head `93f49478b7056c33f1dd11ef837af70db24594f6` | 产品与生命周期候选；仍未合并 |
| 旧 canary 修复线 | PR #8779，head `7f89575044851c99995b9eb6ac28e84c8e0b8629` | 与 #8781 的研究发布线分开核对 |

初始 main 完整树清单含 18,174 个路径，其中 codex-rs 10,417、research 4,987、tools 1,047、docs 244、scripts 191；定位到 49 个 hepta crate。远端分支清单包含 5,878 个 heads、5,852 个不同 head 对象。以上是结构盘点，不是逐行读完所有历史分支的声明。

本轮深入审阅覆盖：全仓开发主线和模块组织、Cell 生命周期与调用链、Sparse 状态与 journal、原生 sequence bridge、实际训练/采用、角色合同、七谱系研究源码、最新研究及负面结果、HIA 编译与持久恢复证据、云端计算通道。现有数千分支不能按名称统计研发完成率；未合并候选、源码实现、独立功能资格和产品启用须分别记录。

最新研究根目录没有 `scripts/hepta_cells`，通过固定源和归档保存实现。其 `native_gate_pair/summaries/SOURCE_FREEZE.json` 固定 runtime blob `828cd1e867d228f3a6353a70ae0acfd31a8aed7b`，与本次修复的旧 runtime 完全一致。因此该缺口适用于最新研究实际采用的冻结源码；不同 PR 的目录差异不代表研究丢失。

## 三、已有系统基础与真实阻塞点

### 3.1 项目远景与架构层次

从当前源码组织与 canonical 开发文档看，Hepta 的长期价值在于把语言／运行时、可恢复状态单元、任务级控制和学习采用接成一套系统。建议保持四层清晰分工：HIA 提供可核对数值语义与原生执行；cell/organ 层管理私有状态、时间尺度和通信；NDU/任务层分配目标、信用和资源；学习与版本层训练候选、独立评估并在下一代采用。组织结构、状态表示和改进器也可以成为候选，但评价规则和完整成本必须可追溯。

当前 main 是 Rust/Codex 主干和 Hepta crate 的实际实现，HIA 集成／产品候选尚未合入该固定主线。因此近期路线是沿真实消费者补齐 HIA 内核和恢复语义，逐项替换已获数值与产品资格的部件。对照标准应从“能调用一个工具／输出一个摘要”提升为“状态在真实任务中被消费，错误可恢复，未来收益可测”。单独的 opcode 数、研究文件数、agent wrapper 数或候选分支数均不等于这一闭环。

### 3.2 可以直接保留的基础

`CellPopulationRunV1` 有固定 definition table 和私有作用域，实际步骤经过 enter→infer→decide→commit；已完成请求读取原 receipt，未定请求走恢复。`SequenceReaderHostV2::dispatch_prepared_cell` 是已经实现的 staged native bridge，能够记录 pending、异步运行原生计算并通过 readback/commit。但桥存在不等于 Agentd 已启用该完整生产路径。

`SharedTerminal` 已有训练、发布、加载和预测方法；`LearningIterationCoordinatorV1` 明确分开 Experience、Dataset、Training、Evaluation、Proposal、Selection、NextUse。这是可继续发展的学习执行合同。LEARN 还存在 eligibility 与 modulator 的投影、组限幅／全局限幅、动作反馈配对及四类真实时间尺度，不需要换名字重写一套。

### 3.3 状态与日志是异构分化的主要结构障碍

`CellDefinitionV1.native` 仍为 `SparseConfig`，request、snapshot 和 proposal 使用 `SparseCheckpoint`；prepare 检验 Sparse frontier，decide 构造 `SparseTick` 并调用 `sparse_tick`。换一个模型端口只改变 drive/prediction 来源，不能令持久 pair、ring、SSM 或 GRU 自动成为独立状态核。

更深一层，`CellOwnerJournalV1` 的旧提交记录存 SparseTick，冷恢复重新执行 Sparse 转移以重建 checkpoint。新内核必须有真实的 typed admission、commit 和 replay 语义。仅增加 enum 或把任意 bytes 填入旧字段会破坏旧记录含义。

全 codex-rs 的 `CellRoleV1`、`CellDefinitionV2`、`CellStepReceiptV1` 命中集中在 hepta-types；未发现普通 neuron/agentd 路径依据这些角色合同完成七谱系分派。`PopulationSparseV2` 的存在同样不能充当已启用消费者的证明。名为 cell-population 的参考 CLI 也不能替代真实 owner 消费链。

### 3.4 实际产品消费尚有两个断点

Agentd 的 `collect_neural_signal` 直接调用 `sparse_tick` 后丢弃下一 checkpoint，只返回摘要；没有经过 Cell journal。另一个断点是 intuition request 在 neural stage 前被克隆，后续评分仍来自预构造的候选分数。仅改变 envelope 中的摘要，无法证明 cell 的数值输出参与了真实决策。

第一切口应让实际 ObjectiveStart 经既有 NDU continuation 进入普通 inference owner、SequenceReader、Cell journal/readback，再由真正 scoring owner 依据已提交输出生成绑定的评分证据。保持原请求身份与绝对截止时间。Agentd 对 worker-host 目前仅有开发依赖，不能直接提升为普通依赖形成环；组合放在既有上层宿主边界。接通该消费者之后，再加新 journal 版本与真实 MEM 状态；旧 CJ03 保持原义。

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

## 五、七谱系的源码进展与下一步 HIA 开发

| 谱系 | 已核实的进展 | 下一开发切片与验收 |
|---|---|---|
| PERC | 数值化共享语义小头、Q24 仿射投影、missing mask 与版本合同 | 接真实 encoder ABI，测共享载入／缓存；冻结表示、私有小头、受控解冻对照；以未见任务质量和完整 encoder 成本验收 |
| MEM | first-cue、first/latest pair、ring-delay 的 HIA 持久状态；研究 SQLite owner；学习型 memory | 完整 WRITE/HOLD/READ/RESET 语义进入共同 owner；持久 pair/ring 的版本、读取来源、冷恢复；关闭／随机／相关／顺序打乱回放同读取预算对照 |
| PRED | GRU/BPTT、对角 SSM；HIA rot2 backward-Euler、参数 profile、受控 temporal cold consumer | 显式 dt、可用性时间、多 horizon 与校准；不规则时间、缺失输入、延迟标签；比较 GRU、SSM、冻结核和完整历史强基线 |
| CTRL | affine/margin 记忆控制；joint belief、state-risk、有限 rollout；有限 HIA 风险核 | 先解决真实生成器模型误差与有界 posterior；同 belief／payload／own-state 下比较 MAP、margin、myopic risk、rollout；再接真实 MEM 和生产 owner |
| VERIFY | 固定检查、独立数值／owner checker、评估尝试账本 | 将完整转移检查接入 admission；故障与合法边界同时验证；测误报成本，保持未来终评规则独立 |
| ACT | host invoke/readback、请求身份、pending、replay/reconcile | 以真实授权任务连接 action 与 outcome；重试／重启不重复执行；正常与打乱反馈归因对照 |
| LEARN | MEM/PRED 真实参数更新、有限信用与采用；主线资格投影及时间尺度机制 | 局部向量信用绑定原动作／参数；小模型真梯度参考；标量／向量／打乱信用对照；同时测适应、保持和反馈训练总成本 |

`joint_continual_support.py` 最初构造七个 frozen dot 实例，只把 MEM/PRED 替换为实际学习模块。因此不能把七实例清单当作七种能力已经共同训练。

每个 HIA 核先冻结形状、定点格式、舍入、溢出、时间单位、state codec 和完整输入／输出变更合同，再与独立参考比较。原生数值一致、owner 集成和科学收益分别验收。本文中的接口划分是开发方案，不是新增已发布 opcode 的声明。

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

参数场、NDU 和 Hepta Neuron 可统一到“状态如何演化、局部信用如何形成、候选为何采用”三个可检验问题。全局 NDU 用于统一目标和资源分配，局部向量信用与 eligibility 提供方向和归属；两层职责不能互相代替。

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

## 十一、下一阶段的实际验收顺序

| 优先顺序 | 可交付切片 | 完成判据 |
|---|---|---|
| P0 | live 与 cold 使用相同完整转移判定 | 错误状态／receipt 在写入前拒绝，journal 不被污染；合法路径与旧编码保持 |
| P1 | 实际 Agentd neural slot → owner → 真正评分消费，再接真实第二状态 | 原 Objective/NDU 身份和截止时间不变；真实 scorer 使用已提交 cell 输出；同一消费者运行 Sparse 与 HIA MEM，冷恢复与未知状态通过 |
| P2 | CTRL→MEM→后续查询损失→局部信用 | 复合读集、实际子调用和成本可重建；故意打乱归因会被识别 |
| P3 | 有界 belief 的学习参数／HIA 与 PRED/LEARN 收益 | 固定状态候选已完成512步D；继续控制先验／假设／成本，新T/C/S与未来E独立 |
| P4 | 七谱系与分化数量 | 四臂同信息同完整预算，保留负结果，质量／成本曲线明确 |
| P5 | 改进器的递归增强 | 同 target、冻结评价器、多代谱系、独立 meta-run、再训练与 archive 对照 |

P0 的代码修复已完成并推送；P1–P5 有各自明确的实现与科学验收。本次未完成七谱系产品闭环、长期真实工具任务验证或全面 RSI。源码树／合同数量、测试计数和持续运行时长不能替代这些出口。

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

完整交付同时保留：精确树与分支清单、canary 旧失败／新通过日志、持久帧补丁与新构建／owner 原始记录、云执行字节与完整私有 router 回执、异步证明及精确有理资格、独立复核与实际生产调用链勘察。公开研究发布对 router 账号与地址做投影，完整原始回执保留于随附审计证据。
