# 固定主仓执行契约的最小接口提案

这是新写的 source-only v2，不是失去原字的 v1 恢复件。两个 Rust 文件只准备请求和核对原始进程回执；它们不注册 worker、不读取数据、不执行模型、不采纳参数、不改变 Runtime 拓扑。这里没有运行 cargo、模型或资格矩阵，也没有当前 main CI 通过声明。

接口依据是固定主仓 `26eb2d635916be55600fdd1c47cc4d07d24e2805` 的 `codex-rs/hepta-types/src/execution_contract.rs`、`identity.rs`、`digest.rs` 及实际公开 re-export。`runtime_envelope.rs` 是 crate root，声明同目录 `research_contract` 模块。`Cargo.toml.proposed` 是未来将本目录置于 `codex-rs/hepta-ndu-research-bridge-proposal/` 后的构建草案；将它明确另存为 Cargo.toml 才能使用。未修改固定主仓，也未获取新依赖。此环境无 rustfmt，未冒称有编译器验证。

## 请求包含什么

固定有序的 Learned22（829,263 词）或独立 AdaptiveActor23（增加 actor_mass 24 词，共 829,287 词）参数描述符；两者严格分版本，不共享一个参数数量标签。参数顺序是原输入四块、四模态各 W/b、五控制块、三个 Walsh 初值块、两个 readout 块，后者再加 actor_mass。kernel 的 15×2+2 词是独立固定输入，不混入优化参数数量。

请求还绑定实际 source/environment/numerical/prior qualification/owner/encoder/输入来源身份、最多两行原观察 packet、F64 embedding/missing、固定的已保存叶 G/M/anchor/extension 描述符以及显式 qualification_initial_fee。四模态顺序固定 Text/Image/Audio/Video；Tensor 描述符固定 C-order/F64-LE。编码器 F32→F64 的转换来源独立绑定，不能把主仓 Q24 张量当作这些原字。

首个提案操作只承接 retained-leaf full-tree **诊断**：深度 2、每边 16 tick、Emit/A/B、完整 400 状态布局、16 读出以及旧参考 clock。它不是当前 main 的在线控制操作，也不把参考 clock 或资格初值费解释为实际余额/新校准收费。limits 是请求格式的上限；实际运行仍必须与已批准冻结 profile 的精确预算一致。

## 实际 Runtime ABI

`prepare` 产生真实已存在的 `RuntimeToolIntentV1`、其 `CellExecutionIntentV1`、`FinalPayloadDigestV1` 与对应原始 payload buffer。tool_id、host_scope、idempotency_key 连同 operation/generation/deadline 被再次写入 payload；这补足外层工具字段不直接进入 common cell `intent_digest` 的事实，没有修改旧类型。payload 既可保全，又可在已授权的 worker 内按 digest 解析，避免传一个无法恢复的裸 hash。

调用方未来可以在完整授权和 worker 注册以后把该 intent 交给实际 `NativeExecutionAdapter::execute`。本包故意没有这个派发函数；准备请求不等于取得执行权。现有 Runtime 状态 organ 不能直接承接这一 tool_id，新增 worker/organ route 是单独缺失项。

`join_terminal_return` 先调用主仓 `RuntimeReceiptV1::validate_against`，再要求 Completed、Some(0)、terminal_observed、RecoveryDisposition::None、非 retryable、DENY_ALL，以及完整 stdout/stderr 原字的 digest。空 stderr 可用其真实空字节 SHA；不能用 None 替代。原 receipt 原样保留，不将 Failed/Indeterminate 转成新运行。

## 尚须由真实消费者完成的工作

ArtifactRef 非零 hash 和长度只提供结构身份，不证明内容已读取或生产者可信。`AdvisoryReturn` 明确仍是 **待科学验收的回执引用**：消费者必须核实际 source-after、normal/log 完整性、GROUP_CLOSE/READBACK_CHECKPOINT 单链文件与匹配元数据、returned/recorded/durable frontier、完整 typed returns 与两 ZIP，再核数值/目标协议。仅存在 marker 或 `join_terminal_return` 返回 Ok 不能满足这些门。

后端还须实现 payload 解码与固定 source allowlist、实际 tensor 原字/shape/finite/参数盒/owner/tape 身份检查、原始记录器与完整实际计数、21 节点 native 计算与 adjoint、剩余预算/真实成本适配以及任何硬生成/延迟目标释放。它们均未由这两份源码实现。新学到的 readout/actor 仍不得通过旧 `work()` 拒绝门偷偷套原 tariff。

## 下一次最小接口验收（仅计划）

先在固定 main 同编译器/锁文件下做这两个模块的 cargo check；这不是 main 全 CI。然后用原字的 descriptor/receipt fixtures 检查：22/23 有序布局与 kernel 分离、非法 shape/总词数、TIAV 顺序标签、Q24/F32 格式拒绝、零/错 source pin、四个 outer routing 字段变动、generation/operation/receipt 错配、两流 None/截断/改字、失败/未知终态保持拒绝、同 operation 不自动重发。均无需新模型。

随后才可冻结一个真实 backend 适配 profile，用同一已保存 N2 输入和已成功研究 worker 做一次跨 API 的结果与原字回执对照；不得把旧数值结果当作此新 transport 已执行。产品在线控制、hard quality 与实际费用验收属于后续独立合同。
