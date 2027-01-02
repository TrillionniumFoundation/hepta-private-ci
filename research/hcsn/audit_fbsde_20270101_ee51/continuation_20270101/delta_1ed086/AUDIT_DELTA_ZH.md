# HCSN／关联 Cell、NDU 并发增量补审

## 固定范围与结论

本补审从本轮开始提交 `7e675161a3c9c8c3b7985389c7c63d41de622323` 到取样时 main 的 `1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf`，不延伸到之后的新提交。它补上本轮数值与消费实验进行期间的其他并发研究进展，不能把较早审计的范围改写为“此后所有 main 文件均已逐行审完”。

两端相差 **70 个提交、378 个变化路径：377 新增、1 修改、0 删除**。GitHub compare 只返回 300 个文件，因此没有用这份截断列表当全量清单。完整路径差分来自 **50 个非截断提交树响应**：相同子树按 Git tree 身份复用，变化子树逐层下降，新子树完整枚举。变化分布为 .github 4、research 220、tools 154。

其中 **111 个本轮己方路径**归入已有专项证据，不在本补审重复审读；这也不是声称这 111 个路径全部为已逐行审读的源码。另 **267 个并发路径完成元数据覆盖**；选择 **18 份规范入口全文审阅，168,903 字节**，逐件核对长度、Git blob 与 SHA256。CURRENT_CELL_SYSTEM_STATUS 只读了本次新增的 **13 行 patch**，没有把整个 76,709 字节总表算作重新全文审读。并发路径中剩余 **248 个只作元数据审查**。

没有重新跑旧资格、神经模型、native 或新的科学实验。规范报告的实际执行声明与本代理独立读回原始实验文件是不同证据层；本次主要完成前者的有限语义审阅及后者的精确来源定位。

## 并发分支进度

| 分支 | 变化路径 | 本次正文范围 | 最新可支持结论与仍开边界 |
|---|---:|---|---|
| LocalAttempt、Rust CI 与归档 | 44 | 3 份全文 | 独立契约后来确实经过 Rust 1.96 的 10 项测试及 44 条冻结 wire（8 接受、36 拒绝）；原 ZIP 后来已另外持久保存。生产 owner 的真实阶段绑定、持久 sidecar、全成本和冷恢复接入未闭合。 |
| 二值保持与窄域 HIA | 22 | 2 份全文＋总表 13 行增量 | 逐标签数学概率保持、精确 binary64 投影和窄域整数参考有结果；一般参考 R1 7,072 例与窄域 5,011 行不等于业务样本。窄域正式 HIA／VM／native／模型／owner 调用仍为 0。 |
| Temporal Q61 log-τ | 31 | 2 份全文 | version 4 固定内核实际构建及 native 验证：主 4,697 调用＋10 独立观察器调用。固定 τ shadow 响应、机器数值与历史前缀已有证据；新 τ 的前缀重建、生产 checkpoint、真实成本及下一任务采用另开。 |
| 失败构权、有限轨迹、Workflow | 96 | 4 份全文 | 5,184 个有限赋值中 8 个可行，唯一最小 L1=4；随后有真实既有 Session 的合成组合消费。后继有限 Workflow owner 22 项集成测试通过，补上共享提案预算、期限和 UNRESOLVED 保留，但没有跨进程账本或现实动作真值认证。 |
| 解析语音读出 ROG 包装 | 12 | 1 份全文 | 来源、资源、单次执行及原件/公开投影包装已准备；该固定入口仍明确未派发 staging/science，不能继承为语音质量通过。 |
| Cell／global NDU 接口 | 7 | 1 份全文 | 新 binder 的 20 组元数据功能检查通过，但只是 DENY_ALL advisory。现役 Cell 仍按 activation_q24 选择，真实 global NDU 消费没有闭合。 |
| R5 包装、非链式目录与时钟映射 | 26 | 4 份全文 | 包装投影与有限代数有进展；同费用精确排序、原价格下的历史费用支配、unscaled/native scalar 映射均需保留其适用条件。包装稿仍不构成 R5 新科学运行结果。 |
| 安全组合研究 store | 29 | 1 份全文 | README 报告 56 项机械检查和冷消费，成功事务使用 test_only，scientific_adoption=false；未成为生产或真实科学采用。其所引机械 RESULT 路径不在本 head 的完整新增目录树内。 |

