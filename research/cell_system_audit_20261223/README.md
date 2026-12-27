# Cell 系统全仓审计与持续实现：2026-12-23

综合架构、七谱系研究、推导与负结果见 [AUDIT_ZH.md](AUDIT_ZH.md)，分阶段记录见 [EXECUTION_EVIDENCE_ZH.md](EXECUTION_EVIDENCE_ZH.md)。第二十三版：MEM 产品 0709c7d3（core 102190b0 + caller）/ [PR8795](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8795)，HIA producer 1991b4a / [PR8796](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8796)，分段诊断 9c9603e / [PR8797](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8797)。当前执行状态见审计开头与记录10.49–10.54；下方带版本的快照保留当时状态。

全仓结构盘点覆盖初始主线18,174路径，深入审阅七谱系/HIA/owner/学习采用等关键链；没有据此宣称逐行读完5,878个历史heads。原版本关系见 [SOURCE_PUBLICATION.json](SOURCE_PUBLICATION.json)。

核心问题、七谱系进度、最新文献与下一验收顺序见 [CELL_SYSTEM_STATUS_AND_PLAN_ZH.md](CELL_SYSTEM_STATUS_AND_PLAN_ZH.md)。逐谱系的HIA核、状态/范围、真实消费者、可证伪假设、强基线和交付依赖详见 [HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md](HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md)。

## 架构与研究判断

采用共同执行stem、四种内核家族、七个功能谱系与动态实例数量。stem统一身份、参数/状态ABI、消息、预算、因果读集和恢复；语义小头、时序状态、持久记忆、确定性服务保留各自计算语义。PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN是职责，不要求七个大模型或七个进程。

保留owner、journal、readback和App Server，针对异构状态、实际消费及下一代采用改造。[CELL_STEM_AND_LOCALITY_ZH.md](CELL_STEM_AND_LOCALITY_ZH.md)给出局部传播和动态图因果依赖的条件。

## 当前新增结果

MEM完整197 Worker、真实三核21及最终源静审/fix/fmt已完成，集成推入541a00a2。新[exact-loss HIA](mem_conditional_credit_v1/exact_loss_public_v1/)完成实际B3构建、机器码独立审查和一次14项数值资格：8合法/6零写拒绝，14原RETURN齐全，unknown0。新增core普通600与caller普通197分别通过；一次真实保留前缀消费实际返回ΔQ48=−532575944704，原owner21调用不变。独立原件检查已PASS：150完整文件、658059B、0新增native。最终四源已推0709c7d3；fmt后未重测，源映射及原作业见10.54与[accepted-prefix派生结果](mem_conditional_credit_v1/accepted_prefix_public_v1/)。该人工outcome的N=1结果不赋予参数采用权。

[tokenizer分段诊断](hia_tokenizer_diagnostic_public_v1/)完整86测试和5真实互操作通过。14次burst为3.258258953秒，两个宿主校验阶段占93.5781%；累计<1秒、真实生产模型绑定与Memory消费资格仍为false。源级审查确认当前没有可安全取消重复全文校验的不可变对象能力。

正式V4以0 ACCEPT/E0失败结束，88/112代闭合。S1第一次回放因逐phase原文件当前缺失停止；[V2原聚合回放](learn_cost_prefix_s1_public_v2/)实际完成8052行、94边界全字段比较和12异常组，原INCOMPLETE保持，十三源已推2494f545。原CI完整41项现为25成功、12取消、3跳过、1失败：CI required拒绝abandoned的bazel依赖，完整跨平台门没有通过。

[细胞实例研究](cell_instance_ndu_v1/ROOT_REVIEW_AND_RESULTS_ZH.md)的六组精确例说明七个职责不能推出最优实例数。架构主张仍是一套执行stem、四种内核家族、七个功能谱系、动态实例数；自主多代改进器和对现存agent的优势尚无实验支持。

## 历次资格入口（按各自原作业）

