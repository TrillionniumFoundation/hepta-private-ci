# R7：原始 Policy/Ledger owner 与异步 Memory 的最小组合

本次变更从 `5978026634ab21f1544b4b9d4df8e31f1348078e` 的独立 worktree 开始；不修改已封存工作树，不接入伪造生产 issuer，不修改 R2 Observer/capture 分支。范围是单个配置中的 `IntuitionPolicyLearningSink` 与既有 Memory owners 的库级组合。

## 实现边界

新增 `with_policy_owned_cell_head_reserved_memory_replay_v1`。首先核对 host 固定配置的 agent/generation 及配置中的 sink **Arc 身份**，不是 owner 字符串或 trust digest 相等。随后等待原始 Memory 的有界 `BEGIN IMMEDIATE` 排他。只有进入 Memory 的同步 consumer 后，才尝试原 sink 的 `try_with_writer`；Busy 与 Poisoned 分别拒绝，绝不取出 poisoned guard，也不使用快照回退。所有描述组均绑定这一实际 writer。

原 reserved binder 提取为同步私有函数，原 relation checker、完整 dataset/rows 绑定、fresh authority clock、authority window 后检和 Memory 预算复查保留。调用者 callback 仍是同步受借用约束的 `FnOnce`，不能返回借用 live entry 的结果；可信库调用者必须遵守不 `block_on` 外部 issuer、不重入原 owners、不逃逸借用工作的约定。该接口没有声称能阻止任意 Rust callback 主动阻塞或自行调用其他公开阻塞 API。

正确的两阶段调用是：在第一轮真实 Memory/Ledger 边界创建原 journal 的 preview，返回并释放双方 owner，再在锁外取得外部签发的精确 ModelUpdate grant，最后重新进入同一组原 owners，对同一 witnessed journal 执行 `admit(...).run()`。第二阶段重新读取当前源，不缓存第一阶段的 current-authority 判定。

## 真实组件验证

采用既有 durable Ledger、SQLite Memory、witness journal 与 numerical fixtures，不生成替代的 production authority。新增六条用例：

1. 两阶段 preview/签发/run；外部 await 时双方锁已释放；journal 两次 CAS 同时观察 Ledger busy 和两个 SQLite 原 writer busy；完成后实际 oneshot 投递失败，冷开同一 journal 拒绝重复 fit。
2. 相同 trust/owner 标签、不同 writer/journal 的 sink 不能替换配置 Arc；generation 不匹配不能进入 callback。
3. 实际 writer 被另一线程持有和实际 mutex poison 均在 callback 前分别拒绝，无 fallback。
4. preview 之后向同一原 Ledger 追加合法签名 correction，第二阶段读取当前源并拒绝；原 journal 仍为空，没有训练 receipt。
5. 原 SQLite writer 占用时取消 acquisition future，Ledger 没有被占用，callback 未执行；释放后新调用可读取原 grants。
6. 真正完成并持久化训练后消耗同一个 committed Memory budget，保留成功的历史 outcome，独立返回 source postcheck 失败；不通过切换 budget 制造不可能状态。

同时运行既有 `reserved_decision_memory_replay` 与 `cell_head_memory_source_owner` targets，检查原 API 与 binder 提取没有破坏既有行为。测试通过与否以完整原始日志和 command receipt 为准，本文不是通过声明。

## Native 验证约束

使用既有配置 host `desktop`，独立 source `/home/qian-qi/hepta-r7-owner-f0372/source`。借用原有 cache 前必须取得其真实 `runner.lock` 的非阻塞排他锁，检查 device 2050 / inode 55876396；cache 目录 device 2050 / inode 55856850。不得创建替代锁，也不编辑旧 source。Rust 1.96.0，`CARGO_BUILD_JOBS=2`，CPU quota 200%，MemoryMax 16 GiB，nice 5。`--locked --offline`；不新增依赖。

Native 可用 Git object 基线为 `8663927d75e653dd1c329a25e9eed623b1a04b67`，叠加固定本地基线及本次 build sources；历史 `qualification/` 证据不参与构建，明确记录排除集合和投影 tree。**不宣称该 native 全树就是发布全树。** 每次 gate 保存源前后 SHA-256 清单、命令、日志、墙钟和子进程 CPU。失败不覆盖、不删除。按仓库 AGENTS 使用 `just test`，后续执行 scoped `just fix` 与最终 `just fmt`，不在最终机械 fix/fmt 后重复测试；最终源与受测源的差异单独核验。

## 尚未闭合的边界

- `require_identity` 核对静态配置，daemon 当前生命周期、入口队列、超时/重试/关机策略与 journal 路由仍是外层 host 的职责。
- 尚无多 Ledger owner actor 或全局调度；该函数只接受配置中的一个 sink，可组合既有受限 Memory owners。
- R4/R5 的实际生产签发服务、原始轨迹到训练行的生产生成器和 daemon 自动训练入口不由此函数产生。
- 丢回复测试覆盖真实 durable result 的手工 oneshot 投递失败，并非 daemon 通道端到端验证。
- 已覆盖 acquisition 取消和 completed 后 postcheck 超时；未注入 Memory rollback await 中途取消。该位置若取消，必须按原 journal readback/UNKNOWN 恢复，不能推断未训练、分配新 journal 或自动重训。
- 同步 relation 前缀工作和 fit 不能被 async timeout 抢占；既有预算是协作式限制，没有 O(1)、硬实时、PoUW 有用性或 foundation model 结论。
