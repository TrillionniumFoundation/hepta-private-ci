# 从轨迹模仿到可验证的 Cell 学习与 Neural Circuit


## 最新交付：在线 Circuit 漂移预算与区间数值验证

[在线 Cell 学习、Circuit 漂移预算与区间数值验证](ONLINE_CIRCUIT_AND_INTERVAL_VALIDATION_20261221_ZH.md)汇总最新实际结果、完整推导、成本口径与生产接线边界。

- [区间 SSE 原始报告](interval_sse_validation_20261221/package/RESULTS_20261221_ZH.md)：16/16 面包络成立，原预定 3/3/2/3 四面保持严格改善，原 checker 320 项通过；一次实际编译和一次 Q，未新增目标、求解、选面或模型前向。
- [区间实际结果独立复核](interval_result_independent_review_20261221/package/INDEPENDENT_INTERVAL_RESULT_REVIEW_20261221_ZH.md)：203 个包成员及 764 条保存记录关系一致；764 与原科学 320 分开计数，原临时路径缺失观察保留。
- [在线异步 Circuit 跟踪合同](online_circuit_tracking_20261221/package/ONLINE_ASYNC_CIRCUIT_TRACKING_CONTRACT_20261221_ZH.md)：含调度 B、消息 D、版本 V、持续编辑漂移及有限精度，提供完整 warm-up 和误差预算证明。
- [连续读出编辑漂移附录](continuous_readout_drift_20261221/package/CONTINUOUS_READOUT_EDIT_DRIFT_APPENDIX_20261221_ZH.md)：给出一般 ΔW、低秩、单列及带权 RLS 的条件上界；全域 feature 界、共同收缩和 reset regime 仍须单独验证。
- [生产闭环调用链审计](production_loop_audit_20261221/package/PRODUCTION_LOOP_INTEGRATION_AUDIT_20261221_ZH.md)：77 份固定原文件及真实构造链明确外部 capture owner、全 g3 Circuit、独立 evaluator/adoption 和结算接线边界；95 文件完整留存，0 新功能测试。
- [当前实际 HIA manifest](HIA_LIVE_MANIFEST_20261221.json)固定本次会话实际返回的 catalog/backend 身份，保持语言目录、后端与模型执行资格的区分。
- [Chain 共享历史 f1c354e](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/f1c354e86cd016b27ef607189ad21142ce8a0ef1)已发布 170 路径，真实 native 90/90、0 跳过。该功能显式启用，未执行生产迁移；普通 get/apply 的 CPU 扩展性仍未关闭。

相同特征的固定批更新观察到约 6.7–6.8 倍阶段 CPU 比；通用 Woodbury 较慢的结果与 BP 24 步 CE 更低的对照同时保留。当前结果没有把低层代数优化扩写成整体训练速度、真实来源新泛化或普遍 BP 替代。


更新：2026-12-21，America/New_York。

**已有真实来源数值学习、模型恢复和选择性 Circuit 的工程基础；真实多代在线学习、共同表示、长期自动组织和新 foundation model 仍未完成。** 现有结果支持继续建设分布式专业学习系统，不能推出用户或 Cell 数越多就必然更强，也没有证明普遍的 BP 替代或训练时间优势。

[完整中文综合审计](SYSTEM_AUDIT_AND_RESEARCH_20261221_ZH.md)汇总两仓架构、实际完成度、关键推导、正负实验、最新权重编辑、HIA、成本与剩余验收。本页作为当前入口；原始报告、日志、失败和数据继续保留。

**新增实证见[合法编辑、共享 Schur 与在线合并进展](EXACT_EDIT_AND_ONLINE_LEARNING_UPDATE_20261221_ZH.md)：四个 Cell 的合法 P15 SSE 均突破旧设计下界；226 维实际前向平均 CE 下降，分类保持 21/32；共享 Schur 完整复现原解，并将大分解从 16 次减为 4 次。在线和跨 worker 合并推导已经独审。其后的[同维度 BP 与完整在线执行](MATCHED_BP_AND_ONLINE_EXECUTION_20261221_ZH.md)已完成：固定 24 步 BP 的 CE 为 0.927554，在线实现通过 31 组完整状态与 58,987 项精确标量比较；完整包保留原失败与真实成本。**

