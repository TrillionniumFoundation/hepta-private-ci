# Stage B：真实有限动作材料到原 durable single-fit owner

状态：**SOURCE_ONLY / 未格式化 / 未编译 / 未运行**。这份候选没有并入当前 Provider / Finite 资格源。完整 before/after 与实际 Git blob 在 `SOURCE_IDENTITIES.json`；完整补丁在 `SOURCE_DIFF.patch`。原 Stage A 七文件保持其独立冻结身份，不在 B 中重复覆盖。

## 实际父与依赖

Neuron 接口来自已发表 `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`，再依赖 Stage A manifest `974ca0cc4e8a6f910ef4e05547f7f0cd8c9492b39310b2ba61d1a4d873e3ebe5` 的显式 numerical recipe、严格 legacy request 拒绝、新域冷回读和无授权 preview。B 改动的五个既有 Rust 文件逐字来自 Finite formatted manifest `26f78ff22a39d4b24991c8611e53885c77a358161f005ee0f35569602996a494`；Cargo 原件来自 worker24 的实际保全字节，不将该混合来源宣称为完整 main494 树。

Memory 合成目标是已发表 `1ee3c849dffe7a7cf6e4f7f1e233d39db5e8c2d5`。这里复用的 SharedExperience 公开 getter、当前读取/重新验证、grant/revoke 契约已按固定 main494 原函数核过；没有修改 Memory、Contracts 或原授权 owner。Worker 已直接依赖 Memory、Contracts、Neuron、Tokio；本片只显式增加既有 Tokio 的 `sync` feature，没有新增 crate/version。Cargo 变化仍需要唯一执行者运行仓库原 Bazel lock update/check，实际 lock 结果尚未知，未手工伪造 lock 或借旧通过。

## 真正调用链与默认条件

已启用的 Finite producer 在原发送之前，按真实 TurnStart 计算 ByteClass64，并由原 SharedEncoderOwner 产生 private batch，冻结 canonical parent、generation、encoder/profile 和 action 顺序。目标必须来自同一次真实 connection/thread/turn 的 private finite final answer；之后经过显式保存和真实 Memory 当前 Replay。

B 新的 `NativeTurnObservationOwnerV1::prepare_finite_training_material` 只接受该 owner 中仍保留的实际 request ID 与 private Replay handles。它在原 capture mutex 内选择并克隆有限输入，随即释放锁；所有 Memory await 均在锁外。每次最多 32 行，training 与 retention 都必须非空，重复 request ID 拒绝。调用方不能传数值 row、自由标签、所谓已验证 JSON 或自报 source permission。两组实际物理 row 和完整原输入关系仍由原 private sample producer 核对。

这个入口是显式 embedding API，原 run 默认不调用它，没有 CLI 自动训练、模型可见 grant 工具或生产 ModelUpdate issuer 安装。真实调用者测试扩展了原 Agentd/App Server transport fixture，而非构造 RemoteObservedEvent。测试 provider 仍是原 mock server；新增恰两次真实请求，之后所有 Memory、权限、fit、查询控制都不再调用 teacher。

## 材料并非授权

Source material 根据每个真正的 current Replay 读重新取得实际 one-hot 动作。原文本由 private input 保留，行 ID 沿用原物理观察身份，policy revision 或再次读不会把它变成新贡献。`source_digest` 仍绑定原 profile/parent/input/output 关系。组件没有跨所有训练事务的全局 row-credit ledger，也没有 reward/value/uncertainty 教师；明确的 no-utility-credit domain 只是数据声明。

这里的 SourceCut 是**最多 32 次依次完成的原 Memory 事务读取**的有序承诺，不是同时刻的 SQL snapshot，不是全局 Memory checkpoint。`revision` 是所选实际 policy revision 的最大值；完整 policy ID、scope/consumer/expiry/content 等通过原 private Replay binding 与各完整 sample 承诺保存。合成 authorization ID 是这组实际政策的稳定名字，不是新签发的政策。后续两次 journal 回调都重新读取这组原 owner；不能由该摘要反推出任何使用能力。