### 1. 不能继续保留为“尚待资格”的历史状态

LocalAttempt 原契约里的 Rust 未编译、未运行措辞属于冻结时事实。后继 [CI README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/research/cell_system_review_20261231/local_attempt_ci_execution_r1/README_ZH.md)明确记录实际编译、测试与 44 条同一冻结向量；不能仍把这一独立参考内核写成完全未运行。也不能把这次相同向量的 Rust 执行再当新增独立科学样本。

同一 README 曾记录尚未收到 Library ID；后继 [PERSISTENCE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/research/cell_system_review_20261231/local_attempt_ci_execution_r1/PERSISTENCE_ZH.md)保留旧原字节并补上真实 ZIP 持久保存状态。正确做法是链接后继证据，不回写历史清单或伪造原文件。

权重修复 README 的共享预算、pending 期限下一步，也被后继 [Workflow owner 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/research/hcsn/stem_weight_programming_20270101/trace_repair_r2/workflow_owner_v1/RESULT_AND_LIMITS_ZH.md)部分关闭：一次冻结集成 22/22 通过，原 Session、模型和运行依赖没有更换。它仍只计发布 proposal，不能把该预算当物理派发次数或完整费用；没有 poll/API 调用也不会自行醒来。

### 2. 有实际进展，但不能升级其能力范围

[Q61 native README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/research/cell_system_review_20261231/temporal_logtau_hia_q61_r1/README.md)与其独立读回稿清楚保留了第一次 compiler source 缺失失败和后续新身份执行。4,697＋10 是 kernel 调用，不含另 4 次 native compiler 构建调用，也不是用户任务数。量化程序的 log-τ shadow 响应不能冒充量化程序的经典导数，更不能迁移旧 τ 状态到新 τ。

[局部编辑结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/research/hcsn/stem_weight_programming_20270101/trace_repair_r2/independent/RESULT_AND_LIMITS_ZH.md)显示父/子在每臂 54 个合成两阶段工作流上完成数为 6/16，尝试数为 72/132。预算 2 时没有增加完成却多付 12 次尝试。只算单位完成收益和尝试费的差值为 (10−60c)/54，严格正值要求 c<1/6；编辑、资格、观察及全收费尚未计入。不能把单步最小编辑或合成完成增量直接写成全局 NDU 优势。

[输出保持规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/research/cell_system_review_20261231/retention_projection_r0/RETENTION_AND_HIA_STAGE_ZH.md)保护数学补数，而 safe_binary_blend 另有浮点补数合同，边界和计数不能互换。父预测已等于真实条件分布时，任一不同预测没有普遍严格改进保证；多次更新的退化预算必须累加。

### 3. 真正的生产消费和目标等价仍是 blocker

[Cell/global NDU 审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/research/ndu_portfolio_continuation_20261229/cell_global_ndu_interface_20270101/AUDIT_ZH.md)明确指出，现役 Cell 的 objective/NDU digest 参与身份绑定，却没有因此成为终值 law、费用或数值评分。新 advisory binder 没有改 selected_candidate，返回 policy_activation_authorized=false。它提出的七类版本化接线——政策证据、decision、definition/request、admission、owner、journal、codec——仍需真正的持久 intent／solve／commit／recovery 资格。

该报告引用的原代码基线为 00b776c041b6861273df65d41462869a76b9d17e。本补审另核实：该基线与当前固定 head 的 codex-rs tree 均为 bc6bfdf1f5be91ebd688dc77a025228402d74afb，hia tree 均为 445da6417c0aa449508b956944a9665ee89d77e6，CALLERS.toml blob 均为 4154e83e7fe9020b5e9b48be635e036b70dcc007。这是跨 head 字节身份映射，不是重新全文读完所引 166 份 Rust 源的声明。