**最新执行见[快速算子更新、真实模型验证与异步 Circuit](NUMERICAL_SPEED_AND_ASYNC_CIRCUIT_20261221_ZH.md)：QR 系数产生 CPU 0.021478 秒，原精确资格 1,082 项全过；实际新模型 CE 0.9382032984669353、21/32，与原直接编辑在预定容差内一致。同特征8行更新通过11,747检查，计算量33,164→4,087，原四问题单次CPU改善6.700–6.811倍。异步延迟误差合同已独审；固定main移植候选及其0/124取消原件完整交付。**

## 1. 当前状态

| 对象 | 已有证据 | 尚待完成的对应目标 |
| --- | --- | --- |
| 真实来源与多代 readout | Memory Replay、原始 Decision、Ledger、native learner；固定 g1、实际 g2/g3、fitted g4 candidate；C7.3 单次正常门 102 PASS | 任意外部 agent 的完整轨迹接入、g4 全链发布/采用的完整新门槛 |
| 联合恢复与 Circuit | 原恢复/路由资格及 Mac 组合 213 个不同 Rust 用例、4 个真实 population CLI 用例；当前实现见下方版本索引 | 全 workspace、完整用户入口、真实多设备长期组织 |
| C75、Chain bridge 与固定 main 移植 | 旧C75为65 PASS、1 TERM、58未跑；新main候选138路径完整封存，唯一正常门在依赖编译期取消、0/124 | 候选完整编译/owner/wire/Bazel资格；已明确退役的target不重建或迁移 |
| 合法 P15 与 226 维模型 | 4 Cell 的 U<L；新浮点QR 1,082项精确资格及真实96前向/3,982读回全过，CE0.938203；固定24步BP CE0.927554；均21/32正确 | 分类提升、新未曝光泛化、计入目标/验证/采用的同质量完整成本优势 |
| 共享与在线 Schur | 共享大分解16→4；原在线31组状态全过；新同特征8行路径112阶段/11,747检查通过，保持原16面系数，单批4,087次计算 | 生产接线、真实多用户及一般批次成本；原Woodbury较慢的负结果仍保留 |
| HIA | Q24、Q48 有限原生互操作和研究程序；具体 ABI/验证范围有原件 | 完整浮点学习链、特定新算子的原生资格、总路径速度优势 |
| Chain | 曝光历史 V2 与历史 completion 69/69 保留；当前 f1c354e 的 opt-in 共享历史真实 90/90、0 跳过 | 有限额度和 payload 增长；普通 get/apply 的 CPU 扩展性；未生产迁移，独立效用与实际 PoUW 结算仍待验证 |
| 用户/Cell 增长与 foundation model | 有容量、结构、闭环模仿、权重编程和合并条件的正负证据 | 多用户规模收益、共同表示、教师关闭后迁移与长期自动组织 |

已发布代码包含真正的 learned-abstain：模型停止动作直接进入 ExitAbstain，不要求 dummy child；旧路由构造器语义保留。native首轮测试宏导入冲突已按实际原因修复，原失败日志保留。新组合恢复验证 A 持久化的原签名 bootstrap，B 不 fit/publish/re-sign；bootstrap 与 Fleet lease 是可信测试 fixture。

26个Rust文件已发布到[23634f7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/23634f7208ff82998f251745453003a65c684d3d)；[最终26-path资格包](restore_circuit_evidence_20261221/README.md)与[综合报告第4节](SYSTEM_AUDIT_AND_RESEARCH_20261221_ZH.md)给出source身份及发布状态。历史main/research组合已实际apply69路径、42新文件，26文件身份未变；该组合在Mac完成213个去重Rust用例及4个真实population CLI用例。后续C75+bridge的完整正常门仍为65 PASS、1 TERM和58项未执行；当前main的依赖整合另行推进，详见该报告第2节及本页后续记录。

