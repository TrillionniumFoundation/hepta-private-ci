# Hepta 细胞系统全仓结构审计、研究判断与 HIA 开发方案

项目始于 2026-12-23（America/New_York）。第二十三版研究基线 70575e65；MEM 产品 0709c7d3（core 102190b0 + caller）/ draft PR #8795，HIA producer 修复 1991b4a / draft PR #8796，新增分段诊断 9c9603e / draft PR #8797。main 最近一次完整增量核对为 c85ff8b8。历史源码、作业与实验条件保持各自身份，不追认为最新 head 测试。

## 一、结论与推荐路线

Hepta 有建设以 cell 为基本单位的仿生 AI 系统的可行基础。现有私有状态、持久 owner、原请求恢复、版本采用、实际训练和学习协调可以承载这条路线。推荐目标是：让计算单元具有自己的状态、时间尺度、可塑规则、消息合同与资源约束，并让组织结构在独立任务收益驱动下演化。

目前的证据支持“已实现若干可执行部件并形成研究原型”，还不足以确认七谱系共同学习、改进器的多代递归增强，或全面超过现存 agent。接续工作是把已接通的两种真实状态推进为连续执行和真实两代学习，再以同信息、同总预算的独立未来任务检验收益。

基本设计建议为 **一套共同执行 stem、四种初始内核家族、七个功能谱系、动态实例数量**。共同执行 stem 是合同和生命周期；共享 encoder 是须测量成本与迁移效果的实现选项。七个谱系不要求七份大模型或七个常驻进程。现有框架应围绕状态、内核、日志和实际消费者做针对性重构，保留已经有效的 owner 和恢复基础。

## 当前执行边界（第二十三版）

最新 main 的既有完整核对为 `c85ff8b89a7111f5deb37e0c42434ab78dac2026`；对应增量为隐私路径清理，没有源代码变化。下表以各自实际源码与原作业为单位，公开交付不重新公开已撤回的原件。

| 工作 | 实际结果 | 接续边界 |
|---|---|---|
| 持久信用 owner 与 Worker 集成 | Neuron 完整 403、Worker 完整 197；21 次真实三核调用全部返回；fix/fmt、完整最终源静审完成，13 个集成源/锁变更已推 541a00a2 | 源码集成和恢复资格已推进；本轮另有新进程冷开旧owner副本读取，原路径中断续行/pending恢复、CURRENT默认采用及未来收益仍分别验证 |
| 双父版本三核链 | quarter 2、trace 6、MEM 13；未知 0；修订检查器通过原 618 文件 | 两次同进程 drop/reopen、六次 duplicate 新调用为 0；原 checker 的首次失败保留 |
| MEM 精确损失与真实前缀 | 原数值14保持；新core完整600通过，caller完整197通过/2 ignored；另一次真实历史前缀调用返回，ΔQ48=−532575944704，旧owner用量21保持 | 人工outcome的N=1前缀；独立150文件复核PASS，A/B源推102190b0/0709c7d3；final差分静审、fmt后未重测，不推为未来收益或自动采用 |
| HIA tokenizer 分段诊断 | 新完整 86 测试、同源新 example、5 真实互操作案例通过；三最终源推 9c9603e / PR8797 | 14 次各自通过原单调用期限；累计 burst 3.258258953 秒，<1 秒诊断 false；真实模型与 Memory 消费资格 false |
| tokenizer 主要宿主成本 | 两个 host_verify 共 3.049017722 秒，占 burst 93.5781%；它们重读 Python executable、producer、manifest 三项 | Python 25 文件检查在 worker_request 内。现有路径没有不可变内容能力，不能删 hash 或仅用 mtime 缓存 |
| 正式两代 V4 | 原 exit1；88/112 代闭合：55 REJECT、16 NO_UPDATE、17 FAILED_NO_CANDIDATE、0 ACCEPT；E 未释放 | 不是完整 56 单元/七方法比较，不构成学习收益或 RSI 证据 |
| V4 原件可用性 | 原完成收集时 880,316 文件/3,847,646,654 B；原归档 845,613,332 B，当时完整核对 | 本轮重访部分逐 phase 文件及原归档路径不可得；原 COST_RECORDS 7,575,598 B 与 SCIENTIFIC_RESULT 的完整摘要仍匹配。历史收集成功不等于所有旧路径当前可用 |
| 增量成本审核 S1 | V2 实际 exit0：原8052行、94边界全字段相等、12异常组通过；2次聚合读取、0逐phase原件读取；原SCI仍INCOMPLETE。十三源已推2494f545 | 资格仅为原聚合语义一致；V1首文件缺失失败保留，逐phase可用性、冷恢复、live接线和实际提速另验 |
| 分化与实例研究 | 六组精确整数/有理数算例完成；职责、内核、连续 profile、实例数分开建模 | 0 模型/训练/native；不是经验性增益或普适最优数量 |
| 跨平台 CI 原 run | 原0344 run的41项现全部终结：25 success、12 cancelled、3 skipped、1 failure | CI required因bazel依赖abandoned被原门拒绝；未取得六个具体Windows持锁target日志，不能推为这些断言失败或通过 |

MEM 21 次 native 观测墙钟合计 0.000413298 秒、宿主传输 4.545817537 秒、episode 10.320283085 秒。新 exact-loss 14 次 f0 周围区间合计 0.000453273 秒、原 wrapper 0.495270094 秒、外层 h 1.261 秒。各自区间相互包含；FFI 周围观测不能当作隔离机器码基准，也不能以小核速度推断端到端收益。

正式 V4 的八个 box_lsq 第一代在求解器前遇到 producer/consumer 字段不一致；八个第二代保持 NOT_STARTED。单键静态修正继续严格要求字段存在且为零。另一个 last_row 第二代在原截止后被派发前拒绝；不延长旧预算或释放旧 E 来覆盖失败。见[原失败与宿主成本](learn_a4_b2_failure_repair_v1/FAILURE_AND_HOST_COST_DERIVED_V1_ZH.md)。

七谱系的具体内核、状态、消费者、强对照和逐片验收见 [HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md](HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md)。[真实前缀派生结果](mem_conditional_credit_v1/accepted_prefix_public_v1/)记录完整源映射与原数值。原固定表示/25参数的两代研究只依赖BVLS字段与live成本修复，可与新的PERC/PRED/ACT接线并行，新的跨谱系评价则依赖连续闭环。

本轮新增结果分别见[MEM 完成源映射](mem_conditional_credit_v1/native_vertical_public_v1/)、[精确损失实际数值资格](mem_conditional_credit_v1/exact_loss_public_v1/)、[tokenizer 分段诊断](hia_tokenizer_diagnostic_public_v1/)。已有[细胞实例研究](cell_instance_ndu_v1/ROOT_REVIEW_AND_RESULTS_ZH.md)保留相关误差、互补能力和成本约束的反例。组织优化仍须接入实际递归 NDU 与独立未来任务。

