# Hepta 细胞系统、七谱系与 HIA：审计和实际推进

研究日期：2026-12-21。固定源码基线为 main `7e6060e2290d126527565933ba74a50836990ed0` 与七细胞研究线 `feee57e21565ac71db95f61cb86b10a2c55580fc`。本轮新增内容在既有 `research/seven-cell-numerics-20261213-3f9c` 分支接续提交。

执行时段、实际后端、提交和开放目标见 [DELIVERY_RECEIPT.json](DELIVERY_RECEIPT.json)；137 个 payload 变更路径的仓库大小检查、代码空白检查及原始数据格式提示见 [DELIVERY_VALIDATION.json](DELIVERY_VALIDATION.json)。全部冻结 CSV、SVG 和工具输出保留原字节，一般文本空白检查的提示没有被抹去或记成通过。

## 1. 直接结论

**Hepta 有基础建成以 cell 为计算、状态和学习单位的持续运行系统。应保留执行与所有权骨架，重构可替换内核、时间语义、来源和消费者接口。干细胞采用一套公共生命周期、两种可训练模板，并配套确定性服务；七个功能谱系适合作为第一版职责划分，但不是七个独立大模型，也不是已经证明最优的生物分类。**

当前证据支持真实的小模型学习、持久候选、部分 HIA 数值内核和局部持续状态。它还不支持“真正 RSI 已实现”或“完全超越现有 agent 范式”。这两个目标需要证明：系统持续生成并采用改进，改进在未来独立任务上有净收益，而且改进器本身比旧改进器更有效；搜索、失败、评估和部署必须计入成本。

本轮实际完成两轮机制实验、真实原生调用、新的候选交接和工件发布实现。结果要求把 **PRED 的时间校准、MEM 的持久保持、LEARN 的独立评价与采用** 分成不同工程和研究问题。

## 2. 审计覆盖和版本边界

| 固定对象 | 实际盘点 |
| --- | --- |
| 远端分支 | 5,837 个 heads，5,812 个不同 tips |
| main | 12,636 个 tracked blobs，176,529,072 bytes；239 个 Cargo manifest 均可解析；49 个直接 Hepta crates |
| 七细胞研究线 | 15,612 个 tracked blobs，398,514,923 bytes；238 个 Cargo manifest 均可解析；49 个直接 Hepta crates |
| 两棵固定树的差异 | 无重命名合并口径下 5,816 个变更路径；原 rename-aware numstat 为 5,785 条记录，口径不同 |
| 语义审计 | cell/circuit/runtime/owner/journal；七谱系数值与学习；候选来源、发布及 Agentd 消费边界 |
| 本轮原有 Python 验证重跑 | 31 项通过；属于数值/协议测试，不是全仓产品采用资格 |

这是两棵固定树的**全量文件内容清单与 manifest 盘点，结合关键执行链语义审计**，没有宣称逐行审核了全部 5,837 条分支或重测全部平台。逐文件身份、分支和可重建清单见 [audit/COVERAGE.json](audit/COVERAGE.json)。

研究代码存在，不代表 main 的普通任务已经使用它；主线确有真实训练/发布路径，也不能因七谱系的一个实验只训练两族，就把全仓训练概括成 mock。源码、caller 与测试依据分别见 [实现审计](CELL_IMPLEMENTATION_AUDIT_ZH.md) 和 [架构审计](ARCHITECTURE_RSI_AUDIT_ZH.md)。

仓库整合应先固定产品行为基线，再抽取有效独有增量。此轮没有用批量合并或删除分支代替语义整合。

## 3. 项目远景与干细胞选择

第一层让单个用户的持续任务拥有可恢复状态、可追溯经验、有限在线更新和真实执行反馈。第二层让细胞在同一任务目标和预算下分工，按实际贡献形成可复用组织。第三层才比较结构、学习规则和改进器的跨代改进，并研究跨节点共享有用增量。

细胞应是有输入输出合同、私有状态、运行时钟、可塑性边界和实际成本的计算单元。组织的价值要由跨请求学习、状态组合、恢复和总成本收益证明。共享基础表示、小型私有模块与确定性执行可以共存，细胞分化不要求重复运行七份大模型。