Numerical binding 由实际 parent 与 frozen profile 重建，而不是接受两个 recipe 摘要之一。Source 与 Model 两侧均核完整 binding、actual parent、consumer/cell、原代与相邻候选代；旧 sparse recipe 不能进入。原 V1 `head.generation == batch.generation` 未删除。Retention 候选代 batch 由真实 ByteClass64 identity owner 对保留的实际数值重新 encode，不把旧 batch 改标签为新代。原 learner 的数值、去重、retention、参数数量和预算检查继续执行；16 actions × 65 参数仍可能被原 1024 参数门拒绝。

ByteClass64 是丢失词序信息的固定词法 baseline。有限 action schema 明确改变教师的输出契约。它们不代表任意自由文本 agent 的模仿已经实现，不声称恢复隐藏线程状态或 hidden reasoning，也不冒充 witnessed sparse Cell checkpoint。

## 非授权 preview 与精确 ModelUpdate 消费

Executor 的 prepare 使用调用方已经打开的**原 journal / 独立 witness / owners**，通过 Stage A 的真实 `journal.preview` 生成完整 intent。Preview 仍为 DENY_ALL。健康检查会读取 witness，失败还可 fence 原 owner；无授权读取不等于无 I/O。这里不创建 journal、Registry、authority DB、lease 或 source policy。

外部 issuer 若确实愿意授权，必须对 preview 的完整 use digest 签发/安装原 AuthorityLease：purpose 固定 `cell.action-only.fit.v1`，destination 固定 `hepta-neuron.cell-head-training`，scope 明确含真实 consumer/workspace、training owner、Cell scope/principal、parent/profile、binding 与 numerical recipe，payload 是完整原 owner use digest。旧 fleet.allocate、provider Allow、Recall/Replay 或旧 sparse lease 不能替代它。

生产 adapter 仅接收原 AuthorityLeaseVerifier。它读取实际 lease/frontier，检查 epoch/revision、完整 binding、时钟、撤回和前后 current frontier，复用原 `verify_use` / `with_verified_use`。该 verifier 的 trusted clock、external durable CAS frontier、真实 issuer 身份、current parent 策略均是宿主的外部前置条件；本片没有制造这些信任。没有精确 lease 时真实原 admission 拒绝。`with_verified_use` 的 owner 锁只覆盖原短 consumer-entry 检查，绝不跨 Memory await、磁盘 commit 或 fit。

## 单次执行、等待取消与资源生命周期

Executor 显式配置 1..=4 个共享槽。prepare 的纯构造/preview 工作和 start 的原 journal/fit 工作使用 blocking pool；full capacity 立即拒绝，没有排队或自动重试。一个独立 async task 服务同步 journal 的最多两次实际 Memory 回调；它不依赖正在等 fit 的 actor 来回服务请求，也不在任何 owner mutex 内 await。

每组 Memory 读使用 5 秒的 async timeout，blocking 回调最多等 6 秒；这不是全进程硬 CPU/墙钟保证。原 fitter 的阶段预算保留，硬进程限制仍由 host 承担。材料行数/原 64 KiB 文档/原 1 MiB 数值域是单材料的 payload 上界，不是整个进程或调用方复制的 RSS 上界。

作者自审发现并修正：如果仅 blocking worker 占槽，worker 超时而 async reader 尚未获调度时，reader 的材料可能在槽释放后继续存活。最终实现让两 task 共持同一个 permit，handle 同时保留两个 JoinHandle；只有两边均结束才返回 Finished 或移交原 journal。没有 Arc 循环。丢弃 wait future 保留同一 handle；丢弃 handle 本身可能 detach 已开始的工作，但仍持槽至真实任务退出。