## 2. 现在可以作出的研究结论

- **数据覆盖有价值，数量本身不是收益。** 固定432行只把Cell从1增至16，MSE不变；合成协议中增加不同训练数据才改善误差。未知表示、相关数据和语义不兼容仍是限制。
- **完整闭环优于单看模仿分数。** 冻结20-seed实验中，三种策略的教师路径错误率同为9.375%，学生访问状态纠错才把总体成功率从25%提高到100%。80次实际parent比较中20接受、60拒绝；评价成本完整计入。
- **局部最优不等于策略改善。** 以实际parent价值和新策略占用计算的优势恒等式已推导并精确核查；全state最优C-gap不增仍可使根价值0.9→0.01，逐状态非负条件也可能拒绝有益协同。head196七臂质量拒绝是已完成的负结果。
- **无BP适用于明确子问题。** 固定表示ridge有可合并的精确moments；固定anchor续训需要保留历史统计/来源。moving-prior是不同目标。权重编程可条件化安装新计算，ERT/ALTER等阶段仍含BP；强L-BFGS曾比本项目Python ridge更快。
- **HIA和Chain各解决具体工程关系。** HIA验证指定算子、ABI和执行；Chain保留跨trial/study曝光。二者都不能单独提供新能力、独立效用或通用训练优势。

[新的saved occupancy/masked-gap诊断](ownc196_occupancy_gap_20261221/README.md)已在提交afa4e9d完整发布，见[发布与原始记录](ownc196_occupancy_gap_20261221/PUBLISHED.md)，保留E6锚与对称分解：同一总退化的“占用项”可以改变符号，属于代数归因而非因果干预。完整包身份、305世界/7臂的精确等式计数和时间口径见综合报告第13节。

## 3. 后续必须以真实实现或新证据关闭的工作

继续完成 g4 发布/采用/恢复的完整正常门槛，以及数值在线核的生产接线、真实多用户闭环和完整质量—成本验证。在线更新和同维度 BP 已完成的限定资格见本页新增执行记录。固定原始 anchor、继承来源闭包、祖先撤回与当前运行 parent 已有分阶段实现，最新范围按上述表格和各冻结版本判断。published、ACK、manifest、caller 声称 installed 不能互相替代；来源容量与长期历史增长也仍须显式处理。

算法侧需要完整策略目标、可观察表示与新的未曝光确认；不能继续把原305世界、Pocket480或已用于调参的任务叫fresh。自动Cell组织须比较强固定调度、真实多设备通信、尾部风险与完整成本；foundation结论还需共同表示、关闭教师后的执行和未见任务迁移。

## 4. 证据索引

以下保留原入口的全部不同目标链接。标为历史的材料继续解释当时快照；其“待实现/待通过”不覆盖后续实际结果。

### 覆盖、基线与原生 owner

- [本轮 refs/完整路径库存](AUDIT_INVENTORY_20261221.json)；[V1研究与历史对照](../trace_useful_learning_v1/README.md)；[V1代码审计](../trace_useful_learning_v1/REPOSITORY_AUDIT.md)。
- [原生发布、冷加载和撤回](native_validation_evidence/native_owner/README.md)。历史434项cloud及另一次desktop parity保留各自范围，原cloud timeout没有改写；不累加成当前全仓通过。

### Source-row、恢复、Circuit与多代

- [当前首跳实现与边界](SOURCE_ROW_IMPLEMENTATION_20261221.md)；[原生源码与版本资格包](source_row_evidence/README.md)。
- [历史source-row缺口审查](SOURCE_ROW_INTEGRATION_AUDIT_20261221.md)；[固定旧基线Circuit运行时审计](CIRCUIT_RUNTIME_AUDIT_20261221.md)；[早期Circuit候选与中断原件](circuit_pending_evidence_20261221/README.md)。
- [多代源码审计与最小实现规格](multigeneration_audit_20261221/README.md)；[fixed-anchor递推、moving-prior及Q24反例](online_ridge_recurrence_20261221/README.md)。
- 新29/29、11/11联合资格与恢复边界集中在[综合报告第4节](SYSTEM_AUDIT_AND_RESEARCH_20261221_ZH.md)，不回写旧候选的未完成状态。