[时钟与目标映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/theory/UNSCALED_NATIVE_CLOCK_EQUIVALENCE_ZH.md)给出具体 scalar 适配：非零风险偏好、固定 utility 单位下，native 的计算步参数须取 1，ρ/λ/rate 分别映射为 hρ/hλ/−hc，同时保留原物理 h、原层数、概率及逐 mark 净 atom。错把计算参数设成物理 h 会改变风险泛函和连续极限，不能算成方法提高了目标值。逐 mark 费用的方差/协方差、graph 共享 profile、count/tick/区间域与 profile/clock 总导数仍需独立实现和资格。

[非链式费用支配](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/theory/NONCHAIN_GENERATOR_COST_AND_PARETO_ZH.md)以 119 个已用 validation 窗口作只读精确运算。在明确的新 owner/cadence 条件和原价格下，12 个前缀支配下界支持廉价 copy/MLP，而非 HCSN 普遍获胜。这不是新 holdout，也不是已实现的新 route。[同费用精确选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/theory/NONCHAIN_COMMON_COST_EXACT_SELECTION_ZH.md)则展示无需重构整个系统即可减少重复 H 根的特殊结构，但要求每槽费用、信息次序和 clock 一致；只比总费用不够。

这些增量支持按明确目标升级数值子问题，要求新方法实测赚回完整成本。它们不支持把“存在解析解的耦合 FBSDE”直接当成整个 HCSN 端到端增益或 owner 接入已经成立。

### 4. 包装准备、原件位置和仍未观察到的执行

两份 [语音包装稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/research/ndu_portfolio_continuation_20261229/analytic_speech_readout_20270101/rog_first_execution_wrapper_20270101/WRAPPER_REVIEW_ZH.md)与 [R5 包装稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/implementation_r5/rog_first_execution_wrapper_20270101/WRAPPER_REVIEW_ZH.md)在此 head 均明确保留未派发、未科学执行状态。执行导向的 commit 标题、supervisor 源码和 22 个发布投影用例不能替代新模型运行原件；27 根等数字在该稿中是成功读回的要求，不能补成已实测。若别处已有外部执行，需另行提交对应原件身份，本补审没有从标题推定。

[组合 store README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ed086d0fc7a21b2e63ea0dde5b4f4e40136d7bf/tools/hcsn/composite_research_store_20270101/README_ZH.md)报告 56 项机械检查，但完整新增子树 1ef02b88891606b9a2634854be2a2182219348a2 只有 29 个文件，未包含其引用的 mechanical_results_v1/MECHANICAL_RESULTS.json。这里明确记录为 **此 Git head 的证据位置缺口**；不能断言私有归档已丢失，也不能把 README 数字当作本次独立原件读回。测试采用仍明确非科学采用，原 NoUpdate 保留。

## 机器产物与覆盖边界

- BASE_HEAD.json：两端、方法、覆盖计数与跨 head 核心树映射。
- COMPLETE_CHANGED_PATHS.json：全部 378 路径的两端 blob/size/status 和己方排除标记。
- TREE_READ_RECEIPTS.json、TREE_RESPONSES.json：构成完整差分的 50 份树读据与返回元数据。
- OWN_TASK_EXCLUSIONS.json：111 条归属采用的明确前缀和独立路径规则。
- READSET.json：18 份全文读据的 path/head/blob/SHA256/bytes/语义范围；sources/ 保留本地原文副本。
- CURRENT_STATUS_PATCH.json：唯一修改的状态总表新增 13 行，明确不是全表重读。
- NOTES.json、COMPOSITE_EVIDENCE_LOCATION.json：分支进度、限制和机械 RESULT 路径检查。

本补件不改变初始 41 仓查询、原 207 模块及 57 研究目录的既有覆盖口径，也不将不同 head、不同阅读深度或不同科学资格直接相加。后续 main 前进须用新固定提交追加增量。
