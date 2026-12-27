# Worker → neuron owner：阶段 A 交付

本片增加显式宿主接缝，不启用 daemon 默认开关，不提供生产 invocation provider、source admission、reservation 或独立 evaluator。

## 已实现的数据通路

真实 NeuronRuntime 的 persisted V2 binding 和 journal/witness preflight 生成不可 Clone、不可反序列化的 PreparedNeuronFeatureRequestV1。CellSequenceReaderV1 校验同一主体、scope、Objective/NDU、完整运行时配置和来源 normalizer，使用既有 NeuronRuntime::model_request 和原始 immutable source 构造 feature request/plan。现有 async FinalUse acquisition、普通 reservation/assignment、worker effect fence 和双 WAL 继续负责真实数值执行。

只有 control 的完整 feature receipt 与 worker 的 durable completed execution 相等，才创建 PreparedNeuronSequenceV1。该材料携带原始请求、真实 receipt、live owner token、绝对 monotonic/Unix 截止；同一 live owner 的 pending request/plan 不可变，新的调用不能延长原始截止。消费时再次检查当前 host authority/source/lease、deadline、owner incarnation/config/frontier/witness，再由私有一次性 exact-request 端口把真实 receipt 交给实际 AgentdNeuronOwner。端口没有执行或重试能力。

原模型 latency 加上本次 receipt/kernel/journal 处理时间；恢复不把未知的原始 admission/issuer 排队时间填为零。实际 dispatch 的 host queue 单独为 Some，历史 readback 为 None。publication 后才发现过期/撤权时返回 CommittedButNotAdmissible，保留真实事实，但不报告 canonical 成功。

## 三个可审阅阶段

1. Core request/owner：hepta-neuron 的 runtime_feature_request、runtime/prepared 声明及两项测试，agentd/neuron_runtime 的受控接入；共 7 文件。
2. Worker production：neuron_sequence_bridge_v1、neuron_sequence_owner_v1、Cell reader 的精确请求绑定及 3 处导出；共 6 文件，新增核心模块 295 与 84 行。
3. Worker tests：neuron_sequence_bridge_tests（495 行，5 项）及其父模块声明；共 2 文件。数值执行、Unix issuer、双 WAL、neuron journal/witness 都实际运行；admission/calibration/signing 的测试选择仍明确是 fixture。

所有 15 文件都在 FINAL_BLOB_ENTRIES.json，Git blob 已创建但未创建 commit、未移动 ref。基准 commit 42a5717d4c79f04160998724c8efb3b3eb366475；预审 tree 18279acbbaba208cf494b5ef1a3dd9db5f0f2335。root 应将这些 entries 应用到其最新 tree 并逐项复核 base_sha。

## 实际验证

- Rust 1.96.0 / just 1.58.0 / cargo-nextest 0.9.151，真实 ai395 编译；使用任务专属 repo/target/tmp。
- v1：新 core 测试 assert_eq glob 冲突，编译 exit 101；显式导入已修复。
- v2：worker crate 没有 pretty_assertions 依赖，编译 exit 101；删除该不必要导入，未增加依赖。
- v3：just test -p codex-hepta-neuron -p codex-hepta-agentd -p codex-hepta-infer-worker-host --lib --locked --test-threads 2，763 项运行，762 passed、1 failed、0 skipped。唯一失败是新负控把 live poisoned 错误预期为 reconcile-only；没有出现实际重复派发或成功误报。
- v4：只改该负控，明确 live poisoned 和 reopened durable reconcile-only 两条路径；just test -p codex-hepta-infer-worker-host --lib --locked --test-threads 2 -E test(neuron_bridge)，5/5 passed、184 因过滤而 skipped。三库其余已通过测试不重复扩大运行。
- 必要 just fix（3 crate、--lib --locked）与 just fmt 均 exit 0。15 文件最终字节与 v4 测试源码一致；v3→v4 唯一变更是负控测试。
- Clippy 改动了范围外既有 compaction_checkpoint_host.rs；保留 raw diff，并恢复其原来完整字节。该文件不交付。遵循 AGENTS，最终 fix/fmt 后没有重复跑测试。
- 独立只读审查确认请求/计划、双 WAL、live owner、单次端口和 latency 主链；历史 witness reconciliation 必须继续与当前 canonical admission 区分。

原始失败、通过、format 日志及 invocation/source hash 全部保留，不把多轮结果描述为单次 763/763。

## 已验证场景

实际 worker 一次执行、丢弃首次材料后只读恢复同一两份 WAL、一次 neuron publication；foreign owner 拒绝；旧 frontier/token 不可再使用；主体/请求/Objective/NDU/feature/readout/checkpoint/过期错配拒绝；await acquisition 后撤权在实际 arithmetic 前拒绝；原 worker poisoned 和重开后的 unresolved intent 均不重派；真实 issuer 等待超时保留 acquire fence；原始 deadline 到期后即使提供新截止也拒绝。

## 仍然没有闭合的边界

- 本片不等于七职责闭环，不提供生产 provider/evaluation 或 daemon 启动接线。
- 恢复测试重开了 worker 和 control，但保留同一 live neuron owner。初始化后尚无首个 witnessed checkpoint 的 neuron owner 冷恢复仍依赖既有 runtime 限制，不声称已解决。
- 冷重启的 enclosing canonical cutoff 必须由上层真实 owner 保留；本片只在 live owner 内固定原 monotonic cutoff，绝不虚构重启预算。
- reconcile_witness 只恢复已经发生的 publication；它不是当前 admission，也不产生新的 canonical 成功凭证。
- 同步 Rust 数值调用无法被 Tokio timeout 中途硬停止；调用后超时检查拒绝晚结果并保留事实，不声称硬墙钟抢占。
- Cell reader 编译期源码摘要改变；旧 build 的 scalar grants/receipts 不被声明跨升级兼容。
- 下一片将把实际 NDU continuation 与不可伪造的实际 neuron publication 连接，继续保留全部 canonical currentness/evaluation 边界。

