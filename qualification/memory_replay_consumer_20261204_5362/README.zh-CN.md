# 真实 Memory Replay 消费事务：候选切片与测试计划

## 当前状态

本切片基于已经实际发布的 `8663927d75e653dd1c329a25e9eed623b1a04b67`，在独立目录 `/tmp/hepta-memory-source-consumer-5362` 开发。该父提交的 strict SourceSet / ModelUpdate 测试资格不自动转移到这个新候选。

当前新增两个 Rust 文件，修改三个既有 Rust 文件；新增 8 个测试定义。**尚未执行 formatter、Clippy、Rust 编译或测试**。初次源码清单和逐文件 SHA256 见 `source-review-before-format.json`。不使用正在由其他阶段独占的 Cargo target，也没有新模型、GPU 或长时训练任务。

此阶段实际实现的是：在原 SQLite 写锁内重新核验所有声明的 Replay grant、最新 Memory 和其引用完整性，再将一份不可由冷数据重建的借用 entry 交给同步消费者。它尚未把任意 Memory 文本变成合法的 SourceSet 行，也没有把本切片称为生产多用户训练闭环。

## 问题与原有权限的准确含义

原 `SharedExperiencePurposeV1::Replay { parameter_scope, artifact_consumer }` 已被 `AgentdSharedReplayHostV1` 的受限 terminal-cell 拟合使用。不能把所有 Replay 一概说成“只能看、不能训练”。同时，该授权不等于任意模型重训权、重新授权其他使用者的权利或 ModelUpdate 权限。

原 `read_shared_experience` 在同一个 SQL 事务内检查当前 grant、consumer、workspace、purpose、parameter scope、artifact consumer、有效期，以及当前 Memory 的 revision、content SHA、verified/active/validity 状态；事务提交以后才返回 `SharedExperienceUseV1`。旧 terminal 训练路径随后在 Learning writer 中执行拟合，再异步复查 Memory。这能发现撤销后不再可用的结果，但不能令 Memory 撤销与拟合入口按一个原生锁顺序串行。

strict SourceSet 的 `CellHeadSourceSetTrainingAuthorizationOwnerV1` 是同步接口。把上述异步读取提前做成缓存 readback，再在 `read_source_use` 里返回缓存，会保留同一个 TOCTOU 间隙。新建一个只有 adapter 使用的 Mutex 也无法约束原 `revoke_shared_experience`，因为原撤销根本不拿这个新 Mutex。

本切片复用的原生边界是 **`BEGIN IMMEDIATE`**：原 grant 更新、撤销和 Memory 写入使用同一 SQLite 数据库。新消费者保留原数据库的写事务直到同步回调返回，不修改原 grant purpose 或数据库 schema。

## 新 API 与事务范围

`with_shared_replay_sources_v1` 接收真实 host consumer context、拟使用的完整 Replay purpose、owner 批次、内容/时间预算以及同步 `FnOnce`。每份 `SharedReplayOwnerV1` 包含一个实际 `CognitiveStore` 和该 owner 的全部 expected grants。

| 边界 | 候选行为 |
|---|---|
| owner / grant 数量 | 1～16 个 owner；全部 owner 合计 1～16 个 grant；进入数据库前检查 |
| 同 owner 多个 grant | 必须放在同一个批次，只有一个实际事务；同一 policy 不能重复 |
| 相同 owner 的重复批次 | 无论路径相同与否均拒绝；不把同 AgentId 的另一个数据库副本当作相同 current owner |
| 多 owner 顺序 | 按真实 store 的 owner ID 排序，随后按 policy ID 排序；不依赖调用者列表顺序 |
| 锁 | 获取原各数据库的 `BEGIN IMMEDIATE`，保留已取得事务；原撤销必须等待或得到 SQLite busy |
| 权限核验 | 使用与旧 read API 共用的原 policy 检查，然后在同事务内核最新 Memory；整份新 use 必须与原私有 expected use 相等 |
| 时间 | 最后一次异步读取后、同步 consumer 前重查所有来源窗口；entry 提供 `check_current` 给真实嵌套 ModelUpdate 入口使用 |
| live entry | 私有字段，无 Clone、解码器或公开构造器；只向闭包借用，不能通过返回值借出该 entry |
| 正常释放 | 按相反顺序显式 await rollback；这是只读用途的写锁，没有待提交数据修改 |
| 进入前失败 | 不调用 consumer，释放已取得事务；后置 owner 失败不会留下已获部分授权可供拟合 |
| 已进入后的失败 | 保留 callback 的实际 outcome，并单独返回 `source_postcheck`；不能把超时/释放失败解释成“没有训练过” |

