# PR8667 固定增量与七功能谱系审计 V1

## 一、可以据此作出的结论

固定审计边界为 `2855028ae10a302f6a0a193601bb501bdbdbd4ef` → `8c1456bad6b6169c68591fece26f2da111d82b06`，参照 main `8ff72549f6972c29fa4466e1b77be918ad353b83`。完整树比较完成；关键新增 Memory / Context / NDU / 当前性与冷恢复链完成静态阅读。发现一个当前同树真实入口的确定阻断：Rust generation tokenizer 的 producer 固定 SHA 仍为 c9d493…，当前 Python producer 实际为 05f3b47…。当前树自带 producer 与原 interoperability 正向路径必先在哈希检查拒绝。这是静态控制流结论，没有虚构一次测试失败。

这段增量确实接通了显式安装的“原 Memory 检索 → canonical Prompt/Context → 实际 AppServer/Core turn → 完整 provider 编码字节检查 → 原终态/冷恢复”生产调用链。它不是只有枚举或无消费者 schema。但默认安装为空，真实模型、内容、admission 与效用提供者仍须宿主实现；新增路径没有把 Memory 写入信用、参数采用或七谱系自我进化一并完成。

Neuron 全部生产源在该 old→new 范围内没有变化，唯一 Neuron 改动是 metrics_recovery_tests.rs；Worker-host 没有 old→new 路径变化。HIA 当前声明 116 个模块，其中 111 个 current_opt_in_production、5 个 retained_oracle_only；真正新增的 HIA 算法文件仅 context_text_framing.hepta。模块数、功能谱系数、HAR 方法数和已执行门数不能互换。

## 二、完整增量和实际阅读范围

| 项目 | 固定结果 |
|---|---|
| old tree | fc388ca4395b8d14f375023fb3a8a6b2af58374f，19132 个叶项 |
| new tree | 0eee3be764888bb671106e596637bb9e5044f2e7，19943 个叶项 |
| main tree | eb4064795eddcdb421f1ead52548a6c0a87cdc96，18380 个叶项 |
| old→new 完整路径 | 964 = 812 新增 + 151 修改 + 1 删除 |
| 新版本逐 mode/type/blob 等于 main | 703 |
| old 等于 main、candidate 改变 | 143 |
| old/new/main 三版不同 | 81 |
| candidate 路径在 main 不存在 | 37 |
| 专审集合 | 261 = 143 + 81 + 37 |
| GitHub 完整比较提交数 | 两页 100 + 79 = 179 个唯一 SHA，ahead179 / behind0 |
| GitHub 路径页限制 | 第一页只给 300 条，第二页 0；不是完整 964 路径 |
| 本地浅图限制 | 本地 rev-list 的 120 不是完整 179，不据此作祖先全集结论 |

703 项的结论严格是“当前内容与 main 相等”，不推断每个文件的唯一历史来源，也不将 main 旧资格转移成 8c14 资格。许多 HCSN / WSP 研究和 Bellman 既有源属于这一组；例如本次 Bellman lib 增加 joint exports，但相应模块的内容与固定 main 已有内容相同，不能当作本次从零实现全部预测能力。

完整清单见 inventory-once-v2/COMPLETE_CHANGED_PATHS.jsonl 和 .tsv；逐版本 actual Git blob / SHA 见 source-export-v1/SOURCE_EXPORT_MANIFEST.jsonl。605 个缺失选定 blob 由 root 一次精确 fetch 补齐并确认 refs_equal；本代理未再次 fetch。初次库存中的 bytes=null / size_status=BAD 表示当时缺少对象的尺寸观察，actual_pin 才是补齐后的实际字节身份，不是“源码损坏”。

主审覆盖快照是 52 份当前文件全文、50 份 old→new 完整差异，共 102 个不同 repo 路径，其中 93 个属于 261 专审集合。另为确定 producer 阻断完整读取了原 c9 历史源码、当前 interoperability example、人工 fixture 和两个固定 helper 输入。没有把 842 个已导出版本或剩余测试/平台/文档路径称为逐行审完。具体未全读路径逐项保留在 audit-analysis-v1/ALL_964_PATH_REVIEW_COVERAGE_V1.json；本审计不签整仓无缺陷或全平台通过。

