# R2 接入原比较 owner：接口、原位恢复与生产阻断

日期：2027-01-02。源码快照固定为 `dcf5832b31b24b0d8463a5d5b29901f5515d0f44`；原全树清点仍固定在 `19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0`。[SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)记录本次36个完整源码对象、684,681字节的Git blob/SHA256核验及7个原快照同blob比较。本轮精读owner接口和相关不变量，不是36文件或全仓逐行形式证明；索引搜索也不能证明所有别名调用不存在。

相较原审计，当前CURRENT已记录19源组合原run53294976242的13命令、25精确测试与保存件接受，实际19源纳入生产；prior reference R2原run53295324661成功但51结果仍待独立接受、native接受false；ACT preparation-only原run53298011884首次queued，谱系37源与Linux时钟四源仍未获Rust执行资格。上述是此固定快照状态，不能据此推断R2评价owner已经接通；七个关键owner源blob与原审计相同。[S12]

## 1. 复用各自原 owner，不建立第二本风险账

`ProductEvaluationRunnerV1`持有`FencedFinalHoldoutOwnerV1`，先消费原计划，再让provider揭示数据；可选`BudgetedFinalHoldoutCasStoreV1`直接重放同一journal累计风险。R2应成为这些已冻结比较的派生只读证据，再由原签名评价路径识别其新证据类型。Artifact发布、评价、Selection和NextUse仍由各自原权限域处理，“原owner”不意味着把它们合并为一个全能writer。[S1][S2]

风险封装已实现且有恢复、拒绝重放和不确定提交测试源码；当前索引对BudgetedFinalHoldoutCasStoreV1及FinalHoldoutRiskPolicyV1仅返回定义、lib导出和测试，尚未建立非测试生产构造点已启用该封装的证据。不能将“可复用”写成“所有生产比较均已累计控错”。裸artifact provider合同明确允许IdempotentReplay再次调用；预算封装故意拒绝no-op CAS以防再次揭示，因此R2恢复必须读取原结果，不能重新调用evaluate/consume/release。[S1][S3]

## 2. 精确字段与可复用接口

| 原结构/位置 | 应保留字段与语义 | 本桥接边界 |
| --- | --- | --- |
| CrossFoldPlanReceiptV1，closure.rs 300–316 | plan_id、claim_scope、candidate_id、baseline_id；objective/dataset/estimand/metric_contract_digest；family_alpha_ppm、simultaneous_comparisons；final_holdout_window_id/digest；fold_count、plan_digest | 原字段按值固定，候选/基线不能互换；Python投影没有原private seal |
| HoldoutUseReceiptV1，closure.rs 467–483 | 上述共同身份、holdout_digest、registry_digest、use_digest、disposition | use与plan身份精确相等；不能凭plan名称认定已消费 |
| FinalHoldoutJournalRecordV1，holdout_journal.rs 23–29 | 从1开始的sequence、predecessor_head_digest、record_digest、plan、use_receipt | 原顺序和完整历史；同plan/window/holdout不增加第二条消费记录 |
| FinalHoldoutRiskAnchorV1，risk_budget.rs 59–65 | policy_binding、global/spent/remaining_alpha_ppm；holdout的fence_generation、record_count、state_digest | spent是原journal各plan.family_alpha_ppm之和，不另设计数器 |
| HoldoutWriterFenceV1与CAS record，fenced_holdout.rs 24–44 | owner_id、generation、lease_digest；binding、journal、state_digest | 独立原anchor；Conflict/Indeterminate回原存储对账，不换operation或计划ID重来 |
| ProductArtifactIdentityV1，artifact_product_runner.rs 31–37 | payload_digest、encoded_size_bytes、generation、runtime_digest、adapter_semantics_digest | 复用冻结的有序candidate/baseline pair，不用名称替代字节身份 |
| AuthenticatedOutcomeRecordV2，ledger/model.rs 155–177 | record/outcome/episode_id；observer及controller/credential/key/scope/epoch；observed_at、value、unit_profile_digest、support_digest；latest_observable_at、expected_delay_profile_digest；terminality、censoring_reason、correction_predecessor、finalized_at、authentication_digest | 生产身份及签名仍由原ledger验证；研究投影只核提供的字段、原head和冻结位置，未复制认证器 |
| LearningIterationRequestV1，types.rs 21–36 | operation_id、principal/agent/cell/source_run；completed_task_receipt、selected_artifact_digest、evaluation_profile、selected_bundle、envelope、budget | 超时/未知提交继续原operation；资源预算与α不是同一对象 |
| NextUse / RetainedModelNextUse，types.rs 113–130 | candidate/retained bundle、state_partition、checkpoint_digest、selection_digest、committed_step_receipt，以及cutover_receipt或task_owner_publication | 原coordinator要求同principal/agent/cell、不同source_run的真实任务；本桥接不构造这些receipt |