| 入口 | 实际证据 | 接续范围 |
|---|---|---|
| [composite_readset_v1](composite_readset_v1/)、[composite_currentness_v1](composite_currentness_v1/) | 原Sparse/MEM提交、完整读集与评分当前性、native与冷恢复 | 连续CJ04的12定向已分段通过；五次取消保留，V11最终取消；完整ordinary/native未通过，完整原件已封存 |
| [moment_horizon_hia_consumer_v1](moment_horizon_hia_consumer_v1/) | 53 f0、40 VM与公开lease边界 | 默认生产部署另验 |
| [cj05_split_install_v3](cj05_split_install_v3/) | 10→5+5安装，13定向、386全套 | 定向为子集；默认采用和结构收益未完成 |
| [r1_parameter_reader_v5](r1_parameter_reader_v5/) | CURRENT三manifest、完整head、原owner核对；386/310两片全套 | 两代真实学习与未来E |
| [learn_a1_reader555b_v1](learn_a1_reader555b_v1/) | 106 native、52 Reader；1,285成员原件 | 人工bias改善label1、恶化label0，不是正式学习收益 |
| [learn_a2_history_v6_v8](learn_a2_history_v6_v8/)、[learn_a2_v9](learn_a2_v9/) | 旧失败保留；V9实际30案例/133 Reader通过，恢复与fmt完成，18最终源码/1504原件已发布 | 已资格二进制绑定tested源码；格式化后无重建重测 |
| [learn_baselines_v2](learn_baselines_v2/)、[learn_cost_ledger_v1](learn_cost_ledger_v1/)、[learn_chain_ledger_v1](learn_chain_ledger_v1/) | 基线34、成本31、采用链38各自通过 | A4原20项及新增2项人工边界通过；B1两组新准入通过；正式第9单元留存超限，原研究INCOMPLETE |
| [learn_har_official_preparation_v2](learn_har_official_preparation_v2/) | 官方ZIP61,005,872B，原curator一次成功，1,243去重窗口 | 原ZIP及21文件保留ROG，0模型评价 |
| [learn_r1_design_v1/theory_addendum_v1](learn_r1_design_v1/theory_addendum_v1/) | 强凸目标、BVLS、浮点/定点误差、精确梯度差距界 | 数学界尚未伪报为正式HAR测量 |
| [windows_writer_handle_v7](windows_writer_handle_v7/) | 47定向、另792全套/3跳过，10 test-only文件 | 原OS33与观察器失败保留 |
| [v8_default_sandbox_v1](v8_default_sandbox_v1/)、[v8_smoke_feature_v1](v8_smoke_feature_v1/) | 默认sandbox与显式feature选择；release/sandbox各6项原测试+fix/fmt | 不等于原生V8/Bazel源构建通过 |
| [ci_v8_d4_originals_v1](ci_v8_d4_originals_v1/)、[ci_v8_ae_originals_v1](ci_v8_ae_originals_v1/) | d4和ae各八项本次完整日志，均远程能力查询UNAVAILABLE/exit37 | ae工作流已failure：8 Linux失败、6其他OS取消；Cargo smoke未达到 |
| [credit_version_v1](credit_version_v1/) | 独立版本/共同祖先信用与退役界，256轨迹和1024界检查；独立静态理论审阅 | 未来持续可塑合同；未改A4或声称任务收益 |
| [learn_a4_boundary20_v4](learn_a4_boundary20_v4/)、[learn_a4_gross2_v1](learn_a4_gross2_v1/) | 原20项及2项人工边界均完整退出0，原件齐全 | 不等于真实HAR或整个监督器资格 |
| [learn_a4_cost_scope_v1](learn_a4_cost_scope_v1/) | 原46份计时来源与A2范围、显式B1决定、最新云约束 | 历史总成本null；B1八生产模块及实际输入独立静审完成，两组准入实际通过 |
| [learn_a4_accounting_b1](learn_a4_accounting_b1/) | 73成员完整源可从V3+差分重建，原V3 69远端文件逐一核对；root/独立源码审通过 | 两组13次origin/history/asset真实准入通过；实际ROG输入冻结；原job因128MiB留存上限失败，完整成本已发布 |
| [credit_memory_v1](credit_memory_v1/) | 版本尾界、有限容量与数值误差、NDU信息/因子化条件及独立审阅；异步H+D界和误差地板已推导 | 条件收缩域及真实学习收益分别验收 |
| [MEM direct-quarter实际应用](mem_conditional_credit_v1/hia/application_actual_v2/) | 新HIA核独立33 native（10正常/23拒绝）+6 host、未知0，398成员和13产物齐全、释放确认 | 原V1环境失败保留；随后独立三核21已通过，见native_vertical_public_v1 |
| [MEM参数Stage A产品](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/39d15a87b7b075578e1f837be9cbe26edb4d3055) | 12文件、Neuron/Worker完整583/583、0skip/retry，fix/fmt与范围外恢复完成 | 成功715成员全原件已推；Stage B5与fix/fmt/最终源c96eb633完成；owner首次E0433保留，修复后403通过含17新项，最终26源daf747f8；CURRENT不自动更新 |
| [持久快态分析](persistent_fast_state_analysis_v1/)、[信用聚合分析](mem_conditional_credit_v1/aggregation_analysis_v1/) | HOLD祖先非衰减、反馈反例与四个精确BigInt聚合例 | 条件数学与人工算术，不能替代当前七谱系稳定性或任务净收益 |

