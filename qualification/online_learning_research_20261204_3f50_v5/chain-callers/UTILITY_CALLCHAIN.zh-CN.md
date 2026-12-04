# 固定 Chain 调用链：实际计算、效用结论、结算与采用

## 结论和本次边界

固定源码为 `7f582fad85d708526a0eb406c35de3378f39e8be`，tree `c8efb89d81be2ddd04ad6d6f586ebc33e5b00d9f`，唯一父为 `efe83d0bc7b0d75c222760a248e23dec3e00f2b2`。本次保全 43 个原文件、957,326 字节，全部重新计算 SHA-256 和 Git blob，与该提交的精确条目一致。逐文件身份在 `SOURCE_INDEX.json`；“已取回全部字节”不等于每个文件都完整语义审过。

**这轮没有在所读实际路径中证实换身份重复领款、同一 release 重复领取或把无增益候选作为正分原生模型发布的漏洞。** 相关拒绝已存在，且有原始真实执行器/Node 测试定义。这里没有重跑这些测试，不把源码断言计作新增 PASS。

本次最有价值的结论是三个已有 owner/合同的精确分界：

| 路径 | 实际处理的对象 | 已有真实能力 | 不能据此推出 |
|---|---|---|---|
| Funded service task | 赞助者预先全额出资的一次任务与交付 | provider 交付、payer 接受或原 arbitrator 判决、一次结算、Node 当前分支读回 | 学习一定有收益，或新模型已被消费者采用 |
| Native integer model evolution | 固定整数模型 family、实际父模型、任务窗口、贡献、release | 加载完整模型重算分数、等价结果模型去重、正分发布、分配叶子一次领取 | HMCELL3/任意 LLM 都可进入该 family，或有限任务收益等于所有任务能力提升 |
| Node-local Cell adoption / PFT readout | 本地 operator 明确选择的完整版本 | SQLite 选择日志、冷恢复、同 writer fence 下的实际 PFT 数值调用 | 付款就是选择授权，或历史证明就是当前 FinalUse |

这些分界来自实际函数，而不是文档中的理想接线。服务费允许 `NoGain` 是原合同语义。没有建议把该合同暗改成“只有改善模型才付款”。[S1][S2][S3][S7][S8]

本轮执行范围仅为读文件、Git 元数据、两个源码目录中的有界调用搜索和本地身份计算；没有 Cargo、Rust/Python 项目测试、训练、模型推理、奖励发放、GitHub 写入或部署。原 58+29、43/96/18 等既有资格由原回执单独保存，本报告不重复借用成这些 Rust 路径的新资格。

## 1. 档案配对评估实际验证了什么

`scripts/dev_circuit_evaluation.py::paired_performance` 在两个真实保全的 cold-arm 结果上核对：父/候选模型摘要、相同 REQUEST、不同 PID、逐行任务与结果摘要、两臂有效输入 token 身份、跨 future/retention 的任务与输入唯一性。Circuit 路径还执行完整 bundle/components 声明读回、父子模型变化关系与 future 输入不进入已声明 router 训练集合的检查。这些都是现有 Stage B 实际函数；本轮没有修改它。[S1:736–841]

**回答评分不是一律独立重做。** `score_receipt` 对受支持且源码摘要相等的 `json_artifact/1`，重新解码答案并与固定参数中的目标比较；其他 verifier 返回保全的 success 与 `independent=False`。逐行 `answers_regraded` 如实保留这一区别。即使是受支持的重评，它证明的是答案与所绑定目标的关系；不证明目标来自独立真实用户、不是训练方挑选，或是未来任务分布。[S1:445–482]

配对统计重算了 future 四格计数与 retention 保持，不能任意替换总分。但是总分是相应逐行评分的聚合，不能跨过上述 verifier/目标来源边界。返回对象明确保持：

- `prospective_arrival_authenticated=False`；
- `actual_consumer_use_verified=False`；
- `production_adoption=False`；
- `learning_improvement_bonus=False`。

Circuit 路由数值读回亦明确 `historical_execution_authenticated=False`。这不是一个可直接发奖励的效用证书。[S1:821–841]

`dev_funded_owned_evaluation.py` 把预算/声明和 funded reservation 在物理执行前绑定，再调用原受控测量；`dev_evaluation_payment.py` 比较原 signed-wire 的完整正文、操作 ID 与保全的当前/历史锚点。后者没有把解析和正文一致性当作自行验签或取得支付权。真正的 native 认证、分支成员关系与支付来自下面的 Node/执行器路径。[S2][S3]

## 2. Funded service 的真实支付调用链