下面的第十九版是历史快照。当前进展以本节和执行记录 10.49–10.53 为准。结构与七谱系路线也见 [集中报告](CELL_SYSTEM_STATUS_AND_PLAN_ZH.md)。

## 第十九版执行快照（历史）

[基础产品 PR #8792](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8792)、[MEM 功能 draft PR #8795](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8795)、[HIA tokenizer 修复 draft PR #8796](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8796)与[研究 PR #8781](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8781)保留各自基线。全仓结构盘点和关键实现链的审阅已有完整记录；历史 heads 与增量清单不等于逐行审核整个仓库的所有历史内容。

| 切片 | 已实际完成 | 仍需独立完成 |
|---|---|---|
| 组合消费 | Sparse/MEM 真实提交、完整因果读集、当前性和独立后选择评估；连续 CJ04 的 12 定向分段通过 | 原五次完整门取消保留；精确组合的完整资格和默认采用 |
| 分化与参数读取 | CJ05 的 10→5+5 安装、13 定向及 Neuron 386；R1 完整 head 与 CURRENT 核对，386/310 两片各自通过 | 七谱系共同学习、真实采用后的同预算收益 |
| 版本信用数值 | 原版本迹 220 native+6 host；新 quarter 核 33 native（10 正常/23 拒绝）+6 host，未知 0、完整留存和释放 | 与真实 MEM owner 的同一次组合、向量/多参数扩展 |
| MEM 参数 Stage A/B | A 的 12 源、完整 Neuron/Worker 583 通过；B 的 5 目标通过和两最终测试源 c96eb633；各自完整原件已发布 | 普通测试不替代真实数值端口或采用效果 |
| 持久信用 owner | 完整 Neuron 403 通过，包含 17 新项各一次、0 skip/retry；26 源已推 daf747f8；完整 1259 成员归档已推 8bbc013 | 三核 21 次双父版本组合；Windows 与新链候选采用仍另验 |
| 组合依赖与构建准备 | V2 Cargo 离线缺包失败保留；一次固定依赖 fetch 后，V3 原 metadata 成功；原 Bazel update/check 各 exit0；全部 11575 源与两锁核对完成 | 普通完整 Worker 门及其同次实际 ELF，之后才能执行原 21 次 native 链 |
| 当前 HIA 候选审阅 | 8c1456 相对旧 2855028 的 179 提交、964 路径清单完整；261 重点路径分为 246 已审与 15 撤回排除 | 117 完整新正文与 129 完整差分分别计；不扩大为全历史逐行审阅 |
| HIA producer 修复 | 原 Python 8 成功/1 预期失败→9 成功；完整 Context Compiler 86 成功、0 skip/retry；新构建 example 与原 5 个真实互操作案例通过；fix/fmt 后源码与测试时全等；1991b4a 已推 PR #8796 | 14 次计数累计 burst 为 2.992941902 秒，累计 <1 秒诊断为 false；14 次分别通过单调用硬期限；真实生产模型及 Memory 消费资格仍为 false |
| 正式两代研究 | V4 固定 56 单元/112 代、输入、预算和唯一 GO 已冻结；11:39 UTC 仅查原权威状态仍 running | 原终态、完整结果、唯一 E 释放与任务收益；不读取运行中 E |
| Windows 平台 | 原 WAL 7、paths 9 及 launcher Python 72 各自通过；11:33:35 UTC Windows Bazel MSVC shard 2/4 job 成功 | 该 job 的 target 级日志尚未取得；不能据 job 成功推定六项 Neuron/Worker 持锁回归已运行 |
| CI 整体 | 11:33:35 UTC 原 run 51529838132 全 37 项：14 success、3 cancelled、10 in_progress、7 queued、3 skipped | 两个 Linux shard 在约 40 分钟取消，原完整日志保留；其他任务仍以原终态为准 |
| main 更新 | 最新核对 fd736034，已核对的隐私路径修订未改变 codex-rs/scripts/hia 源码子树；tools 仅 hcsn 的 JSON 记录变化 | 不将研究元数据变化登记为七谱系能力升级；不重新公开撤回私有原件 |

持久 owner 的首次 E0433、一次写入前 mode 拒绝、非 Unix 测试辅助修正和格式差分均保留。完整原件归档 28,606,653 B，1259 成员含 1255 原件和 4 控制文件，已发布于 [owner 完整归档](mem_conditional_credit_v1/rust_owner_complete_raw_v1/)。403 项发生在已测源码；最终源码另列，没有把未运行的 Windows 辅助路径登记为测试成功。

HIA 246 路径专项完成与独立神经科学复核已推 [db03df0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/db03df057900e3ce0c2758714b31a0c46926179c)。当前 manifest 的 116 项含 111 opt-in 生产条目与 5 oracle；它们不是 111 次新执行。七种 Engram 检索分组也不是七个功能谱系。源码中存在真实 provider/Memory 调用路径，不等于本次审计已完成真实模型绑定、持久写入和迟到信用资格。

[两文件 HIA 修复 1991b4a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1991b4a27bbe99abb0cf9c2e0ec925537dcc28fb)保持原完整身份检查。被测 example 是同源显式构建的 1,917,912 B ELF，原 Cargo 标记 fresh:false；稳定副本已封存。实际 86 项 Rust 测试、原五案例互操作、fix/fmt 各有独立作业和完整流；最终 10970 源投影与测试时全等，未格式化后重测。累计 2.993 秒的性能诊断 false 与两项生产资格 false 保留；该累计比较不是原功能断言，不能推断任何单次 count 超时。

Bazel 两命令后 MODULE.bazel.lock 逐字不变，空差分已由 root 准入；Cargo.lock 保留此前实际 V2 Cargo 生成的唯一 Worker 依赖边，不误归因为 V3 修复。这个准入只关闭依赖前置，普通测试和 21 次真实调用仍分别执行。固定正式 V4 保持原作业、原预算、原 lease 和原失败历史；没有重派或用经过时间推断科学成功。

## 二、审计基线、覆盖范围与分支关系

| 对象 | 固定身份／观测 | 用途 |
|---|---|---|
| 初始 main | `e55140041978c97454b0ba0d66f7b6b833e97850` | 主线架构、代码与文档审阅 |
| 中间 main 观测 | `17568f4011b1947a3731dbc764689244b6ef0ac5` | 两项后续提交、150 文件变化均在 HCSN 研究路径；当时 Rust/docs 路径不变 |
| 后续 main 观测 | `8ff72549f6972c29fa4466e1b77be918ad353b83` | 相对17568f4新增10提交、62路径，其中9个Rust路径；联合预测/风险敏感控制已另行审阅，未改变本轮Agentd/neuron/worker-host路径 |
| 七谱系数值研究源 | `cbae9bf26407225452148539dc1cacf6b4ceea1c` | population、数值核、持久 MEM transport/owner、旧学习实验 |
| 本轮 cell 研究审阅起点 | `c7828c267f05a406269b9a65d7851ec73241ce02`，PR #8781 | gate-pair、joint belief、风险核、rollout、Uniform 后验 |
| HIA 集成候选旧审阅点 | PR #8667，head `2855028ae10a302f6a0a193601bb501bdbdbd4ef` | 保留历史审阅基线 |
| HIA 集成候选当前点 | PR #8667，head `8c1456bad6b6169c68591fece26f2da111d82b06` | 179提交/964路径增量；仍为候选，分文件阅读覆盖另列 |
| 第十九版 main | `fd736034772fe27e3b7717aca8883909eea30843` | 6e2a66之后的隐私路径修订；该版完整tree差异已核对 |
| 第二十版 main | `c85ff8b89a7111f5deb37e0c42434ab78dac2026` | 相对 fd736034 一个隐私清理提交、80 路径，没有源代码文件变化 |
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

本轮 owner 适配候选已经把可配置 ObjectiveStart、真实文件 Cell owner、提交后 checkpoint 和宿主评分端口接入实际 canonical runner，并让普通调用者消费返回的 request；后选择评估候选进一步实现为实际选中 B 的候选及其 context 请求独立评估材料。后选择评估及截止时间修复已通过16项定向检查、Agentd全crate337/337（6默认跳过），最终十二源已推送81f3876；A→B由真实Cell输出决定，旧候选/旧context/provider失败无fallback。原16项属于337项子集。两片内部开发代号 P1/P2 均属于第十一节优先级 P1 的生产接入，不等于该节的信用链优先级 P2。第二种真实HIA持久状态现已进入同一Agentd消费者并通过第10.15节的功能资格。默认宿主provider、合格的真实scorer和最终产品准入仍有独立出口，不能因测试fixture能返回材料而登记为默认产品已经启用。

### 3.5 多细胞组合必须记录实际因果读集

CTRL 可能读取 PRED 第 r 版、MEM 第 s 版，再形成动作。评价必须绑定这组当时实际可用的输出，不能事后用最新状态替换。各 cell 独立 CAS 不构成七细胞原子事务。建议第一版采用有界串行 macro-step，冻结 producer 版本、可用时间、子调用、成本预留与最终提交关系；未知原生结果保留原 intent，等待原请求核对。

### 3.6 本次版本接线失败对架构的直接要求

B2实际初始化失败和随后静审出的消费断点表明：只把kernel替换为新ELF，不能保证上层自动理解新资格格式。高度可分化系统需要明确的当前实现、资格schema和父谱系三层描述。建议下一版共同stem携带kernel/state/parameter ABI、当前源码及实际执行件、当前资格种类/版本、可接受输入域、父资格谱系和实际owner采用版本；消费者按声明的合同处理，不能把父资格的字段数量硬编码为每个新实现的要求。

这种描述不能变成“manifest写PASS便可采用”。实际owner仍需核当前字节、完整原件、调用上下文、原期限和角色允许的状态/副作用；由已核对的有类型实例进入执行链。完整检查结果可以绑定不可变实例和特定owner代次，其失效规则须明确；一个跨版本/跨任务的全局布尔PASS不可复用。当前V3是为冻结研究修复六处接线，尚未实现这种通用运行时描述。

生产开发应依次分开：核/状态schema、当前实现资格、采用迁移、实际后续消费。参数新版本不直接继承旧版本条件信用；状态迁移和共同祖先信用必须带真实映射及额外项。源码格式化后的文件身份与此前获资格的ELF身份也分别记录。该设计让新增profile或谱系沿既有owner接入，并使版本错误在派发前被定位。[本次真实失败与接线修复](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7ac27ae2ab13d1c16cc227d7195a112490a858c1/research/cell_system_audit_20261223/learn_a4_storage_b2_v3)。

### 3.7 阶段与采用合同必须共用语义域

正式V3启动后的继续审阅发现：coordinator取T2首个样本做真实next-use，ledger却只接受V1/V2的ID。原训练与验证subject互斥；合法T2不能通过这条ACCEPT记录门。root主动取消原唯一job，权威终态为cancelled/-15、非timeout；不能把实现故障产生的NO_ADOPTION解释为学习规则没有改善。[原取消与诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b30ec84d95d51abcfcb793cb68f9bd65340d2c40/research/cell_system_audit_20261223/learn_a4_storage_b2_v3/formal_v3/cancellation)。

V4只将probe改为当前代V1/V2固定首行，88成员中另87份不变；原白名单、owner、回执去重和一代一次真实接续使用均保留。原PROTOCOL没有硬定T2；改变的是接续输入，不是学习方法、阈值或预算。静态域关系已经核实，实际ACCEPT仍须新原调用证明。[一行修复与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3168c3421e5fea29a6d67bb5c3e9dcd9edb7e78b/research/cell_system_audit_20261223/learn_a4_storage_b2_v4)。

共同stem因此还应包含数据split/role、允许用途、可用时间与encoder版本的WindowRef，以及代次、阶段、标签范围和固定允许集合的PhaseScope。调用方与消费者从同一版本合同生成允许域；数值接受、实际采用、实现故障、基础设施故障、预算停止与UNKNOWN分别记录。新分类不回写旧记录。先完成固定表示的真实学习采用链，再完成MEM/PRED→CTRL→ACT后果→LEARN的连续闭环；每条链都由实际读集和完整成本约束。

## 四、基本 stem 与分化数量

### 4.1 执行 stem 的最小内容

统一记录身份、谱系、profile、kernel/state ABI、参数版本、owner epoch/revision、前驱状态、输入可用时间、状态与消息上限、预算和允许更新范围。持久状态还需真实成功写入来源、条件/祖先信用模式、实际trace材料和未完成读/损失/后代依赖；HOLD保留来源，释放须通过既有owner恢复边界。内核提交输出和下一状态提案，由现有 owner 负责验证和采用。状态格式升级使用显式映射和新版本，保留旧 V1 编码的可解释性。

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
| PERC | Q24 小头、missing mask、版本合同；真实 SequenceReader 已进入 owner/Agentd；R1 读取当前发布物的完整 head | 接真实 encoder ABI，测共享载入／缓存；冻结表示、私有小头、受控解冻对照；以未见任务质量和完整 encoder 成本验收 |
| MEM | 共同CJ04 owner、原结果冷回读、真实Agentd消费、组合因果读集已执行；持久信用反例与依赖退休合同已推 | 同一owner连续macro-step及pending恢复；接真实WRITE来源、HOLD不衰减、迟到信用和依赖释放，再做同预算回放/遗忘/干扰对照 |
| PRED | GRU/BPTT、对角 SSM；HIA rot2 backward-Euler、参数 profile、受控 temporal cold consumer | 显式 dt、可用性时间、多 horizon 与校准；不规则时间、缺失输入、延迟标签；比较 GRU、SSM、冻结核和完整历史强基线 |
| CTRL | joint belief、state-risk与有限rollout；HIA h=0/1/2核1,531次真实调用通过；HOLD细化保留已完成基线并按剩余预算准入 | 公开 H12 消费已完成53次 native/40 VM资格；接续让实际MEM状态和动作后果进入控制模型；同belief/完整成本比较强基线，保留高折扣未决结果 |
| VERIFY | live/cold 完整转移共用判定；独立数值/owner checker、采用链38项、成本31项实际资格 | 将完整转移检查接入 admission；故障与合法边界同时验证；测误报成本，保持未来终评规则独立 |
| ACT | host invoke/readback、请求身份、pending、replay/reconcile | 以真实授权任务连接 action 与 outcome；重试／重启不重复执行；正常与打乱反馈归因对照 |
| LEARN | 完整/对角信用、Q24更新、有限编辑与缓存；版本迹220+6、quarter33+6、真实MEM三核21及exact-loss14分别通过；正式V4以0 ACCEPT、E未释放失败结束 | 修复BVLS字段接线与全成本执行路径，先取得完整同预算两代及未来E结果；参数、局部规则与组织结构的改进器再分别验证 |

`joint_continual_support.py` 最初构造七个 frozen dot 实例，只把 MEM/PRED 替换为实际学习模块。因此不能把七实例清单当作七种能力已经共同训练。

每个 HIA 核先冻结形状、定点格式、舍入、溢出、时间单位、state codec 和完整输入／输出变更合同，再与独立参考比较。原生数值一致、owner 集成和科学收益分别验收。本文中的接口划分是开发方案，不是新增已发布 opcode 的声明。

### 5.1 将七谱系开发落实为四种内核合同

共同 stem 应只承诺有界输入、私有状态、版本化转移和可核对输出；实际计算按四种家族实现。语义小头接 encoder 的真实输出 ABI，并记录共享权重/缓存是否真的共享。时序核接实际 dt、前驱状态和离散更新规则，eligibility 与正向状态分别计量。持久核保留 WRITE/HOLD/READ/RESET 的完整语义及实际读出来源。确定性服务承担转移判定、预算、效果提交和日志恢复。

对 PERC，真实Q24 SequenceReader输出现已进入Agentd的owner和提交后评分，完成跨crate功能资格；输入仍是明确的数值Reader材料，通用encoder接入和感知收益另验。对 MEM，共同CJ04 owner已同时承载Sparse与持久first/latest pair，新增完整结果材料可在冷进程经原commit路径消费。这一真实MEM状态现已接入Agentd消费者并改变实际动作选择；Sparse与MEM原提交材料已合成同一因果读集，当前正在验证同一owner跨连续macro-step。原生完成到材料同步之间的丢失窗口仍保留pending。对 PRED，应优先选已有离散语义清楚的对角/块状态核，再把完整 `(x,v,b)` HCSN 作为另一种profile，独立验证时间步、reset和反向资格。

对 CTRL，下一步要显式区分观测不确定性、动作导致的状态变化和未来查询价值。当前新尺度混合改善部分预测和 margin 收益，但 myopic risk 在同一 D 上更差，说明下一步重点是有限未来值与保首写语义，不能直接把更复杂的 belief 解释成更好的控制。对 VERIFY，应把现有完整纯转移检查作为 owner 准入的共享路径，并保留独立评分、原始失败和合法边界。对 ACT，先在真实授权任务中证明一个效果的提交/读回/重启不重复，再扩展并发。

对 LEARN，先实现可以与完整小模型梯度逐坐标核对的局部向量信用，再研究低秩/稀疏近似和直接编辑。训练对象包括参数、局部规则和组织结构，但每类更新都要绑定原轨迹及其成本。七谱系之间首先使用可恢复的有界串行 macro-step；真实异构状态已进入组合链，稳定收益仍待任务实验。异步并行、split/merge 和组织演化要用同预算实验判断额外开销是否值得。

### 5.2 真实分化与学习阶段

CJ05 已实现有版本的 parent 退役与 children 安装，完成 10→5+5 有界分化；旧 CJ03/CJ04 编码含义保持。该功能资格解决状态结构问题，采用价值仍由任务收益决定。不能在 selection 和最终 fence 之前提前退役 parent。

学习第一阶段固定共享表示和 Q/K，更新25个 VL/bias 参数，以便逐坐标核对局部更新、真实 Reader 和强基线；在另一个预先固定的协议中再开放表示、局部规则和组织结构。七种学习方法与七个功能谱系属于不同维度。职责数、逻辑实例数、计算体数量、可训练参数化数与进程数都要分别报告。

### 5.3 依次闭合两个跨谱系回路

近期第一条回路是实际参数改进→选择→owner采用→下一代普通Reader→独立未来评价；本轮V4已失败且未释放E，须保留其结果，在修复后的新协议中完成这一受控问题。第二条回路是连续MEM→可用时点正确的PRED→真实CTRL/ACT→延迟后果→原写入版本信用。两条回路分别解决学习采用与持续因果归因，不能互相替代。

按七谱系职责，VERIFY/ACT先固定执行与恢复边界，LEARN/MEM/PERC/CTRL在其上接真实数据和信用，PRED再扩展多时间尺度及校准。这里的职责顺序不同于第十一节P0–P5阶段；已有合格核继续复用。具体源码状态、每谱系最小HIA切片及验收见[七谱系优先开发说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1e6fa19ea7002a6efd3d0b03e0dd6f7078fada8a/research/cell_system_audit_20261223/seven_lineage_priority_v1/SEVEN_LINEAGE_PRIORITY_V1_ZH.md)。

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

### 6.18 两步可见未来值已落成真实HIA整数核

新的432/96/0字节三缓冲ABI明确支持两个隐藏tag、两个可见观测、h=0/1/2与dyadic转移概率。未来动作只在可见信息合并之后选择，不能让隐藏tag泄漏为决策信息。共同分母为 `10 L² v (QR)^h`；输入域、整数上界、舍入和零质量语义均先固定。该实现与原H0接口分开保留，没有把较宽Python参考的定义域当作原生支持范围。

HeptaRuntime的Colab CPU单次资格实际完成 **1,531次f0调用**：1,416合法（1,308正质量、108零质量）、112个Core零写拒绝及3个ABI长度拒绝。4,032个Fraction完整动作值对应12,096个成本比较；472项旧H0完整输出和240项等价Q/R表示检查均一致。独立复核读取全部1,531帧、保护区、输入/工作区和返回状态，没有再次运行数值参考或原生核。隐藏tag的反例仍为成本全1/4与全1/2、两者都选HOLD；它证明全局矩丢失值信息，并不是动作发生反转的例子。

Core、object、ELF分别固定为e4b9fb…、0d875e…、4f87c0…；ELF为83,672字节。直接Python emitter的最大已枚举调用栈为15,056字节，逻辑98个矩标量为784字节，两者都不等于整个进程RAM。原生调用区间累计33.909ms，资格总wall约6.337s；这些数据不构成相对其他算法的端到端加速实验。云任务已成功收回全部产物并释放runtime。

上述结果完成有限数值核资格；公开artifact/context/slot/lease消费者正在单独推进，尚未因这些数值检查获得生产准入。更深h、动作依赖的真实环境规律、跨cell状态与实际未来任务收益也须分别验证。[H12源码、原始归档及逐帧复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/772fbfa482ee1fc7dbeb4c7e2f3ea78095357a45/research/cell_system_audit_20261223/moment_horizon_dyadic_v1)。

### 6.19 HOLD细化已按剩余预算执行，保留原可用结果

第6.16节的B=256失败说明：先用完generic规划预算，再追加HOLD计算会令原本可返回的未决结果变成整次失败。新接口先取得一次完整generic结果g，冻结其身份、上下文和成本，然后仅按剩余量 `r=B−g−6−64−1` 准入可选HOLD细化。六单位用于绑定，64预留合并，额外一单位容纳实际超限触发；r不足时直接保留原结果。细化部分失败、超位宽或不能完成合并时，不把部分上界用于动作选择。成功合并只收紧上界，保持原下界和epsilon语义。

一次实际资格产生20行结果、18次generic调用（16完整、2拒绝）、16个不可复用的已完成基线、8次HOLD细化、6次合并和3次自然完成。原先四个B=256案例均保留原212单位工作后的未决结果，并跳过细化；B=512固定案例之一以351单位得到精确HOLD，另一例以354单位仍未决。B=128原generic失败原样保留。自然工作超限例实际计192=42+6+144，位宽失败例计146=42+6+98；不会将触发失败的最后一步成本归零。

云路由先返回所有Colab账号忙、Kaggle端点HTTP_ERROR，未因此分配新实例；之后通过HeptaRuntime在ROG本地仅执行一次。科学阶段wall约67.793ms、CPU约64.551ms；58个原始记录及全部独立保存的完整基线均已只读复核。成本单位是明确的逻辑操作计数，未涵盖全部Python分配、哈希和物理内存，因而这里只证明声明预算内的结果保留和有界细化，不能声称普遍物理成本支配。该轮无新native、训练、T/D/E或owner提交。[源码与结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/772fbfa482ee1fc7dbeb4c7e2f3ea78095357a45/research/cell_system_audit_20261223/hold_residual_budget_v1)。


## 七、计算神经科学如何转成下一轮可执行干预

下面的工程应用为本次推论，文献本身没有证明 Hepta 的收益。

| 原始研究 | 可借鉴机制 | Hepta 的实验要求 |
|---|---|---|
| [Continuous cell-type diversification，Nature 2025](https://doi.org/10.1038/s41586-025-09644-1) | 小鼠视觉皮层发育过程中持续出现更细的类型；不等同于连续分类空间 | 将谱系内时间常数、稀疏度、学习率和通信profile作为连续变量；七类是软件功能设计，数量由同预算消融选择，不能从生物分类直接推出 |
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

### 7.4 固定有限邻居编辑已补足声明的离散盲点

为解决“完整trace为零但相邻整数参数可以改善”的具体反例，新规则保留原η=1、1/4、1/16路径及其结果；仅在指定条件下增加固定两参数、按轴±1再±2 LSB的八位置候选。越界候选拒绝，不裁剪成另一个候选；所有合法候选都完整评价后，才按固定顺序选择第一个严格下降者。预算不能覆盖完整候选集时不选择任何部分结果。它是有限域直接编辑，不是一般权重空间搜索算法或大模型训练替代结论。

固定20个episode、40个策略结果中，完整trace有13/20、对角trace有12/20选中下降；原结果分别为5/10、4/10的十个旧机制案例仍可逐项追溯，另八个声明的盲点/方向案例均从损失1降至0。三个边界案例分别有4、4、6个合法候选且没有下降；半径3才改善的反例保留在候选域之外，不能事后扩大搜索半径后覆盖失败。上述分母是固定机制案例数量，不是自然任务成功率估计。

首次Colab执行在309次真实native之后因日志函数重复传入kind关键字失败，原科学结果、未完成阶段和runtime释放均保留。只修复两个日志关键字后，在云端仍不可用的情况下通过HeptaRuntime于ROG执行一次修订资格；实际为 **324次新native**，其中309个主实验帧和40个策略结果与首轮精确相同，新增15次是预先固定的预算边界检查。两轮累计633次，不能只报成功轮324。32个阶段、49项拒绝、415项完整回放检查均完成，未知原生调用数为0。

修订科学阶段wall约220.575ms、CPU约217.218ms；缓存、完整候选回放、记录和编译/运行生命周期仍须一起计入未来方法比较。这轮没有得到替代BP的训练时间优势，也没有发布生产参数。全部648个尝试/返回记录、324帧及两个超预算诊断已独立只读核对；没有为复核再次执行原生核。[有限编辑源码与完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/772fbfa482ee1fc7dbeb4c7e2f3ea78095357a45/research/cell_system_audit_20261223/learning_credit/lattice_edit_v1)。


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

### 8.2 持久记忆不能沿用年龄衰减退休

取合法离散参数θ∈{0,1}，WRITE令m₀=θ，其后HOLD，READ返回m。任意年龄t都有|yₜ(1)−yₜ(0)|=1。因此旧版本停止参与新计算，不意味着其持久写入的影响趋于零。该反例对整数状态同样成立。

若动态子图满足‖F(z,m)−F(z′,m′)‖≤q‖z−z′‖+bδ，δ=‖m−m′‖，0≤q<1，则n步后界为qⁿ‖z₀−z₀′‖+b(1−qⁿ)δ/(1−q)。持久项一般不消失；覆盖后的旧读取窗口和in-flight仍须纳入δ。所选信用模式下写入输入x若依赖同一参数，直接写入信用也须包含DθW+DₓW·Dθx。

实现应按实际依赖退休：成功WRITE的版本、READ进入的子状态/消息、未完成损失和祖先模式下的后代参数都须可追踪；局部引用计数为零只有在所有依赖路径受同一合同约束时才有意义。八槽满时可暂停新可塑版本、计费保存/重建旧材料，或执行预先声明的RESET/有界近似；来源ID不等于数值eligibility。

固定锚点目标的外生可求和权重可另给截断界CΣ|aₜ|，前提是完整损失信用有界且允许逐项求导。若权重依赖参数，还需Σ|ℓₜ|‖Daₜ‖；每次重新锚定的折扣不能按记忆年龄使用。本节是解析推导与接口设计，0新增模型/native调用，未修改当前HAR协议。[完整推导、反例和独立审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1e6fa19ea7002a6efd3d0b03e0dd6f7078fada8a/research/cell_system_audit_20261223/persistent_memory_credit_v1)。

### 8.3 持久 MEM 与真实参数信用的最小实现

已冻结并独立复核的首片profile为mem.direct-bias-quarter.q24.v1。真实Agentd参数reader持有原owner/clock/完整head，从原decoder取bias θ；仅接受Q=2^24、|θ|≤Q、θ∈4Z。新HIA forward计算m=θ/4。写时以旧trace核的零genesis→真实BIRTH→一次ADVANCE(b=Q/4)形成E=Q/4，MEM HOLD不再推进或衰减这份灵敏度。

在真正已提交READ的历史use之后，独立outcome提供固定y∈[-Q/4,Q/4]，取L=((m−y)/Q)^2、g=2(m−y)。实际trace READ给C_i=RNE(g/4)，其连续条件信用编码误差≤1/2 LSB。这个精确子域不等于一般recurrent梯度或policy reward梯度。

同一完整parent的实际已消费信用先checked-add为C，再按固定η执行两个分开的nearest-ties-even阶段：
d=RNE(ηC/Q)，θ′=4RNE(clip(θ−d,−Q,Q)/4)。
θ=0、η=3Q/4、C=3时两次舍入给0，合并舍入会给−4，因此不能“优化”为一个舍入。8 origin×8未结use只限制同时在途，不限制终生累计C；消费集合、日志字节和checked i128都在提交前受限。

恢复使用独立伴随日志与完整原生RETURN、原HPTAMR01、原head字节。两个日志是可恢复协议，不能称一次原子提交。历史duplicate返回旧完成材料，不覆盖当前first/latest或清除新pending；原READ时点/期限与新的迟到结算窗口分别保存。缺失原生返回继续pending/UNKNOWN，不重发掩盖缺口。

上述合同已从规格推进到两个分别验证的切片。[新HIA构建与实际机器栈](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3b09f89/research/cell_system_audit_20261223/mem_conditional_credit_v1/hia/build_actual_v1)固定23科学源；库17,256 B、object8,016 B，入口→Core的最大生成库增量栈4,496 B。首次应用V1在启动科学child前因继承PYTHONPATH被环境门拒绝，原provider失败与0应用边界保留。V2另行预注册，在保留父环境原件的同PID隔离exec后，仅向固定child省略该键；原数值源、ELF、33+6名册及资源门未变。[V1失败](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d4eaa069/research/cell_system_audit_20261223/mem_conditional_credit_v1/hia/application_failed_v1)、[V2预注册](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/196b54df/research/cell_system_audit_20261223/mem_conditional_credit_v1/hia/application_preregister_v2)。

唯一V2实际资格完成33次native：10正常、23原生拒绝，另6次host拒绝，完整BEGIN/RETURN配对、未知0。输入/输出/workspace前后六缓冲、原数值checker及398成员完整归档均保留；13产物收齐，Colab释放已确认。该资格没有调用旧trace、旧MEM或Reader；不能从新forward的通过推出三核组合闭环。[实际结果与完整原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a61c81d6bc2ce2eb91b03377bb5c74a743ec0776/research/cell_system_audit_20261223/mem_conditional_credit_v1/hia/application_actual_v2)。

Rust Stage A的原E0631发生于Nextest启动前，测试执行0；仅修复迭代器闭包后，受影响Neuron/Worker不带--lib的完整门583/583、0skip/0retry通过：Worker197（184 library+13其他），Neuron386（367 library+19其他）。旧Windows545是带--lib的完整library suite；583=545+新6项library+额外32项integration/bin，不能混作同一门或相加累计。scoped fix/fmt及两处范围外baseline精确恢复完成；12最终源已推[39d15a87](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/39d15a87b7b075578e1f837be9cbe26edb4d3055)，tree为52a4c1e1ffc10b2ad22efabcde5d3fc1589cb5d6。最终格式及一处等价整除表达式经静审，格式化后没有重编重测。[715成员成功全原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5a89d7c10eedceda95b28b781d2366b245890a8c/research/cell_system_audit_20261223/mem_conditional_credit_v1/rust_stage_a_actual_v2)已完整发布：归档13,925,358 B、27片，SHA256 297361fc77ccdf855a42feac14434470519b5501c4154be294429ad07c1da4f1；[首次编译失败和修订原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/57b55ce4/research/cell_system_audit_20261223/mem_conditional_credit_v1/rust_stage_a_failed_v1)独立保留。

Stage B的5个真实owner参数读取器用例已在单独target中5/5通过，UUID为66ba98ea-8586-486d-bb53-7519a5d9941b，0skip/0retry；完整原日志、JUnit、两份18,487条源码frontier和30个guard已核对并封存。它没有重跑整套Agentd或增加HIA资格次数；scoped fix、两处范围外baseline恢复、fmt及最终观察均完成，最终两文件仅格式变化，已推[c96eb633](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c96eb633e3617ac83d67c810899d8592cff073d9)，未在fmt后重测。伴随owner完整Neuron首次在测试辅助代码的未声明tempfile引用处E0433编译失败；Nextest尚未启动，17项没有执行。后续std测试辅助修复保持Cargo/锁/数值实现不变，完整Neuron V5实际403/403通过，17项包含在403内；随后非Unix测试辅助修正、fix和fmt完成，最终26源已推daf747f8，已测与最终字节分别保留。真实native纵向21次已完成并逐原件核准：两完整parent的WRITE A/WRITE B、first/latest真实READ、两次迟到结算；实际quarter2+trace6+MEM13=21，unknown0。两次同进程drop/reopen及六次精确duplicate新增调用为0。原checker V1失败保留，修订checker V2仅检查原618文件并通过；完整Worker197通过、1个默认ignored，最终13源/锁变更已推541a00a2。独立进程恢复、默认CURRENT采用和未来任务收益仍分别验证。端口/owner必须先持久记录BEGIN和完整原RETURN再验证；缺返回保UNKNOWN，原READ时限不因结算续期。数值候选不自动更新CURRENT，也不把迟到信用施加给已经推进的父参数。[原实施规格与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f626c2611d418cd0a5d3cdb2f6986571d4fa73b6/research/cell_system_audit_20261223/mem_conditional_credit_v1/specification)。

### 8.4 快态有界、持久祖先与累计候选的独立条件

对统一合法域内的快态，若自身增量界为q<1、原点增长为‖fθ(0,m)‖≤c+L₀‖m‖、‖m‖≤M，则
\[
\|x_t\|\le q^t\|x_0\|+(c+L_0M)\frac{1-q^t}{1-q}.
\]
这给快态幅值界。两轨迹的记忆增量需另证常数ℓₘ，并保持同一实际参数/模式序列；原点增长常数L₀不能直接替代ℓₘ，相同参数更新规则也不能替代相同参数序列。HOLD的联合Jacobian含恒等记忆块，其谱半径为1；有界不等于全状态收缩。反例m=φ/4、x₀=0、xₜ₊₁=3xₜ/4+m/4给Dφxₜ=(1−(3/4)ᵗ)/4→1/4，祖先信用不随年龄归零。

若记忆也反馈更新，非负增益矩阵K=[[a,b],[ℓₘ,q]]仅在a<1且bℓₘ<(1−a)(1−q)时满足ρ(K)<1；这是所给上界矩阵的判定、实际闭环的充分条件。mₜ₊₁=clip(2xₜ)、xₜ₊₁=3xₜ/4+mₜ/4可保持[-1,1]²有界，却在原点有特征值(3+√41)/8>1。实际参数反馈、异步读集和Q24舍入还须加入各自条件；本推导没有证明现有全部cell满足q。[完整解析、源码映射与反例](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c2d471d8/research/cell_system_audit_20261223/persistent_fast_state_analysis_v1)，0新增数值/model/native。

累计信用还有独立的步长问题。令Q=2²⁴；为区别前节Q24整数θ，令u=θ/Q∈[-1,1]∩(4/Q)ℤ，固定同一完整parent的N≥1个unique use及与参数无关、|yᵢ|≤1/4的目标。条件总和代理为F_N(u)=Σ(u/4−yᵢ)²，曲率N/8。连续投影域是[-1,1]，V1的η属于[0,1]内的Q24格点；以下连续步公式取η>0，η=0保持原参数。精确连续投影步的0<η≤16/N保证不增；总和信用不能在观察结果后悄悄改成均值。每项信用误差≤1/(2Q)，两次舍入后相对精确连续投影z有
\[
|u'-z|\le\varepsilon_N=\frac{\eta N+5}{2Q},\qquad
F_N(u')-F_N(u)\le-\left(\frac1\eta-\frac N{16}\right)(z-u)^2+\frac N4\varepsilon_N.
\]
连续下降条件因此不保证每个定点候选严格改善。N=64、u=0、yᵢ=1/64、η=1即使完全无舍入也把损失1/64增至49/64；同例η=1/8达到0、η=1/4损失相等。另一个N=8、η=1的合法格点例由11/Q²增至13/Q²。四例已用BigInt精确核对，0Reader/HIA/Rust/正式数据，不能登记为模型学习结果。

后续可从已确认、合格且去重的原use/outcome重放N和S_q=Σyᵢ,q，以checked整数核精确代理差值：
\[
Q^2\Delta F=(m'_q-m_q)\,[N(m'_q+m_q)-2S_q].
\]
这是可新增的候选诊断/采用条件，当前V1未因此改算法或获得采用权限。训练代理下降仍须与独立任务评价分开；参数相关目标、权重或状态需要完整链式项。每个origin的8个未结use不限制该origin终生累计N。[聚合推导、四例原件和原程序](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/aa9dfb61ad97138ca96f9ebdba32c5ba0d1ed4a6/research/cell_system_audit_20261223/mem_conditional_credit_v1/aggregation_analysis_v1)。

## 九、如何可识别地验证 RSI

已有自改代码与archive搜索范式，例如[Darwin Gödel Machine，ICLR 2026](https://openreview.net/pdf?id=pUpzQZTvGY)；[Huxley–Gödel Machine，ICLR 2026](https://openreview.net/pdf?id=T0EiEuhOOL)进一步区分当前任务表现与产生更好后代的能力，以后代clade表现指导搜索。其特定编码基准结果不替代Hepta的独立比较；Hepta应检验单位总成本下的改进能力、持续适应和可靠执行。

定义 target M、改进器 I。固定 I 训练出更好的 M 属于普通学习；要识别递归改进，还需记录 I_g 真实产生 I_(g+1) 的过程，并比较后者产生后代的能力。此次外部审计者写出的补丁不能登记成 Hepta 自主 RSI。

对每个未来任务批次 b，给所有改进器克隆相同 M_b、相同合法数据和预算 B，定义

\[
G(I,M_b,B)=Q(M'_{I,b})-Q(M_b),\qquad
D_{g,b}=G(I_g,M_b,B)-G(I_0,M_b,B).
\]

保留四种改进器：冻结 I_0；同累计开发数据／meta 算力下固定初始架构和更新规则的标准再训练；强 archive／预算搜索；递归产生的 I_g。先完成两个明确开发代次 I_0→I_1→I_2，是最小工程链，并非普适 RSI 充分证明。

训练 T、校准 C、选择 S、未来评价 E 分开；任何回馈给候选的分数都成为选择信息。已封存B1、B2初始化、V3取消和V4失败均没有learner E评价；V4原终态E释放为0。curator已物理准备HAR的E数据，两者分别记录。按完整 seed／episode／meta-run 划分；一条改进器谱系上的很多 target 为簇内样本。先用新 pilot 估计配对方差和成本，再在打开 E 前固定样本量、最小效应、多重比较和停止规则。

成本分别报告部署期改进与全生命周期开发。包括共享 encoder、反馈拟合、候选提案、失败、选择、独立检查、迁移、回滚及实际训练。云端 SKU 不同的秒数不能直接等同算力；对准备成本的摊销必须有明确复用次数。

## 十、本次实际关闭的缺口与发布

完整的分阶段精确源码、运行原件和原失败见 [EXECUTION_EVIDENCE_ZH.md](EXECUTION_EVIDENCE_ZH.md)。该文件保留原审计第十节全文，便于单独核对实现、数值资格、正式实验和产品CI的范围。

| 实现层次 | 本轮实际进展 | 仍独立验收的结果 |
|---|---|---|
| owner与实际消费 | 完整live/cold判定、提交后评分、当前参数读取、Sparse/MEM组合读集、真实HIA MEM改变动作选择 | 连续CJ04 full、默认生产采用 |
| 分化安装 | 有界parent退役及children安装、10→5+5状态分化 | 真实采用后的同预算任务收益 |
| HIA数值内核 | 未来值/局部信用/有限编辑等各自资格；direct-quarter独立33 native+6 host；真实三核21已通过；新exact-loss实际14通过且源完整 | 真实保留前缀的exact-loss消费者、实际采用、一般异步向量系统分别验收 |
| 真实Reader及学习基础 | A1、A2 V9、B2容量资格，基线/成本/采用链，当前完整参数和owner消费 | 56正式单元、112代际闭合、独立未来E |
| B2消费修复 | V4实际失败，88/112代闭合、0 ACCEPT、E0；BVLS单键静态修正；S1聚合回放8052行/94边界/12异常组通过 | live成本接线、另行冻结的完整正式研究及独立未来E |
| MEM参数与平台 | 原Stage A583、Stage B5、owner403及后续Worker197各自原门保留；三核21与最终541a源完成；tokenizer修复1991和诊断9c96已推 | 原0344 CI最终25成功/12取消/3跳过/1门失败；当前新增core与前缀消费者仍按自己的源码门验收 |

正式失败和取消继续保留：B1在128MiB原留存上限失败，B2首次因旧V9 source pin在初始化失败，V3取消，V4失败。前者1,921原生/4,517 Reader和后者尚无科学unit分别计数；旧成本、UNKNOWN及learner E状态保持原义。完整控制过程也保留CJ04五次取消和CI原错误，不把子集通过、平台成功或外部补丁登记成自主RSI。

## 十一、接续工作的实际验收顺序

| 优先顺序 | 当前状态 | 下一可核对出口 |
|---|---|---|
| P0 完整转移与恢复 | live/cold判定、CJ03/CJ04语义、原结果冷回读和因果读集已有功能资格 | 保持原请求身份与未知状态处理；完整原件长期可用和冷恢复仍独立核对 |
| P1 实际产品消费 | owner→已提交输出→评分→后选择评估、SequenceReader与HIA MEM已接线；MEM产品541a、tokenizer修复1991/诊断9c96已推 | 默认provider、真实生产模型/scorer/Memory消费、精确最新head及完整跨平台CI |
| P2 连续因果链 | 原403/197、双parent三核21、exact-loss14保持；新core600、caller197及真实N=1前缀调用各自完成 | 历史前缀消费已实际返回；连续跨谱系、下一代采用与独立进程恢复继续分别验收；最终复核见10.54 |
| P3 两代学习 | V4失败，88/112闭合、0 ACCEPT、E0；BVLS单键修正静态完成；S1 V1首文件缺失失败保留，V2原聚合差分资格已通过 | 真实live成本接线后，另冻结修复后的完整56单元/112代及独立E；原失败不改写 |
| P4 动态结构 | CJ05有界parent→children安装、六组有限分配例通过 | 通用体/固定七谱系/连续profile/受限结构演化四臂同信息同预算比较 |
| P5 改进器递归增强 | 指标、对照与谱系要求明确，未完成自主多代改进器实验 | 同一target/预算的冻结I0、标准再训练、archive搜索和递归Ig配对比较 |

近期重构集中在异构state codec、版本化journal、真实参数读取、因果信用与全生命周期成本。保留AppServer、owner、readback、NDU和已验证HIA核；让状态和参数更新进入实际任务消费者。当前证据没有要求另造平行agent框架。

P3固定QK/25参数任务是受控第一步；它即使完成，也只回答指定资产、指定参数子空间下本地更新、标准梯度与强线性代数基线的比较。表示、非线性时序记忆、局部规则和组织结构各须有自己的强任务。

原生数值一致、恢复/产品功能、独立任务效果、改进器递归效果是四种不同证据。所有阶段保留首次失败与实际成本，不以通过子集替代完整运行，也不以测试数量、opcode数量、分支数量或工作时长推断智能收益。

## 十二、源码与证据入口

- [第十一版前已发布源码与证据d9851275](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d9851275f7a2d00ef9909311ad85771b421107ab/research/cell_system_audit_20261223)，[产品候选0344d651](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0344d651807de6ec41f0d91bec474e8bea93b807)
- [基础修复分支PR8792](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8792)，[MEM参数叠放draft PR8795](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8795)，[研究分支PR8781](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8781)
- [V17采用的完整研究基线5a89d7c1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5a89d7c10eedceda95b28b781d2366b245890a8c/research/cell_system_audit_20261223)，[MEM参数12源39d15a87](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/39d15a87b7b075578e1f837be9cbe26edb4d3055)；成功Stage A全原件已发布；Stage B两测试文件见[c96eb633](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c96eb633e3617ac83d67c810899d8592cff073d9)。

- [主线开发方向](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/docs/DEVELOPMENT.md)
- [Cell 类型与 Sparse 耦合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-neuron/src/cell_types.rs)
- [Cell 生命周期](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-neuron/src/cell_population.rs)
- [Native sequence bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)
- [学习协调](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e55140041978c97454b0ba0d66f7b6b833e97850/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs)
- [七谱系数值研究源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells)
- [最新 20261221 研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c7828c267f05a406269b9a65d7851ec73241ce02/research/cell_system_audit_20261221)
- [最新 20261222 研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c7828c267f05a406269b9a65d7851ec73241ce02/research/cell_system_audit_20261222)

完整交付同时保留：精确树与分支清单、canary 旧失败／新通过日志、持久帧补丁与新构建／owner 原始记录、云执行字节与 router 回执、异步和切换证明及精确有理资格、同信息负面结果、尺度混合全轨迹、独立复核与实际生产调用链勘察。早期部分研究回执使用投影；本轮同训练信息和尺度混合实验在该私有仓库保留原始路由元数据及实际释放记录。报告不包含凭据，原始文件身份以归档清单为准。


第十七版09:40:06 UTC当时原状态与CI全33项保留于[v17固定快照](v17_snapshot_20261224_094006/)；本版更新见[v18固定快照](v18_snapshot_20261224_104557/)。Stage B原测试、最终差分和恢复回执见[Stage B原件](mem_conditional_credit_v1/rust_stage_b_actual_v1/)。各计数只对应各自原始作业。


第十九版平台原件和取消日志见 [V19 固定快照](platform_snapshot_v19/)。HIA 最小修复的实际执行进展见执行记录 10.42，组合依赖准入见 10.43；原 V18 和更早段落保留当时状态。
