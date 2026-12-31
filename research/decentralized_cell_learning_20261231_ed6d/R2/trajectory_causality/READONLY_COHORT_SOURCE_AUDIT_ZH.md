# MCP 决策批次与输入消费：既有来源入口只读审计

固定源码：TrillionniumFoundation/hepta-private-ci，6ad1febc0f6c619de5faa1c130caeec5300cc27f。检查的是已经发布的 V3 基线及其普通 trace V2 的未变上游；不声明 advancing main 兼容。此次没有改生产文件、没有启动 Rust、没有访问真实用户轨迹、没有读取教师隐藏推理。

## 结论

存在可复用的真实内部入口：canonical encoded request observer 可把一次准确请求与 completed response ID 关联；sampling-response 路径已有 response ID 与调用 ID 的汇总。但这两个内部入口尚不能由普通 MCP 完成事件自行推出完整模型输入、完整批次或训练授权。最小后续工作应复用这些来源位置，而不是另造 provider 或从交付时间猜测。

普通公开入口依然只产生 DENY_ALL 观察产物。已有 hepta-infer-worker model-only 身份不变，普通工具调用不能通过改 client_name 塞进它。

## 源码映射

| 固定源路径 | 已确认字段或行为 | 仍缺少的资格 |
|---|---|---|
| codex-rs/app-server-client/src/remote.rs | opaque event 绑定 connection/version/home；observed 读取复用原 next_event | 没有交付 ordinal、模型输入引用或 cohort |
| codex-rs/app-server-protocol/src/protocol/v2/item.rs | MCP item 有 id/server/tool/arguments/status/result/error；started/completed 带 thread、turn 与时间 | 没有 response/cohort 或实际消费输入标识 |
| codex-rs/app-server-protocol/src/protocol/v2/thread.rs | RawResponseCompletedNotification 带 thread/turn/response_id/usage | 文档明确 internal-only；不含调用集合或输入引用，不能当普通稳定契约 |
| codex-rs/core/src/session/turn.rs | 同一次 sampling stream 内汇集 call IDs；response 完成时发 SamplingResponseCompleted fact | telemetry 只收前256个匹配ID，无完整性标记或输入摘要 |
| codex-rs/analytics/src/facts.rs | SamplingResponseCompleted 为 thread/turn/response_id/tool_call_ids | 没有 input-ref、观察同意、训练/owner 授权；不是 durable 训练证据 |
| codex-rs/codex-api/src/encoded_body_observer.rs | canonical JSON 之后、compression/signing 之前调用 body observer；有 Completed/Rejected/Indeterminate/Abandoned terminal | API 层不授予领域权限；完整 body 不等于获准可见输入 |
| codex-rs/core/src/client.rs | observer 与对应 response stream 共同传递；Completed 绑定 response_id | 开启 observer 会走 HTTP single-attempt / 原 provider-policy claim 路径；不能悄悄改变普通client契约 |

代码中的 code-mode CellStarted/ChildStarted 是 code-mode 遥测概念，不能因为名字含 Cell 就当成 Hepta Neuron/Cell 训练登记。

## 两个可复用的位置

### 1. 准确请求与终态 observer

EncodedRequestBodyObserver 是现成 trait，方法为 observe_encoded_body(body) 与 observe_terminal(terminal)。文档明确其位置在 canonical JSON 编码完成之后、transport compression/signing 之前；核心 completed 路径把 response_id 交给同一 observer。它比 TurnStartParams 的初始摘要更接近实际发送输入。

但不能仅安装这个 observer 就宣称“知道模型全部状态”。它的原用途带 owner-selected provider-policy 约束；ModelClientSession 注释说明存在 observer 时使用 HTTP single-attempt 路径。single-attempt 与 provider claim 属于既有合同声明；本轮没有重审全部重试失败矩阵或运行其原生资格。改变 observer 会影响原传输分支，不能当成零成本。它不是普通外部 client 自动拥有的权限，也不应绕过现有 owner 或改变 model-only 身份。

完整 encoded body 可能包含超出本任务许可的字段。后续若由已有合法 owner 接入，只能在独立显式 scope 下生成有界、获准可见字段的投影和输入引用；不得导出整个 body、隐藏推理或未知内部字段。不同 attempted send、Rejected、Indeterminate、Abandoned 不能合并成一个“已消费成功”的样本；仍需原终态关联。该审计没有验证 provider 内部执行或跨重试 exactly-once。

### 2. response 到调用集合的产生位置