原 `trnm-pon-node/tests/native_task_operation_v2/circuit_evaluation.rs` 的实际集成入口调用现有 Python 评估、验证实际成本、向真实 `NativeTaskOperationStoreV2` 写成本和 complete，然后调用原 `settle_dev_output`。后者构造原 provider 的 tag4 交付操作与原 arbitrator 的 tag5 判决，经过真实 Node 区块执行，再调用原 payment record/reconcile。冷重开后继续执行 `observe_current_native_task_operation_v3`。[S4:480–596][S5:955–991]

这个 fixture 对评估费用明确使用 `NativeResourceOutcomeV1::NoGain`，同时断言实际结算、原合同/输出/支付操作绑定，以及 `learning_improvement_bonus=false`、`chainwork_awarded=0`、`actual_consumer_use_verified=false`。它是实际 Node/资金路径的已有测试定义，不是生产客户已发生交易的证据，也不把 authored key/任务控制变成独立用户。

执行器 `funded_service_v1::apply_task_command` 的原状态变更如下。[S6:297–485]

| 原动作 | 精确前置条件 | 持久结果 |
|---|---|---|
| tag2 reserve | 网络/参数/payer/nonce 推得 task ID；合同期限有效；task key 不存在；arbitrator 与 payer 不同 | 原 sponsor 余额扣除完整预算，保存完整合同 |
| tag4 delivery | 原 provider；尚无交付；原期限内；输出非零 | 保存同 task 的 output 与 receipt height |
| tag5 payment | 原 arbitrator、完整 contract digest、原 output 相等，或原 payer 接受同 output | 只从已锁定预算支付；remaining=0；status=settled；保存 resolution |
| 后续重复结算/退款 | resolution 已存在或状态/remaining 不满足原条件 | `SERVICE_CONTRACT_CLOSED`，不能再付 |

因此，同一 output 可被另一个**重新出资**的合同购买；这是另一 task/nonce 和另一笔 sponsor 扣款，不是原 payment 的重放。相同 task 的不同 claim/journal 也不能任意得到新的第一次执行：Node 还持有 task/operation 的原 owner pins，Store 的 reserve/begin/complete 有相应去重和 exact-binding 条件。[S9:362–620][S10:345–482,705–863]

原 `frozen_terms_and_actual_provider_receipt_precede_arbitration_payment` 已覆盖换 arbitrator、换 output/contract digest、未交付提前支付，以及 paid 后退款/接受再次结算拒绝。原 Node 场景还覆盖另一 journal 不能重新得到 first-execution、历史付款在分支变化后的重新观察与拒绝。这些是本次读到的原测试，**未新增运行**。[S6T:178–305][S5:178–709]

### 当前付款读回不会把历史回执直接当成当前链事实

`Node::observe_current_native_task_operation_v3` 读取实际 ready/active 状态、原完整 owner binding、journal 当前 checkpoint、delivery 原操作与 output、payment 原操作及金额/受益人，并在最后重新核 journal/owner/reconciliation/active 没有变化。它检查的是当前分支成员关系，不是从历史 receipt 字段推导 current。原测试允许完全相同的 signed receipt/payment 在新分支重新出现，也拒绝替换为另一个 signed payment 或不同 receipt。[S11:114–285][S5:994–1239]

这个返回对象仍不授目标执行授权、学习 bonus 或模型采用。支付读回和消费者使用是分开的状态机。

## 3. 原生整数模型的“有用贡献”确实已有数值门

不能把上节的 service payment 当作唯一学习相关逻辑。固定源码另有 `linear-model-evolution-dev-v5` / revision16 整数模型路径，使用实际加载的父模型和实际候选权重，重算以下关系。[S7][S8]

### 3.1 同结果模型换作者/因子基不能在同窗口再记一份更新

`model_evolution_v5::derive` 从当前父 reference 和父 artifact 读取完整模型，逐整数乘加形成候选，检查 delta/model 范围、每 operation 非零，并最终拒绝 `model == parent`。其 normalized update hash 覆盖：

```text
network, parameters, family,
actual current parent reference, parent artifact,
submission round, complete encoded resulting model
```

作者、因子分解的不同表示、allocation root 不在此 normalized key 内。随后 `admit` 使用 `linear-update-v3:<update_id>`；已有相同完整 metadata/model 时返回 `DUPLICATE_FUNCTION_UPDATE`。同时 contribution ID 自己仍绑定 author 等完整上下文。[S7:130–186,188–204,235–277]