| 层次 | 选择 | 实现依据与下一步 |
| --- | --- | --- |
| 公共合同 | 生命周期、feature/state schema、时钟、参数版本、预算、effects、checkpoint、更新提案 | 保留已有 owner/journal 和 prepare/infer/decide/commit/propose_update |
| 语义模板 | 共享冻结 encoder，私有小 head/adapter，显式 uncertainty/abstain | 已有共享特征与真实 head 学习；本轮新增 Q24 原生 head 对齐 |
| 时间模板 | 私有连续/事件状态、读出、dt、reset、checkpoint，可选不同 kernel | 已有 GRU/diagonal SSM/rot2 BE；跨调度和持久保持分别验证 |
| 确定性服务 | 验证、执行 owner、持久存储、预算和恢复 | 保留明确接口；确认任务、标签与采用条件独立固定 |

基础模型的选择应服从真实任务、输入权限、设备、feature ABI 和延迟，再比较共享 encoder 与私有适配。当前证据不足以指定唯一最优 foundation model。

三种现有分类不能混同：七个功能谱系是 **PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN**；主线 11 个 `CellRoleV1` 是 Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication；HNMF 的七种 engram population 是另一套记忆内部分类。五个 prepare/infer/decide/commit/propose_update 是协议动作。

保留 V1 的 7–128 个实例、默认 2/上限 3 个可塑实例等现有实验边界，以便旧结果可重建；扩容使用版本化合同和资源测量。职责数、模板数、可训练模块数、运行实例数是四个不同数量。

## 4. 七种分化细胞：当前能力和下一段 HIA 开发

以下“当前”限于固定源码和已检查证据，不将局部研究实现等同于产品采用。

| 谱系 | 当前真实进度 | 下一项研究与 HIA 工作 | 核心验收与强对照 |
| --- | --- | --- | --- |
| **PERC** | shared semantic head、有界投影、missing mask；七族 closure 的表示简单，未训练通用多模态感知 | 固定真实 encoder、特征身份、可用时间和缺失语义；小 adapter/投影进入可替换 kernel | 同 encoder/信息/预算；共享与独立适配；表示漂移及输入泄漏控制 |
| **MEM** | semantic head、精确 key 检索；另有 HMCELL3 Q12 模型及真实更新/恢复；联合实验确实训练 MEM head | 持久寄存/episodic store 与连续短期状态分工；有界写、保持、清除、读出接 state owner | first-cue、干扰、保持、检索成本、冷恢复；普通 replay/history/同容量显式记忆 |
| **PRED** | GRU/BPTT、diagonal SSM、HIA rot2 BE、checkpoint；本轮新增真实 probe 与校准实验 | 新校准的量化合同、事件映射和多网格训练；明确积分步、事件时间和读出时刻 | 新输入/调度/时长的多步误差、校准和真实成本；线性/history 强基线 |
| **CTRL** | 固定 margin/dot 合成和 frozen NumericAlgorithm；七族实验未学出控制策略 | 固定 NDU 和成本口径，比较固定/可学路由、有限 MPC；native head 接实际 circuit consumer | 同动作、信息和预算；约束满足与净效用；区分能力和预算重分配 |
| **VERIFY** | required/equal/member/range 等 RuleVerifier 及身份/恢复检查 | 分开数值、来源、质量、保持和成本评价；小置信度/OOD head 与确定性检查组合 | 漏检、误拒、校准和额外调用成本；确认标签独立 |
| **ACT** | invoke/readback 和本地 ledger；相关 closure 明记 external_effects=0 | native action head 接既有效果 owner；动作、结果、反馈绑定原 generation | 授权任务完成率、恢复、结果延迟、重复效应控制 |
| **LEARN** | dense/diagonal/readout、source-set、durable scalar-credit；七族实验主要训练 MEM/PRED | 接 A5a/A5b 后的独立评价、selection、activation、下一任务消费；再研究有限学习规则/分化候选 | no-update、梯度/replay、固定改进器；未来任务保持、全成本和改进器比较 |

目前是“七种职责可表示、部分计算与学习已有真实实现”，不是七族全部拥有独立、端到端、可采用的学习能力。

## 5. 最新研究的实质启发

[NEUROSCIENCE_UPDATE_ZH.md](NEUROSCIENCE_UPDATE_ZH.md) 已核对正式论文、会议和 advance publication 的原始来源。主要研究落点如下。

