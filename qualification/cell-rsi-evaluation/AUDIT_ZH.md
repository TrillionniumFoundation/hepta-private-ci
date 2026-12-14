# Hepta 细胞体系、七类分化与 RSI 审计

审计基准日：2026-12-13（America/New_York）。后续计算结果以同目录执行证据为准。

## 一、对三个核心问题的判断

**Hepta 可以继续发展为以 cell 为计算和可塑性单位的系统，但现有证据不能证明真正的递归自我改进，更不能证明全面超越现有 agent。** 已有状态转移、局部训练、候选采用、恢复与路由原语；主要距离在真实表征、跨细胞信用分配、生产采用链及等预算的跨任务收益。

**基础选择应保持“1 契约 + 2 可训练 family + 7 职责”。** 共用生命周期、消息、状态、资源和谱系契约；语义 family 共享冻结表征并训练私有 head/adapter；时序 family 使用有状态递归核。检索、规则、数值和工具服务可支持任何职责。七类是当前工程分工，不是生物学推导出的最优数量。新增亚型必须证明在等数据、参数和计算预算下有独立效益；无需为凑齐“七类可塑”同时开放全部参数。

**框架需要局部架构重构与实际接线，现有 owner 和持久化边界应保留。** 将共享表征、实例状态、可塑参数、通信拓扑、执行权限和评分权分开，补齐候选训练到下一次服务的生产链。用 HIA 替换有边界的计算内核，不能靠改语言、角色名或目录组织获得 RSI。

### 证据版本与覆盖边界

| 层次 | 固定版本 | 本次用途 |
|---|---|---|
| 主干 | `e76b324a27d8fdb4a3aeddbf2794123c860c48d5` | 模块清单、Rust 实现和调用方、现有资格材料 |
| 七类 owner closure | `962e8614fc5e94861a31db8925b08f995adb5cf6` | Python 七类实现、候选训练与跨进程采用复核 |
| 历史七类实验 | `cbc5562b5793889950c55b2ec1e9cad0442e7201` | PRED、CTRL、VERIFY、EVOLVE 原件；实际提交为 2026-11-09 |
| Hepta 语言 | `e63949fb5030ad5f916a6626dc0ed84a0c02c94c` | HIA 编译器、原生对象和执行验证 |
| hepta-runtime | `71cd458a91e8e963c616c0cbe1512ca48743e53d` | 托管运行时与 HIA 服务边界 |

已做仓库文件/分支清单和关键链路追踪，并选择研究分支与原件深入复核。约 5,796 条分支清单不等于逐分支逐行审计；研究分支与主干显著分叉，不能把研究结果自动计为主干能力。主干 `MODULES.json` 的 40 个模块中，`production_implementation` 为 38 false、2 true（objective.compiler、cognitive.store）；但 40 份 `IMPLEMENTATION_MAP.json` 顶层 `productionImplementation` 全为 false。两份机器状态材料未同步，不能据此计算生产完成百分比，也不能据此断言未完成模块没有代码。详见 [声明核对](evidence/MODULE_DECLARATIONS.json) 与[主干目录][main-modules]。

收尾时 main 已前进到 `b49ecb2b7b88c95a855572b815bc514ac8413ca2`。已读取相对基线的两个 commit 和全部三个文件 patch，仅涉及 Matrix/Synapse 测试日志的 UTF-8 截断及其回归测试；七细胞、学习、HIA 和模块状态路径没有变化。[增量复核记录](evidence/MAIN_DELTA_REVIEW.json) 保留了精确文件与判断，原实验继续绑定其原 source pin。

## 二、三套分类必须分清

正式研究七类为 **PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN**。`scripts/hepta_cells/population.py` 将 PERC/MEM/VERIFY 分到 `shared_semantic`，PRED/CTRL/ACT 分到 `stateful_temporal`；LEARN 执行受限更新工作流。默认只开放 MEM head 与 PRED 核/head 两个逻辑 cell 的塑性，配置上限为 0–3。逻辑群体允许 7–128 实例，保留七职责；分区不是无限增加塑性槽位，也未实现自动分裂、合并与结构搜索。[七类实现][population]