原真实执行器测试 `native_refuses_forged_parent_hash_basis_alias_noop_and_cross_profile` 做了明确的反例控制：把因子同时取负保持结果相等、换成另一个 owner，并更换 allocation-root 输入，得到不同 contribution ID、相同 update ID，原执行器拒绝第二份。[S7T:420–556]

去重范围必须说清：原 cleanup 在 parent 或 round 变化后移除旧 `linear-update-v3` 行。因此这里是**固定父/轮次/完整结果字节**的去重，不是跨所有时期的函数等价判定。字节不同但对有限任务输出相同，也不由这个键判成同一函数；后续数值收益门负责相对任务结果。

### 3.2 评分不由训练方自由填写

`model_evidence_v3::record` 加载 candidate、parent 与配置的完整 control models，在该 submission round 选择的固定任务窗口上实际执行 `correct`，得到：

```text
strongest_correct = max(parent_correct, each_control_correct)
score = floor(SCALE * max(0, candidate_correct - strongest_correct) / rows)
```

提交者不能随意在 reveal 中提高 score/evidence：`check_reveal` 要求等于原生记录。真正 reserve release 前 `adoption` 再次重算 complete record，并比较原 retained record、digest、closed score；要求正收益的路径还检查 score>0。[S8:382–444,507–561]

这仍是有限任务上的明确目标，不等于独立未来泛化。默认记录自己声明 `exact-public-retrospective-integer-dataset-only`、prospective/independent/public_reward_eligible=false；有外部 task-window owner 时改为 `exact-owner-pinned-external-task-window-only`，没有把 owner 的签名升格成无限任务真实性。这里无须削弱真实数值门，也不能夸大它。

原 `actual_joint_router_expert_then_base_and_mask_adopt_from_real_successor_parent` 用真实 successor parent 构造第二次更新，核相对实际新父的分数；最后一个改变 mask 但任务得分没有额外改善的候选 score=0，原 release 被拒绝。它直接反驳“只要修改模型且计算正确就能得到正分发布”的过强说法。[S7T:289–417]

### 3.3 Alias、release、claim 的唯一性层次不同

`source(cfg, author)` 从已安装 policy 的静态 author→source 映射查找，未知 author 拒绝；各 context 的 source/round key 限制 intakes 和 reserved units。不能说它自动识别任意现实身份；它只执行已配置的别名归属。[S8:251–260,452–505,563–692]

tag8 还要求实际 `model:current` 等于被提交 parent、候选状态 evaluated、score 满足配置门、components root 和分配叶子精确一致。v5 必须一叶且 cid 等于该候选本身。原生 evidence/reservation 检查之后，release ID 绑定 parent/bundle/budget/root/total，release key 不得存在，再从赞助者扣 budget，并写 `model:current=release`。[S12:2236–2430]

tag9 核 maturity/deadline/status、`release.claims[cid]` 尚不存在、分配树叶子由 `cid, tx.sender, score` 组成。验证 proof 后从 remaining 支付并写 claim marker。换 sender 不能沿用原叶子；原 cid 不能对同 release 再取一次。[S12:2432–2489]

| 试图重复什么 | 实际键/绑定 | 本次确认的范围 |
|---|---|---|
| 同合同费用 | `task:<task_id>` 的完整合同/resolution/remaining | 原 escrow 一次结算 |
| 同本地执行意图 | Node task/operation pins 与 Store claim/binding | 不能用另一 journal 重新获得同 Node 的原 first-execution |
| 同结果模型更新 | normalized update：parent+round+完整模型字节 | 不依赖提交者别名或等价因子表示 |
| 同 release | parent/bundle/budget/root/total 与 release key | 不能把完全相同 release 再创建 |
| 同分配款项 | release 内 `claims[cid]`，leaf 绑定 sender | 同 release 的原贡献领取一次 |
| 任意世界中的“同一知识” | 没有这种通用语义键 | 不把上述局部去重外推为全球语义去重 |

本节只审过具体 v5 路径及共用的 tag8/tag9；固定文件里还有 v4/v6 分支，不把本轮结论冒称那些 profile 的完整独立审计。

## 4. 正确执行 proof 与已撤回后的历史事实

`cell_native_v1` 的 int257 profile 是独立的固定整数状态模型/3-action family。其 `verify_historical` 按完整 bytes 重新准备输入、核 work 并实际执行状态转移，比对 after-state/model/output/segments；live 入口另核原时间和 active parent。重复验证同一个 proof 可以再次得到同一个描述性结果，这不意味着消费一份独特贡献或再领款。[S13:391–468,538–573,630–678]

该返回对象原本就明确：

