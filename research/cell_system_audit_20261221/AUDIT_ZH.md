# Hepta 七族细胞、框架与 HIA 执行链审计

日期：2026-12-21。主线固定基线：`95db28a351a65fe6b274d38c3eac8ad2213c71f8`。

## 一、核心判断与审计边界

**Hepta 已有建设以 cell 为基本状态和决策单位的自适应系统所需的若干真实基础；现有证据尚未证明七族共同形成持续自我改进的产品系统，更未证明真正的 RSI 或全面超越现存 agent 范式。** 下一步应把已有数值核、研究学习器、原生执行、状态 owner、独立评估和实际任务消费者接成可复现的完整路径，再用同预算对照检验分化及多代改进的收益。增加细胞名称、接口或运行时长，均不能替代这些结果。

本轮完成了固定主线的**全仓文件盘点、远端 refs 盘点，以及关键执行链的代码与留存证据审计**。这不表示逐行人工审查了全部 13,870 个文件，也不表示把 5,844 个 refs 的语义合并成一个已经运行的系统。研究分支、主线、HIA 产品分支、已执行资格与待执行方案分别记账；旧 README 与新执行记录冲突时，以固定来源下的具体调用、结果和独立核验为依据。

盘点原件见 [REPOSITORY_INVENTORY.json](REPOSITORY_INVENTORY.json)。主线包含 49 个 `hepta-*` crate；其中 `codex-rs` 10,417 个跟踪文件、`research` 1,241 个、`qualification` 689 个、`tools` 489 个。主线仅发现 9 个 `.hia` 文件，均在数值研究目录；不能据此把独立 HIA 产品树算作已经进入 main。[固定主线源树][S1]

| 证据范围 | 本轮固定来源 | 可以支持的陈述 |
|---|---|---|
| main | `95db28a…`，13,870 个跟踪文件 | 主线接口、调用者、owner、学习与评估实现的实际状态 |
| 全远端 refs | 5,844 个heads引用，指向5,819个不同head对象 | 分支及来源发现范围；不是所有分支的功能合并证明 |
| HIA 产品线，PR #8733 | `93f49478b7056c33f1dd11ef837af70db24594f6`，112 个根层 `.hepta` 源文件 | 独立产品源树及其资格；与 main 分开审计 |
| integrated97，PR #8667 | 实际 head 为 `794cc05a40fc4dfdab7fa9f979626448d5b74115` | 以实际提交核验，不能沿用 PR 正文中另一旧 head 标记 |
| 七族研究线 | `cbae9bf26407225452148539dc1cacf6b4ceea1c` | 七族 population、研究 owner、数值核、持续学习及分片执行证据 |