[S1][S2][S3][S4][S5][S6][S7]。Artifact wrapper在原estimand中按角色顺序绑定payload身份，执行前后核相同身份；其文档明确哈希相等不能证明实际推理、registry资格、数据独立性或预算执行。已有CognitiveRankArtifactHoldoutProviderV1能从冻结tabular payload生成真实预测列，但它修改的是原OPE evaluation-policy概率列，不会把OPE变成独立的有界完整净效用块。[S3][S8]

## 3. 风险映射不能改变原计划的统计含义

源码中family_alpha_ppm为1..100000，simultaneous_comparisons为1..1024。现行ope_confidence.rs用ceil(6,000,000*m/alpha_ppm)控制m个比较内分子、分母和DR的双侧区间；这个6有原协议的联合界含义。R2不能从字段名推断已获配额外额度。[S9]

只有在揭示前冻结“本family全部K个单侧R2比较及方向、阈值、费用尺度、顺序”的新协议，才可用D=ceil(1,000,000*K/family_alpha_ppm)，使K/D≤family_alpha_ppm/1,000,000。整数实现为(1_000_000*K+alpha_ppm−1)//alpha_ppm。D>2^20须拒绝该R2数值profile；不得floor、clamp、借旧holdout或退款。合成例K=2、alpha=60000得D=34、family上界1/17；floor为33会使2/33>0.06。原CAS已有累计分配时，不再启用另一个round allocator。本例历史10000加当前60000，spent70000、remaining30000不变；这些不是实际部署建议的α值。

当前IndependentEvaluationBundleV1/MetricGateV1接收candidate/base区间与support。R2输出是指定条件原假设的单侧越界，不能伪造两条区间让旧gate通过。必须由原protocol/signed evidence增加明确的类型化证据语义，再维持原保持约束、unlearning、独立Selection等条件；不能同时将同一额度用于旧gate与另一组新增R2选择而不重新计多重性。[S4]

## 4. 已完成的研究桥接与故障重放

contracts.py是原字段投影及新研究合同；replay.py只读重放，不持有CAS、provider、signer或NextUse写句柄。它按冻结SHA256载入未修改R2参考，核原anchor、完整消费历史、原计划与payload pair、全K比较、原episode和修正head，按固定位置重建区间。候选与基线各有预先固定的完整净效用值域[-1,1]；Higher方向以(candidate−baseline)/2得到R2的[-1,1]，Lower反向。Pending、Censored及尚未到达的端点仍占原位置，采用[-1,1]，不按完成顺序重排。

冻结位置还包含两个原latest_observable_at。独立审查发现旧草稿只核当前outcome自身状态，会接受Pending截止10被修正为Terminal observed11/latest11；本版加入原位置端点pin，根行与每次修正都必须匹配，两个定向拒绝例已纳入结果。截止pin与成本scope仍须由原owner在生产exporter认证，不是Python checksum授予真实性。

原ledger允许合法修正链中的已终结数值变化；这不自动成为统计下界的合法更新：旧点值可能高于修正后的真实值，旧crossing便失去原支配证明。本桥接对此返回FINALIZED_VALUE_CORRECTION_REQUIRES_INVALIDATION，撤销源返回REVOKED_SOURCE，交原owner处理失效；不偷偷保留sticky、增加样本或重置预算。Pending/Censored的完整区间收窄到原合法Terminal值，以及终结同值的元数据修正，可以原位重放。区间始终覆盖同一真实X、冻结过滤及条件原假设仍是外部统计义务。