A2 V9只修研究driver的Tokio MultiThread配置，1 worker/1 blocking thread；原30案例完成133 Reader、207 Cell帧/207 witness帧，19项拒绝均0模型开始。原编译392.507515240秒，资格45.850388337秒，官方数据/训练/native均0。旧失败不被新通过覆盖。scoped fix范围外两文件恢复后最终fmt完成；18份最终源码位于learn_a2_v9/final-source/，资格二进制仍对应原tested字节。

A4已绑定实际Reader/native输出、不可变head和固定完整轨迹。20项原人工边界与2项gross资格分别实际通过，0正式数据模型调用。h身份按实际supervisor/controller绑定并计整个cgroup；原reservation、共享费用、失败前缀与非静止尾部均有原件。

## 正式学习与RSI出口

七方法×八seed×两代，固定49参数head中的24个Q/K，更新25个VL/bias。T1/T2/G2/V1/V2/E为256/256/256/135/151/445；G2重用训练窗口，1,243去重窗口仍有受试者相关性。normalizer仅用T1。E已由curator准备，独立curator已读标签导出ID/hash；正式B1留存失败及B2初始化失败均未完成，learner E未释放；学习器评价须等待全部112代际闭合。

每代一个候选，严格Brier改善及BA约束决定采用；下一代读取实际采用的完整参数。56单元共112个代际闭合后唯一释放E，实际评价初始和两代采用物。未知调用保持区间；1200秒活动预算覆盖两代及终评，含输入、checker、失败和留存，共享科学成本固定按1/56分摊。原部分历史科学准备缺完整单调计时；已显式选择B1资产条件前瞻成本，新controller实际setup至科学留存全计，历史UNKNOWN保留，不能继承原raw-to-result总成本结论。

同信息实验中早期优势反转、复杂belief未普遍改善控制、高折扣仍未决、离散trace存在盲点等原结果均保留。RSI要额外比较系统实际产生的改进器I_g，在相同target/数据/完整预算下能否超过冻结I0、标准再训练与强archive/search。本次外部审计补丁不登记为Hepta自主RSI。

最新原件：[B1两组准入执行](learn_a4_b1_admission_v1/execution/)、[准入实际结果](learn_a4_b1_admission_v1/results/)、[正式B1输入与GO](learn_a4_b1_formal_v1/)、[CJ04第五次取消完整增量包](cj04_cancelled_full_final_v11/)。原正式job `1a2a5ead068-d253-17847` 权威exit1、非timeout/cancel；[原失败与完整成本](learn_a4_b1_failure_v1/)保留1,921次native、4,517次Reader。g2.step.048后留存134,903,561 B超过128MiB，原门未改、原job未重试、E未解封；历史全成本未知仍保留。

## 第十四版新增闭合

B2实际构建与容量资格已完成：6 CLI、17 Reader、0新增native；根级89项原件核对和7项portable metadata通过。scoped fix的范围外改动与失败完整保留，精确恢复后fmt完成，最终源与已资格的pre-format ELF分别绑定。首次B2正式启动暴露旧V9 source pin，实际exit1且无科学unit；已观测1,487,980,110 ns费用及历史UNKNOWN保留。[容量与原件](learn_a2_capacity_b2_v1/)、[portable全包](learn_a4_storage_b2_v2/portable_complete_archive/)、[首个B2正式失败](learn_a4_storage_b2_v2/formal_b2/failed_original_v1/)。

[V3六模块修复](learn_a4_storage_b2_v3/)将当前源与完整capacity context沿所有实际消费者贯通。固定8项metadata已顺序在ROG/Pocket实际通过：12次顶层函数、5返回/7精确拒绝、0新Reader/native，原人工profile继续被完整HAR拒绝；88源与10/54原metadata不变。旧缓存导入阻断和精确V3R2修复一并保留。新正式56单元/112代study仍须独立完成。

[版本信用迹实际构建](version_trace_q24_v1/actual_build/)保留323成员原包，独立ABI/栈审查得生成库最大增量29,232 B。[实际应用资格](version_trace_q24_v1/application_actual/)完成220 f0（164成功、56原生拒绝）和6 host拒绝，152项使用真实前驱输出；未知0、17源不变、13产物收齐并确认Colab释放。完整原件2,416成员，原最大迹误差满足2/2^24。它是8个参数版本槽的固定数值资格，真实learner/owner、祖先坐标与任务收益另验。