### 冻结闭环与独立数值核验

- [冻结协议](closed_loop/PROTOCOL.md)；[保存汇总](closed_loop/evidence/summary.json)；[逐项验证](closed_loop/evidence/verification.json)；[独立策略分析原件](closed_loop/evidence/policy_class_analysis.json)。
- [Rust原生桥](closed_loop/NATIVE_BRIDGE.md)；[原生调用机器结果](closed_loop/native_evidence/summary.json)；[有限策略类最优性](closed_loop/POLICY_CLASS_ANALYSIS.md)。
- 20 seeds改变同一公开有限模拟器的训练采样，不是20个真实用户；100%只指该697-task总体。teacher查询、完整评价、probe与失败候选均计入原记录。

### 结构、保持、目标与成本

- [保护编辑与Cell生长判据](CIRCUIT_EDITABILITY.md)；[上下文状态与版本理论](THEORY.md)；[历史正负研究及验证成本](RESEARCH_UPDATE_20261221_ZH.md)。
- [实际父策略优势、12合法策略与独立审阅](policy_alignment_20261221/PUBLISHED.md)；[保存C-regret精确审计](ownc196_saved_regret_20261221/PUBLISHED.md)。
- 最新occupancy/masked-gap是保存资产诊断，未重跑Actor/训练/DP，不重证independent/CVaR/NDU；身份和归因边界见综合报告第13节。

### HIA算术、后端与历史环境

- [Q24功能互操作记录](HIA_Q24_NATIVE_INTEROP_20261221.json)；[实际HIA核源码](closed_loop/hia_q24_functional/q24_ridge_lhs.hia)。
- [Q48双字累积与182次边界调用](hia_q48_wide_accumulator_20261221/README.md)；[三条65,536行完整原生流](hia_q48_full_streams_20261221/README.md)。
- [旧环境exit127观测](native_validation_evidence/hia_availability/live_observation_20261221.json)仅为历史；同库双臂unchanged和有限原生轨迹未给出速度收益或全输入证明。

### 最新权重编程与main研究

- [四项WSP原始论文、机制与成本条件](WSP_RECENT_EVIDENCE_20261221.md)。WeightCode、ICL内化、ERT和ALTER均保留版本与条件；本轮没有复现其LLM/VLA实验。
- [最新main研究增量审计](latest_main_research_20261221/README.md)：固定95db28a，枚举新增1233路径、全文52份README，保留SCAN局部成功、head196/Pocket失败和HIA有限功能的边界。

### 主线分叉、组合与Chain

- [main功能增量与真实共同祖先](HEPTA_MAIN_DELTA_STATIC_AUDIT_20261221.md)；[固定对象和原证据](main_delta_evidence/README.md)；[未应用三方预览](main_merge_preview_20261221/README.md)。原组合资格见综合报告第2节的固定记录；当前 main 候选以本页保留的取消状态与 0/124 为准。
- [Chain曝光历史V2修复、42项测试和迁移边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f/qualification/trajectory-useful-learning/EXPOSURE_HISTORY_V2.md)，已发布固定提交7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f。

## 5. 来源与复现口径

本次整理基于已发布研究线固定提交334c6e139afe479f70246f4e69f20f66bf2a732f及明确列出的后续资格/诊断；早期仓库基线在库存与各证据包中。枚举整个树不等于逐行覆盖全部分支，研究文件存在不等于模型已安装。

闭环重放的协议、环境恢复、原生构建和命令分别保留在上述协议/桥/证据包。新运行必须使用新output并保留原始失败，不覆盖冻结结果。链曝光修复、研究发布、候选资格和生产采用分别按各自不可变身份报告；未声称连续执行满20小时、全部blocker关闭或新foundation已实现。

