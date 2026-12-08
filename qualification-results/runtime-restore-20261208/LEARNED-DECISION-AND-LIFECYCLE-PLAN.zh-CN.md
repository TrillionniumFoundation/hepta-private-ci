# 新单头真正影响软件动作：接口审计与待实现的封闭研究协议

状态：源码审计与设计，2026-12-08；没有新任务、模型 forward、训练、随机抽样或正式采用。审计基于 `5e507a5458cda6b4b5368f933c6a4c1ca7440e94`；父线的实际编译／普通入口结果另行记账。下述规则不能依据已经返回的 NEXT 结果选取或调整。

## 1. 当前真实调用图与缺口

| 路径 | 真实入口／源文件 | 当前行为及边界 |
| --- | --- | --- |
| 新单头数值 | `research_readout_cold.rs`、`research_readout_ranking.rs` | 真正读取完整 Artifact、原 Dataset/Memory、完整 1024 维特征；`rank_current` 在独立 ModelUse 下产生未校准排序提案。尚未驱动 Decision。 |
| 新 source session | `research_readout_session_shadow.rs`、`research_readout_prediction_sources.rs` | 有实际新签名／Replay 版本及 live scope；现有公开消费方法走 `NumericalUse::Shadow`。不能把此权限事后解释为决策使用。 |
| 普通 NEXT | `research_frozen_program_entry.rs` → `registered_verification_controller.rs` | shadow 结果被完整记录，随后仍执行固定 `program.left`。 |
| 固定 Decision | `registered_verification_plan.rs`、`registered_fixed_decision.rs`、`file_registered_generator.rs` | 预冻结固定 left，完整候选 left/right/abstain，实际所选 propensity=1；真实 Generator 只接受该 exact payload。 |
| 固定 effect | `research_fixed_program_effect.rs` | 原 Decision ACK、Generator、当前根、精确 left 请求及新独立 FinalUse grant 全部核验。把请求改成 right 会被拒绝。 |
| 旧 prospective | `prospective_behavior_decision.rs`、`prospective_behavior_prepared.rs` | 真正行为是 `.5/.5/0`，由原 `os.urandom` 取位；candidate policy 只用于 OPE。传入新 π 不会改变其行为 μ。 |
| 原始 Outcome | `registered_outcome_origin.rs`、`registered_software_outcome.rs` | 原独立 Observer 绑定真正执行的请求、Decision、程序返回及 ACK；不是读取模型预测当标签。 |
| 旧正式 selected policy | `bounded_execution_selected.rs` → `bounded_execution_policy.rs` → `registered_software_action.rs` | 需要原 selected calibration/独立确认/host replay。schema 明确绑定旧双头、原 checkpoint 和固定 raw rule；新单头不能填同名 PASS 文件借道。 |
| 正式 self-evolution selection | `self_evolution_selection.rs`、`self_evolution_selection_millis.rs`、`file_self_evolution_selector.rs` | 真实 native Dataset、预冻 cross-fold/final-holdout、独立未来窗口、完整 metric roles、Generator/Evaluator/Observer/Selector 分离及当前签名。其输出仍是 DENY_ALL，不代替 ModelUse 或 FinalUse。 |

所以即使五条普通 CLI 全部通过，也只能关闭一次真实更新、发布、冷读和下一任务数值读取的工程接缝。真正动作影响、正式采用、系统净收益和递归改进仍是独立未闭项。gen3 全参数传承不会自动关闭这些项。

## 2. 新的有限研究行为规则

定义独立 `hepta.fresh-readout.registered-software-research-decision.v1`。它只在显式研究任务目录和原有限程序执行器内使用；`qualified_risk=null`、`selection_qualified=false`、`adoption=NO_ADOPTION` 始终保留。

完整动作顺序固定为 `[program.left, program.right, abstain]`。每个 program 的分数来自本次实际新 readout 在完整特征上的未校准 sigmoid；先按较低分数排序，同分按原完整公开 evidence SHA、再 candidate ID 排序。不能读取 hidden tests、expected outputs、实际 Outcome、旧训练标签或事后成功信息。参数、规则源码、模型／basis／公开请求、执行协议及所有预算须在本次 feature/随机数/Outcome 产生前冻结。

