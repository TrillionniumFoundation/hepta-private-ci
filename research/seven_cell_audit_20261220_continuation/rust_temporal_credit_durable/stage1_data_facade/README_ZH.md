# A4b Stage 1：受限数据 journal facade

本阶段只把既有 Store<Profile,W> 包装为数据持久化接口，为后续 temporal profile 复用原文件锁、witness、CAS、fsync 和恢复逻辑提供入口。A2 temporal durable attempt 尚未在本阶段实现。

执行前合同固定于 0a2dfd1d422bca5501b059b6b3680118d16cd133；产品基础为 A4a 的 2a361f8fb985e2243dab2fb352cadf44e91debff。原 frame_store SHA-256 保持 8af6064b7a1278bf66a1a51c76b35b1e8b403e449ecd9e4bc116db33bd51df72。

## 接口与边界

CellTrainingDataJournalV1 只公开 open、binding_digest、readback、append、recover，字段私有。它没有 learner、live permit、propose 或权限签发入口。各 profile 的 transition 必须是受信实现的纯数据转换；Rust trait 本身不证明纯度，也不隔离任意第三方实现。

新固定文件 MAGIC 为 HPTXFR01，固定 frame domain 为 hepta.cell-head-training.extension.frame.v1。外部 profile 只选 extension 命名空间内的 PROFILE_ID、非零 schema 和不超过 1 MiB 的固定 payload cap；不能选择原 raw/strict 的文件头或 frame domain。header 身份包含完整 profile、schema、cap、owner bytes。owner bytes 最多 64 KiB。

append 先核 healthy、长度和纯 transition，再调用原 persist，只有成功 ACK 后更新 status。不确定错误不会返回完成成功；recover 从原两帧机制恢复数据。host 仍负责原文件、目录 durability、独立 witness 和合法路由。复制文件不是 live attempt 所有权转移。

## 实际执行

| 标签 | 结果 | ROG job |
|---|---|---|
| data_round1 | 编译失败 E0283，未执行测试 | 1a29681812c-d253-1d9d |
| data_round2 | 新 facade 3 passed | 1a29684be65-d253-1e01 |
| raw_legacy_round1 | 原版历史字节冷读 1 passed | 1a29685dd59-d253-1e23 |
| raw_gates_round1 | 现有 raw gates 17 passed，2 ignored | 1a296878c6e-d253-1e3f |

首轮失败是测试中 Journal::binding_digest 缺少 witness 类型标注，修正为显式 FileAnchorWitnessStore。生产 facade 未因该失败改变。首轮完整 stderr、manifest 和测试源码均保留。

三个 facade 测试实际使用 FileAnchorWitnessStore 和原 Store：完整两帧冷恢复、正常 schema 不兼容拒绝、完成 ACK 丢失后先拒绝 readback 再原地 recover。它们是数据格式与状态机资格，不是训练许可。新 data 临时 journal/witness 由 Temp::drop 删除；保留证据是完整测试源码、实际断言和日志摘要，不能称为另行归档的新二进制。

旧字节来自 A4a baseline 原 writer 实际生成的八个 fixture，存于已发布 rust_raw_profile_learner_port/legacy_bytes_v1。此阶段只再次冷读，并逐字比较原 journal/witness 与 canonical 记录，完整 pins 在 TEST_RESULT。没有冒充重新执行旧 writer。

17 项 raw gates 含原 Candidate、NoUpdate、错误、授权 consumer-entry、预算及恢复路径。两项 ignored qualification probes 不计入这 17 项；本阶段只显式另跑 cold probe，原 writer export 仍属于先前 A4a 收据。

所有实际测试通过 scoped just test 运行，不是整个工作区资格。构建/测试 wall time 不能用作 learner latency 或端口性能收益。最终 just fmt 之后未重跑测试；实际测试输入与最终 pins 分开保留。

## 来源与下一阶段

SOURCE_MANIFEST 固定隔离 workspace 的 306 个源码/manifest 输入。未修改现有 raw/strict codec、validator、frame store、权限规则或产品 Cargo 依赖；lib.rs 和 cell_head_training.rs 只增加新模块/导出。两个旧大文件的原内容保留，不在其中加入新业务逻辑。

新类型的回读仅是历史数据。源/模型权限、完整 temporal 材料、真实 A3 再校验、单次 A2 原 attempt 与冷 typed completion 仍由后续阶段验证，不能用本阶段的三项通过代替。