## 三、确定阻断：producer 身份未随真实字节变更

Rust 当前文件：
`codex-rs/hepta-context-compiler/src/generation_tokenizer.rs`，Git blob 7e98a99089026563a41a518a99035902aaabac78，24095 B / c363dff66c99dfc2ecde061a0cafa368b41ba3b5c8fe1005de22d554aff937bc。

它的 PRODUCER_SHA256 固定为：
`c9d49344342b614e4d3afa3cd28cffa36dcd3e4c535586f40185c47c2d402a77`。

该 SHA 已从实际历史提交 `23c415fe69500410fabdec59966d56da13f184d8` 的同路径 producer 找到，Git blob 63886beb15c459d5db76ede7dee0acc7b095c863，17052 B。之后路径历史为 `3a3623f96281792e5c4d60a870e1f1643c77ab7c`（actual-normalization-21），当前 producer 18594 B / 05f3b47a061bf94cb0c60a26a442150a14ac9dab6364292e0c81903dfe8a6677，blob e6c3542f8f48c6c8a79891a3a460737f01759dbd。

已完整读 22982 B old→current diff；标准库 AST 仅作语法树比较、没有 import 或执行源码。忽略位置后的 AST 完全相等，函数形状和常量相等。变化为排版。这个结果仍不意味着旧新输出绑定逐字相同：producer 的实际完整 SHA 被计入 artifact_owner_sha256，并继续进入 tokenizer_version；新实例必须保留新的真实身份，不能沿用旧 observation / owner receipt。

start_worker 在 Command / Worker::start_until 前调用 read_pinned，digest!=expected 即拒绝。当前 test_generation_tokenizer_rust_interoperability.py 从同目录复制当前 producer 并传给 Rust，因而其正向入口遭遇同一个拒绝。两项 Rust response 单元测试只检查人工响应绑定，不覆盖这项同树 producer pin。

最小候选仅更新这一个经全文差异核实的精确常量；未应用补丁见 audit-analysis-v1/MINIMAL_REVIEW_ONLY_PRODUCER_PIN_FIX.diff。不能删除哈希检查、替换为宽接受或改名旧 PASS。原 helper ee765… 与 pins edf173… 已另从固定 8c14 实际读回，均与当前 producer 内常量相等。后续单独修复/构建/真实 interoperability 由 root 授权并派发。

## 四、固定七功能谱系逐一判断

采用固定计划 `1e6fa19ea7002a6efd3d0b03e0dd6f7078fada8a` 的七组，而非将 Canonical 七个 owner、全部 CellRoleV1 枚举、七检索通道或七个 HAR 方法当成同一事物。

