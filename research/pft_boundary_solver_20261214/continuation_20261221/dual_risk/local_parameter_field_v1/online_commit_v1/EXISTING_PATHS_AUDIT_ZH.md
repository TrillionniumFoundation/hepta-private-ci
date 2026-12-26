# 已有候选提交路径核对

## 范围和结论

本次读取的是本地 Git 对象中的提交 d2348365f9ba8a26f1dee98b100537e7d87c2d1b，不以 sparse checkout 的文件缺失判断模块不存在。对相关文件名和 parameter bank / risk budget / bank revision 关键词检索后，逐段读取下表源码。完整字节数、Git blob 与 SHA256 在 EXISTING_PATHS.json。这个限定审查不代表所有远端未合并分支均不存在类似实现。

仓库已经具备 owner/CAS、发布恢复、当前读、候选绑定和独立 selection。没有在本次读取路径中发现把固定 μ/class、随机评估的预占 b/η、全局剩余额度与整个 bank revision 合为一个原子接纳状态的实现。online_commit_v1 因而只补一个独立、可运行的最小研究账本，不替换既有发布/权限模块。

| 已有路径（均相对仓库根） | 本次确认的能力 | 本版如何对齐 |
|---|---|---|
| codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs | expected-head CAS、同操作回放、ID 冲突、确认丢失后 receipt 查询、同 cell/shared base 约束；状态为内存容器 | 保留同 ID 不同内容拒绝与未知结果查询语义；新增 SQLite 持久计划/全局额度 |
| codex-rs/hepta-learning-artifacts/src/owner_service.rs | Prepared→PayloadDurable→RegistryDurable→WitnessDurable→Acknowledged；未知恢复会栅栏其他操作；重新检查 predecessor 等 | 不绕过生产 owner；最小账本把自身 payload/head/receipt 放进一项 SQLite 事务 |
| codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs | checkpoint、batch measure、metric/layout/boundary/dataset、generation 身份绑定；不宣称数学正确性或激活权限 | 同样把身份一致性与风险真实性分开 |
| codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs | 当前 head 验证、不可变 snapshot；点时读取不是后续执行期间的锁 | 支持完整 current view 和指定旧 revision；不扩大为推理期间全局锁 |
| codex-rs/hepta-learning-artifacts/src/pft_parameter_shard_storage.rs | 单文件不可变/fsync；跨文件事务和恢复由 host 负责 | 本次小 payload 与账本放进同一个数据库；不代替大 shard 分发 |
| codex-rs/hepta-learning-artifacts/src/selection.rs | 独立 selector、当前 head/objective/support/compatibility 绑定；selection 本身不给 activation/canary/promotion 权限 | 研究账本的 COMMITTED 仅表示一致性提交 |
| codex-rs/hepta-memory/migrations/0016_atomic_semantic_commits.sql | 不可变原子提交标记与外键 | 使用不可变 snapshot/终态及外键，仍为独立研究 schema |
| codex-rs/hepta-memory/src/operation_claims.rs | SQLite BEGIN IMMEDIATE 写事务模式 | 复用同一事务模式而非另造锁服务 |

尚未接入生产 adopter/owner、权威 registry、真实运行 bank 和持久分布式服务。将来接入时仍需设计跨数据库/对象存储的整体提交协议；单独把本账本写为 COMMITTED 不足以证明其他系统也已原子采用。
