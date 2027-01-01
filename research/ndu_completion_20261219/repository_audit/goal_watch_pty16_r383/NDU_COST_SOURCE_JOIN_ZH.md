# 目标 token 账本与 NDU/共享 encoder/Cell 费用接合

## 1. 已有可复用接口与当前闭合范围

固定当前源码 b6f389a4f765fa3265dd72920c5fb3b3480e3497。12 个 ext/goal 源与固定 85f 全部 Git OID/size 相同，全文 104,933 B /3,002 行。本批新增只这12项；下面 Hepta/Cell/support 重读均0新增信用。

GoalAccountingState → GoalRuntimeHandle::account_active_goal_progress → StateRuntime.thread_goals().account_thread_goal_usage 是实际 token/秒累计链。GoalExtension 安装 thread/turn/tool/token contributor，运行时继续执行走 Core admission/fence。它有价值，但不提供 NDU 物理费用、输入联合 law、价值梯度、神经参数采用或训练 owner。goal Cargo 无直接 hepta-neuron/hepta-ndu 依赖；不能由此单独推出整个进程不存在间接依赖。

## 2. 神经元实际算序，不把 digest 当控制器

shared_encoder.rs::encode_for_cells 先核 request/cell 集合，调用 D::encode 一次，再校验输出，并以 Arc<[i64]> 给所有已接纳 Cell 共用。一次调用的共用不等于跨重试 exactly-once。输入已经是 Q24 向量，原始文本/图像/音频字节如何映射、损失信息与质量仍由具体 driver/事实 owner 负责。

CellPopulationRunV1::step（127–151）→ enter_cell_step → prepare_cell_step/prepare_from_snapshot（cell.rs117–123实际encoder）→ infer_cell_with_clock → decide_cell → commit_cell_step。完全完成的同operation重放返回已保存receipt，不编码或推理；未决推理只读恢复。

CellStepInputV1 中 objective_digest/ndu_snapshot_digest 是绑定字段。decide_cell 211–264 调用原 kernel、校准、比较硬资源上限，合法候选按 activation 的正最大值/规范顺序选取，超限或校准拒绝取 abstain。该路径没有调用本批读取的 InformationPreSpend/Bellman 风险求解；不能把非零 ndu_snapshot_digest 等同已求得 NDU 最优控制。CellPopulation 文件首部明确不会构造 control port，也不会激活普通 Agentd。

## 3. 已有完整费用门，不能另造免费 fallback

information_action.rs 已提供单轴、同上下文的 information_pre_spend_v1，以及 reserve_phase/observe/observed_total。Unknown 单位、normalization、price/evidence 拒绝；相同 owner+intent 已收费返回 UnknownAlreadyCharged；phase 重复拒绝，超支保留而不裁剪。它明确只是内存状态转换，不是 durable journal、价格估计器、图验证器或执行权限。

CellExecutionCostV1 已报告 model_latency_micros、queue_age_micros、resident/transient/checkpoint bytes、consumed/truncated bytes。infer_cell_with_clock 在原 admission 前后采样 host queue，实际 native 之后保存原测量；recover 保留同 request、未知测量不置零、晚到仍记成本并 abstain。这比泛称‘所有费用都没接’更准确。

但上述 Cell receipt 不包含 shared-encoder forward/原始模态解码/规划/训练/验证/逆运算的独立成本，model 延迟也不能代表这些阶段总成本。encode 在 model admission 之前已发生；恢复 prepare_from_snapshot 也会重新调用传入 encoder，不能因 model 不重派就把所有恢复工作称零费用。Goal token/整秒 elapsed 不能无 price/单位 manifest 转为同一个 utility fee。

## 4. 最小可执行闭合方案（设计，未实现/未运行）

先在真实 effect/adoption owner 的一个固定操作入口接合，保留现有 Cell、inference.control 和 registry 权限规则；不要把 ext/goal 提示工具变成授权器。