| 功能谱系 | 当前源中可落实的部件及本段增量 | 尚不能据本段声称 |
|---|---|---|
| PERC / Representation | SharedEncoderOwnerV1 已有一次实际 driver.encode、完整输入/输出/generation 绑定与共享 Arc 特征；本段 Neuron 生产未变。新增 Context 文本序列化、真实 generation tokenizer 接口是输入材料与计量接线。 | tokenizer 不是新 Encoder 训练；未新增端到端表示学习、可学习多模态共享表示或表示参数采用。当前 tokenizer 同树 pin 还被上述阻断。 |
| MEM / MemoryRead | 新原签名 Objective publication 的 initial read、实际同 cut Memory candidate、generation-bound native union ordering、只读 learned rank 预测、最终 provider 文本消费和历史恢复链。 | 检索候选或 Q12 参数记忆读出不等于持续状态写 owner；没有新增“真实写值→持久 READ→迟到损失→数值 eligibility→候选→独立采用”闭环。 |
| PRED / Predictor | 新 Agentd typed rank predictions 真正调用原 Bellman predict_batch，并保留原模型与 CURRENT；同主干的 joint transition / entropic 模块由 exports 引入。 | 只读 rank prediction 不证明新的未来状态/世界预测学习、长程误差或闭环效益。MemoryCellModelPortV1 明确没有 forecasting head，其 prediction_q24 全零。 |
| CTRL / Value + Decision + Planner + Router | 新 NDU candidate_value 只返回原当前 evaluation / 原 Pareto frontier 上合法候选的 scalarized [0,1] Q32 值；原 request/scope/policy/owner 前后复核。实际 turn route 新增原 Core ordered queue、same-owner fences 和 final-use 时点检查。 | readonly value 不是独立效用学习；caller 提供 Context expected_value 不会被自动校准为预测值。不能把这些路由接线叫完整学得的规划器。 |
| VERIFY / Evaluator | full encoded request 与原 wire-semantic identity 分别绑定；真实 Prompt dispatch、Memory source/admission、原七 owner envelope 和 provider evidence 冷恢复核对加强。 | 历史 digest 重放不认证调用者、不建立当前性、不签效果权限；没有因此产生新的独立行为效用验证/统计采用证据。 |
| ACT / ActionProposal | 固定原 user input 与 selected DeveloperInstruction 被实际编码、送入 original AppServer/Core/provider 路径；Started 只确认 Core 原 admission，不当 provider 完成或 Objective success。 | provider Completed 仍不是 ObjectiveSucceeded；未新增真实外部动作成功回馈、行动参数自学或动作采用。 |
| LEARN / Plasticity | Neuron 现有三因子统计、temporal credit、bounded CellUpdate proposal 和多种 HIA kernel 在该增量中均未改；new value / rank exposure 可作为未来接线原料。 | sufficient statistics / candidate digest / source version 不等于 CURRENT 权威或持久信用。没有新 trainer、独立 selection、真实 next-use 或一般 RSI 的证据。 |

Communication 属于跨谱系职责。本段改动是 Rust owner/protocol/currentness 加若干 native pure-operation 的组合，不能按 116 模块数推算“七谱系已经全 HIA 化”。

### 现有干细胞/分裂边界仍然存在

CellStateSplitPlanV1 只从真实父 checkpoint 投影子状态、绑定完整 partition。文件本身明确不写 journal、不切 route、不选 artifact，也不发 runtime authority。from_pre_evaluation_contract 可生成投影建议，但仍不是 destructive install。本次 Neuron 不变，不会取代我们另已实现的 CJ05 quiescent 原子 parent retire + 两 child seed，更不证明 joint selection / late-install 的生产编排已闭合。

## 五、Memory 真实链的源级条件和明确边界

### 1. 原来源和初始读取

AgentdPublishedObjectiveInputV1 持有原 RunStartRecord 和原 publication sequence/record/chain。initial_memory_source 只升级该原 daemon 的 Weak；未建立 Context 前也不使用未来 approved-context 值。原 Memory 命令经同一 store 路径返回真实候选，scope/run/generation/owner 及当前状态约束不凭 caller digest 省略。

### 2. 显式值和材料生产者

objective_memory_context 把真实候选作为 UntrustedEvidence；每项内容、来源、generation、scope、admission 和 deadline 要完整相等。expected_value 来自显式宿主映射。objective_memory_rank_predictions 只读已有 CURRENT model 的 batch 预测；某组无法支持时返回 None，不把缺值变零或替代真实预测。intelligence_ndu_value 保留原 Pareto 与 scalarization 边界；当前新增 candidate_value 的实际 callsite 仍仅测试，不能称生产自动把 NDU 输出接入 Memory utility。

GenerationMemoryAdapter 是可调用生产适配器，使用真实 tokenizer 与 full-provider-body；但其 AgentdGenerationMemoryMaterialOwnerV1 的具体实现只找到 fixture / interoperability example。with_objective_memory_turn_route 默认 None；原 invocation trait 的 memory_turn_input_from_admitted 默认明确报 unavailable。实际 embedder 必须提供原 authority/material owner，不应把这些默认拒绝描述成自动运行的生产闭环。

### 3. 物理 dispatch 与原 final-use

原 Prompt writer 在 canonical preparation 前保留精确 user text / query / limit / provider / model；之后不接受 post-admission 改写。文本编译保留原 portfolio/current registry/exercise，并以真实同一个 tokenizer 计完整包；不是简化计字符或 token 数近似。