[REPLAY_RESULT.json](REPLAY_RESULT.json)记录实际合成故障重放：32种拒绝覆盖未知提交、旧anchor、历史截断/乱序、重复holdout、预算改写/超支、payload互换、冻结方向/费用/位置变化、D域、outcome重复/外来/错误head、端点延长、撤销及终结值改变。24个固定位置中的2条延迟端点补回后，新增的是2条原修正记录，observations仍为24；最终数值状态与直接完整原前缀完全相同，精确重试全结果相等、输入未变。数值越界true时selection_eligible与next_use_verified仍false。真实Agent episode、模型更新、生产采用均0；这是研究接口回放，不是实盘任务、性能提升或生产Rust故障测试。

## 5. 生产推进的具体闭合顺序

| 优先级 | 复用与最小下一步 | 可验收证据 |
| --- | --- | --- |
| P0 原风险接线 | 在真实host原CAS构造点显式启用现有Budgeted封装，用独立campaign/protocol/current anchor恢复 | 非测试caller和实际原store重启/未知提交记录；重复请求不再次release、不退款 |
| P0 新评价合同 | 原冻结/签名评价注册R2单侧证据变体、全K方向和D映射，原区间协议保持原义 | 原signer核精确字节；生产gate识别新类型，不伪造MetricGate区间 |
| P0 同一结果与费用 | 原ledger/episode owner导出已认证修正链、固定配对顺序、冻结截止、净效用和完整费用界 | 延迟/撤销/终结值修正回原位置，无漏失败、无事后改窗；原owner闭合证据失效 |
| P1 不重复揭示的恢复 | 消费后的原结果存储保留可重放evidence，读取核当前原anchor；R2只是derived view | provider故障/进程退出后继续同计划结果；额度已花，无新holdout/新sample |
| P1 候选到新任务 | 复用artifact pair、当前registry/selection和七阶段coordinator，完成不同run真实NextUse | 内容变化、保持/撤销约束、原签名评价、Selection、commit/cutover或retained publication全部有原证据 |
| P2 统计目标 | 分开报告逐块条件null越界与截至目前平均条件效应 | 分布和过滤冻结；不将sticky解释为所有未来或当前平均持续有益 |

RetainedUseWaitV1只有等待状态；retained_selection.rs重核原签名选择、独立checkpoint/scope/registry后返回等待，可复用为无更新路径读回，但不是NextUse成功。其host readback连digest也要求留在host；本研究没有导出真实host读回。[S6][S7]

## 6. CI发现：真实owner构造更名后的闭合集漂移

被测merge引用e369c9b9的五个相关源码blob与固定快照一致。CALLERS.toml 113–126仍声明LearningArtifactOwnerHost::open及open_with_required_current_head的caller为owner_service.rs；实际service 155–165调用open_with_withdrawal_registry。新方法在owner_withdrawal_frontier_store.rs 14–28调用原open_internal，按required head恢复当前head，再恢复withdrawal frontier。精确符号匹配不会将新方法算作旧方法；不能补虚假调用来过关。[S10][S11]

修复须保持闭合规则：对全生产source index确认旧符号实际空caller集合，保留两个旧边界的零集约束；为真实withdrawal-aware路径新增边界及required inventory，核唯一原service caller与恢复markers。本子任务只给出来源及依据，未删除检查、改生产callsite或声称CI通过；总体CI修复由主任务负责。

## 源码依据

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/codex-rs/hepta-intelligence-eval/src/risk_budget.rs
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/codex-rs/hepta-intelligence-eval/src/product_runner.rs
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/codex-rs/hepta-intelligence-eval/src/artifact_product_runner.rs
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/codex-rs/hepta-intelligence-eval/src/closure.rs
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/codex-rs/hepta-learning-ledger/src/ledger.rs
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/codex-rs/hepta-agentd/src/retained_selection.rs
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/codex-rs/hepta-agentd/src/cognitive_rank_evaluation.rs
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/codex-rs/hepta-intelligence-eval/src/ope_confidence.rs
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/CALLERS.toml
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/codex-rs/hepta-learning-artifacts/src/owner_withdrawal_frontier_store.rs
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf5832b31b24b0d8463a5d5b29901f5515d0f44/research/cell_system_review_20261231/CURRENT_CELL_SYSTEM_STATUS_ZH.md