try_run_sampling_request 在同一个 stream 中处理 OutputItemDone，并从 FunctionCall、CustomToolCall 等匹配项收集调用ID；Completed 时把 response_id 和已收集列表交给 CodeModeToolCallFact::SamplingResponseCompleted。这是产生 cohort 关联的实际内部位置。

现有 MAX_ANALYTICS_TOOL_CALL_IDS_PER_RESPONSE=256，超过上限的ID不再加入。该事实因此不能直接声明完整候选集或完整联合动作集合。analytics reducer 还依赖已有 thread/connection context；这不是全量、持久、不可丢失的训练 ledger。可复用的是产生关联的位置与原 stream identity，不是把遥测换个名称就升级为训练证据。

同一响应多个调用必须共享准确请求输入引用。response ID 可能在工具已开始后才拿到；可以事后完成成员关联，但不可事后改写其动作生成前输入。源中断、超预算、缺失成员、未绑定请求均保持 Unknown/不合格。

## 最小可实施阶段与必须保留的 Unknown

1. 先完成 #8913 V2 本身的独立原生资格；当前只有静态复核、发布回读和资源阻断，不能用 V3 的189/189代替。
2. 在原 client 共同交付路径增加私有 ordinal/cursor，普通 capture 形成不可变 ObservablePrefixRef。raw/observed 共用计数，不增加第二条流。它只增强交付来源，不升级为模型消费证明。
3. 如已有合法 owner 能提供准确 request observer，再由该 owner 输出有界的获准可见 InputRef，并以原 request attempt/response 关联绑定 cohort。没有这个来源时显式 Unknown；外部 agent 不提供时也不伪造。
4. cohort 成员使用完整连接/来源代次/session/thread/turn/request-attempt/response/call 身份。仅有 call_id 不够。超过配额要给出不完整状态，不能把前256个当完整批次。
5. 当前动作与其结果独立于输入特征；同 cohort 的先到 reply 不回填其他动作。联合轨迹误差定理若以 cohort 为一步，动作和 TV 必须针对整个联合动作分布。

上述阶段仅是源码支持的候选设计，未实施，也没有更改权限、provider、scheduler 或训练采用状态。它们不能自动解决 reward、未覆盖动作反事实、跨用户因果条件与 Useful Work 净成本。

## 有限参考模型的保留边界

12/12 Python参考的来源、输出和11973B原tar保持不变。root 独立复核指出：参考模型 seen 字典保留完整合成 Event（包括 other.body），call_cohorts 使用单流 call_id。测试证明的是其有限fixture的输入/前缀规则，不是生产字段保留白名单或多session键的实现。生产切片必须只保留所需元数据及完整组合键，不能直接搬用该参考内存布局。

## 原始读取与资格记录

所有只读源查询在 ROG cohort_source_audit_001 下保存。首次查询沿旧 v2.rs 路径失败；固定源已经拆为 v2/item.rs 和 v2/thread.rs，后续按真实路径读取。另一次JSON汇总66981B超过预先65536B读取上限，未写结果；保留原失败，后续按独立查询分文件保存。没有将查询失败或静审转换成测试通过。

一次 git ls-tree 输出伴有旧 alternate object path 不可用警告；所用核心、API与协议 blob 身份另外通过 GitHub 固定提交回读。后续资格不得依赖这个不可用 alternate，须重新验证精确源及工具链。没有删除受测ELF、runtime或旧日志。

## 一手来源

以下链接均固定同一commit：

- [原 client opaque event 与读取入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ad1febc0f6c619de5faa1c130caeec5300cc27f/codex-rs/app-server-client/src/remote.rs)
- [MCP item 与 lifecycle 类型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ad1febc0f6c619de5faa1c130caeec5300cc27f/codex-rs/app-server-protocol/src/protocol/v2/item.rs)
- [internal-only response completion 类型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ad1febc0f6c619de5faa1c130caeec5300cc27f/codex-rs/app-server-protocol/src/protocol/v2/thread.rs)
- [sampling stream 与256 ID上限](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ad1febc0f6c619de5faa1c130caeec5300cc27f/codex-rs/core/src/session/turn.rs)
- [内部 analytics fact](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ad1febc0f6c619de5faa1c130caeec5300cc27f/codex-rs/analytics/src/facts.rs)
- [准确 request observer 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ad1febc0f6c619de5faa1c130caeec5300cc27f/codex-rs/codex-api/src/encoded_body_observer.rs)
- [HTTP路径与terminal关联](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ad1febc0f6c619de5faa1c130caeec5300cc27f/codex-rs/core/src/client.rs)