新的 app runtime 把明确宿主的 Memory host 与 AppServer turn host 接到实际 ThreadManager。真实 Core 分配 turn ID 后先 stage 原 scope，再进入同一个 ordered StartIfIdle queue。未知取消保持拒绝标记；只有原 dispatcher 确认 NotSubmitted 能释放未消费 scope。stage claim、withdraw 和普通 turn 的空 claim 都有原对象身份，不能 late-upgrade 或 fallback。

物理 attempt 在 Proposed / Bound / Encoded / Terminal 间单次移动。每次异步 proof 后重验原 owner、Scope、RunStart、model/config、deadline 与 source/admission frontier。最终完整 Responses JSON 包括原 user、一次且完整有序的 selected DeveloperInstruction，以及真实 Memory bundle。原 wire-semantic digest 与完整 encoded-body digest 分工保留；同 actual attempt 的 observer 位于实际 transport 前。

新 required-route 失败不会落回 ordinary recall；currentness/lock unavailable 仍拒绝。原治理、原最终 use 和原预算不是由 native kernel 重写。

### 4. 冷恢复与终态

Prompt writer 在发送前持久化 CanonicalRunCheckpoint，绑定原七 owner envelope、原 RunStart publication 和真实 dispatch。schema2 旧记录可读诊断，但不伪造新完整 binding。重启后只联结原 checkpoint、原 publication 与真实 provider EvidenceStore 中匹配的 intent/attempt/body/terminal；不重新 Memory 查询，不新选择，不 resend。

missing / unresolved 仍 Indeterminate；已经过期的历史终态可作为原事实收回，但不能转成未来权限。Provider Completed 不自动变成 Objective success。真实派发和效果权限始终归原 owner，而非 verify_historical_identity 的纯结构重算。

## 六、HIA 的真实生产范围

新 context_text_framing.hepta 在编译 feature 选择后由 Context canonical_text_native → hia-native wrapper 直接调用。它做 bounded header / role / item framing，提前核所有输出容量、严格 UTF-8 来自 utf8_stream，不实施模型选择、CURRENT、参数写入、效果授权或学习。

Memory candidate_union_order_native 真正调用已有 cognitive_learned_order，保持已准入完整 records、score 与稳定 tie order，严格验证返回 permutation；NativeBoundary 不退回 Rust 结果伪成功。Engram coverage 的已有 fixed-point 运算也保留边界错误。此处属于真实 pure-operation 消费者增加。

111 current_opt_in_production 是 manifest 声明范围，不是这次实际执行过 111 个消费者。5 retained oracle 是 utf8_boundaries / uuid_matches / template_parser / ndu_fixed / memory_cell_q12。旧 q12 monolith 不应和现 dot / clip / logits 实际消费再重复计数。默认 Rust feature 与 Linux x86_64 HIA build、物理ELF来源、F0返回及当前最终消费者资格仍是不同事实。

Rust 保留 owner、文件/数据库、锁、admission/currentness、完整编码/调用/恢复；Python generation producer 仍是固定 code+wheel 的 subprocess、JSON framing 和实际 tokenizers 引擎。当前源不是“整个 Agentd/七细胞都已变成 HIA”。

## 七、对我们 39d / c96 MEM 垂直片的影响

已实际以 Git objects 核 39d15a87b7b075578e1f837be9cbe26edb4d3055 / tree52a4c1e1ffc10b2ad22efabcde5d3fc1589cb5d6 的 12 条 Stage A 路径。它们在本 old→new 范围内全部无 delta，或两端均不存在。c96 两条仅测试新增路径来自 root 已发布及原准备清单；本地 c96 object 缺失被保留，未假装读到其 tree，也未自行 fetch。