`start` 消费 non-Clone attempt，调用原 `admit(...).run()` 一次。Source/Model 在 admission 之前及 fit 之前分别读取；读失败、权限变化、timeout 不会生成第二个 permit。取消等待不表示工作未发生。query 只接受完整原 request，返回 Running 或同一次历史结果，不重新调用 fitter。原 witness 丢 ACK、journal 失败、panic 等恢复仍使用原文件/owners/独立 witness；不能用 query token 重建权威锚。Cold record 不会恢复 private input、Replay handle、learner 或 live permit。

这两个 owner 的顺序读取不构成跨 Memory/Authority 的原子授权。即使 fit 前最后一次读成功，撤回仍可能随后发生，原 fit/commit 仍可能完成。后续停止读取/采用与清除已经写入参数的信息必须分开：后者需要 artifact 停用、重算或真正 unlearning，本片都没有实现，也不能反向改写已发生的 attempt。

## 实际测试发现与边界

没有新增独立 `#[test]` 名称；新控制由原 Unix `native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone` 真正调用。不能把 helper 定义数计作 PASS，后续必须由原 whole worker gate 实际发现并执行这个入口，以及原 source-built Codex CLI / transport 前置依赖。

材料层单独检查真实两输入、重复/缺失输入、budget 上界、foreign Memory owner、当前 Replay 撤回与 DENY_ALL。执行层使用真实 SQLite Memory、原 AuthorityLeaseRegistry、测试管理员独立文件 CAS frontier/clock、原 FileAnchorWitnessStore 和原 CellHeadTrainingJournal：缺 lease/错用途无新帧；真实 admission witness 后撤模型或撤 Source 保留 AdmittedUnknown；等待 timeout 后同 handle 继续、第二个实际准备被容量门拒绝；一次 fit 的原 receipt、两帧、重复 query、冷回读及拒绝再次 admission。样本/producer 没有用公开 DTO 伪造。

暂停器只在真实 witness 已完成 CAS 后延迟其 ACK，并使用 RAII 与有界等待释放。这个测试不模拟断电，也不声称实际覆盖了 async runtime 完全停止调度的资源极端；该共享槽修正仍需源码和后续原编译裁定。

## 自然审查/落地分层

完整组合先冻结，后面按真实行为重建 B1/B2：B1 为实际 current source-material、必要 private getter/导出、真实两请求 transport 与独立材料控制；它明确没有 fit。B2 增加 async reader / bounded blocking journal / exact lease consumer 与权限、取消、冷历史完整控制，以及 Tokio sync feature。Stage A 是独立的 numerical recipe / non-authorizing preview 基础。最终组合若通过，资格只属于实际最终字节，不能分配给未独立运行的中间阶段。实际格式化行数尚未知，不能用当前短行估计充当最终 AGENTS 大小门。


## V2：实际 Candidate 与参数变化控制

本版本仅增加原真实两请求测试中的断言；11 个其他文件逐字等于冻结 V1。
原 `CellUpdateOutcomeV1` 没有 Accepted/Adopted 状态。测试要求实际
`Ok(Candidate)` 和 `Some(artifact)`，拒绝仅 fit_attempted、NoUpdate 或已持久化错误。
原 fitter 只有在原冷 artifact 解码、全部 retention 输出差上限、误差增量、
原正确动作不退化、abstain/uncertainty/value 不变等检查通过后才返回 Candidate。
测试进一步断言动作权重/偏置元组真正改变，而不只是 generation 或摘要改变；
对齐实际 canonical artifact digest/代号，并检查冻结的非动作通道和阈值。
没有新增 loss 字段、重跑拟合或额外 provider 请求。已有冷重开和 exact-key
查询比较仍包含此实际 completion/artifact。Candidate 仍 DENY_ALL，不授 adoption。

这只是源码约束，尚未经过原 formatter、编译或测试。若原浮点/Q24 求解、
预算或 retention 门实际拒绝，该新增断言应如实失败；不因本静态推导改门。
真实 fixture 的父动作偏向第二项，两个实际教师输出均为第一项；value 和
uncertainty 行由 action-only fitter 冻结。未执行脚本模拟来预填期望权重或 loss。