[异步稳定性和退役推导](asynchronous_stability/)明确H公平性、D延迟、q<1的条件，给出H+D历史窗收缩和舍入地板。永久HOLD的恒等方向不满足全图严格收缩；本结论不被写成任意网络的稳定证明。


## 第十五版：实际消费域与Windows原失败

B1全部154片完整原归档已推；八项metadata的252成员完整原件见 [complete_originals](learn_a4_storage_b2_v3/metadata_v3r2/complete_originals/)。原正式V3因T2 next-use与V1/V2账本域矛盾主动取消，不能解释为算法负效果；[取消原件](learn_a4_storage_b2_v3/formal_v3/cancellation/)与[单行V4修复](learn_a4_storage_b2_v4/)均保留。V4另87源成员不变，原白名单和实际owner合同不放宽。

原blocking-ci 51470288349有Worker5/Neuron1个Windows Os33终态测试失败，exec目标最终FLAKY；完整41 job的4 failure包含两个汇总门，不是4个独立测试失败。它与V8工作流的BuildBuddy错误分开，见 [Windows原证据](ci_ae_windows_originals_v1/)。未来学习收益、连续CJ04全套和精确最新产品CI仍须分别完成。


## 第十六版：真实参数与持久信用

[V3取消后的全原件](learn_a4_storage_b2_v3/formal_v3/)已推：1,890成员、43片、236完整Reader/237开始、无代际/E闭合，末端UNKNOWN保留。[V4正式冻结](learn_a4_storage_b2_v4/formal_v4/)固定原56单元/112代/预算/lease；唯一原job在2026-12-24 06:59 UTC仍running，终态效果待原结果。

[持久MEM信用推导](persistent_memory_credit_v1/)说明HOLD不随年龄消除参数影响；[七谱系优先说明](seven_lineage_priority_v1/)把参数采用闭环与持久记忆迟到信用闭环分开贯通。[MEM–LEARN实施规格](mem_conditional_credit_v1/specification/)已冻结并独立静审；真实reader/原head/bias-only候选、两次精确舍入已有候选源码，新HIA核、伴随owner与21次三核组合已完成各自资格；自动采用与未来收益仍未完成。

[文件锁修复全原件](windows_file_lock_repair_v1/)包含产品0344四文件、Linux原6定向及两crate完整library suite545/0跳过、scoped fix/fmt和403成员原归档；原prepare/observer失败保留，格式化后0重测。0344实际Windows CI仍单独验收，不能用本次Linux结果替代。

## 第十七版：新forward资格、Stage A与明确的剩余闭环

[新direct-quarter构建及实际栈](mem_conditional_credit_v1/hia/build_actual_v1/)已独立闭合：23科学源、17,256 B共享库，生成库最大增量栈4,496 B。[首次应用V1](mem_conditional_credit_v1/hia/application_failed_v1/)因继承PYTHONPATH在科学child前失败；V2另行预注册受控隔离exec和单键child环境交接，原ELF/数值源不变。唯一[V2应用资格](mem_conditional_credit_v1/hia/application_actual_v2/)完成33 native+6 host，unknown0，398成员完整原件、13产物与释放齐全。它未调用旧MEM/trace/Reader，不能直接登记为MEM–LEARN闭环。

[Stage A首次E0631](mem_conditional_credit_v1/rust_stage_a_failed_v1/)在Nextest前失败、0测试；一行修复后完整583通过。旧Windows545实际带--lib；本次583无--lib，含551 library（旧545+新6）及32 integration/bin测试。12最终源已推[39d15a87](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/39d15a87b7b075578e1f837be9cbe26edb4d3055)，原fix/fmt及2个范围外baseline精确恢复保留，格式后0重测；[成功715成员完整原件](mem_conditional_credit_v1/rust_stage_a_actual_v2/)已推5a89d7c1。Stage B5已实际5/5通过，原JUnit/全frontier/30guards封存，fix/fmt与精确范围恢复完成，最终两测试文件已推[c96eb633](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c96eb633e3617ac83d67c810899d8592cff073d9)，fmt后没有复测；伴随owner首次完整Neuron在测试support的未声明tempfile引用处E0433编译失败、17项未运行。随后真实双parent→quarter/trace/MEM→first/latest READ→迟到信用的21 f0已通过；两次同进程drop/reopen与六个duplicate均新增0调用。数值候选没有自动采用权限。