同一事务排除了数据库中的后续 grant/Memory 修改，但时钟仍可能前进。真实下游 adapter 需要在 ModelUpdate 的实际 ConsumerEntry 回调内再次调用 entry 的时间检查，不能只检查一次较早的 admission。

## 摘要授权不会扩大为引用全文授权

原 `SharedExperienceUseV1` 返回被授权的 Memory 文本及 citation IDs，没有返回每份 `source_ledger` 的完整正文。把新 consumer 的接口直接扩成“所有引用的完整正文”，会把一份短摘要的 grant 扩大到它引用的长篇私有原文。现有 grant 字段无法推出这种权利。

因此，新接口仅交付原 Memory use 和 **引用元数据承诺**。原 owner 在同事务内逐个读取实际 citation，检查真实 owner、scope 和完整正文 SHA256，然后对每条 citation 的 ID/revision、scope、kind、content SHA、内容字节数及 observed time 做有边界的序列化与分帧哈希。每份引用正文只在 owner 内验证，随即释放；entry 没有获取正文的字段或 accessor。

实际 typed SourceSet 行必须来自该明确获准的 Memory payload，以及该 grant 对应的真实参数范围。额外 citation 全文、嵌入上下文或第三方内容的训练权不能由这份摘要 grant 推导。对 Native→Memory profile，完整 capture 文档本来就在 Memory payload 中；这也不证明其中所有上游内容均已获得训练许可。

该承诺不是独立的签名、全局 owner 身份认证、来源版权证书或持久 current-cut witness。它绑定原 owner 此次实际校验的引用事实，供后续精确使用绑定采用。

## 预算、取消和资源限制

`maximum_content_bytes` 限制本次检查的 Memory 文本与全部 citation 正文之和，同一 citation 被不同 grant 引用时按实际重复检查累计，允许范围 1～16 MiB。每份 Memory 仍受原 64 KiB 限制，每份引用受原 1 MiB 限制，每份 Memory 最多 32 个引用。

原 grant 权限先于内容预算错误检查。之后仅查询内容长度与至多 33 条引用长度；拒绝缺失、过大或过多引用，累计预算通过后才复制完整 Memory / citation 正文。随后复用原 current-Memory 检查和实际 citation SHA 校验。这样既没有为过大正文先分配整份内存，也不会对撤销后的调用者先暴露内容预算结果。

该预算是明确的内容处理预算，不是进程 RSS：不包含 SQLite 页缓存、调用者已有的 receipt、元数据/SQL worker 的临时分配、回调自己的模型/JSON/文件缓冲。元数据沿用原 producer 的受限类型/字段契约；本切片不声称能限制任意损坏 SQLite schema 的所有查询工作。

`maximum_elapsed_micros` 取 1～30,000,000，覆盖获取锁、读取、回调及回调返回后的检查。异步准备使用 deadline；同步消费者入口及返回后检查实际 elapsed/来源窗口。这是协作时限，**不是对任意同步 Rust 回调或 fsync 的抢占式硬截止**。原 Neuron solver 也只在有界阶段之间检查 elapsed，硬进程期限由 host 管理。

不能在一个已开始的同步回调仍运行时释放 Memory 授权锁；也不能把 `spawn_blocking` 的 join handle 超时误称为回调已经停止。本接口要求 host 选择一个有实际工作预算的同步消费者，禁止在其中重入被持有的 Memory writer；异步 worker 需要自己的有界执行槽和进程监督，不能把不受控的同步工作塞进普通请求循环。

取消或 panic 会 drop 事务并触发 SQLx 排队 rollback，不能保证锁在同一条机器指令内释放；测试会观察实际 SQLite 释放而非假设同步释放。已经进入后取消可能使调用方未收到结果，必须依赖原 durable training journal 的 UNKNOWN / completion 处理，不能用新 attempt ID 绕过原尝试。此 Memory API 本身没有创建训练 journal。

## 8 个鉴别测试的精确目标

当前是测试源码，下面没有任何通过宣称。正式资格需在独立 native input 上以 `retries = 0` 运行，记录真实收集数和结果。