- Nature 2026 的 vectorized instructive signals：研究细胞特异的有符号局部 credit；小鼠特定任务结果不能直接证明大型网络通用精确 BP。[原文](https://www.nature.com/articles/s41586-026-10190-7)
- Nature Communications 2026-11 的 gBTSP：比较局部 eligibility/plateau 驱动的快速写入和巩固；仍要测 credit 的来源、深度和结构限制。[原文](https://www.nature.com/articles/s41467-026-79000-y)
- 2026-11 的时间细胞/状态空间研究：比较时间基底、相位、阻尼和可读性；直接促成本轮机制实验。四个 BE 二维块不等于完整复现论文。[原文](https://www.nature.com/articles/s41467-026-79286-y)
- 2026-12 的 E/I 局部误差机制：给受约束可塑性提供对照，但 top-down/Jacobian 信息成本要计入。[原文](https://www.nature.com/articles/s41467-026-79423-7)
- CritL、ICML 2026 AdamO、iTDS：分别关注全模型输入输出敏感度、层间等距、慢稳定调节；这些对象与递归状态收缩不同。[CritL](https://www.nature.com/articles/s41467-026-79645-9)、[AdamO](https://proceedings.mlr.press/v306/rosseau26a.html)、[iTDS](https://www.nature.com/articles/s41467-026-70920-3)
- ICML 2026 Experience Faithfulness：移除/置换经验，测因果依赖；缓存存在不等于模型有效使用经验。[论文](https://proceedings.mlr.press/v306/zhao26aw.html)
- NeurIPS 2026 ALMA：将 memory schema/retrieve/update 程序作为有限搜索空间；固定基础模型、输入、轨迹、检索字节和调用预算。[作者项目](https://yimingxiong.me/alma)、[会议目录](https://neurips.cc/Downloads/2026)
- 多 agent 严格评估与 ICLR 2025 ADAS：同预算单 agent 多次采样、上下文分离、显式分解必须成为实质对照。[多 agent 评估](https://multi-agent-eval.github.io/)、[ADAS](https://proceedings.iclr.cc/paper_files/paper/2025/hash/36b7acf6f6010652b3f2a433774a66fe-Abstract-Conference.html)

这些工作给出机制和可证伪实验，不为 Hepta 的七族最优性或 RSI 结论直接背书。

## 6. 本轮实现和实际验证

### 6.1 真实候选交接与新 HIA head

A5a 新增 `TemporalCreditJournalV1::read_candidate_handoff`，读取已有 durable Completed/Candidate，保留原材料、完成关系、HEPTACH1/native 两种编码和 semantic head 身份，使用真实 encoder owner 的源/候选 generation 做有界配对评价。已知训练来源重叠被拒绝；调用方声明本身不认证样本独立性，结果仍是描述性评价。

最终 as-tested 源通过 **17 项普通测试、2 项独立进程 cold 测试**。之后按仓库规则完成 `just fix`、`just fmt`，保留前后源和差异，未在 fix/fmt 后复测。早期缺依赖缓存、编译修正和 cold 文件锁一次重试一并留存；最终两个 cold 读者串行，gate 无 flaky。[A5a 证据与重放](handoff_validation/README_ZH.md)

新 HIA Q24 head 用固定 B3 构建，完整 Q48 累加后向零截断，双遍验证保持拒绝零写。**28 次实际 native 调用通过**：4 次真实 A5a 配对与 Rust 逐项一致、24 次边界调用，其中 8 次拒绝。原源 SSE Q48 为 719355482472448，候选为 768833505722368，**候选更差的结果完整保留**。数值正确没有被改写成学习改进。[HIA 合同与执行记录](native_head/README_ZH.md)

闭区间 `[-2^27,2^27]` 所需 signed 位宽的文档误写已更正为 29 位；原构建快照和 receipt 保留，数值源没有因文档修正改变。新库 25,384 bytes，本轮无性能加速比结论。

### 6.2 真实发布和来源连续性

A5b 把 temporal 完成来源接到真实 `LearningArtifactOwnerService`。动作含义必须在训练前绑定；保留混合编码前驱、原 registry storage/history prefix、实际 writer result、历史 ACK，以及独立 source/artifact 后检。测试真实关闭再打开 Artifact owner，从原文件读取并数值执行 action head。

另一测试在发布实际成功后使来源失效，仍保存原 ACK；重试因前检失败不再进入 writer。旧二维案例明确拒绝，未补零改称兼容；成功案例使用训练前绑定的五维父工件。

最终 gate 为 **22 项普通测试 + 2 项独立进程 cold 测试，共 24 个唯一测试**，包含 A5a 的测试，不能相加成 43 项。发布测试的 Artifact owner 重开在同一测试进程中；两项另起进程的 cold gate 读取原 journal。随后 `just fix`、`just fmt` 均成功，未复测，差异和原执行字节完整保存。[A5b 合同与结果](temporal_publication/README_ZH.md)

来源检查和持久发布是顺序操作，不是跨 owner 原子事务。独立质量、selection、activation 和真实任务采用仍未由这段实现完成。

### 6.3 时间状态：实际失败机制与有限改进

第一轮固定 9 候选、8 seed、72 次拟合，保留 6,912 条逐 seed 指标。它表明：旋转与阻尼/输入映射必须控制；固定坐标变换下的相同信息子空间仍会受读出正则化影响；训练读出与测试动力学失配能造成大误差。可观测性也不等于有限样本下的稳定可读性。

第二轮用全新 8 seed，在生成新数据前冻结协议，运行 10 候选、56 次实际拟合，保留 **13,440 条逐 seed 指标**。预声明主候选 `rot_multigrid` 每候选每 seed 只用 256 个短窗样本、一次 8→4 ridge 拟合；三个解析控制复用单网格同一 W/bias。

| 振荡目标，15 个持出调度/长时程组合 | 单网格 | 多网格主候选 | 配对结果 |
| --- | ---: | ---: | --- |
| 平均 NMSE | 0.111882 | **0.030527** | 降低 72.7%；8/8 新 seed 改善 |
| 每 seed 最坏条件的跨 seed 平均 NMSE | 0.241563 | **0.043510** | 降低 82.0%；8/8 改善 |
| 每候选每 seed 的训练 microsteps（未合成） | 2048 | 4928 | 多网格为 2.40625 倍；不等算力 |

主候选平均指标 seed 标准差为 0.020634，训练波动仍明显。四种目标都受过监督；持出的是新输入、调度和时长，不是未见任务。跨时长复用序列前缀，统计单位为 seed。

在事件表示 `h⁺=Ψh+Γu` 下，校准 Γ 不能自动改变 Ψ 的极点。同 Γ、同 W 对照将测试 Ψ 换成训练参考 Ψ 后，振荡 NMSE 从 0.074514 降至 0.007260，定位了剩余转移失配。训练参考不是连续动力学真值；改变内部调度也有实际含义和费用。此比较假设事件内驱动恒定且只读取事件终点。

**强基线依然很强：**history8 的主振荡 NMSE 为 0.007969；主候选 first-cue NMSE 仍为 15.70，远高于零预测的理论值 1；同 8 维显式首值寄存约为 1.09e−8。因此本轮支持 PRED 的校准方向，同时要求 MEM 使用显式持久机制。[校准完整结果](temporal_resolution_study/calibration_followup_v1/RESULT_ZH.md)

另复用固定 BE artifact 实际执行 **86 次 HIA 调用、344 个二维块、688 个坐标**，全部匹配冻结整数 oracle；每步状态来自前一次真实 native 输出，guards 和前后帧完整留存。这是旧 artifact 的新增执行，本轮 host 新校准还没有原生化。[原生 probe](temporal_resolution_study/native_probe_execution_v1/README_ZH.md)

![时间网格泛化与首 cue 保持](temporal_resolution_study/figures/temporal_generalization_and_first_cue.png)

图为第一轮冻结数据的算术均值 ± 1 个 seed 样本标准差，n=8；右侧横轴为 log2、纵轴为 log10，仅改变显示尺度，没有在 log 空间求均值。[图源与数据](temporal_resolution_study/figures/README_ZH.md)

五份超过仓库 500 KiB 限制的原始数据无损打包，原 NPZ ZIP 字节也保留。独立重建的 68 个原文件，以及 3 份历史证据 manifest 中的 34 个条目均核验通过；没有重训或重新调用 native。所有数据包小于门限，未改 allowlist。[一条命令还原原布局](temporal_resolution_study/STORAGE_ZH.md)

## 7. 架构重构的五个实际边界

1. **CellKernel**：将 Sparse 等具体类型从生命周期中隔离，kernel 声明 I/O、state、精度、effects 和 target。第二个真实 kernel 必须走同一个 owner/consumer，新增 descriptor 不足以完成替换。
2. **StateOwner**：参数与动态状态分开；绑定 cell/generation/clock，统一 checkpoint、恢复、reset 和更新时间。语义 head、连续状态、持久 MEM 各有 state schema。
3. **TimeContract**：区分 observation、event、integration、readout 和反馈时间；明确缺失输入和事件内驱动。新实验已证明这会影响数值和任务结果。
4. **CompletedSource**：把严格 Memory 和 temporal 来源接入有实际消费者的版本化接口，保留各自原材料、权限与前驱；不手造私有 published 对象，也不改称 ridge 来源。
5. **Consumer/Adoption**：独立评价→selection→activation→Agentd 下一任务消费，每一步记录真实事件；后检失败仍保留已发生的发布。当前 `CellRoleV2` 描述本身尚不构成 backend dispatch。

本轮 A5a/A5b 已推进来源到发布的一部分交接，尚未将 temporal 来源接入普通 Agentd cold-start/score/adoption。优先补这条消费路径，再开放结构学习。固定树 caller 检索未找到部分研究路由/可塑性 façade 的普通消费者，这不等于断言所有外部部署都不存在。

组合接口、有限稳定性推导与 RSI 实验详见 [CELL_COMPOSITION_AND_RSI_PROTOCOL_ZH.md](CELL_COMPOSITION_AND_RSI_PROTOCOL_ZH.md)。连续子网络的小增益结论只适用于相应冻结数值域；持久 MEM、离散行动和在线变化的规则分别需要保持、恢复和效果验证。

## 8. 七族数量和真正 RSI 的实验判据

保持七种职责，比较 `K_trainable=1/2/4/7/14` 的模块组织。各组输入、动作和反馈相同，分别匹配参数/状态容量、推理预算、训练预算。共享表示、记忆、连续状态、路由、局部学习逐项消融。依据预声明任务的质量—成本曲线决定增加或合并模板。

RSI 必须分开起点改善和改进器改善。冻结旧起点 S0、新起点 St、旧改进器 M、新改进器 M′，运行 `M×S0`、`M′×S0`、`M×St`、`M′×St` 四组。在新任务族上比较收益、保持与总成本，生成 M′ 的搜索、失败、编译、验证和部署也计入。最终确认任务不参与提案或选择。

一次训练下降、手工换算法或本轮助手写代码都不独立证明 RSI。可成立的结论应是“在明确任务分布和预算下，新改进器的未来改进效率提高”，再经过多代保持扩大范围。ADAS、ALMA 和同预算单 agent 是实质对照，不能把现有 agent 一概描述成静态提示脚本。

## 9. 闭合账本

| 阻塞项 | 本轮状态 | 仍需实际完成 |
| --- | --- | --- |
| 版本、分支、分类和来源混淆 | 已盘点并区分 | 产品整合继续绑定固定 SHA 和有效增量 |
| scalar-credit 真实候选交接 | A5a 有界实现和测试完成 | 新来源适配沿用原历史身份 |
| Q24 head 原生精确前向 | 新构建和 28 调用通过 | 扩大维数/平台需新范围与执行证据 |
| temporal 真实持久发布和读回 | A5b 受控集成测试完成 | 独立质量、selection、activation、普通下一任务消费 |
| 固定 BE probe 真实执行 | 86 调用通过 | 新校准不能继承旧 primitive 资格 |
| 新调度/长时程校准 | 独立冻结实验取得有限正结果 | 同实际算力、真实任务、保持和量化后比较 |
| 长期 MEM | 未关闭；本轮旋转时序候选的 first-cue 明确失败，不代表全仓其他 MEM 已受同一测试 | 显式持久写/保持/清除/读取及干扰 |
| 七族全部可塑及普通采用 | 未关闭 | 各族真实训练→评价→采用和任务效用 |
| 新改进器优于旧改进器 | 尚无本轮证据 | 析因、未来独立任务、总成本、多代保持 |
| 全面超越 agent / 完整 RSI | 未证明 | 明确竞争范围与强基线，不能从局部内核推出 |

已核对 HeptaRuntime 资源入口，当前未获得可直接调度的 Colab/Kaggle 接口。本轮 Rust 和新 head 构建在 ROG CPU，小状态实验和复用 probe 在当前 Linux CPU。统一 HIA 工具入口另有旧虚拟环境路径失效问题；固定 B3 直接执行成功与该运维问题分别记录。

本轮是可检查的阶段性成果。实际时长与提交以交付记录为准；没有把短实验或定时任务标称为 20 小时连续研究，也没有把开放项标称为全部闭合。