为使真实行为概率确实依赖新 head，又保留两程序的正支持，规则参数使用一个预冻结整数 `b`；Q32 总质量为 `2^32`。winner 质量 `2^32-b`，另一程序 `b`，abstain 为 0。规则族初稿要求 `0 < b < 2^31`；父线随后在新 NEXT 结果前明确选定 `b=2^30`，本源码 profile 固定为 `.75/.25/0`，不提供运行时 b/epsilon 覆盖。整数算法完全确定，无浮点概率舍入；对行为有支持的目标动作 `π/μ≤4`，不包括 abstain 正目标质量。

实际抽样从一个新 create-only intent 后取得四个真实 OS 随机字节，按 little-endian 得到 `u32`；按固定动作顺序的 Q32 累积区间选程序。保留完整随机原字节、完整 μ、阈值、所选概率、policy/score/request digest、实际时间和原操作身份。实际事件有 μ，不把 target π 冒充 μ；当目标策略给 abstain 正质量时，因该行为无支持必须 HOLD。无效来源或数值拒绝发生在抽样／effect 前，完整拒绝和成本仍进账，不从评价样本中静默删去。

这项设计不保证某个新任务一定改为 right；它保证改变真实分数排序能改变行为分布。真实一轮恰好仍选 left 必须照录，禁止换 seed、追加任务或改 tie 来寻找一次改动。程序执行和独立标签只发生在被实际选中的动作上；不补造另一程序的 Y。

## 3. 新 ModelUse 精确作用域

决策数值使用采用新的封闭 binding：

```
operation_class = cell.fresh-readout.single-head.research-decision-ModelUse.v1
destination_id  = hepta.agentd.registered-software.research-learned-decision.v1
payload_sha256  = 实际完整已发布 readout Artifact payload SHA
```

`scope_sha256` 对以下逐长度编码的完整结构承诺：实际 namespace pin／consumer／workspace；完整叶与全祖先 manifest digests／native Dataset union／固定 basis；当前实际 source-session 原签名 bytes+signature、完整实际 Replay policy 身份和 revision；这一次预冻行为协议／预算／目标／run／公开请求；完整实际 features source 和每个 activation 身份；规则和数值消费者源码。

只能从实际 cold owner、实际 opaque issued source session、同一 Memory registry、实际 features 和已经冻结的协议生成该 binding。外部 JSON 描述、原 source-session 签名、旧 shadow/ranking ModelUse 或普通 hash 不能构造“已准入”类型。独立新 lease 在真实 registry create-only 发行，原 put/dispatch 回执与失败均完整保存；旧 grant 不改名、不加长、不重用。

数值实际入口仍持 live Memory 与 learning writer 的原 current cut；ModelUse 实际入点后再取 protected time，检查原 source/session、全部 ancestor、当前 namespace 及 ModelUse 的绝对窗口，再做 dot。返回的标量、计数和成本先保留，之后拒绝也不抹除。此为有界 consumer-entry 核验，不宣称计算全程权限不可撤销。

## 4. 最小源码阶段与反例

每阶段独立提交、少于 500 改动行；在父线冻结的 native epoch 做真实项目门禁，测试后才 fix/fmt。这里尚未登记或执行新的科学任务。

| 阶段 | 计划源码与接缝 | 必须能够证伪的反例 |
| --- | --- | --- |
| L1 规则／预冻协议 | 新 `research_readout_behavior.rs` 和独立 tests；完整候选／整数质量／tie／policy digest，无权限构造 | 换顺序、缺 program、NaN、把未校准分数填成 risk、改源码／任一公开输入；abstain 固定保留，b 无外部覆盖；阈值两侧的原 u32 必须正确 |
| L2 实际 ModelUse | 新封闭 decision source/binding/lease 模块；扩展 cold 的独立 `Decision` 数值模式，使用 actual issued session | 原 shadow/ranking lease、另 namespace/consumer、同 payload 但改 policy/session revision/feature 必拒；ModelUse 等待期间 source 到期／撤回导致 0 dot；已返回 scalar 后撤回仍保留 |
| L3 原 Generator／Decision | 新闭合研究计划、签名 producer 及 create-only 原随机 journal；不放宽固定 left producer | caller selected ID/概率不能代替实际抽样；μ 与原 u32 不符、旧 draw 换新 run、partial/UNKNOWN 后重抽、旧签名换 payload、未 ACK Decision 均拒 |
| L4 effect／Outcome | 独立 `ResearchLearnedDecision` execution basis 和 origin；复用原 staged actor、FinalUse fence、真实 Observer+ACK/接收路径 | 固定 left grant用于 right、新域借旧 qualification、原 Decision 撤回、current source失效、ACK-loss 后自动执行第二次、预测充当 Outcome 均拒 |
| L5 标签来源 | 新软件研究 Outcome typed profile；保留旧 `fresh_goal_error_authentication` 的 fixed-left/μ=1 contract | 旧 parser不能被放宽成任意来源；实际 right/非μ1须由新原 Decision/μ/draw/Observer join认证；无执行/UNKNOWN 不能造 goal-error 标签 |
| L6 普通入口 | 独立 CLI schema，先完整前置 I/O／runtime pin，再产生短时新凭证；原实际结果逐阶段写入 | 不用 ignored test当生产入口；shadow-only输入拒绝；前置成本不吃新签名窗口；任何 partial保留且不自动重试；完整冷恢复再验当前来源 |