上述产品树分别绑定 [PR #8733 固定源树][S2]、[PR #8667 固定源树][S3]；七族实现绑定 [PopulationPlan 源码][S4]。即使其中某个分支拥有更多模块或通过自己的测试，也仍需解决来源、ABI、依赖、消费者和实际执行的组合问题。

## 二、先分清三个“七类／角色”系统

仓库内存在不同层级的分类，不能因为数字相近就互换。

| 层级 | 正式分类 | 含义 |
|---|---|---|
| 七族分化研究 | **PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN** | 研究 population 的功能族与资源约束 |
| `CellRoleV1` | Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication | 十一种语义角色描述；不是十一种已训练能力 |
| HNMF memory populations | SensoryTrace、EpisodicBinding、SemanticConcept、ProceduralSkill、PredictiveWorld、UtilitySalience、MetaMemory | 记忆系统内部七种 population；不是整套七族 agent |

分类来源分别是 [population.py][S4]、[cell_role.rs][S5]、[engram.rs][S6]。主线产品准备过程中的七个 composition owners，也不能直接等同于上述七族分化细胞。[产品准备入口][S7]

本轮对主线 `CellRoleV1 / CellDefinitionV2 / CellStepReceiptV1` 的检索得到 14 个文件中的 97 处命中，均位于 `hepta-types`。这说明描述符和测试已经存在，但没有据此发现普通产品路径按这些角色实际分派并组合七族能力。**descriptor 存在与 consumer 存在是不同验收项。**

当前研究 `PopulationPlan V1` 要求不可变实例表、7–128 个 cell，并覆盖全部七族；默认最多两个、上限三个可塑实例。它支持 `shared_semantic`、`stateful_temporal`、`deterministic`、`persistent_memory` 四类实现家族。该约束有利于复现当前实验，却不能直接承载任意数量的可塑 subtype。若要比较少于七族或大量可塑细胞，需要新实验 profile，保留 V1 原义，不能把标签别名当作已完成的重分化。[S4]

## 三、七族的实际成熟度

下表区分已有能力、真实 HIA 路径和仍待证明的部分。研究 Python owner 中的运行，不自动等于 Rust 产品接入；单个数值核的逐位一致，也不自动等于任务收益。

| 细胞族 | 已有可定位能力 | HIA／接入成熟度 | 当前主要缺口 |
|---|---|---|---|
| **PERC** | 共享语义 head；带 missing mask 的有界 Q24 模态仿射投影 | 主线 stem 接收已经数值化的特征 | 原始文本、图像、音频编码 ABI；共享表征的迁移收益、负迁移和完整成本 |
| **MEM** | 学习型语义 head、HMCELL3/Q12 模型；first-cue、first/latest pair 与 ring-delay 持久状态 | 后三类已有真实原生寄存器／环核；本轮完成门控到 pair 的研究 SQLite owner 连续执行及冷恢复 | 普通 Rust 产品 composite 准入与消费；广泛干扰下的保持收益 |
| **PRED** | GRU/BPTT、对角 SSM；有界时间核与参数更新 profile | HIA rot2 backward-Euler 路径；受控 temporal consumer/cold 执行记录 | 强历史基线、时间尺度外推、参数学习稳定性、完整预算及产品采用 |
| **CTRL** | 典型七族实验中为固定 dot／margin 组合；另有学习型 H/W/R 门控 | 独立门控已有参考科学结果与 HIA 数值资格 | 不能把独立 gate 自动升级为已训练 CTRL；需上下文路由、控制收益和资源分配因果证据 |
| **VERIFY** | RuleVerifier；持久累计评估尝试账本 | 账本跨进程、未知结果及预算保留已执行 | 独立采样及评估来源；生产选择消费者；完整数据库回滚的外部单调见证 |
| **ACT** | host invoke/readback 包装、执行账本和恢复边界 | 相应有限资格保留 `external_effects=0` 范围 | 学得的程序性技能；经授权的真实产品任务结果与七族组合收益 |
| **LEARN** | MEM/GRU 实际更新；dense/diagonal 学习、source-set 训练及持久标量信用 | 有具体候选与学习产物，并非仅空接口 | 改进器自身的有效改进、多代未来任务、七族共同学习及完整搜索／失败／评估成本 |

一个重要判据是 [joint_continual_support.py][S8]：它先为七族构建冻结的 `NumericAlgorithm("dot")`，随后只替换 MEM 与 PRED。这个实验支持“七族生命周期中有两个实际学习模块”，不支持“七种认知能力都已完成学习”。同理，主线 [multimodal_stem.rs][S9] 的仿射投影不是原始多模态编码器；[memory_model.rs][S10] 的适配路径把 `prediction_q24` 填为零，不能据此宣称已有完整学习世界模型。

cell 之间通信、记忆和信用也需逐层核对：owner 状态与 replay 已有具体实现，记忆核有真实 checkpoint，eligibility/modulator 和 frozen-credit caller 也有代码。它们仍不能代替一条已经运行的全七族消息循环：谁产生消息、谁消费消息、跨时间如何归因、哪个结果触发更新、更新如何被独立采纳，都必须有对应记录。[信用调用入口][S11]

## 四、干细胞与分化数量：先建立共同契约，再选择实现

建议把基本干细胞定义为**共享表征入口、受限私有状态、明确时间语义、可审计输出和受控更新规则组成的计算单位**。它应能观察输入、提出动作或状态候选，并由原 owner 结算。参数共享、状态隔离与权威写入分开表达；一个逻辑 cell 不必对应独立大模型、进程、数据库或权限系统。

选择 stem 时，应先实测当前 encoder 的部署、共享关系与资源占用，再检验 421M 路径能否暴露稳定 hidden-state ABI。比较中必须纳入“共享冻结 encoder／已共享 421M 配置”这一对照，但它是须实测的配置，不能从设计文档推定当前部署已经如此。仓库已有共享 stem 方案，明确要求比较任务质量、域外行为、校准、负迁移、常驻内存及尾延迟，而非仅挑 embedding 分数最高或参数最小的模型。轻量候选是待比较的替换方案，没有现成证据可以宣布其中一个获胜。[共享 stem 方案][S12] [实验对照要求][S13]

工程上可以先保留一个共同 cell 契约，下接四类实现家族：共享语义 head、有时间状态的预测／控制核、显式持久记忆核、确定性检查／工具核。分化改变连接偏好、时间尺度、状态布局、更新规则和输出效应，而不是复制大量基础模型。MEM 的读写状态不必硬塞进 GRU checkpoint；VERIFY 也无需为了“仿生”而强行变成随机神经网络。

七族适合作为当前功能覆盖和评估组织方式，**“恰好七类最优”尚无证据**。增加 subtype 前，应同时满足：其输出确实影响下游任务；消融或干预能区分其独立贡献；在相同总预算下优于共享／已有细胞；旧任务回归和通信开销可接受。数量是实验变量，不能先固定一个更多的清单再反向寻找理由。具体 K、可塑实例数及分裂／合并条件，应由同目录的 [RSI_DIFFERENTIATION_PROTOCOL_ZH.md](RSI_DIFFERENTIATION_PROTOCOL_ZH.md) 固定。

对下一轮七族开发，建议把“分化”落实为可干预的行为。PERC 负责提供稳定表征及来源，MEM 负责有成本的选择、保持和重放，PRED 负责不同期限的预测及校准；先贯通这三者，使预测误差能够回到实际消费过的表征和记忆。CTRL 再根据上下文、预测和剩余资源选择路径，ACT 让动作编号贯穿执行和结果返回，VERIFY 核对提议与实际提交，并保持任务质量评估的独立来源。LEARN 最后使用这些真实结果提出参数、连接或分化变更，不能把缺少行为反馈的局部自评分数当作信用。

每类先做一个明确干预：固定表示容量置换表征来源；保持读取次数置换被选记忆；保持状态容量折叠时间尺度；保持消息扇出打乱路由上下文；在隔离任务中让检查只记录而不阻断；错配动作与结果编号；保持总反馈量而置换接收信用的 cell。若干预不影响预定任务指标，就需要重新检查该分化是否产生了独立作用。这些是拟议的验收设计，尚不是项目已经得到的神经机制或软件实验结论。

## 五、框架需要怎样重构

### 5.1 应保留的基础

现有架构拥有主 session/tool 执行脊柱、按领域唯一写入者、不可变 run generation、有类型的 owner handoff，以及有界下一代提议。主线 cell 实现还覆盖 admission、推理、状态与决策提交、replay 和 reconciliation。这些都是细胞系统需要的基础，不宜通过重新建立一套 writer、effect runner 或每 cell 一个服务而丢失。[架构注册表][S14] [Cell 生命周期][S15]

runtime 已有状态迁移、旧 writer fence、在途消息检查及回滚；learning/plasticity 也有真实队列和生产者入口。应沿这些拥有权扩展，而不是让 cell 获得不受预算和 owner 管理的任意自修改能力。[状态迁移实现][S16]

### 5.2 真正需要拆开的耦合

`CellDefinitionV1.native` 直接使用 `SparseConfig`，编码请求与 owner snapshot 使用 `SparseCheckpoint`。这把共同 cell 生命周期与某一种稀疏内核的状态形状耦合。增加 enum 或 JSON descriptor，不会自动让时间核、持久记忆核、共享 head 获得统一可恢复语义。[cell_types.rs][S17]

建议新增明确版本化的 kernel/state 契约，绑定实现标识、参数来源、feature schema、状态 schema、时间推进、reset、输出／弃权、测量成本和更新范围。保留现有 Sparse 适配器，选择第二种真正不同的 kernel 贯穿原 owner、冷恢复及实际 consumer，再逐步推广。状态包必须有界、可校验，不能成为任意对象序列化通道；跨 kernel 的状态迁移应有独立资格，不能靠强制类型转换完成。

共同通信契约至少应让接收方知道消息来自哪个 run、cell、参数版本和状态版本，属于哪个时间步，是否已提交，是否允许重放，以及处理它会占用多少预算。顺序执行、异步消息和跨步反馈不能共用一个含糊的“完成”标记。遇到未知结果时保留原 intent 和资源预留，不能为了补齐轨迹自动重复执行；对旧 epoch 的消息应明确拒绝或使用已资格化的迁移规则。灵活度应来自可组合的状态与消息语义，而不是绕过这些边界。

例如，无状态 head 完成后、MEM intent 创建前崩溃，与 MEM 部分 native 返回但 SQLite 尚未结算，是两种不同恢复状态。前者可能存在完整可核验的已保存 head 输出；后者不能把局部寄存器结果当作持久 readback。生产 composite 合同需要同时表达这两个边界，并区分共享一次 head 的测量成本与两个独立部署各自承担的门控成本。该设计要求来自原连续方案已公开的事务边界，并不意味着已有实现已经完成了端到端原子提交。[S27]

主线 `CellPopulationRunV1` 绑定完整实例表到一次 run，本身不负责模型选择、晋升或普通 Agentd 激活。[population run][S18] `CellCircuitRoutePolicyV1::evaluate_route` 有数值实现和测试，但本轮未发现普通产品调用链使用它构成完整循环。[路由实现][S19] `CellUpdatePortV1` 的存在同样不代表该 seam 已有真实主线学习消费者；这不否认其他训练管道及研究分支学习器的实际存在。[更新端口][S20]

主线实现说明仍明确标注选中的 self-iteration coordinator **not product-composed**，普通 turn/automation 路径不能自行合成触发。注册表里的 `L0_STATIC / S0_FIXED / SI0_NONE` 是证据及策略级别，既不能抹去研究分支的新成果，也不能被分支结果自动升级。[当前可塑性实现][S21]

另一个需要谨慎处理的契约是 `CellDefinitionV2.objective_digest` 与 capability profile 中同名字段。现有正向 golden test 明确允许两个不同 digest，并固定该组合。因此，“未检查相等”目前不是已经证实的缺陷；应先定义局部目标和全局目标的映射，再版本化准入规则。本轮没有添加未经证实的强制相等条件。[S5]

## 六、必须纳入的新执行证据与负面结果

**Ring-delay owner 的有限范围已闭合。** 固定结果记录四个真实进程退出 `0/0/79/0`，19 个结算请求，其中 15 个接受、4 个预检拒绝；29 次已提交 native 调用，另有崩溃前 1 次真实未提交 PUSH。恢复保留旧完整状态、空 receipt 和已保留预算。其他六族仍是未使用占位实例，不能据此宣称七族学习或产品部署。[ring 结果][S22]

**评估尝试账本也不能继续笼统列为“没做”。** durable ledger 结果包括 9 个子进程、8 次分配、`next_j=9`，197 次 scorer 进入、196 次返回、1 次未知；未知及拒绝尝试不退还尝试编号和预算。该结果同时承认：没有外部单调见证时，无法识别整个数据库一起回滚的情况。有限生命周期正确性与评估独立性、生产选择、RSI 是不同问题。[ledger 结果][S23]

**Temporal cold 的原始失败必须保留。** 新记录中三个 Rust target 分别通过，原 v2 collector 却退出 1，因为它没有把一次合法 run-start journal append 列入允许变化。后续冻结的独立只读 checker 确认原前缀未变、记录从 2 到 3、恰好新增 `run.capture.3`，并未改写原 collector 失败。该路径在受控时钟和可信 host 重建下冷恢复候选、处理新任务并沿普通 policy 提交；没有重新训练、重新选择、重新激活或外部效果。它支持有限 cold consumption，不能写成整个管道零失败。[temporal cold 结果][S24]

**学习 gate 的收益具有条件性。** 参考研究保留 8 次拟合、12,288 条训练行、六个 family、八个配对 seed、1,572,864 个观测。输入仅为四个带噪观测特征；事件标签、payload、记忆状态和目标不进入 gate。纯保持两条件平均结果有改善，但 shared-interference 的纯保持条件相对 fixed centroid 的平均 NMSE 差值为 `+0.0442356030`，八个 seed 中 4 个改善、4 个变差。把小 margin 改为 HOLD 改善保持，却相对 learned Q24 恶化 mixed 条件：IID `+0.0091306706`、shared `+0.0058307264`。这些负面条件决定下一步研究问题，不能因数值资格通过而删掉。[参考科学结果][S25]

**已有 head 资格是数值一致性。** 原 Colab 执行覆盖八个冻结 head、1,536 个原观测、7,680 行 score，实际 HIA 与独立整数检查一致。这不表示 1,536 个事件分类全对，更不表示已经连续驱动 MEM。[head 资格结果][S26]

本轮因此推进原已冻结的连续方案：seed0、episode0、六个 family 全部 512 步；两策略共享 3,072 次真实 head，分别驱动独立 pair，共 6,144 个原 owner 宏。每宏实际 READ 两槽，核对 `MEM calls = 2R + F + 2W + 2N`、`work = N + 2×MEM calls`；32 步后由独立冷进程重放原尾请求并继续。独立 verifier 从 RESET 分段选择最早／最新 WRITE，核原 payload、保存 provenance、逐步原生字节、SQLite 记录和冷重放零新增调用，不复用 runner 的期望生成代码。[冻结连续方案][S27]

**本轮实际完成 3,072 次 head 与 15,233 次 MEM 原生调用，合计 18,305 次；6,144 个 owner 宏事件、36,610 work units、两个真实进程与 12 次冷重放，冷重放新增原生调用为零。** 首轮独立 verifier 因把原合同字符串 `frozen` 误判为布尔值而 FAIL；保留原检查器和失败报告，仅修正这一处 schema 判断后，同一批保存证据独立检查 PASS。另一次只读审查确认 1,368 个原始文件未增删、未改变字节。详细结果、逐条件表与复核命令见 [native_gate_pair/RESULTS_ZH.md](native_gate_pair/RESULTS_ZH.md)。

这是单 seed 功能资格；十二条 family/policy 轨迹不是十二个独立科学样本。实测运行墙钟为 481.409812812 秒，不能改称二十小时持续研发或长期学习收益。外部无状态 head 不在 pair 的 SQLite 原子事务内；原 owner 也不自动认证外部 gate receipt。生产环境的完整因果准入、全链请求去重仍需要明确 composite 合同。

## 七、本轮已推进的确定性修复

[PR #8779](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8779) 的逻辑修复提交为 `020701128df50632221f2c81f5c5ea9ece806256`，后续仅格式修正提交为 `f20712c54d9dc81a284d08dc4714d8e6e7784704`。原 topology canary 存在两个可定位问题：累计 regression count 可以下降；预算允许的回归观察仍被计为 successful step，可能使候选在健康观察不足时过早合格。

修复保留累计回归数，先拒绝下降再改变历史，并用“观察数减累计回归数”核对成功步数；允许迟到的累计报告，在终态 receipt 中继续对账，终态 safety／lineage／rollback 故障不获得新的成功信用。六个专用行为测试覆盖下降、迟报、过早接受、回归后有效接受、预算耗尽和终态记账；没有新增 observation／receipt wire 字段。[固定修复源码][S28] [固定专用测试][S29]

原逻辑提交的 source-head 和 base-merge 两个 CI job 中，第 19 步均已 `completed/success`；该固定 workflow 步骤包含真实的 `just test --locked -p codex-hepta-plasticity --lib`。尚未从完整日志逐项核对六个测试名称与数量，不能把步骤状态扩展成整个 workflow 通过。原 repo-check 的 formatter 检查失败也保留记录。

后续在 Pocket4 独立完整 checkout 上使用仓库要求的 Rust 1.96.0 修正格式，实际 `just fmt --base …`、`just fmt --check --base …` 和 `git diff --check` 均 exit 0；新提交的两个源文件与该检查产物逐字节一致。新 head 最初查询为 queued；后续架构 CI 的 base-merge lane 在 prospective merge 身份校验处 failure、未运行后面的 native 步骤，source-head lane 仍在执行。旧 head 的两个 lane 后来在第 21 步被取消，但第 19 步已完成的成功记录保留。原生测试、scoped lint 和完整 CI 继续按提交身份分别核验，PR 保持 draft。详见 [CANARY_NATIVE_VALIDATION_ZH.md](CANARY_NATIVE_VALIDATION_ZH.md) 及 [CANARY_FORMATTED_HEAD_CI.json](CANARY_FORMATTED_HEAD_CI.json)。已有 71 项 Python readiness/audit 工具测试单独记账，它们不代替 native canary 测试或模型收益实验。

失败日志进一步确认：事件 base `2d265df…` 与 GitHub prospective merge 第一父 `c5f660f…` 不同，source 同为 `f20712c…`；该失败发生在身份检查，不能写成 native 测试失败或代码冲突。随后已将当时 main `fb2dadf20d79ed579c9047da993c1f9ab5f3519e` 正常合入修复分支，双亲提交为 `bec173c5d5378d00ac06a0056fe4a3243c19b981`。回读确认相对该 main 仅保留两处 canary 文件修改，两个源文件 blob 与此前已格式检查的版本一致。没有修改 CI gate 或重跑旧冻结事件；新事件的最终状态单列，见 [CANARY_MAIN_REFRESH.json](CANARY_MAIN_REFRESH.json) 与 [CANARY_NEW_HEAD_FAILURE_ZH.md](CANARY_NEW_HEAD_FAILURE_ZH.md)。这次同步不意味着已全面审查初始基线之后的全部 main 增量。

## 八、下一轮闭合顺序与成功标准

| 待闭合问题 | 最小可复现交付与验收 |
|---|---|
| canary 修复最终资格 | 原逻辑提交目标原生 CI 步骤已成功、精确格式产物已通过；继续以新格式提交身份核验 native、scoped lint 和完整 CI，保留原失败记录 |
| 共同 cell/state 契约 | 第二种不同状态内核走过现有 owner、实际 consumer、冷恢复、预算和错误路径；Sparse 原路径保持兼容 |
| 七族循环真实消费 | 明确消息来源、路由、时序、状态提交和反馈接收；逐族证明输出影响任务，不以 descriptor 或占位实例充数 |
| 分化收益与 stem 选择 | 先实测当前 encoder 拓扑，再同预算比较共享基础配置、未分化共享 cell、固定七族与可变分化；记录负迁移、通信、训练和尾延迟 |
| 跨 cell 信用与更新 | 真实结果关联到原动作及状态版本；候选由独立评估决定保留／回滚，账本保留失败和未知尝试 |
| 多代改进与 RSI | 冻结未来任务及总预算，对照固定初始改进器；检验后代是否更有效地产生下一代改进，计算全部搜索、失败、评估与采用成本 |
| HIA 产品组合 | 分别固定 main、产品 HIA 和研究源，再验证特征、参数、状态、时间与错误 ABI，以及真实产品 dispatch；不能只比较源文件数量 |

RSI 的关键观测是“改进器的改进能力”发生可重复提高，而不只是模型变好或同一优化器连续更新参数。必须保留未见任务、旧任务回归、候选失败和总资源账本，并防止生成器、评价器和结果观察者共享未申明信息。计算神经科学提供时间尺度、重放、局部学习及上下文路由的可检验机制；它不会直接替软件系统提供 RSI 证明。相应因果消融和代际判据应先写入研究协议，再执行和解释结果。

为避免把不同进度混在一起，后续应分别报告三种能力：固定学习规则能否改进任务模型；系统能否提出并选出更有效的更新规则或结构；更新后的改进器能否在未见任务与同预算下，继续产生质量更高的下一代改进。第一项已有具体研究基础，后两项需要独立的代际证据。某次通过编译、数值一致或冷恢复，解决的是相应工程前提；某个候选获得一次更高分，也还不足以证明改进能力可以递归保持。

本轮按用户优先级尝试 heptaruntime 的 Colab/Kaggle 资源。desktop、rog、ai395及原HIA路径未确认可达；后续main/Mac与pocket4认证SSH探测成功，pocket4还实际完成了原生工程格式检查。虽然主shell PATH未发现hepta-compute，已知pocket4 runtime checkout的文件定位返回过cloud-compute router入口；进一步获取其CLI和worker状态时SSH及文件读取未完成，因此可用性仍未决，不能推断资源不存在。新main只读调查job `1a29b5f6c15-d253-704c` 为launch_unknown，保留原身份，未重派；详见 [COMPUTE_ACCESS_ZH.md](COMPUTE_ACCESS_ZH.md)。未启动新的Colab/Kaggle任务。连续功能资格使用本机可用的**原已构建 HIA 库**，并明确记录执行环境；这不是新的 HIA 构建或大规模训练。后续需要训练及扩展统计单元的工作继续优先使用可实际访问的 Colab/Kaggle。持续工作应由具体推导、实现、实验、独立核验和下一片修正构成；不能用固定每小时两项任务或单个拉长到二十小时的实验代替阻断清单的闭合。每个已闭合项都要说明来源、执行、核验与范围；未闭合项继续保留，运行时间本身不提升证据等级。

## 固定来源索引

全文证据链接固定到具体提交；可变 PR 页面仅用于说明当前工作流。新增连续集成的结果链接由本轮实际执行产物提供，不用历史资格替换。

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/95db28a351a65fe6b274d38c3eac8ad2213c71f8
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/93f49478b7056c33f1dd11ef837af70db24594f6
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/794cc05a40fc4dfdab7fa9f979626448d5b74115
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells/population.py
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-types/src/cell_role.rs
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-memory-retrieval/src/engram.rs
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-agentd/src/intelligence_product_runner.rs
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells/joint_continual_support.py
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-neuron/src/multimodal_stem.rs
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-neuron/src/memory_model.rs
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-agentd/src/objective_frozen_credit.rs
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/docs/design/shared-stem-multimodal-ndu-fastpath.md
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/docs/learning/SHARED_ENCODER_STEM_CELL_EXPERIMENT.md
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/docs/architecture/ARCHITECTURE.json
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-neuron/src/cell.rs
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-runtime/src/cell_split.rs
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-neuron/src/cell_types.rs
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-neuron/src/cell_population.rs
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-intelligence/src/cell_circuit_route.rs
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-neuron/src/cell_update.rs
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/docs/modules/learning.plasticity/CURRENT_IMPLEMENTATION.md
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/research/cell_biomimetic_20261221/continuation_v2/ring_delay_owner/OWNER_RESULTS_ZH.md
[S23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/research/cell_biomimetic_20261221/continuation_v2/adaptive_promotion/durable_ledger_v1/RESULT_ZH.md
[S24]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/research/cell_biomimetic_20261221/continuation_v2/temporal_consumer/cold_process_v1/execution_rog_v2/RESULTS_ZH.md
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/research/cell_biomimetic_20261221/continuation_v2/learned_gate/analysis_v1/RESULTS_ZH.md
[S26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/research/cell_biomimetic_20261221/continuation_v2/learned_gate/hia_qualification_v1/RESULT_ZH.md
[S27]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/research/cell_biomimetic_20261221/continuation_v2/learned_gate/hia_qualification_v1/next_pair_plan_v1/PROTOCOL_ZH.md
[S28]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f20712c54d9dc81a284d08dc4714d8e6e7784704/codex-rs/hepta-plasticity/src/topology_canary.rs
[S29]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f20712c54d9dc81a284d08dc4714d8e6e7784704/codex-rs/hepta-plasticity/src/topology_canary_regression_tests.rs