| 测试 | 区分的错误实现 |
|---|---|
| `real_owners_reverse_input_order_share_one_transaction_per_owner` | 两个真实 owner，第一 owner 两个 grant；反向输入并发进入仍输出相同规范来源顺序，避免逐 grant 重复事务或调用者顺序锁死 |
| `summary_grant_exposes_only_summary_and_owner_checked_citation_commitment` | 短授权摘要引用更长私有原文；公开返回仅摘要+承诺；精确内容预算可进入，少一字节拒绝；原引用正文改动而 hash 不改必须拒绝 |
| `exact_consumer_purpose_policy_and_memory_revision_are_required` | workspace、consumer、Recall、参数 scope、artifact consumer 错配不能进入；原 owner 合法续签 policy 或修改 Memory 后旧 receipt 不再进入 |
| `duplicate_owners_grants_and_oversized_batches_never_enter` | 同 owner 的两个独立 fleet 数据库不能合并成一份当前权威；重复批次/重复 policy/17 grants 均在 consumer 前拒绝 |
| `original_revoke_is_excluded_until_consumer_releases_real_transaction` | 第二个真实 `CognitiveStore` handle 调原撤销 API；闭包期间实际 SQLite busy，释放后相同撤销成功，下次消费者拒绝；没有另造撤销 Mutex |
| `later_owner_failure_releases_earlier_owner_without_consuming` | 后一个 owner 已撤销时 callback 为零；先前已获取 owner 的原撤销随后能在有界等待内完成 |
| `callback_overrun_retains_outcome_and_never_claims_no_work` | 刻意让一次真实同步回调跨过一秒协作限额；保存一次真实 outcome，同时返回时间错误，不能伪报零次消费 |
| `cancellation_while_waiting_for_later_owner_releases_acquired_transaction` | 第二 owner 被真实事务占用，观察第一 owner 锁已取得后取消；等待真实 SQLite 释放，callback 必须为零；不把取消当作同步 rollback |

锁测试仅在测试的真实第二 pool 的五个既有连接上设置 `busy_timeout = 0`，以辨别 SQLite busy。它没有替换数据库、原撤销逻辑、owner 或权限判断。引用破坏测试在一次性临时库中删除 append-only update trigger 后改动正文，明确是 corruption 注入。

## 实际源码改动与预定资格

`shared_experience.rs` 将旧 read 中的原 policy 和 current-Memory 检查提取为两个私有事务方法，旧公共 read 仍按原顺序执行 policy → Memory → commit → 时钟复查。`cognitive_retrieval.rs` 仅把原 `read_citation_tx` 的可见性变为 crate-private，避免在新消费者复制一份 citation 验证器。`lib.rs` 明确导出六项新 API。新行为及其八个测试分别放入新 sibling 文件。

没有修改 Cargo 依赖、Bazel inputs、schema、原 grant 字段、原 Replay purpose、raw/strict 数值 profile 或已资格的 ModelUpdate verifier。

建议 native gate 是原 `codex-hepta-memory` 全包加这些新测试，因为两个共用事务方法也承载旧 read 行为。先完成静态独审和输入冻结，再按 root 队列安排原生 formatter / scoped Clippy / 一次完整 package 测试；最终 fix/fmt 后核对 passing 源字节，不通过重复测试掩盖修复。具体资源与 job identity 待唯一 runner 分配，此文档不虚构命令执行结果。

## 仍须接上的生产边界

1. **真实 current owner 选择与 rollback**：本切片接收真实 store；同 ID 不同库不能在一次批次混用，但它没有替 host 证明选中的库就是外部 witness 指定的 CURRENT。原 `open_with_recovery` 与完整 logical-cut witness 的正确使用仍由 host 保证，不能回退到 legacy open 来绕过失败。
2. **明确授权 payload → 实际行**：需要一个独立 profile，把被授权 Memory payload 解成真实训练/retention 行，并从私有 canonical SourceSet material 得到可核验的行视图。不能接受调用者只声明某行属于某 owner，也不能把 context 数量当成用户/grant 数量。
3. **完整 usage / scope / budget 绑定**：每份 grant 的 policy revision、Memory/content/citation 承诺、consumer/workspace、参数 scope、artifact consumer、expiry 都须进入真实 SourceUse observation；它们和 actual row cover、parents、完整 strict material 以及全部预算一起被 ModelUpdate use 绑定。
4. **实际 model 消费**：下一 adapter 要在本 entry 借用范围内实现原同步 source owner，并在真实 `CellHeadSourceSetModelUpdateLeaseV1::with_model_update` 内做最后时间复查、拟合和 completion。已发布的独立 ModelUpdate token 不会被这份 Replay 取代。
5. **后续采用与 FinalUse**：锁释放后原撤销可以立即生效。输出不是持续 current 能力；发布、runtime adoption、FinalUse 和撤销传播仍需各自真实 owner 的入口检查。撤销也不会自动从已生成参数中删除来源影响。

本阶段闭合的目标是原数据库内的 source 变更与受限同步消费之间的串行化接口；上列边界必须各自通过实际接线和鉴别测试，不能用更多声明性摘要掩盖。