[主分支功能与研究修复的实际组合](main_combination_20261221/README.md)：69个源码路径已安装，保留原26个修复；Mac同一源码213个去重Rust用例和4个真实population CLI用例通过，完整日志、原失败与root逐项核验已封存。Linux成功路径另行验收。
[已发布父模型与唯一 Decision 行（§9A）](published_parent_9a_20261221/README.md)：9个实际源码/测试文件已安装；37项Agentd、129项Ledger回归通过，8个新增真实owner用例、全10,461项codex源码身份与精确格式转换已独立核验。
[最新主分支6fb41fd研究增量与HCSN源码恢复](latest_main_6fb41fd_20261221/README.md)：完整根树/递归增量、真实MLP BP与新64环境、HCSN共享逆解与反向成本、WeightCode/WeightLoop等原始结果已核验；131文件完整封包保留原始正负结果并修复冻结源码复现入口。
[HCSN共享参数实现误差的新增证明与诊断](hcsn_shared_realization_20261221/README.md)：推导目标下降余量与真实feature误差的关系，全部4×256保存记录核验通过；保留四候选平均CE仍上升的结果，给出可计算的后续编辑约束。

[联合Circuit的顺序采用与增长条件](circuit_admission_20261221/README.md)：新增条件性数学推导及独立审阅，明确自适应评价的累计预算、真实采用链、旧任务容忍和成本边界；不把有界势函数写成自动产生通用能力。

[固定原始 anchor 的累积状态与 checkpoint](fixed_anchor_state_9b_20261221/README.md)：实际 7 文件源码、44 + 2 正常测试通过、真实 Ledger 域绑定修复、完整 198 文件证据及 root 独立核验。

[HCSN 目标实现误差的保存行诊断](hcsn_target_error_20261221/README.md)：复用上游 KL/范围界，1,024 行中 915 行界更紧；四候选仍拒绝，零新完整模型/动力学调用，附逐行算术和独立审阅。

[Linux 实际资格与源码交付](linux_qualification_20261221/README.md)：真实 CLI 构建、ROG 49 PASS/1 TERM/7 未启动、完整取消记录和 §9A/§9B 源码组装/传输；完整 Linux 门槛仍未通过。

[dc6主线完整增量与专项审计](latest_main_dc6deeb_20261221/README.md)：88提交、597个变化blob的完整树；160份固定来源。涵盖反射166参数训练、第二64负结果、CoreTab/Twig/SCAN实际范围与HIA未通过项。

[Circuit通信与稳定条件](circuit_message_bounds_20261221/README.md)：完整误差递推、共同收缩条件、DAG边精度预算与关键路径下界；推导已独立复核，当前系统资格另计。

[显式后代授权与真实持久 readout](runtime_owner_9c12_20261221/README.md)：§9C.1/§9C.2 的17路径实际源码、62/62正常测试、完整252成员原始包及root独立全源/格式/归档核验；g3拟合与采用另行推进。

[真实 g2→g3 readout 与固定锚后代训练](runtime_descendant_c345_20261221/README.md)：C3/C4/C5 的41条实际源码变化、429项库测试和79项Agentd测试、438成员证据；固定g1、真实g2、g3发布/采用/原文件冷恢复。

[依赖维护与消费方验证](dependency_maintenance_20261221/README.md)：gix/semver 与 Cargo/Bazel/pnpm 锁文件，40 项 git-utils、6 项 YAML 正常测试及五路径独立安装核验。

[d636 upper32 三臂完整原件](hcsn_upper32_comparison_d636_20261221/README.md)：原任务已完成，Direct没有质量或时间优势，原始证据与条件推导独立审阅。

[d636 非HCSN研究增量](latest_main_d636_nonhcsn_20261221/README.md)：341条清点、明确细读范围，固定C305世界/1044η完成但门仍拒绝，ALTER/AgentMimic与真实执行边界。

[ALTER与固定C精确原件恢复](d636_reproducibility_closure_20261221/README.md)：缺失COMPACT与305世界完整ZIP已恢复，861实际文件和完整输入/输出闭包核验；原科学程序未重跑。