A. 冻结已有 InformationContextV1 的 owner epoch、intent、模型/θ、公共信息、目标、数值 profile；认证已有单轴 UtilityProfile 和成本/单位/价格/normalization manifest。缺字段直接用既有 Unknown→Abstain，不填0、不拿后付 planner 结果充当前先验净收益。
B. 对 decode/shared-encode、plan、validate、execute、inverse 等真实阶段，在原 owner 同一持久序列内写入 reserve_phase 对应记录，写成功再调用实际 backend。InformationPhaseV1 当前是 Build/Plan/Validate/Execute/Inverse/Lookup；某实际阶段如何归类须固定同一manifest，不能靠换phase使同一次费用重复或漏记。一次共享 encoder 的费用计一次，并把同一 feature/request 引用分给所有 Cell；不能每cell虚报独立forward。
C. 继续原 CellPopulationRunV1/CellStateOwnerV1 admission→clock→control→commit；最终用原实际 receipts 封 observe。backend错误、未知输出、测量持久化失败保留 pending/Unknown 和原reservation，不能免费重发或退款。Goal累计可作为额外可观测量，不取代上述durable阶段账。
D. NDU接纳必须使用同law、同状态、相同费用位置的真实递归目标；information_backup_v1 是原权重的线性Q64 backup，不是 scaled-sqrt NDU，不能把它改名替代。神经权重依然由已有 host artifacts/adoption owner 验证新版本，CellPopulation 固定表只在新run中采用，不在每步偷偷改参数。
E. 有辨别力的后续资格应通过真实wrapper/owner接口证明：未持久reservation不调用driver；一次共享encode多cell只1F；已完成重放0F；native失败+cost-write失败保留两错及pending；unknown价格拒绝；owner/context/θ不匹配拒绝；晚到保留实费且abstain。先纯stub元数据，再由Root冻结实际资源与原正常门。此批0测试，未实现任何新接口。

## 5. 可独立最窄修复的确定错误保留缺口

cell_inference.rs::infer_cell_with_clock 第124行先得到 control.execute_feature_view(&request) 的 Result；第125–138行保存host_queue、读取pending并核身份时直接 ?/return；直到140行才消费原native Result。因此若真实native已返回 Err(E_native)，随后 record_host_queue_age 返回 Err(E_store)，函数只返回E_store，原E_native被丢弃；pending查询/身份错误也有相同优先级问题。当前main b6f 与研究5ca 两份完整源码各自已回读，不能声称全文相同：main 已引入 typed K:CellKernelV1 及 require_writable/PartitionFenced，研究版仍 Sparse 具体类型。研究版 cell_inference.rs123–139 与main124–140的 native-result→cost-write/pending→consume-result 这一块逐字相同，故该局部错误覆盖顺序在两者都存在；完整差异另封保存。

这是确定源码执行次序的诊断保留缺口，不声称已运行故障/线上事故。成本未保存时继续 fail-closed、原admission保留的语义是正确的，不能为了保首错跳过该成本写或派第二次模型。

可实施的最小后继：保留原native Result，并完整执行一次既有成本保存/待决核验；仅两者同时失败时返回同时持有原 NeuronModelError 与原 CellExecutionError 的 typed compound variant。单错和成功返回不变，所有错误仍保留未决且不产生可提交 InferredCellStep。公共enum变更须全文核真实匹配/codec/测试调用，不能草率加字段。固定真实 CellPopulationRunV1::step 和故障 owner/control 回归：native失败+cost写失败、native失败+cost读失败、native单错、cost单错、成功测量与重放不变。正常 just test -p codex-hepta-neuron → just fix -p codex-hepta-neuron → just fmt，精确适用runner/依赖需后继冻结；本包只是源定位与设计，正常门UNRUN。

## 6. 本批不能声称的内容

没有全仓新增神经架构/质量结论；没有把 12 文件枚举替代全文（全部已逐行显示读取，范围记账）；没有把重读的 Hepta/DB/support 计新canonical；没有神经 forward/backward/训练/采样/P160/H/编译/Rust测试或普通ref写。未审的外置测试、Cell staged/genesis模块、所有真实顶层dispatcher和SQLx取消完成细节在READ_OBLIGATIONS明确保留。状态SQL只读499–637，不称55653字节全文语义审。