主干 `CellRoleV1` 的 11 项是更细的语义描述：Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication。它们没有执行授权；本次未发现把这些描述映射为七类模型的生产 dispatcher。HNMF 所述七类记忆群体——Sensory Trace、Episodic Binding、Semantic Concept、Procedural Skill、Predictive World、Utility/Salience、Meta-Memory——又是记忆内部分类。三套名称不能互换。[角色定义][roles]

**EVAL 是七类之外的独立评价 authority。** VERIFY 检查任务事实、约束和动作；EVAL 判断一个更新是否有资格采用，两者的数据可见性和修改权限应分离。head 只是读出层，本身不是语言或多模态生成器，真正的 encoder/decoder 必须明确提供和计费。

### 干细胞的具体选型

软件“干细胞”宜定义为共享算子与状态/消息合同，而不是每个实例复制一套完整 LLM。参数分为共享冻结 base、器官/任务 adapter、cell 私有 head，运行状态按实例隔离；大量逻辑 cell 共用 worker 和只读权重。语义 family 提供表示、联想与检验读出；时序 family 提供 action-conditioned 状态演化。需要自然语言或多模态内容生成时，接入共享生成 decoder，embedding head 不能承担这一职责。

具体模型先保留当前已获资格的 provider 作为对照。文本候选可测试 [Qwen3-Embedding-0.6B 官方卡](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B)；跨模态候选可测试 2026-10 发布的 [EmbeddingGemma 2 官方开发文档](https://developers.googleblog.com/en/embeddinggemma-2-the-developer-guide/)。后者提供共享 768 维空间，文本/代码路径 270M、全模态 740M；它是表示模型，不是完整 agent 或生成器。这里列的是下一轮候选，尚未在 Hepta 同预算对照中获胜，现有 MLX provider 也不能被假定已支持它们。

模型选择门槛应同时考察：中英及代码任务迁移、缺模态鲁棒性、来源保真、局部 adapter 可塑性、旧任务保持、全常驻内存、批处理延迟和单位效用总费用。先冻结 base、开放 MEM/PRED 两个可塑点，再根据可重复的负迁移、时标差异或状态/权限隔离需求分出亚型；没有这种证据时，维持或合并实例都应是合法结果。

### 建议重构的五个接口

以下是待实现设计，不是本次已落地的新生产 API：`CellProgram` 绑定表示语义、typed ports、状态布局、transition/update 算子和资源界；`CellInstance` 隔离状态与谱系但共享只读 base；`Circuit` 明确边、路由桥接和通信成本；`Plasticity` 将更新产为不可变后继 generation；独立 `Eval/Adoption` 决定是否让后继获得下一次服务资格。

回路内可使用有界步数/时间的递归状态迭代，外层 TaskFlow 继续编排任务生命周期，无须为仿生性移除外层 DAG 和执行约束。连接两个同维向量不证明它们具有相同语义；更换 encoder 或连接独立训练的 cell 时，需要显式表示桥接、迁移和保持实验。快速 belief/状态、中速 head/局部塑性、慢速 base/图结构三个时钟应分别记录。

### 主干真实链路与缺口

`hepta-neuron/cell.rs` 已有 prepare → infer → decide → commit，以及 generation、frontier、mask、deadline、预算和 CAS 约束。`cell_head.rs` 有 Q24 仿射 action/value/uncertainty head；`multimodal_stem.rs` 与 worker stem 是冻结数值投影，不能称为已训练的多模态基础模型。另有 f32 非线性 task head、Q12 hard-tanh memory model、表格型 world model、迁移/重置/回滚原语。

但在所检主干中，`CellInputEncoderV1` 具体实现只出现在测试支持和测试文件，`CellUpdatePortV1` 只找到测试 Learner；七类 Python package 尚未进入该主干。`cell_circuit_route.rs` 有带类型和维度检查的路由机制，缺默认生产调用证据。`cell_split_owner.rs` 的七阶段是 CAS、状态迁移、影子子代、选择、使用、监督栅栏和切换，**不是七种细胞**；canonical startup 尚未安装完整端口。需要真实 artifact/state/supervisor/route adapters、重启读回与消费者调用证据。[主干源码][main-neuron]

不能因此说“所有学习都未接线”：`agentd/runtime.rs` 可按配置启动 plasticity/shared-terminal owners。`AgentdNeuronOwner` 的构造或导出则不等于它默认启动。`IterationLedgerV1` 是有边界的外部记录机制，不能代替优化器、独立评价器和采用权限。

## 三、七类开发进度与逐类验收

下表中的“当前”指固定版本的真实实现，不把设计中允许的 family 当成已经训练的模型。[组装与训练源码][closure]

| 类别 | 当前输入、状态、输出与学习 | HIA 开发先后及验收条件 |
|---|---|---|
| PERC 感知 | 冻结 provider → 私有线性/低秩 head；最新闭环为二维输入、单位映射与两个偏置，共 6 个固定参数。历史 native encoder 有 latent/来源双通道，未提供真实媒体训练收益。 | 先固定 encoder receipt、模态/时间/缺失 schema，再实现投影、归一化与置信度内核。以未见组合、缺模态和主动采样的终局收益对照固定 encoder；不能只验形状正确。 |
| MEM 记忆 | 私有 association/ranking head 支持 MSE/CE、SGD。闭环 6 个可塑参数、8 个 cue、64 步；真实候选与状态采用已发生，但只是符号关联分类。 | 先做来源可追溯的写入、失效、删除、精确检索，再做 HIA 排序/压缩、慢速巩固。对照 exact/RAG；共同测事实正确率、旧知保留、压缩失真、字节和延迟。 |
| PRED 预测 | `observe` 按 episode/cursor 推进，`predict(action)` 不推进；GRU/简单对角递归支持 BPTT、Adam、fresh hidden。闭环 input 2/action 1/output 2/hidden 4，118 参数、8 个两步 episode、64 次更新。 | 先迁移有界状态转移和完整动作条件化读出，再迁移更新。对照 GRU、简单递归、冻结预测和必要的更强基线；验长跨度校准、隐藏 NLL、决策收益及重启状态一致性。 |
| CTRL 控制 | 设计允许 temporal policy；当前闭环仅用数值 dot 运算汇总 MEM/PRED margin。历史有 actor-critic、蒸馏、MPC 和 learned router。 | 先将价值、风险、信息增益、计算费分别编码，再做 HIA 候选归约/预算路由。固定预算验 regret、任务成功和迁移；用干预任务检验是否真正利用相关性与信息价值。 |
| VERIFY 验证 | 当前为 RuleVerifier，检查 binary action 与 operation 绑定。历史真实语言模型上训练过 logistic readout；不等于已校准通用 critic。 | 先做类型、前后置条件、来源一致性内核，再研究语义误差检测。报告误报、漏报、选择覆盖率和校准；检查开销纳入收益，独立 EVAL 的标准保持不可由候选修改。 |
| ACT 行动 | 当前为 SQLite 支持的 ToolCell：一次 ACT、零外部效果；宿主持有工具执行权。设计中的 temporal skill 尚未因该闭环获证。 | 先完成动作 schema、结果反馈、幂等与中断恢复；HIA 只计算合法候选/技能状态。以可复核环境终局、失败恢复和总费用验收，再测学习技能是否优于固定脚本。 |
| LEARN 学习 | 确定性 WorkflowPort 调用真实 MEM/PRED producer；消费持久化观察、生成候选；丢 ACK 读回避免重复训练。没有已证实的多代改进器增强。 | 先固定数据/目标/优化器/预算清单，再做 eligibility、归一化、裁剪与稳态内核。分别验新任务获取、旧知保留及更新因果效益；最后对新旧 editor 做同 target 交叉评估。 |

CfC 的方程和 BPTT 实现存在，但 population 准入 registry 仍仅接受 GRU/`diag_ssm`；HCSN 未准入。简单对角递归不能直接称为 S4/Mamba。应先用时间间隔变化等能区分归纳偏置的任务决定是否增加 family，避免以新名词替换实证。

### 最新闭环到底证明了什么

`population_closure.py` 的 producer、WorkflowPort、组装、评价和 resume 实际连通：从 SQLite 保留的原始观察训练候选，经另一个进程评价，由 owner 采用，再在新进程加载服务。24 条观察被消费，2 次 LEARN、1 次 ACT，3 次 receipt replay 没有新增调用。训练 8 个 cue、评价 6 个 cue、fresh cue 为 0.8，都属于“第一 cue 是否为正”的同一任务。

MEM NLL 从 `0.6931471805599453` 降到 `0.1640689840064376`；PRED 从 `0.7633060857223191` 降到约 `0.0002753657476533228`。这确认有限的训练—采用—再次服务链，不代表新任务泛化、七种习得能力或 RSI。三个 PID 不是三个独立科学重复，也不是独立身份托管。已有 epoch/stale-run、A→B→A 观察不可复用、pending/replay/readback 检查；任意进程杀死恢复、联合原子采用、native daemon 启动与独立评价凭据仍需分别验证。

### 历史负结果必须进入下一轮设计

| 研究 | 实际结果 | 对下一步的约束 |
|---|---|---|
| 角色可识别性 | 固定 feature、task ID 与局部更新时钟时，task-conditioned bank 与独立 heads 可有完全相同参数和预测；AdamW 全局时钟/衰减会改变算法。 | 必须测归纳偏置、学习信号和通信的因果作用；按角色拆存储不证明功能收益。 |
| MEM v6 | 语言门 0/15；正确 128/192，oracle 192/192；生命周期 270/270。参数化/精确检索延迟比约 1.804；每例 3 副本，15 例累计 45 副本为 7,590,135 对 4,890,696 字节。 | 生命周期正确不能代替语言能力或成本优势。replay 保留 120/120 对无 replay 111/120，但曝光量为 4 倍；两种结构试验各 5 seed 全选 fixed_4，结构采用为零。 |
| PRED-1 | 48 fits，5 个确认 seed；平均 gain `0.01913140196`，低于预定 `0.02`；91.4% 来自 seed 202，其他四个均值约 `0.002054`。 | `p=0.03125` 不替代实用效应门槛；同字节 checkpoint 恢复不能扩大独立 seed 分母。 |
| CTRL-1 | 24 learner、12 router、864 确认结果、13,824 轨迹，只有 3 个训练 seed；fixed hybrid 效用最好，learned router 更省计算但效用较低；joint/mean MPC 的 96 对完全相同。 | 增加真正区分模型的任务；同 CPU allowance 的蒸馏未胜 actor-critic，不能宣称 learned routing 已占优。 |
| VERIFY | Qwen3-0.6B、SmolLM2-360M；108 轨迹、652 forward、88,151 token、3 个 readout seed；7 arms 均接受 4/12、接受错误为零，部分分数在 arm 内恒定。 | 少量零错误不证明校准与净收益；完整成本和实际预算匹配尚未成立。 |
| PERC / router | PERC 有 190 native、24 Python 测试及 32 合成轨迹，真实 encoder 训练为零。主干 router 用 111 teacher states、3,072 features；选择集 4/8，与 pooled/BP 相同。 | 测试数量不等于真实感知实验；96 次候选调用不能当 96 个独立任务。 |

这些是历史材料复核，本轮未重跑全部实验。[PRED 原件][pred-old] [CTRL 原件][ctrl-old] [VERIFY 原件][verify-old] [MEM 原件][memory-old]

## 四、EVOLVE 已有交叉实验：必须保留负结果

历史 EVOLVE-1 **已经采用 solver × improver 的 2×2 设计**，本次不应声称首次提出交叉评价。3 条 discovery 谱系产生 12 runs、72 attempts，执行全部成功；12 runs 满足有限效应阈值，但 **qualified 为 0，unresolved 为 12**，原因是 `EFFECT_OBSERVED_FULL_QUALIFICATION_UNRESOLVED`，不是运行报错。[原协议][evolve-protocol]

列内顺序为 S0I0、S0I1、S1I0、S1I1；单位为准确率比例：

| discovery seed | 新任务 gain | 旧任务 retention loss |
|---|---|---|
| 104729 | .156250 / .125000 / .14453125 / .11718750 | .07421875 / .01562500 / .09375000 / .03125000 |
| 130363 | .17578125 / .08203125 / .16796875 / .08203125 | .09375000 / .02734375 / .08984375 / .02343750 |
| 155921 | .10937500 / .05859375 / .10937500 / .06640625 | .12109375 / .03515625 / .12109375 / .05859375 |

| 对比 | 精确值 | 百分点 |
|---|---:|---:|
| editor 效应，固定 S0 | −15/256 | −5.859375 |
| editor 效应，固定 S1 | −5/96 | −5.208333… |
| 两 target 平均 editor 主效应 | −85/1536 | −5.533854… |
| interaction：S1 效应减 S0 效应 | 5/768 | +0.651042… |

子 improver 在每条谱系、两种起点下的新任务增益都较少，遗忘也较少；正 interaction 不能逆转负 editor 主效应。被改进对象是 **9 参数 NumPy logistic SGD**，不是 HeptaCore；8 维输入的旧/新目标分别为 `x0+0.8*x1>0`、`x0-0.8*x1>0`。I1 从 8 种 replay/lr 策略的开发分数形成冻结采样分布，S1 是 S0 之后固定 16 步准备训练，不是自然演化出的 solver。训练/开发/接受使用 Gaussian，隐藏/保持使用 uniform[-2,2]，仍来自同一合成生成器。

缺口是独立谱系与 source-group 证明、独立 native evaluator、后继 native 使用/恢复、完整费用，以及真正确认性的任务面板。记录中 CPU penalty 为 0，`net_improvement` 因而等于 heldout gain；能源/供应商费用为 `null`，known lower bound=0 仅代表非负下界，**不得填成实测零成本**。3 条声明谱系不是 72 个独立样本。旧数据可映射为回顾性诊断表，不能重新包装成预注册确认集；新门槛状态必须是 **INCOMPLETE**。精确来源、源文件 hash、成本和映射条件见 [EVOLVE1_EXACT_SUMMARY.json](evidence/EVOLVE1_EXACT_SUMMARY.json)。

### 适应—保持权衡的额外核算

负 gain 差不能推出所有效用都下降。由三个 lineage 的原始四臂值精确计算，平均 retention loss 差为 $-103/1536$。若回顾性定义 $U_\lambda=\mathrm{gain}-\lambda\,\mathrm{retention\ loss}$，则

$$\Delta U_\lambda=\frac{-85+103\lambda}{1536}.$$

因此 $\lambda>85/103\approx0.825243$ 时差值转正；$\lambda=2$ 时为 $121/1536\approx0.0787760$，即 **7.87760 个加权效用百分点刻度单位**，不能称为新任务准确率提高 7.87760 个百分点。S0、S1 分别为 $21/256$ 与 $29/384$，六个 lineage×stage 对比在该权重下都为正。此处没有适应/保持两目标上的单方严格支配。

权重 2 有历史 discovery 评分依据，但未作为最终确认阶段共同效用主终点冻结；原验收使用 gain≥0.05、retention loss≤0.15 两个约束。故本次将其保留为回顾性敏感度，不改原门槛或 HOLD 状态，也不把未归一化效用直接填入新 `[0,1]` 评分 gate。该结果支持下一轮事先统一 NDU/保持/成本的效用定义，再做新来源确认。完整数值见 [敏感度证据](evidence/EVOLVE1_UTILITY_SENSITIVITY.json)，由 [精确计算程序](analyze_evolve_tradeoff.py) 产生并独立复核。

## 五、计算神经科学给出的研究方向

以下是有范围限制的机制依据；从论文到 Hepta 的部分是研发推论，不是论文已经验证了本项目。

2025 年的 [人类皮层发育谱系图谱](https://www.nature.com/articles/s41586-025-09033-8) 支持分化受谱系与发育阶段影响，但不能据此推导软件必须恰好有七类。2026 年 12 月的 [E/I 平衡编码局部误差研究](https://www.nature.com/articles/s41467-026-79423-7) 用计算模型说明定向抑制反馈可以编码局部学习误差；对 Hepta 的可测推论是将局部 eligibility 与回路误差信号配对，并与 BPTT 比较方向、延迟信用和最终收益。它不证明权重编辑可以普遍消除梯度、训练数据或学习成本。

| 一手研究 | 对 Hepta 的可检验推论 |
|---|---|
| [皮层谱系图谱，Nature 2025](https://doi.org/10.1038/s41586-025-09033-8) | 祖细胞输出受阶段影响；共享程序加分化条件合理，但不能推出软件应该有七类。 |
| [GLE，Nature Communications 2026](https://doi.org/10.1038/s41467-025-66666-z) | 局部误差与预期动力学可研究时间信用分配；仍需明确近似条件，对照 BPTT，不能宣称无需梯度或训练。 |
| [海马解耦表征，Nature Neuroscience 2026](https://doi.org/10.1038/s41593-026-02491-x)；[压缩 RAG，Nature Communications 2026](https://doi.org/10.1038/s41467-026-74357-6) | 测 PERC 的上下文解耦及 MEM 的检索、压缩、重放协作；同时量化失真，标签不同不等于功能分化。 |
| [感觉预测回路，Nature 2026](https://doi.org/10.1038/s41586-026-10690-6)；[稳态集群，PRX Life 2026](https://doi.org/10.1103/b6tm-8q3d) | 联合研究 PRED/CTRL 的误差信号、抑制与拓扑；先加活动/预算约束再允许增殖。结果来自特定生物或模型回路。 |
| [持续学习可塑性流失，Nature 2024](https://doi.org/10.1038/s41586-024-07711-7) | 新知识学习速度与旧知识遗忘分别计量，低贡献单元更新作为消融变量，不能把长时间训练当持续改善。 |
| [AIDE² v1](https://arxiv.org/html/2609.26457v1)、[Flex-RSI v1](https://arxiv.org/abs/2611.08946v1)、[Waiting for Gödel v1](https://arxiv.org/html/2612.06167v1)，均为 2026 预印本 | 固定预算、隐藏最终测试、editor/target 分离；有限任务改进不证明改进器增强，更不证明无限递归提升。 |

状态推断、参数学习、结构选择应分三个时间尺度。主动推断与 NDU 的关系必须给出生成模型、偏好和近似条件，不能仅按术语建立等价关系。[主动推断研究](https://doi.org/10.1038/s41467-026-77209-5)

## 六、条件稳定性与 RSI 评价的不同边界

对耗散子回路，令状态更新的逐 cell Lipschitz 系数组成非负矩阵 $A_t$。若存在共同 $w>0$、$q<1$，对所有允许模式满足 $A_t w\le q w$，则加权最大范数误差有

$$e_{t+1}\le q e_t+\delta_t,\qquad e_t\le q^t e_0+\frac{\delta(1-q^t)}{1-q}\quad(\delta_t\le\delta).$$

证明由逐 cell 三角不等式、取最大值及几何级数得到。固定图各自稳定不足以保证切换稳定，需要共同约束。严格全局收缩会消除初始状态差异，长期记忆应放在显式存储或独立保持路径。**这是条件稳定性充分命题，不是效用提升或 RSI 定理。** 局部 loss 下降不能推出 $\Delta J>0$；系统效用 $J$ 必须扣除计算、通信和风险成本，并通过信用对齐或因果消融验证。

editor 评价应固定 target 面板、隐藏评分器、预算与停止点，以独立 source cluster 为统计单位。共用 baseline 时配对差可化为 $u_1-u_0$，不同 baseline 不能消去。效用跨度为 $R$ 时差值范围为 $[-R,R]$；独立 cluster 的非负权重和为 1 时，单侧 Hoeffding 半径为

$$r=R\sqrt{2\log(1/\alpha)\sum_c w_c^2},\qquad LCB=\overline\Delta-r-\epsilon_{num}.$$

等权时 $\sum w_c^2=1/K$。误将差值范围宽度写成 $R$ 会使半径少一半。两效用各按步长 $1/S$ 最近舍入时，配对误差上界为 $1/S$，归一平均不再乘样本数；整数效用精确时误差为零。LCB 超过预定实用阈值才支持该分布/预算下的正效应。[Hoeffding 原文](https://doi.org/10.1080/01621459.1963.10500830)

hash/ID 不证明样本独立、任务执行或评分器冻结；反复窥视隐藏集不能沿用固定样本保证。HIA 算术通过不能补足科学前提。本轮应在旧交叉设计上强化固定面板、source cluster、正确范围及量化界限。

## 七、HIA 实证、已修复问题与剩余顺序

主干 CellNative 仍为 Rust。独立 [Hepta 工具链][hia] 有 typed SSA/CFG、x86-64 编码与 ELF 生成；本次生成 1,000 字节对象并实际通过两项 native 调用测试，GNU ld 负责链接。[hosted runtime][runtime] 的 Python admission/worker/SQLite 与 Rust MCP/SSH/进程管理仍存在。原生内核执行不能外推为整个运行时已改用 HIA。

历史 [native64][native64] 有两主机、原 Rust 239 测试、128 full-head、2,520 scalar-return，含 64 feature/10 action 训练 head；本轮未重跑，未确认速度优势。有界 i64 累加不能推广到任意 i128 head。Q24 需在完整含 bias 的和上一次向零截断；逐项除法或负数右移不等价。晚期 trap 可留下部分字节，宿主应整块验收。

本轮[数值修复与独立证据][numerics]保留原始失败及历史 source pin：

- 原 `[40,0]` logits 的正确类别 NLL 错为零，梯度不守恒。改用允许/排除质量比、`log1p` 与配对梯度；800 位 Decimal oracle 验证尾概率、平移和全允许零信息。6 个新增方法在旧版出现 28 个失败子例；修复后连原 BPTT/closure **23/23** 通过。
- 有限权重 `[1e308,1e308]` 的求和溢出，改为先按最大值归一；不可表示的极端 logit 差显式拒绝。2 个新增方法在旧版有 4 个失败子例，后续定向 **14/14** 通过。CI 入口列 **25** 个方法，不代表本轮重跑全部 25；后续没有重复完整 closure。

执行次序应为：真实 encoder/data/cost receipt 与独立 EVAL → native owner 启动、采用、下一次使用和恢复 → 固定图下冻结/MEM-only/PRED-only/联合塑性及稳态消融 → 七职责等预算因果检验 → 图结构演化 → 新来源 editor 交叉确认与多代复验。逐类 HIA 内核按第三节推进，先数值等价，再任务效益；整数执行不外推为 GPU 浮点训练。

## 八、本轮实际 Kaggle 复核与新增 HIA 评估器

### 云端实际执行

本轮优先尝试 HeptaRuntime 的 Colab，再使用已授权的 Kaggle CPU。原始研究源码固定为 `962e8614`，47 个模块未修改，计划只把原种子统一加 1000。它不是上面数值修复版本的云端验收。唯一 notebook `151978331`、版本 `1` 已由官方接口观察为 COMPLETE，实际计算约 116.45 秒。完整记录见 [云端报告](evidence/cloud/CLOUD_REPLICATION_REPORT.md)。

分化对照完成 12 次真实梯度拟合、288 个 optimizer steps。三个种子的 shared-bank 与 routed-head 参数和预测完全相等；二者 MSE 分别约为 0.0129101、0.00223939、0.00227312，均低于各自冻结对照，但没有分化布局优势。已知 task ID、同初始化、同训练时钟和相同假设空间解释了这一等价；没有真实任务、学习路由或负迁移实证。

有限改进研究实际包含 576 次 adaptation 调用、901 次内部数值 fit；另有 56 个初始 case 的 112 次旧任务最小二乘。确认阶段为 8 个 seed group × 3 类输入分布 × 4 个冻结 arm，共 96 个模型；96 次冷进程重载与 receipt replay 均匹配。24 个 parent-to-promoted 配对的 MSE 差全为 0，所选模型 digest 也全相同，普通受限搜索选出相同程序。

计算简化使这 24 个 case 合计省 718,744 dense MAC，但源协议计入的 evolution search/validation 成本是 82,173,168；本批净节省为 **−81,454,424**。约 2,744 个同分布后续任务只是平均节省持续不变时的摊平估算，未证明实际长期收益、wall time、内存或能耗优势。结果为 **HOLD / NoUpdate**，没有生产采用。

38,654,796 字节完整归档已在 ROG 下载，并逐项复验 4,659 个 manifest 文件、59,632,173 解压字节和 47 个源模块 hash。Kaggle 列表声明大小与真实文件冲突被保留；依据是 execution manifest、HTTP 字节和本地 hash 三者相符，未声称 provider size 相符。Git 中保留小证据、精确 runner 压缩包和原归档身份，38 MB 原归档仍在原 Kaggle v1 与 ROG。

Colab 的唯一 job 未 dispatch，因 `AUTH_KEYRING_LOCKED / AuthRequired` 被本地取消；本次专用 runtime 的关闭也被同一授权问题阻断，`release_confirmed=false`。部署的 HIA MCP describe 可返回合同，但读取原 artifact 出现 `publication_invalid`；这些基础设施问题与本地 direct backend 成功分别记录。

### 新增 HIA 评估器

本目录 `editor_delta.hepta` 实现配对差、两阶段 editor 主效应和严格整数门槛；Python host 固定来源与面板、用独立 cluster 数计算保守界，并保留精确有理数下界。共享 target checkpoint 可跨来源复用；同一来源不能被拆成多个独立 cluster。host 会拒绝与精确整数参考不符的 native callback，避免错误适配制造阳性结果。

新执行记录包含 2,052 个配对数值、1,024 个 crossed sum、7 个门槛边界、43 个独立 VM 对照、8 次真实 native trap、4 组完整合成 panel，以及 11 个 host 测试。使用固定 Hepta 编译器，由 direct backend 生成 x86-64 机器码并实际调用；编译器仍由 Python 托管，GNU ld 负责链接。详见 [方法、推导与重现](README.md) 和 [执行记录](evidence/native/RESULT.json)。

这些数据验证算术与接口一致性。合成 positive fixture 不是 Hepta 学习成功；其输出保持 `general_rsi_demonstrated=false`、`production_adoption=false`，也不冒充独立 EVAL 授权。

真实表征、生产接线、跨任务优势、独立确认和 RSI 仍未闭合。已有成果足以收紧下一轮设计和修复具体缺陷，不能把工程测试数量或云端执行成功改写成“全部 blocker 已闭合”。

[main-modules]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e76b324a27d8/docs/modules
[roles]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8/codex-rs/hepta-types/src/cell_role.rs
[main-neuron]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e76b324a27d8/codex-rs/hepta-neuron/src
[population]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e/scripts/hepta_cells/population.py
[closure]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e/scripts/hepta_cells/population_closure.py
[pred-old]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbc5562b5793/qualification/pred1/evidence/RESULTS.zh-CN.md
[ctrl-old]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbc5562b5793/qualification/ctrl1-decision-cell-20261108/README.md
[verify-old]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbc5562b5793/qualification/cell-research-stages-20261108/followthrough-20261108/README.zh-CN.md
[memory-old]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e76b324a27d8/qualification/memory-cell-v6
[evolve-protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbc5562b5793/qualification/evolve-1-20261108/PROTOCOL.md
[hia]: https://github.com/TrillionniumFoundation/Hepta/blob/e63949fb5030/README.md
[runtime]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/71cd458a91e8/docs/HIA_AGENT_NATIVE_MCP.md
[native64]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a172fbb2e91f/qualification/hia-native64-results-20261201/README.md
[numerics]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b98332e42a15/qualification