L2 的数值消费与 L4 的执行消费是两次实际使用边界。排名被记录后若 Replay、ModelUse、Dataset/Artifact 被撤回，不能仅凭旧 scalar 导出实际新 effect。L4 必须在 effect前再次核同一个真正当前 source/session及新 ModelUse，并以闭合原件绑定该 Decision；不把历史分数的存在等同当前权限。

独立只读复审进一步定位：`registered_outcome_reception_join.rs` 的事实 join 本身可表达 right，但严格只有三件完整 source/citation；新 policy/draw 不能偷偷作为第四件加入旧 schema。`fresh_goal_error_program.rs` 拒绝非 left，`fresh_goal_error_original.rs` 只接受旧 independent-verification origin 和裸 features，authentication 要求 fixed support 与 μ=1。因此 L5 需新的闭合 semantic-source 容器／decoder，把完整 features、selection、μ/draw 一起纳入原 Observer 关系签名；旧三件来源和旧训练原件保持原字节，不把新容器伪装成原 `FrozenSoftwareFeatures`。

## 5. 独立资格和匹配对照仍需什么

正式采用保持现有 signed V4 时域、Dataset/current/revocation、独立 Selector 和 activation 门，不接受以上研究结果作为可反序列化的资格 token。新 single-head 需要自己的完整 calibration/selected-policy schema，真实独立来源的预冻结 evaluation；旧双头 qualification 不能沿用。原 `from_selected_reports` 的 MEASUREMENTS_PASS 必须来自其实际原件和测量过程，写同名字段不构成资格。

后续科学协议必须预先固定：TRAIN/DEV/最终确认隔离、任务族及公开信息、每策略可用反馈、普通自适应／冻结系统／新系统的同底座同总预算、失败及前置／训练／搜索／恢复／验证的全成本、主要收益与旧能力／校准／成本约束、绝对门和差值门、最后 holdout 的使用规则。已有未来窗口和 fold 字段不能证明实际独立性。一个训练样本、BCE下降或下一任务换了程序都不够签“优越”。

正式选择 `prepare_self_evolution_selection_v2_unix_millis` 仍要求真正 native evaluation Dataset，原冻结 metric roles 及其所有实际指标证据；`FileSelfEvolutionSelectorV2` 只签它的 opaque prepared 输入。随后还需要与该选择精确绑定的模型使用／执行 activation。不能从本研究 profile 的 `NO_ADOPTION` 逆推出正式选择通过。

## 6. 与跨会话生命周期合并的架构判断

见同目录 `CONTINUAL-LIFECYCLE-BLOCKERS.zh-CN.md`。当前可使用时间受 namespace root／activation、Memory authority、source session/Replay、manifest、实际 ModelUse 等共同最早到期约束；多发布 generation 不改变最早原期限。原 Recorded 类型仍持旧 activation window/credential，不能只换外围 session 就跨越原 authority 到期。

需要把持久证据和现时权限分层：不可变原 payload、历史 signed distribution、原 Observer/Generator/ACK、完整参数传承及 Dataset union永久保持；由明确正式 owner succession/ceremony 形成当前 authority；对同一原历史来源另签当前可用性与撤回闭包的证明，再分别给 bounded Replay/ModelUse/Update/FinalUse。当前 Dataset receipt把 producer凭证也纳入摘要，不能改其期限但沿用原 D1 digest；必须另立 current-support attestation，而非篡改旧 receipt。

此分层尚未实现。任何 terminal withdrawal/tombstone、未知新 root、丢失 CURRENT independent floor、旧来源不可验证均继续 HOLD。应用层分角色与同 UID 的 FD fence不宣称 OS强隔离或科学独立性。阶段 A 尚未关闭，B 至 E 更不能由新增代数或新接口名字替代。
