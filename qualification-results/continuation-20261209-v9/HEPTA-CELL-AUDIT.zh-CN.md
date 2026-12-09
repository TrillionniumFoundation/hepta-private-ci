# Hepta 全仓架构与七类分化细胞研究审计

**纽约时间 12 月 9 日 03:35 更新。** 原生验证 Cell 和预测 Cell 已完成真实后端调用、独立来源核对与新进程恢复。七个持久绑定在 5,120 个部署环境上的完整试验得到 1,404 次数据库操作净节省，普通同信息算法作出相同选择。新增 448 个确认事件的时间信用试验尚未通过预设收益门。三个 Colab CPU 与三个 Kaggle T4 候选当前均返回可申请资格，新的云端工作正进入正常执行流程。七类角色的共同任务、实际失败、完整费用和剩余条件见第四十节。

[固定源码、软件试验预登记与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d0f4db0fa772b5d5310306cba7214ec361565853/qualification-results/continuation-20261209-v9)

初始审计日期：2026-12-07（America/New_York）  
早期研发检查点：2026-12-08 17:58（America/New_York）  
主仓库：TrillionniumFoundation/hepta-private-ci  
固定主线：`494689d10dde0883f9140b9ed6c42f1c97833fac`  
审计性质：全仓文件与模块清点、架构及关键调用链源码审查、七类细胞跨分支研究取证、公开研究对照，以及随后实际源码修复、数学推导、原生运行和机制实验。第一至十二节保留初始审计快照；第十三至二十七节依次保留中间检查点；第二十八节更新真实原生速率实验、完整64帧导数冲突、编译修复、第三代普通闭环、模型保持用途与最新一手研究。第二十九节记录完整64帧两尺度诊断的实际通过、第六原生门的两处失败及第七门、模型保持路径重新发现的锁内worker问题与修复进度。历史失败不被新成功覆盖。新增工作位于独立研究分支，未合并主线。

## 一、核心判断

**Hepta 已有足够实质的基础，值得继续发展为以可学习、带状态的 Cell 为单位的系统；现有证据尚未证明通用 RSI，也没有证明对现存 agent 范式的全面优势。** 两个判断应同时成立：不能把真实的编码器、参数训练、持续状态、原生生成、冷恢复和稀疏计算资产说成“只有概念”；也不能把这些组件分别通过的资格测试，拼成一个已经持续自我改进的系统。

下一阶段的主要任务是兑现仓库已经提出的 `DecisionCell → Neural Circuit → Organ → System`。最有希望的差异化能力，是在有限资源下持续积累经验，改变内部表征、预测、技能和协作结构，并让后续学习更快、更便宜。七个角色名、更多模型实例或更多代码分支本身，不构成这种能力。[R01][R02]

本报告的具体建议是：

1. 保留现有七类**功能角色**，允许角色内部出现多种计算类型。把细胞类型、功能角色、模型后端、运行实例、数据所有者和 NDU 主体明确区分。
2. 将已有统一干细胞合同接入真实运行，支持表征、时序动力学、生成三个可学习后端族；确定性检索、事务、数值算法和效应执行继续作为支撑组件。
3. 保留四十模块的所有权与运行基础，集中重构细胞的数据、状态、学习、信用分配和回路执行接口。无需全仓推倒重写。
4. 先完成一个七类角色共同工作的真实持续任务，再以受控实验决定哪些分化、连接和学习规则值得保留。
5. 把 RSI 验收推进到“后代改进算子在新任务族、相同预算和相同初始系统上，更有效地改进系统”，而不止是后代分数更高。

## 二、审计范围、来源和验证边界

### 2.1 全仓清点

本次取得未截断的主线递归 Git tree：13,096 个 tree/blob 条目，其中 **11,575 个文件对象、122,456,598 字节**。主线包括 49 个 `hepta-*` Rust crate、1,551 个这些 crate 内的文件，其中 1,295 个 Rust 源文件；架构注册表有 **40 个模块**。这些数量用于说明清点范围，不是完成率。

远程分支清点得到 7,341 个 heads。对七类细胞、stem、Neuron、HCSN、NDU、运行集成、学习闭环和近期原生回路分支进行了针对性追溯。**没有把 7,341 个分支每个历史版本逐行人工复审，也没有重新运行仓库全部历史模型实验。**“全仓”在这里表示完整文件与模块盘点、全架构覆盖和目标相关主链路的深入取证；不同层级的审计深度在证据中明确区分。

审计末再次查询远程 `main`，仍为上述固定提交。研究分支进度不能自动计入这个主线。

### 2.2 本次实际执行与独立复核

- 实际执行 `python3 scripts/hepta-docs.py verify --profile development`，退出码 0，得到 `PASS_HEPTA_DEVELOPMENT_DOCS_V8`。它覆盖文档、注册表、协议、引用和所有权约束；**不是模型能力或运行闭环测试**。
- 该检查报告 40 模块、205 contracts、58 protocols、67 durable data domains、91 work packages；`historicalEvidenceRevalidated=false`。数字应按检查器定义理解。
- 逐模块解析 IMPLEMENTATION_MAP，检查其中映射的入口路径和测试路径在当前 checkout 是否存在，未发现缺失路径。路径存在不能证明调用发生或测试通过；映射文件中的 `sourceBase` 多为更早提交。
- 初始主线审查阶段工作树无代码修改，未重新编译整个 Rust workspace。随后研发的代码改动、原生 Rust 定向与包级测试、Python 冷进程和状态实验，另见第十三节；不能把初始阶段的这句话延伸到后续研发。
- 独立核对原生稀疏回路和 observation cache 两个归档的 SHA256、逐成员大小和 hash；从保存的原始标签和预测重新计算 MSE，并从原始 wait4 记录重算 CPU 比值。未执行归档二进制或重新采集实验样本。

主线 `blocking-ci` 与 `postmerge-ci` 在所查记录中为失败。已读失败样本既有 OCI registry 401 等基础设施问题，也有真实测试失败，如 `tool_start_is_not_called_when_pre_tool_hook_prevents_execution`。因此不宜将红灯全部归咎于环境，也不能将它直接解读成七类细胞科学假说失败。[R03]

### 2.3 必须分开的三种“七”

| 分类 | 内容 | 与本次问题的关系 |
| --- | --- | --- |
| 七类分化细胞 | 感知编码、记忆关联、预测模拟、决策协调、动作生成、验证元认知、学习发育 | 本报告主要对象 |
| 七个 intelligence composition owners | objective、utility.ndu、neuron、prompt、intuition、context、evaluation | 模块组合所有者，不等于七种细胞 |
| 七类 HNMF engram populations | SensoryTrace、EpisodicBinding、SemanticConcept、ProceduralSkill、PredictiveWorld、UtilitySalience、MetaMemory | 记忆表征分类，不应与七角色按序一一对应 |

七类角色的显式 `cell_roles.rs` 在固定分支 `f83e9323…` 中，所审主线不存在该同名文件。主线已有很多相关计算与运行能力，因此“主线无此枚举”也不能推导为“所有细胞工作都没实现”。[R04]

## 三、项目远景与当前框架的真实位置

### 3.1 现有顶层设计已经允许高度仿生的计算

V8 的设计包含：共享基座、organ adapter、cell adapter/head、私有有界状态、稀疏激活、侧抑制、适应阈值、资格迹、预测误差、OOD 和弃权；细胞组成有类型端口的回路，器官隐藏内部结构，参数与结构更新分不同时间尺度进行。它还明确规定 Cell 不自动拥有进程、数据库或模型服务器。上述方向与所需系统相容。[R01]

NDU 的 System、Domain、Agent、Episode 层次也不要求每个 Cell 各自运行完整 FBSDE 求解器。局部细胞可以计算贡献和资格迹，器官与更高层提供较慢的目标和信用信号。把每个微小激活都做成中央 RPC、全局事务或独立模型调用，会背离现有设计。[R01]

### 3.2 主线已经有的工程资产

主线包括共享编码器 owner、Q24 affine head、多 population 稀疏激活机制、局部 plasticity 统计、模型与来源绑定、durable journal、artifact 发布与撤回、版本与代际围栏、Agentd 组合及原生 TaskFlow/Circuit 实现。尤其 `SharedEncoderOwnerV1` 已使用 `Arc` 共享特征；不能再依据十月文档认定“共享完全未实现”。[R05]

主线 `Circuit V2` 也已存在，具备持久执行与有界反馈；当前实现按每个 circuit run 顺序推进 activation；多个独立 run 或 OrganCall 内部不因此必须全局串行，且本次没有在 Agentd/Intelligence 的正常启动路径中发现它的实际消费者。问题已经从“有没有回路类型”转为“有没有接入真实业务并支持需要的并行性”。[R06]

### 3.3 尚未形成系统能力的连接

本次主线调用链审查发现以下断点，属于当前快照判断：

- `IterationLedgerV1` 在本体和测试中存在，但未建立接入正常产品路径的持续自改进循环。
- Cell split 的执行 ports 在所查主线只有 mock owner 实现；split/merge 接口的存在不代表有用的自发生长。
- `submit_parameter_plasticity_v1`、`submit_topology_plasticity_v1` 的主线实际调用主要仍是测试；候选准入与真实训练、选择、安装、下一次使用不是一回事。
- 参数 bundle owner 的内存 CAS 实现尚不能替代完整、持久、具有实际消费者的安装链路。
- 稀疏 population V2 与既有 durable journal V1 的迁移关系需要明确。
- 主线 NDU 已有真实数值求值与 shadow regression；独立生产结果来源、训练信用和真实部署闭环的资格应分别检查。

近期 observed-cell-learning 集成分支已经推进 predecision、校准 activation、来源绑定更新 lease、冷恢复和候选 artifact 发布等原生路径。应把这些新结果逐项纳入统一主线，不能用旧缺口清单否定后续工作，也不能用一个成功 CLI 替代常驻服务全部路径。[R06][R07]

## 四、七类分化细胞：当前进度与下一步具体计划

本节把历史机制、最近专项和最新共同运行基础合在一起看。测试数是工程检查数量；任务数、训练种子、不同模型和同一任务的重复视图分别计数。

### 4.1 感知编码细胞 — PerceptionEncoding

**已实现。** 有真实共享文本与多模态编码器、私有 head、feature bundle、原生 typed encoder 接口和恢复路径。十月 23 日共享实验曾在 1,024 逻辑实例上测到 dispatch 加速，但只有 32 份独特状态，不能解释为 1,024 个不同能力。十一月后续 stem route 又实测了一个真实 MLX 模型由四个独立 head 共享并进行 256 次真实 SGD 更新，使用八条 fixture 输入，尚未建立语义泛化。[R08][R09]

PERC 的更晚专项使用真实 MobileNetV3-small、576 维特征、只在 TRAIN 拟合的 PCA，以及六个训练过的 tanh 排序 head。三种子与 30 个独立合成确认任务形成 90 个 task×seed 结果：规则 90/90、global head 49/90、dense head 63/90；神经路径线上 wall 成本约规则的 34 倍。它们是有效实现与有效负面结果。后续 Rust owner 重放六个历史 head 的 180 个 case，Python/Rust 排序 180/180 一致；辅助 sparse/calibration 路径 180/180 弃权，尚未给出任务收益。[R10]

**关键问题。** 结构正确、训练 loss 降低、原生算子一致，都不能保证信息表示适合决策。当前较窄的文档 fixture 上确定性规则很强；提升需要来自真实混杂输入、关系理解、缺失信息或跨模态不确定性的处理。

**下一步研发。**

1. 保留原规则、原 encoder 和原 head，建立真实来源分离的文档/视觉/音频任务。按文档来源、模板、时间和任务划分，而不仅随机拆行。
2. 同时比较 pooled embedding、少量 token/region slots、轻量 encoder 内部 adapter。消融信息压缩和学习方式，避免把 768 维截成 512 维当作无损兼容。
3. 端口增加事件时间、观测时间、缺失模态、来源、置信度与可回读证据。模型对缺失数据的估计不得覆写原始证据。
4. 用独立校准集重做 sparse activation 的尺度、阈值与拒绝条件。先解释为何已训练 head 有排序而实际稀疏路径全部弃权。
5. 验收以终端任务正确率、selective risk、真实在线成本和跨来源迁移为准；只有正收益时才分出空间、时序或跨模态专门化子型。

### 4.2 记忆关联细胞 — MemoryAssociation

**已实现。** V13 使用冻结 MiniLM-L6-v2 ONNX 编码器和真实可训练残差 adapter；V14 进一步在 encoder 的 query/value 内插入 rank-4 LoRA，配八分类头。因此当前进度早已超过“存储接口”或“只改提示词”。V13 还留下三个 CI boot、13 项严格检查的跨 VM 续训证据，包括参数、Adam、RNG 和 sampler 的逐字节延续。[R11]

**能力结果尚不充分。** V13 原技能每种子 72 题的正确数由 59/61/61 降为 52/55/48，新绑定是 12/12。无 replay 时旧技能更差，表明 replay 有作用，但保持未通过。V14 的 21 个结构提案由 18 split 与 3 merge 组成，0 个采用；相对保留 centroid，held gain 为 19 负、2 平，没有正值。KV/BM25/centroid 等强基线必须保留。V15 又独立复核了原 V14 的 96 条语义请求：LoRA 三种子 35/39/58，MiniLM ridge 均 84；这是原实验重分析，没有新模型运行，且原比较并非严格全预算匹配。某些更晚 memory 分支只有 protocol 或未执行源码，不能视为收益。[R11][R20]

**下一步研发。**

1. 采用事件/情节快速写入、语义和技能慢巩固的双时间尺度。事实原文与学到的潜在表示分别保存。
2. 学习读取、关系组合和 replay 分配策略，保留 KV/BM25 作为可调用能力与预算匹配对照。
3. 先做“旧任务 → 新绑定 → 原任务回归 → 组合新任务”的时序流；测旧能力保持、新样本效率、错误关联、证据撤回和重启后的表现。
4. 为记忆更新建立独立来源与撤回传播，允许学习候选包含多来源谱系。仅保留最新 B 来源而丢失继承 A 来源，不能算闭合的巩固。
5. 根据上下文冲突、表征干扰和资源收益决定 split；增加容量、正交化、受限编辑和 replay 分开消融。先证明一次有用分化，再扩大规模。

2026 年人类海马 ripple 与新皮层组合表征研究，为重放和组合记忆提供了具体机制线索；它不直接证明某种软件 replay 设计有效。[P03]

### 4.3 预测模拟细胞 — PredictionSimulation

**已实现。** PRED-1 真正训练了单步 MLP、action-conditioned GRU、diagonal SSM、快慢双状态模型及两个消融对照，并正确区分观测、事件时间、缺失 ACK 和删失标签。它预测联合结果、时间、成本分布，主要评估的规划器固定准备 5 tick，只在四类合法动作中选择。48 个 fits 包含 3 个选型种子与 5 个独立确认训练种子，不是通用世界模型。[R12]

PRED-1 的 GRU 平均净效用提升约 0.0191314，低于预先声明的 0.02；即使单侧 p=0.03125，仍应保持 HOLD。约 91.4% 的提升来自一个训练种子，reset/no-action 对照未建立稳定独立贡献。

**最新 HCSN 是重要实资产。** 完整概率状态网络具有 8 个 cell、224 个状态标量和完整动力学的训练/伴随实现；不能仍写成“只有固定动力学”。但最新表现较好的 54-candidate 比较实际采用冻结表征与拟合读出。HCSN 的 ID MSE 为约 `2.134×10^-5`，幅值 OOD 为 `2.297×10^-4`；改变事件时间、内部半步、四分之一步后分别约为 1352.58、279.81、641.01。所有比较模型的 timing/clock gate 都未通过。HCSN 有狭窄任务优势，同时存在严重时间泛化缺陷。[R13]

最新固定内部时钟的 canonical-clock adapter 已有工程通过，raw-feature norm-budget 候选与新的确认协议也已封存；这些进展尚未提供改变内部积分时钟或新的任务效果通过证据。后续研发应接着验证这些候选，而非重新启动相同工作。

这些 head 的原始特征系数范数约 `3.6×10^4–1.46×10^5`，会放大细小特征扰动。54 个设计矩阵都为精确列满秩 25；若要求保持全部训练键的线性输出严格不变，则仅改当前线性 head 的增量只能为零。近零奇异方向不等于精确零空间；这给“任意低成本、完全无遗忘 weight edit”设定了明确边界。[R13]

**下一步研发。**

1. 先修正时钟和读出敏感性：物理时间语义、观测到达时间、内部积分步长、refractory 时长分别建模；测 `||w/scale||`、误差放大和稳定性。
2. 训练集引入多时间尺度、多延迟、噪声与相应的复杂度预算，保留真正没见过的时钟/任务族作测试。外部 packet 重分组不变性与内部积分网格变化必须分开验收。
3. 固定表征 ridge、完整隐藏动力学训练、GRU/SSM、精确规则使用相同观测、候选搜索预算与总 CPU/GPU 成本比较。
4. 把预测目标由单点 value 推进为带动作条件的结果/耗时/成本分布，处理信息性缺失时明确观测模型。
5. 只有当 counterfactual action 预测确实改善决策，才扩展多步 rollout；不能用更低训练 MSE 替代决策质量。

2026 年小脑样预测回路研究支持研究结构化反馈和跨层信用信号；它没有证明 HCSN 的金融力函数天然优于其他动力学。[P01]

### 4.4 决策协调细胞 — DecisionCoordination

**已实现。** 主线有 NDU 数值内核、Intuition 快策略、路由/阈值/预算机制。后续生成研究已让递归 NDU 和策略 loss 进入真实 backward/optimizer，并将同一 checkpoint 接到原生有限规划；这比独立 critic score 或手写路由更进一步。十一月 digital feedback 的大量更新不能直接证明实际质量，后续闭环也仍受小型合成环境与未校准 critic 的限制。[R14]

**下一步研发。**

1. 给决策器接入预测细胞的完整结果/时间/成本分布，比较风险中性、尾部敏感和时间敏感策略；保持同一外部目标。
2. 将选择哪个细胞、等待多久、何时请求验证、何时停止做成有观测后果的决策。允许“不调用”，记录所有已调用路径成本。
3. 由独立结果构造 organ-level advantage，再结合局部资格迹分配信用；用边/细胞抑制干预校验归因。
4. 分离快速局部路由和慢速 NDU 参数/拓扑更新，避免多层价值估计同时漂移。
5. 在真实工具任务中对照固定流程、普通 router、当前 NDU 和新增分布式策略，重点测无效调用、超时、过早停止和总净效用。

多巴胺的 time–magnitude RL 研究支持把回报时间和幅度的联合分布纳入候选设计。软件中的具体 NDU 参数化和训练方法仍是工程假设。[P04]

### 4.5 动作生成细胞 — ActionGeneration

**已实现。** 真 SmolLM2-135M-Instruct 冻结底座加可训练 Hepta prefix 已运行；134,515,008 个 LM 参数冻结，341,536 个参数可训练。它确实改变生成，但四条固定事实任务中 state/zero/shuffle 均为 0/4，state 与 shuffle 的输出相同。该小样本没有建立状态的语义贡献，也不足以否定整个方向。[R15]

原生小型内容模型确实执行了实际参数网络和媒体解码。更晚 v4 保持四状态 Hepta 核心、有序 UTF-8 输入、字节自回归、有限递归 NDU 和真参数更新；Python/Rust 状态误差约 `4.03×10^-16`。输出规模仍为 16×16 图像、4 帧视频、1,024 个音频采样和最多 128 个 Unicode scalar；最终 STOP 受 step=6 边界强制，不能宣称学会最优停止。[R14][R15]

ACT-1 另有真实工具执行和层级 options 工程：十个情境 × 三种组织形式，共 30 行；总计 15 个实际完整 goal、12 个 reported success、18 个 UNKNOWN，零假成功和零重复效应。它证明实际执行与回读机制，未检验学习型层级的收益。[R16]

**下一步研发。**

1. 优先训练文本、代码和工具技能生成，利用编译器、单测、环境回读获得强外部标签；多媒体扩大规模应在生成状态确有贡献后推进。
2. 将技能表示为具有前提、状态、结果、耗时和终止条件的 option；先学习参数、组合与终止，再允许发育新技能。
3. 同一底座比较无 Hepta 状态、真实状态、置乱状态、reset 状态、普通 memory retrieval；以跨回合和跨任务增益验证状态。
4. 外部大模型可以提供启动示范或教师数据，教师移除后的独立能力必须单独验收。长期自主学习路线需要可训练生成表征，不能永久只依赖外部模型前缀。
5. 保持原生执行、owner 恢复和实际效应读回资产，将验证结果用于真实信用；避免训练成只会提高自评得分的生成器。

### 4.6 验证元认知细胞 — VerificationMetacognition

**已实现。** VERIFY-1 第一阶段记录 336 个真实子进程、96 条确认轨迹；该 runner 实际运行四种确定性验证策略，均没有 accepted error，其四个神经 model arms 为 NOT_RUN。[R17]

**2026-12-07 续审更正：上述 NOT_RUN 仅指第一阶段 runner，不能概括验证器全部研发。** 另一份已完成、可独立审计的真实模型 pilot 固定在 `f25124815a9832af9b00652a4741d794a744df06`：Qwen3-0.6B 与 SmolLM2-360M-Instruct 实际执行 652 次模型前向、88,151 个输入 token，训练了三个不同数值参数的 frozen-feature logistic readout heads。它包含 84 条主要策略轨迹、24 条干预轨迹以及另行记录的训练/校准面板。测试过的源码保留于 `verify1-independent-audit.tar.gz`，不是用模型名称标注的模拟分数。[R17b]

七个主要策略各接受 4/12 个任务且零 accepted error；初始模型输入在所有案例上完全相同，只有步数和 ACK，因此初始风险不具备区分隐藏值错误的信息。实际读出训练、跨底座和跨角色比较已存在，但没有建立独立信用或策略净收益；不同策略的 token、前向和检查成本也不相同。后续工作应继承这些模型资产，改善可观察输入，并在真实程序/工具任务及完整费用核算下检验收益。后续 Agentd 签名与 SQLite 验证路径同样应纳入闭环。[R17b]

**下一步研发。**

1. 确定性检查继续负责可判定事实；训练型 verifier 预测“哪里需要检查、哪种检查能降低风险、是否应弃权”。
2. 数据同时覆盖正确、错误、证据不足、超时、回读冲突、模型与工具失配，并把 UNKNOWN 保持为独立观测状态。
3. 对错误检测、置信度校准、验证选择策略分别训练和评估；报告 risk–coverage、Brier、漏检、误拒和验证成本。
4. 对 generator 与 verifier 的相关错误做交叉模型和跨来源测试。共享 backbone 可以省成本，但不能把共享偏差当作独立确认。
5. 设置不参与训练、由外部任务结果决定的保留集。验证器可以优化检查策略，最终验收标准保持独立。

### 4.7 学习发育细胞 — LearningDevelopment

**已实现。** 真实局部训练、adapter、ridge 更新、资格迹、候选 bundle、split/merge 准入、checkpoint/rollback 等已存在。最新原生回路和缓存优化又显示有限情形下可以显著减少计算与通信成本。尚未证实的是：系统自行选择了更好的结构或学习规则，并在新任务族上提高下一轮改进效率。[R07][R11][R18]

**下一步研发。**

1. 起步学习对象是 replay 分配、学习率/更新频率、局部学习器选择和容量预算；固定其他结构便于归因。
2. 把“保持已有参数”“修改 head”“训练 adapter”“增加状态/容量”“split/merge”作为成本和风险不同的候选动作；不强求每次都发育。
3. 用新任务上的适应曲线、旧能力保持和完整成本来评价学习器；发育触发条件来自可测量干扰、失配和不确定性。
4. 比较资格迹局部学习、BPTT/反向传播、闭式线性更新和混合方法。禁止在没有匹配实验时宣布一般性替代 BP。
5. 最后将学习器或结构提案程序本身加入可演化表面，以跨代、跨任务族对照检验 RSI。

资格迹具有 e-prop 的算法依据；它并不解决任意拓扑的全局信用分配。持续学习中的可塑性损失说明需要监控有效秩、激活饱和、低利用单元和新任务学习速度；具体重置/增生/剪枝组合需要独立消融。[P05][P06]

## 五、如何选择干细胞，以及需要多少类型

### 5.1 干细胞应定义为可分化计算合同

建议采用与现有 DecisionCell 一致的统一定义：

`Cell = 计算核 + 私有状态 + 类型化端口 + 可学习参数 + 学习规则 + 资源/生命周期合同`。

一个角色可以使用多种计算核，同一个计算核可以服务多个角色。相同 backend 上的 head、state、学习律和时间尺度不同，可以形成真实分化；换一个提示名称而没有计算与学习机制差异，不足以支持“生物式分化”的强结论。

**建议保留七个功能角色、两个确定性支撑族。** 两个支撑族是资源/稳态和权限/效应执行，与现有 ResourceHomeostasis、AuthorityEffects 相符。它们不需要为了数量整齐而成为可学习神经细胞。[R04]

第一阶段可为七类各定义一至两个专门化 profile，形成七至十四个候选配置，但只实现任务实际需要的配置。该数量是控制实验复杂度的工程起点，不是“最佳细胞种类数”。器官可以拥有几十或几百个实例，而不增加角色数量。实际类型数量由可重复的分化收益决定。

生物细胞分类本身是层级化的，涉及分子、形态、连接、动力学与位置等维度；最新细胞类型特异可塑性研究也支持不同细胞可能依靠不同更新机制发挥互补作用。这些研究支持机制多样性，不证明软件最优类别数等于七。[P02][P07]

### 5.2 三个可学习后端族

| 后端族 | 继承的仓库资产 | 主要用途 | 下一阶段选择原则 |
| --- | --- | --- | --- |
| 表征与轻量适配 | 真实共享 encoder、FeatureBundle、private head、LoRA、PERC | 感知、检索、关联、快速路由与检查选择 | 未来任务净收益、信息保留、负迁移、真实驻留和在线成本 |
| 状态与动力学 | PRED 的 GRU/SSM、完整 HCSN、稀疏 population | 延迟信用、预测、局部控制、时间建模 | 对时间变化、噪声、动作干预的稳健性及总成本 |
| 生成与技能 | 真 LM prefix、v4 原生生成核、ACT options | 语言/代码/工具技能和序列策略 | 状态因果贡献、独立任务质量、技能迁移与有用终止 |

现有 stem routes 的共享语义、私有时序、确定性三路，是很好的兼容起点。更早的 cell registry 已明确定义 `FrozenRepresentationPrivateHead`、`GenerativeAdapterState`、`TrainableStateModel` 三后端族。本报告建议沿用这套分类，接通共同生命周期、模型加载与真实训练/运行路径；每种角色无需复制三套模型。[R09][R19]

Laya 在主线是初始候选，不是已测得的永久最佳基座。Granite、EG2、旧 421M 控制、现有小型生成模型与 HCSN 都应按各自任务和硬件测量；不能根据旧文档或模型名直接指定赢家。现有 GRU/SSM 三种子小探针中两者和精确规则均达 100%，没有科学 winner。[R01][R09]

### 5.3 固定特征的上限与共享参数的代价

对固定 encoder `φ`，如果 `φ(x₁)=φ(x₂)`，而所需输出不同，任何只读取 `φ` 的下游 head 都无法区分这两个输入。这是表示瓶颈，不能通过更多同类 head 或更快 ridge 求解消除。需要更丰富的 token/latent/state、可训练 adapter 或更慢的共享表示更新。

另一方面，共享底座改变会影响多个消费者。建议按三时间尺度推进：快速状态更新、中速 private head/adapter 更新、慢速共享底座巩固与结构发育。每次共享更新记录受影响细胞、旧能力保持和特征语义版本；避免仅因 shape 相同便复用旧 head。

## 六、架构改造：保留基础，改进计算和学习主链路

### 6.1 保留的部分

保留四十模块所有权、单一 durable writer、Agentd 生命周期、Supervisor/Fleet、现有 Codex 执行主干、推理 worker、TaskFlow durable machinery、artifact/ledger 与版本化恢复。UI、浏览器、秘密服务与通道不需要因为“仿生”而全部改造成神经计算模块。[R01][R02]

### 6.2 六项集中改造

**一，细胞合同与真实 backend 统一。** 输入输出要包含语义 basis、模型/预处理/量化版本、事件时间、形状、缺失信息和不确定性；参数 bundle 包含共享与私有参数关系、学习律及状态恢复语义。统一的是合同，不强制所有计算核使用相同数值格式或优化器。

**二，回路执行与物理部署解耦。** 保留现有 Circuit V2 的持久执行、ready activation 和有界反馈，补充并行 fan-out/join、微批处理、背压及并发取消/恢复语义。可以先在 OrganCall 内验证并行数值执行。细胞是逻辑实例；共享 worker 执行多个实例。效应相关选择持久化，纯局部可重建 activation 用局部 checkpoint，减少每个信号的全局开销。V1 旧历史保持原解释。

**三，统一真实观测到学习的通路。** 完整路径应是：真实观测 → 版本化特征 → 实际细胞选择 → 环境效应/结果 → 来源绑定轨迹 → 训练候选 → 独立评估 → 持久采用 → 下一任务真实使用。最近集成分支中的 CLI 成功、恢复与 lease 是这条路径的部分证据，需逐项接入正常 daemon。[R07]

**四，信用与执行分开。** 输出事实由环境、编译器、测试或独立观测提供；局部学习器消费带时间和来源的信用信号。可以采用 `Δθ_i ∝ eligibility_i × learning_signal_i` 作为候选机制，但应验证 learning_signal 的因果质量。所有细胞同时优化各自自评分容易破坏整体目标。

**五，支持持续可塑性和结构变更。** 参数、私有状态、优化器、随机数、replay 视图和拓扑兼容信息形成完整恢复单位。split/merge 必须带迁移成本、保留任务与未见任务评估；结构变更在下一快照采用，运行期间可以在已准入回路内动态选择路径。

**六，计算成本按全流程核算。** 编码、训练、搜索、未采用候选、评估、codec、传输、恢复与发布全部计入。优先做共享编码、相容批次和固定观测缓存，再判断是否需要新的学习算法或专用硬件。

长期独立 AI system 可以把高层会话/模型宿主抽象成 backend-neutral port；当前 Codex 主干仍可承接工具和会话。局部时序核与生成核进入已有推理 worker，不需要立即引入竞争性调度和事实存储。HIA 类 typed IR 可支持形状、效果、资源及编译校验；它不自动解决学习信用或语义正确性。

### 6.3 最新稀疏回路结果说明什么

原生 sparse-memory 实验有 **6,144 个独立 fresh episodes**，不是 73,728 个独立样本；后者是同一批 episode 的视图行。24/24 normal/drop groups 通过，delay-3 仅 6/12 通过。平均 application bytes 由 9,280 降至约 1,597.25，降幅约 82.79%。这是进程内实际 pack/HMAC/decode，不是实际 WAN 网络实验。七个 source 是两个目标信号与五个干扰信号的候选，实际执行两个 source 加一个 receiver，使用 Identity encoder、四维输入和固定 ridge；它不是七类细胞联合实验。delay-3 的失败集中在 late law，dense EveryTick 对照同样失败，提示信息到达时间与截止时间的可观测性限制，不能简单归因于稀疏发送。[R18]

缓存研究在固定独立源条件下复用数值 observation，八次 ABBA/BAAB 运行原始 wait4 数据对应约 4.10× 和 4.05× child CPU 加速；候选模型、选择结果和逻辑传输计数保持一致；实际搜索传输工作与 CPU 成本下降。它优化的是搜索期重复计算，不能外推为推理网络提速或 BP 替代。两个归档的完整性与保存数据计算已由本次审计独立复核，原始重算摘要随报告提供为 JSON。[R18]

此前 solver 只占极小时间，codec 约占数百秒成本中的主要部分。这直接支持先优化数据和执行路径的优先级。延迟条件下的失败也说明通信压缩率需要与语义保持、丢包、过时观测及拥塞共同评估。

### 6.4 建议接通的完整计算与学习路径

```mermaid
flowchart TD
    O["真实观测与外部任务"] --> R["细胞回路：状态与行为"]
    M["共享表征与私有记忆"] <--> R
    R --> E["外部结果与完整成本"]
    E --> C["学习信用与经验"]
    C --> L["局部更新与结构候选"]
    L --> V["独立任务、保持与迁移评估"]
    V -->|通过| B["新模型与回路快照"]
    V -->|未通过| A["保留当前版本与失败证据"]
    B --> R
    G["目标与资源约束"] --> R
    G --> V
```

这里的箭头是实际数据和行为的因果连接。每一步都应能对应到同一候选版本的真实消费者与结果，才构成系统闭环。

## 七、RSI：如何从愿景变成可检验研究

### 7.1 当前领域的比较起点

ADAS 已研究自动生成和搜索 agent 程序；DGM 已研究通过改写自身代码并积累候选改善任务表现。因此“系统能改代码、能产生新工作流”已经不是足以证明 Hepta 领先的比较终点。[P08][P09]

Hepta 有价值的研究问题是：细胞状态、表示、学习律与结构的共同适应，能否在同预算下带来更好的长期任务质量、保持、新任务样本效率与改进效率。

### 7.2 两层验收

普通持续学习验证 `S_(k+1)` 是否优于 `S_k`；RSI 还需要验证改进算子 `U_(k+1)` 是否优于 `U_k`。

可采用：

`S_(k+1) = U_k(S_k, D_development, B)`。

将演化后的 `U_k` 与初始 `U_0` 分别作用于**相同初始系统**、未参与演化的新任务族和相同预算，比较获得的改进。这样能区分“当前系统积累了更多知识”与“系统本身更善于改进”。

至少保留以下对照：同底座普通 agent、冻结 Hepta、同质 Cell、七类异质 Cell、加入结构发育的 Cell system、加入学习算子演化的系统；另外保留 ADAS/DGM 风格代码搜索对照。对照需要相同可用信息、模型资源、训练/搜索预算，而不只是相同推理 token 数。

### 7.3 评估与归因

- 任务：跨会话记忆、延迟与缺失观测、软件修复/工具技能、需要关系组合的变化任务。
- 代际：每代固定盲评任务和预算，保留失败候选；最终测试任务族不参与选择。
- 消融：移除一种角色后重新分配等量预算；比较不同学习律与统一学习律；分别去掉 replay、私有状态、局部信用、结构变化。
- 指标：终端成功与净效用、旧技能保持、前向/后向迁移、新任务学习曲线、校准与拒绝、p95/p99 延迟、驻留与峰值内存、全部 CPU/GPU/通信成本。
- 统计：独立任务族和训练种子为主要重复单位；重复视图和同一模型更多 rollout 不能充当独立训练重复。报告配对区间、分任务分布和稳健汇总，不只报告最佳 seed。[P10]

多代正收益将构成很强证据；有限实验仍不能推出无限递归加速或所有环境中的普遍优势。

## 八、建议的研发顺序与交付物

采用阶段验收比在未知人力和算力条件下承诺固定周数更可靠。

| 阶段 | 主要工作 | 应交付的可评审结果 | 推进条件 |
| --- | --- | --- | --- |
| A：整合现有资产 | 固定共享合同与source identities；修复实际消费者、状态/模型/特征兼容；集中 CI 故障 | 七类源码—backend—训练—运行—证据映射；一个正常 daemon 的真实任务轨迹 | 同一候选能恢复、执行、学习、采用并在下一任务真实使用 |
| B：单个完整器官 | 七类角色协作完成持续软件/工具任务；固定外部结果标准 | 强基线与同预算七角色试验；准确全成本账本 | 任务净收益、保持和校准均达预定条件 |
| C：机制研究 | PERC 信息与校准、Memory 保持、PRED 时间稳定、Act 状态与终止、Verify 独立错误检测 | 每类一个明确机制假说与消融；负面结果完整保留 | 效果可重复且能定位机制贡献 |
| D：结构发育 | 稀疏连接、split/merge、容量分配、局部信用、慢巩固 | 第一个优于固定结构的真实采用候选及其下一任务收益 | 计入训练、迁移、评估后仍有正收益 |
| E：递归改进 | 演化学习器、更新策略或结构提案程序 | 后代改进算子在新任务族、相同初始状态/预算上的优势 | 跨代增益可迁移，独立评价标准保持稳定 |

建议优先级：**真实学习闭环与结果信用 → 记忆保持/时钟稳定/验证器 → 真实分化与结构采用 → 学习算子递归改进。** 新增 backend 和新增细胞种类应服务于这些实验中已经暴露的瓶颈。

## 九、四十模块处理索引

下表覆盖所有注册模块。详细文件计数、映射来源提交、入口与测试路径检查列在随附模块 CSV；另附全部 11,575 个文件的路径、blob SHA、大小和注册模块映射，作为本次清点索引。注册表中 `production_implementation` 只有少数为真；这些声明不能被机械换算成“项目仅完成百分之几”。同样，未声明 `sourceMaturity` 不等于没有实现。

| 模块 | 当前主要源码根 | 下一阶段处置建议 |
| --- | --- | --- |
| platform.types | `codex-rs/hepta-types` | 增加细胞类型、状态语义、时钟和学习律的版本化合同 |
| platform.wire | `codex-rs/hepta-wire` | 统一稀疏消息与批处理；记录实际编码、传输、解码成本 |
| kernel.authority | `codex-rs/hepta-contracts` | 保留效应与发布边界；补真实训练来源和派生谱系 |
| kernel.operations | `codex-rs/hepta-operations` | 保留单写者和恢复；以批次承载学习事务 |
| kernel.evidence | `codex-rs/hepta-evidence` | 将实验资格、效果证据与运行结果分开索引 |
| runtime.supervisor | `codex-rs/hepta-supervisor` | 保留进程监督；细胞实例与进程生命周期解耦 |
| runtime.fleet | `codex-rs/hepta-fleet` | 增加共享后端资源核算和同预算调度 |
| runtime.agentd | `codex-rs/hepta-agentd` | 接通实际轨迹、学习候选、采用与下一任务使用 |
| runtime.codex | `codex-rs/codex-app-server`, `codex-rs/hepta-codex-adapter` | 保留现有执行主干；抽象长期模型与会话宿主接口 |
| auth.authbus | `codex-rs/hepta-authbus`, `codex-rs/hepta-authbus-p1-3-qualification` | 保留配额与身份所有权；支持批次预算 |
| secrets.heptabao | `external/HeptaBao`, `codex-rs/hepta-bao-adapter` | 保留确定性秘密边界；无需细胞化 |
| inference.control | `codex-rs/hepta-infer-core`, `codex-rs/hepta-inferd` | 共享编码器与生成后端的批次路由和容量管理 |
| inference.worker | `codex-rs/hepta-infer-worker-host` | 本地批量执行异构细胞核与私有状态 |
| objective.compiler | `codex-rs/hepta-objective` | 向细胞回路提供可检验目标和固定结果标准 |
| utility.ndu | `codex-rs/hepta-ndu` | 独立结果信用、时间与风险价值；保持多尺度稳定 |
| neuron.runtime | `codex-rs/hepta-neuron` | 统一计算核、状态、学习律与可训练表示的适配 |
| intuition.policy | `codex-rs/hepta-intuition` | 比较显式规划与可学习路由、停止和回退 |
| prompt.registry | `codex-rs/hepta-prompt-registry` | 保留提示版本；提示作为一种可优化表面 |
| prompt.optimizer | `codex-rs/hepta-prompt-optimizer` | 与参数和结构更新共同计入总学习预算 |
| context.compiler | `codex-rs/hepta-context-compiler` | 维护特征语义、证据时间与多模态缺失标记 |
| intelligence.control | `codex-rs/hepta-intelligence` | 连接七类功能角色；避免新建竞争性事实所有者 |
| cognitive.types | `codex-rs/hepta-cognitive-types` | 统一事件、情节和巩固候选的身份 |
| cognitive.store | `codex-rs/hepta-cognitive-store` | 保留持久真值；区分不可变事实与可学习表征 |
| cognitive.read | `codex-rs/hepta-cognitive-read` | 提供有界、版本化的学习读取视图 |
| memory.retrieval | `codex-rs/hepta-memory-retrieval` | 保留KV/BM25强对照；验证跨会话适应增益 |
| memory.federation | `codex-rs/hepta-memory-federation` | 带来源与撤回传播的多所有者巩固 |
| knowledge.graph | `codex-rs/hepta-kg` | 支持关系组合检验及语义冲突记录 |
| compact.engine | `codex-rs/hepta-compact-engine` | 测量压缩后的任务保持和信息损失 |
| learning.ledger | `codex-rs/hepta-learning-ledger` | 记录真实轨迹、学习来源、独立结果和完整成本 |
| learning.operator | `codex-rs/hepta-bellman-operator` | 支持局部学习律、BP与闭式更新的公平比较 |
| learning.eval | `codex-rs/hepta-intelligence-eval` | 跨代冻结评价、保持与任务族迁移评估 |
| learning.artifacts | `codex-rs/hepta-learning-artifacts` | 复用发布恢复；补持久化参数bundle与真实采用消费者 |
| learning.plasticity | `codex-rs/hepta-plasticity` | 从候选提案接到实际训练、选择、安装和再次使用 |
| automation.taskflow | `codex-rs/hepta-automation` | 接入Circuit V2；扩展并行执行、join和背压，保留有界反馈 |
| channel.matrix | `codex-rs/hepta-matrix-sdk`, `codex-rs/hepta-matrixd` | 保留通信通道；不把外部消息当独立正确性结果 |
| browser.servo | `apps/hepta-browser`, `third_party/servo-patches` | 保留工具宿主；提供环境回读与效应观测 |
| ui.control | `apps/hepta-control-ui` | 显示目标、当前代、候选效果和失败原因 |
| ui.native | `apps/hepta-native` | 提供持续任务控制及真实完成状态 |
| control.runtime | `codex-rs/hepta-control-plane` | 资源与稳态控制；避免同步中央热点 |
| control.engineering | `tools/hepta-engineering-control` | 把代码自改纳入独立评估和全成本RSI比较 |

## 十、主要仓库证据

- [R01] [主线 DEVELOPMENT：愿景、DecisionCell、Circuit、NDU 和时间尺度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/docs/DEVELOPMENT.md)
- [R02] [主线四十模块注册表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/docs/modules/MODULES.json)
- [R03] [blocking CI](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/47012369188)、[postmerge CI](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/47012368659)、所查日志中的 nextest job `143949078392`。日志和工作流的结果只属于各自固定 run。
- [R04] [七角色与两种确定性支撑合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f83e9323d9f402efa9590b73b4ab402b9fb5af77/codex-rs/hepta-neuron/src/cell_roles.rs)
- [R05] [主线共享 encoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src/shared_encoder.rs)、[neuron 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src)
- [R06] [主线 Circuit V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-automation/src/circuit_v2.rs)、[Agentd](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src)、[learning artifacts](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-learning-artifacts/src)
- [R07] [observed cell learning 集成快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e2ca84135f0dba6307087ff7649470ea08c71e7d)、[12月7日来源与阻塞项审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e22832c0e0dae1d6a97022d18d0047d42b6dd55a/qualification/decentralized_learning_20261206/AUDIT_AND_ARCHITECTURE_20261207.zh-CN.md)
- [R08] [真实 shared encoder 资产](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4b3081c25af86f707a5c0d50c688c959a04af446/qa/stem-bakeoff)、[历史资产清点与修正](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e01c860f9b43a88555dfe9120a86f7f451e760fd/qualification/cell-unification-20261106/MATURITY.zh-CN.md)
- [R09] [实际 stem routes 与模型共享测量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cf1c3a02ffe27f096f74821460df827eb25c8e03/qualification/stem-cell-routes-20261108/README.md)
- [R10] [PERC 真实编码器与训练结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a5f94a931676468b89f798faac916e24a5901d9/qualification/perc-semantic-owner-20261110/README.md)、[trained native owner replay](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a5f94a931676468b89f798faac916e24a5901d9/qualification/perc-trained-native-20261112/README.md)
- [R11] [Memory V13 原始资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/aeedeee98a5f7472f11b88ef7b869fc5a6d3d8e1/qualification/memory-cell-v13/QUALIFICATION.json)、[V14 真 LoRA](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae63a79ee3aafb1c9e1e042cac2c04921a7a897d/qualification/memory-cell-v14/language_models.py)、[21项结构提案原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae63a79ee3aafb1c9e1e042cac2c04921a7a897d/qualification/memory-cell-v14/evidence/structural-admission/REPORT-v4.json)
- [R12] [PRED-1 机制、注册协议和实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cf1c3a02ffe27f096f74821460df827eb25c8e03/qualification/pred1/README.md)、[结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cf1c3a02ffe27f096f74821460df827eb25c8e03/qualification/pred1/evidence/RESULTS.zh-CN.md)
- [R13] [HCSN 最新完整任务复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7670d999169f3fc4e63feef9d5a5d872496e5053/qualification/hcsn_rollover_audit_20261206/POSTFIT_REVIEW.md)、[完整源码研究审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7670d999169f3fc4e63feef9d5a5d872496e5053/qualification/hcsn_rollover_audit_20261206/REPOSITORY_AUDIT.md)、[精确 rank 与编辑可行性](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7670d999169f3fc4e63feef9d5a5d872496e5053/qualification/hcsn_rollover_audit_20261206/weight_edit/MATRIX_GATE_FINDINGS.md)
- [R14] [NDU持续状态与真实生成v4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6c18cec8c56260d633de5a6adf321de2a4e3d4/qualification/ndu-generation-v4-20261108/README.zh.md)
- [R15] [真实 SmolLM2 原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18dac3ccd30317893ad922792c12400390522f00/experiments/multimodal_output_portfolio/joint_hepta_20261029/v3/evidence/open_text_frozen_20261030/report.json)、[原生内容生成结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18dac3ccd30317893ad922792c12400390522f00/experiments/multimodal_output_portfolio/joint_hepta_20261029/v3/native_generation/evidence/frozen_trained_20261031/RESULTS.json)
- [R16] [ACT-1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cf1c3a02ffe27f096f74821460df827eb25c8e03/qualification/act1-action-cell-20261108/README.md)
- [R17] [VERIFY-1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cf1c3a02ffe27f096f74821460df827eb25c8e03/qualification/verify1-20261108/README.md)、[原生验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cf1c3a02ffe27f096f74821460df827eb25c8e03/qualification/verify1-native-20261108/README.md)
- [R17b] [真实模型 pilot 后续审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f25124815a9832af9b00652a4741d794a744df06/qualification/cell-research-stages-20261108/followthrough-20261108/README.zh-CN.md)、[完整模型源码与原始证据归档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f25124815a9832af9b00652a4741d794a744df06/qualification/cell-research-stages-20261108/followthrough-20261108/verify1-independent-audit.tar.gz)；本次精确恢复源码的 archive SHA256 为 `ac8863c2893869db846801d825e89863cf168e87782571dd009733b921643de0`。
- [R18] [原生 sparse memory 源码/证据快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7877566a6a013fde8a34f8086aa2eabd2a042e64)、[cache成本实测快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d15fcc8df8e74ce363ef34378a3eef0b84d0b3c5)、[综合结果与适用边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e22832c0e0dae1d6a97022d18d0047d42b6dd55a/qualification/decentralized_learning_20261206/AUDIT_AND_ARCHITECTURE_20261207.zh-CN.md)

- [R19] [已有三后端族注册合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e01c860f9b43a88555dfe9120a86f7f451e760fd/codex-rs/hepta-neuron/src/cell_registry.rs)
- [R20] [V15 对原 V14 的独立结果复核及其边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f18d8299c8d445d68576e1c81368ecb981817e30/qualification/memory-cell-v15/README.md)

## 十一、研究依据与可转化范围

以下是本次实际检索的正式论文与官方会议来源。论文中的生物机制、特定模型实验与本报告的软件设计建议分开理解。

| 编号 | 研究 | 对本项目的可用启发与限制 |
| --- | --- | --- |
| P01 | Perks 等，Nature，2026-09-02，[Connectome analysis of a cerebellum-like circuit for sensory prediction](https://www.nature.com/articles/s41586-026-10690-6) | 结构化抑制/去抑制反馈与预测学习；不直接支持特定 HCSN 方程 |
| P02 | Nature Communications，2026-07-06，[Complementary roles of cell-type-specific plasticity in shaping neocortical dynamics for learning action timing](https://www.nature.com/articles/s41467-026-74869-1) | 类型特异可塑性和时间学习；支持比较不同学习规则 |
| P03 | He 等，Nature Neuroscience，2026-05-06，[Human hippocampal ripples coordinate planning sequences and compositional representations in neocortex](https://www.nature.com/articles/s41593-026-02291-3) | 重放与组合推断；不是软件记忆性能保证 |
| P04 | Sousa 等，Nature，2025，[A multidimensional distributional map of future reward in dopamine neurons](https://www.nature.com/articles/s41586-025-09089-6) | 联合建模回报时间与幅度，而非单一均值 |
| P05 | Bellec 等，Nature Communications，2020，[A solution to the learning dilemma for recurrent networks of spiking neurons](https://www.nature.com/articles/s41467-020-17236-y) | e-prop 资格迹与学习信号；学习信号近似仍是核心限制 |
| P06 | Dohare 等，Nature，2024，[Loss of plasticity in deep continual learning](https://www.nature.com/articles/s41586-024-07711-7) | 持续可塑性监测与低利用单元更新；不保证任意增生剪枝有益 |
| P07 | Yao 等，Nature，2023，[A high-resolution transcriptomic and spatial atlas of cell types in the whole mouse brain](https://www.nature.com/articles/s41586-023-06812-z) | 分层细胞分类；没有软件必须七种的结论 |
| P08 | Hu、Lu、Clune，ICLR 2025，[Automated Design of Agentic Systems](https://proceedings.iclr.cc/paper_files/paper/2025/hash/36b7acf6f6010652b3f2a433774a66fe-Abstract-Conference.html) | agent程序自动设计是现有比较基线 |
| P09 | Zhang 等，ICLR 2026，[Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents](https://openreview.net/pdf/98932dd098fa5b83419746439f3e35a4e3cf54a3.pdf) | 代码自改与候选积累；不等于基础模型持续学习或一般RSI |
| P10 | Agarwal 等，NeurIPS 2021，[Deep Reinforcement Learning at the Edge of the Statistical Precipice](https://proceedings.neurips.cc/paper_files/paper/2021/hash/f514cec81cb148559cf475e7426eed5e-Abstract.html) | 小样本多任务评估、置信区间、稳健汇总 |
| P11 | Nature，2026-06-08，[Distributed control circuits across a brain-and-cord connectome](https://www.nature.com/articles/s41586-026-10735-w) | 局部反馈与跨区域协调；支持分布式快环与较慢全局调节的候选架构 |
| P12 | Chavlis、Poirazi，Nature Communications，2025，[Dendrites endow artificial neural networks with accurate, robust and parameter-efficient learning](https://www.nature.com/articles/s41467-025-56297-9) | 结构化稀疏与局部输入组合；论文仍使用反向传播 |
| P13 | Cooper 等，Nature，2026-04-22，[Astrocytes connect specific brain regions through plastic networks](https://www.nature.com/articles/s41586-026-10426-6) | 区域选择性可塑网络；映射成资源稳态控制属于工程推断 |

## 十二、审计结论

现有框架能够承载这一方向，现有细胞研究也具有可继承的真实实现。当前最缺的是跨模块持续学习和独立结果信用，以及保持、时间泛化、任务质量与分化净收益。优先把这些问题在一个完整器官上做成可重复的正结果，随后扩大异构细胞、动态结构和改进算子的演化范围，才能判断 Hepta 是否拥有超出现有 agent 系统的持续进化能力。


## 十三、持续研发更新：实际闭合、实际失败与仍开放的环节

### 13.1 本检查点的总判断

**工程链已经推进到真实来源准入、真实 count-state 更新、真实 Artifact 持久发布；“冷恢复后经正常入口采用，并改善下一任务”仍未完成。** 同时，完整状态、跨进程恢复、事件身份、曝光计数和并发动作方面已有可独立检查的实现；在新任务收益上，已有多轮真实负结果。下面将工程实现、数值一致性、任务收益、科学确认和实际采用分别报告。

截至本检查点，主线最新一次实际回读仍是 `494689d10dde0883f9140b9ed6c42f1c97833fac`。已确认发布的整合恢复点包括 `work/cell-native-memory-ca1a-20261208-v3` → `ace75d35e92f6c174e4f0a9d903f8851cc3fac97`；它早于本节若干最新修复。后续代码分别在研究 worktree、原始运行主机及部分独立研究分支持久保存；尚未确认的 push 继续记为 UNKNOWN，不能用本地提交代替远端发布事实。[U01]

没有创建“每小时两项续研”任务。实际工作包括三个并行方向和整合审查：原生正常入口及可信来源；完整动力学状态、时钟与学习机制；工具状态、独立结果与可恢复学习。连续执行时间按实际活动区间计算，中断时间不计工作，不声称已经完成连续二十小时。

### 13.2 来源到真实学习：已走通到哪里

| 真实阶段 | 已观察事实 | 当前不能据此推导的结论 |
| --- | --- | --- |
| 旧原件恢复 | 固定 127 个 Python 源文件、解释器及 runtime identity，恢复旧五套工具/软件实验与一次撤回的完整原件 | 旧外部执行没有因为今天的签名变成“当时由原生 owner 执行” |
| 新来源准入 | 五个原观察加一个撤回，经过今天实际 Observer、Memory 写入、真实 CURRENT 和独立 Evaluator | 来源仍标明 external-unanchored；未伪造 Native Dataset V3 或独立科学样本 |
| Dataset | 使用当前获准的完整 Memory 正文与来源关系，固定原 payload、独立角色签名与作用域 | Hash、调用者 JSON、旧 checkpoint 均不单独产生读权限或更新权限 |
| 初次更新 | 实际 ModelUpdate lease、持久 ADMITTED、一个真实 Python worker，完整 252 KB 左右输入，实际 terminal exit 0 | 计数状态更新不是新的程序解决次数，也不是基座模型权重训练 |
| Artifact | 实际 sole writer 完成原始 publication transaction 0–4、signed head、registry snapshot 和完整 payload | 发布候选仍为 NO_ADOPTION；发布与正式采用是两个事件 |
| 冷恢复预览 | 实际读取已发布候选时暴露 Replay 时限问题；尚无第二 worker 的新 intent | 不能宣布冷恢复成功、下一任务采用或完整 A 阶段通过 |

初次 checkpoint 的 SHA256 为 `88a14688a69ff8b32bb7f59c6553c39cb7e9987e581c91375ab35518953df00a`，29,691 bytes；它保存六条原始 journal entry、五个被记录操作和一个撤回。四组派生计数按 `[count, errors, exposure, unknown, conflicted, withdrawn]` 排序为 `[1,0,1,0,0,0]` 两组、`[1,0,2,0,0,1]` 一组、`[1,1,1,0,0,0]` 一组。`qualified_risk=null`，没有从这些少量相关开发例子构造校准或统计资格。[U02]

先前的 60 秒集成测试总时限在第一次 worker 成功之后截断了完整流程。原始记录显示该 worker 输入完整、耗时 15.3865 秒、exit 0。只对这一多阶段测试配置独立 180 秒总时限、禁用自动重试后，新运行在 131.349 秒以真实 `shared Replay consumer deadline` 失败；第一次 worker 耗时 15.2852 秒，实际发布已经完成，恢复预览未通过。**worker 25 秒、Replay 30 秒、ModelUpdate 60 秒和实际来源期限均未放大。** 下一步修复的是重复 CURRENT 读取与重复权限组合的成本，而不是改时钟或降低条件。[U02]

实现中仍有正常产品接缝：现有 `main → run(config) → ObjectiveStart → RunStart → InvocationProvider → owner chain` 与研究闭环尚未完全接通；真实 Observer/Evaluator 的非测试 signer custody、独立研究 namespace 的 root enrollment、protected clock、ledger witness 和 reopen 正在实现。新签名实现不使用测试夹具密钥，不把 descriptor 当角色授权。七个 composition owner 也仍不能按名称冒充七类功能 Cell。[U03]

### 13.3 运行正确性与测试结果的边界

此前一个完整包级运行是 402 项中 400 项通过、两项 Artifact 集成夹具超时；后来这两项针对性复测通过。随后另一个源码阶段也是 400/402，通过复用已有的集成测试预算，两个 population 负例针对性复测通过。它们不是“同一源码快照下全包 402/402 通过”的一次结果。

完整来源检查的优化只消除了**同一真实锁定 scope 内不变字节、收据和签名的重复工作**。每次使用仍检查真实 Memory 当前性、保护时钟、trust distribution/generation、opaque evidence 的当前资格和独立角色。实际六来源准入从越过旧 10 秒门槛推进到 5.0491 秒；一次 live scope 的全来源验证 3.2742 秒，四次当前性复验共 2.9137 秒。callback 2.9556 秒已经包含这些复验，不能再相加计费。[U04]

三个真实失败边界另外检查了：空 worker 被 Drop 回收；已部分传输输入后来源检查拒绝；完整畸形输入交给真实 Python 后失败退出。原 request、stdout、stderr、terminal、PID、输入字节和 kill/wait 回执保留，不因失败自动重发。失败终末和来源 postcheck 各自保留，不能将后来拒绝改写成“之前没有工作发生”。

这一阶段完整归档为 3,236,631 bytes，SHA256 `bbf15bc5bc6843fe8571c560069f44928ee814b0ed295db57f6001a73e8e8999`；613 份原件、15,309,867 原始 bytes 已在运行端及回收端逐个 size/SHA 校验，包括失败运行、成功运行、原始 Memory/ledger、运行源码和格式化前后源快照。生成原件数量不是新增独立实验样本数。[U04]

### 13.4 工具状态：一个真实错误和正在闭合的并发机制

旧 SQLite 工具已经实际完成 `read / probe / stage / commit / discard`，跨三个新 OS 进程恢复，保留请求幂等、原回执、冲突隔离和未知结果。其 20 次调用、17 个请求身份、20 次曝光、四次状态效应都有原件；其中一次请求冲突被隔离。它证明了持久状态和恢复机制，映射已公开，不是隐藏工具发现测试。[U05]

本轮进一步发现旧动作 CAS 不完整：它只比较已提交值的 durable version，没有给暂存状态独立版本。真实六调用反例为：A 暂存并读到目标值 26；B 在相同 durable version 下把暂存值替换为 14；A 使用旧 version 提交，实际返回 ACCEPTED，终末 read 为 14/v1，目标 26 失败。最终回读能发现错误，但不能撤销已经错误提交的事实。[U06]

独立 v2 采用持久、单调 `stage_revision`，stage、commit、discard 同时比较 durable version 和 stage revision。成功的同值 stage、空暂存 discard、commit 都推进 stage revision，防止值改走又改回的 ABA。失败 CAS 不改变对象，但拒绝曝光仍持久化；SQLite i64 耗尽时拒绝，不回绕。每次调用重新检查真实世界/配置绑定，旧 v1 入口不能操作 v2 的独立表。

目前 v2 九项单测一次通过，包含 33 次 API 尝试、27 份完整结果、六次 schema/错误 DB 前置拒绝、一个历史查询及两个明确边界夹具写入；它们是工程开发操作。冻结的八 fresh-worker/23-call 真实交错序列正在推进，尚未在本检查点宣布完成。采用条件必须包括真实双写入者交错、ABA、合法提交只发生一次、精确重放返回原回执、冷恢复，以及“提交实际发生但响应丢失”的 UNKNOWN 对账。[U06]

### 13.5 公开观测和可恢复学习

学习者接口已经缩减到完整且规范化的公开工具曝光正文。world、context、episode、source 使用独立随机身份；原世界配置、原 SQLite、原 PLAN、私有映射和它们的哈希不进入 learner 正文。私有 owner audit 保留原件到公开身份的对应。改变私有 hash 不改变公开投影，表明接口没有将承诺值暗中当作功能线索。[U07]

条件记忆枚举声明的八类确定性函数的双射集合。它表示“在给定 profile 与观察下仍兼容的假说”，不是概率后验。来源身份冲突、请求语义冲突、矛盾原结果和重放均独立处理；一个 prior artifact 里的正文必须再次作为当前获准的完整来源给入，旧 artifact 不能带来新读权限。

实际三个冷进程使用固定六文件源码闭包：先读两条正文，兼容双射从空先验缩到 720；继续读完整二十条后缩到 24；再冷恢复，第二与第三 artifact 逐字节相同，SHA256 `0b5dd19a5f2d3ab27fc83444064da3ec9517d0ee0e0ec15143cb9023b31a2e46`。所有二十条曝光和原冲突保留。九个预声明边界检查通过，26 份原件、242,734 原始 bytes 已独立逐件校验。[U08]

这次实际重算成本为 96 次数学函数求值、4,056 个枚举节点；完整三个 child CPU 为 0.483007 秒，父 CPU 0.127466 秒，总 CPU 0.610473 秒、wall 0.629285 秒。42 个当前正文读入条目和 22 个 prior 副本是重复读取成本，不增加独立样本。没有新增工具调用、神经 forward 或科学 N；也没有宣称六文件副本构成完整 OS 沙箱。

## 十四、保持、时钟与 HCSN：推进到可证伪机制，而不是只报训练成功

### 14.1 完整状态与真实时间已经具备更强证据

动力学 capsule 已保存 fast state、匹配轨道、eligibility、slow state、refractory age queue、population 参数、readout 和输入历史身份。后续输入只能追加，在已有时间前缀上保持逐字节一致。真实 Rust → Python → 新冷进程恢复和后续步进已验证，不再用只保存 prediction head 冒充恢复整个状态。[U09]

输入历史延续试验的 13 个实际进程覆盖八个旧配置，保留原 40 帧并追加三帧；624 个数组经两个时间点逐字节一致，72 个 state steps、216 次 kernel 调用、0 次 fit；七个拒绝边界没有调用数值 kernel。这里的数组数量也不是独立任务数量。

### 14.2 局部可塑性有真实更新，但没有通过任务净收益

受 Oja 子空间跟踪和 normalized LMS 启发，已实际执行 24 个预声明在线候选。两条新事件流各 64 个标注时刻，再使用 64 个未来时刻；3,072 个 state steps、9,216 次 kernel、四次 TRAIN SVD；共 12,288 次候选更新和同数 QR，1,454 次接受、10,834 次因旧 TRAIN 保护而拒绝。[U10]

24 个候选都发生非零权重变化，未来预测也确实改变；**联合门为 0/24**。时间离散门和旧 TRAIN 门全通过，但 14/24 仍在旧 validation 上遗忘。可见“保护训练集”没有变成一般保持保证；减少当前误差也没有变成未来任务收益。普通递归对照仍强，HCSN utility 维持 HOLD。

数学上，固定环境坐标的解码权重不因仅仅换基而改变预测；实际标签更新才可能改变函数。单点 normalized LMS 的误差收缩条件也不能推出对旧数据或未来数据的收缩。旧特征矩阵在本试验中数值满 rank=26，严格零干扰 null-space 更新没有非零自由方向。这些推导限制的是具体机制与数据，不是“不可能持续学习”的一般定理。

### 14.3 完整内部状态有可读信息，任意低维投影仍失败

TRAIN 目标相关投影发现，H 的完整 aligned state 在已观察轨迹上比原 26 维读出保留更多可线性读出的目标信息。例如联合 N×D=512×226、rank=164–165，线性归一误差约 1.2–2.0×10⁻¹⁰，非线性约 2.7–6.7×10⁻⁸；原读出残差明显更大。高维 TRAIN 投影本身使用目标，并且 512 行包含相关时序和两种 dt 的重复物理视图，不能当作 512 个独立样本或泛化证明。[U11]

随后没有用这个 oracle 挑 future 表现，而是预冻结共享 28×3 随机正交观测、同维 26 维 head、相同 RMS/ridge/paired-mesh 规则，对 H 和 ordinary 公平应用。实际冷 future 的 **H 四组全失败**：相对重拟合的旧观测，线性误差增加 6.96–30.33 倍、非线性 3.81–10.07 倍；时间离散误差仍过门。普通对照一组通过，不能记为 H 成功。

这一阶段包括 56 次 TRAIN SVD/目标投影、八次 span 嵌套检查、16 个预测头、两段各 1,536 steps/4,608 kernels。完整归档 56,451,437 bytes，SHA256 `c3a20a2c9bb026b929e8dee7e51701add9a77c93f6dd8cd7955bddc600470a89`，265 个原件加索引均在原运行端逐件验证；完整小源码、JSON、索引已回收，大数组原件本地尚未完整下载，不作相反声明。[U11]

下一轮已预冻结只用 TRAIN state 能量的三维 PCA 观测，H/ordinary 采用同样无监督学习规则和 head 预算。初步 SVD 保存 672 个实际基系数；H 三维保留约 98.06–98.61% state energy，ordinary 约 99.927–99.947%。这些数字只说明状态重建，不预告任务成功。新 future 使用固定的新输入延续 seed，在 basis/head 封存后才生成；旧已揭晓 future 不再用于调 rank、seed 或阈值。

## 十五、对“干细胞、七类分化、框架重构、RSI”的更新答案

### 15.1 基本干细胞应是可运行的合同和计算家族

优先保留三个可学习计算家族：共享表征编码、持续状态动力学、生成/程序策略；确定性存储、算术、事务和核验作为可信支撑。一个 stem 实例至少要携带：输入/输出语义、可变参数、完整私有状态、物理时间语义、来源与撤回关系、学习规则、资源预算、版本兼容和停止条件。具体模型大小应由任务信息瓶颈和预算实验决定，不能从“仿生”推导为每个 Cell 都运行一个 LLM。

分化应同时体现在读入什么信息、保存什么状态、允许怎样学习以及向谁传递信用。只给同一个提示词调用七个名字，不构成功能分化；另一方面，七种角色也不必各有独立基础模型、独立数据库或进程。现在七角色足以描述试验需求，还没有数据要求增加第八种顶层角色。角色内部类型的增加、合并和容量分配，必须由保持、时间、信用和资源消融支持。

### 15.2 七类下一步必须共同服务于一个闭环

| 角色 | 近期具体任务 | 必须保留的失败判据 |
| --- | --- | --- |
| PERC | 将完整公开观察转换成带来源和时间的 typed observation；神经表征只在关系/噪声/缺失信息带来收益时接入 | 当前信息不足时不能假装看到 owner 私有值；只用成本更高的 encoder 而没有新增决策信息则不采用 |
| MEM | 事件身份、重复/冲突/撤回、完整 prior 当前来源复验；可恢复学习状态与旧能力探针 | 重复曝光不能增加独立 N；冷恢复一致不等于旧任务保持 |
| PRED | 完整状态观测和读出选择，比较 PCA/任务相关投影、时间稳定性、ordinary 强对照 | TRAIN 可读信息不等于 future 收益；任何维度/搜索/标签预算增加均计费 |
| CTRL | 同一 belief、当前 read、统一预算下选择 probe/动作/弃权；保留新信息与成本的条件决策 | 不能靠私有映射、更多工具调用或不同初始状态取得表面优势 |
| ACT | 双版本事务 CAS、真实当前状态回读、原请求对账、明确停止 | stale stage、ABA、重复提交、UNKNOWN 都必须有实际运行证据 |
| VERIFY | 外部真实状态、编译/测试或独立环境观察；区分有限穷举、抽样风险和未观测事实 | verifier 自己的预测不能冒充独立标签；错误模型相关性不能按 IID 消失 |
| LEARN | 正常入口产生来源→Dataset→更新→Artifact→采用→下一任务；保持所有失败候选及成本 | state 改变或模型发布不是采用；我们的人工代码修复不是 Hepta 自主递归改进 |

### 15.3 框架应做有依据的局部重构

继续保留已有的单写者、真实 owner、签名和受权效应边界。需要改造的是这些边界与数值内环的组合方式：真实授权应围绕明确的学习/动作事务；Cell 内部批量数值步进、共享模型调用和有界局部状态不宜被无意义的重复磁盘读取淹没。当前 count 恢复预览的重复 CURRENT 成本，就是可测量、可修复的组合问题。

具体优先顺序为：完整来源正文与 typed task feedback；非测试 custody 和可 reopen 的正常入口；一份新鲜 opaque owner observation 在同一受权边界内完成必要校验；完整状态和时间合同；可追溯采用与下一任务消费者；最后才是拓扑增生。所有优化必须保留实际撤销、过期、跨 owner、旧 generation、内容变化和部分效果对账的拒绝能力。

### 15.4 七 Cell 不自动构成范式优势，RSI 需要单独的因果试验

对于相同信息、相同内部状态、相同更新规则、相同行动策略和耦合随机数，普通控制器可以把七个 Cell 的状态合并，逐步模拟同样的输入输出轨迹。因此，仅按七角色分解不能证明更强的可计算能力。不同实现的速度、局部学习效率、并行度、保持和资源分配仍可能不同，恰恰应当测这些差异。[U12]

已有 16 任务持续软件开发试验中，适应阶段 adaptive 失败 1/4、冻结/无历史 4/4，但主要 transfer 阶段各系统都是 0/4 失败，强 AST 普通基线 16/16 成功。32 次 adaptive 更新中，精确只读归因表明前十条记录已经能重现所有选择，后22条没有额外观察到的决策收益。这个试验有阶段适应证据，尚没有七 Cell 对强基线的持续净收益。[U12]

E 阶段的可检验量应是：把初代改进器和后代改进器用于**同一批初始目标系统**，给定相同信息和全部研发预算，在新的任务族上比较改进量/成本。目标系统本身随代变容易、给后代更多验证、只比较最终总分，都会混淆“更会解决任务”和“更会制造改进”。这与 2026-12-03 的 *Waiting for Gödel* 提出的 editor/target 分离一致；其特定五模型三基准结果不能推广成 RSI 不可能定理。[P14]

本项目目前尚无完整结构发育采用后收益，也尚无后代改进算子胜过初代的合格证据。D/E 不能因为研发分支变多、实验跑得久或我们修了代码而勾成完成。

## 十六、新研究依据、证据索引和资源状态

### 16.1 新研究转化

| 编号 | 原始研究 | 此次实际采用的启发与明确边界 |
| --- | --- | --- |
| P14 | Surina 等，2026-12-03，[Waiting for Gödel: Do Self-Improving Agents Improve at Improving?](https://arxiv.org/html/2612.06167v1) | 分离 editor 和 target，在相同目标上比较改进能力；论文特定实验并未持续显示 evolved editor 的质量优势，不等于一般不可行性证明 |
| P15 | Godin、Thivierge，2026-08-25，[Manifold-constrained plasticity enables stable learning in recurrent neural circuits](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1014719) | Oja 跟踪与 normalized LMS 的局部机制；本项目只做受启发机制检验，不称完整复现，实际 0/24 负结果保留 |
| P16 | Yang 等，2026-08-02，[PATH-Bench](https://arxiv.org/html/2608.01149v1) | 区分帮助历史、干扰历史、前向迁移与保持；外部状态学习也是现有普通 agent 的强对照 |
| P17 | Apple，[ToolSandbox](https://machinelearning.apple.com/research/toolsandbox-stateful-conversational-llm-benchmark) | 状态化工具及中间/最终执行条件；我们的 SQLite 开发夹具不是完整 ToolSandbox 复现 |
| P18 | 2025，[τ²-Bench](https://arxiv.org/abs/2506.07982) | 共同修改环境时的依赖与协调；真正并发状态需要版本和环境回读，不能以静态正确答案替代 |
| P19 | 2025，[LifelongAgentBench](https://arxiv.org/abs/2505.11942) | 持续任务与外部自动结果核验；任务路径、重复探针和旧能力代价需要记录 |

### 16.2 本次新增原始证据位置

以下路径均相对于研究仓库；短提交用于定位独立源码阶段，不能据此推断已合并主线。原始运行中的失败、UNKNOWN 和未采用状态与成功结果一起保留。

| 编号 | 证据 |
| --- | --- |
| U01 | `qualification-results/event-memory-owner-source-20261208-v1/NEXT-CHECKPOINT-PUBLICATION.json`，精确分支回读与 bundle SHA；主线最新 readonly 回读仍为固定 494689d |
| U02 | `imported_count_update_tests.rs`、`imported_count_{dispatch,artifact,prior}.rs`；Desktop `hepta-cell-closure-ca1a-imported-count-native-chain-gate-20261208-v1..v4` 原目录、完整 TEST 日志、六来源、initial worker 和真实 Artifact 记录；v3/v4 原件只读对账回执 |
| U03 | `qualification-results/native-imported-count-20261208/normal-entry-audit-v1/REPORT.zh-CN.md`；原生反馈源码阶段 1a24870/97525e2/d74832a/465f116；非测试 custody 源码 3ae9da3，root enrollment 47a082c（本检查点尚未完整编译/运行） |
| U04 | `qualification-results/imported-count-worker-population-20261208-v1/REPORT.zh-CN.md` 与完整归档，root 证据提交 f595ef8；来源优化 47c41dd/root 2ab1836 |
| U05 | `qualification/cell-continuation-20261208/stateful-tool-backend-v1`；bf2c31f/f5c1523/164b53f/e2826a7/afeb8de 原实现及原件 |
| U06 | `qualification/cell-continuation-20261208/stateful-tool-cas-v2`；2f54c20 预冻结反例，59fe885 双版本实现及完整单测记录；后续八进程实际结果待追加 |
| U07 | `stateful-tool-learning-v1/admission-v1/public` 与独立 `owner/AUDIT`；b669e1e/7b10722/b2ffb18；公开 MANIFEST SHA 83a8fda06a65293c328f277ea64eaf12c44929224ce31245d1f4bffe23e8bf5c |
| U08 | `stateful-tool-learning-v1/CHILD-ACTUAL-RESULT.zh-CN.md`、`CHILD-READONLY-INDEX.json`、`child-execution-v1-full.tar.gz`；b979c8b/root 2330f10；全部26原件再次独立校验 |
| U09 | `qualification/hcsn_continuation_20261207/clock_sensitivity` 下完整 capsule、输入历史延续和恢复原件；追加输入归档 SHA 72373120…8ed39 |
| U10 | 同上 online-learning 阶段 90987af→0ed6157；完整归档 SHA 29da81d9b7dc1753ed1d7f6732d71cb12b714546034ece75bc72ab9e2acb8652；TRAIN oracle 1fc4069/b0768a2/5162c12 |
| U11 | `clock_sensitivity/observability/RESULTS.zh-CN.md` 与 `evidence_complete_v1`，精确源码/小结果提交 [23f3e771d552e5a792703500e75fc111355c6b64](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/23f3e771d552e5a792703500e75fc111355c6b64)；完整大归档远端保留，原大归档 push 在此检查点仍 UNKNOWN |
| U12 | `qualification/cell-continuation-20261208` 的持续软件实验、相同控制器条件等价证明和更新归因；root 9022b27/17eb955 等独立阶段 |

### 16.3 资源与未解决边界

优先查询了 HeptaRuntime 的原 Colab/Kaggle 请求。Kaggle 原请求 `hc-142fb3fa5a56eb613c2d59e03fde83359a64ee1a` 的 readonly resume 仍返回 `403 PERMISSION_DENIED`；Colab 原请求仍为 `RECONCILIATION_REQUIRED / COLAB_RUNTIME_NOT_TASK_OWNED / ALLOCATION_NOT_OBSERVED_NO_RESUBMIT`。没有再次提交这些未知分配、换账号绕过拒绝，或宣称使用了不可用 GPU。

本轮可执行的原生工程链在已配置 Desktop 上进行，小规模状态/读出机制在已固定 ROG CPU 环境进行；不把预留的云确认 cohort 偷换成本地试验。每个 run 的已知成本和未知历史单列。一次启动未观察到执行、之后设置未来启动 fence，只能说明该原身份未来被阻止，不能证明历史成本为零、历史进程静止或业务效果撤销。

仍开放的核心 blocker 是：完整正常入口的来源与非测试身份托管；冷恢复准入成本；真实采用及下一任务使用；强普通 adaptive 对照下的持续净收益；旧能力与时间稳定性的联合收益；独立 verifier 的有效风险资格；结构候选的真实采用净收益；改进算子的跨代因果优势。其余实现和负结果正在缩小这些问题的具体范围，尚不构成“全部闭合”。

## 十七、第二次更新：实际冷恢复、完整工具任务及新的负结果

### 17.1 原生 count 冷恢复的具体 blocker 已闭合

v7 在未改变 worker 25 秒、Replay 30 秒、ModelUpdate 60 秒及来源期限的条件下，完成了六来源准入、首次更新、真实 Artifact 发布、第二个新进程冷恢复、checkpoint 幂等读取及实际撤回拒绝。初始 worker PID 2129353 完整接收 252,271 bytes 正文及 65 bytes framing，5.1394 秒 exit 0；冷 worker PID 2130164 完整接收 284,475 bytes 正文及相同 framing，10.8986 秒 exit 0。它们是两个实际进程。[V01]

这次通过来自可定位的成本修复：在同一个真实锁定 scope 内组合已有当前性观察，消除重复磁盘时钟读取及重复不可变正文验证。输入每一块仍受检查，callback 后仍复验。cold scope 从 v6 的 37.2991 秒降至 12.8678 秒，恢复预览从 15.3097 秒降至 4.6126 秒。39 次 Artifact/Memory 检查共 5.6739 秒，已经包含在上层 scope，不重复相加。新增因果测试在真实时钟读取之后执行实际 admin 撤回，确认组合没有缓存出永久授权。[V01]

第二进程恢复出的 checkpoint 仍精确为 SHA256 88a14688a69ff8b32bb7f59c6553c39cb7e9987e581c91375ab35518953df00a，29,691 bytes。来源 Memory lease 从 revision 1 更新为 2 后，当前使用拒绝为 RevisionMismatch，此前完成的 callback 原件保留。此次没有重跑原五套任务，没有新增神经 forward、程序求解或独立科学 N；仍为 NO_ADOPTION，qualified_risk=null。[V01]

同一 v7 源码阶段整包 **405/405 通过、21 skipped**；随后显式 count 生命周期 **1/1 通过、425 skipped**，测试体 56.225 秒，命令总计 60.515 秒，自动重试为零。整包命令总计 327.175 秒。之后 scoped fix 和 fmt 只整理 19 个文件的格式及导入，按仓库规则没有在这一格式化阶段后重跑测试；“通过”严格属于记录的 as-tested 快照。[V01]

v1–v7 所有原失败保留，包括编译失败、夹具争用、框架总超时、一次错误 filter 导致零测试、真实 Replay 超时，以及 v6 冷 worker 仅写入 65,536/284,463 bytes 后到达真实 deadline。完整归档包含 **1,702 个文件、49,743,263 原始 bytes**，压缩 9,849,720 bytes，SHA256 c899522776f4881fa41f3873df2748bc608a5a1cf4c5386d147abbaa5c449f6c。原运行端已逐件回读校验，回收端尚在下载完整归档；Python/native 工具链仍为外部依赖，不能称一份独立自足的发行物。[V02]

这一闭合解决了“已有合法学习状态不能在真实期限内冷恢复”的工程问题。完整 A 仍需要普通软件入口以非测试身份产生真实结果、新 Dataset、新模型，并在后续任务实际消费更新。

### 17.2 双版本动作与完整工具任务已有实际结果

第 13.4 节等待的八 worker/23 调用交错序列已完成，18 个冻结检查全部通过。原 stale-stage 反例被实际双版本 CAS 拒绝；把暂存值改走再改回的 ABA 也被拒绝；合法 commit 和精确重放只有一次效果。另一次 commit 实际发生但回应丢失，调用方保留原 UNKNOWN；随后只读 lookup 找回原回执，再做新 world read。八进程完整 CPU 1.422328 秒，父 CPU 0.140027 秒，wall 3.669711 秒。[V03]

完整工具器官随后完成 **14 次真实调用、14 条 SQLite 持久曝光、3 个冷 owner 进程及 14 个公开正文子进程**。四个 probe 得到四条函数证据，兼容双射数为 24；第一任务经过 fresh read、stage、read、commit、read 把 13 变成 26；第二个冷任务读入第一任务 artifact 与当前获准的完整原正文，再用自己的 fresh read 和动作把 26 变成 27。最终冷恢复与第 14 条 artifact 逐 byte 相同。[V04]

三个关键 artifact 的 SHA256 分别为：

- 四条函数证据：23f5843c9175ed5ae2e3cdaf2f22f701658917e1f614257bbd8635f261638639。
- 第一任务九条曝光：1a8f51349d7171ba23ef486eee302dadb4e74734c5505de6a83a549c21c05361。
- 第二任务十四条曝光：9b80a6f6eb2e744d7b1294e5875406b13b258df171e1c7bf8d5e319d9602b262。

实际 CPU 总计 3.374044 秒，wall 3.623138 秒。106 次完整正文复制、92 个 prior 副本、30 个 prefix 引用、592 次算术及 1,104 个枚举节点均记录。完整归档为 168 个文件、858,236 原始 bytes，压缩 168,412 bytes，SHA256 9d9396249211f43a241eacab91981c88fd71a5e3517268a638bb78fafb69b01e。整合审查独立验证全部 size/SHA、47 文件源码闭包、14 行 SQLite 与 attempt/return/admission 对应及 17 个进程原 stdout/stderr，没有重跑工具制造第二套结果。[V04]

这证明有来源约束的跨任务状态消费、动作选择、停止和冷恢复；没有证明新技能收益。函数证据一直为四条，历史 4→9→14 主要增加状态事件；固定公开映射和同一个 planner 也可供 ordinary 使用。14 条 exposure 包含四个 probe、六个 read、两个 stage ACK、两个 commit ACK，不能变成 14 个目标成功/失败标签。软件参考测试套件的 GoalError 与这些工具语义也不同。

新的 Rust PolicyEligibleToolExposureV2 保留 exact original bytes，区分 operation、resolution 与 typed observation；历史 New/Replayed 不产生现在的 fresh read、native custody 或成功标签。源码及五个边界测试已封存，本检查点仍为 PRETEST。下一步连接真实当前 owner、预声明目标与相应学习目标。[V05]

### 17.3 HCSN 多轮候选没有通过采用门

| 已实际完成的候选 | 固定新续段结果 | 当前可支持的判断 |
| --- | --- | --- |
| 共享随机正交三维观测 | H 联合收益 0/4 | 完整状态含信息不意味着任意低维观测可泛化 |
| TRAIN-only PCA 三维观测 | H 改善 2/4；相对 matched ordinary 联合门 1/4；总门失败 | 状态能量保留率不能代替任务风险 |
| 条件固定 PCA + TRAIN CV 选 ridge | H 改善 0/4，matched H 0/4；ordinary 改善 1/4 | 本数据上的正则选择尚未解决未来读出失败 |
| 每 fold 重学目标相关共享 basis | H、ordinary、matched H 均 0/4 | 系数矩阵低秩近似最优不等于预测风险最优 |

PCA 完整归档为 85,857,557 bytes，SHA256 5dcc60b0d62514c292aacdc5155e92161d44283390ca4bf40230bb4f0c16aca1；条件 CV 为 31,416,556 bytes，SHA256 c59e3818abc225a40ca34a8fb56023af442a8e7f8bc3a5f10212f0ca0752a7cb。原运行端完整校验，小源码与结构化结果已回收；大数组未全部回收。[V06][V07]

条件 CV 使用五个 whole-member/forward-half fold、四个预固定 ridge 值及固定 mesh 罚项，H/ordinary 各 84 次 fit。PCA basis 使用完整无标签 TRAIN，因此它是固定表示条件下的 CV，不能称整个表示学习的 nested CV。训练累计 245,760 个标量标签方程、验证 98,304 个；不同 dt 是相关视图，不能增加独立 N。future 的 1,536 steps/4,608 kernels 真实执行一次。[V07]

后续目标相关 basis 在每 fold 自身 TRAIN 上重新学习。48 次完整暂定 head fit、48 次 SVD、168 次低维 fit 全部计费，rank 固定 3，ordinary 同一算法。suffix 960301/960303 在参数封存之后求解。最差 H 相对旧 CV 的线性误差增加 71.6069–71.6466 倍、非线性 12.9606–12.9646 倍。全部 48 个 basis 都通过实际正交、尾部恒等式和逐样本范数界检查，任务仍失败：数学界没有保证压缩预测足够接近真实目标，更没有保证 refit 或未见任务。[V08]

完整监督 basis 归档 39,492,215 bytes，SHA256 e51367167d35534811d3193c8aae8826297d59e2c029e0b1474108be281d0b0e，60 个成员已在原运行端核验；本地 55 个 metadata 成员、53 份 indexed 原件，六个大 NPZ 仍仅在远端完整保存。fit 外层 0.641497 秒，唯一 cold future 2.559138 秒；H kernel 0.765321 秒，ordinary 0.053797 秒。此次减少了循环中重复参数解码，不能把更短总 wall 算作学习机制收益。[V08]

现在不扩 rank、不加网格、不再打开新 future；先用原 TRAIN 只读分解暂定 full → SVD 压缩初始预测 → 最终 refit 的误差，并计算八 population 的 within/cross 项，定位系数 Frobenius 目标和实际状态协方差加权预测风险的差距。标签和新拟合计数均保持零。

这些是冻结 encoder 的读出/输入分布问题，尚不是学习造成的表征漂移实验。保持仍为 NOT_ASSESSED，部分来源 UNANCHORED，utility HOLD。未来域的目标 oracle 误差很小只说明已揭晓有限样本中有可读信息；分域 oracle 不保证存在共同映射，共同有限样本映射也不证明未见泛化。

## 十八、正常软件入口与七类细胞的剩余工作

### 18.1 接收链和正常身份正在接通

NativeOriginalReception 已接入既有 program feedback：当前 Memory 完整来源、预先 acknowledged Decision、独立 Observer 关系、exact original citations 与 Outcome 都经原 owner 验证，九帧 ORIGINAL bundle 保存全部正文。没有 BinaryOutcome 时保留 UNKNOWN，不补造标签。接收本身不授予 Dataset、fit 或采用权限。[V09]

新测试首次通过 14.363 秒，首次整包却为 **404/406、1 失败、1 超时**。旧三秒 pen manifest 在并发争用下装载前过期，旧三路 shadow 组合达到 60 秒框架上限。同一 1,977 文件源码、真实时钟和原期限下，仅两测试串行运行分别 4.075 秒、28.752 秒通过。随后仅对这两个精确测试配置 runner pool 独占，完整 regate **406/406 通过、21 skipped**，测试体 131.363 秒、命令 136.032 秒、零自动重试，源码未变；生产期限未修改。之后进入 scoped fix/fmt 阶段，尚未称格式化后的源码又经过测试。[V09]

下一阶段非测试 namespace/custody 包含：OS 随机根身份、独立角色密钥、外部固定 root pin、保护时钟、当前 trust、单写者 ledger witness、create-only 原请求记录及明确失败的 reopen。审查发现旧目录句柄与后来路径可能不再对应同一目录，后续 signer 可能偏离原日志。新实现比较 held FD 与当前路径的 dev/ino/uid/private-mode，检测不确定性后永久 fence 原句柄，恢复原路径也不自动放行。真实目录替换测试已写，待整合执行；不声称对恶意同 UID 任意操作或完整 filesystem rollback 提供 OS 隔离。[V10]

普通软件方案使用真实冻结 Qwen 编码器产生完整 1,024 维特征，以明确零初始化常数 readout 作为 DatasetIndependent 起点；旧 checkpoint 的训练 provenance 不完整，不能重新贴成独立原点。该独立性仅指新 readout，不指预训练 encoder。BCE 只改变 readout，base_weights_updated=false，不称 LoRA 或全基座训练。tensor、源码、输入、版本和成本将保存；解释器/Torch 核心二进制尚未全部固定 SHA，不能称整个 runtime 位级可复现。[V10]

普通 program 入口也发现一处真实接线差异：新 controller 产生 independently-verified frame，旧接收分支只认 canonical selected-program frame。下一小阶段将按精确原 signature/controller-source 关系加入该类型，不放宽到任意来源或混入工具目标。这一问题是在实际测试前源码追踪发现，旧测试成功不掩盖新路径尚未接通的事实。

### 18.2 当前 blocker 与下一次明确验收

| Blocker | 已完成的具体部分 | 下一项验收 |
| --- | --- | --- |
| A：正常真实学习闭环 | count 更新、发布、冷恢复及撤回已过；NativeOriginalReception 整包已过 | 非测试 namespace → 真实 Qwen 特征 → 软件动作和独立标签 → Native Dataset/BCE → Artifact → 冷启动 → 下一任务消费 |
| B：持续任务净收益 | 完整工具状态闭环已运行；普通强对照可复现公开机制 | 未知映射/上下文迁移任务族，同初态、信息及全研发预算，普通 adaptive、冻结 Hepta、7 Cell 比较 |
| C：PERC/MEM/PRED | typed public exposure、事件保留和时序状态恢复；多轮读出负结果 | 机制相符的表示/学习目标，同时通过未来预测、旧能力、时间与成本门 |
| C：CTRL/ACT | 双版本 CAS、丢响应对账、fresh-read stop 实际通过 | 当前状态变化和有限预算下，条件策略降低多余动作并保持结果可靠性 |
| C：VERIFY | 外部状态和有限程序参考集产生具体结果；风险资格不足 | 真实模型的一致目标、独立标签流、校准/选择/确认分离 |
| D：结构发育 | 可继承动态拓扑/容量资产；未有完整采用净收益 | 固定结构强对照，计入搜索、迁移、评估和失败，下任务实际消费 |
| E：递归改进 | editor/target 分离已有可执行定义 | 初代和后代改进器用于相同新目标初态，以完整预算比较改进效率 |

系统净收益、独立风险资格及递归改进含开放研究问题，不能把“所有 blocker”改成容易勾完的工程清单。推进单位是有反例、信息边界和完整代价的机制；负结果要求修改假说，运行时长本身不能证明研究成功。

## 十九、最新研究对照、发布和证据索引

### 19.1 读出稳定与递归改进的外部证据

Micou 与 O’Leary 的 2026-06-08 研究发现，皮层表征漂移的稀疏突变及重尾统计可供适应性读出利用，并以后顶叶和视觉皮层数据检查假说；实际生理机制仍待验证。这启发检测局部表征变化并让读出适应变化。Hepta 现有冻结 encoder 实验未施加这种学习引起的漂移，不能称已经复现生物稳态机制。[P20]

AIDE² 的 2026-09-22 论文报告八天内七次 agent harness 改进，并在四个外部基准观察迁移收益，说明现有 agent 范式已有重要自改进基线。它还对同一个 AIDE47 初始目标比较两个 outer improver，各三 seed，终点均值 0.780 与 0.782；作者认为尚不能确认后代更善于推动递归改进。Hepta 应同时对标任务/研究效率收益与这个更强的改进器因果门。[P21]

据此保留仿生层次、可分化状态和局部学习，但每种机制必须对应可测量收益。当前证据支持局部重构计算与 owner 边界，尚不支持全仓推倒重写或无限增加细胞类型。

### 19.2 发布和资源状态

GitHub API 已创建并回读研究分支 [work/hepta-cell-research-checkpoint-20261208-v4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/work/hepta-cell-research-checkpoint-20261208-v4)，commit 19e0412f4b66f8ef127a6bbc878f5b7e741a6e2d，tree 6aeb5aca851d3925d83232ff66cbf2d4d20368cd，与本地 d22c4dfed66dacd65f33149e486cb12bec0340dc 的完整 tree 一致。API commit 身份与本地原提交图不同，不称原 commit 已 push。该发布包含到 v6 的失败，早于 v7、十四调用及最新 CV；更新仍在整合分支和原运行目录保存。[V11]

截至 05:34（America/New_York）原请求只读回读，Kaggle 仍为 403 PERMISSION_DENIED，原 submit UNKNOWN；Colab 仍为任务所有权/分配 reconciliation。没有新增云提交或把预留确认 seed 换成本地运行。可执行工程与小规模机制工作继续进行。

本检查点不声称连续二十小时：首段与本段之间发生中断，只计实际活动区间。没有创建周期续研或用故意延长的单一作业替代推导、实验、修复。

### 19.3 原始证据索引

| 编号 | 固定出处及范围 |
| --- | --- |
| V01 | qualification-results/native-imported-count-20261208/cold-prior-current-cost-v1/V7-ACTUAL-RESULT.zh-CN.md；as-tested 7257cdd；v7 job 1a255475964-e37d-1bd1c；格式化 fd93692 |
| V02 | Desktop hepta-cell-closure-ca1a-native-count-complete-20261208-v7/FULL_ARTIFACT.tar.gz 与 INDEX.json；archive job 1a2555668b0-e37d-1be8a；INDEX SHA 3a381bd2e34bc239ff0c7097369c3fd0a961c8d706605bd41f23c53feb6486ff |
| V03 | qualification/cell-continuation-20261208/stateful-tool-cas-v2/ACTUAL-RESULT.zh-CN.md、ROOT-READONLY-REVIEW.json；归档 SHA 0cc82a3006b0c7b10a4e35bf39e4fb3d425264c4ffe2402f12e7f34f57e9f20a |
| V04 | qualification/cell-continuation-20261208/stateful-tool-loop-v2 完整原件及 ROOT-READONLY-REVIEW.json；原始 46e374c→7bc8319，整合 08ad325→9818e5a |
| V05 | policy_eligible_tool_exposure_v2.rs、tests 与十四正文 capsule；73fd0033be6d074f11f505d02893fd9e71a7ea73；PRETEST |
| V06 | clock_sensitivity/observability 下 PCA 原实验、RESULTS 和完整 archive，以其 INDEX 为精确文件表；大数组主要在 ROG |
| V07 | qualification/hcsn_continuation_20261207/clock_sensitivity/observability/cv_readout_v1/RESULTS.zh-CN.md 与 evidence_v1；FIT 1a2553e20f0-e37d-1bc79，FUTURE 1a25541628b-e37d-1bcb3 |
| V08 | 同 observability/supervised_basis_v1/RESULTS.zh-CN.md，完整源结果 1beaadbe47f500600ca213c7213ce3a844caadc6；FIT 1a25558931c-e37d-1bebd，FUTURE 1a2555bcb53-e37d-1befb；BASIS_HEADS SHA 5517b3f315d46df2b07ef7cba4901ec21ef122a797a71ef34ca12af6e7eba283 |
| V09 | native feedback source 52feb9a；失败整包 1a25555f1df-e37d-1be82；原源码隔离 1a25562274c-e37d-1bf7f；调度修复 79aa33e；通过整包 1a255636cfa-e37d-1bfa0 |
| V10 | namespace/custody 3ae9da3→8472004，目录 fence dd7f923，零头 38e9f98，features 30072d2→acfdeca，真实 Memory 7d55bca，software profile fd618cf/460096e，每-plan FinalUse 9a73fe9，normal program 4ef318a；此检查点均 PRETEST |
| V11 | qualification-results/imported-count-native-chain-20261208-v1/runtime-receipts/github-exact-tree-checkpoint-v4.json |
| P20 | Micou、O’Leary，[Statistics of cortical representational drift can enable robust readout](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1014297)，PLOS Computational Biology，2026-06-08 |
| P21 | Srikanth 等，[Recursive self-improvement of AI research agents](https://arxiv.org/html/2609.26457v1)，2026-09-22，尤其第 3.6 节 |


## 二十、07:55 检查点：正常闭环、构建闭包与条件状态

本节是继续研发中的检查点，不覆盖第十三至十九节的历史结果。所引用的源码版本、实际运行版本和未测试代码分开记录。本地整合至 `46c71a89467a5106206461e4264d5659bbc79a4e`；后续开发仍在进行，不能据这个检查点宣称 A—E 已全部通过。

### 20.1 原件回收和已发布源码的更新

第 17.1 节所说尚在下载的 count 完整归档，现已在回收端逐成员完成 size/SHA 验证；仍为原 1,702 个文件及原两次子进程，没有重跑旧程序补造来源。根整合提交 `38dccad` 记录该完成状态。[V12]

GitHub 已创建并回读 [work/hepta-cell-research-checkpoint-20261208-v5](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/work/hepta-cell-research-checkpoint-20261208-v5)，API commit `3e672091aef63a1c2e41d14ebd4684f1a104c4b0`，tree `ecbce5823c8ad6c8c25b94b3a1946d45ef0195a0`，与本地 `4176abaf2ac4b9b7c76403e1f60cf35a0657d7bc` 的 tree 完全一致。此分支包括 count v7、反馈链、十四调用及其时点的监督/诊断原件；不包括本节后续的新 publisher、ToolState 原生连接或 K20。API commit 仍不是原本地提交图。[V13]

### 20.2 构建失败暴露的是真实整合问题

此前的 1,977、2,044 等清单是选择性测试镜像的文件清单，不能称为全仓构建闭包。隔离恢复后，实际编译依次暴露 `utils/yaml` 未入镜像、编译期 `docs/modules/MODULES.json` 缺失，以及 `pretty_assertions` 未声明为当前包 dev-dependency。前两项从原源码逐 SHA 恢复，后一项加入既有 workspace 依赖；Cargo.lock 只增加既有 1.4.1 的依赖边，没有改变版本。Bazel 锁检查实际通过，MODULE.bazel.lock 原 SHA 保持不变。[V14]

这些失败均为编译阶段，不能算成解析器测试通过。随后 core v1 又实际暴露十六处断言宏歧义和旧 `Roots.current` 调用。它们已修正；原日志、恢复清单和执行成本全部保留。

| 实际运行 | 固定输入/源码 | 实际结果 | 结论边界 |
| --- | --- | --- | --- |
| parser/stage v1 | 首个隔离镜像 | 缺 workspace crate，0 测试 | 镜像不完整 |
| parser/stage v2 | 10,678 文件 | 编译 626.027 秒后缺 MODULES，0 测试 | 缺构建期原件 |
| parser/stage v3 | 10,721 文件 | 编译 118.840 秒，缺 dev-dependency，0 测试 | 不是行为失败，也不是行为通过 |
| core v1 | 依赖边已加入 | Bazel 8.649 秒通过；两个包编译失败 | 宏导入/旧接口需要修复 |
| core v2 | `6e354add`；10,769 build-tree 文件 | Ledger 174 通过、1 skipped；Agentd 430/433、1 失败、2 超时、24 skipped | 整包结果仍 FAILED |
| core v2 三项隔离 | 相同 10,769 文件，单线程，原时钟/原期限 | 3/3 通过；测试 79.370 秒，命令 85.356 秒 | 解决失败定位，不把原整包改成 PASS |

core v2 的三个失败分别是三秒 head 在预期延迟读之前已经到期，以及两个完整所有者链达到六十秒测试框架上限。同源隔离通过支持资源竞争的解释，未证明任何负载下都符合期限。此次没有放宽生产 Memory、Replay、ModelUpdate 或 actor 时限，也没有自动重试。两包新行为测试实际通过的部分包括原历史 Dataset 冻结、严格工具正文解析、实际独立 Artifact issuer 及被保留根目录句柄的永久拒绝门；后加的 ToolState worker 与新发布链仍不属于这个 as-tested 快照。[V14]

八个已终止目录的完整工程原件已形成独立归档：76 个 indexed originals，27,929,101 原始 bytes；含 INDEX 共 77 个成员，gzip 9,396,719 bytes，SHA `81c9f2fb19a025bcd559faa0c420128f8c3154a407d5ed755249d6eb5dafdbdb`。旧 namespace 的长时间 formatter 尚未结束，未混入这份已终止结果归档；编译缓存和外部工具链也不在归档内。[V14]

### 20.3 正常新 readout：材料和权限接线更完整，但运行门仍未结束

新链使用实际冻结 encoder 的完整特征和明确零 readout 作为起点，随后从本次真实程序的独立参考结果产生原生 Dataset/BCE 更新。新增完整材料包含十一份原件：原意图、authored root、全部 rows、完整源 archive、ModelUpdate lease、admission、原始 readout、measurements、原 native freeze、实际 runtime 身份和原 Replay uses。原返回、失败成本和参数完整字节都保留。[V15]

runtime 身份修复为 Linux 直接打开 `/proc/self/exe`，哈希实际正在运行的文件描述符；声明路径另外保存，避免路径被替换后误认执行镜像。动态库、物理设备和全部外部工具链没有因此自动获得完整复现证明。

发布复用真实 Artifact owner：在原独立 custody 下新注册 Artifact writer/head，先保留 pending floor，再派发实际 owner.publish；取得原 ACK 后归档原回执、推进独立 CURRENT。准备期间和真正派发前都检查同一 live source，派发后再次检查。任何后置失败保留原 ACK 或原错误及成本，不自动重试。gen1 仍只是独立 authored readout 常数，gen2 明确为 DatasetDerived，预训练 encoder 的来源并未被重新贴为 DatasetIndependent。[V15]

冷启动新类型只恢复已有 Dataset 的历史真实性及原 Memory/Replay 许可：核原 ledger prefix、ACK、原签名/独立角色、完整原正文、citation、revision、expiry 和当前撤回。它不续期原六十秒 Evaluator 签名，不重新签发旧 grant，也不赋予第二次拟合权限。真正的新冷进程、下一任务真实新特征，以及随后的实际选择/执行仍需新的完整运行门。shadow 分数改变不等于正式采用。

### 20.4 条件状态事实已完成三个真实冷进程

新的公开状态机制将完整历史 read→stage ACK→read 绑定成一个条件窗口，要求源正文逐 byte 一致、版本关系有效且作用于同一上下文。它保留冲突，而不是静默合并成确定知识。

三个实际进程依次完成：

1. 从原 Artifact-09 迁移至 9 来源、1 窗口、5 事实。
2. 从第一进程的真实文件继续至 14 来源、2 窗口、6 事实。
3. 从第二进程真实文件恢复，逐 byte 得到相同的 22,265 B artifact，SHA `f16c44fec0c5e3e29f904ed36f866059b0824e384dcab36b48d087082bf35cae`。

冻结的十五项门全部通过，兼容双射 24→24→24、已识别 token 数仍为四；0 新工具调用、0 神经 forward、0 新独立科学样本。完整子进程 CPU 为 0.532255 秒，根与子进程记账为 0.762127417 秒，外层完整子树 CPU 为 0.770377 秒；这些是有包含关系的统计，不能相加。三个阶段算术操作 104/152/80，总计336，枚举节点621。[V16]

这关闭了“完整公开条件状态不能迁移、继续和冷恢复”的具体工程问题。它没有证明新增事实改善任务收益。原生部分已经接入真实 Memory/Artifact 当前来源，封闭 EventCounts/ToolState 两种注册 profile 共用既有 worker、create-only、非阻塞 stdin、原终态、sticky refusal 和恢复。Tool 固定十文件，旧 count 原127文件协议保留。完整 prior/request/completion 和真实 ModelUpdate 继续接线；工具角色的原生签名 adapter 必须明确是今天接收旧公开原件，不伪造过去的执行身份，不把 stage ACK 当 BinaryOutcome。[V17]

## 二十一、PRED 深化：训练优化、曲率证明与失败机制

### 21.1 K3 梯度否定了“块求解完成就是联合收敛”

原 K3 在数值计算全部完成后因 NumPy scalar 的 JSON 编码失败而终止；原 56 次求解、24 rank-SVD、24 QR 的数值数组完整保存。只读恢复没有重跑求解。进一步对原16个完整端点计算解析梯度，最终 A/C 梯度很小，但八个 B 梯度均非零；“每个线性块解过一次”不是联合驻点证明。[V18]

保持原目标：

$$
J=J_{\mathrm{data}}+10J_{\mathrm{mesh}}+10^{-4}J_{\mathrm{physical\ coefficients}}.
$$

这里 ridge 作用于实际函数系数，不能替换成独立因子罚项。512/256 是同一轨迹及相关 dt 视图的代数行数，不是独立样本量。188 是存储系数数量，含 GL(3) 基底冗余，不能解释为精确统计自由度。

### 21.2 固定 K20 仍未达成系统或未来收益

所有八配置从原 K3 末态继续固定17个 B→QR→A 周期。新增272次求解、136 rank-SVD、136 QR；每步先保存完整参数、solver 返回、残差、谱和 checkpoint，再 fsync 并回读校验后前进，总288检查点。全部提案通过预先固定的数值 J 不增门，0 拒绝/0 数值停止；没有按结果挑最佳轮次，没有增加 rank，也没有读取新的 future。[V19]

| H 配置 | J20/J3 | TRAIN 线性风险/旧 CV | TRAIN 非线性风险/旧 CV | 两族都优于旧 CV |
| --- | --- | --- | --- | --- |
| 930823/860201 | 0.852410 | 0.158669 | 0.396100 | 是 |
| 930823/860203 | 0.602648 | 0.025557 | 0.094416 | 是 |
| 930827/860201 | 0.474219 | 1.090859 | 1.004360 | 否 |
| 930827/860203 | 0.531055 | 0.099213 | 0.439346 | 是 |

ordinary 四个配置的线性风险仍全部高于旧 CV。更直接的目标冲突反例是 930823/860203/ordinary：J 下降至 K3 的 0.996750 倍，但线性/非线性风险升至 1.067792/1.000649 倍；ridge 下降抵消了数据项恶化。H 的一个配置 mesh 项增加7.144916倍，虽总J下降。总目标单调不能代替分族任务收益、时间资格或保持。

H 最终 B 梯度范数为 0.004149、0.012887、0.001615、0.002666，最后一轮 J 仍下降0.256691%—2.222915%。说明有尚未结束的训练优化，也可能有耦合/条件数问题；尚不能推断更大容量有效，更不能据此宣称未见泛化。[V19]

外层实测5.775295991秒，内部含总结I/O为5.659783352秒；新272次求解连同可观察具名 observability 分支累计736次，但这不是整个项目的全部研发预算。旧 TRAIN UNKNOWN 执行成本及 K3 未落盘的逐 arm 时间仍保持 UNKNOWN/MISSING。旧 future 多轮失败、retention=NOT_ASSESSED、authority=UNANCHORED、utility/adoption=HOLD 均未改变。

完整 K20 归档99,979,343 B、1178成员，SHA `e5dca12ad0fdf18389158522cd307da38532babfdd8d4df2dc9d898a6effb46b`。根审查独立验证889份已取回原metadata、272子步和288条checkpoint链；288个NPZ仍在原运行端完整保存，没有声称本地重算或全量回收这些数组。[V19]

### 21.3 下一机制：保留真实残差曲率的变量投影

现在先把线性 A/C 消去，研究 `f(B)=min_(A,C)J`。变量投影是已知数值分析方法；其文献起点和精确 Jacobian/全 Newton 区别已核对，不把它称为 Hepta 自主发现的新改进器。[P22–P24]

令 r 为包含 data、mesh 和函数系数 ridge 的完整增广残差，F=∂r/∂B，G=∂r/∂(A,C)，K=GᵀG，M 为残差与双线性交叉二阶导数的收缩。在精确消去 A/C 的点上，

$$
H_f=2F^TF-2(F^TG+M)K^{-1}(G^TF+M^T).
$$

M 必须保留全部三项残差。联合 Gauss–Newton 后消元、完整约化残差的 Gauss–Newton，以及上述真实 Hessian 是三种不同矩阵；前两者为半正定，真实矩阵可能不定。实现计划使用 QR/三角解，避免直接求 normal-equation inverse。

另一个已推导的关键限制是 `f(BV)=f(B)`。在非驻点上，gauge 方向满足 `H[BK₀]=−G_BK₀ᵀ`，所以 ambient Hessian 的负谱可能来自参数冗余与非零梯度交叉，不能直接宣布有可利用的鞍点。对正交 B，固定其25维正交补，得到75维 horizontal chart；在这里计算真实曲率，并报告原近似 A/C 解、gauge 残差与曲率污染的保守数值量级。若误差界比特征值大，就保留符号不稳健的结论。[V20]

本检查点只完成证明与冻结计划。下一步是八个原终点的只读谱、耦合和条件诊断，没有新拟合、差分、优化或 future。诊断也有真实计算成本，不能写成零成本研究。

## 二十二、最新神经科学对下一步方法的具体约束

新增研究对照没有改变七类功能角色的选择，而是帮助把机制拆成可以证伪的假说。

Sylte 等于2026-12-06发表的早期接收版本摘要报告 CA1 表征几何的稳定性可容纳整体平移/旋转。这支持检验表示坐标变动是否能由显式读出运输补偿；目前只核到摘要和发表元数据，未声称审完其全部方法。Hepta 可以先对真实状态做可逆坐标变换、保留对应 W 的变换，再区分坐标变化、信息损失和新学习造成的漂移。有限锚点对齐不能自动证明整个输入域稳定。[P25]

Mason 等2026-09-25的偏置调制工作及公开代码提示：冻结连接上的任务相关输入，也可能产生值得比较的任务切换基线。它不直接证明 Hepta 的稀疏发育或持续学习成立；任务提示、已知边界、可训练参数及全部调参成本必须对 ordinary 公平。CoSynRNN 的2026-10-21版本仍是预印本，其任务提示和突触保护假设也不能省略。神经群体招募相关性本身不是细胞复用的因果证据。[P26][P27]

根推导保留一个清楚可测的表示运输关系：若 `h′=Qh+b+e` 且 Q 正交，则 `W′=WQᵀ`、偏置相应补偿，输出差由 `WQᵀe` 决定。e=0 是可逆坐标改变；e≠0 才需量化丢失/未解释变化。split/merge 或压缩要给出明确 T 与适用域上的 `W′T=W`，不能把有限样本一致性升级为一般保持证明。[V20]

具体研发继续围绕三项交付：

- **完整真实闭环：** 正常软件入口的新 Dataset/readout、完整发布与冷恢复，再接真正后续策略选择/动作；工具状态原生 role adapter 与 worker 同时推进。
- **可保持且时间稳定的学习：** 条件状态的因果增益、冲突和撤回；H 原目标的真实曲率诊断；之后才登记新的有限优化方案和未来验证。
- **独立验证信用：** 将真实软件参考结果、工具状态事实、校准集和采用确认分开；密码学角色不同不等于统计样本独立。ordinary 必须拥有同样的信息、记录、可学习能力与预算。

截至原12:43 UTC控制回执，Colab缺席观察链已出现库存冲突，原请求仍 allocation_unknown/reconciliation；没有重发原 allocation，也未把一次空库存当作历史未执行。Kaggle仍为原403，未换账号绕过。云确认样本继续保留，可用运行端持续处理短数值诊断、原生接线和真实软件任务。

### 22.1 新证据索引

| 编号 | 固定出处及范围 |
| --- | --- |
| V12 | `qualification-results/native-imported-count-20261208/` 完整回收核验；根提交38dccad |
| V13 | `qualification-results/native-imported-count-20261208/github-exact-tree-checkpoint-v5.json` |
| V14 | Desktop `hepta-cell-closure-ca1a-native-core-complete-20261208-v1/`；core v2 job1a255a46af1-e37d-1c40a；三项隔离job1a255b07f70-e37d-1c4c0；archive job1a255b8de76-e37d-1c537；exact test source6e354add |
| V15 | `fresh_goal_error_artifact.rs`、`fresh_goal_error_recorded_sources.rs`、`research_readout_publication.rs`；原提交5727fb5、4161914、1c84476、cb910d3、7dea636、39efb8f，均按各自阶段保留PRETEST |
| V16 | `qualification/cell-continuation-20261208/stage-state-cold-v1/RESULT.zh-CN.md`及完整实际结果记录；原结果3eb6f87、整合cb25692；完整archive SHA d589c50c5f464fb38701d6262c4f10f95af72db466dc29c55c0666c953dcbb03 |
| V17 | `policy_tool_state_dataset.rs`、`learning_process_profile.rs`、`policy_tool_state_process.rs`；原b92b756/685bc9f；Dataset与transport阶段PRETEST |
| V18 | `qualification/hcsn_continuation_20261207/clock_sensitivity/observability/block_prediction_v1/GRADIENT_RESULTS.zh-CN.md`与原完整梯度数组；原49d5bfa→60ca58d；原K3 metadata失败保留 |
| V19 | `block_prediction_v1/K20_RESULTS.zh-CN.md`、`K20_ROOT_READONLY_REVIEW.json`；实际源7599305；结果2986cb6；根审查c7b36e7 |
| V20 | `block_prediction_v1/VARIABLE_PROJECTION_PROOF.zh-CN.md`，ba32e7d；`research-updates-20261208/GEOMETRY_AND_RETENTION.zh-CN.md`，e972e7a |
| P22 | Golub、Pereyra，[The Differentiation of Pseudo-Inverses and Nonlinear Least Squares Problems Whose Variables Separate](https://doi.org/10.1137/0710036)，1973 |
| P23 | O’Leary、Rust，[Variable Projection for Nonlinear Least Squares Problems](https://www.cs.umd.edu/~oleary/software/varpro.pdf)，作者稿；DOI10.1007/s10589-012-9492-9 |
| P24 | Borges，[A full-Newton approach to separable nonlinear least squares problems](https://etna.ricam.oeaw.ac.at/volumes/2001-2010/vol35/abstract.php?pages=57-68)，ETNA35，2009 |
| P25 | Sylte等，[Nature Communications论文](https://www.nature.com/articles/s41467-026-80046-1)，2026-12-06，早期接收摘要/元数据范围 |
| P26 | Mason等，[Communications Biology论文](https://www.nature.com/articles/s42003-026-10877-7)，2026-09-25；[作者代码](https://github.com/kaimason100/BANFF_ANN) |
| P27 | CoSynRNN，[2026-10-21预印本版本](https://pmc.ncbi.nlm.nih.gov/articles/PMC13596205/)，DOI10.64898/2026.09.11.750704 |

## 二十三、2026-12-08 09:22（纽约）：实际正常入口失败、完整来源链与曲率后续

这是持续研发检查点，不是任务完成或 RSI 验收。12月8日当前工作段从约00:56纽约时间延续至本检查点，约8小时26分；12月7日与本段之间有中断，不能相加宣称连续20小时。没有创建每小时自动任务，没有用一个故意延长的实验替代持续推导和修复。

### 23.1 正常入口第一次实际执行：成功到 PROGRAM，失败在 TRAIN 解码

冻结源码 `1439aaae42f135aeef9a34d19cad0c0dffe1866f` 的独立实际执行已完成 CREATE 和 PROGRAM。真实 Qwen forward 两次、313 prompt tokens；程序返回 Ok，goal_error=false。随后 TRAIN 在打开训练 namespace 和进入梯度计算之前，报 `invalid type: map, expected f64`。实际梯度步数为0、拟合0、publish0，冷恢复和下一任务均未运行。命令计时75.315623661秒。不能把前两步成功称为整个闭环成功。[V21]

原训练请求的小数是合法 JSON 数字。根修复 `b593cb1` 将两个含浮点训练命令直接从原始 JSON 字节解为严格结构，再构造原命令枚举；其余命令保留原路径。不经 Value 往返，保留重复字段、未知字段、数值类型、伪内部Number对象和溢出的拒绝。它修复的是 internally-tagged enum 与 arbitrary_precision 的实际解析兼容问题，不能追认原失败为成功。

119个完整原文件共1,865,337B，5个私有签名种子只留原owner私有包。公开包含全部114个非密原件及索引，296,484B、115成员，SHA `2394e4ba2304383cd64b3de89e43b8624f59ce831704db23b501be269de55cdd`；根已逐成员核对size/SHA。原训练错误、2次forward和所有失败成本均保留。后续修复版使用新的namespace/操作身份、相同的两份任务完整字节和原预算，不能重放旧过期grant或换题挑结果。

### 23.2 工程门确实推进，缺失覆盖也确实阻止放行

Core v4 源1439aaa实际453通过、1超时，原整包保持失败。超时的一个测试把三套完整独立realm放在同一个60秒测试harness内；后续拆为三个独立测试，保留所有原拟合、来源撤回和拒绝检查，保持每项60秒，不改生产TTL。不能说拆分后三项合计还只有60秒预算。

Core v5 源f63fbb3在新Tool测试夹具的四处IO错误类型转换上编译失败，0测试执行，673.922915603秒。fe353a5只修正这四处错误传播，不改变生产计算或断言。

Core v6 源 `fe353a55cf4aa99c64654444a5f34042e1c1f996` 的10,812文件冻结树实际完成 **645/645测试通过，27 skipped**，测试区间562.672秒，命令区间646.648890208秒，0自动重试，源前后不变。但其整体检查仍为FAILED：`hepta-learning-research` 的Cargo target原设 `test=false`，两项新增CLI解码单测没有进入默认包测试。检查脚本要求这两项，因而没有将645通过误写成覆盖完整。根已启动同一源码下显式 `--bin hepta-learning-research` 的补充门；本检查点尚无其结果。后续正常入口和Tool显式工程门也未在本段声称通过。[V22]

### 23.3 单样本头的能力上限与真正连续学习

根已给出当前零初始化readout的精确算术限制。对单一训练向量a、标量二元标签y，BCE和所有参数的L2更新为

$$\theta_{k+1}=(1-\eta\lambda)\theta_k+\eta[y-\sigma(\theta_k^Ta)]a.$$

从零头出发，所有步骤仍满足 `θk=ck a`。在已固定步长界下，首步后的ck符号由y决定；对同一后续候选对，分数差为 `ck⟨a,a_left−a_right⟩`。增加相同样本上的步骤只能改变幅度，不能在精确算术中创造新的排序方向。当前存储的3073个数包含2048个固定归一化数和1025个可训练数，不能把3073都称为此次学到的参数。该证明是有限当前算法的限制，不是对所有Cell学习的否定，也不是浮点区间证书。[V23]

因此后续主线已经转为：完整父代权重热启动；多任务信息进入新Dataset；祖先来源完整保留；旧任务保持与新任务收益分别测量。源码已实现非零完整参数起点和V2连续头的编码阶段，尚未在实际多代正常入口运行。新Replay successor必须生成新的revision、使用当前Memory和有效新授权；旧已过期token仍拒绝，历史tombstone不可借后续grant洗掉。新的签名会话不延长原namespace/credential的有效期。

### 23.4 祖先Dataset撤回与最后一次时钟检查

审计确认一个实际来源闭包缺口：Artifact Registry的candidate/祖先可用性检查，不会自动把祖先Dataset撤回转换为Artifact撤回；而叶子的V1 manifest仅保留完整V2 manifest的support digest，不携带所有祖先Dataset。只检查叶子Dataset与叶子candidate，可以在祖先Dataset已撤回时仍得到通过。

新Tool链与readout链分别加入完整root→leaf manifest核验、原V1投影/support digest、实际同一owner、各代Dataset撤回和有效期检查。Tool的私有完整来源proposal进入独立Observer/Evaluator冻结；公开child输入不携带私有Dataset/grant/签名。随后根审查又定位了时间边界：大规模全链验证之后必须再次读取真实CURRENT与保护时钟，最后只做轻量祖先有效期检查，避免沿用检查开始时已经陈旧的now。两条线已补源码；真实“叶子仍有效、祖先刚过期”检验待下一冻结门执行。[V24]

这些是必要的工程约束，不构成学习收益。Tool宿主配置已经真实准备并逐字核对，但新的Tool原生生命周期在本检查点尚未执行；原14条工具正文和两个窗口不会因重新签名变成新的独立成功标签。

### 23.5 曲率诊断实际完成；条件窄界不冒充严格认证

全部八个K20终点已完成原始曲率诊断；没有新拟合、参数更新或future。H的75维horizontal真实Hessian原始负谱数为3、3、5、3，ordinary四点均为正；旧保守误差界覆盖全部600个特征值，所以原结论仍为UNRESOLVED。

随后固定QR敏感度分解，在原完整缓存上实际执行104数组解码、80矩阵乘法、16个Kronecker积和104范数；0新分解/求解/拟合/future。外层记录1.144928702秒，不能叫零成本。rho=0条件下三个误差分量之和，H依次为2.253186e−6、9.064728e−6、9.511063e−8、1.976577e−6，ordinary依次为4.378147e−7、8.319751e−8、7.515127e−7、1.887472e−7，比旧界窄约6.98e7至7.22e9倍。但完整残差组装、FP64、谱及chart关联仍未作严格认证，**全部600个原UNRESOLVED标签保持**。不能把条件量级改写成已经证明的鞍点。[V25]

完整QR包23,084,631B、53成员，SHA `6ff0e753f9abc8aeefdc64fe97b89d26fe53b7ba203716cea2abd35747c715b6`。根独立验证44份索引metadata及8条链、136个数组描述；8个NPZ仍在原端完整包，不声称本地全部数组已回读。前一曲率包的43份metadata/8条链也完成根独立验证。

下一组已经冻结：相同八起点、相同rank3和完整目标，比较单GN方向的最多六次固定缩步与三轮B→QR→A。GN每个候选真实拟合A/C，必须同时满足实际完整J严格下降和固定Armijo检查；近似梯度不冒充真导数证明。上限96次新fit，GN前置曲率缓存只计入GN的inclusive账，失败试探、标签复用、矩阵尺寸、持久化及历史UNKNOWN全部保留。两个seed原target各有1024个不同scalar；两dt复制后是每配置2048个残差位置，不能把重复方程当独立标签。设计和实现仍在执行前审查，不打开未授权future。

### 23.6 当前A—E边界

| 阶段 | 当前新增证据 | 继续阻塞的原目标 |
| --- | --- | --- |
| A | 正常入口真实执行到程序结果；解析缺陷已修；645默认测试通过但CLI覆盖门仍缺；Tool完整源链已准备。 | 五命令全部通过、真正后续数值使用、持续非零父代学习、实际策略采用及下一动作。 |
| B | 16任务原主指标NULL、强ordinary 16/16成功的原反例保持。 | 同信息/底座/总预算的adaptive ordinary、冻结Hepta和七Cell净收益、保持、校准。 |
| C | 真曲率诊断、QR条件窄界、完整祖先撤回/时效缺口定位及修复候选。 | 未来任务/跨dt/保持上的机制收益；可靠独立信用；Tool后续合法动作中的因果利用。 |
| D | 固定rank3内优化机制更清楚。 | 稀疏/容量/split-merge真实采用优于固定结构，计入全成本。 |
| E | 改进器比较合同和人工工程/数学改进继续。 | Hepta自身产生后代改进器，在新任务族、同初态及同总预算下提高改进效率。 |

Colab原allocation仍UNKNOWN并存在库存冲突，kernel执行0、owned=false；Kaggle仍403。没有重投原未知请求或更换账号绕过。原云确认cohort保留；可用HeptaRuntime运行端继续当前工程和有限数值实验。

### 23.7 新原件索引

| 编号 | 固定出处与精确边界 |
| --- | --- |
| V21 | `qualification-results/native-first-normal-chain-20261208-v1/`，实际job1a255e4191d-e37d-1c7de；根完整公开原件回收acdd5e8；原完整私有包仅在owner。 |
| V22 | `qualification-results/native-frozen-features-20261208/core-gate-v4/`、v5、v6；v6 job1a255f956f9-e37d-1c8f0，RESULT SHA c0991eb71f345b2288e0028fb17a546dabae7436176287caf63e8687cf07bfc0；CLI显式门job1a2560834a2-e37d-1c9a7尚未回读结果。 |
| V23 | `native-fresh-readout-chain-preparation-20261208-v2/READOUT-CAPACITY-AND-CONTINUATION.zh-CN.md`，根24ab9c6；热启动2b7ac34、完整V2771d7b4、Memory successor1ce8b2a均PRETEST。 |
| V24 | Tool a5a1ae1、fc28bc4、af42fae；readout f85ae86、5f88467；两线均尚未包含于已运行fe353a5的覆盖证据。 |
| V25 | `block_prediction_v1/QR_BOUND_RESULTS.zh-CN.md`、`QR_SENSITIVITY_AND_DESCENT.zh-CN.md`、`ROOT-CURVATURE-QR-ORIGINAL-AUDIT.json`；实际曲率job1a255c432ad-e37d-1c5cf，QR job1a255e31a0b-e37d-1c7ca；根8a4d73a。 |


## 二十四、2026-12-08 10:39（纽约）：第三次真实训练失败的实测根因、完整 v3 消费器与保护性优化

本节是继续研发中的新检查点。当前12月8日工作段约9小时43分；没有达到连续20小时，也没有把昨天的中断前工作拼入该时长。工作继续围绕实际阻断推进，没有创建按小时续研任务。新的源码通过、已有原件核验、真实数值运行和系统净收益仍分别记账。

### 24.1 正常入口已推进到真实参数更新，但完整链仍失败

上一节尚未取得的两项显式CLI解码测试已实际完成：同源fe353，2/2 PASS，命令14.883621196秒。默认core门仍保留645通过但缺CLI覆盖的FAILED原件；两个来源可以合起来说明覆盖补齐，不能重写原检查回执。[V26]

修复JSON解码后的第二次normal完成CREATE、真实Qwen特征及程序执行，在TRAIN的原Decision精确join失败。Ledger会把候选规范排序为abstain、left、right，原消费代码却用left、right、abstain做位置比较。6cb367e只修规范顺序，原支持集合、所选动作、概率、签名、完整ACK和时间限制均不变。独立实际回归1/1通过；原统计脚本只识别复数`tests run`而未识别`1 test run`，故原回执仍FAILED_OR_MISSING_COVERAGE。只读完整原日志核对补充1/1，0新测试，不改写旧失败。[V27]

第三次normal使用6cb367e、同原任务字节和预算、独立v3 namespace。首次MCP启动响应timeout，库存查询随后触及服务端条目上限。按工具的幂等请求契约，用原key、完整stdin、argv和cwd核对，返回新的已观察durable job `1a2564254fe-e37d-1ccce`、reused=false；这不是证明首次请求没发生，也不是找回某个旧job。原输出目录与执行目录的create-only门未变，未换身份重复科学执行。该已知job现已明确failed，原完整输出持久化。[V28]

第三次真实训练的实际记录如下：

| 项目 | 原件中的实际结果 |
| --- | --- |
| 整体测试命令 | 122.159384734秒，exit100，源码前后相同，135原文件共2,845,663B。 |
| 训练来源 | 1个真实已选择动作/结果行；当前新Dataset由真实Evaluator签发。 |
| 数值步骤 | 计划4步，已完成3次参数更新和3次下降检查；第4步入点ValidityWindow拒绝。 |
| 数值计时 | 315.214525毫秒；到数值开始的训练偏移59.360033820秒。 |
| 源与模型后置检查 | source_postcheck_error=null，model_postcheck_error=null；Dataset后置检查ValidityWindow。 |
| 输出/发布 | 没有完成readout返回；publication=null，没有进入冷恢复或下一任务。 |
| 已发生的工作 | 3,075次已记录参数标量更新，3,072次gradient乘加，7,168次logit乘加等；这些只是被记录的类别，不等于全部硬件FLOPs。 |

不能把这次记为0训练或0更新，也不能把3步更新称为完整fit通过。未返回的最后参数向量没有原完整候选文件，不能事后重算来冒充原始输出。

### 24.2 根因是身份捕获的位置，不是四步计算太慢

原`TRAINING-RUNTIME.json`记录：实际运行映像899,910,728B，经kernel `/proc/self/exe`打开的FD完整SHA捕获，耗时**58.629153226秒**。新Evaluator证明issued为1796743583355ms、expires为1796743643355ms；数值开始的真实protected time为1796743643056ms，仅剩**299毫秒**。第四步被拒绝与这些原件一致。ModelUpdate lease刚在1796743642912ms签发，仍在自己的60秒窗口内。[V28]

这个实测结果揭示了正常CLI链的具体架构代价：在短期Dataset证明签发后，才对约900MB调试可执行文件做完整身份捕获；前置开销几乎吃掉全部证明窗口。扩大训练步数、延长测试harness或增加GPU都不能修正这个顺序错误。

当前最窄修复是先完成实际执行映像的完整捕获，保留FD/PID/inode/metadata的不可外构造准备对象，再产生本次新Dataset证明。实际TRAIN入点仍核同一运行映像、当前owners和所有原窗口。旧PROGRAM签名经既有recorded provenance路径在原issued时刻核签名、再核当前信任/角色/撤回；不借此给旧签名恢复当前授权。新Replay与ModelUpdate仍由实际owner在当前新事务中产生。

这不延长TTL、不续训本次过期Dataset、不省略完整hash。58.629秒准备成本必须继续进入正常任务总账；将来如果常驻runtime避免每个CLI进程反复计算同一大映像，还须单独证明实际运行映像与原FD/身份保持一致，不能只凭路径名缓存。该修复正在实现，尚无修复版实际normal成功证据。

另外，ModelUse等待后的最后来源时间间隔已经在源码中修补：真实Registry的consumer回调前释放内部Mutex，最内层可再次读当前Memory/Replay/真实时钟；真实Learning writer/current cut保持到标量返回。它提供调用入点语义，不宣称计算全程授权不可撤销。已经返回的数值在后置失败时保留。新Rust源码仍PRETEST，不属于旧645/2/1门的通过范围。

### 24.3 ToolState：真实发布、超时边界和新的完整消费入口

原native Tool完整链的第一次child确实exit0：实际CPU0.105127787秒、wall0.109666063秒，初次完整返回18.841657884秒。五项Model/roles/Dataset/Artifact/Memory原postcheck均通过，根与gen2两次实际publication ACK，均不授其他权利。gen2完整payload为22,405B，SHA `9a2429551c286d96555b804bd6059b994591e591f3e28d7ea15f1f3cd639a773`。RESTORE-FREEZE成功，但没有第二worker启动/终态或完整CHAIN证据；整测试仍1 TIMEOUT、0 PASS、391 skipped。[V29]

完整公开archive现已实际下载并逐成员验证：1,007,630B，SHA `894880d88857d18bb8542f7ac30ca0e1d6b3ad63fb4ffea754da0c2dc49eb38d`，95 regular members含93原件；4个签名种子只留owner。此前通过完整原输出冗余恢复的root/request/proof，与本次下载的相应原件逐字相同。回收没有新worker、工具或样本。

根已实现并实际检查新的v3 consumer。它直接完整重算14来源、2窗口、6事实，保持24兼容双射；不把v3降成v2、不丢stage窗口或矛盾。任一上下文导致全局INCONSISTENT_UNKNOWN时保持HOLD，当前上下文也必须相容。每个当前步骤需新的source/request身份及原read intent；commit ACK不能代替最终真实读回。

纯规划机制检查12项通过，其中6项新检查、6项旧接口检查。独立13文件consumer另外4项通过，其中一个测试确实启动新的`-I -S -B`公共子进程。它消费原gen2而完整保留原10文件生产者代码摘要和历史Python运行时，不用当前运行时重写旧身份。每次完整恢复80次条件函数计算，常规规划再8次，均记账。[V30]

这里使用的当前任务前缀是明确合成的机制夹具，**0新工具任务、0新训练、0独立科学N**。因此已闭合的是v3状态格式与独立消费进程的接缝；尚未闭合的是普通native Tool owner的完整derived发布/祖先当前性/后续真实动作和收益。普通Artifact factory、完整proof/Memory正文join、真实root publisher及全祖先cold代码继续接入，新源码仍待真实Rust工程门。

### 24.4 GN与BCD实际比较：总目标改善仍允许保护项退化

同一8个K20起点、固定rank3、相同TRAIN和完整目标的GN/BCD实验已完成全部16终点。实际GN8次head fit、BCD48次fit，共56次；显式rank-SVD32、QR32、Cholesky8、三角求解16、新终点梯度16、目标计算96、检查点88。内部lstsq的LAPACK计算不能因为没有单列SVD调用就当作免费。[V31]

| HCSN起点（数据seed/模型seed） | GN J/K20 | BCD J/K20 |
| --- | ---: | ---: |
| 930823/860201 | 0.941173929 | 0.993103684 |
| 930823/860203 | 0.855692286 | 0.985381604 |
| 930827/860201 | 0.878093024 | 0.964578395 |
| 930827/860203 | 0.835035008 | 0.950420186 |

全部GN在第一alpha=1接受，总J确实下降，但H/930823/860203的family1/K20为1.07667929；H/930823/860203与H/930827/860203的mesh/K20分别为1.199455和2.127172。采用事后描述性的逐view×family与mesh联合保护条件，GN只有2/4满足，BCD为0/4；这不是重新设门把旧结果变成qualified。两族TRAIN对旧CV均4/4改善，也不能覆盖这些退化或未见任务风险。[V32]

同一组H成本在两种口径下排序相反：增量GN0.269373491秒、BCD0.531279308秒；将具名曲率缓存只计入GN、QR等共享成本按已冻规则计入后，GN2.247215076秒、BCD1.795483125秒。不能把“新增一次GN便宜”改写成“从头构造GN更便宜”。这些是明确已测区间，历史UNKNOWN、运输和未计时尾部仍未补成0。

完整25,090,846B/397成员档案在ROG，SHA `356369df58d4afd5e37bac25749b09485d362aafe4f57978197bd2e30db48b72`。根独立核对308索引JSON、8条链、88 manifest、3,872数组描述以及全部16终点、事件和费用公式。88 NPZ保留原端，未声称本地全部raw arrays已回读。独立核验读取开发中三个解释错误也已保留：把所有dtype当float、把事件投影与全原件直接比较、浮点相对下降换成代数等价却不同舍入的表达式；修正的是只读核验器，原数值运行未重放。[V33]

### 24.5 下一诊断与证明的实际边界

针对多目标保护已给出严格的一阶可行性条件：存在对所有保护风险严格下降的方向，当且仅当零不在对应梯度的凸包内。弱保护的锥约束子问题在正信赖域半径下，零解条件要用相应梯度锥。某项导数为零仍不能保证有限步不增，最简单反例是零点的平方函数。固定basis时受约束head子问题可为凸问题，但换basis会改变可行性；两rank3模型的凸混合通常最多升到rank6，不能免费作为保持rank3的修复。[V32]

已冻结的下一项只读诊断针对全部8个**原已保存GN方向**，不生成新方向、候选或future。完整读32原NPZ/48,806,968B验证身份，仅解码64原数组/21,996,992B；固定32个矩阵乘法、合计3,337,408个核心标量乘法，含已列单位与归约为3,466,640个标量乘法。旧TRAIN残差带监督信息，明确计入16,384次重复残差位置读取，不叫0-label计算。[V34]

单族风险导数必须包含完整约化残差Jacobian中的head重拟合及双线性残差项；总J的包络抵消不能直接用于单族风险。输出只比较起点近似raw slope和原有限终点变化，不能把旧QR的rho=0条件误差量当成新的风险导数证书。无新fit、无新分解、无future；实现/source pins正在审核，尚无本项数值输出。

### 24.6 云资源及A—E的下一步

最新同key只读观察job `1a256451709-e37d-1cd03` 已succeeded0、输出完整持久化。纽约10:28左右，Colab仍`ALLOCATION_NOT_OBSERVED_NO_RESUBMIT`、phase allocation_unknown、allocation尝试1、kernel0、owned=false；Kaggle仍HTTP403/PERMISSION_DENIED/kernels.get。原timeout与reused=false均保留，不能把一次未观察到allocation解释为它绝不可能发生。没有新allocation、kernel、换账号或重复科学cohort。[V35]

本地磁盘写满也被作为实际工程阻塞处理：保全未提交源码，只将本任务自己的工作树在逐文件SHA/模式核对后迁移，保留旧绝对路径与共享Git。没有删除别的任务或原失败证据。正在将固定整合源码和全部新元数据同步为Git检查点；源码checkpoint不是通过声明。

A的优先级是修正运行映像捕获时序，完成正常真实学习→发布→冷恢复→下一任务，然后接非零父参数gen3与真实策略使用。C同时推进完整Tool记忆的合法后续动作、PRED保护项诊断和独立VERIFY信用。B的强ordinary原反例保持，必须用新的同预算持续任务证据重做净收益判断。D要另外证明结构候选全成本净收益；E要由Hepta自己的后代改进器在新任务族提高改进效率。当前没有新增细胞种类、扩大规模或复杂生物机制的结果依据，也没有RSI完成结论。

### 24.7 新证据索引

| 编号 | 完整出处和状态 |
| --- | --- |
| V26 | `qualification-results/native-frozen-features-20261208/core-gate-v6/`及CLI显式门；root a65cf3f，CLI原RESULT SHA e5b150427969445ccc73a822e88df96e66aa471094b34c56e64e64bf39c5cb70。 |
| V27 | `native-frozen-features-20261208/canonical-order-v1/`；原回归job1a2561e60d8-e37d-1cb07，独立只读reconciliation job1a25620e55d-e37d-1cb21；root c5892aa。 |
| V28 | `qualification-results/native-third-normal-chain-20261208-v1/`：原gate RESULT SHA bd8b9badd534ce095fac28479af93c3c96bf77fa2f2d4deb4627ab2b010e8769；原RETURN SHA87bd986e8a056c86b449f04d2041400cdde99a8f4c20b7f03b50a21a3388abf7；runtime SHA5b3840e04cd02e12da164cd018efedd6c5b2147e3b41f1ff263ad0128850699e。 |
| V29 | `qualification-results/native-tool-state-owner-chain-v1/native-run-v1-diagnosis/`；实际Tool job1a2561427c9-e37d-1ca62；完整原archive经本地逐成员校验，未重跑worker。 |
| V30 | 新consumer源码38e28b8、21bfd78；`qualification-results/native-tool-v3-consumer-20261208-v1/`有完整第二测试命令stdout/stderr/RESULT；TEST.stderr SHA a44f5be2fd41eb5f864ff6ddd32c62b0f9fa8dd59b94efe601a6c91a0b543f21。 |
| V31 | `block_prediction_v1/GN_BCD_RESULTS.zh-CN.md`、`GN_BCD_COLLECTION.json`；原数值源cac92e1，实际ROG job1a25610cc24-e37d-1ca1d；完整cost修订bed38c9。 |
| V32 | `PROTECTED_TRAIN_DESCENT_PROOF.zh-CN.md`及`GN_PROTECTED_ENDPOINTS_POSTHOC.json`，bd73a65/dab90ab；纯证明/旧终点描述，非新qualification。 |
| V33 | 根66ce6c8；`qualification-results/native-continuation-audits-20261208-v1/GN-BCD-ORIGINAL-JSON-AUDIT.json`与独立脚本。 |
| V34 | dab90ab协议与e717783单次reader；`GN_DIRECTION_PROTECTION_INPUTS.json` SHA d17a35a109ba0846d2c2afddee20a3210061d426117533a2203d9d30ef20cc6d，数值尚未执行。 |
| V35 | a7bc657，`block_prediction_v1/cloud_observation_after_gn_v1/`；原完整stdout SHA98f4cbce7c5bd54683a1e01e07c8f29d05176b0025cbd72e95cda1d67683d7bb；私有邮箱输出只留原owner。 |


## 25．连续推进检查点：真实新任务、40格保护试验和持久学习生命周期（2026-12-08 11:52 纽约）

本节更新第24节中“原方向诊断尚未执行”“新任务只是合成夹具”的旧状态。当前连续工作段从12月8日00:56纽约开始，至本节约10小时56分；12月7日至8日之间的中断不计入连续时间，**尚未完成20小时**。没有创建每小时续研任务。A—E仍按各自证据验收，当前工作继续，不能宣称所有blocker闭合。

### 25.1 完整原native gen2已真正用于一个新五步工具任务

在新建SQLite环境中，目标是将17变成34。源码35a10925冻结后，五个独立冷Python消费者依次完成read、stage、read、commit、read。五次真实工具请求有不同请求/来源身份；两次写入都使用expected_version=0，stage_revision从0到1再到2；最后一次新read确认value=34、version=1、stage_revision=2、无待提交stage，才返回STOP。没有用commit ACK代替目标读回。[V36]

每次消费者完整读取同一22,405B的原native gen2，SHA `9a2429551c286d96555b804bd6059b994591e591f3e28d7ea15f1f3cd639a773`。原14来源、2窗口、10文件生产者身份不变；13文件独立消费者用`-I -S -B`启动。9项工程门全部PASS，0重试、0额外工具、0新拟合、0神经前向。owner子树完整wall为0.457303053秒、OS CPU为0.378436秒；内部wall与CPU计时覆盖范围不同，不能相加。已明确列出的派生/规划计算合计520项，也不是全部FLOPs。

完整公开archive为238,108B、114成员，SHA `fdcfebe3d9a41bcee90fd955b6dec4edbcdf4354eb0e1d3316674288e00c8f64`。根独立核验113份公开原文件857,415B的全部SHA，并逐项核对5次请求、owner原返回、子进程、输入输出身份、状态版本与最后读回。私有world.sqlite留在owner端。核验没有重跑任务。第一次独立审计曾误把带文件换行的DECISION文件当成无换行canonical JSON的前缀摘要输入；已按原合同修正核验器，未改原件。

这是已发生的新环境任务，但其公开映射是固定设计，原学习内容可能与新任务重复；不是新的随机语义cohort。**科学N新增0、native_authority=false、NO_ADOPTION、qualified risk为空**。它闭合完整v3记忆格式→独立冷消费者→真实动作→最终读回这一工程接缝，尚不证明普通原生ACT授权闭环、保持或B级净收益。

### 25.2 原GN方向诊断和固定40格试探都已完成

原方向只读诊断先完成全部8个原GN方向，读取32原NPZ/48,806,968B并解码64数组/21,996,992B。32矩阵乘法的核心标量乘法3,337,408，其他明确列出的单位/归约乘法129,232；无新方向、曲率、拟合或future。原始斜率与原有限步终点并不等价：一个H起点mesh raw slope为正；另一个H起点五项保护raw slope都负，但旧alpha=1的mesh仍上升112.717%。微小缓存差异不能升级成严格导数证书。[V37]

随后在全部8个原K20起点上，使用各自原已保存的GN方向，预先冻结alpha=0.5、0.25、0.125、0.0625、0.03125。每次从同一个原起点独立开始，不从前一次试探接续，也不跳过普通模型。联合门要求原完整J严格降低、满足固定Armijo，并且四个view×family风险和weighted mesh全部不高于旧/重建基线的较小值；保护项正容差为0。五格全部完成后，只取最大的通过alpha，不按事后最优mesh挑结果。[V38]

| 原K20起点 | 通过/试探 | 选择 | 原J→选择/保持J | 关键结论 |
| --- | ---: | ---: | --- | --- |
| H 930823/860201 | 5/5 | 0.5 | 0.000936475522020→0.000903875977742 | J降低3.4811%，mesh降低8.4386%。 |
| H 930823/860203 | 0/5 | HOLD | 0.000706892550213→原点 | 五次均仅因mesh增加而拒绝。 |
| H 930827/860201 | 5/5 | 0.5 | 0.00116974328822→0.00108499836675 | J降低7.2447%，mesh降低27.7197%。 |
| H 930827/860203 | 5/5 | 0.5 | 0.000888789915978→0.000794708800805 | J降低10.5853%，mesh降低9.3901%。 |
| 普通模型四个相同seed起点 | 0/20 | 全部HOLD | 各自原点 | 保留全部保护拒绝与绝对质量，不把通过率当一般能力。 |

40/40实际head拟合全部完成，40次rank SVD、40次QR、88次目标计算；40次均通过J/Armijo门，但只有15次通过完整联合门，25次拒绝、0数值中止，最后得到3个研究候选。拒绝计算完整收费，具名predictive fits从792增加到832，block fits从384增加到424。旧未知执行、旧K3缺计时以及旧600个UNRESOLVED曲率项仍保持原状态。

H/930823/860203五个mesh增加分别为约1.3055e-7、4.9262e-8、1.7539e-8、6.4338e-9、2.5487e-9，已在最小alpha仍拒绝，因此下一步应改方向的约束构造，不能在本轮之后继续临时缩步直至过门。普通模型某项增量只有9.0323e-15；它触发预先冻结的零容差门，但不是统计显著的能力损害。

绝对质量必须保留：第一个已通过H候选的L族风险为4.9609088e-5，而对应普通模型是2.6367365e-5，H/O约1.881458。其余三组L比值约0.913202、0.805069、0.216607；四组N比值约0.155864、0.136605、0.118142、0.083198。H相对自身改善与H普遍超越普通模型是两个不同命题，现有数据不支持后者。[V39]

### 25.3 成本、完整原件与独立核验

本次数值wrapper wall1.296588542秒，driver含summary wall1.161637048秒、CPU0.859005428秒；40次trial的已列wall0.096512831秒，未含checkpoint。归档wall1.228585037秒，已列旁路准备/核验wall0.766467031秒；各口径有重叠，不能直接全加。原缓存、旧搜索、全部失败均保留。按预先声明的共享成本1/8分摊，包含已有具名上游和新归档/旁路的条件wall，H约4.960629653秒、普通约4.963743836秒；这是有限账目范围内的分摊，不是全项目总时间或同算力证明。

完整原archive在ROG，为28,725,123B/270成员，SHA `f3869432f9e5f2cecc3e16e207aeb9cd271d728b7b692cb2daf538f6e9b219a1`。56个checkpoint共3,568个数组、29,425,504B原数组内容，远端归档器逐NPY header、原字节及SHA核过。其余215个metadata文件5,268,509B已回收；根又独立核验全部SHA、269项完整index覆盖、40个联合门、全部选择、绝对风险及成本，结果PASS，0NPZ读取、0数值重跑。[V39]

第一次本地独立审计的rejection列表顺序与原报告顺序不同，修正为完整唯一集合比较后通过；原门、顺序原件和全部数值没有修改。最终metadata/scalar核验wall0.110868659秒、CPU0.110868359秒。它属于证据核验成本，不是第二次数值复现。

### 25.4 下一方向方法：五项保护从起点全部active

每项上界就是原点的对应风险，所以五项保护在起点全部active，不能只投影掉本轮唯一违反的mesh。新的纯推导使用原完整约化残差Jacobian，包括读出随basis变化的双线性残差项；对J、四个族/view风险、mesh共六项都求完整梯度。按原正baseline换相对单位，只改变提案的量纲，保留原完整J与保护界。

用原保存的Cholesky因子L定义提案度量LLᵀ，将六梯度变换后求凸包最小范数。精确算术下，非零最小点给共同严格下降方向；零最小点只排除“所有六项都严格下降”，并不排除“J下降、保护非增”的弱可行方向，更不排除非线性或全局改进。固定枚举63个非空支持；最小正表示的仿射独立性保证至少一个正确支持的KKT非奇异，不能把机器rank失败当成不可行性证明。[V40]

源码阶段正在固定所有原件pins、机器门、失败持久化和预算。拟议四个核心收缩八点共20,024,448个标量乘法、最多56个75维三角向量解、504个小KKT解；其他Gram、残差、映射、编码/写入和失败成本都另列。63个支持搜索本身是监督目标相关内部搜索，不能叫免费。**本节时点新共同方向仍0执行、0新拟合**；即使raw六斜率全负，也必须另外通过原有限步J与五项保护门。人工完成的这项数学改进不算Hepta自己的RSI。

### 25.5 原生完整学习仍在推进，当前工程门不能用旧PASS替代

三次已观察普通任务的原件都已完整回收。第二次公开archive356,354B/120成员，SHA `e269f252ab0318c56edd0a4dfac37d4446c207b5bb657511d63539711ff69577`；第三次419,609B/131成员，SHA `26bb7659672ced86c2d7134ab102d80fb201597f9fa42f26e5785bf2568c2d2c`。各自119/130份公开文件逐SHA通过，5个私有种子只在owner。三次合计已观察6次Qwen、939 tokens；此数不覆盖全项目或原UNKNOWN。

第三次实际3步参数更新后过期的根因已定位到899,910,728B运行映像哈希消耗58.629153226秒。修复将大哈希前置到新Dataset签发前，保留同进程FD和元数据再检查，生产60s窗口不变。整合编译随后分别发现lease wrapper、测试Box error、真实Tool owner转换/managed Ref借用错误；v2/v3/v4分别在700.902415317、602.250907412、65.647537662秒后exit101，0测试执行，原完整stderr全部保留。[V41]

当前v5冻结源码`1f24adc326edf6d372296a93518bea0592fce5d7`、job `1a25684cc8b-e37d-1d223`，最后已观察仍RUNNING。采用同一预热隔离路径；原6cb路径和失败证据不变。通过前不宣称新源码通过旧645/2/1测试，也不启动第四次普通任务。

Tool批接收已写到19个公开body、2个实际Memory/Replay grant的机制测试，含完整逐SourceDraft citation、原metadata commitment、cold read和撤首batch后整体拒绝。它仍PRETEST，0实际执行。旧已派生单grant祖先不能被新batch重新包装以洗掉撤回关系；body数、grant数、有效信息与科学N分别计数。

gen3读出线已补齐完整父参数warmstart、真实累计数据、新source session、两Model权限、原件codec、same-owner publication和三代完整cold read源码，仍PRETEST。两代历史及新数据都必须实际可用；任一前后置失败保留原返回与已发生成本。下一步先完成普通gen2完整链，再让新gen3对新任务输入产生可核验的数值影响，不能只报告模型文件已落盘。

### 25.6 新发现的架构blocker：永久知识与短时使用授权不能混为一体

当前research factory的一些namespace、Memory issuer、CURRENT和ancestor manifests都绑定原enrollment的到期时间；Tool initializer的Memory.valid_to与Replay.expires又同为90秒，逐代精确grant闭包要求旧祖先继续current。这样即使payload永久保存，旧根或原Memory到期后也可能永久HOLD，短时间内的gen2/gen3冷恢复并不能证明跨会话持续学习。

需要正式分开四种语义：不可变历史provenance、持久知识可用性、每次使用的新短期权限、所有祖先数据的撤回传播。历史证明可以保持不变，但当前实际owner仍必须独立许可本次使用；新签名也不能复活过期或撤回的旧权限。正在逐API核查已有strict successor/当前证明能覆盖哪些转换，以及缺少哪些持久知识契约。当前只做设计和源码证据分析，不延长旧TTL、不换新root规避、不重新包装旧来源。这个问题将直接决定framework是否适合真正的连续发育系统。

### 25.7 证据索引与未闭合项

| 编号 | 证据 |
| --- | --- |
| V36 | `qualification-results/full-v3-actual-current-task-20261208-v1/`，根c9de21483；实际ROG job1a2566b6c3a-e37d-1d02d，PLAN SHAfbef7704f216b7365140ad359454130a5a99f9eacf3ad154d555cede4c5e61a1。 |
| V37 | `block_prediction_v1/GN_PROTECTION_COLLECTION.json`及`qualification-results/ROOT_GN_PROTECTION_METADATA_AUDIT.json`；实际job1a25654853c-e37d-1ce74。 |
| V38 | `JOINT_FINITE_STEP_PROTOCOL.zh-CN.md`、冻结源a447d16a797664da7d44794ac6a33d90b0a4e3a0；实际job1a256768ad8-e37d-1d136，固定8×5一次运行。 |
| V39 | `JOINT_STEP_RESULTS.zh-CN.md`与`JOINT_STEP_COLLECTION.json` SHAcd9d3709678d1ae9bfd007bf45a141650bfc05d60c3be1527283a1751bec9cc5；根`ROOT_JOINT_STEP_METADATA_AUDIT_20261208.json`及独立脚本3d1c4b5f1；整链已合到0c05b58f5737781eea998f9e08dd21271ac94e55。 |
| V40 | `COMMON_PROTECTION_DIRECTION_PROOF.zh-CN.md`，原ca9450be8、根0c05b58f5；纯推导，尚无共同方向数值执行。 |
| V41 | `qualification-results/native-integrated-gates-20261208/v2/`至`v5/`及第二/第三normal完整archive；v5活动状态不是PASS。 |

A尚缺普通真实训练完整采用和下一任务数值收益；B尚无相对强ordinary的同总预算持续任务净收益；C仍缺保持、校准、未知时间/任务和独立VERIFY信用；D尚无结构发育全成本优势；E尚无Hepta自身后代改进器跨新任务提高改进效率。Colab/Kaggle原已观察阻断继续保留，没有以新身份重复提交科学任务；已批准的小型CPU工作只在云不可用情况下完成。研发继续围绕这些缺口推进。

## 二十六、13:35 检查点：真实有限步收益、原生短窗口修复和持续知识接口

本节截至2026年12月8日13:35纽约时间。此前各节的活动状态保留为历史记录；本节更新其终态与后继。当前连续研发段自00:56开始，约12小时39分，尚未达到20小时。没有创建每小时续研任务，没有用长时间空跑代替研发。

### 26.1 五类原生失败已定位，新短窗口回归实际通过

v5固定源1f24adc326edf6d372296a93518bea0592fce5d7的完整门实际结束：1147项中1142通过、5失败、38 skipped。其中三个是撤回修订号预期错误，一个是真实Tool路径递归取得同一个learning writer锁，一个是trust窗口测试把leaf的结构有效性与完整trust链当前有效性混淆。逐项修复后，v6固定源c1123042的670项中669通过、1失败；新源码不能继承旧源码的测试通过状态。[V42]

v6唯一失败发生在真实Tool角色期限测试：freeze耗6.080551356秒，Observer原始有效窗只有5000毫秒，操作完成后角色期限已过。原签名确实返回，原签名、载荷及归档和后置失败已分别保留；Memory和Artifact/Dataset后置检查通过。这个错误不等于源被撤回，也不能靠扩大TTL消除。[V43]

新源ea53b42d2将新签名的issuance时间采样移到实际签名前的正确位置，并删去跨越纯不可变比较/JSON处理的两处重复前检查。真实来源检查、held-writer签名路径、完整末端校验和原5000毫秒窗口继续保留，已有签名没有重签或续期。v7原job `1a256dd2ce4-e37d-1d754`的单项实际回归已经1/1通过；下一轮494项核心门仍在运行，CLI两项和build/fix/fmt尚未完成。针对性回归wall747.190925848秒包含编译；nextest实际测试阶段15.218秒在其中，不能相加。[V44]

第四次正常任务入口仍是PREPARED_NOT_EXECUTED。其实际二进制必须经过这一源码的核心门、显式CLI门和完整build后再固定SHA；准备好的驱动将以同一个保留FD启动CREATE→PROGRAM→TRAIN→COLD→NEXT五条命令。前面三次普通失败、6次已知Qwen forward、939 tokens、第三次实际3个参数更新全部继续计费；未知请求保持未知。第四次原方案的NEXT仍是数值shadow检查，不能仅凭新dot输出改变就认定已完成行为采用。

### 26.2 六约束共同方向：8个机器提案不等于8个严格证书

原GN网格中一个H点因mesh约束全拒绝后，本轮没有临时追加更小步长。新方法在同一8个K20原点上构造完整J、四个view×family风险及weighted mesh的六个梯度，使用固定的有界KKT支持枚举寻找共同下降方向。全部504个支持返回完整保存：149通过机器门、355因负λ拒绝，8点均得到近似共同下降提案；56个三角解和528个checkpoint也计入成本。[V45]

所有48项原始/相对斜率都小于零，但这仍是浮点近似、固定缓存和已公开TRAIN上的结论。方向诊断没有新拟合、没有有限α试探、没有新teacher或future，更没有精确区间导数证书。普通模型的J斜率尤其小，因此一阶负值不足以约束有限步余项。完整原归档28,263,573字节、2693成员；2166份metadata已逐SHA恢复，根独立再审504支持、528检查点引用与112组原FP64小数组，0新梯度、0新fit。[V45]

### 26.3 固定40格真实实验：17通过，23拒绝，绝对基线仍限制结论

共同方向随后只执行预先冻结的α={0.5,0.25,0.125,0.0625,0.03125}，八个起点各五格。每格从同一原起点开始，使用原QR和head重拟合规则；全部40格返回后，只取最大的联合通过α。完整J必须严格低于旧/重建基线并满足固定Armijo；四个风险与mesh都不能高于两基线的较小值，正容差为零。原job `1a256d936d3-e37d-1d72a`一次完成40个实际A/C fit、40次QR、40次显式rank-SVD和88次完整评价，0数值中止、0重试。[V46]

| H原点 | 选择α | 选择后L / 原ordinary L | 选择后N / 原ordinary N | 解释 |
| --- | ---: | ---: | ---: | --- |
| 930823/860201 | 0.5 | 1.580021112245119 | 0.14600839836620577 | 对自身通过联合保护，但L仍显著高于普通基线原值。 |
| 930823/860203 | 0.125 | 0.9037973338942233 | 0.12451529297926026 | 原GN五格mesh冲突在新固定方向上得到一个有限候选；更大的两格提高L而拒绝。 |
| 930827/860201 | 0.5 | 0.7771314851371934 | 0.10554027066760256 | 本TRAIN有限格通过，未检验新任务保持。 |
| 930827/860203 | 0.25 | 0.23226531624747626 | 0.08086590418047761 | α=.5仍因mesh拒绝，保留其成本和原值。 |

合计17格PASS、23格REJECT，最终四个H有研究候选，四个ordinary全部HOLD。ordinary的20格中19格J实际上升；唯一J下降格是930827/860203的α=.03125，降幅约5.3745e−10，却仍因两项L风险和mesh拒绝。另一个普通点最小格的J增量只有1.5877e−13，按预先冻结的零正容差门拒绝；这个事实不能解释成统计显著退化、精确导数符号证书或Pareto不可行证明。

这轮解释了一个具体的方法论问题：共同负一阶斜率与有限步通过之间仍隔着非线性、QR曲线、head消元、近似导数和浮点余项。用已保存数值定义R(α)=实际变化−α×近似斜率，只能做已观察余项诊断；未经导数认证，R/α²不是可直接宣称的真实Hessian。不得在看完这40格后继续缩α直到所有门通过。

已知predictive fits从832增至872，block fits从424增至464。504次目标相关KKT与全部上游缓存、旧搜索、失败拟合继续收费，旧600个UNRESOLVED与旧UNKNOWN未归零。数值wrapper wall3.627836356秒，child CPU1.054967秒；driver wall3.398126083秒/CPU0.954460364秒是其内部范围。方向生成与有限格的driver wall合计约10.019520659秒，还没有包括原曲率/QR缓存、归档和运输，不能把“同40 fit”说成同总预算。

完整新归档29,048,571字节、284成员，SHA `a06dbd9dc13484cfdcdcccf2e256d5640f7d4e17fb233567e45d675f4ef7f1d6`。56个checkpoint共3592个数组、29,431,648原数组字节在ROG逐header/shape/dtype/raw SHA核验。本地229份metadata、7,288,950字节全部恢复；根独立重算40个标量门、最大α选择和绝对基线比，结果PASS，0NPZ读取、0数值重跑。[V47]

**这轮更新的对象是冻结原生特征后的K20低秩readout。原生HCSN state/kernel没有因此学习，任意Δt稳定、旧能力保持和未见任务收益也没有因此获得证明。** 后续应转到实际状态转移参数的可证伪假说，并保留强ordinary非线性对照、积分器sham和完整carry状态，不能用更多读出网格替代这个缺口。

### 26.4 行为改变、记忆保持和新信息分别需要真实验收

新的隔离集成树截至6e6637ba9合入：完整父参数gen3训练/codec/发布/cold接口、Tool批次初始化和Continue、真实learned Decision及μ/ACK、专用FinalUse issuer、H/A retention存储原语和Registry双权限fence。它们是分阶段源码实现，仍PRETEST，没有用旧ea53测试为新代码背书。

行为测量现在明确保存两种分布：同一缓存公开特征下原常数头的预定分布，以及新读出按同一规则得到的分布。排序未变时TV=0；排序反转时TV=.5；同一个原u32落在两分布同侧时，实际动作仍可能相同。记录使用同一个原随机字，没有另抽一次，也没有多跑原模型；额外标量和归档仍计成本。因此“参数变化”“分布变化”“这次动作变化”“任务效用改善”是四个分别可失败的观测，不能互相替代。

Tool当前旧19个body依然只确定原有四个映射，剩余四个映射的24种排列全部兼容，信息状态是24→24。新的协议冻结三个不同未知ID的probe，按24→6→2→1识别，再在真实环境执行五步任务。强ordinary如果获得相同公开先验和这三个probe，同样可以完成识别；这首先验证新信息与持续状态管线，不能独立证明七Cell收益。

Memory新原语在真实BEGIN IMMEDIATE中复核当时current Replay、完整旧policy全部行、Memory和citation原字节及recorded_at，再写入不可变历史H与独立可用性A。commit原返回、准备值和源后置检查分别保留。cold inspection可读取跨过旧短期限的历史，但仍检查旧policy/head和撤回变化，返回仅为历史数据；没有发出U或当前使用权。新的显式Host retention权限、Pending→SQL ACK→CURRENT以及下一次真实U消费仍需接通。跨namespace/root的持续授权目前仍HOLD，新lease不能复活旧失效凭证。

### 26.5 最新神经科学支持哪些具体转化

2026年9月2日Nature论文《Connectome analysis of a cerebellum-like circuit for sensory prediction》结合电鱼ELL连接组、模型和在体记录，支持多处可塑性、特定抑制/去抑制通路、精确回返连接在预测与学习中的作用。其可转化点是将预测、教学信号与可塑性通路作为可独立干预的机制，而不是把生物细胞名称直接映射成七个软件类；该工作没有证明七角色数量最优或通用RSI。[N26a]

2026年3月19日Nature Communications的iTDS工作用慢速输出反馈调节塑性，并在16类任务/配置上报告学习和稳健性结果。论文也报告参数过强会不稳定或损害泛化。因此Hepta若引入慢巩固或教学反馈，必须冻结反馈强度/时间尺度的选择预算，加入相同记忆和计算量的EMA/正则化对照，并把学得快、参数有界、旧任务保持和新任务泛化分开测量，不能只加一个“慢细胞”就推断收益。[N26b]

2026年10月20日arXiv预印本《Auditing the Product, Not the Recursion》审查了RSI相关评估中“最终产物更好”和“改进过程自身变好”的混淆。这是一篇研究审计预印本，不是Hepta可行性定理。对本项目的直接约束是：比较父/子改进器时，目标系统初态、信息和全部预算必须匹配，且评估新任务族；人类或本助手写的新优化程序不能计为Hepta自行改进了改进器。[N26c]

### 26.6 七类角色的下一项具体闭合标准

| 角色 | 当前最近的具体工作 | 下一个可以判成已闭合的结果 |
| --- | --- | --- |
| PERC 感知编码 | 完整公开body、来源和时间进入typed观察；三probe协议已封。 | 实际新信息收窄兼容状态；在噪声/缺失场景校准误差和任务损失优于同信息强基线，计入encoder成本。 |
| MEM 记忆关联 | H/A原语和双权限fence已写；普通Tool batch/Continue已集成。 | 一次真实跨短Replay窗保存→cold→新授权U→下一任务成功，原撤回依赖仍有效；另验旧任务保持。 |
| PRED 预测模拟 | common有限更新40格完成；原生时间尺度κ假说正在源定位。 | 真正改变native state参数且完整carry，分别通过时间网格一致性、保持和封存新任务，强ordinary同预算。 |
| DEC 决策协调 | 新读出→完整μ→单原u32→精确Decision/ACK代码已集成。 | 普通入口实际按新分布选left或right，保留原μ、同word比较和无效后置返回，再取得独立Outcome。 |
| ACT 动作生成 | 预启动固定worker、末端单次短消息释放正在接真实FinalUse。 | 真实source/ModelUse/FinalUse入点均当前；原PID终态、子孙静止和最终环境回读有原件；未知保持未知。 |
| VERIFY 验证元认知 | 已有独立环境/程序观测，正在接learned domain的完整join。 | 对真实模型/行为候选提供独立信用；拒绝自证、同源模型相关误差和测试选择污染；成本含所有拒绝。 |
| LEARN 学习发育 | gen3完整父状态与累计Dataset接口、真实学习后行为竖切。 | 正常任务→训练→发布→cold→新任务实际使用；随后结构候选和Hepta自生改进器各自通过D/E的独立门。 |

框架需要继续改进这几处具体接口：历史与当前权限分离、可恢复可学习状态与短期许可分离、实际行为和独立信用联结、完整预算与失败原件账本。暂时没有证据支持推倒现有owner/ledger/runtime重写整个项目，也没有证据支持现有源码已经完成高度仿生RSI。角色数保持七类作为工程分工；实际计算类型和实例数应由这些可重复实验决定。

### 26.7 新证据索引

| 编号 | 原件或一手来源 |
| --- | --- |
| V42 | `qualification-results/native-integrated-gates-20261208/v5/`；实际1147项原返回/完整stderr与修复记录。 |
| V43 | `qualification-results/native-integrated-gates-20261208/v6/`，完整506,307B stderr SHA3a374a64769baef6ce6368610dfd05956079e82b29bff6fe395743c25cfbdfea；`TOOL-ORIGINAL-FREEZE.json`。 |
| V44 | `qualification-results/native-integrated-gates-20261208/v7/TARGET-RETURN.json`，461B SHA4ee1fdf365efbecdb3a2795ad05df504916e49d4fe5085235bbfae37238f8961；源ea53b42d2。 |
| V45 | `block_prediction_v1/COMMON_PROTECTION_RESULTS.zh-CN.md`、`COMMON_PROTECTION_COMPLETE_COST.json`与根`qualification-results/common-protection-original-audit-20261208.json`。 |
| V46 | `block_prediction_v1/COMMON_STEP_PROTOCOL.zh-CN.md`、冻结源cefc098330bd2ba0c09fda65053cf9eebaeffe23、`COMMON_STEP_RESULTS.zh-CN.md`与`COMMON_STEP_COMPLETE_COST.json`；报告原edcc499b0、根be9aa0fb6。 |
| V47 | `qualification-results/common-joint-finite-steps-20261208-v1/ROOT-INDEPENDENT-AUDIT.json`及原common_step_evidence_v1完整metadata/index。 |
| N26a | Perks等，Nature，2026-09-02，doi[10.1038/s41586-026-10690-6](https://doi.org/10.1038/s41586-026-10690-6)；[完整作者稿](https://pmc.ncbi.nlm.nih.gov/articles/PMC13784113/)，2026-11-20公开。 |
| N26b | Pilzak、Pennington、Thivierge，Nature Communications 17:4164，2026-03-19，doi[10.1038/s41467-026-70920-3](https://www.nature.com/articles/s41467-026-70920-3)。 |
| N26c | Chen、Zhu、Zheng，2026-10-20预印本，[arXiv:2610.27610](https://arxiv.org/html/2610.27610v1)。 |


## 27．2026-12-08 14:43纽约时间：真实普通闭环、逐位数值复核和剩余接缝

本次连续工作从12月8日00:56纽约时间开始，此检查点约13小时47分，尚未20小时。12月7日的前一段与本段之间存在中断，不相加。研发继续；没有建立每小时续研任务。此处更新实际结果，不将新源码、待执行协议或工程测试计为科学样本。

### 27.1 第四次普通入口已实际完成五条命令

原生源码`ea53b42d2a323f399a8ac65b45a9e23bf3acd3e1`的V7门实际完成：针对性测试1项、核心494项、显式CLI 2项，均通过。这是497次测试执行、496个唯一测试；针对性测试在核心中重复。此前V6的176项ledger结果没有冒充本轮重新执行。随后实际build/fix/fmt均成功，fix/fmt之后0次测试；实际编译源与13个后续格式化文件分别保留。[V48]

同一个保留的真实可执行文件FD完成CREATE→PROGRAM→TRAIN→COLD→NEXT-PROGRAM。二进制909,178,824字节，完整SHA为`4509a6c17e9fe6b9a28aa14af38854fffaf2738bc46f83bd8ee3691776beeb88`。五命令都观察到原始终态0，无自动重试、超时或取消。总驱动247.607956572秒；各命令如下。[V49]

| 实际命令 | 墙钟秒 | 已发生的结果 |
| --- | ---: | --- |
| CREATE | 0.699251390 | 新namespace与原持有者建立。 |
| PROGRAM | 49.633035962 | 两次冻结Qwen前向，执行一次真实程序，得到独立结果与原来源。 |
| TRAIN | 107.570710744 | 1个实际选择样本、4次参数更新、根与后代Artifact ACK。 |
| COLD | 0.133697890 | 完整数值参数和原测量恢复，0次重训。 |
| NEXT-PROGRAM | 78.536995795 | 新source session与当前模型消费，2次读出dot；实际程序完成目标。 |
| 五命令合计 | 236.573691781 | 诊断子区间不重复相加。 |

本轮4次实际Qwen前向共629个prompt token。前三次失败尝试的6次前向、939个token仍保留；这四次已观察尝试合计10次前向、1568个token，不是整个项目的总成本。原UNKNOWN和其它实验仍独立记账。本轮两候选的新uncalibrated goal-error读数为0.0474771712664022与0.04771109273815245，原常数读数均为0.5。`qualified_upper_risk`仍为空，selector仍固定，因此结果是当前shadow机制通过，**不是实际learned动作采用或系统净收益**。[V49]

### 27.2 四步梯度与完整参数已独立复算；单样本限制也已明确

本轮实际数值部分550,673,264纳秒；4096次梯度MAC、10240次logit MAC。原生返回的BCE由0.6931471805599453降至0.048207823590594126；带正则目标序列为0.6931471805599453、0.12804825251682259、0.08225699002524582、0.06173629889868722、0.049927356202773006。[V50]

根端用完整原始FP32特征、3073个完整FP64数值字段、4个原参数步骤进行独立标量重构。1025个学习参数和14个派生测量值均与实际原件逐位相同，最大绝对差均为0。首个审计尝试错误地期待V5才新增的STATUS字段，已保留失败；修复仅改为使用已独立pin的完整INDEX，未更改原件。两次审计合计8次原步骤重构，0次新native训练、0次模型或程序调用，不加入科学N。[V50]

这一结果的数学范围可以精确说明。令归一化特征加偏置为`a=[x/32;1]`，目标为成功样本对应的`y=0`，目标函数为

\[
F(\theta)=\log(1+\exp(\theta^T a))+\frac{\lambda}{2}\|\theta\|^2.
\]

由`0≤σ(z)(1−σ(z))≤1/4`，其Hessian上界为`β=||a||²/4+λ`。本次`||a||²=26.31024194010124`、`λ=.01`、`β=6.5875604850253096`，步长`min(.25,1/β)=.15180126273954933`。在精确实数算术中，该步长满足标准光滑下降不等式；原FP64的四个下降差值均为正。**这仍不是区间算术证书或泛化证明。**

更关键的是：从零开始，单个`y=0`样本的每一步梯度都在`a`的张成空间，故`θ_t=−c_t a`。原件得到`c_4=.11432936343853846`，完整权重对该关系的最大FP64残差为`5.551115123125783e−17`。所以本轮只在一个特征方向上拟合了一次成功；它不能识别独立的程序错误特征，也不能仅凭新读数较小就声称风险校准。后续必须引入正负结果、独立任务与旧能力保持对照。[V50]

成本也暴露出具体工程瓶颈：TRAIN的运行映像核验95.841175701秒，占该命令约89.1%，数值更新约0.51%。源码显示它确实从`/proc/self/exe`持有的原FD完整哈希实际映像；没有用声明的版本号替代。优化应首先测量这条路径和构建配置的开销，同时保持实际映像绑定，不能通过省略核验或只报数值时间制造系统收益。[V49]

### 27.3 新源码与V8真实准备正在推进

根已独立审阅并整合learned Decision/μ、一个原u32、真实Decision ACK、同Registry的Memory/ModelUse联合边界、独立FinalUse、65字节单次释放、原PID/进程组终态以及独立Observer/reception。还修补了实际root enrollment签名返回后、归档失败时可能丢原返回的问题。新learned命令的具体五命令driver已写，使用新namespace、原任务和预算，当前未执行，gate与binary pin只接受后续真实返回。[V51]

Memory现有新代码建立完整H/A/U路径：原当前Replay在有效期内保留为历史H，独立A floor记录实际SQL ACK；跨旧窗口后，只有新的短期U与原Memory/A许可在同一真实Registry的三角色边界通过，才可在实际BEGIN IMMEDIATE中读取原正文。它仍核完整旧policy历史、Memory head、citation与撤回。普通CLI新增显式Retain/Read，两种操作不会建立新根、重新执行历史任务或授予ModelUpdate/ACT。完整12秒旧Replay到期、冷开、新短U、撤回零callback测试已列入本轮实际测试清单，**尚未运行通过**。[V51]

这一读取能力不等于历史学习权限：U返回原正文，不自动变成旧CURRENT Replay；已有Artifact的失效祖先仍不可借新U重生。新learned Outcome也有独立origin，目前不会自动进入仅接收原fixed μ=1来源的gen3 decoder。这两处是下一条真实持续学习闭环的明确接缝，仍开放。[V51]

V8原生目标源码冻结为`702ab4c48c3891a45ad4c3fbbe121ca5ee322b8f`。230个精确Git文件、3,423,685源字节，五份阶段脚本全部独立核对；压缩包1,028,480字节、SHA`7c97bc700b490e3ccff867ddeb9cb568bceb0604dde3bcb21ca80e6cb2343f4e`。真实SOURCE→BAZEL作业已启动：旧完整二进制保存成功，真实`bazel mod deps --lockfile_mode=update`正在运行。测试尚未开始；实际锁字节回收进Git后，才冻结四crate/CLI/唯一held fixture清单。新门不能引用旧V7的PASS。34个core与6个CLI名字只是必测锚点，总执行数由实际nextest catalog确定。[V52]

### 27.4 状态学习的下一实验边界

已独立收回原12个冷状态：2模型种子×HCSN/tanh/ordinary-linear×2时间网格，原tanh状态确实存在，原先“缺失”的疑问已撤回。旧8个full-state读出头的源、264个原数组描述、原TRAIN绑定与对应冷状态已核对；它们仍须执行期逐位复现RMS与预测，才可记为8次有效缓存复用。目前缓存命中计数仍为0。

新κ假说缩放HCSN激活/失活速率，并对普通线性与tanh的全部时间常数作对应`τ/κ`变换；固定不应期、输入周期、连接与已学R，完整携带快状态、慢状态、延迟队列及旧eligibility。旧内核、κ=1新内核sham、κ=.8与κ=1.25分开比较；候选使用同一冻结sham头，不重拟合候选以掩盖状态机制。条件梯度的新κ轴从完整切点取零，有限差分固定θ=0±10⁻⁴，不在域端点越界扰动。

正的概率传播可以证明给定步进算子的概率域保持，不能推出闭环反馈整体收缩。普通线性在明确矩阵范数条件下的收缩界、tanh有界性、实际时间网格一致性与长期保持分别验收。新源、完整冷codec与实际成本计数正在审阅；此检查点仍0次新κ数值执行，未报告状态学习收益。[V53]

### 27.5 A—E 结论没有合并为一个“全通过”

| 阶段 | 此检查点实际状态 |
| --- | --- |
| A | 普通任务→4步真学习→Artifact发布→cold→下一任务当前shadow已实际通过；learned动作、其结果再进入gen3、过期祖先下合法持续消费仍待验证。 |
| B | 仍无可重复净收益；此前强ordinary 16/16且更便宜的结果保持。全部搜索、失败、映像核验与迁移费用纳入后续对比。 |
| C | 单样本读出拟合已逐位复核；记忆H/A/U、真实状态κ、信息增益和独立验证信用仍各有独立待验项。 |
| D | 尚无计入搜索/迁移/评估后胜过固定结构的真实结构候选。固定rank3或时间尺度改动不自动算split/merge收益。 |
| E | 尚无Hepta自生后代改进器的新任务族同预算优势。当前人工推导和实现不算系统RSI。 |

Colab原请求最新实际只读观测仍要求用户交互认证，原allocation UNKNOWN、submit=1/kernel=0；Kaggle原GET 403仍未闭合。没有通过重复分配、换身份或把UNKNOWN计为零解决它们。当前可用HeptaRuntime Desktop承担原生门，ROG承担有界科学计算。

### 27.6 新原件索引

| 编号 | 可复核原件 |
| --- | --- |
| V48 | `qualification-results/native-integrated-gates-20261208/v7/`及`native-v7-normal-v4-public-originals-20261208/originals/native-v7/`：实际gate、完整stderr、postfix和前后源码图。 |
| V49 | `qualification-results/native-v7-normal-v4-public-originals-20261208/originals/normal-v4/`：五命令全部request/receipt/status/stdout，原RESULT与TRAINING-RUNTIME。 |
| V50 | 同目录上层`ROOT-COMPLETE-PUBLIC-ORIGINAL-AUDIT.json`、`ROOT-INDEPENDENT-GRADIENT-AND-COST-AUDIT.json`、首个审计失败原件；完整归档3,279,517字节，SHA`8dc5d1a9dd2cf84fb94fe0a5d5b7b4c346ef80116daaf840943ac2e6e7d5cc32`；309个公开原件、12,688,202源字节全SHA复核。8份私钥seed正文未读取。 |
| V51 | 根源码`702ab4c48`，`normal_cli_v5/`和`native-tool-retention-interface-v1/`；全部新增产品代码仍PRETEST。 |
| V52 | `qualification-results/native-v8-source-preparation-20261208-v2/`；stage job`1a25729dbe9-e37d-1dd39`实际成功，SOURCE→BAZEL job`1a2572a2f0f-e37d-1dd3f`及完整原请求。 |
| V53 | `qualification/hcsn_continuation_20261207/clock_sensitivity/native_kinetics_v1/`，原冷状态、旧头身份审计及新κ源；7379425b2补计实际finite/hash诊断，未改旧实验结果。 |

## 28．2026-12-08 16:34纽约时间：真实状态实验的否定结果、完整导数诊断和原生编译闭合

连续研发从12月8日00:56纽约时间起算，此检查点约15小时38分，尚未20小时。12月7日中断前的工作没有加进本段时长；没有创建按小时续研任务。以下记录已发生的推导、源码、实验与审计，研发继续。科学目标不能以“运行了多久”或“写了多少代码”作为通过条件。

### 28.1 原生κ实验已经完成，24个候选全部拒绝

上一检查点尚未执行的原生速率实验现已一次完成。固定两组输入种子、两组模型种子、HCSN/普通线性/普通tanh三个后端及两种时间网格；从原1秒切点携带完整快慢状态、不应期队列和原eligibility。旧内核、κ=1新内核sham、κ=.8与κ=1.25分别保留。候选使用同一冻结sham读出头，没有通过额外重拟合补救状态扰动。[V54]

实际数值子进程43.210792848秒、CPU33.502022秒，外层43.329840348秒；16次新增拟合、24次rank-SVD、48次完整J评价、7,932次状态步和38,892次内核调用均计入成本。8个旧头在执行期逐位重现原RMS与预测后才记为8次缓存命中。已知具名predictive fits从872增加到888；这不是整个项目全部历史算力的总数，旧UNKNOWN与600项未决记录继续保留。[V54]

12个配置的两个κ候选共24个，**全部HOLD**：24个J均增大，96个受保护风险均增大。κ=.8使12个跨网格误差下降，κ=1.25使12个跨网格误差上升。旧内核与sham在12个完整读出中一致，说明这次否定结果不能简单归因为替换实现本身改变了基线。[V54]

HCSN相对普通tanh的四个基线J比值约为1.437、1.363、2.149、2.864；第二目标族的物理风险约为普通tanh的2.94–9.36倍。原始设计矩阵的有效秩为HCSN164–165、普通线性60–61、tanh226；tanh条件数约3.53×10¹¹–5.18×10¹¹。ridge增广矩阵满秩226不等于原始特征满秩；512个相关方程也不等于512个独立实验样本。不能仅依据“具有仿生内核”判断HCSN优于便宜的普通非线性状态系统。[V54]

72份完整冷状态与对应头逐位恢复；72次重复恢复、12次错误坐标和12次静态变更拒绝也保留原返回。有限差分最大误差约8.08×10⁻¹⁰，但它只覆盖第一个输入种子的前4帧诊断，**没有验证完整64帧导数**。本轮没有新增独立teacher或future、没有采用模型、没有证明长期保持。完整归档728,565,810字节，包含1,804个成员、245个checkpoint、72份capsule和24个head；根已独立核对全部metadata和标量门，未重跑数值实验。[V54]

### 28.2 完整64帧的只读导数诊断也给出冲突，未追加有限步试探

在观察到上述否定结果后，新的问题被限定为：使用已经保存的完整64帧条件eligibility、冻结读出头和原目标，计算对数速率θ的目标及保护项导数，判断一维更新方向是否存在一阶冲突。该诊断没有重新生成轨迹、没有重拟合读出头、没有新教师、没有追加κ或步长候选。[V55]

设原特征导数为Tθ、原特征尺度为S、原权重为W、目标单位为U、原风险尺度为Q，则冻结头下的预测导数为D=(Tθ/S)W。目标数据项使用原保存的目标残差；风险项使用原物理预测减原目标后再除以Q，并将导数转换为DU/Q。这个运算次序按原FP64数据保存，不能把数学上等价的重排当成逐位相同。固定头的ridge一阶导数为0，网格项用两个网格的原残差及导数差计算。[V55]

实际结果如下：

| 配置数 | 原始FP64导数符号 | 一阶方向冲突 |
| --- | --- | --- |
| 10 | J导数负、mesh导数正 | 向正θ移动可在一阶降低J，却会提高mesh。 |
| 2 | J导数正、risk_0_0导数负 | 向负θ移动可在一阶降低J，却会提高risk_0_0。两点均为输入种子930823的普通线性后端。 |
| 合计12 | 六项导数均非零 | 全部分类为RAW_FIRST_ORDER_CONFLICT_ABSTAIN，零采用、零后续参数步。 |

根独立重核完整RESULT三块原始字节、72个FP64位模式、符号、目标分解及全部预定计算计数，结果一致。第一次审计误选了一个实际SSH失败的file_info回执，因缺version字段停止；失败及其源码保留，第二次改用已经成功返回的独立文件信息，没有修改科学原件。第二次原件和标量审计约5.87毫秒，外层45.90毫秒，0数组数值解码、0新拟合或状态演化。[V55]

数学上，如果准确导数为a=J′(0)≠0，要求方向d满足ad<0，同时所有受保护项导数bᵢ满足bᵢd≤0；只要某个a·bᵢ<0，一维一阶可行下降方向就不存在。若进一步掌握真实可微性和非零导数的可靠界，才可讨论足够小邻域中的有限步排除。**当前保存的是条件轨迹的FP64导数，没有完整64帧独立FD或区间证书；因此不是全局不可行证明，也不是对所有状态学习方法的否定。**[V55]

这次实际子进程2.077205945秒、CPU0.645173秒、峰值RSS63,108 KiB；12个矩阵乘法、5,554,176个名义核心乘法，读取200份原文件共385,650,756字节。110个原输入数组与204个数学返回数组全部落盘；314份数组原字节57,733,696，驱动最后399份文件合计62,540,391字节。COST写入自身后的计数保存在原stdout，父进程时间覆盖启动和最终回执；相互包含的计时不重复相加。此检查点完整411文件归档与小数组独立联结仍在收尾，不能把待回收的完整数组审计提前记为完成。[V55]

#### 后续推导的具体约束

不得直接把原三条eligibility轴堆成一个“多参数可行方向”：self/cross轴携带了切点以前的参数历史，而新增log-rate轴在切点清零。若宣称所有更新都从同一固定冷状态开始，必须使用一致的条件敏感度。对满足相应线性化条件的系统，可考虑T条件(t)=T完整(t)−Φ(t,cut)T完整(cut)，其中Φ必须作用于完整快慢状态和延迟队列；缺少原Φ或完整线性化原件时，这条公式只是待落实的构造，不能凭空补出数值。

还需区分实数函数和浮点分支。Bernoulli函数正负形式在实数恒等式B(−p)=B(p)+p下相容，经过p=0本身不自动构成真实不可微事件；大幅值处的分支也可能是同一函数的稳定计算形式。截断多项式切换则需要显式近似和舍入误差界。现固定不应期按整数队列释放，θ不移动释放tick，不能无根据地套用连续事件时刻导数。下一轮先完成这些数学和源码条件审查，再决定是否值得冻结新的数值验证。[V55]

### 28.3 原生V8现在有四次真实编译失败，第五次门正在运行

原始V8源码准备与真实Bazel依赖锁更新已经成功，实际Bazel约2,004.115秒，完整10,974项源码没有锁更新导致的额外变更。旧909,178,824字节V7可执行文件在任何修改前已完整保存并回读。随后四次原生门均在LIST-CORE的编译阶段返回101，均为0次实际测试；失败没有重标为测试通过。[V56]

| 门 | 实际编译阻塞 | 已作的精确源码修复 |
| --- | --- | --- |
| 原V8 | assert_eq宏导入歧义 | 三个失败测试模块增加明确导入。 |
| import修复后 | Sha256Digest不实现所用FromStr路径 | 两个文件三处改用已有Sha256Digest::parse。 |
| digest修复后 | 完整Decision JSON宏展开超过crate默认深度 | 增加明确recursion_limit=256，原JSON内容完整保留。 |
| macro修复后 | 一个导出可见性、一个Floor推断、三个Result<&(), _>返回类型错误 | 五个文件各一处精确类型修正。 |

第五源码阶段实际成功，耗时15.352646297秒；新完整图SHA为`4a643d4e50252033cf0a2d9117d4161387692d10dfd83f81b63b2c11ace6af2d`。根以先前独立核过的完整图加五个精确Git变更重建，并与远端独立全文件SHA及长度一致。原四次失败、原Bazel、V7格式化基线、保存的旧二进制以及旧v2源码均继续绑定。[V56]

第五门固定提交`5a17b3bf0101c6a5082a44bb9af7e53284cd5c21`，FREEZE为51,833字节，SHA`1c1f7bde8e5960016f31bf662e238330c1f5c5b1db5b764e684d00082a0bfadf`；真实作业`1a25790ff66-e37d-1e46f`已启动。它保持原四crates、完整真实catalog、34个core与6个CLI锚点及独立ignored fixture。没有调整TTL、扩大实验预算、加入自动重试或跳过失败测试。此检查点只观察到metadata成功，不能宣称门已通过。通过后仍需独立build→限定范围fix→fmt；fmt之后0测试，编译源和格式化源分别保存。[V56]

### 28.4 第三代模型闭环的新代码已接通，真实执行仍待门槛

新的原生路径把原fixed μ=1和真实learned μ=.75/.25的两类结果分别解码，再通过完整Decision/Outcome ACK、独立Observer/Evaluator、原source session与全父状态联结形成新的typed Dataset。目标是条件选择结果的BCE加L2；单位权重不等于逆倾向校正，也不等于总体风险校准。现2条真实曝光设计的线性代数秩最多为2，重复训练同两条数据不能增加独立样本数。[V57]

新第三代消费者读取真实CURRENT与独立floor，恢复完整三个Artifact manifest及全部Dataset来源，使用原数值参数执行两个实际dot。新任务有独立Gen3 schema、ModelUse用途、结果观察域及reception来源；旧fixed和Gen2 decoder拒绝将它冒充为旧Dataset，新代码不隐式进入第四代训练。所有祖先Artifact、当前Memory、当前source/角色和撤回检查继续生效。[V57]

具体七命令驱动为CREATE→PROGRAM→TRAIN→COLD→LEARNED-PROGRAM→SELECTED-CONTINUE→GEN3-PROGRAM。第三任务是预先冻结生成器的下一槽位210、stable_unique族；先逐SHA复现原208/209输入，再生成新输入描述。输入准备0次模型、参考程序或候选程序执行。它是已公开研发任务，不是独立盲测或科学样本。[V57]

七命令沿用同一实际可执行文件描述符；保存唯一原OS随机字、完整Q32动作分布与同字描述性对照，不因TV=0、动作相同或目标失败重抽。已修复helper先验证再按路径重新import的字节一致性缺口：现在执行已读且已验证的同一份源码字节。一次隔离装载检查覆盖13个helper并拒绝变动源码，约0.135秒，0 NativeExecution构造、0 native、0模型、0远程任务。**这些均是PRETEST，第三代实际下一任务仍未执行，不能以源码齐备替代A闭环通过。**[V57]

### 28.5 持久记忆与模型消费的接缝正在按用途实现

历史H、未来可用性A和一次短期使用U解决的是不同问题。H/A/U读取原历史正文，不会自动授予原模型在新任务中的数值消费，更不能复活失效的Artifact祖先。新的实现准备一个明确的ConditionalToolInference用途：原来源和角色仍当前时，保留完整模型、父链、Dataset、citation、签名、原publication和SQL ACK；独立A绑定这些完整原件，之后另发短期ModelUse。[V58]

已审代码增加了独立用途binding、不可伪造为当前许可的Prepared对象、不可复制或反序列化且消费一次的source scope，以及历史Evaluator attestation类型。历史Evaluator类型仅证明原签名和当前owner/角色/撤回状态，不可转换成当前Dataset信用或新评价操作。最终Registry pair中重新读取时间，检查原Memory和新用途许可的准确截止时间；prepared时刻不作为当前许可。[V58]

这仍是源码阶段。独立Available floor发行、冷恢复后真实ModelUse及跨旧Replay期限的数值消费需要实际门和实验。所有原Artifact祖先继续必须CURRENT。旧H/A/U API与旧binding字节保留，新用途不能由旧历史读取许可替代；实际CAS已返回后出现的归档或后检错误也必须保留原返回，不允许把不确定结果重投为新操作。[V58]

普通Tool driver还暴露出一个可事先推导的时间条件：若原Memory到期为floor(Tm/1000)+120秒、Replay到期E0=floor(Ts/1000)+90秒，而新A指定到E0+20，则需要floor(Ts/1000)−floor(Tm/1000)≤10。这个必要条件尚不是一次已测失败；它说明初始化开销必须进入可行性和成本报告，不能用延长旧TTL掩盖。完整八工具路径与仅保持路径保持独立身份，失败的完整路径不能事后改名为较小成功试验。[V58]

### 28.6 最新研究对方法的实质约束

2026年11月14日发表的gBTSP论文研究秒尺度塑性；其递归DNMS学习仍需大量试次，理想化活动跳跃的效果还取决于损失曲率。对Hepta的启发是把教学信号、时间尺度和局部可塑性分别消融，而非假定宽eligibility窗会自动解决跨任务信用。文中条件性分析不构成Hepta不可能性定理。[N28a]

2026年11月2日Lu等的SSM论文报告，多时间尺度复旋转基可在训练前产生类似time/ramping/oscillatory响应，并支持事件计数。这里已核出版社摘要和作者说明，完整方法正文尚未成功取回。因此它目前支持“增加结构化SSM作为强时序基线”的研究选择，不能证明Hepta采用它就会获益，也不能把时间细胞外观当作能力证明。[N28b]

2026年11月6日Blümel等的Hopfield研究以局部冗余信息为学习目标，在其非相关模式任务中报告更高容量。空间相关模式被作者列为后续方向，不能把容量数字外推到程序历史和持续非平稳任务。Hepta应分别测量有噪声线索恢复、任务干扰、保持和检索成本，避免用重复记住训练模式替代持续能力。[N28c]

2026年10月的《Are Self-Evolving Agents Continual Learners?》在漂移任务流中分析推理记忆和提示/程序演化的可塑性与稳定性。它支持将新任务改善和旧任务退化分开记录；局部版本化更新、上下文检索键和全局重写应作为不同机制比较。本文的具体架构建议是基于这些发现的工程推论。[N28d]

ALMA搜索可执行的记忆写入、整理与检索设计；其静态部署搜索用于控制评估方差，也另测动态更新。论文的端到端记忆成本口径不自动覆盖Hepta所需的全部外层搜索。这里的预算仍包含失败提案、样本收集、选择、迁移、运行和评估，不能只比最后一次部署。[N28e]

AIDE²的产品分数提升和“改进器自身变强”应分开。其ignition比较使用相同起点与预算，三个种子下后代和原改进器终分约.780/.782，作者对递归效率优势仍持不确定结论。Hepta的E门因此保持：由Hepta自己产生后代改进程序，在新任务族、同初始系统和全预算下提高改进效率。当前助手编写代码不计为RSI。[N28f]

### 28.7 七类角色的当前具体剩余工作

| 角色 | 新进度 | 仍须实证关闭的阻塞 |
| --- | --- | --- |
| PERC 感知编码 | 原Qwen特征、真实参数fit与当前dot已有普通CLI原件；新learned选择代码齐备。 | 正负结果和未见输入的信息增益；条件分数的校准与分布漂移；同信息、同encoder预算消融。 |
| MEM 记忆关联 | H/A/U与新模型用途分离；原模型全历史、角色与冷恢复边界正在接通。 | 跨原短窗口后的实际模型使用、旧任务保持、撤回零消费、检索干扰和全部保持成本。 |
| PRED 预测模拟 | 24个真实κ候选均否；完整64帧原导数12组均一阶冲突。 | 正确条件敏感度、完整FD/误差界、时间网格稳定与新任务收益；保留强普通tanh和后续SSM对照。 |
| DEC 决策协调 | 完整μ、单原随机字、Decision ACK和Gen3独立用途已实现待门。 | 实际分布/动作改变与独立任务效用分别验证；拒绝重抽和只选成功运行。 |
| ACT 动作生成 | 实际FinalUse、单次释放、原PID/终态保存；Gen3结果域独立。 | 普通learned及Gen3真实执行、状态错配拒绝、停止与失败清理的完整成本。 |
| VERIFY 验证元认知 | 独立Observer/Evaluator、全原件与历史证明类型继续细化。 | 真实模型比较的独立信用；选择后评估、相关错误和零支持动作的风险估计仍未闭合。 |
| LEARN 学习发育 | 全父参数、混合两类实际曝光、Gen3发布/cold/下一任务代码已接。 | A的真实七命令；随后才是D的真实结构采用和E的后代改进器效能。 |

架构结论保持：七类是功能责任，三个可学习后端族是实现候选；实际实例、连接和参数规模不由七个名称决定。保留现有owner、ledger、runtime基础，继续局部重构可恢复状态、学习来源、实际消费和独立信用接口。当前否定实验和真实编译失败提供了重构依据，但没有提供全仓推倒重写的依据。

### 28.8 A—E与计算资源的真实状态

A已实际通过固定selector的任务→真训练→发布→cold→下一任务当前shadow；learned反馈→Gen3→真实下一任务仍待本轮编译与运行。B仍没有扣除全成本的可重复系统收益，原强ordinary 16/16且更便宜的结果保留。C多项机制诊断和失败捕获已经完成，但总体保持、稳定、校准和信用目标仍开放。D尚无计入搜索、迁移、评估后胜过固定结构的采用候选；E尚无Hepta自生改进器的同预算优势。**完成一次否定实验，只关闭该实验的问题，不关闭其上层科学目标。**

优先计算资源仍受外部条件阻塞：原Colab请求submit=1、kernel=0、allocation UNKNOWN，最后明确观测要求用户交互认证；Kaggle原GET 403未消失。后续一次原Colab只读collect的启动回执中断，缺job ID，已记UNKNOWN；受限查找也未得到确定终态，没有重复提交或另分配以绕过。当前可用HeptaRuntime Desktop执行原生门，ROG执行已冻结的有界数值诊断。不能把这些外部阻塞写成已闭合。

GitHub精确树检查点v8已实际发布至独立分支，commit `368e5ad6b88ebda839b9ca98e9f2d539cfabde93`；3,230个变更文件、67,721,267源字节，与所发布本地9e929ce快照相同，未改主线。原研究分支历史的20,864,768字节bundle也已在Desktop完整commit并独立SHA核对。两者都不包含此后全部新工作，后续仍需新持久检查点。[V59]

### 28.9 新原件与一手研究索引

| 编号 | 原件或来源 |
| --- | --- |
| V54 | `native_kinetics_v1/`完整v3结果、全归档索引；根`qualification-results/native-kinetic-root-review-20261208-v3.json`。实际job `1a25746f8d6-e37d-1dfb4`；完整归档SHA `85bb1cac73af40bff73b104ddf01566935c498df019480c5934bcf327dc1d15b`。 |
| V55 | `native_kinetics_v1/theta_gradient_v1/runtime_v1/`，job `1a257896fc1-e37d-1e3ee`；RESULT 139,497B/SHA `187996d05b52e90d4dad0addf0645e7578885b9884896142f82c085a0f033ea0`；根`theta-full64-root-scalar-review-20261208-v1.json`及失败尝试原件。 |
| V56 | `qualification-results/native-v8-*-gate-20261208-v1/`、原V8 freeze、各精确source-repair目录；第五源RESULT 5,616B/SHA `cba8607883dc582fc9f6f866fe2c818d902e1bb6e07e2031ae14df8865890ff7`。 |
| V57 | 独立runtime分支至`b3956e1c8`，`normal_cli_v6/`与`normal_cli_v7/`完整prepared输入、PRETEST原件和handoff；未执行native七命令。 |
| V58 | 独立retained-tool-model分支至`95106901e`、`native-model-retention-availability-v1/`及Tool driver `72065db`时间条件审计；新增模型用途仍PRETEST。 |
| V59 | `qualification-results/github-exact-tree-checkpoint-20261208-v8/`、`all-research-history-20261208-v2/`及完整磁盘迁移原件；原bundle SHA `7aa876acf9917bdb5d2d4e5a991247837855b99de605c04d7b6e6916bde4c49c`。 |
| N28a | Cone、Clopath、Costa，2026-11-14，Nature Communications，doi [10.1038/s41467-026-79000-y](https://doi.org/10.1038/s41467-026-79000-y)，已接受在刊稿及原PDF。 |
| N28b | Lu等，2026-11-02，Nature Communications，doi [10.1038/s41467-026-79286-y](https://doi.org/10.1038/s41467-026-79286-y)；[作者组说明](https://lugroup.engin.umich.edu/world-models-time-cells-and-ssms/)，2026-12-04。本检查点为摘要/说明层核验。 |
| N28c | Blümel等，2026-11-06，Nature Communications 17:11499，doi [10.1038/s41467-026-78777-2](https://doi.org/10.1038/s41467-026-78777-2)，尤其原PDF的容量条件与讨论。 |
| N28d | 《Are Self-Evolving Agents Continual Learners?》，2026-10-19预印本，[arXiv:2610.25858v1](https://arxiv.org/html/2610.25858v1)。 |
| N28e | Xiong、Hu、Clune，ALMA，2026-02-08预印本，[arXiv:2602.07755v1](https://arxiv.org/html/2602.07755v1)，特别是静态部署搜索、动态测试与成本口径。 |
| N28f | AIDE²，2026-09-22预印本，[arXiv:2609.26457v1](https://arxiv.org/html/2609.26457v1)，尤其§3.6相同起点的ignition比较及不确定结论。 |


## 二十九、完整64帧诊断、真实门禁失败与模型移交修复

检查点：2026-12-08 17:58纽约时间附近（工具原时钟 2026-12-08 22:58:51 UTC）。
连续研发段自2026-12-08 00:56纽约时间开始，当前约17小时；尚未20小时。
更早中断的研发不并入本段。没有每小时续研自动任务；工作继续。

### 29.1 完整64帧导数一致性：实际完成的范围

唯一作业 `1a257db6ea6-e37d-1e800` 在ROG完整exit 0，
request digest `c687f3a951def8997f3cb2a2c9c202fdae77684bfda59c1b5f4495905e5f12f9`。
没有超时、自动重试、换h、加方向或选择较好子集。

两输入、两模型和HCSN/tanh/普通linear三后端共12点；每点两网格，
固定完整冷切点上运行center、±1e-4、±5e-5，共120条实际新轨迹。
所有1,536个中心物理帧及26,624份中心数组比较逐位匹配旧完整原件；
两网格、完整64帧的快状态、226维feature、有效读出、六项目标/风险和四项分解，
共112组数组比较，在两个提前固定尺度下全部通过。

| 实际比较 | h=1e-4 | h/2=5e-5 |
| --- | ---: | ---: |
| 最大绝对误差 | 1.1807155573536439e-8 | 3.1254209075122757e-9 |
| 最大逐元素误差/预定容限 | 0.05808643840851494 | 0.015375809009563264 |
| 比较通过数 | 112/112 | 112/112 |

逐元素容限始终为2e-7+2e-5·max(abs(FD),abs(analytic))。
这些是浮点一致性诊断，不是区间证书、误差上界定理或有限步采用许可。
原self/cross包含prefix历史的两轴没有被冒充为固定切点条件导数。

实际观察40份HCSN分支摘要，六类mask相对对应中心的变化均为零。
观测点最小abs(pe)=1.645533184947392e-5，
距abs(pe)=1e-3最近2.0506324127050717e-6，距60最近45.81161415567094；
原、切线pe均没有恰好位于三个边界。
此结论仅覆盖实际采样参数和内部计算点，未证明样本之间全区间无分支变化。

这关闭本协议下“只有首输入前4帧FD”的验证缺口。
先前12点的一维目标/保护导数冲突保持；没有产生新可行方向或任务收益。
后续多参数研究必须从同一完整冷切点定义一致的条件Jacobian，
并区分快状态、慢状态、队列和eligibility的真正状态坐标；
若优化对象包含导数状态本身，不能把一阶物理状态Jacobian冒充完整系统导数。

### 29.2 本次诊断的真实成本与原件

- 11,520个实际state ticks，57,600个kernel，46,080个HCSN rate调用，
  92,160个概率转移阶段，69,120个普通proposal；全部调用/返回计数相同。
- 7,680个物理帧读出、35,840个原状态读出矩阵乘法、60次完整配对头评估。
  新fit、teacher、future均0；新forward/state明确非零。
- 原输入reader实际258次读取391,940,566B，49个NPZ、564个member和24个小NPY，
  共588个原数组解码。不能与之前只读θ诊断的0 forward结论混用。
- 子进程64.841253474秒，CPU58.870241+2.211323秒，峰值RSS439,304KiB。
  whole wrapper83.079096174秒、wrapper CPU13.065511158秒；
  归档18.095003014秒包含在wrapper总时长内，不重复相加。
- 148个stage，28,353份数组原字节2,704,841,600B，445份原字节对象；
  远端全部sealed-stage原数组文件SHA、原word SHA和完整archive roundtrip已通过。
- 完整archive 1,678,100,480B，SHA
  `652a5ce5d334e3dbb6bc7c70b95982e11ef59d086388ce3647f770d77b7040a6`，
  565个完整文件成员；不在本地解包大数组。
- metadata archive 3,672,448B，SHA
  `d149b8c41c708482bf1a4f9ba789e9569ea59068b5d287e55515662339a1c85c`，
  873成员，包含固定456个小NPY/2,280个FP64原word；本检查点正在本地完整回收复核。
- 根已实际完整读回RESULT 241,826B/SHA
  `c5bfefc7358ef40d76624722cebdddfac2cb2ddaff3f8c772bb4c03bce9b7813`，
  COST 16,630B/SHA `e7d5f6c600752a0083053779f65ef61e83992e93fd407424db4b371ec43f1bc7`，
  EXECUTION 28,860B/SHA `bf4846dbe5d1ad679900c6c02a36eefc5045efc7cc9878d774668a1f5ec9538d`。
  第一次RESULT file_info遭SSH255中断，原错误保留；后续只读恢复没有重跑实验。

### 29.3 第六轮原生门实际失败，第七轮已启动

第五轮是编译E0382：consuming close之后再次drop已移动owner；
已移除唯一多余drop，没有改close合同。

第六轮源码ba5完整完成原四crate测试列表：
core 1,213，CLI 6，独立held 1。
实际core执行1,213项，1,211 PASS、2 FAIL、37 skipped、5 slow。
CLI和held仅列出，因core失败未执行；不能将它们计为通过。
core命令822.278060789秒，整个第六轮1,862.106009449秒。
完整35份原件6,888,681B已本地回读；23块压缩archive和36成员均逐SHA核对。

两处失败是新测试断言与已有租约语义不一致：
撤回推进lease revision，因此用旧revision重新验证得到RevisionMismatch；
用实际撤回回执中的当前revision验证得到Revoked，两者均拒绝使用。
空epoch frontier以store revision 1开始，三次写入后的实际frontier不是硬编码3。
修复保留两个拒绝断言，并以实际原frontier检查三个witness，未弱化生产合同。

第七source phase实际PASS14.514110560秒，
只改两个测试文件，完整10,974文件图SHA
`98945e5a1a67e950a4b1e21d0710ed6b53ed95ef81950397f28e3d6d6cf25cce`。
固定源码`a09193cec963ba20e6f81b8f755102d8e1cd82af`，
FREEZE 54,291B/SHA
`201f6d245df2855394f8416cbad7cdcc8a79285179b837730b9036dfe3dd5ec9`。
实际门`1a257dc3032-e37d-1e80c`已启动，request
`985db8fd5256879c126095d50fa20ccea74762d0dcece6f3f22c7695e2e432aa`。
保留四crate、34 core/6 CLI锚点、独立held、无Rust超时或自动重试。
当前未观察到该门终态。通过后仍须build→四crate fix→fmt，之后0测试。

第七准备的第一次只读byte PRETEST因Python tuple/list表示比较错误在setup失败，实际0测试；
该原错误及250,205,517ns成本保留。修复表示后3/3 byte checks通过，
wrapper241,043,234ns。这两个结果均不是Rust测试。
第一次脚本暂存start遭连接失败；按原key/完整原request协调后只取得一个实际暂存job，
未改key重投不确定源修改。

### 29.4 模型保持路径的生产合同问题重新开放并正在修复

完整源码审计发现，先前保留模型方案在Registry triple callback内
执行完整Python worker；外层还持有SQL BEGIN IMMEDIATE和角色writer。
这违反短、局部、不可重入的dispatch合同。
旧50文件manifest即使齐全，也不具备可冻结执行资格。

新Linux transport按源审推进：
父进程在原child spawn之后创建完整只读sealed memfd；
固定bootstrap不提前得到请求正文，INTENT只记长度、SHA与实例身份。
锁内只做一次65字节header+一个SCM_RIGHTS文件描述符的非阻塞sendmsg，
先保留真实返回；EAGAIN、EINTR、partial或未知不重发。
ready留在外层，锁内不触发child Drop、hash、fsync、等待、清理或大块写入。

原Host/SQL/roles/Registry全部退出后，才等待同一原PID；
bootstrap通过exec保持原PID与进程组，原13个消费者Python文件不改。
新增transport单独固定完整startup/stdlib/extension闭包，
不混入原producer/consumer identity。
finish后重新开实际SQL并核原Memory/A/U与所有Artifact祖先，
从首次admission前沿用同一不可延长的绝对期限。
原send、SQL rollback、原consumer异常/退出、transport后检、归档及最终验收分别保留。

这些是正在整合和复审的新源码，尚无新Rust门或真实保留模型消费。
可见性、正常终态下的group absence与errno、后检覆盖原异常等细节均在复核中。
不会把source review或独立历史payload真实性当作现时A/U或一次已完成推理。

另已独立核过一份真实历史22,405B的gen2 payload：
它逐字等于原实际worker输出与原published artifact。
原整个historical gate仍为TIMEOUT/100，第二worker没有启动证据。
该payload可用于明确的code-only绑定fixture，不能追认旧任务链或新模型可用性成功。

### 29.5 当前A—E与实际资源状态

| 门 | 当前已证实 | 仍开放 |
| --- | --- | --- |
| A | V7固定selector真实训练/发布/cold/下一任务shadow；Gen3完整普通入口源码已并入根研究分支。 | 新源码门、learned反馈→gen3→实际下一任务消费；新模型用途跨旧窗口实际消费。 |
| B | 强普通基线 16/16、冻结计数记忆 12/16、适应计数记忆 15/16，ordinary成本更低。 | 同底座、同信息、同S0、全成本的持续净收益。 |
| C | 完整64帧两尺度FD一致性、原完整状态恢复、否定κ候选和θ冲突。 | 信息/校准、旧任务保持、更长时间稳定、独立验证信用和任务收益。 |
| D | 结构资产与协议。 | 真实结构候选、全部搜索/迁移/评价成本后收益与下一任务采用。 |
| E | 已分清产品提升和改进器提升。 | Hepta自己生成后代改进程序，在新任务族、同S0和全预算下提高改进效率。 |

原Colab丢失回执现已按完整原request/key协调回唯一
`1a257748916-e37d-1e2e6`，真实exit0且durable；
其内容仍为RECONCILIATION_REQUIRED/ALLOCATION_UNCONFIRMED、ownership未确认。
这关闭回执定位问题，没有关闭认证或算力分配问题。
原submit=1、kernel=0；Kaggle原GET403，没有新分配、换账户或重投。
优先资源要求保持；当前CPU诊断使用同原件/算术环境ROG，原生门使用Desktop。

### 29.6 资料与持续检查点

源码及原件位于根研究分支的
`qualification-results/native-v8-move-gate-20261208-v1/`、
`native-v8-revision-source-repair-20261208-v1/`、
`native-v8-revision-gate-20261208-v1/`、
`theta-full64-fd-runtime-20261208-v1/`及各根复核JSON。
历史原生/数学失败全部保留。新的研究工作未声称已推送main或已采用。

SSM论文目前补读到出版社PDF索引的第2、3、4、5、6、9页，
仍未取得完整Methods与补充材料。time/ramping分类可重叠，
随机与结构初始化可有接近表现；形态相似不是系统收益。
静态候选推导另见`stable-time-basis-v1/METHOD.zh-CN.md`：
衰减旋转块的范数、输入积分、条件切点导数和耦合条件已经分开，
尚未新增SSM数值模型或实验。

### 29.7 本检查点的原件索引

| 编号 | 原件 |
| --- | --- |
| V60 | 根 `qualification-results/theta-full64-fd-runtime-20261208-v1/` 完整RESULT/COST/EXECUTION与原工具回执；源码pin a489acdb2cf502e3960049e8ec2b0b457fc0d944，packet SHA cc39180075ce916e7e4760a01653139da3b0d88a68959475d766ddfe883067a7；根 `theta-full64-fd-root-source-review-20261208-v1.json`。 |
| V61 | 根 `native-v8-move-gate-20261208-v1/gate-originals/` 的35完整原件与ROOT-TERMINAL-ARCHIVE-REVIEW；第七source/gate目录；修复根提交fe782bb6ba0da1769395a243edf8409f06f70496；执行pin a09193cec963ba20e6f81b8f755102d8e1cd82af。 |
| V62 | retained-tool-model独立分支57e291ff2、4b86cd43c、3af57a236及后续0585d5f84/1dbb10365；源审不等于已执行；根 `retained-model-root-fixture-review-20261208-v1.json`保留原历史TIMEOUT。 |
| V63 | `qualification-results/original-colab-reconciliation-exact-resume-v1/`唯一原作业完整返回，request cb6c8085c054ba345b232f1625db3c5c97f1fc90bdbd193a57b46fcd9651616b。 |
| N29 | SSM一手来源沿用[N28b]，新增出版社索引页2/3/4/5/6/9；仍不声称完整Methods/补充材料已读。自行推导的衰减旋转、输入积分和耦合条件见根 `qualification/cell-continuation-20261208/stable-time-basis-v1/METHOD.zh-CN.md`，0新SSM模型或实验。 |


## 三十、2026-12-08 18:50纽约：第七门闭合、合并源审完成与验证器信用时序

截至实际时钟2026-12-08 23:50:58 UTC，本连续研发段已约17小时55分钟，从同日纽约00:56开始，尚未达到20小时。三个研究分支和根持续并发工作；没有创建每小时续研任务，没有通过延长单个实验来填充时长。本节保存当前可复核结果，研发继续。

### 30.1 第七轮实际通过了什么

第七轮固定源码为a09193cec963ba20e6f81b8f755102d8e1cd82af。完整源图10,974项，SHA为98945e5a1a67e950a4b1e21d0710ed6b53ed95ef81950397f28e3d6d6cf25cce。唯一实际门禁job为1a257dc3032-e37d-1e80c，完整request digest为985db8fd5256879c126095d50fa20ccea74762d0dcece6f3f22c7695e2e432aa。

| 实际步骤 | 实际结果 | 实际过程时长 |
| --- | --- | ---: |
| core四crate测试 | 1,213 / 1,213通过 | 613.818587064 s |
| 独立CLI筛选测试 | 6 / 6通过 | 2.153958995 s |
| 独立held测试 | 1 / 1通过 | 3.588210134 s |
| 整个门禁wrapper | exit 0，完整、持久终态 | 654.093453578 s |
| 后续build | exit 0 | 192.094614768 s |
| 后续四crate scoped fix | exit 0 | 274.094129001 s |
| 后续fmt | exit 0 | 9.593752492 s |

这些组存在测试集合重叠，不能相加后声称有1,220个独立用例。build→fix→fmt之后没有在同一源码epoch追加测试。后续全过程505.704604127 s；实际可执行文件927,627,120 B，完整SHA为7da75c51ebbd501fdf6d3f2bf5a9a4e538a064593958c6869c939783b7e36c93，修复与格式化前后实际二进制一致。

前一轮的两次失败和更早编译失败均保留。修复只校正真实撤销修订与实际Memory frontier的测试断言：过期修订继续拒绝为RevisionMismatch，当前修订读取已撤销对象继续拒绝为Revoked。没有把拒绝条件改成通过条件。

全部70个门禁及后续阶段原件共11,468,277 B已经完整回读，另有21,400 B索引。归档3,235,109 B，SHA为f908b09c9eec001ac0429464a873ca94129f68590953b07a0e6dd98c57f2170e。根独立核归档、每个成员SHA和本地回读，并把原始RESULT与POSTFIX-RESULT逐字对齐。原stderr和原diff的空白也原样保存，没有为通过格式检查改写证据。根提交3a0368e4f7d6e19bd6d49a62bc453469511a0aa5持有这些原件和本节验证器数学记录。[V64]

### 30.2 最终合并候选及其资格边界

Gen3与模型保持功能首先合入e23901fc2a4d3eae5fed74a04c385c04ff37938e。根独立读取Git对象并核验55项Cells原生文件清单：69个根分支独有文件、46个Cells独有文件、9处交集及4处最小冲突解决均与完整原件一致。原13个Python数值文件保持原字节。

随后接入第七轮实际fix/fmt原件，形成最终待资格源码5acb743b9f613821b29f93d435ce77e1347f03f7，tree为4d3914b867c299fba791d869f0d64e0b60f2ae91。根完整阅读43处交集的2,500行差异，又从实际154项格式化原件和Git对象重建整份130,820 B差异，SHA为47308f6a726135fff9201d4548395d52edb581a5d19e78d2f569e907cf41d9d9，逐字相同。

相对e239，最终候选恰有119个实际formatter变动路径：76个不与功能修改相交的文件逐字保留实际postfmt，73个未被formatter修改的功能文件逐字保留e239。唯一实际Clippy修复是shared_retained_consumer中的嵌套if改为等价let-chain，实际postfmt SHA ffccde23fbf73369547019fa6b736673fa31bf553028969ae1c6efcaf72c054f完整保留。根第一次字节审计误把非codex-rs研究原件计入116项原生delta，失败原件已保存；修正审计范围后通过，候选本身未因此修改。[V65]

新候选的静态必需锚点为core 58、CLI 9、held 1、model_binding 1。它们是必须在编译后实际catalog中出现的名单，尚不是通过数量。新候选不能继承a091的测试PASS；仍须在新的固定epoch完成全四组listing、真实测试和后续build/fix/fmt。源变更前还必须完整复制、哈希和回读本次927 MB实际二进制，不能用更早V7二进制替代。

### 30.3 真实运行时身份与model_binding输入已闭合

原模型保持代码的问题是把完整worker等待放在Registry、SQL、roles和Host围栏内。新代码把权限范围收窄为一次有界移交：parent持有sealed只读FD，真实非阻塞send一次发送65 B和一个FD；所有guard及SQL事务释放以后，继续等待同一PID；最后仍在原绝对期限内重新检查Memory、A/U、角色和全Artifact祖先。原13个数值消费者源码没有被改写成另一套协议。

实际目标解释器是CPython 3.13.12，完整29,294,624 B，SHA为2f0d1c19c42c46668594cf96d6daab014349ddf9bce5f8bbcb153041805f5bfb。独立transport观察完整列出73个模块；numerical consumer identity列出原13项项目文件和17项stdlib。两份身份明确绑定同一个实际解释器。

唯一数值身份观察job为1a25804b9df-e37d-1e9f3，exit 0、stdout 5,347 B、stderr 0 B，wall 328,814,705 ns、CPU 286,982,045 ns。该观察只读取身份：模型读取0 B、worker 0、数值调用0、原生授权0。consumer identity SHA为a8f9afb50daea0a2a95fa18042f60df1f4f4863ee19e16bd32594f8b1524d67f。[V66]

据此组装的独立binding fixture固定最终5acb源码，完整37个成员，包含36项inventory及FIXTURE。归档1,261,462 B，SHA dc8cd5d9a93d7168317eb5dae7524b974d5d48c5106a1680f29a2924233834fc。根逐项比较ZIP、Git及本地原件；实际工具JSON的64位request fingerprint保持整数原字节，没有经过浮点重编码。

实际目标stage随后成功：完整37成员逐SHA、fsync和回读；wall 259,119,281 ns、CPU 60,218,622 ns。独立placement job1a2580f2886-e37d-1ea83再次核完整37成员、真实13项消费者源码和完整解释器，确认测试结果根仍不存在。RESULT 10,229 B、SHA 4fcd6839f45fb2946ff44dce2c239e41fe66c57690b82ccf8ae75edf51a64714已独立完整回读，与实际stdout只差原print的一次换行。该步骤wall 316,367,261 ns；未测CPU，不能记成0。[V67]

历史模型原runtime是CPython 3.12.3，当前是3.13.12。旧、新完整runtime及4项顶层差异、15项模块差异全部保存。已有check_producer接受的是明确的CPython整数语义历史producer合同，不是跨版本数值等价证书。历史模型仅用于独立code-binding拒绝测试，不产生当前Available或ModelUse。成功主链须在本次py313环境由真实producer重新生成模型。

这份ignored资格测试预定至多3个code-only child，每个原上限25秒，输入FD 0、输入字节0、数值调用0。正常推理成功与输入后的新撤销拒绝仍是另外的真实任务，不能拿资格包的身份通过代替。[V67]

### 30.4 时间状态：已有诊断结论与下一项问题

完整64物理帧、两尺度θ诊断的224项比较已经通过，且1,536中心帧、26,624项数组比较与旧原件逐位一致。本轮回收的metadata归档含873个成员；根独立核456个小NPY中的2,280个原FP64 words、旧120个联结words、72项结果导数及两尺度符号。48组head-scale检查的240个位置也逐项核对，未把这些只读检查算作新forward。[V68]

一处手抄符号现明确更正：s930827-860203 / tanh的六项原导数符号为 `---+++`，不是旧文字中的 `---+-+`。原NPY、RESULT及两个FD尺度一直一致；12 / 12配置的单轴保护冲突结论没有改变。旧记录保留，本节给出纠正，不重写历史原件。

下一项先解决参数条件不一致。旧self/cross列携带切点前历史，θ列在完整cut清零；直接把它们组成一个梯度矩阵没有统一的估计对象。新设计固定切点的全部状态，保留原两历史eligibility，另建从零开始的条件self/cross列：

```math
C_j(c)=0,\qquad C_j(t+1)=A_t C_j(t)+B_{j,t}.
```

在相同未来线性化下，也有C_j(t)=E_j(t)−Φ(t,c)E_j(c)，不要求Φ可逆。但这不保证FP逐位相同，且相减可能损失精度；当前选择直接传播C。新companion在真实owner先前进一tick后，从同一个pre-state分别调用原核，要求返回的primal与owner的实际post-state逐位相同。失败时保留owner已前进而companion尚未提交的事实，不能倒写状态。

HCSN全部26个active bins及2/4-bin refractory queue仍属于原生状态；226维投影不是完整状态。当前固定raw、dt和event归属下，slow的四个连续域条件导数保持零；若将来学习输入编码或移动event时刻，该结论必须重新推导。

新研究首先固定原W/S/U/Q读出，形成J、四个风险和mesh共6行、3个同cut参数列。θ第三列必须与旧120个梯度/组件原words重新联结。固定头与重新优化W的profiled目标分开；后者必须计入W的响应、实际拟合及驻点残差，不能用envelope theorem消去各个保护风险的W响应。当前这些新模块和成本协议仍在源审，0新条件Jacobian数值执行。[V69]

### 30.5 VERIFY：一个必须落实的信用时序限制

实际learned behavior规则是偏好动作0.75、另一动作0.25、abstain 0，使用一次原u32，不重抽。根据此推导了与现有日志兼容的条件信用估计。记F_i为本次动作前已经固定的历史、上下文、策略和预测器，Y_i∈[0,1]为真实损失，实际行为概率μ_i=π_i：

```math
X_i=\frac{\pi_i(A_i)-\pi_i^0(A_i)}{\mu_i(A_i)}Y_i,
\qquad E[X_i\mid F_i]=\sum_a(\pi_i(a)-\pi_i^0(a))m_i(a).
```

这里估计的是实际访问历史上的条件差，不能推导两个长期自适应系统从同一S0出发的整条反事实轨迹差。后者仍需各自真实执行、保持相同可见信息与完整预算。相同u32下动作变化也不等于结果改善；另一个动作未执行时没有它的结果标签。

对互换偏好的两个0.75/0.25规则，IPW贡献落在[-2,2/3]，范围R=8/3。固定预定n时，可用保守上界X̄+R√(ln(1/α)/(2n))；若会连续查看并自主停止，可把α_n固定为α/[n(n+1)]并对所有n联合控制。只有实际改善上界低于预定负阈值，同时保持、校准与全成本也达标，才可给对应范围的改进信用。零概率abstain不提供有支持的离线反事实评估。

Doubly robust估计必须使用在本次结果之前固定的预测器。根完成了200个IPW及5,000个DR的有理数精确网格核验，并另给期望恒等式和范围推导；有限网格本身不是连续参数全域证明，也不是任务样本。

具体反例：两个动作的真实损失都为1，真实策略差为0；若观察本次选中结果以后，把选中动作预测设为1、未选中设为0，再对同一次结果计算DR，估计期望可变成1/4。另一个反例说明，错误的固定预测器可以使DR方差从IPW的0上升到4/3。因此“先fit再给同一结果credit”和“DR一定降方差”都不能进入VERIFY合同。[V70]

相关一手研究分别是[Waudby-Smith等的anytime-valid contextual-bandit OPE](https://arxiv.org/html/2210.10768v3)和[Dudík、Langford、Li的DR policy evaluation](https://arxiv.org/html/1103.4601v2)。前者为适应性数据与任意停止提供统计框架，后者分析模型与行为概率结合的偏差、方差条件。上面的Hepta具体系数、时序反例与保守界由根按实际规则推导，没有把论文结果直接当作本系统已获收益。

由此得到下一条具体接线要求：在实际Decision之前记录完整π、μ、参照策略、预测器版本和候选；实际Outcome到达后先评估并保存本次信用，再把它加入下一版本训练。新版本只能在下一次预先固定的比较中贡献新的预测器信用。没有真实结果、支持不足、失败或UNKNOWN均保持原状态，不补造标签。

### 30.6 新确认的生产阻塞

Memory撤销已进入两个独立隔离资格phase的源码实现：before_input用真实owner撤销并保证0FD；after_input只在原65 B＋1FD send实际返回、完整admission及四层guard释放后调用真实revoke。它不能据此声称子进程尚未计算；worker终态、撤销原返回和最后fresh postcheck分别保存。当前该源码尚待根审与新epoch原生资格，不把它算作已通过的5acb功能。

Artifact撤销存在更深的接线缺口：当前生产publication事务只接受Register；Revoke不能借该流程再追加Register来冒充有效撤销。现有lifecycle journal也没有替代research owner实际CURRENT、witness和独立floor的持久事务。需要独立、可恢复、可跨重启验证的撤销路径。

角色撤销同样不能只调用内存中的rotate_trust。当前namespace的cold-open仍接受固定generation1及固定identity/trust floor；下一代root签名、持久拒绝floor与cold读取语义必须一起接通。Memory的负例不能被用作这两类撤销的证明。[V71]

### 30.7 A—E仍未被跨越的门

| 阶段 | 本节实际推进 | 仍须实际观察 |
| --- | --- | --- |
| A 整合 | 第七完整原生门与后续顺序闭合；Gen3＋模型保持最终源审完成；真实runtime及binding placement闭合 | 新候选四组原生门；真实learned→反馈训练→Gen3→下一任务；本次producer新模型的Available/ModelUse成功消费；各撤销边界 |
| B 系统收益 | 已有强ordinary对照保留：本套任务普通基线 16/16、冻结计数记忆 12/16、适应计数记忆 15/16，ordinary更便宜 | 同S0、同信息、同底座、完整成本下可重复的持续净收益 |
| C 机制 | 完整64帧θ诊断闭合；同cut三列实现推进；VERIFY信用时序、范围和反例明确 | 新条件Jacobian真实结果、长期保持、PERC信息与校准、ACT停止、真实独立验证收益 |
| D 结构 | 结构合同及来源边界继续保留 | split/merge、容量与稀疏连接在计入搜索/迁移/评估后胜过固定结构并在下一任务使用 |
| E 递归改进 | 明确产品改进与改进器改进分离 | Hepta自行产生的后代改进器在新任务族、相同S0与全部预算下提高改进效率 |

当前这些代码由协作研发产生，不能称为Hepta已经递归改进了自己的改进器。七类功能角色也不能代替上述实验门；增加类型、扩大规模或换成更像生物的命名，均不会自动闭合它们。

Colab原请求仍是submit 1、kernel 0、allocation/ownership未确认且需要用户交互认证；Kaggle原请求403。继续优先使用这些资源的合法可用路径，未换账户或重复提交来绕过当前状态；可用Desktop负责原生工作，ROG负责已冻结科学诊断。此前公开的GitHub检查点和旧bundle不含全部新工作，不能声称main已更新或新结果已采用。

### 30.8 本节证据索引

| 编号 | 完整原件与代码 |
| --- | --- |
| V64 | 根qualification-results/native-v8-revision-gate-20261208-v1，70项complete-originals、原RESULT/POSTFIX、完整archive、ROOT-COMPLETE-ARCHIVE-REVIEW；根提交3a0368e4f。 |
| V65 | 根review_e239_and_binding.py、review_5ac_postformat.py、ROOT-SOURCE-BYTE-REVIEW、ROOT-FINAL-POSTFORMAT-REVIEW；完整首次本地审计失败保存；根提交790091779。 |
| V66 | 根retained-transport-runtime-20261208-v1、model-binding-identity-e239-20261208-v1原REQUEST/START/STATUS/READ；Cells 81c5、47cccc与76aa8922原件。 |
| V67 | 根model-binding-fixture-5acb-20261208-v1；完整stage/placement原件、actual RESULT和h读回；安全stager根120dd3512，validator/checker runtime 9f8e1fe6。 |
| V68 | Dynamics 02e77cd4原metadata；根review_full64_originals.py和theta-full64-fd-root-word-review-20261208-v1.json；实际大数组仍在远端完整保留。 |
| V69 | Dynamics e7edd4b3设计、6bcf45e9条件列、f8ef590e contraction、a9a0cc8d observer、8fcdee1a trace/store、a1445b3c trial；未声明新数值执行。 |
| V70 | 根verifier-credit-v1/METHOD.zh-CN.md、exact_check.py、EXACT-CHECK-RESULT.json；真正有理数推导核验，0任务样本和0采用。 |
| V71 | Cells 98c4a382与1ff2e93a的Memory资格源码；49e5dc92普通成功/负例输入协议仍在准备，未运行新链；Artifact/roles实际接口审计保留为开放阻塞。 |



## 三十一、Hepta 七类细胞与普通执行器的新增实测

这轮工作回答了三个此前只能定性讨论的问题。冻结的动力学改动在训练点上可以消除六项指标的冲突，但预登记的未见后缀实验只通过 1/6。采用外部执行结果给验证器分配信用，在熟悉软件任务族上得到可重复的正效应。在一套刻意构造的数值与字符串干预上，规格和源码的字面值绑定可以恢复感知编码已经丢掉的信息。本节的学习、保持和迁移结论各自限定于实际运行的后端和任务。

## 系统级问题

主线清点固定于 494689d10dde0883f9140b9ed6c42f1c97833fac，覆盖 11,575 个文件、49 个 crate、40 个所有权模块。已清点 7,341 个远端分支名，并对与目标相关的分支、实验和正常执行路径逐项取证。历史全部分支逐行复审和全部既往模型重训均未完成。完整仓库快照、11,024 文件的原生投影、某份编译出的二进制以及可恢复的外部模型资产是四种不同证据。

现有事实支持把 Cell 当作有界的、有状态的事件处理单元。公共合同包括带语义版本的输入输出、私有状态、权重与学习器、时钟、资源和生命周期。先保留感知、记忆、预测、决策、执行、验证、学习发育七个功能角色，并复用已有的表征、状态动力学、生成三族后端。保留确定性的检索、事务和环境事实检查。一个角色可以有多个实例或计算实现，多个角色也可以共享同一编码器。是否增加第八个角色取决于现有角色表达不了哪种因果功能，以及新增角色在独立实验中抵偿了多少训练、通信和恢复成本。

共同起点下，普通控制器可以把七个细胞的状态组成一个乘积状态，按相同的执行顺序和随机数模拟它们。分解本身不能给出超越所有普通 agent 的计算能力定理。Hepta 可检验的比较优势是单位预算内获得更好的迁移、保持、可验证性及后续学习效率。已有 16 项软件任务上强普通基线 16/16，冻结的普通计数记忆 12/16，继续更新的普通计数记忆 15/16。四项迁移任务全部打平。普通路径成本更低。阶段 B 的正向结论仍缺少证据。

## 动力学与真实读出

从同一个物理时间 1 秒的状态截面开始，对两个输入种子、两个模型种子、HCSN、tanh 和 ordinary_linear 三种后端构成的 12 个点，考察自回归、交叉回归和条件对数速率三个方向。保护量是两个网格乘两个任务族的四项风险与网格误差，另有总目标 J。精确有理数线性分析在两个 HCSN 点找不到共同下降方向，保护锥只含零向量。两个点的归一化扰动半径分别约为 0.000504 和 0.001220。全程真实有限差分在两档尺度产生的 24 个分类全部与解析分类一致，支持集也全部一致。23 项落在充分误差界内。余下一项是 930827–860201 的 HCSN 粗步长，实测比界大 3.72 倍，分类仍相同。

真实循环扰动实验运行 216 条轨迹，得到 13,824 个物理帧、20,736 次细步、103,680 次原核调用。832 个分组尺度检查通过。288 个非零有限差分的符号符合原导数。HCSN 一个点的概率阈值在扰动中被跨越。三个重叠掩码各有三个位置受影响，不能概括为所有点光滑。完整轨迹归档 4,363,089,920 字节，此处提供其执行与数值原件索引。

固定原读出矩阵后加入两个真实自由度，分别缩放所有输出和区分两个输出族。36 项事前组合中 16 项有合格有限方向。保持原训练点不动、实际重算有限步的结果如下。

| 同一训练截面上的实测 | 只改物理状态，六项全降 | 同时改状态和固定读出，六项全降 |
| --- | ---: | ---: |
| 条件速率，4 个事前合格点 | 0/4 | 2/4 |
| 循环参数，12 个事前合格点 | 4/12 | 5/12 |
| 合计 | 4/16 | 7/16 |

联合方案新增 5 个通过点，同时失去 2 个原来通过的点。此前三维方向受阻的一个 HCSN 点也在真实有限步上通过。单独用相同训练标签给每个端点拟合两个增益，可把结果提高至 13/16。部分裕度只有约 10⁻¹⁸，这组拟合不能用于估计迁移率。剩下三例的两网格风险区间不相交。以保存的 FP64 输入为精确有理数，在两个凸二次风险多项式之间构造了共同分隔点。三例均证明同一个族增益不可能同时保持两项风险，即使去掉人为保护裕度也成立。在标准 binary64 舍入、无降精度计算和预定增益区间内，各例还满足单独计算的保守舍入界，最小分隔幅度为该界的 79.31 倍。这个结论限于所验证的端点和增益族。

### 六个未见后缀

在新输入和标签生成之前固定了两个在训练中通过的普通线性模型，六个从 SHA256 派生的种子，以及原仓库的公共输入生成器、两档网格和四种处理方式。先运行 48 条独立轨迹、封存 32 份数组文件，再由独立程序重算两种积分精度的目标并调用 48 次原评分函数。两种教师精度最大差 6.41×10⁻¹⁴。所有评分预测与先封存的预测逐位相同。统计单位是后缀，两模型共享同一后缀。

| 新后缀 | 两模型联合改动相对各自基线 |
| --- | --- |
| 0 | 两模型 J 下降，两网格第一输出族风险上升 |
| 1 | 两模型六项全部下降 |
| 2、3 | 两模型 J 与四项风险全部上升 |
| 4 | 两模型 J 上升，一方四项风险上升，另一方三项上升 |
| 5 | 两模型 J 下降，两网格第一输出族风险上升 |

联合改动只通过 1/6，只改状态和只改读出各通过 0/6。12 个模型与后缀组合的网格误差全部下降。网格一致性不能替代任务风险。盲轨迹全流程约 35.69 秒，随后的独立评分约 0.83 秒。两项费用均未抵扣此前候选搜索。两份已知训练材料的额外交叉回放也得到跨材料 0/8。两份材料原先选中的是相反的速率端点。一个材料上的不可行证书应绑定它实际使用的端点。

## 软件感知、记忆和独立验证

直接调用仓库的六类程序构造器和独立子进程执行器，只有实际契约测试的返回可以提供正确性标签。熟悉的四个任务族包括限幅、区间计数、保序去重与滑窗求和。两个新文本族是切分清洗和前缀移除。公开源代码上的 128 桶语法特征和 1 个截距构成低成本 ridge 头。它只接受 64 条实际执行的训练程序，下一批沿用相同的权重字。SHA 排序是无训练对照，执行到首个实际正确结果为止是独立检查对照。

| 任务面板 | 普通 SHA 首选正确 | 学习器首选正确 | 发生了什么 |
| --- | ---: | ---: | --- |
| 第一批，熟悉四族 | 29/64 | 56/64 | 多 27 次 |
| 第一批，两文本族 | 22/32 | 16/32 | 少 6 次 |
| 第二批，熟悉四族 | 84/192 | 166/192 | 多 82 次，风险差的随机化同时区间为 +39.58 至 +42.71 个百分点，指标方向为成功率 |
| 第二批，两文本族 | 50/96 | 48/96 | 少 2 次，同时区间为 −15.63 至 +11.46 个百分点 |
| 第二批，六族合计 | 134/288 | 214/288 | 多 80 次，同时区间为 +20.83 至 +32.29 个百分点 |

第二批先封存每个模型的选择，再对 288 个独立公平随机动作的事实反馈估计成效，封存估计后才执行全部另选动作。事前给定的双向条件要求同时确认熟悉族正收益和两个文本族负效应，第二项未达到。完全检查后两个排序均能解决 288/288，对已实际执行的程序按两种次序重放，普通次序需 442 次，学习次序需 362 次。这是回放的检查次数，两种排序各自的全程 wall 未以独立 AB/BA 方式重新测量。两批共实际执行 832 个程序，检查 25,872 个输入，分别耗时约 5.44 秒和 11.37 秒。

随机化证书使用二值结果。在两策略选择不同的样本，若随机执行学习器动作，取 Z=2Y−1；若执行基线动作，取 Z=−(2Y−1)。策略相同则 Z=0。令 K 为整批实际成功次数差，h 为策略选择不同且两潜在结果相同的个数。条件于固定潜在结果，有 ΣZ = K + 2 Binomial(h,1/2) − h。逐个 K 枚举允许的 h，用整数上、下尾概率反演区间，再对三个面板做同时覆盖校正。全量执行另一动作独立给出了该有限面板的真实 K。此法要求二值、两动作、已冻结策略和独立公平随机化，不能从一次被选动作推出某个个体的反事实结果。

随后专门改动每对程序里的一个关键字面值。48 对的两个候选在原语法编码上逐位相同，原测试却全部给出相反的标签。对任意只读取该编码和同一公开规格的分类头，96 个候选中至少有 48 个错判。冻结头以 SHA 打破平局，首选 25/48。只读取公开规格和程序里的类型化数值、字符串对应关系，首选为 48/48，零平局。六族各自 8/8。这是受控干预，未估计此缺陷在自然仓库中的流行率。

把这批已测量原件明确转作离线训练材料，仓库原有 BoundMemory 的两种模式各先接纳 64 条旧族事实，在另一个进程冷恢复并增加 32 条文本事实，然后在第三个进程再冷恢复，在预先固定的 48 对新参数程序上测试。两种模式都是旧族首选 32/32 保持，文本族 8/16 变为 16/16。原有已知分数分别 37/37、35/35 完全保持，两个旧族排序集合都是 32/32 不变。新增后的输出仍标为 uncalibrated。无训练的公开字面值对照也达 48/48。保持结论属于这两个可重放的计数字典，神经 LoRA 长期保持仍需在同一时间序列上单独测量。

## 七类角色下一开发单元

| 角色 | 本轮可兑现的机制与下一项实验 | 推进标准 |
| --- | --- | --- |
| PERC 感知 | 在普通软件观测中传递原文、类型化字面值及其规格绑定。令相同维度预算的 pooled 与 token/slot 两路同时处理未见文档和模板。 | 同源重复不跨切分。分列报告拒绝率、选择性错误、校准和在线时间。 |
| MEM 记忆 | 保留原文与出处的快速写入，真实恢复时重建计数。将相同的“旧族→新增→冷恢复→旧族回归”序列交给神经适配器和确定性检索。 | 对比已验证的计数基线，分别通过新知识获取、旧能力保持、撤回传播和成本。 |
| PRED 预测 | 保留物理时钟、内部网格、公共输入材料和读出四个独立因素。新材料风险与网格误差分别验收。 | 新后缀独立封存，在拟合前确定保护裕度；多种输入和时长都不退化才采用。 |
| DEC 决策 | 把校准区间、用途权限、检查成本传给排序器。在事实可复核时，以不同次序执行实际检查并实测全程成本。 | 熟悉、新族与未知状态分别使用强普通对照；含等待、搜索、弃权和冷启动。 |
| ACT 执行 | 继续真实软件程序与工具反馈路径。以真实状态、同成本置乱状态、重置状态和强确定性停止规则做因果消融。 | 正确停止率、过早停止、重复效应、真实目标达成及尾延迟。 |
| VERIFY 验证 | 已有真实模型双底座比较。新增独立外部事实、事前冻结选择、选中动作随机化和完整结果复核。下一步把共同来源的验证偏差与真实模型费用纳入。 | 所宣称的收益须在预定任务族和完整成本上成立；同源同错单独记录。 |
| LEARN 学习发育 | 生命周期保存父权重、学习器状态、全部反馈来源和预算。先验证一项结构提案在普通对照与后续独立任务上可采用。 | 同时覆盖训练、来源撤回、下一任务调用和成本；再用同一初始系统比较代际改进算子。 |

计算神经科学给出了可操作的干预。2026 年的状态空间模型研究把已有时间基与读出适配拆开；gBTSP 的网络工作把较慢的信用信号与局部可塑性结合；Dohare 等人的持续学习实验记录了有效秩、活性和继续学习能力的退化。Hepta 可以据此测量固定状态/固定读出、延迟信用、低活性单元和慢巩固各自的作用。AIDE² 的八天实验给出了替换改进器后继续评测的参照。Hepta 的阶段 E 仍需自身产生后代改进器，在同一批新初始系统、同一总预算和未用于选型的任务族上比较改进效率。

一手研究：[状态空间模型](https://www.nature.com/articles/s41467-026-79286-y) · [gBTSP](https://www.nature.com/articles/s41467-026-79000-y) · [持续可塑性](https://www.nature.com/articles/s41586-024-07711-7) · [AIDE²](https://arxiv.org/abs/2609.26457)。

## 三十二、第二轮盲测、隐藏工具环境与正常入口

截至纽约时间 2026 年 12 月 8 日 21 时 12 分，本轮对话中的连续研发已经超过 20 小时。实验先固定输入、干预和门槛，再保存原始返回。经过两轮独立测试，当前动力学改动仍不具备跨材料稳定采用的依据。

| 阶段 | 实际进展 | 尚缺的证据 |
|---|---|---|
| A 正常学习闭环 | 在 ff4c9720 上修复编译错误和有缺陷的守卫测试。1,237 个核心、9 个 CLI、1 个保留场景和 1 个外部绑定测试均通过。普通 CLI 首次完整构建输出 938,253,104 字节。 | 构建后的格式修复、源与二进制重验，四条与七条命令的真实外部模型测试，采用后下一任务实际使用。七条命令覆盖的角色仍不完整。 |
| B 系统收益 | 对 8 个新的私有 SQLite 工具映射做同信息三组比较，确认了保留新证据的作用。强普通学习器达到相同上限。16 个算术程序任务有可证明覆盖所有整数的普通策略。 | 同底座、同起点、同信息和完整预算的真正七角色原生组，以及在更强普通对照上的净收益。 |
| C 机制 | 用第二轮盲测和同材料四臂找出状态与读出冲突。对 144 个软件任务冷恢复一个由开发标签选择的感知策略。真实程序执行确认首次选择改善，开发成本尚未回收。 | 动力学迁移、执行策略净收益、真实模型的独立验证信用、跨会话神经记忆保持仍缺系统证据。 |
| D 发育 | 软件模型的等距拆分保持预测，简单重复等价于改变正则。八个有限规则子集的比较能选取新的感知策略。 | 真实原生结构分配、迁移及新任务收益超过固定结构和普通强策略，计入全搜索成本。 |
| E 递归改进 | 确认普通原生自模仿入口能训练一代动作头。另在独立软件研究路径上冻结和传递实际优化规则，匹配起点和预算后留出任务回退。 | 原生后代真的产生并传递新学习规则，在独立新族相对最佳普通控制提高效率。 |

### 第二轮状态及读出盲测

基础轨迹、只变状态、只变读出、联合改变四种情况在同一批目标上交叉评分。两份原模型相同，每轮的六份新输入独立生成。第二轮在查看目标前封存了 48 个轨迹、48 个预测、32 个数值文件。评分方完整核对 140 个数组字段并独立取得 12 次教师返回。第二轮增加族内线性读出的自由度，在两份旧训练材料上，四种固定头方案中的每种都实现六项指标严格降低。随后冻结方案。

| 预先登记并封存的候选 | 只变状态 | 只变读出 | 状态与读出一起改变 |
|---|---:|---:|---:|
| 第一轮，对角读出 | 0/6 | 0/6 | 1/6 |
| 第二轮，族内混合读出 | 0/6 | 1/6 | 1/6 |

第二轮单改读出通过第 0 个环境，联合改动通过第 4 个环境。额外事后取第二轮原状态与目标，让旧对角头在同一材料上真实评分 24 次。旧联合头本可通过第 4、5 个环境，新联合头仅保住第 4 个。在第 5 个环境，模型 860201 的目标和四项风险都改善，网格指标偏差比基线高 3.23 × 10⁻¹³，触发预登记的零容差门槛。这个量很小，不能据此判断实际损害的大小，也不能在看过结果后追溯更改门槛。

用归档的实测数做精确有理数凸几何检验。假设可预先看见全部后缀和实测结果，在三种非基线干预之间选择，第一轮最优也只有 1/6 个环境能让两模型六指标全部严格改善。第二轮确定性选择最多 2/6。若允许每个环境随机选择一个完整策略并按期望损失评价，上界为 3/6；允许两模型分别选混合也仍为 3/6。这是对已测干预集合的上界。中途得到新观测后改变策略以及真正的新动力学，均需独立实验。

追溯训练拟合发现，限定四个原对角自由度与预先枚举的四种族内交叉坐标，负端点最少增加一个交叉坐标，正端点最少增加两个。相应五维和六维候选在两份旧材料的八个原始评分中全部严格通过。这个最少坐标结论只对固定训练材料、特征和坐标族成立；同一研究的盲测给出了迁移失败的直接证据。

[第二轮盲评原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2ba59819a738d3b1d7450d51c272e6370c4e3b0b/qualification-results/continuation-20261209-v9/dynamics/BLOCK-FRESH-SUFFIX-RESULT.json) · [先知选择上界与有理数证书](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea10421c63621360fabbd4886aa8209a96004b96/qualification-results/continuation-20261209-v9/dynamics/SUFFIX-ORACLE-BOUNDS.json)

### 同信息的真正适应性普通对照

八个独立环境各有一张未知的随机一一映射，令同一个不透明工具符号执行不同运算。每个环境建立三个初始值相同的 SQLite 实例。三组均看过同样七次真实试探。冻结记忆只保留前四个响应，适应记忆保留全部。普通对照用独立的位掩码匹配程序恢复所有与公共观察相容的绑定。每个选择均在真实数据库上经过读取、暂存、重读、提交和末次重读，或在信息不足时拒绝执行。

| 对照 | 完成目标 | 数据库调用 | 冷策略进程 |
|---|---:|---:|---:|
| 保留四个响应的原有记忆 | 32/64，八个环境各 4/8 | 248 | 72 |
| 保留七个响应的原有记忆 | 64/64，八个环境各 8/8 | 376 | 72 |
| 同信息普通精确匹配 | 64/64，八个环境各 8/8 | 376 | 72 |

四个有辨识力的观察使余下四个符号有 24 种一致映射。七个观察使最后一个符号也被唯一确定。两种独立枚举算法对可行绑定集和绑定总数逐次一致。八张映射是独立实验单位。这一任务给出可靠的学习必要性和强普通基线，但原生七角色仍未参与同组实验。以前报告的 16 项算术任务中，12/16 和 15/16 两组也都是冻结和继续更新的普通计数记忆。此处更正第三十一节对两组身份的简称。

[隐藏工具环境结果与公开原件索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/adf0dffa1083b0d8e6b07d3580a540770514f50f/qualification-results/continuation-20261209-v9/hidden-tool/HIDDEN-TOOL-PUBLIC-INDEX.json) · [普通算术程序的全整数证明和原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/12abb61065377d44c90a42b658bad9f2fd1facb4/qualification-results/continuation-20261209-v9)

### 感知、行动与发育的收益应分别计量

在新开发集，改变规格常量的程序可加入无关的常量表达式、死分支或不被读取的局部赋值。真实运行 36 个程序后比较八种已固定的屏蔽规则，最少只需屏蔽两种节点就能在开发集首选 18/18 个正确实现。冷进程恢复该策略并交给原仓的 rank_and_check，外部检查执行原封不动的源码。144 个新任务三组都最终完成。旧感知策略首次选对 107 个，恢复策略和直接写定三条规则的普通策略均为 143 个。真实执行检查分别为 181、145、145 次。外部独立普查另外执行了全部 288 个候选，检查结果一致。含开发成本后，恢复策略比旧策略多用 1.637 秒。单次固定顺序冷运行的墙钟只作描述。第一次开发尝试在屏蔽内容后产生空语句块，测试集尚未生成；已保留该错误，修正感知器用 pass 占位后重新执行同一开发集。净成本数字取完整的成功运行，先前失败尝试的成本还未计入。

唯一共同的错误是仿射截断任务。规格是乘以 808、加 6、截断在 [−3, 5]。把上界 5 写成 6 的错误程序仍使用了四个属于规格的数字，公共感知给两个候选同分。这给出一个可干预的后继研究问题，即字面值与运算角色的对应关系。当前结果只适用于受控六族构造。

独立的先前行动顺序试验在 72 对混合任务上做四次真实冷启动，四组均解出全部 48 个可解对，拒绝全部 24 个无解对。普通排序要检查 105 次，学习排序要检查 100 次。两个配对推理合计节省 0.178 秒，计入原训练后净节省 −1.178 秒。另把真实岭回归的一列等距拆成四列或直接复制四列。等距拆分保持模型，直接复制相当于折扣该坐标的正则。384 对真实软件候选上，所有首选均保持原样。参数数目变化未给出结构采用收益。

[行动、结构与原始执行证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12abb61065377d44c90a42b658bad9f2fd1facb4/qualification-results/continuation-20261209-v9/CHECKPOINT-3.zh-CN.md) · [感知开发和冷采用的预登记](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f956fa2d3c3d669fa1e9bab68c2715b8424fde5/qualification-results/continuation-20261209-v9/perception/PERC-SEMANTIC-ADMISSION.md)

### 与神经科学的联系

小鼠视觉皮层的长期数据支持跨会话潜在表示对齐有助于解码；另一项皮层数据与模拟研究发现少量较大调谐变化时，适应性读出可以利用漂移的统计结构。这给 MEM/PRED 一个可辨识的比较。分别冻结读出、只用过去会话的锚点估计对齐、允许使用真值的诊断上界，同时报告同一状态被读出的可用信息和未来任务改善。持续学习的新任务曲率研究也提示可用加权 Gram 谱检查可训练方向。现有原生两行训练样本的 BCE 数据曲率秩最多为二，加入正则可使总 Hessian 满秩；仅凭这两行无法推断整个器官可塑性丧失。

[Shen 等，长期神经元追踪与对齐](https://www.nature.com/articles/s41551-026-01780-x) · [Micou 与 O’Leary，皮层漂移统计](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1014297) · [Prakash 等，持续学习与谱退化](https://proceedings.mlr.press/v306/prakash26b.html)

### 学习算子继承与代际收益

原生 hepta-operator-self-imitation 能保存、检查和冷调用训练过的一代动作头。现有 selector 能对外部已评估候选做选择。在本次核实的路径内，二者还未组成一个由后代自己改变更新规则的循环。固定 BCE 算子的控制实验说明继承起点的重要性。四个起点分别已训练 0、4、8、12 步，再达相同损失只需 17、13、9、5 步，合计均为 17 步。相同起点、相同 12 步预算后标为父代和子代的同一算子，四个构造任务的增益差都是零。

在独立研究程序中再做真正的两代小型候选搜索。三类软件任务用于搜索，三类不同的任务仅在冻结候选以后确认。360 个软件程序子进程实际获取外部标签，搜索 120 个、确认 240 个。两组每代分别评估四个候选，两代各八个。每候选相同初态、12 步和相同数据。普通组只改学习率，另一组还可继承动量或平方梯度参数。规则组首代选动量和学习率 0.25，次代冷读后保留动量，把学习率变为 0.125。只有学习率的普通组先选 0.125，再选 0.0625。每个组搜索消耗 5,760 个梯度样本。三个未见族上规则组相对普通组的平衡对数损失分别高 0.017149、0.017146 和 0.015361。24 个留出块中，二代规则选对首个程序 3 次，普通学习率搜索 6 次，固定根算子 15 次。可执行研究程序已证明算子确实能跨进程继承更改。保留搜索前的共同起点和不变根算子后，当前选择目标没有带来代际效益。

### 七类细胞的工程取舍

| 角色 | 当前可核实的能力 | 由结果决定的下一项研发 |
|---|---|---|
| PERC 感知 | 软件特征对无关常量有可重复的反应；恢复过滤策略修复了 36 个首选。Qwen 外部特征服务每候选返回 1,024 维。 | 标出操作数在运算中的角色，单列留出域、校准与拒答代价，保持测试标签不可见。 |
| MEM 记忆 | 现有计数记忆经真实冷恢复保留旧族 32/32；SQLite 隐藏映射学全后 64/64。 | 用相同任务比较普通精确学习器、神经记忆、慢巩固和冻结记忆；逐代量化遗忘与回读成本。 |
| PRED 预测 | 有真实数值风险头和研究模拟器，两个静态读出候选各仅盲过 1/6。 | 对有公共锚点的输入前瞻检验时序对齐，分别记录状态、读出、真实目标和校准。 |
| DEC 决策 | 已有原生版本化选择权，隐藏工具实验能在不确定时拒绝。 | 比较同一观测与同一底座上的普通、冻结模块和可学习模块。预算包含重新探测、退让、失败及恢复。 |
| ACT 行动 | 原检查器按真实反馈停止，72 对任务上全部可解对都完成；模型排序省检查但尚未回收训练成本。 | 实际环境状态决定继续或停止，列入无解和可恢复错误，验证下一步合法性及单位成功成本。 |
| VERIFY 验证 | 288 对真实检查中，熟悉族的首选改进可由独立随机反馈确认，两个文本族区间跨零。 | 同公共观测、同推理调用比较原始语言模型头和冻结风险头，以外部执行给所选动作打分。 |
| LEARN 更新及发育 | 原生可拟合读出，研究程序可冷继承候选规则；两代规则搜索在三个新族均退步。 | 固定根算子和同开销普通搜索都作对照，将实际任务效用、校准、保持和搜索成本写入采用条件。 |

一个可部署的干细胞原型应统一消息格式、数值状态版本、能力边界、反馈来源、预算和可恢复生命周期。可学习后端可按表示、时序状态和生成/执行三类复用。七角色作为当前的最小工程对照集合保留，目前无证据能给出最优细胞类型数。代码更改应优先集中在正常入口如何拥有状态、选择权、外部验证和采用回执。仓内已有可复用原件和若干失败的候选，现有实验不足以支持全框架重写。

## 三十三、原生应用的真实停止边、同底座模型比较和 HCSN 软件记忆

### 正常模型应用

固定源码 ff4c97204c76e87974c913ef6dcc5b47cd1bef53 的编译前测试为 1,248/1,248。普通 CLI 构建用时 575.724 秒，四个 crate 自动修复 792.670 秒，格式化 13.474 秒。自动修复改变零个文件，格式化改变 109 个文件。普通二进制在两次全量读取中均为 938,253,104 字节，SHA-256 为 5f3c035bc51a019085d1aa76f01bd9df76cbb745f88d1d5823a1e6f9d1be02e8。测试和二进制绑定到实际编译源码。格式化后没有重新编译或重跑门禁。

| 已执行的正常应用 | 可核实的进展 | 本次停止位置 |
|---|---|---|
| 四命令模型可用性试验 | CREATE 退出 0。TRAIN 实际接收 14 条来源，创建一份 Memory 并得到一个 Replay 授权。内部数值模型更新用时 38.895 秒，五类更新后检查通过。 | 发布时 DERIVED-RETURN 报 ValidityWindow。两个真实 60 秒角色窗口已经接近截止，返回文件时间分别晚 6.49 秒和 5.79 秒。外层 TRAIN 退出 1，后两条命令未执行。 |
| 七命令跨代软件试验 | CREATE、PROGRAM、TRAIN、COLD 依次退出 0，用时 0.341、31.474、73.911、0.120 秒。第五条 LEARNED-PROGRAM 得到原模型的两个真实分数 0.04747717 和 0.04771109，保存了抽样原件。 | 记录 Decision 时 append_admission_error 与 model_postcheck_error 均报 Expired。第五条用时 106.191 秒，真实 Decision 数为零。第六、七条没有启动。 |

四步试验中，一个数据集回调的 20.416 秒里，66 次 Memory 当前有效性检查累计用时 15.601 秒。七步试验中，受保护时钟在进入抽样时仍有 24.430 秒，后续追加阶段耗时 25.057 秒，数值评分本身只用 0.612 秒。四步统计来自不同的内部阶段；文件落盘时钟仅用作参考。不得将已返回分数、完成的训练或已记录意图视为已取得发布或执行权限。后继修复需保留当前撤销、绑定与截止检查，再用新的普通命令、真实权限和冻结工作负载复验。源码额外实现了目的限定撤销及崩溃后冷恢复，独立原生候选 1d43f603d40b53e5c9c3218d45874e9ea7f86e92 正在单独验证。

### 同底座、同调用数的独立软件执行

从六个软件模板各生成两个未见任务，在读取外部标签前冻结 12 对候选。普通 Qwen YES/NO 头与同底座冻结风险头都执行同样的特征和语言模型操作，每臂 48 次前向、7,818 个输入 token、12 个选中程序实际执行。普通头 3/12 成功，冻结头 9/12。逐任务对应有 7 项仅冻结头成功、1 项仅普通头成功、2 项同成功、2 项同失败。普通头和冻结头分别耗时 107.120 秒与 104.888 秒，CPU 分别为 186.054 秒和 184.764 秒。此前冻结头的训练成本未计入这次推理。对八个不同成败的任务作双侧精确符号检验得到 0.0703125；小样本幅度及方向都应在新的预登记任务族上复核。

两个策略在各自所选动作上的 Brier 分数为普通 0.210946、冻结 0.446464。两个策略选择了不同动作；全 24 个候选中共有 20 个已被实际检查。在这相同的 20 个有标签候选上，普通为 0.414426、冻结为 0.312619。对余下四个未知标签分别枚举二元真值并累加最优及最劣差异，得到全 24 个候选的 Brier 差值（冻结减普通）严格落在 −0.119403 至 −0.078141 内。由此可以同时确定两件事，冻结头在这个共同候选集合上的预测误差较小，在自己选择的动作集合上误差较大。这个有限面板界保留了全部四个未知结果，不需要补执行未选动作。Brier 同时受区分能力和概率校准影响。跨域校准仍须单独检验。

本次是具备真实外部信用的两个冻结策略比较。阶段 B 要求的可更新完整七角色系统、同总预算和跨任务保持仍未通过。

### HCSN 接入真实工具选择

独立生成 96 个 SQLite 工具环境，各有未知的一一映射。每个环境随机抽取七个不同令牌，数据库在输入 11 上实际返回观察，共 672 条带来源的返回。使用公开令牌与公开运算结果组成原 HCSN 的事件，不提供私有映射或盐。64 个训练环境拟合一个固定的多输出岭读出。32 个未见环境在冻结真实读出后运行。对每个请求的目标变换，各策略在输入 13 上真的调用所选工具。共 1,024 次选中动作判分。

| 策略 | 正确工具选择 | 与问题有关的差异 |
|---|---:|---|
| 真实 HCSN 即时状态和冻结读出 | 45/256 | 相对普通序列模型多 14 次，按独立环境计 15 胜、13 平、4 负。 |
| 同一 HCSN 多过四个无观测帧 | 33/256 | 相对即时状态少 12 次，按环境计 11 胜、5 平、16 负。 |
| 同观测、同标签的普通序列岭读出 | 31/256 | 直接读取七对公开标量。 |
| 同信息普通精确关联记忆 | 256/256 | 八个绑定由七个实际返回及已知一一关系完全确定。 |

真正发生了 96 次原状态恢复、1,056 个原生状态步和 192 次公开特征读回。每个特征读取 4 × 226 个数。这里使用真实 HCSN 数值状态后端和真实软件环境；完整七细胞原生管线仍未接入。该试验检查非破坏性工具选择，前一节 SQLite 任务另行验证带提交的真实操作。

事后把三个学习读出的原有连续分数各自约束为最优一一分配，每世界穷举 8! 种选项，分数计算和既有外部动作保持原样。即时 HCSN 正确数从 45 变为 42，延迟 HCSN 从 33 变为 35，普通序列从 31 变为 33。消除重复选令牌没有修复即时 HCSN 的记忆缺口。额外分析公开真实返回还给出精确普通查询下界。在八个不同变换、要求确定正确并只允许逐令牌鉴别试探的接口中，请求 d 个不同目标时，最少平均试探次数是 9d/(d+1) − d/8。剩余令牌在公共历史下可交换，最早停止点等于最后一个被请求变换的出现位置与 7 中较小者。该结论以全 40,320 个排列验证；在真实八个环境的 448 个公共历史和目标组合上，原规划器的确定选择逐个一致。

工具判分时工作卷耗尽。事前选择封存后，先逐库比对所有历史事务和完整性，将已保存的 570 次选中调用按原请求、返回和授权重新联结。随后只执行剩余 454 次。最终 1,024 份均为唯一真实的已选动作。评分进程从这一恢复点计量的成本没有包含失败进程已消耗的全部墙钟，不能用于声称端到端加速。早期一个 ROG 启动请求返回 UNKNOWN，另一个因数值运行时环境不匹配在建立轨迹前停止。有效科学运行保留了原要求的全部单线程环境。

### 神经状态对齐能否保护真正任务

使用两个真实 HCSN 实例分别充当历史参考和当前读出者。把四通道公开校准事件送入两实例，只用当前或过去公开的响应，估计八组细胞对应关系，再冻结映射。六个新材料在新测试事件生成前封存。两方向、两套物理网格与历史固定映射及身份映射交叉比较。预登记的组合门槛要求两个方向均优于两静态对照且守住所有指标。

六个材料的未见状态匹配误差均优于身份映射，剩下原误差的 17.38% 至 32.66%。新的因果锚点在三处产生不同排列。该方法在六个材料中通过完整任务保护门的数目仍为零。与身份映射比较，两方向共 12 个比较只 1 个全过；与全局历史映射比较 0/12，网格误差在这 12 个比较中均上升。即使事后获得两个实例全部未来状态用于求映射，与身份相比也只 2/12 全过。真实运行 24 条轨迹、3,456 个细步、20,736 次数值内核和 48 次原任务评分。

设新预测 f、基线 h、参考会话冻结读出 r 和外部真值 y 全部在同一输出单位。真实平方风险差等于公共函数匹配差 ||f−r||² − ||h−r||²，加上交叉项 2〈f−h, r−y〉。比较仅看状态或公共预测的几何误差不能控制后一项。若过去的独立校准能在未来任务上保证 ||r−y||≤ε，则公共误差下降超过 2ε||f−h|| 是一个充分条件。当前证据没有确立跨材料的这个界。新比较已改为同时使用双向任务函数和跨网格信息，在未来真值封存前选局部功能对齐。

2026 年《Nature Neuroscience》的神经群体编码研究考察共享潜在任务怎样与编码轴和决策泛化关联。Hepta 的结果提示需要辨认任务相关读出轴，最后由外部任务实际判定收益。[原始论文](https://www.nature.com/articles/s41593-025-02183-y)

### 直接以任务成功选择后代规则

独立的第二轮算子实验把旧六个模板全部划为开发。留出测试使用同一真实 SQLite 后端的三个行为场景，分别考察重复提交、跨进程恢复后提交和试探后回滚。180 个独立策略进程执行了 360 次事务。四种受控搜索交叉改变选择目标和可继承规则，得到 18 个留出块。在直接用任务成功选取赢家时，可继承成对更新规则与只搜学习率均为 7/18，逐块全部相同。成对训练改善代理对数损失，从 0.896675 降至 0.689776，却未改善任务结果。只搜学习率且按代理损失选择为 1/18。当前可见收益来自选择目标更贴近外部任务。更复杂更新规则的增益仍为零。这三个场景来自同一后端，不能算作三个独立软件生态。

HeptaRuntime 原 Colab 请求继续返回未观察到属于本任务的内核分配，原 Kaggle 请求在既有账户仍返回 403 PERMISSION_DENIED。原生应用及真实 Qwen 比较使用 Desktop，科学状态运行使用 ROG，SQLite 公开观察和外部结果在隔离本地进程运行。GitHub API 在 02:35 UTC 返回账户速率限制。新测量保有数值原件、冻结摘要和独立设备上的记录，已进入报告的实验与已进入 GitHub 检查点的实验分别标记。

## 三十四、原生过期定位、真实 Qwen 冷采用和结构成本

纽约时间 12 月 8 日晚，本次连续推导与实测超过 21 小时，仍有原生资格与应用工作在运行。本节使用先前已冻结的比较口径，并分别报告研究路径和产品正常入口的结果。以下证据已经写入独立研究分支，25 个新 Git 对象合计 2,074,824 字节，均在固定提交逐一回读。早前的 GitHub API 速率限制已恢复。[原生应用、数值实验与结构证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/653cb6c349f709474da3842975ed9c87c3f09a70/qualification-results/continuation-20261209-v9)

### A　原生输出的最后一道时钟门

在旧的真实二进制上，四步路径在第 2 条训练命令进入模型与岗位的双重发布检查。模型实际训练发生，5 个数值检查全部通过。观察者和评价者的有效窗已经到期，派生结果没有发布。七步路径的前 4 条 CLI 命令退出码为 0，第 5 条收到两个模型分数，但受保护的追加窗口到期。追加意图落盘时已过期约 2.043 秒。没有可数的正式决定。两条路径阻塞在不同位置。七步第 5 条数值计算约 0.612 秒，追加阶段 25.057 秒，其中 9 次记忆检查占 5.382 秒，活动范围检查占 18.656 秒。

用单独的新状态诊断原四步命令，完整采到 60 次运行时检查，跨三个位置各 20 次，共 518 个调试停点。其 12.244 秒分解中，注册表令牌与时钟 7.905 秒，消费和重新验证 3.851 秒，前沿观察 0.277 秒，回放 0.059 秒。带停点的全流程约 113.4 秒，旧应用约 85.5 秒。这些分项用于定位；停点开销使两个全流程时间不能作为优化收益比较。

从真实生成者和评价者取公有签名材料，以原验证程序做交错顺序对照。每臂 1,152 次验证，384 个正确签名接受，768 个受控单比特差异拒绝。只优化 curve25519-dalek 的开发构建，验证核在这套材料上的单次时间由约 11 毫秒降至约 0.15 毫秒。新候选 38260390 的源码树与父级比较只有 Cargo.toml 增加 54 字节。租约、受保护时钟、逐步验证均保持原合同。加速约 75 倍的范围限于上述数字签名核。其正式二进制、四组目录、真实工作进程和四步及七步普通应用的验收独立计数。[原生测量检查点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/653cb6c349f709474da3842975ed9c87c3f09a70/qualification-results/continuation-20261209-v9/CHECKPOINT-5.zh-CN.md)

独立撤销与崩溃恢复候选 1d43 的第一次 Cargo 编译遇到依赖构建缓存中的旧绝对目录。排除相应 CMake 缓存后，新实际编译持续 1,197.55 秒，揭示了不同的源码错误。恢复数据包含 Option<RevocationReceipt> 并派生 Deserialize，原有权威收据类型只实现 Serialize。三个 E0277 指向同一字段。两次均未运行到所选 Rust 测试。正式测试及普通命令须由修改后的源码分别产生。

### B、C　一次真实模型更新后，选动作与报概率得到不同结论

先从前一轮 12 个任务收集到的 20 份不同程序真实返回学习三参数残差。基线失败概率为 f，原始 Qwen 概率为 l。用 logit(f) 加上常数、logit(f)、logit(l) 的线性校正，全部系数施加单位二次惩罚。目标值由 16.828 降至 12.633，最终最大梯度约 3.97×10⁻⁹。学习器只见到实际执行过的 20 个候选，这组训练样本受先前选择影响。该环节有真实数值更新、独立验证、序列化采用决定和全新进程冷载入。

| 未见任务 | 普通 Qwen 选择正确 | 冻结选择器正确 | 校正选择器正确 | 同一完整候选集 Brier，依次为普通／冻结／校正 |
|---|---:|---:|---:|---|
| 首次验证，12 个 | 6 | 8 | 7 | 0.41768／0.32528／0.24605 |
| 冷启动确认，另 24 个 | 10 | 10 | 9 | 0.41523／0.33149／0.26828 |

首次验证按预登记门槛保留冻结决策器。确认阶段重新载入该决定，在新的公开代码上运行真实 Qwen，96 次前向、15,802 个输入 token，墙钟 210.967 秒，CPU 355.164 秒。共有 96 次选定程序执行，覆盖已采用、普通、冻结与候选四路，随后逐个执行全部 48 个候选作为共同真值。两项原 12 任务结果来自不同样本，前节 3/12 对 9/12 的数字不能移到新面板上。本研究仍使用同六类软件模板。

另在读取确认标签前登记独立的概率消费者。它对全部 48 个候选发出冻结的预测，下一任务实际选择仍由上层已有模型决定。整体平均误差下降 0.06321，按 24 个独立任务计 21 胜、3 负，预登记单边精确符号检验 p=0.00013858。对真正执行的同一批 24 个选择，误差由 0.31226 升至 0.33687。对另外 24 个选择，误差由 0.35073 降至 0.19969。所有动作 ID 与父级一致；若允许新分数排序，24 项将有 3 项改变。所设共同门要求两种误差均改善，因此没有资格将修正用于所选动作的风险宣告。这组数据 48 个标签中正反各半，恒报 0.5 的 Brier 是 0.25，优于确认组两个学习评分器的全候选均值。平均误差变化本身不足以证明有部署价值。

### C　显式记忆、时间稳定和独立信用

在新生成的 64 个双盲 SQLite 世界中，四个观察绑定允许明确保存，四个未知绑定必须由模型或对照处理。冻结头在同一后端分别获得前四个真实事件加三个空输入、七个真实事件。两者均在余下 4! 个可行分配中选择。再与部分普通关联记忆、用足七个公开事实的普通确定性记忆比较。448 次实际观察取得公共知识，四种策略完成 2,048 次独立所选工具执行，实际 HCSN 恢复 128 次、走 896 个状态步、公开读出 128 次。

| 64 个环境 | 四个未缓存目标，合计 256 个 | 加上已缓存目标，合计 512 个 |
|---|---:|---:|
| 部分普通记忆 | 68 | 324 |
| HCSN，后三个事件遮蔽 | 69 | 325 |
| HCSN，获得全部七个事件 | 77 | 333 |
| 普通精确关联记忆 | 256 | 512 |

真实状态相对匹配遮蔽对照多 8 个，按世界 19 胜、28 平、17 负，单边 p=0.43397。与条件随机排列精确零模型比较 p=0.06233。两者皆未达到登记的 0.025。原数值后端确实影响动作，实测尚不足以归因出可部署的额外记忆信息。已用原始浮点权重与原始公开特征连接两个独立面板，224 次冻结头重放、14,336 个 FP64 分数与原记录逐位相符。3,072 个封存选择在原 SQLite 所有者接口上逐条只读核对入场、公开请求与独立外部回执。此次复核没有产生新的样本。

HCSN 的另一项前瞻实验把双向任务读出与物理网格约束纳入状态对齐。在又六个未见材料上实际运行 24 条 HCSN 轨迹、3,456 个细步和 48 次评分。相对历史全局基准，12 个方向的网格误差 10 个改善、2 个持平，前一轮几何单目标对齐在相同登记规则的前一面板上曾 12 个均倒退。新一轮完整任务保护仍为 0/6；同时优于两个固定方案的单向结果为 3/12。旧锚点上 40 项活跃风险均下降，未见材料上的参考功能比较仅 28/40 有效。推论限于跨材料迁移失败。输出读出和外部真值的残差涉及交叉项，几何稳定或网格稳定不能代替实际任务信用。[数值材料与真实原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/653cb6c349f709474da3842975ed9c87c3f09a70/qualification-results/continuation-20261209-v9/dynamics)

### D　相同七个存储槽，是否应改变分配

让两个八令牌工具环境共享七个可保存事实，在每个环境对先观察 32 次需求，再做 16 个未来任务。固定结构、按频率改变分配的结构、利用同一受控需求先验的普通贝叶斯策略，各自用 384 个独立冷进程完成 384 个真实目标。检验用 24 个新环境对，三个策略均 384/384 成功。8,789 条原始 SQLite 记录完成跨进程复核。

| 每臂 384 个新任务 | 最强开发固定布局 A3/B4 | 按历史需求分配 | 普通贝叶斯分配 |
|---|---:|---:|---:|
| 任务额外探测 | 579 | 441 | 444 |
| 迁移所需的新调用 | 0 | 51 | 42 |
| 合计 | 579 | 492 | 486 |
| 计入共同流程的全部调用 | 3,603 | 3,516 | 3,510 |

经验分配真实节省 87 次调用，相当于全部调用的 2.41%。普通贝叶斯策略还少用 6 次。按环境对比较经验结构对固定结构为 13 胜、4 平、7 负，p=0.131588。额外研发和资格审计共用 5,186 次事务，超过这一部署规模内可实现的绝对补探节省上界。保留固定结构后，再对一个真实新目标冷启、补探 4 次、提交并读回。研究选择在 384 个任务内覆盖一次性额外开销作为具体采用口径。不同部署应按实际寿命和成本单位重算。在所设独立同分布需求和相同审计成本下，经验结构的期望累计节省覆盖该账单要约 27,424 个任务，普通贝叶斯约 24,080 个。它们是预算推算。[预登记结构结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/653cb6c349f709474da3842975ed9c87c3f09a70/qualification-results/continuation-20261209-v9/capacity/RESULT.json)

### E　后代的损失改善来自哪里

对前节 18 块五候选结果追加固定分数的事后分析，未新增样本。直接以外部成功选代时，两种后代在 18/18 块中的整个五项顺序一致，并且都成功 7/18。成对更新相对只调学习率的人工平衡损失差是 −0.206899，去掉每组五个分数共有的 logit 均值后，该差成为 +0.003646。成对损失在全部候选同时平移时保持不变。按实际 80% 的候选失败率独立评分，只搜学习率的 logloss 为 0.4960，Brier 为 0.15857；成对更新对应 0.6931 和 0.24997；恒报 0.8 对应 0.5004 和 0.1600。本例说明应把变化归于何种评分口径，同时保留外部任务成功、真正候选频率及计算成本。后代规则跨任务提高改进效率的证据仍未获得。

## 三十五、验证器改变交付、实际七角色边界及原生信用消费

本节对应 12 月 8 日纽约晚间的进一步实验。GitHub 默认主线在本轮回读时仍为最初固定的 494689d1；最新研究提交另外保留。第三十四节所列 Qwen、结构账本、七角色交叉验证等 39 个新增版本项共 2,901,509 字节，已在同一 Git 提交核对。[本节前半部分的可复算原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6c4ac9c6ccded1600e3f48152c7513a90b275bd3/qualification-results/continuation-20261209-v9)

### 独立测试究竟能纠正多少动作

事前冻结一种公开程序检查。它根据每个软件规格构造一个输入，独立算出预期输出，实际运行当前优先候选。若实际输出矛盾则换另一个候选。36 个新任务覆盖 6 个模板。每个模板安排 4 组标准和变体配对、1 组等价正确程序、1 组两个变体，正确与否直到运行独立检查器后才计入。五路各有一次真实检查，所有最终选择先封存，随后执行每一路选定程序，再运行共同的完整候选普查。

| 同一 36 任务 | 检查前成功 | 经一次公开检查后成功 |
|---|---:|---:|
| 按内容摘要选取 | 15 | 30 |
| 普通 Qwen | 14 | 30 |
| 冻结预测头 | 23 | 30 |
| 校正预测头 | 22 | 30 |
| 按公开模板识别规范实现的普通策略 | 30 | 30 |

检查纠正冻结选择器的 7 个错误，损失 0 个，29 个不变。配对单边精确检验 p=1/128，达到事前门槛。各路最终都达到这个固定候选菜单的上界。完整独立测试显示有 6 组两个候选均可用、24 组只有一个可用、6 组均不可用。模型实际 144 次前向，23,866 个输入 token，墙钟 315.959 秒。180 次独立公开检查的子进程墙钟合计 5.281 秒。另做 180 次交付程序执行和 72 次共同普查。普通手工规格比较器利用这六个已知模板的规范表述，应计入任务背景知识。[公开检查实现、完整结果及分卷索引](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6c4ac9c6ccded1600e3f48152c7513a90b275bd3/qualification-results/continuation-20261209-v9/verification/public-witness)

对于两个候选，令 V 表示公开检查否决首选，Y₁ 和 Y₂ 分别为首选和另一个候选的外部成功指示，交换选择的收益逐个任务等于 V(Y₂−Y₁)。当所测试的是正确的契约必要条件，真正符合该契约的程序不会被这种反例否决。一个通过单一输入的程序却仍可能在其他输入上失败。有限独立测试与一般程序语义的差异仍须使用外部回读检查。

将上述通过门槛的公开检查以独立研究路径采用，在生成任何下一批任务前序列化决定。冷启动消费者使用同一检查程序的实际摘要。另选 24 个任务，其中半数含一类未用于前一项验证的缺陷，保留双失败组。所有方法只读公开程序和规格。否决首选时，一路按已采用规则切换到另一个候选，另一路按公开规格生成修复程序，并把它作为真正的交付动作。公共编译器可供所有策略使用。另以普通 Qwen 接相同检查和修复。返回给外部所有者的每个动作均重新执行，分别使用既有完整测试与加强边界测试。两套测试在本面板的成功数一致。

| 新的 24 个冷启动任务 | 成功数 |
|---|---:|
| 冻结 Qwen 原始选择 | 7 |
| 冻结 Qwen 加已采用的检查与交换 | 11 |
| 冻结 Qwen 加检查，否决时生成修复 | 17 |
| 普通 Qwen 加同一检查和修复 | 13 |
| 普通程序直接按公开规格生成实现 | 24 |

相对已采用的交换规则，条件修复在六个模板各多做对 1 个，6 胜、0 负、18 平，p=1/64。17 与 13 的比较为 4 胜、0 负，p=1/16，未越过登记阈值。规范编译器以整个模板语法为先验达到 24/24。两个原先候选中有可行程序的任务只有 12 个。条件修复突破了固定菜单的上限，但其 7 个失败程序在单个公开输入上都给出了对的值。新缺陷的双变体组条件修复为 0/6。工程结论是，一条真实反例足以改变本轮动作，正例的作用取决于测试覆盖。新一轮实际 96 次前向、16,006 个 token，模型墙钟 256.359 秒。48 次实际预先检查服务两种选择器；随后 5 路各按两套测试重新执行 24 次交付程序，共 240 次，两个候选在两套测试下追加 96 次普查。

### 原七种角色可以在哪里连接

| 固定的七个软件角色 | 已核实的实际输入和结果 | 当前跨角色边界 |
|---|---|---|
| PerceptionEncoding，感知编码 | 原生软件进程执行 2 次真实特征前向，共 316 个 token。 | 原流程对每一选择使用同底座的 1,024 个特征，HCSN 的 4×226 个状态数带有不同语义和来源。 |
| MemoryAssociation，记忆关联 | 原软件登记册能恢复有特定用途的记忆。独立七槽服务能跨进程恢复其七份 SQLite 事实。 | 两类发行者、状态版本和允许用途分别检查。 |
| PredictionSimulation，预测模拟 | 原生训练、冷恢复和随后打分使用同一个 51,763 字节的读出。两次点积实际执行 2,048 次乘加。 | HCSN 的工具分数已绑定独立真值；写入同一产品模型谱系尚需与原特征、数据和用途相符的接口。 |
| DecisionCoordination，决策协调 | 原七步已有候选、打分、抽样和追加意图。旧真实应用在追加准入时过期。 | 选择器的候选与真正已追加的产品决定应分别计数。 |
| ActionGeneration，动作生成 | 软件程序与 SQLite 暂存、提交、读回均真实执行。 | 能否代表产品执行取决于同一普通入口签发的动作、状态机与停止回执。 |
| VerificationMetacognition，验证与元认知 | 原始选择与 SQLite 回执已逐件关联，新程序检查已在两个未见批次改变实际交付。 | 统计评估、程序修复、产品风险资格和采用权分别由各自的消费者签发。 |
| LearningDevelopment，学习发育 | 有真实数值更新、冻结选择、拒绝换模和冷载入。新的结构分配账本继续检验成本。 | 后代更新程序跨任务提高效率与所选权重得到更新是两项不同的实验结果。 |

七个真实 Rust 角色声明位于 f83e9323 的 cell_roles.rs。实际 ff4c 可执行源码投影的完整 11,024 个文件中没有这个声明文件。已将 11 个实际 Rust 源文件逐字回接到该投影，再与单独的声明源、原 CLI 请求和回执交叉核验。产品另有处理 8×2 字节、24 个细胞和 10 个笔迹 logits 的 HCSN 模型入口；该输入类型与目前软件工具实验的时序状态不同。建议以这组实际消费边界逐步扩展原框架。以一个可审计的状态单元承载输入／输出类型、持久状态、学习范围、成本与生命周期；分化数量暂维持七个职能。只有所测任务出现现有职能无法表达且接口扩展有实证收益的缺口，再增加常设类型。[原七行合同与源码矩阵](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6c4ac9c6ccded1600e3f48152c7513a90b275bd3/qualification-results/continuation-20261209-v9/roles/SEVEN-ROLE-MATRIX.json)

迄今已完成一个实际可用的跨角色入口。独立 Rust 子提交 58383420 把 64 世界 HCSN 的 8,192 个 IEEE 分数原词、封存策略与 2,048 份真实所选回执，直接交给 ff4c 默认编译的 IpsOnlyDatasetIndependentV1。离线构建 79.926 秒，在独立进程评估 3.067 秒，得到八份原生估计收据。各策略对自己实际采取的动作做同策略估计，原生结果重新得到 324、325、333、512 个成功以及相应的未缓存子集 68、69、77、256。试图将确定性 HCSN 的行为样本用于评估不同的普通全信息策略时，512 行有 179 行缺少所需动作的正抽样概率，原生资格冻结按预期拒绝。这闭合了公开数值、独立外部结果与原生统计消费者之间的证据链。它没有产生新的任务样本；八份回执均保留原生只评估权限。

### 近期神经科学怎样改变了实际实验

12 月 3 日的《Science》原始研究对执行隐藏奖励状态任务的大鼠进行记录与干预。投射到纹状体 CPi 的眶额皮层细胞，在权衡阶段表征对奖励状态的信念，在奖励到来时表征更新所需的证据。只在更新时段扰动该投射，会改变后续行为及对隐藏状态的表征。另一项《Neuron》实验也在使用状态推断策略的大鼠中发现可辨别的状态相关群体动态。对 Hepta 的工程推论是，分别记录决定前的状态、带来源和时刻的观测、更新后的决定。比较同一真实观测按时到达、迟到、被遮蔽或来自其他已知环境时的结果。这是一项可反驳的软件实验假设。[DeMaegd 等，Science，2026](https://pubmed.ncbi.nlm.nih.gov/43131363/) · [Schiereck 等，Neuron，2026](https://pubmed.ncbi.nlm.nih.gov/41253149/)

原状态软件的 36 组新任务提供了直接的识别检验。旧输入编码把同组的 5 个不同动作映为同一个向量，训练或替换其输出头无法从相同向量恢复动作之间的差异。按原执行产生的先验校准在稳定的 18 组改善，而在 18 个镜像组均变差。对同一类机制的新对象，保留序数字段后，在有真实修订顺序的子任务上由旧编码 15/24 升至 24/24，打乱同容量特征为 19/24。另两类任务的真实数据库状态分别互补，在相同静态公开输入上互换真实标签。对每个这样的配对，任何只依赖静态信息的固定选择至多一侧成功。总体改进的 9 个任务都来自能被序数字段表达的修订任务。[原始定序对照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6c4ac9c6ccded1600e3f48152c7513a90b275bd3/qualification-results/continuation-20261209-v9/mechanisms/typed-action)

### 原生复验的当前边界

新 940,162,608 字节的完整原生二进制已经实际构建，校验摘要 392f67157961d0839c9c7b6c419d88b9bf93a14e95c6e7300218210a235d467b。构建耗时 1,321.04 秒。正式资格复验进行期间，用相同二进制独立预演两条普通应用。四步在第 2 条第一次 Replay 预览阶段越过共享消费时限。相应模型更新发证、启动和输出原件均未创建。七步在第 2 条为软件程序提取特征时达到原 60 秒工作进程限额，实际运行 60.481 秒后终止，没有特征返回。此时尚未训练。权重完整校验从先前同程序的 8.240 秒升至本次 28.002 秒。CPU、调度、磁盘和冷页等可能因素的单独贡献尚未测得。正式应用将避开同机模型工作及大规模缓存复制，在不改变原预算的条件下逐一运行。

撤销恢复编译错误已修入直接源码子版本 a89ca595。归档记录交给恢复流程以前，使用真实登记册重新核对全部七个字段，同时拒绝多余字段。原权威类型的序列化方向不变。新窄门重新进行真实 Rust 编译和原例运行。03:18 UTC（纽约 22:18）的 HeptaRuntime 原请求复核仍见 Colab 没有属于本任务的内核分配、Kaggle 原账户返回 403 PERMISSION_DENIED。默认主线再次回读仍为 494689d1。

## 三十六、从独立回执到可采用的学习规则

截至纽约时间 2026 年 12 月 8 日 23:20，本轮从同日 00:56 左右起已跨过 22 小时。阶段表中“开放”指仍缺列中所述的可验证结果；已有的反例、正式失败和成功的窄结论均保留。

| 阶段 | 已能复查的结果 | 尚待实际完成 |
| --- | --- | --- |
| A 整合现有资产 | 四步与七步应用分别发生过真实失败。有训练、模型恢复和数值评分的逐进程记录。原有 Memory 示例可做整数推理，ff4c 的普通执行调用链没有接通统一的 Cell 所有者事务。已提交角色合同和首个 Memory 对接源码，开始独立编译。 | 当前有效授权下，从正常入口完成单一快照的任务、训练、冷恢复、采用及下一任务。七个角色的输入、输出、成本和作用均需在同一轨迹出现。 |
| B 系统级收益 | 独立获知完整结果可在若干持续工具任务产生大幅改善。同信息的普通关联、规格解释器或编译器可追平或超过现有研究系统。 | 同底座、同信息、同预算的普通 agent、冻结 Hepta 与全七角色持续任务，跨新任务、旧能力、校准以及推理、训练、恢复总成本共同过线。 |
| C 机制 | 公开观测的来源、目标和时间能改变动作及收益；新原生估计器能在日志不支持动作时拒绝跨策略估计。软件验证的两批独立隐藏输入给出一致的纠错收益。 | 能区分新错误的验证输入、能检索且保持校准的数值记忆、能跨目标泛化的动作选择，以及七类各自的独立消融。 |
| D 结构发育 | 64 个新部署环境的资格批实做 9,288 次后端操作；资格通过后冷载入后验七槽分配。部署前 896 个环境、14,336 次目标已实际完成，扣除这段的迁移后毛省 2,930 次。 | 完成事前封存的 5,120 环境，核全部部署审计、同初始信息的固定布局、下一任务，以及项目全成本净收益。 |
| E 递归改进 | 两个世代的成对更新程序逐字相同。新抽样的三个软件后端中，两代分别都是 18/36，公开合同解释器为 36/36。 | 由后代自身改进可执行的更新或提案程序，在相同初始系统、每代预算和独立新任务族上提高改进效率。现有世代缺少这一证据。 |

### 36.1 干细胞应该共享什么，分化到哪一层

保留一个带模型版本、显式可恢复状态、输入输出模式、逐步成本及授权所有者的 Cell 合同。编码、时序动力学和生成后端可以共享该合同。分化的最小依据是输入信息、学习目标、保持时标或权限确有差异。七个现有角色足以开展首个器官对照。现有证据没有识别出最优细胞种类数。在软件规格清晰、标准实现便宜的场景，普通程序也是必须保留的强对照。

对版本 ff4c 的正常源码做调用点检查后，已有数值读取示例与 CellOwnerJournal 的事务序列之间存在调用断点。角色声明原件位于 f83e。新的两项源码提交把原角色枚举及其测试移入共同源码切面，并接入初版原生 Memory 示例。32 份来自四个真实 crate 的源码摘要与 crate 标签生成 HMCELL3 两输出位的定点记忆模型，五轮中分别做了 34、17、3、1、0 次更新。训练过的 32 个键、封存的 8 个未见键与运行授权分别审查。八个未见键的结果须由冷入口给出。单独的内存模型训练没有证明文件内容摘要对新文件携带语义类别信息。

跨角色追踪可逐行查看源符号、数据、模型、所有者与缺边。使用既有预封存的选择，原生 IPS 在完整 HCSN、遮蔽 HCSN、普通四槽、普通全信息四路上分别重现 333、325、324、512 次成功，每路 512 项。选择不同的 179 行违反行为策略支持条件，原生模块拒绝作跨策略估计。512 项来自 64 个独立环境，显著性应在环境层面计算。该模块对四路均未发行动作授权。[七角色机器矩阵](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/718063480e77f00095fcf9af8735f7ebb748b8e9/qualification-results/continuation-20261209-v9/system/seven-role-source-and-runtime) · [原生估计、逐位数据及校核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/33962344e44bef278d8814a1b74899a43c912ecd/qualification-results/continuation-20261209-v9/hcsn/native-estimator)

### 36.2 两次三后端试验与信息上限

Git 对象、ZIP 条目和有符号 Decimal 舍入各构成独立的真实软件后端。目标名称公开时，每一后端各有 6 组目标沿用、6 组目标改变。重复实验中，G1/G2 成对和学习率四条策略均为 18/36，目标沿用全对、改变全错。最近邻同样为 18/36，原根为 17/36，直接解释合同为 36/36。两个成对程序的字节完全相同；对确定性执行和匹配输入，动作与收益必然相同。这一对世代没有可归于代际改进的数值差异。

另一个试验给每个环境随机分配五个工具别名。五个已付费的支持调用只给出成败时，一个成功标签确定一个绑定，余下四个仍有 4! 种可能。对五个不同新目标，预期答对 1 + 4 × (1/4) = 2 个。额外保留原始返回可再提供最多 log₂(24) ≈ 4.585 比特。第一次实际运行中二元关联为 56/180，类型化解释和普通完整返回解释均为 180/180。独立重抽输入、持久封存种子并在真实进程中重新执行后，各路如下。

| 方法 | Git，满分 60 | ZIP，满分 60 | Decimal，满分 60 | 总计，满分 180 |
| --- | ---: | ---: | ---: | ---: |
| 二元成败关联 | 25 | 20 | 18 | 63 |
| 原两代程序中的成对更新器 | 12 | 12 | 12 | 36 |
| 类型化回执后冷恢复 | 60 | 60 | 60 | 180 |
| 普通同信息合同解释 | 60 | 60 | 60 | 180 |
| 换用外部环境，先检查来源再退回二元关联 | 25 | 20 | 18 | 63 |
| 换用外部环境，跳过来源检查 | 14 | 11 | 10 | 35 |

36 个环境均得到唯一与完整返回相容的绑定。类型化方法对二元方法为 35 胜、0 负、1 平，环境级单侧精确 p=2⁻³⁵。复验共实际执行 360 次支持、1,332 次选中操作和 360 次独立全候选检查。首次三后端主试验与别名试验的现场结果摘要仍在，易失卷在其完整原件上载前断开。上表复验的种子、原规则、输入、原始返回、候选和判分已完整独立归档。第一轮与复验不合并计算显著性。[复验预登记](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/baad76f2c37e4eddb760ee836f2e1577866c9300) · [完整可重算原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/96c2c4b6dfbc190701d43431adc11f2d5b2b6d1c/qualification-results/continuation-20261209-v9/system/three-owner-replication)

### 36.3 时间及来源能否充当独立信用

对有相同可见编码的设置，即使真实动作或目标不同，确定性的策略也只能作相同选择。在已有的时间滞后对照中，真实 SQLite 历史与当前状态分别提供互补信息。另一次 48 环境的来源干预执行了 96 次真实支持观测、192 次隔离预测和 960 份具有独立数据库和进程的动作结果。对当前有效来源建立普通状态更新得到 37/48，类型化更新为 35/48，静态策略为 24/48；错误来源可将两个任务子类分别降至 6/24、5/24。工程优先项是区分观察对象、事件顺序和状态失效，在见到结果前记录待归因的动作。

12 月 7 日发表的人类多规则任务研究报告，参与者利用潜在上下文更新决策，背内侧丘脑的成像信号共同表征上下文及其更新。延迟信用研究则观察到，在延迟与中间决策并存时，对将来要归因的选择保持表示，与结果出现后重现该选择的保真度有关。映射到 Hepta 可检验两个竞争模型：一个保存任务身份和来源，另一个只保存最近一次成败。在来源改变、标签延迟或顺序交换时测动作、校准和成本。此处的跨学科联系是机制假说；上述软件试验中的同信息普通策略已经能解释大部分收益。[Neuron，2026-12-07](https://doi.org/10.1016/j.neuron.2026.11.010) · [Witkowski 等，eLife](https://doi.org/10.7554/eLife.101841)

### 36.4 对 24 个真实 Qwen 软件请求重新裁判

原模型输出和公开的 24 个程序菜单一直保存在 Desktop。第一次现场判分的易失原件曾中断。第二次执行保留了当时的 96 次 Qwen 前向和封存选择，先独立实际执行 48 个公开探针，再锁定五路程序，之后生成两套新隐藏输入。五路选中程序单独执行 240 个评估进程，两个菜单候选另行执行 96 个全候选对照，合计 5,292 次隐藏输入求值。两套隐藏输入的任务级结果均为冻结 7/24、单测试失败后交换 11/24、单测试失败后修复 17/24、普通 Qwen 使用同一修复 13/24、直接规格编译器 24/24。修复对交换为 6 胜 0 负，p=1/64；对普通同法为 4 胜 0 负，p=1/16。两个新裁判检验同一批程序，对模型训练、推理和任务样本均不重复计数。[公开输入、原模型封存、新隐藏输入和逐程序原始返回](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/30396be82ea066d773a740c0bc40273ff4f28dec/qualification-results/continuation-20261209-v9/verification/cold-repair-readjudication)

### 36.5 架构和成本的硬约束

提交 3826 的正式核心门实际执行 1,237 项，其中 1,233 通过，4 失败。一个 Memory 观测测试在共享 Replay 消费者的真实截止时间失败。三个终端捕获测试都找不到同源物理 codex 程序。资格脚本在第一组失败后停止，其他三组只有清单、没有本轮运行结果。新的 50d 切面合并撤回和时钟缓存，定向时钟测试已通过；正式资格必须包括真实 codex 构建和全部门。首次完整旧快照通过不自动覆盖新切面。

七槽部署的独立资格核查打开了 1,088 个真实目标进程对应的 SQLite 交易，将 2,496 次初始获取、6,388 次服务操作和 404 次审计相加得 9,288 次。此前研发另有 5,186 次历史交易和 298 次演练。正式部署须再扣十个预登记复核环境的全部真实调用。热区稳定、历史读两侧共享时，有限分布下预期总净额约 +1,852；若历史结束后热区独立翻转概率达 2.15%，或约 1.13% 的历史读取成本应归给学习臂，预期优势即可耗尽。该推导说明为什么持续工作负载与资源归因决定是否值得采用。部署实测净额保留至最终结果。

## 三十七、原生语义感知、跨进程记忆与对等普通对照

固定主线为 `494689d10dde0883f9140b9ed6c42f1c97833fac`。全仓清点包含 11,575 个文件、122,456,598 字节、49 个 hepta Rust crate、40 个注册模块。另清点 7,341 个分支头，对研究相关调用链、分支和证据深查。历史版本逐行复审与历史全量测例重跑并未覆盖全部分支。下述实验使用各自固定的研究修订，均列明对照与证据归属。纽约时间 2026 年 12 月 9 日凌晨的增量。

### 架构决策

保留统一可学习、带状态、能冷恢复的 Cell 干细胞合同和现有七种功能分化。类型实例需要声明输入输出、所有者、状态和行为版本、参数/编码器摘要、时间与资源预算，以及采用、撤销与回放语义。角色可以共用数值后端，程序可以实现多个合同；同时保留真实调用和跨角色传递的独立凭据。暂缺数据要求第八种角色，也缺少足以宣布七种最优的实验。维持监督、存储、工具执行与权限边界，重构集中在可插拔输入编码、跨代状态、信用分配和采用后的冷读回路。端到端运行、跨分布效益和改进算子的代际效率是三个不同的验收问题。

### 七类细胞的实测与修改

| 角色 | 可复核的实测 | 对研发路径的影响 |
| --- | --- | --- |
| 感知编码 | 同一 ff4c 源码树涵盖 524 个真实 Rust 文件，按模块分为 272 训练、126 校准、126 确认。预测先封印，所有者再开放确认标签。SHA、固定词项 SimHash、所学 64 词项、同词项普通贝叶斯、全词表普通模型依次答对 65、87、99、103、103。所学方案四类组宏平均 0.530，固定 SimHash 0.554，同信息普通模型 0.602。所学 Brier 0.385，普通 0.324。 | 内容编码改善文件级识别，但 contracts 由 2/8 降至 0/8，原无类别退化条件失败。分别记录文件、模块、类别和校准。14 个确认文件的全部 64 位皆缺，其中 11/1/1/1 分属四类。需拆开词项覆盖和读出器。 |
| 记忆关联 | 旧 stem 对已见键为 2/2，对未见哈希为 2/8。有更新在先的历史回执被误判为当前 checkpoint；6d956584 修复后，同一历史操作返回其原结果，当前序号与第二步 checkpoint 不变，模型调用与副作用均为零。后续 6f880686 源码在 165.58 秒完成锁定离线编译。131 个真实进程覆盖 126 个新内容输入、一次断点读回、两项陌生输入拒绝和历史回放，外部效果为零。 | 关联的键身份与编码后的学习特征分开保存。实际 native 返回已经封印，独立逐数值比较须另列，多个角色共用一次事务时按一次提交计。 |
| 预测模拟 | 原生时序估计器证据含 179/512 及拒绝授权的记录，不能按授权决策计算。HCSN 独立冷恢复从第 40 tick 推到 47 tick，四个历史世界 28 个观察的 256 个读出与参考数值一致。 | 稳定恢复需与预测未见后缀、任务迁移和实际决策收益分开判定。开展变时距、错序和更换世界来源对照，报告误差和恢复成本。 |
| 决策协调 | 一个普通原生小任务闭环已通过训练、保持、冷用、签署决策与撤销。原学习头对读动作的系数单向，两个动作同时合法时全域下界保证偏选读；4,096 个边角与解析一致。在六个新反向效用任务上普通整数策略 6/6，父代与后代各 3/6。A7 的第五个真实 CLI 成功，原追加和冷查第三个事件的序号、事件及链摘要相同，外层误把 Appended 和 IdempotentReplay 也要求一致。 | 真实可用性检查必须核事件身份、历史语义和唯一外部动作。反向效用与未见两方向任务检验策略是否拥有可学习的动作边界。 |
| 动作生成 | 用原 v4 源码重新训练，得到另一个明确标记的新权重。48 个校准图像与 48 个后续图像独立。实际 RGB 结果按 SSE 与每步 0.0001 成本评分。全模型损失 0.083238，恒停 0.082561，普通图像回归 0.082243，加入 NDU 特征的回归 0.082253。重置与换入状态改变 4/48 与 2/48 个动作。 | 可测状态依赖与停止收益须独立验收。48 个任务均出现“验证再停”产出相同像素但多付一步。对实际可用接口而言，照抄公开目标图达到零误差，任务难度受该接口决定。 |
| 验证元认知 | 两套新隐藏输入重新执行同一批 24 个软件任务，冻结、换位、修复、普通修复、直接规格编译均分别为 7/11/17/13/24。48 次探测、240 次候选执行、96 次穷举和 5,292 条隐藏输入评估。原 96 次 Qwen 前向并未重新采样。 | 强直接编译器必须保留。验证器的贡献要以独立测试或外部回执判定；对候选排序、实际签署与程序正确分别计数。 |
| 学习发育 | 自作用的探测规则在两代中确实能编辑改进程序与内层候选。每代五个候选在训练得分均打平，精英原字节被保留。三个新任务族上的 G0/G1/G2 与普通随机对照均为 380/384。28,800 次独立枚举确认，两个族的单探测信息已经到理论上限。 | 以训练中可识别、测试中有剩余学习空间的任务比较后代算子与固定普通更新规则。包括失败搜索、训练、迁移和验证费用。此试验未达到 E。 |

### 阶段证据

**A．** 50d54d5c 原生构建的可执行文件为 941,155,224 字节。A4 真实 CREATE、TRAIN、AVAILABLE 成功，冷用发送一个封印只读 fd，Python 3.13 兼容层缺少 F_SEAL_WRITE，在第一次数值前退出。c4c4fe9a 使用原解释器和真实 SCM_RIGHTS，九进程正负对照覆盖每个缺失 seal、可写、可继承及普通文件。A7 第五步产生真实 Outcome 和 NativeReception。单条局部门、单次效果和版本一致性分别核验，完整七角色通路继续验收。

**B．** Git、ZIP、Decimal 的真实后端重建了 2,052 次调用，180 个不透明条件中，保留类型信息后 Cell 与普通方案各 180/180，只看成败为 63/180。普通软件编译与持久性规则在多项面板上达到或超过模型。尚无可信的同底座等预算七角色总收益。

**C．** 独立标签、小数值可复现、历史回放和跨进程所有权均有可执行覆盖。还存在少数类丢失、决策单向偏好、停止收益不足与时序外推。每项机制都有普通、冻结或错配对照。语义特征、可恢复与任务获益分开报告。

**D．** 在 24 个新的世界、每个 16 个任务上，三策略经 1,152 个冷进程完成 8,008 次真实 owner 操作。预购迁移策略 S 为 424 次补探加 38 次迁移，已付回执保留 R 与普通紧凑策略 O 均为 425 次补探、零预购迁移。R 相对 S 节约 37，R 与 O 完全持平。共同准备成本 936，加此前烟测后研发至此为 8,116 次。已由独立 SQL 核验，96 个独立世界才是确认集。另一条 5,120 世界的有偿结构采用试验仍按独立终检计数，不能把中间正差外推到终局。

**E．** 实际自编辑、写入规则和新任务使用可直接检查。两个既有算子在另一个跨后端面板分别为 18/36，没有表现出跨代改善。有限任务可否证强主张，正结果也只能覆盖事先定义的分布。通用 RSI 与完全超越现有范式缺乏所需证据。

### 当代神经科学给出的实验约束

Duan、Zhang 与 Lewis-Peacock 的人类工作记忆实验发现，预计何时测试会改变项目优先级并与后续遗忘有关。Vergauwe 等在同一框架比较预测性线索、奖励、主动刷新，优先项目和被挤占项目的收益、代价依条件而变。工程对应实验应同时观察保留项、被挤占项、情境翻转与冷恢复时间，并安排同信息普通策略。这两项人类研究只提供可检验的工程假说。

[时间预期实验，Neuropsychologia](https://pubmed.ncbi.nlm.nih.gov/42838191/) · [优先级机制三实验，Psychonomic Bulletin & Review](https://doi.org/10.3758/s13423-026-02922-7)

[源码内容盲评及完整原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cb8f704803b6416d9a68c05c6eebc097e6b3662f/qualification-results/continuation-20261209-v9/perception/source-content-memory) · [联合读出新任务预登记](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9e5d240fb356ff953fffbc5304eefa36457b583/qualification-results/continuation-20261209-v9/perception/joint-readout/PRE-REGISTRATION.zh-CN.md)

### 独立数值复核与真实采用回执

原生返回摘要 `3f67e7f9…`。126/126 个真实文件的特征、输入包、来源及两个整数输出逐值与先前封印的参考完全一致。原生按真实所有者标签正确 99/126。共 126 次模型计算、一次冷读回、两次负对照退出、一次不重复计算的历史回放。没有观察到超时。模型自身耗时中位数 211 微秒、最大 388 微秒，未含完整外层进程成本。原始 32 字节输入合同复测亦通过，四个隔离进程，两次模型调用，读出 0、2。

A7 的第五步在同一个随机字 1082155424 下，父代动作分布为 (0.25, 0.75, 0)，冷用后代为 (0.75, 0.25, 0)，因而从原应选择的 right 改为真正执行 left。独立观察 24 例无目标错误。right 没有在此步执行，未测其反事实收益。第六步启动时已经超出原根证书有效期约 405.828 秒，真实返回 InvalidRoot；第七步未执行。后续完整资格必须用新根从第一步连续接受。

预登记的新四个 crate 共有 146 个文件，确认集 23 个。浮点四类似然的任一输出位都可表示为两组内最大值之差，其运算只需一个有界线性差与两个单侧截断。对 64 位输入域逐对限定差的绝对值不超过 4096，再使用原有 HMCELL3 的六个隐藏坐标，可以精确实现整数联合分类。量化相对普通浮点决策的差异将独立统计。新确认预测已在标签开放之前提交，尚未用其结果支持科学通过。

独立的 96 世界确认已通过原 SQL 审计。三个比较臂合计实际发生 32,537 次 owner 调用、4,608 次冷目标、144 次新进程消费迁移状态。保留已付回执相对预购静态方案少 113 次（44 个世界较优、35 平、17 较差），与普通紧凑实现相差零。先导、确认和 108 次开发烟测合计 40,653 次。该资格没有提交正式采用。独立审计 SHA256 为 `b5c45946ebb1f0850738943a99b8472bc97d189e0002033f99f42f75c3632de6`。

## 三十八、主线全部内容核验、结构费用与新源码任务

本轮在固定主线 `494689d10dde0883f9140b9ed6c42f1c97833fac` 上重建全部 1,522 个 Git 树对象（含根树），根摘要为 `33e293f02f9cceb339ffeb8aea77832d1cd924f5`。11,575 个文件路径、11,428 项不同 blob、122,456,598 字节的文件内容全量核验完成。通过 HeptaRuntime 的 Git 对象库读取了 10,198 个路径，其余 1,377 个路径由鉴权 GitHub 读取。符号链接读取 Git 对象本身，保留其原始 7 字节。每个路径都保存了 Git blob、SHA-256、模式、字节数以及适用的 UTF-8 行数。该结果新增的是逐对象内容覆盖，深度语义审查及执行仍针对报告列出的调用链。

固定主线的 Rust 词法扫描排除注释和字符串。`MemoryCellArtifactV1` 在 4 个文件有 15 个标识符引用，`MemoryCellModelPortV1` 在 5 个文件有 12 个引用。研究修订所用的七个分化角色变体名、`CellCapabilityContractV1`、`CellOwnerJournalV1`、`enter_cell_step`、`commit_cell_step` 在主线均无对应标识符。这里比较的是这些确定的接口。主线还有其他名称的感知、记忆、决策、运行与学习资产。将研究分支接进正常入口需要处理版本、所有者、训练来源和回放语义，不能只补角色枚举。[全量文件哈希清单与固定根树](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0b6d97d526c33793e1698cfa27340d659970b616/qualification-results/continuation-20261209-v9/repository)

### 感知、记忆与预测的实际边界

四个此前未参与实验的 crate 共有 146 个源文件，项目所有者保留 23 个文件的确认标签直到预测封印。通过原有 HMCELL3 的六个隐藏坐标编译四类联合评分，普通等信息贝叶斯和联合模型都答对 16/23，独立二位头 15/23。按 16 个模块计，联合模型 1 胜、0 负、15 平，单侧 p=0.5。Brier 分别为普通 0.383324、联合 0.383957、独立位 0.483797。联合输出与普通的类别仅 22/23 逐项相同，正确总数相同。隔离 Rust 后端 28 个进程完成 23 次真正数值调用，23/23 的两个原始整数、64 位特征、来源与输入包逐项吻合，包含一次冷读回、两项非法输入拒绝、一次旧操作回放。相同 23 个文件上的数值复现不增加统计分母。[预登记、训练、真实模型及复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cf8f7ff4a734ddd9c0c5acd689a3cb2ee85397a2/qualification-results/continuation-20261209-v9/perception/joint-readout)

另一真实入口将 Memory 原生提交的两位历史槽结果交由独立 SQLite 所有者核验，再驱动原 HCSN。从四个既有 cue 与 28 条公开事件，独立检查了 3,616 个 FP64 状态词和 256 个评分词，全部逐位相同。HCSN 运行原 Python 动力学，Memory 运行 Rust journal；两个不同数值后端都执行了。所有者还要求槽位与请求已指定的世界一致，因此不构成对未知世界的识别。原任务的八个 token 与八个函数是一一对应，七对公开后，普通集合消元可确定第八对，32/32 正确。训练头按最大分数实际 6/32，其中公开 6/28、遮住项 0/4。此项结果支持真实跨角色传递、冷恢复与执行保真，没有给出预测净收益。

### 一项有收益的保留机制，以及能解释收益的普通规则

在独立 96 个世界、每世界 16 个任务中，S、R、O 的真实 owner 调用分别为 9,673、9,560、9,560。S 先付迁移费，R 保留本已为任务支付的证据，O 用普通紧凑状态执行同策略。S 多付 166 次预迁移，后续少作 53 次补探，合计比 R 多 113 次。96 个世界中 44 个支持 R、35 平、17 相反。直接检查两臂前缀、当前请求、owner 返回及下一 checkpoint 可以归纳证明，R 与 O 在该合同的合法历史上具有同样外部行为。持久化格式的成本有区别，单个冷目标的输入字节中位数 S/R/O 为 12,036/12,052/1,931。

揭盲后进一步从同一 96 个世界的独立克隆实跑两种普通控制。F 固定 3/4 容量，M 用至当前为止的公开频率，均不预购迁移。3,072 个新进程、19,556 笔新 owner 交易，F 为 9,972、M 为 9,584。与 F 比，M 获得 388 次节省，R 获得 412 次，R 相对 M 只少 24 次，R 相对 O 为零。F 比 R 多用成本的世界数为 74，持平 6，反向 16。新增控制复用同一批试验世界；至此 D2 全部实际研究调用为 60,209，未正式采用。按确认差 113/96 及早期账单 40,653 计算的 34,538 个未来世界，只是对 S 的成本单位回本估算；扩展后需按新账单和实际采用的对照重新计算。

### 结构、决策与下一次合法使用

对四类联合模型应用只读权重的提案，去掉所有输出边为零的 58 个隐藏坐标。保留两位输出与 64 维输入，隐藏宽 64→6，参数 4,290→404，包大小 8,604→832 字节。每个删去坐标对两路和式的贡献恒为零，其余坐标无相互依赖，因此在合法 Q12 输入全域保持两个整数。已用 254 个输入单独验算。候选、真实采用和费用门分开。另一条 5,120 世界的付费结构部署仍需全体终检，任何中途毛差都不折算为项目净收益。

A7 第五个普通外部动作已逐项对照相同的 OS 随机字与两组各 1,024 个原始 float32。真实执行的 left 通过 24 个独立程序检查，旧分布会选择 right。历史回执、签发与当前不可重复消费的规则提供了新的架构证据：原普通入口把合法再次使用已发表模型和训练时的 SQL 前驱绑定；后续发布又推进 registry 头。要在同一合法所有者对两个已发表模型各进行两次真实比较，每次均须新签发有效使用计划，并绑定当前前驱、预算、期限及撤销状态。完整的同信息两代独立采用比较尚待通过。

### 将预测问题移到真实软件提交

固定主线的 1,000 个 first-parent 提交中，369 个提交修改了合规 Rust 源码，115 个会牵连至少另一个 crate。实验只公开一个锚定源码和其 crate，预测同一次提交是否还改了其他 crate。按真实祖先顺序切为 221 训练、73 校准、75 确认，三段间锚定 blob 无精确重叠。368 个不同的真实源文件已取得，当前目标和以前的确认标签都不提供给预测进程。原冻结动力学接受完整、错序或置零历史，与同信息普通线性模型比较。这避开上一项排列消元任务的已知天花板。[实际 Git 面板与预登记](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0b6d97d526c33793e1698cfa27340d659970b616/qualification-results/continuation-20261209-v9/prediction/git-cochange)

Dang、Chen 与 Constantinidis 在两只猕猴的选择性回忆任务中，观察到前额叶共享子空间中的表征覆盖和干扰。这给 Hepta 提供了可证伪的问题：共享状态是否省下存储，又在情境转移时损失哪些旧任务？已有的固定容量、被挤占侧损害、等信息普通策略和翻转情境可以检验这一工程假说。动物研究不能决定软件的最优细胞数。[Nature Communications 原文](https://doi.org/10.1038/s41467-026-80079-6)

## 三十九、七类细胞的源码、成本与独立验证

固定主线 `494689d10dde0883f9140b9ed6c42f1c97833fac` 的 1,522 个 Git 树、11,575 个路径、11,428 种不同 blob、122,456,598 字节已逐对象核验。补齐源码后又在一台 HeptaRuntime 主机从 Git 全部读出，耗时 45.604 秒，独立内容根同为 `0990f5a7f34325126b2f36a73e741bf055ef4ed1b75145d75dd1d2f02e7a503c`。深度语义审查覆盖报告列出的真实调用链和运行入口。

| 科学问题 | 实验 | 结果 |
|---|---|---|
| 原 HCSN 的历史是否值得使用 | 369 个真实提交，时间切分 221/73/75。3 组原动力学共 1,107 次恢复、8,856 步；独立 Git 观察器运行 502 次 | 未见提交上完整历史 Brier 0.274835，预选普通历史 0.291957，十块七胜三负，单侧 p=11/64。普通 crate 先验 0.253932。HCSN 查 67 漏 2，普通历史查 62 漏 6，全部调查查 75 漏 0；原费用分别为 18.75、21.5、18.75 |
| 独立回执能否改善下一次调查 | 不重叠的软件历史入组 1,654 个，496 个确认，其中 232 个真正跨 crate。每八步付费两次；共 1,984 次冷决策、992 个 Git 查询 | 自适应、冻结、普通等价实现、全局模型各查 124 次，分别发现 62、63、62、56 个。自适应与冻结 Brier 为 0.237176 和 0.237423，自适应与普通 496 次概率和动作完全相同。另一个窄 Hepta 层仅 8 个确认项，阳性为零 |
| 减少隐藏单元能否获益 | 64→6 隐藏单元、4,290→404 参数、8,604→832 字节。对 8193^64 个合法输入的两个整数 logits 给出等价证明。48 个新文件由独立的两个研究所有者实际运行 | 父、子和普通基线各 38/48。48 次真实内核均更快。48 对整组接纳和冷恢复 CPU 25.891675→25.732813 秒，省约 0.61%。累计可核资格费用下限 116.411023018 CPU 秒；48 个任务尚未回本 |

软件历史的阳性率从训练的 45/221，到校准的 31/73，再到确认的 39/75。按原所有者直接复核每张收据后，只用校准期比例平滑得到 32/75，Brier 为 0.258311，比原 HCSN 低。这个揭盲后补算的常数会调查全部提交，复算没有新增 Git 调用。行动成本、概率质量和额外计算应分别报告。

### 架构与七个角色

保留一个具备类型化端口、私有有界状态、独立学习接口的干细胞合同。保留七个功能角色，允许多个角色共享后端，也允许一个角色有多种实现。若运行时保持信息、状态、预算、随机字与外部提交顺序，带标签的单个执行器能归纳重演七个角色的轨迹。仅凭任务成功率无法识别最优类型数。新增类型须依靠同预算的拆分、合并或替换实验证明其作用。

| 角色 | 现有验证 | 下一道实际判据 |
|---|---|---|
| 感知编码 | 126 个真实文件的数值合同逐项核对，学习模型 99/126，普通同信息方法 103/126 | 在未见模块提高少数类与校准，同时固定输入信息 |
| 记忆关联 | 保留本已付费的回执优于预购迁移。真实软件回执仅小幅改变概率 | 在查询预算相同的情况下提高后续动作价值，同时保存旧能力 |
| 预测模拟 | 原动力学可冷恢复；真实 Git 历史上未通过预定显著性条件 | 对未来日期的概率漂移、错序历史和普通近期先验分别控制 |
| 决策协调 | 同随机字的一次真实普通动作由父代 right 反事实改为实际 left；新的 SQL 签发控制已通过并发和撤销测试 | 同一合法所有者在当前前驱上重新签发两个模型，跑完整双向比较 |
| 动作生成 | 已实跑状态、停止与普通控制；软件工具有很强的现成编译或确定性基线 | 新技能族同时计停止、重试、错误效应和延迟 |
| 验证元认知 | 独立的编译、测试、Git 与存储回读都有实际记录；隔离决策只能收到已付的过去结果 | 把验证器自己的费用与普查成本分账，以外部结果选择和否决候选 |
| 学习发育 | 可恢复的剪枝子代具有全域数值证明和 48 个后继任务回执 | 亲子改进程序从相同任务初态出发，在未参加筛选的任务族上比较下一次改进效率 |

当两个环境在行动前完全相同、分别奖励相反动作时，两策略的成功率差为 q−p 和 p−q。由此可排除“对所有任务、所有 Agent 处处严格更好”这一全称命题。在具体软件分布上能否取得系统净收益与跨代改进效率，仍可独立研究。现有框架的运行监督、效应所有者和模型资产均有保留价值。集中修正普通模型使用签发、跨角色状态语义、独立信用和真实采用费用，目前比改写整个框架更有依据。

### 独立信用、递归选择与正常入口

在已封存的 496 个软件任务中，独立回执使 309 个概率发生变化，付费选择只在两个时间块的四个位置改变。自适应新增两个检查、其中一个为真，放弃两个检查、两者均为真，合计少发现一个。所有者的完整普查和预算账不依赖提出预测的模型。这次四臂冷实验由 systemd 记录整组 CPU 103.806455 秒，外层启动器单独报告的子进程数值没有覆盖隔离进程全部工作。

有限改进程序在两个不重叠的真实 Git 时期上执行了自应用。较早 2,000 个原始提交入组 1,629 个，较晚 2,000 个入组 1,595 个。亲代编码 (0,0,0)，同一搜索程序对自己的编码连续两次执行选择，得到 (0,1,0)、(0,2,0)。在 8 个未参与改进算子选择的软件目标上，每代从同一个任务起点获得 7 次拟合查询。所有候选和收据在开放 479 个后继确认提交前封印，另一台主机的独立封印为 `368e817c326f628b786de75ab07b8296d0f679618484c8c670b67f837028917f`。四臂各执行 60 次付费 Git 调查，另有 479 次独立普查，共 719 次；共 240 个隔离冷块。

亲代、第一代、第二代、同预算普通网格的平均 Brier 依次为 0.08675566、0.08669375、0.08651973、0.08676456。第二代相对亲代的八个任务为五项获得较小误差、两项相同、一项变差。按预定的 60 个连续时间块，第二代 29 胜、31 负，单侧 p=0.650558，未达到预登记门槛。8 个目标基于同一批提交，不把它们重复计样本。算子开发计入 14 个外层目标评估，执行 224 次任务级窗口评分、109,368 个样本评分；迁移拟合另计 224 次、107,072 个样本评分。该实验建立了有限程序真实自应用到异族任务的完整测量。

原生 c4c4 在完整同步写、相同 5 秒合约及相同二进制下首次四步完成，注册消费者实际接收 65 字节消息及一个 FD，执行 138 个枚举节点、88 次函数求值。返回为条件 stage 提案；原世界仅授权一次 read，stage、probe、commit 预算为零，不能把提案算作已执行。原 1edc 项目真实训练后冷用在事前封存的 6 个新任务上 6/6，冻结模型 3/6，同信息普通 argmax 6/6，末次撤销后拒绝。正式 50d CORE 则有 1,239 个执行，1,233 通过、3 失败、3 超时。上述不同版本、不同入口分别记账。

### 状态保持与改进效率

在同一 75 个真实提交上，用线性读出重建过去七步两路输入，完整 HCSN、清空历史、普通当前输入、逆序历史的标准化均方误差分别为 0.268317、1.137029、1.150215、0.303866。完整对清空十个时间块全胜，单侧 p=1/1024。普通环形缓存直接读出 1,200 个数值，误差为零。原状态保留过去输入的机制得到验证，外部软件结果的预测收益仍须单独检验。新增独立样本零。

另一个程序重建两次算子选择、28 次内部开发搜索，核对了 15,328 个终态概率。1、4、7 次拟合查询时，第一代 Brier 为 0.092890、0.086652、0.086694，第二代为 0.092890、0.086988、0.086520。第一代在 4 次查询时领先，第二代在 7 次时领先。揭盲后穷举 64 个合法算子，只有 27 种不同程序、9 种八任务最终策略组合。无一同时通过原均值与分块门槛，最小单侧 p=0.07750。在同一程序类和相同数据上继续选代无法通过这道门。枚举进行了 489,984 个样本评分，外部新增查询零。

新 SQL 任务由独立世界预先授权有限动作。实际 8 个普通命令全部成功，训练、模型可用、五次分别签发的 5 秒模型用途驱动了五个真实所有者操作。对象从 23 开始，经有条件的 stage、回读、按已观测 revision 提交、再次回读，由外部所有者确认最终为 46。第五次数值调用在旧 Replay 过期后停止。模型提案、SQL 所有者执行和外部判定在证据中分别记账。

Hamilos 等于 2026 年 12 月 2 日发表的小鼠自定时动作研究发现，纹状体短时多巴胺奖赏信号与下一试次的动作时机存在因果联系。可检验的软件假说是让已付验证结果改变下次额外调查的时机，并在相同额度下和普通停止策略比较。选择指数衰减和事件步长属于 Hepta 的工程设计。DiscoRL 在多种训练环境中优化强化学习更新规则，并到新的基准评价。Hepta 的递归研究同样需要把规则开发与迁移验证分开。两项论文的结果均未计入 Hepta 成绩。[Hamilos 等，Nature](https://doi.org/10.1038/s41586-026-11286-w) · [DiscoRL，Nature](https://doi.org/10.1038/s41586-025-09761-x)

此 SQL 入口的七份正式 CellCapabilityContractV1 实际分发数为零。公开感知、条件枚举、SQL 执行与独立回读都发挥了真实作用，学习型校准风险为空，五次模型用途之间参数未更新。此处可以认定真实软件任务闭环；要认定完整的七类细胞系统，仍需逐端口与所有者证据。

## 四十、原生验证与预测接口、完整容量试验和新增信用实验

本节记录纽约时间 2026 年 12 月 9 日 03:35 的实际结果。研发仍在推进。源码、失败原件、完整状态、原始回包和逐文件摘要已保存在独立研究分支。[本节原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2334799ccb7cf555db063fbe7cec5815cc0928a3/qualification-results/continuation-20261209-v9)

### 40.1 两个功能角色已通过真实原生派发和恢复

| 功能角色 | 本轮实际执行 | 独立核对 | 目前成立的范围 |
| --- | --- | --- | --- |
| VerificationMetacognition | 原生验证器经 CellOwnerJournalV1 接纳后，调用原 SQL 所有者重连原事务。五次调用各由新进程恢复并提交 | 15 个不同 Rust 进程，五次成功来源核验，一次来源摘要负例实际调用，两项调用前拒绝，一次历史回放 | 一种角色、五次持久提交。原始三个事实为事务一致、已观测目标和当前所有者状态是否相合，另有两个明确的零填充分量 |
| PredictionSimulation | 两个不同请求分别启动原 HCSN 后端，每次实际恢复胶囊并推进八步，再计算冻结预测头 | 11 个 Rust 进程、两个不同 Python 进程、16 个动力学步骤、两次冷提交、三次历史回放和三项拒绝测试 | 两份 904 词状态与原训练第零行逐字一致，预测概率原字一致。独立任务样本增量为零 |

验证器实际源码提交为 `01ebe5419c7a726c498280dc2fcc28da89237444`，父基础为 `6f880686…`。运行二进制 30,741,192 字节，SHA256 为 `848811225693d49c9739035beb823c8b54eb206c901204e100fe4fb925ce86be`。验证后原 SQL 数据库摘要相同，校准风险字段为空，ACT 授权数为零。随后正常入口桥接又完成五次实际验证，并把“本次来源有对应的持久验证结果”作为继续执行的条件。[验证器源码与 199 件原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2334799ccb7cf555db063fbe7cec5815cc0928a3/qualification-results/continuation-20261209-v9/SQL-VERIFICATION-CELL-ORIGINALS.tar.xz)

预测器输入保留原 1,280 字节观测，逐字检查四通道相同，再用 320 个 Q24 格点无损传送原字节。后端恢复完整观测并校验摘要。两次实际概率均为 0.39316540589184434，Q24 值为 6,596,221。原预测头和状态来自已冻结的训练数据。执行墙时 4.579064256 秒，子进程 CPU 4.330160 秒，包装程序 CPU 0.003981909 秒，峰值 73,416 KiB。编译、核验和归档另有原件。[预测器完整原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2334799ccb7cf555db063fbe7cec5815cc0928a3/qualification-results/continuation-20261209-v9/Hepta-Typed-Prediction-HCSN-Originals-20261209-v1.zip)

原验证资格结果中的 `committed_roles=5` 实际记录五次 Cell 提交。随包的 `QUALIFICATION-INTERPRETATION.json` 已明确角色种类数为一、提交步数为五，并绑定原结果完整摘要。报告采用这两个独立计数。

### 40.2 实际失败暴露出的接口约束

首轮验证初始化因稀疏状态宽度为三而被原库拒绝。原生产约束要求宽度 5–256，top-k 至多为宽度的五分之一。修复使用五维状态、top-k 为一，完整保留三个原始事实和两个零分量。预测接口按同一规则保留原概率及四个零分量。决策接口首轮把输入界设为 131,072 字节，原 CellDefinition 上限 65,536 字节使初始化拒绝，修复后真实初始化与 65,537 字节负例均已通过。三种接口的输入、稀疏状态和语义输出需要在类型层显式对齐。

决策和验证调用都已加入本次特征请求摘要绑定。数值原件、原始请求、完成确认和冷恢复逐层核对该摘要。决策源还加入了 journal 与独立 witness 的文件锁，实际并发锁负例保留了拒绝结果和状态摘要。

构建期间，先前共用的六份 Rust 依赖所在目录出现缺失，另一条原生分支也观察到依赖目录缺失。独立观察确认当前 c4c4 产品二进制完整内容摘要相同，ctime 已改变。变化原因仍缺直接证据。验证器在独立目录重新完成了固定源码的离线锁定构建，实际耗时 93.421815283 秒、CPU 89.788253 秒，新的六份依赖均按实际字节重新登记。早期编译失败、磁盘读阻塞、初始化拒绝和旧物理身份失配都有原件。

50d 全套回归仍存在失败。三个纯内存 shutdown 测试在全套执行中曾触发原 60 秒门，随后同一原二进制的独立诊断实际为 3/3，通过墙时分别约 268、118、10 毫秒。该诊断提供了进一步定位环境和调度因素的依据，全套回归仍按自身终态裁定。

### 40.3 七种角色的共同任务还需要统一语义

已训练的 Perception/Memory 资产输出源码 crate 类别，现有 HCSN 头预测 Git 事件是否跨 crate。当前 SQL 工具任务则使用数值、stage revision、目标值和条件动作。两套数据含义之间尚缺经过验证的映射。

据此，当前 SQL 正常任务继续整合决策、原始所有者执行和独立验证。新的七角色共同任务采用真实源码检查，由公开源码线索驱动感知与记忆建议，历史事件驱动预测，再决定检查范围、执行 Git 检查并接受独立来源验证。第一轮复用原 75 个样本时，新增独立样本数记为零。收益验证需要另行固定新留出数据、同信息基线和完整费用。

Perception 目前在既有 Memory 入口的 CellInputEncoder 中执行真实的 64 词表编码，并保留自己的类型合同和输出轨迹，持久所有者位于 Memory。后续共同入口需交代这一实际调用关系。独立所有者数量和功能角色数量分别统计。

### 40.4 七个持久绑定的完整容量分配试验

5,120 个部署环境完成了 81,920 个真实冷任务。资格、固定配对与最后一个新任务另计。逐目标核对得到总计 83,169 个真实目标和不同进程身份，并与原 SQLite 记录相连。完整归档包含 158,940 个原文件，原字节总量 7,039,485,215，分块压缩后为 592,139,370 字节，每块都已解压并逐成员复核。

| 数据库所有者操作账目 | 次数 |
| --- | ---: |
| 固定布局对同批实际提交令牌位次需要的补探测 | 117,969 |
| 自适应布局实际补探测 | 92,033 |
| 实际换槽探测 | 8,732 |
| 扣换槽后的部署节省 | 17,204 |
| 历史研发、冒烟和完整资格 | 14,772 |
| 十个真实固定部署副本 | 1,028 |
| 主账净节省 | 1,404 |
| 后续新任务全部 46 次操作也作为追加验证费用时的余额 | 1,358 |
| 把过去 32 次读取全部由自适应独付时的余额 | −162,436 |

主账采用共同历史观测费用口径。相同信息和费用下，普通贝叶斯控制与此规则对全部 33 种可能计数作出相同选择。十个实际配对世界中，自适应使用 1,006 次操作、固定布局使用 1,028 次，自适应 CPU 为 16.876224 秒、固定为 12.220016 秒。操作数和 CPU 得到不同结果，均需进入最终部署评价。[完整结果与详细测量](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c55af8ec1e85f15ad0147e58f2e3f4f6510d2307/qualification-results/continuation-20261209-v9)

两段主服务整票 CPU 合计 8,712.035037 秒。加上有原票或可测内部范围的独立核验，得到可加的 CPU 下限 8,853.434202255 秒。缺少整票字段的早期任务、RPC 和发布工作列为未知费用。另一次 320 对真实冷进程匹配，在输出逐字相同条件下把选定实现 CPU 从 16.344697 秒降至 12.202865 秒。两项成本口径均有完整补充说明。[成本与解释补包](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2334799ccb7cf555db063fbe7cec5815cc0928a3/qualification-results/continuation-20261209-v9/D1-COST-AND-INTERPRETATION-SUPPLEMENT.zip)

### 40.5 时间信用和固定预测头干预的完整结果

新增时间信用研究固定了 1,491 个可用事件，其中训练 745、校准 298、确认 448。确认集有 207 个阳性事件。七个策略各执行 448 次冷决策，每个策略均支付 112 次检查。

| 固定策略 | 检出阳性 | Brier |
| --- | ---: | ---: |
| 固定阈值 | 54 | 0.242100 |
| 按 crate 更新记忆 | 59 | 0.228193 |
| 固定阈值与时间信用 | 55 | 0.242100 |
| 更新记忆与时间信用 | 57 | 0.228193 |
| 普通动态规划停止策略 | 57 | 0.242100 |
| 动态规划与时间信用 | 59 | 0.242100 |
| 动态规划与反向时间信用 | 56 | 0.242100 |

主要比较为动态规划加时间信用与普通动态规划，56 个块中两胜、零负、54 个平局，单侧 p=1/4，预设收益门未通过。全轮实际执行 3,136 个冷决策和 1,232 次 Git 调用，决策阶段整票 CPU 162.243707 秒，入组阶段整票 CPU 8.358171 秒。指数衰减与事件步长属于本次工程假说。[时间信用原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c55af8ec1e85f15ad0147e58f2e3f4f6510d2307/qualification-results/continuation-20261209-v9/GIT-TIMED-CREDIT-448-ORIGINALS.tar.xz)

固定原预测头的 HCSN 干预另执行 825 次真实恢复和 6,600 个动力学步骤，CPU 36.88955 秒。原 75 个样本上的 Brier 为完整历史 0.274835、保持输入门但把历史数值换成训练均值 0.348791、训练集供体历史 0.351424。主要比较七块胜、三块负，单侧 p=11/64。把旧历史输入门清零并使用同一预测头时，Brier 为 0.250654。干预证实历史数值改变了预测，也暴露出门状态和校准的影响。新增独立样本数为零。[固定头干预原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c55af8ec1e85f15ad0147e58f2e3f4f6510d2307/qualification-results/continuation-20261209-v9/CAUSAL-PULSE-ORIGINALS.tar.xz)

### 40.6 当前云资源与剩余完成条件

纽约时间 03:25–03:26，HeptaRuntime 对 qiqian、sunfo、tomas 的三个 Colab CPU 候选和三个 Kaggle T4 候选分别取得 ready 资格。Kaggle 当前提供新笔记本提交路径，三账户观测剩余额度约为 102,472、108,000、108,000 秒。Colab 三候选的当前活动运行时数均为零。旧具体请求的未知归属或 HTTP 错误保存在各自历史中。新的独立数值研究正通过正常计划与执行入口准备，云端执行与结果收集须由实际 provider 回执确认。[本次六候选原始评估](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2334799ccb7cf555db063fbe7cec5815cc0928a3/qualification-results/continuation-20261209-v9/CLOUD-CANDIDATE-EVALUATION-20261209-0825.json)

剩余完成条件仍包括同一源码组合下七类角色的同域共同入口、全套回归的真实通过、同信息同预算的持续任务净收益，以及后代改进算子跨新任务族的效率提高。当前原生接口、容量分配、保持机制和独立信用的结果已经缩小了这些问题的具体范围。
