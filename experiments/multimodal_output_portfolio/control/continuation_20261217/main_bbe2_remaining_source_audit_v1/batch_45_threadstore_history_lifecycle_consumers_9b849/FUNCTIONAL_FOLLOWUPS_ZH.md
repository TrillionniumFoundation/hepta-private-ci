# B45 普通功能合同后继与 F44 回归入口

## F45-01：recency advance 合并和依次应用的差异

三份本批完整阅读原件构成调用链：

- `codex-rs/thread-store/src/types.rs`，Git `1fa0b7dbfd9839e24e50c09c5f601813ea3765b4`，702–703 将 `advance_recency_at` 定义为至少推进；793–795 直接以 incoming Some 覆盖当前值。667–671、759–764 又将 merge 描述为普通字段 presence replacement。
- `thread_metadata_sync.rs`，Git `6d71ec1a9a826233651b205ab213d75bc24facf2`，125–152 保留未成功 patch/generation，155–187 在 TurnStarted 上取当前 Timestamp，并在 331–339 合并到待写集合。源码没有断言 pending 两个时刻一定非递减。
- `local/update_thread_metadata.rs`，Git `7751ebff22ecfc52a6bb5c8b907da42799766a2c`，32–45 合并 staged/incoming；334 保存合并后的唯一值；398–402 用于首次 row，519–529 用于既有 row 的 touch。

纯合同推理：若一次尚未完成的请求携带 a，后续待合并请求携带 b 且 b<a，当前 merge 只保 b。若“至少推进”的动作按依次应用语义组合，应保 max(a,b)。即便存储 touch 本身对已写 recency 单调，已在合并层丢失且从未持久的 a 也无法由数据库恢复。这里未执行例子、未更改系统时钟、未做故障或漏洞复现；影响条件是合法待写时间可能逆序，当前源码没有排除此条件。

最小后继设计：只对这个动作字段合并两个 Some 的最大值；incoming None 保原值；普通 name/title/clear/git 等字段仍按现有 presence 合同。同步修订两处“every field literal/present replaces”的注释，使该例外明确。如果产品确实要求后一次请求撤销尚未执行的较大 advance，须把这项语义明确成合同并由调用方保证；本批不擅自替产品选择，也不把建议标作已修。

普通回归需求：ascending/descending/equal 两个时刻、incoming None、None→Some，以及与普通 clear 字段同时出现的合并；本地 staged patch→incoming→SQLite 可加一个合法正常持久消费例检查。但需先核 Timestamp 的现有比较 API 和原 crate test wiring，不能把本设计当编译通过。优先级低于 ROOT 已指定 F44 实际补丁验收。

## 容量和迁移边界

`local/thread_history_materialization.rs` 83–101 按当前未投影 byte_count 一次分配 Vec。`rollout_migration.rs` 的 bounded streaming 并不约束这一不同入口。若后续需要容量合同，应显式定义单次 catch-up byte 上限或有界 carry/完整行流，并保持当前 pending rejected line、paired byte/ordinal checkpoint、writer/lifecycle 串行和 SQLite 事务语义。不可通过跳过更多内容或放宽 owner 来达成容量目标。本批没有运行容量场景，亦未定位为任何既有超时/OOM 的根因。

迁移 deliberate skip 策略已有测试，不在本批改成另一个科学采样算法。训练消费者应分别记录原始来源、canonicalization/drop policy、有效模型输入与实际 codec payload 身份；未来若加统计，应显示丢弃类别及数量，而非把 Migrated 伪装成无损证书。

## F44 测试源码的既有合法基础

- `local/test_support.rs`，Git `e7b014b43b073c475f4a9bf6f29fa7e8268f895d`，131 行，完整原 B44c016 已读；仅临时目录正常 SessionMeta/SQLite fixture。
- `local/thread_history_materialization_tests.rs`，Git `7ec8d270fc1ce6a279d68d5976a78761891cd458`，839–921 正常 cancellation ownership 回归持 ancestor writer guard、等待 source materialization、abort 调用 future，并检查 reservation 在后台操作结束前仍保护 source。924–1001 检查 PreparedFork reservation 不阻塞源正常 append、直到 child reference durable 才交接责任。
- `pending_thread_metadata_tests.rs`，Git `6811a0b3af495d6a3f628c50ad4a1bdda4f969eb`，已有 pending metadata 正常消费/清理回归。
- 原 F44 生产 postimages 和设计仍在 B44 DEL `db48feb866ceb1c035a4ee7f6cab17c8187b5bd6`；本批未覆盖或改写它们。

F44 后继测试应采用已存在的 ThreadStore adapter 和显式 Notify/oneshot 同步观测普通初始化等待，不依赖网络、恶意输入或权限变更；用 Drop cleanup 请求和实际 adapter 收到清理两层断言区分责任与终态。显式 Err 路径只清理一次，失败原因不变。测试补丁、BUILD/模块声明和完整 pins 将在独立后继包交 ROOT；本文件只是准确入口和设计，不是该包的完成声明。

ROOT 独占执行与发布。遵循原仓 `AGENTS.md` Git `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`：格式用 just fmt，修整/scoped gate 沿既有 just fix，Rust 测试用 just test；不直接 cargo test 代替。现阶段未新增依赖，不能虚报 MODULE.bazel.lock 已更新或任何测试已通过。