8c14 不含 cell_parameter_reader、mem_direct_arithmetic / parameter / source_material、cell_mem_credit_parameters 及 B 两测试文件；Neuron lib 和 Sequence / artifact reader 仍是更早基线。Worker lib 本来就与 main / A 不同，且 old→new 相同。因此：
- 本段没有直接修改 A 的 12 路径，但这不是“最新 HIA 已包含 A/B”；
- 后续组合必须保留我们真实 R1 parameter/CURRENT/decoder、CJ04/CJ05 typed owner 与相应 exports，不能以 8c14 whole file 覆盖这些并声称兼容；
- 新 generation-tokenizer 的 file pin 阻断不在当前 MEM direct 固定数值 Reader 调用链上，不能据此否认 A583 / B5 的原实际资格；
- A/B 旧实际资格也不能转贴为未组合的 8c14/将来 merge 的通过。

完整逐路径 blob 表：additional-metadata-v2/OUR_39D_C96_API_PATH_COMPARISON_V1.json。

## 八、资格身份与最新 PR 正文

本次重新只读 GitHub PR 元数据确认 head 为 8c1456…；PR 的实际 base_sha 为 111491…，该“整个 PR”的 1100 commits / 6878 changed_files 和本审计 old→new 的 179 / 964 是不同区间。

PR 正文顶部仍把 0503579…称为 Current published head，后面列 73c8 / 11748 / 56898 等多轮旧资格、失败与尚未执行计划。那些原记录各有其用途，但正文不是 8c14 同树通过凭据。本审计没有打开/执行一个能证明 8c14 当前树完整 default/native/product gates 全通过的新原始任务，因此结论保持静态；尤其 producer 的当前确定不一致已经说明历史interop结果不能直接继承。

已读 production source 中同样明确保留 authority DENY_ALL、optional install、失败未知与未校准效用，不应被概括为已经完成“真实七谱系终身学习”或 RSI。

## 九、原件位置与后续最小动作

本目录统一前缀：
`/home/alex/work/cell-fcf2-hia-8667-delta-audit-20261224-v1`

- 完整树/差异：inventory-once-v2/COMPLETE_CHANGED_PATHS.jsonl、COMPLETE_DIFF_TREE_RAW.bin、trees/old.jsonl、new.jsonl、main.jsonl。
- 全179个提交/两页原文：additional-metadata-v2/COMPLETE_REMOTE_179_COMMITS_V1.json、COMPARE_PAGE_1_ORIGINAL.json、COMPARE_PAGE_2_ORIGINAL.json。
- 842版本实际导出与258diff：source-export-v1/SOURCE_EXPORT_MANIFEST.jsonl、DIFF_INDEX.jsonl。
- 主审逐文件pins、覆盖与未读项：audit-analysis-v1/READING_COVERAGE_SUMMARY_V1.json、COMPLETE_NEW_FILE_READ_PINS_V1.json、COMPLETE_DIFF_READ_PINS_V1.json、ALL_964_PATH_REVIEW_COVERAGE_V1.json。
- 确定阻断和历史比较：DETERMINISTIC_TOKENIZER_PIN_BLOCKER_V1_ZH.md、audit-analysis-v1/HISTORICAL_PRODUCER_COMPARISON_V1.json、HISTORICAL_PRODUCER_TO_CURRENT_FULL.diff。
- 未应用最小补丁：audit-analysis-v1/MINIMAL_REVIEW_ONLY_PRODUCER_PIN_FIX.diff、MINIMAL_PATCH_METADATA_V1.json。
- 七谱系原计划：SEVEN_LINEAGE_PRIORITY_ORIGINAL_1E6FA19.md。
- PR 现观测（含原正文）：PR8667_METADATA_OBSERVATION_V1.json。

后续先独立修复同树 producer pin 并按真实原输入/原时限验证 interop；无需为此更换算法、放松 producer 完整字节门或伪造生产模型身份。七谱系计划仍优先我们已经建立的真实 MEM 写读因果与实际参数候选通路，再接独立采用与未来消费。其余166个左右未全文覆盖的 focus 路径保留为明确未审范围，不以本报告免除后续具体风险审查。

本轮执行仅 Git/文件元数据、完整源读取、标准库文本/AST静态比较与报告写出；0 Cargo、0 testcase、0 HIA/native、0模型、0正式E读取、0 refs改变。