```text
current_owner_authorization_checked = false
operation_consumed = false
checkpoint_committed = false
final_use_granted = false
model_later_used = false
quality_qualified = false
work_cost_qualified = false
```

因此“模型没改但执行 proof 有效”不能直接推出学习奖励。历史执行事实可能在权限撤回后仍可描述；当前使用须在真正 effect boundary 用现有 owner 的撤回/FinalUse/resource 门判断。仅凭这个 verifier 没有 withdrawal 参数，不能称其绕过了一个它没有声称提供的当前授权。[S13:233–275][S14]

还需分开：Chain reorg 后的当前付款成员关系，由上节 Node current observation 负责；模型/数据当前使用权限，由相应实际 owner 负责；已发生服务费用是否退款或追索，由原合同状态负责。本轮没有发现一个通用“撤回后历史 proof 自动重新发奖”的入口。

## 5. 付款之后有没有实际选择/采用路径

有，而且不止 metadata：

1. `CellAdoptionOwnerV1::observe_candidate` 保存完整 TCV1/parent/evidence，但不改变 selected。
2. 原 `trnm-cell-adoption decide` CLI 读本地 operator 的原 policy、expected snapshot、明确 Adopt/Defer/Retain/Rollback，实际调用 `owner.decide`。
3. `decide_checked` 在同 SQLite immediate transaction 中核 journal/floor/CAS，写 append-only decision 和 snapshot；重试同 request 返回旧 receipt，不把 receipt.after 当新 current。
4. `with_selected_manifest_guard` 重新读取真实 selected catalog，而非让 caller 提供替代 manifest；在原 SQLite writer reservation 下调用消费函数。
5. `PftResidentSelectedReadoutV1::predict_selected` 和 `predict_selected_pft` 在该 guard 中核 family/profile、完整 candidate hash/长度、真实 model expectations，调用原 loader 与数值 prediction，并保留每次 `check_current`。cache 只存不可变 weights；每次拒绝清 cache；不缓存授权。[S15][S16][S17][S18]

普通 `verify-selected` CLI 只验证当前选择的完整缓存字节，明确 `safe_tensor_parser_executed=false`、`host_execution_attested=false`。它与上述实际数值函数应分开描述。[S16:230–300]

现有 PFT consumer 的范围也必须保留：它要求新的 PFT family/profile；`check_current` 的真实权限、资源与 FinalUse owner 由调用者持续持有。callback 本身不认证 caller，不产生权限，不保证 CPU quota，也不能撤回已复制的 bytes。[S18:210–301]

原 adoption 测试已经证明同一个完整 candidate 可被两个节点分别 Adopt/Defer；再增加 evaluation evidence 不强制 Defer 节点改选。原冷恢复测试证明历史 Adopt receipt 在后来的 Rollback 后可以读取，但不能用旧 snapshot 进入当前 consumer。这些是预期的独立本地选择语义。[S15T:101–248]

**确切未闭合项：** 所读 `funded_service`/Node-paid observation、consensus tag8 与 node-local adoption/PFT 三个入口之间，没有付款后自动调用 `decide` 或 `predict_selected` 的桥。调用搜索限定在 `trnm-pon-node/src` 与 `trnm-data-availability/src`：发现原 operator CLI、实际 library 数值入口与测试 caller；没有在这两个目录里找到由 funded paid observation 驱动这些采用入口的 production caller。这不等于“全仓没有任何调用”，也不否认 library 已有真实实现。

## 6. 最窄下一步及停止条件

本轮没有具体输入能证明上述已存在 gate 被绕过，因此**不提出移除/新增结算检查来“修复”不存在的支付漏洞**。也没有新写一份 JSON utility proof、signature wrapper 或未被任何实际 owner 调用的 reward issuer。

下一步若要闭合本项目“普通轨迹改善真实 Cell，并由 Chain 验证”的目标，应落在实际 owner 的 family/输入桥，先保留以下精确前置条件：

- 实际 Hepta candidate 必须属于要验证的数值语义。不能把 HMCELL3/Q24 64D head 改名成 int257，或把其 bytes 贴上 PFT/f64 family。维度可表示不等于舍入、参数格式、特征生成、parent/read-set 相同。
- 选定一个已有真实调用者，把同一实际输入、旧 parent、候选、当前许可/撤回 cut 与原评估目标绑定。现有 `paired_performance` 的未知 verifier 不能升级成独立 utility；已有整数 native score 不能移植为任意 LLM 的 utility。
- 成功结果由实际选择 owner 决定是否采用；使用继续走原 selected/current/resource/FinalUse 边界。服务 payment 保持服务合同，learning claim 另按已定义的实际效用合同；不把两者相互伪装。
- 现有测试可复用真实反例：同模型/不同 author 的 normalized 去重、真正无 gain 候选拒绝 release、同 task 再结算拒绝、reorg 后 original receipt/current mismatch、Rollback 后旧 selected snapshot 拒绝。新增测试应覆盖真实新增桥，而不是重复这些已有断言。