[持久快态推导](persistent_fast_state_analysis_v1/)说明快态有界和HOLD记忆的祖先信用可同时存在；恒等记忆块不能套完整状态q<1。另一个有界反馈例仍局部不稳定。[聚合分析](mem_conditional_credit_v1/aggregation_analysis_v1/)说明同parent的累计总和损失曲率随N增长：无舍入的64 use例在η=1时损失49倍，定点8 use例即使满足连续步长条件也有2/Q²微增。四个BigInt人工算例不增加模型/native计数，原数值规则和正式协议不变；代理下降、泛化效果和RSI分别验收。

2026-12-24 09:40:06 UTC只读原V4 job状态仍running，未读取运行中E。0344的[blocking-ci51529838132](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51529838132)已取全33 job：4success/27queued/2skipped；Windows WAL原7项已通过，其余7个显式Windows门queued。WAL目标不覆盖六项Worker/Neuron锁回归；[完整原日志](windows_wal_0344_v1/)独立保留。该指定时点快照不等于终态或main启用。旧失败、未完成成本及正在运行的正式研究保持各自边界。


第十七版09:40:06 UTC当时原状态与CI全33项保留于[v17固定快照](v17_snapshot_20261224_094006/)；本版更新见[v18固定快照](v18_snapshot_20261224_104557/)。Stage B原测试、最终差分和恢复回执见[Stage B原件](mem_conditional_credit_v1/rust_stage_b_actual_v1/)。各计数只对应各自原始作业。

## 第十八版：持久信用owner已发布，当前HIA漂移已复现修正

- [产品daf747f8](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/daf747f89c32a3937db88c599522ef5842b191f0)发布26源，owner完整Neuron403通过含17新项、0skip/retry；[原测试](mem_conditional_credit_v1/rust_owner_v5_test_actual_v1/)和[最终范围/格式复核](mem_conditional_credit_v1/rust_owner_final_actual_v1/)分别保留。非Unix测试辅助修正未声称Windows执行；fmt后没有重测。
- [当前HIA增量](hia_candidate_8c1456_delta/)列179提交/964路径及逐文件阅读范围。独立生产者常量与实际源码不匹配已通过9项before/after复现：8ok/1FAIL→9ok。修复仅两文件；实际官方wheel25成员完全匹配原pins。Rust full门、新example和5case互操作仍须执行。
- 21 native双parent链的6个资格模块已静态审阅，普通Worker门和实际组合尚未执行。原2quarter+6trace+13MEM预算、原截止、完整BEGIN/RETURN及恢复0重派要求不变；参数候选仍无自动采用权限。
- CI完整37项11success/15in_progress/8queued/3skipped。Windows新paths9与原WAL7分别成功，均不替代Neuron/Worker锁回归；六个Windows Bazel门在跑。main新隐私修订未改变codex-rs/scripts/hia源码子树；本轮准备不恢复已撤回档案。
- 原正式V4最近权威状态仍running，保持56单元/112代与唯一E门；没有运行中E结果或RSI收益声明。

本版精确ref、完整37项CI、Windows paths原日志及main树对比见[v18快照](v18_snapshot_20261224_104557/)。各历史失败、未知成本与未完成出口继续保留。

## 第十九版：HIA 功能漂移闭合，组合依赖门已实际完成

- [owner完整归档](mem_conditional_credit_v1/rust_owner_complete_raw_v1/)已推8bbc013：1259成员、60片，全部原失败、403门、格式化与最终身份保留。
- [HIA246路径审阅](hia_candidate_8c1456_delta/audit_completion_v3/)与[神经科学跟进](hia_candidate_8c1456_delta/neuroscience_followup_v1/)已推db03df0；261重点为246已审+15撤回排除，正文/差分覆盖分别标注。
- [PR8796](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8796)实际86项完整Rust测试与5案例真实引擎互操作通过，fix/fmt后10970源与测试时相同。14次计数累计burst2.992941902秒，累计小于1秒诊断为false，各单次硬期限通过；真实生产模型/Memory资格仍为false。
- MEM原Cargo失败保留；固定依赖fetch、V3metadata及原Bazel update/check均实际完成。两锁及11575源全等，root接受空锁差分。普通完整Worker与同次ELF绑定、原21次native链接续执行，当前不能计为已通过。
- [V19平台快照](platform_snapshot_v19/)保留37jobs原观测：14成功、3取消、10运行、7排队、3跳过。两Linux shard约40分钟取消，原完整流与workflow40分钟设置一并留存；未把取消改写为科学失败或成功。
- 正式V4仍使用唯一原job、56单元/112代、原预算/lease和终态E规则；11:39UTC只读状态仍running，未取得科学结果。