[同 owner detached readout 拟合 C6](runtime_detached_fit_c6_20261221/README.md)：固定 g1、实际 g2、g3 候选；worker 期间释放 owner 借用，完成重新验证。八份源码分成生产与测试两片；85 个不同用例的两阶段最后 PASS，保留首轮失败及原生 JUnit 缺口。


### Upper32：192候选的完整保存残差传播

[完整诊断与原始轨迹](hcsn_upper32_residual_propagation_20261221/README.md)：固定1,966,080条残差、5,898,240次递推，三种界均为0/192批次充分CE改善条件；完整保留6144逐例记录与24份轨迹，无模型重跑。Git保留全部50个包成员，未再加入相同94MB运输归档。

## Upper32 sharper propagation and actual training comparison

[完整改良误差界、47文件及图表](hcsn_upper32_improved_propagation_20261221/README.md)：6,332 个一致性检查通过；固定 gap/零质量界显著收紧，但仍 0/192 批次满足充分 CE 下降条件。三臂实际训练成本和未改善结果一并保留。


## S49：C6 精确最终源码的原生 Linux 门槛

[完整原始记录与独立核对](runtime_detached_fit_c6_linux_20261221/README.md)：单次正常 Agentd 门槛 85 PASS、0 FAIL、4 helper 默认忽略；codex `41ad1330a70f779c4076d122af4e04ab439872fb`，13,632 路径运行前后相同。完整保存准备失败、恢复、日志、原生 JUnit 和 root 检查；本次仅补充 Linux 证据。

## S50：实际 g3 → g4 后台拟合与来源复验

[完整实现与证据](runtime_g4_detached_fit_c7_20261221/README.md) 安装经独立核对的 21 个源码文件。最终 codex tree 为 `586a6dcace5e36fe877adb8c8a649fb1c49b9364`。单次正常 Agentd 门槛完成 102 PASS，另有 4 个默认忽略的 helper；全部六项 C7B 和七项 C7.3 新案例在同一运行中完成。测试后的十项标准格式化变更逐文件重现，四条安装补丁均重建到同一最终源码树。235 个原始交付文件保留完整历史。该终点返回 fitted g4 candidate，实际运行模型仍为 g3；发布、采用与冷恢复分别在后续阶段验证。


## 历史冻结批次：共享算子容量与因果信息

以下保留 3735c62 批次的历史范围，后续合法 SSE 与真实前向结果见本页顶部的新增进展。这一批保存了原生群体观测、传播界、精确参数容量下界、P15表示扩充及因果信息域诊断。原八维共享设计已有精确非零拟合下界；P15无约束拟合扩大容量，但对应增益非法。合法ridge结果与全部失败面保留。当前输入显著减少保存目标的信息冲突下界，仍需真正的合法模型和自由轨迹评价，不能当作任务成功率或BP加速。

- [原生群体观测](hcsn_upper32_population_observation_20261221/README.md)与[群体加权传播](hcsn_upper32_population_weighted_20261221/README.md)。
- [sample-0精确误差关系](hcsn_upper32_exact_law_20261221/README.md)与[零质量块传播](hcsn_upper32_zero_mass_block_20261221/README.md)。
- [八维参数的精确下界](hcsn_upper32_exact_collocation_20261221/README.md)与[P15扩展、恢复轮和独立保存结果核验](hcsn_upper32_feature_p15_20261221/README.md)。
- [目标冲突的原源码定位](hcsn_upper32_causal_observability_20261221/README.md)与[唯一S/C完整历史诊断](hcsn_upper32_causal_projection_20261221/README.md)。
- [06cb主线增量审读](latest_main_06cb_increment_20261221/README.md)、[完整审计与后续问题](SYSTEM_AUDIT_AND_RESEARCH_20261221_ZH.md)及[发布映射和原核验记录](scientific_delivery_s51_s59_20261221/README.md)。