这是一项 **接口和实际调用者接线缺口**，不是本轮已证实的漏洞。最小可执行候选必须先指定上述现存 owner/数值 family 与 source binding；在此之前，单加 digest、声明或奖励字段没有闭合效用。父任务正在推进的真实 Hepta training owner 可作为下一条上游来源，但本报告没有假称它已与本 Chain 提交集成。

## 7. 主要来源索引与阅读范围

下面均相对 `source/`。完整43件 SHA/size/mode/blob 见 `SOURCE_INDEX.json`；本表行号只帮助复核，身份由完整 blob 固定。

| ID | 实际路径 | 本轮语义阅读重点 |
|---|---|---|
| S1 | scripts/dev_circuit_evaluation.py | score_receipt 445–482、paired_performance 736–841、verify 842–980 |
| S2 | scripts/dev_funded_owned_evaluation.py | 原 contract binding、预执行冻结、measure_funded 243–360 |
| S3 | scripts/dev_evaluation_payment.py | 全部正文比较与 authority=false |
| S4 | trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/circuit_evaluation.rs | 原实际评估/NoGain/支付/冷当前读回 480–596 |
| S5 | trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2.rs | 原 actual Node fixture、settle_dev_output 955–991；其余已读关键块及测试名，非全文重审 |
| S6 / S6T | trillionnium/crates/trnm-mvcc-fee/src/pon_executor/funded_service_v1.rs 及 funded_service_v1/tests.rs | 全 apply_task_command；原支付拒绝测试178–305 |
| S7 / S7T | trillionnium/crates/trnm-mvcc-fee/src/model_evolution_v5.rs 及 tests/model_evolution_v5.rs | derive/admit/cleanup/current；真实 successor、alias、noop/cross-profile测试289–556 |
| S8 | trillionnium/crates/trnm-mvcc-fee/src/model_evidence_v3.rs | source mapping、record/check_reveal/adoption/reserve_release |
| S9 | trillionnium/crates/trnm-pon-node/src/store/task_operation_v2.rs | owner pins、第一次执行与 delivery 362–620 |
| S10 | trillionnium/crates/trnm-service-settlement/src/native_budget/task_operation_v2.rs | 状态 apply 与 reserve/begin/complete/payment 345–482、705–863 |
| S11 | trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation.rs | 完整 current observer 核心114–285 |
| S12 | trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs | tag23/24/6 admission；tag8/9完整状态门；不是161,926B全文审计 |
| S13 | trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs | admission、historical/live verifier、返回边界 |
| S14 | trillionnium/crates/trnm-pon-node/src/cell_native_cli.rs | 真实 prove/verify CLI60–143 |
| S15 / S15T | trillionnium/crates/trnm-data-availability/src/cell/adoption/store.rs 及 adoption/tests.rs | observe/decide/selected guard；真实两节点、冷receipt、rollback控制 |
| S16 | trillionnium/crates/trnm-data-availability/src/bin/trnm-cell-adoption.rs | 实际decide169–192、verify230–300 |
| S17 | trillionnium/crates/trnm-data-availability/src/cell/residency/version.rs | with_selected/with_local108–180；原额外selection gate |
| S18 | trillionnium/crates/trnm-pon-node/src/pft_selected_readout_v1.rs | 完整数值两入口、cache及权限边界 |
| S19 | trillionnium/crates/trnm-pon-node/src/pft_selected_inspection_v1.rs | 完整实际owner metadata inspection；不预测/不授权 |
| S20 | trillionnium/crates/trnm-data-availability/src/cell/adoption_boundary.rs | 原 immutable execution/model-data boundary |

额外取回但未在本轮全文审的 docs、types、work/source helpers、business-economics/adoption-readback 脚本，不作为额外“完整审计文件数”使用。此前完整树和原 Python gate 的真实结果单独保全；本轮不重新读取4GB内容。

`READ_ONLY_JOB_FINAL_STATUS.json` 保留了本轮只读 metadata/search job 的状态读回；部分状态查询遇到 SSH255，原成功取得的 stdout/固定body身份未因此改写，亦不把查询失败写成项目测试失败。没有任何未知写入或奖励行为。

