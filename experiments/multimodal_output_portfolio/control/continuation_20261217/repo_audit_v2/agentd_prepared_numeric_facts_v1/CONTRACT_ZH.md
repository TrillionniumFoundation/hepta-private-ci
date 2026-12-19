# Agentd 真实纯阶段数值保留：实现合同（候选，未执行）

## 1. 固定来源与本次关闭的缺口

固定研究源 `5fb0eb7c9f749048d5fdaf6ed03cc10f92b88a7d`，tree `0af932e739cd61cafaea22cda4b12e3adf6170a2`。前置全文审计及来源账见 `9bd05612b19f5e0ed13de01c11c0e4fa288c0f20`；53 件账含旧源重读和限定段落，不是全仓语义完成。

真实 canonical utility 已调用 `evaluate_candidates_with_policy`；neural stage 已调用纯 `sparse_tick`。旧实现将完整 NDU 回执和 sparse checkpoint 丢弃，只把 digest 交后续 envelope。本增量保留这些实际计算的原始值，使既有准入结果的消费者可以只读取得它们。

## 2. 真实接线与顺序

原七阶段和 owner/currentness 校验保持。两个实际 stage 只有在自身原预算、绑定、authority 和 CanonicalPortReceipt 检查成功后，才把完整返回值移入私有 Option。未预计算、未用 caller 声明重建回执。

原 spawn_owner_work 仍只做原准备流程；闭包把 canonical outcome 与两份实际结果一起返回。Ready 分支通过 from_stages 核 NDU objective/digest、checkpoint.digest 与原 signal/envelope 的关系及 DENY_ALL 后，存入 Prepared 的私有 Arc。原最终 snapshot 复核仍执行；Abstain、SlowPath、错误或超时不给数值视图。

新 AgentdPreparedNumericFactsV1 无公共构造器、无 serde/持久化/dispatch 转换；内部保存原 NduEvaluationReceiptV2、SparseCheckpoint、SparseSignalReceipt 及 run/snapshot/envelope 身份。公开方法只返回不可变借用或 Copy 身份。

公开只读入口在 AgentdIntelligenceAdmittedOutcomeV1::prepared_numerics。它沿实际 prepare_and_admit 的原 start_run→attach_context 返回 Ready；state.rs 的现存 prepare_for_run_start→直觉认证→start_run/attach_context 排序不改，未在提前 prepare 中添加持久写、模型或 effect。

原 AdmittedOutcome 为既有公开枚举，原 envelope/部分 receipt 也公开。此 getter 是历史观察，不是新的不可伪造准入凭据；调用者可重组旧公开容器这一事实不能被新 getter 升格为授权。实际 effect 仍必须通过原 owner/currentness/dispatch 门。

## 3. 兼容性与资源口径

原公共方法签名、既有错误 enum、阶段 receipt、digest、authority、预算及 cfg 行均保留。原 Prepared 本就有私有字段，因此没有新增对外 struct literal 构造路径。本次仅加公开类型/只读方法和私有字段。

完整数值对象的生命期延长到 Prepared/Admitted 的 Arc 被释放；Prepared clone 共享该 Arc，不反复复制完整数值。读取者克隆回执得到独立值，不可修改内部事实。新增持有量受原输入及既有 evaluator/sparse 验证范围限制；没有测量 RSS，也没有把逻辑持有量伪称进程内存预算已验收。

超时后已运行 blocking worker 的原许可生命周期不变。阶段后续失败仍返回原错误，不为失败保留本次新数值视图；这不是完整失败工作成本结算。没有以未知费用填零，没有追加 ledger event 或 checkpoint durability claim。

## 4. 三个必要候选回归

测试复用已有真实签名 evaluator/host trust fixture、真实文件 freshness oracle、真实 NDU 与 sparse 算法和真实 AgentRunCoordinator。没有以 cfg 绕过旧门。

1. prepared_numeric_facts_do_not_admit_a_run：真实 prepare 返回 Ready，但 coordinator 无 run/active/unresolved；测试自有 authority 文件原字不变，目录未新增文件。静态调用审查另确认未加入 model/dispatch。目录断言不声称观察整台主机。
2. admitted_result_retains_original_utility_checkpoint_and_calibration_requirement：原实际算法的完整回执/checkpoint/signal 与准入后只读结果全量相等，run/snapshot/envelope 绑定相同；保 requires_calibration 与 DENY_ALL；真实 context 已 attached；拷贝回执的修改不影响内部事实，Prepared clone 共享结果语义。
3. mismatched_numeric_predecessor_still_fails_before_admission：实际 neural input 的 NDU predecessor 替换，必须沿原 NeuralSignalCollected PortFailure 拒绝，coordinator 无 run。

固定 Agentd Cargo.toml（75b207828f8d29d9eab70aed62ece44ddbf05337）没有 pretty_assertions；初稿的孤立 import 已按 ROOT 明确指示删除，沿本 crate 旧 tests 的标准 assert_eq 全对象比较，不新增依赖或锁更新，不弱化相等断言或 cfg。

这些测试未编译、未执行。使用旧算法作为保存内容的对照，仅验证传递完整性，不把同算法重算当独立数值正确性证明。ROOT 后续独立 whole Agentd 工程门决定实际可编译/可运行性；旧 CI 不覆盖本增量。

## 5. 下一真实数值 producer 切口及未闭合项

实际宿主输入切口仍是 AgentdCanonicalInvocationProviderV1::build(identity, RunStart)→AgentdCanonicalInvocationV1.owner_inputs；该构建发生在准入之前，不能在此偷做模型/耐久消费。下一层必须在真实 run/context 准入后持有 owner 的当前请求/预算/完整候选 mask，再调用已有 F32Cell prepare/execute 的受控接口。

现有 SharedEncoder、SharedFeatureSnapshot、CPU stem 真实路径产出 Q24/private batch；它们不是完整原 F32 output 的受信 producer。F32Cell 已接受真实 words、固定 projector 和 owner input，但 producer 的原 words/槽位/raw-unit/profile/projector 来源、模型产物、clock/deadline、decoder/context/prefix 必须由实际 owner 输入绑定，未有值保持缺失；不得造默认 projector/head。

已有 CellHead→CellEvidence→GroupCellObservation 的 checked Q24→Q32 桥已存在。新 CellDecisionReceipt 没有可直接冒充旧桥所需的 scalar value/uncertainty，本次不把 prediction/drive 填成它们。纯 sparse 的 requires_calibration 原样保留，不自动成为已校准模型推理。

现有顺序是 caller contributions→utility→纯 sparse；本 getter 不把同轮 neural 输出回灌给先前 utility。真实 Cell→Group 反馈必须明确为观测后或下一决策的阶段，不能暗造同轮循环。budget_micros 现仅 elapsed 拒绝门，不自动成为 utility 的显式状态数值。

本增量没有启动 provider、daemon、训练或四模态 encoder；没有权重导出/校准、耐久 sparse checkpoint、原始媒体 producer、通用 CellUpdate credit、失败费用闭环或全局充分状态证明。它关闭实际已计算数值被丢弃这一窄缺口，并给下一阶段提供受原顺序约束的真实只读消费值。

## 6. 审阅与应用边界

只进行 Git 原字读取、文本差分、hash 和静态类型/调用分析；0 AST/import/候选执行/编译/test/fmt/H/ref。四现有前像及两新增 path 的 fixed-ref 404 记录随包。新非测试模块 99 行，完整非机械变更小于 800 行，所有原 cfg/DENY_ALL/grants_any 校验保留。ROOT 独占应用、真实工程门和任何 effect。
