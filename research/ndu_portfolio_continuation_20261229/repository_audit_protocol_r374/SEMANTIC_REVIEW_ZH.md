# 固定版本协议层补充审计：12 个完整源码文件

固定提交：85f378d4738b655294ff3b31647a2817ba87232c。本批完整语义读取 62945 B / 1736 行，未运行测试；声明引用的外置模块与测试不计新增覆盖。

当前保留的规范范围为 **1331/3898**，余 **2567**；连同214条非规范历史记录，共 1545 条。全仓完成与最新 main 全量审计仍未成立。

## 对多模态 NDU 接入的影响

现有协议已提供请求、输出流、使用估算、历史证据和环境状态接口。NDU owner 需要另外绑定完整生成器状态、同一时钟、动作可行性、后继与费用联合分布；连接作用域句柄、投影历史和estimated usage不能替代这些输入。这里只审计合同源文，handler准入与实际执行属性保留到相应实现检查。

### codex-rs/app-server-protocol/src/protocol/v2/hepta.rs

全文读取证据summary与historical evidence的类型、枚举和两个序列化测试。当前wire只组合GovernanceAction/ProviderAttempt两族，区分NotDispatched/Indeterminate等状态；record_id与digest字段本层仍为String，权威校验须看handler。计数及状态摘要不能替代完整条件联合律、原始成本或模型状态。

### codex-rs/app-server-protocol/src/protocol/v2/process.rs

全文读取standalone process的spawn/write/kill/resize及stream/exit合同。handle作用域是连接，可在原进程退出后复用；PTY合并输出，streamed bytes不重复进终态，双Option区分缺省与明确null关闭cap/timeout。类型层未承诺跨连接持久恢复，不能作为NDU恢复状态或精确成本日志。

### codex-rs/app-server-protocol/src/protocol/v2/thread_usage.rs

全文读取ThreadUsage及breakdown。字段明确是estimated credits/USD micros，可选token计数；没有实际电力/host CU/失败支出/统一时钟字段。现有估算展示不能直接填入Merton/NDU的已知真实运行成本。

### codex-rs/app-server-protocol/src/protocol/v2/environment.rs

全文读取environment add/info/status及shell类型。状态观察文档明确不启动或恢复；Ready/Pending/Disconnected/Unknown区分已连接、未就绪、观测失败、未配置。此文件为wire合同而非现网可用性测试。

### codex-rs/app-server-protocol/src/protocol/v2/shared.rs

全文读取core到v2的枚举映射、带HTTP status的错误、granular审批、reviewer旧alias与sandbox映射。status与审批类别保留，skill/request_permissions缺省false；此层传输配置而不执行准入，研究控制器仍需服从实际准入结果。本次没有修改任何审批或sandbox条件。

### codex-rs/app-server-protocol/src/protocol/v2/command_exec.rs

全文读取command/exec请求、stream及follow-up合同。final在所有delta后发送；连接关闭将终止原进程，processId为连接作用域；cap/timeout的明确disable与数值字段互斥属于声明，handler执行另核。该会话模型不能自动保证长任务跨断线续行或完整未截断科学证据。

### codex-rs/app-server-protocol/src/protocol/v2/fs.rs

全文读取全部fs wire类型。文件以base64传输，路径为AbsolutePathBuf；watch连接作用域，metadata只有类型与创建/修改时间。此合同未携expected-version、digest或完整分页字段，不能直接推导稳定文件快照或CAS保证；不能因此推断handler存在越权。

### codex-rs/app-server-protocol/src/rpc.rs

全文读取RequestId及JSONRPC四类消息。代码明确不要求jsonrpc:2.0字段，id支持String/i64，request附可选trace，result/params为JSON Value。消息id与追踪不是持久科学请求的source/input绑定，也不是至少/至多一次执行证明。

### codex-rs/app-server-protocol/src/protocol/mappers.rs

全文读取v1 one-off到v2 exec映射。保持argv/cwd/sandbox；关闭stream/PTY，采用缺省cap/timeout设置；u64 timeout不能转i64时回落60000ms。这个可见兼容性fallback不是原超大timeout的等价执行，调用方需记录最终生效合同。

### codex-rs/app-server-protocol/src/protocol/thread_history_projection.rs

全文读取canonical paginated rollout到history changes的无状态projection。覆盖TurnStarted/Complete/Aborted和ItemCompleted；completed_at_ms=0变None；缺turn_id abort与其余response/worldstate等返回空变化。它面向历史展示，不能由这个投影恢复完整ConditionalState或生成器初值；外置tests未读取不计入。

### codex-rs/app-server-protocol/src/experimental_api.rs

全文读取experimental capability marker、inventory与Option/Vec/Map传播和五个测试。返回第一个实验reason，HashMap值遍历顺序不构成稳定优先级。这里产生reason提示，能力执行/拒绝由调用链另核；本次测试只读未运行。

### codex-rs/app-server-protocol/src/lib.rs

全文读取module/export边界。生产构建采用noop JsonSchema/TS宏，测试构建采用schemars/ts_rs及schema fixture导出；re-export本身不验证handler行为或状态充分性，未展开声明模块的内容不计审计覆盖。

