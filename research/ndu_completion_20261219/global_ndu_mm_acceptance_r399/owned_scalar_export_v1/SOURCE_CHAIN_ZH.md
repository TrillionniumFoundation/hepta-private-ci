# 真实源码调用链与最小接点

全部既有源码以 main554 = 554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1 固定。完整文本与 Git OID 在 SOURCE_MANIFEST.json；阅读范围在 SOURCE_SCOPE.json。支持文件不计新的 canonical 语义覆盖。

## 从真实输入到导出

1. shared_terminal_runtime_protocol.rs：SharedTerminalRuntimeHandleV1::call 在原 try_send 前校验有界请求。新增请求仍是 native typed input，不是网络 JSON-RPC 或任意 wire 反序列化对象。原调用者必须已经持有该 owner handle 与签名证据。
2. shared_terminal_runtime.rs：原 owner.run / execute 调用链维持 ready、cancellation 和同原 learning sink 的身份检查。ExportOwnedScalars 只委托新同步函数。finish_reply 把 OwnedScalars 归入原只读 reply 分支；取消或 NotReady 不生成写回 recovery receipt。
3. intuition_policy.rs：IntuitionPolicyLearningSink::with_writer 在同一个原 std::sync::Mutex 中借用 LedgerWriter。新函数从获得该借用开始到完成 source clone / 索引 / 状态比较均无 await。
4. production.rs:694–715：freeze_dataset 验当前 objective、backend frontier == independent witness frontier；从完整 snapshot 生成签名 payload，通过现有 Evaluator verifier 和 role 校验后派生冻结 receipt。调用者不能传入 source_record_digests 作为“完整 cohort”。
5. production.rs:1023–1135：derive_dataset 依据当前 active DecisionV2 的 objective 构成 episode 集合，收集其 active OutcomeV2/CreditBatchV2，计算 correction/revocation cuts、watermark 及缺 Outcome 的 pending 计数。V3 reserved profile、无 Decision、零 watermark 的原拒绝保留。
6. production.rs:625–688：read_dataset_records 限制 4096，复用 revalidate_dataset_snapshot 的 witnessed prefix / active source 检查，按真实 sequence 排列并返回原记录借用。本 exporter 仅 clone 这些原对象，episode 行通过索引指回它们。
7. 新 shared_terminal_scalar_export.rs：将实际 Decision 集与严格递增的预期列表逐元素比较；保留所有 admitted episode。原 Outcome 枚举与 FixedQ32 原值作明确类型投影，Unknown/Pending/Censored 不赋 0。读出的原 witness、trust digest、AgentId 和 spawn_generation 随历史对象返回。

在当前 caller 产品链中，此对象可供后续独立 typed law adapter 使用；本次不新增该 adapter、标量→净值映射、cost ledger 或激活 caller。

## 为什么不直接调用 owner_terminal 的训练入口

hepta-bellman-operator/src/owner_terminal.rs:77–221 是已存在的严格 terminal Cell 拟合前置。它要求每个 episode 有 terminal outcome、同 run/action profile、已观察时间、每 action 实际支持，并调用拟合器；这会拒绝 Pending/Censored/Unknown。它是训练接点，不能冒充保留所有缺失状态的只读导出。

本次不修改它、不复制拟合器或 NDU/MM 核。新导出从它原本也调用的 LedgerWriter::read_dataset_records 再上溯到当前 signed freeze；重用真实校验并保留更早的原始观察状态。以后要训练/比较仍须满足各原 owner 的独立前件。

## 时间、签名与 provenance

production.rs:399–452 的原 append_outcome 校验独立 Observer、真实 principal、objective 与 validate_outcome_time 后才写 AuthenticatedOutcomeRecordV2。causal_v2.rs:140–188 保留 Pending、Censored、Terminal 的时序要求；新模块还拒绝相对本次采集时钟位于未来的记录时间。原 authentication digest、observer/controller/key/scope/epoch、support、watermark、correction predecessor、record/event/chain digest 与 sequence 全部在原记录中，不由导出重构替代。

DatasetSnapshotReceiptV3 的 producer identity / receipt digest 不能单独证明观察为真。原 Evaluator 签名证明其授权 attestation；原 Ledger/witness 证明其所接纳并存储的序列。两者均不自动证明 cost paid、quality、coverage 或净终值。两个 record 身份之间的 hash 也不自动授予 ParameterBundle/CURRENT owner 权限。

## 撤回与物理只读证据设计

既有 append_unlearning:508–579 单独校验 UnlearningAuthority、实际 source 在历史 dataset 中及 current objective，再向同原 writer 提交撤回；dataset 冻结只读，不会执行它。回归仅在测试设置阶段主动调用该真实撤回路径。
production_qualification.rs 原有 same-descriptor reader 用于测试比对 Ledger 与 witness 字节；不开放生产 bypass，不通过复制 LedgerWriter/二次 opener 制造“相同 owner”。

新 helper authorize_unlearning_for_qualification 是 cfg(test) trust 的显式 opt-in：复制原 fixture distribution、单调增加代次、由原测试 root 签名，调用原 activate_learning_trust / writer.rotate_trust。原默认三个角色不增加权限；只有该撤回回归显式调用后才允许用测试 Evaluator key 扮演新的测试 UnlearningAuthority。

## Enum 与构建接点

runtime.execute 和 finish_reply 的原 exhaustive match 已加入新分支。protocol.call 的 bounds 检查仍在原 64 槽队列之前。新的 pub reexports 都是显式名称，且 lib block 保持名称顺序。BUILD.bazel 的已有 src glob 自动包含新 .rs，没有新增 include_str!/compile_data；Cargo/锁/feature 不变。

对发现的固定 main554 下游 source 做了有限 reply 消费检查：lattice_query、stopping_comparison、native saved-history 等用 let-else；authored_stopping、native_cli_shared_learning、native terminal learning/recovery/durable learning 以及 retrieval capture 用 wildcard/Ok(_) 拒绝非预期 reply。此静态范围不是 Cargo 或全仓穷尽证明，正常 gate 必须编译真实依赖闭包。CURRENT 与参数 owner 四项绑定的原候选文件不在本次变更集合。
