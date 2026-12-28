# 实际 Memory 当前状态锚：候选验证协议

本协议在运行该候选的原生测试前冻结。实现是 Unix 宿主的有限单 owner Memory 来源封装，不是独立有用性、Native provider 捕获、Foundation model 或 20 小时守护进程的证明。

## 原漏洞与选择

只在 SQLite commit 之后保存新 anchor，会留下本地已写、外部仍旧的窗口。崩溃后恢复旧数据库与旧 external anchor，就可能把已过时状态当作 current。候选在任何实际 mutation 前，先通过真实 kernel registry 的 dispatch boundary 持久化外部 Pending。之后只有原 live owner 的 mutation 与 exact recovery_anchor 成功，并且 Pending→Current CAS 成功，才能返回成功。

Pending / Provisioning 的冷启动一律拒绝。没有自动补发、拿 previous anchor 当 current、在疑似备份上重新取 anchor、清空外部文件或降级 legacy open 的代码。这个 v1 提供安全拒绝，不提供中断 Pending 的通用可用性恢复。需要恢复时应另行设计能鉴别原操作的认证 reconciliation；不能事后把该尚未实现能力算作已闭合。

## 实际权限

RegistryMemoryAuthorityV1 接收实际 AuthorityLeaseVerifier 和 HostClock。root/agent/registry owner/owner epoch、外部 cut owner 与 custody 声明、实际 consumer workspace、精确 Replay parameter scope 都绑定到真实 registry lease。没有 AllowVerifier 或 fixture issuer 构造路径。ProductionAuthorityLease 的 fencing 材料只在实际 opaque current token 被原 verifier 消费之后产生；每次验证仍查询原 registry 和时钟。描述性 JSON 反序列化丢失 token，不能通过。

这个适配器是实际 operator 的 kernel-grant 桥接，不宣称第三方签名或外部独立效用。它的 scope 将 mutation 的权限线性化点明确规定为原 registry revocation mutex 下的 Pending CAS；之前提交的撤权阻止 admission，之后的撤权阻止新的 admission，已接受的有限本地操作不会偷偷重试。Current 保存是该原始 intent 的完成记录，不是重新授权。

## 真正初始化和冷恢复

宿主必须先建好 canonical、private agent parent；cognitive root 必须不存在。外部 FileAuthorityFrontierStoreV1 以真正 create-new 初始化一次 Uninitialized，并放在 Cognitive rollback 域之外的明确独立 custody。scope 中的 custody digest 只是部署声明的绑定，不能证明物理独立；部署收据需要记录真实目录/owner。

initialize_absent 先把外部状态置为 Provisioning，create-new cognitive root 并 fsync 父目录，调用原 bootstrap 生成初始 schema，取得 coherent exact cut 后关闭全部 SQLite 工作与初始 fence，发布 Current，再走实际 open_with_recovery 才返回 owner。任何原目录、失败或不确定状态都不会回退 bootstrap。

open_current 只接受真实 external Current，调用原 retained-descriptor SQLite recovery，核对恢复后 authority 与 external frontier 仍一致。相同 cut/相同 fencing token 的目标文件若已存在，原核心可能拒绝重复 destination；宿主应发行新的真实 lease revision，而不是本地随机造 token 或换目录冒充恢复。

## API 与宿主接线

HostCurrentCutMemoryV1 不暴露 raw CognitiveStore，也不可 Clone。支持 append_source、create_memory、grant_shared_experience、revoke_shared_experience 四种受限 private/self-Replay mutation。每次都经过同一 gate，所有错误或取消保留 Pending。它没有 ProductionDurableWriter 通用 effect/outbox 入口，因此也没有把该 writer.open 内部的 lease mutation 放到 gate 外。

with_replay(consumer, target, rows, expected_uses, budget, callback) 在内部构造单 owner 的全部原 policy shards，继续调用原 with_cell_head_memory_replay_v1。它原样返回 SharedReplayConsumerOutcomeV1<Result<T, CellHeadTrainingErrorV1>>，保留 callback result 与 source_postcheck。真实 ModelUpdate 仍由原 typed entry 的实际独立 model lease包围；没有因 current-cut 成功就授予训练、adoption 或 FinalUse。

scope 的 Replay target 可以在 teacher 输出前，从 parent/binding/head scope/consumer 得到，不依赖标签。宿主必须在 dataset 消费私有 sample 之前保存全部原 prepared/capture，所有失败保留原 attempt；本封装不负责重复发送 teacher。

## 预定原生验证

组合基线：TrillionniumFoundation/hepta-private-ci 的 integration/observed-cell-learning-20261206-dcd2，执行前由 source manifest pin 具体 commit。仅叠加三个新 rs 文件与 lib.rs 导出，不改原 Memory/registry 实现。

八个测试全部使用实际 AuthorityLeaseRegistry、FileAuthorityFrontierStoreV1、HostAnchoredAuthorityClockV1 与 SQLite：

1. 实际 source mutation 后关闭，再用保存的 exact cut 与新实际 lease revision 冷恢复。
2. 保存原 SQLite image、成功继续修改并推进外部 cut、仅回滚 Cognitive image 后真实 recovery 拒绝。
3. 分别构造 Pending 后尚未 commit 与已真实 commit 两种崩溃边界，均冷拒，永不回填旧 Current。
4. bootstrap 已存在目录拒绝并保留 Provisioning，不能同 scope 静默复跑。
5. 实际 registry 撤权拒绝后续 mutation 和冷恢复。
6. 错 epoch/custody/workspace/target/registry owner 与 token 缺失的冷 JSON 拒绝。
7. source、Memory、grant 与 revocation 分别使独立 cut 前进。
8. 原 Memory API 返回失败后保持 Pending，不因“看起来已回滚”发布 previous。

第三项是实际 durable 状态的确定性崩溃边界注入，不声称执行物理断电。测试数据全部为明确 authored local qualification，不是真人 provider 轨迹。此轮不重新跑此前全部旧包，也不以 setup 或编译成功代替八项实际通过。

## 成本和部署边界

每次 mutation 执行一次原 exact-cut 全逻辑状态扫描及两个独立 CAS。FileAuthorityFrontierStoreV1 当前最多 16 MiB，读取/CAS 会核对全历史；HostClock 还有自己的独立 floor 成本。必须把这些成本与权限、编码、fit 分开实记；满库/不确定只能 fence，不得清空、截断或临时压缩历史。

保证依赖所有该 owner 的 mutation 均经过这个私有封装，及外部 cut、registry frontier、clock floor 的实际独立 custody。整体同时回滚所有信任根或恶意宿主管理员不在检测承诺内。原生测试通过后仍需把 Chain 的真实 private-pair→Memory/ModelUpdate 编排切换到此 owner，并在实际宿主配置上验证；fresh-only 原测试不能倒推该冷恢复路线已部署。