研究证据发布保持已发布C7.3的codex树586a6dcace5e36fe877adb8c8a649fb1c49b9364。旧C75部分执行和本次固定main的0/124取消分别保留；完整138路径候选作为独立证据目录交付，不追溯改写旧事件，也不合入未通过资格的生产树。


## 历史：Chain completion admission（961a67c）

此前已发布 [961a67c](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/961a67c380841b82f90af3824a0f7a157fae578f)：在新 native checkpoint 获准前预存确定性的 abort→close 后缀，避免允许进入却因对象额度耗尽而无法完成该退出路径。该历史事件单次正常门 69/69；不保证任意 finish、不回收历史额度，当时完整历史仍重复落盘。后续 [f1c354e 的共享历史实现](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/f1c354e86cd016b27ef607189ad21142ce8a0ef1)已在 opt-in 路径引入局部增量和 terminal view，真实 90/90、0 跳过；普通读取/追加 CPU 扩展性、有限配额和实际生产迁移仍另行验收。[完整实现与原始证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/961a67c380841b82f90af3824a0f7a157fae578f/qualification/trajectory-useful-learning/g4_completion_20261221)。

## 同维度 BP 与在线实现的完整执行包

- [完整执行更新与成本解释](MATCHED_BP_AND_ONLINE_EXECUTION_20261221_ZH.md)。
- [BP 源码、两次编译记录、484 项 Q 资格和固定 24 步 T](native226_matched_bp_20261221/package/README.md)。
- [在线 Schur 171 个阶段、完整状态与失败前缀](online_schur_qualification_20261221/package/RESULTS_20261221_ZH.md)。
- [原始计量上的单行、Woodbury 与重建成本分析](online_schur_algorithm_cost_20261221/package/ALGORITHM_COST_INTERPRETATION_20261221_ZH.md)。
- [保存 CE 曲线](native226_bp_online_update_20261221/NATIVE226_FIXED_ENDPOINT.svg)、[原始作图数据](native226_bp_online_update_20261221/CURVE_SOURCE.json)、[可移植作图代码](native226_bp_online_update_20261221/plot_saved_curve.py)。


## 快速数值更新、异步合同与 main 源码候选

- [本批完整结果、实际成本与剩余目标](NUMERICAL_SPEED_AND_ASYNC_CIRCUIT_20261221_ZH.md)。
- [QR 原源码与冻结数值协议](f64_shared_qr_source_20261221/package/PROTOCOL_F64_SHARED_QR_V1.md)；[原编译、16面候选与精确资格清单](f64_shared_qr_execution_20261221/package/PACKAGE_MANIFEST.json)。
- [新系数的实际 native CE 协议](f64_shared_qr_native226_20261221/package/control/NATIVE_CE_PROTOCOL_V1.md)；[全部96前向与检查的保存摘要](f64_shared_qr_native226_20261221/package/SAVED_EXECUTION_SUMMARY_V1.json)。
- [同特征批次 V2：推导、完整状态、负控和成本](identical_feature_batch_v2_20261221/package/IDENTICAL_FEATURE_BATCH_RESULTS_20261221_ZH.md)。
- [异步 Circuit 的有界延迟误差合同](ASYNC_CIRCUIT_ERROR_CONTRACT_20261221_ZH.md)；[独审及渐近/有限时修正](async_circuit_independent_review_20261221/package/INDEPENDENT_ASYNC_CIRCUIT_REVIEW_20261221_ZH.md)。
- [固定main的完整138路径源码候选、原124项取消与复核入口](main_port_candidate_20261221/package/README.md)。
- [分项成本图](numerical_speed_20261221/NUMERICAL_COMPONENT_COSTS.svg)、[原始作图数据](numerical_speed_20261221/COST_SOURCE.json)、[作图代码](numerical_speed_20261221/plot_component_costs.py)。

数值资格、模型前向与条件性数学推导各有明确范围。本批没有增加新未曝光任务、真实外部agent轨迹或foundation模型规模实证；完整来源/采用、链端长期容量和多设备净收益仍按各自门槛继续推进。
