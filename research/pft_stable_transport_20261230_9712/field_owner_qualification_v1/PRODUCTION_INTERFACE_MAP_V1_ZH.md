# 固定主线接口复核与资格适用范围

## 固定来源和阅读范围

研究入口来自公开仓库 TrillionniumFoundation/hepta-private-ci 的 research commit 266c54ab9b9d59517651cdb4076bcf31d05d34b8，field_owner_binding_v1/field_owner_schema.py，blob 5ff4e202d7172c94536083e01c95037ae41777e2。本次全文读 440 行原 Python，并全文读旧设计、资格计划和来源身份表。它是 stdlib 研究声明检查器，不是 Rust 生产 wire codec。

当前 main 只固定到 92d7285263766dce888f7d18ec46f4e5f1960fa1；不追逐后续移动 HEAD。对四个原已全文审阅文件重新取得原始内容并核 blob/bytes/SHA，同时定点复查 head、pending、readback 和恢复接口。它们与旧固定 99041e08440d9952b81fee198cb62eea6642189c 的 blob 完全相同：

| 文件 | 当前与旧版共同 blob | bytes |
|---|---|---:|
| cell_head.rs | 43e2259fd71a000c953cad69b85f024e506de1e3 | 11391 |
| shared_encoder.rs | de693d7e60bbee25ce132f63c6c93d643e65f5a7 | 11146 |
| cell_inference.rs | b81663a30ba6c5d684a43b7d83589a744bb32402 | 10815 |
| cell_owner.rs | c0e88c8b6e5eabd21429f44c298e527207393303 | 17020 |

runtime_types.rs 已有变化：旧 blob 9cc2f10905d4c702f460f5879b6eead69298fd4e 为 22425 B；当前 blob bf55f08ca67bba4525a7380bd1cdf0b4256f90cc 为 24632 B，SHA256 2a4533eb214e977bc2f7ff65f97d8e700a247a5d8789b179f10eec1d628be8df。本次全文读当前 718 行。改动加入 hia-native 条件分派到校准、配置和 tick-input helper；没有在本文件中把 Q24 model port 改成 F32 50304 词表端口。没有把未读取的新增 native helper 实现列为已审。

当前 AGENTS.md 也已全文读取；本工作只新增 research 下的 Python 合成资格和文档，不修改任何 Rust crate 或生产 API。遵循 Root 明确 SOURCE_ONLY 指令，本次不运行 fmt、test、AST、import、资格或安装命令。完整全文身份见 SOURCE_IDENTITIES_V1.json。

## 明确的生产映射

以下定位均针对上述固定 main，链接不是移动分支。

### 1. Head / shared feature 仍是不同输出类型

[cell_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_head.rs) 的 CellHeadV1（约 29–43 行）仍使用有界 Q24 特征、权重和 bias，动作宽度最多 16；evaluate（143 行起）以 i128 累加和 Q24 整数缩放得到动作相关结果。研究 field 是 F32 hidden128、50304 全词表、无 bias、三行绝对 patch。相同长度或 digest 不能转换其数值合同。

[shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/shared_encoder.rs) 的一次共享编码原则可以作为同版本 body/输入的接线参照，但其 Q24 feature 类型不接受未经定义的 F32 原字节。

### 2. Runtime 变更没有闭合 F32 vocabulary port

[runtime_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/runtime_types.rs) 287–320 行的 NeuronModelRequestV1 / NeuronModelOutputV1 / NeuronModelPort 仍以 feature_vector_q24 与 drive_q24/prediction_q24 描述输入输出，并要求真实 invocation 证据。554–589 行 validate_model_output 核 model、weights、tokenizer、preprocessor、quantization、runtime、device 和 encoder/head 身份，以及 state_width/Q24 范围和输出摘要。

上述三个精确片段——request/output/port、AnchorWitnessStore trait、validate_model_output——分别与旧文件逐字比较相同。新文件中 cfg(hia-native) 分派不等于该研究 field 已获得真实 ModelPort，更不等于已有 50304 token 输出认证。

### 3. Durable intent / readback

[cell_inference.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_inference.rs) 的 infer_cell_with_clock（92 行起）和 recover_cell_inference（163 行起）要求原 pending、snapshot、request、deadline 和 host queue 信息一致。readback 不重新执行模型；过期结果保留实际费用并按原决策合同处理。研究 validate_inference 只验证声明间这些关系。它不执行 durable admission、不读真实 clock/lease owner、不认证 receipt，也不解决校验后到派发间的竞态。

### 4. Owner / CAS

[cell_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_owner.rs) 保存有界 partition/pending 状态，并检查 snapshot、operation、frontier 和实际 proposal 关系。其内存 owner 不能自动称为跨主机持久存储。runtime_types.rs 的 AnchorWitnessStore（367–378 行）明确由真实实现负责 scope/generation 认证及 durable compare-and-swap。

本次没有新造这个 trait 的假生产实现。consistent_publish_CAS_plan_only 接受的只是 expected_snapshot_binding 与 successor 共同一致的计划，返回 mutation_performed=false。stale case 只证明旧 expected binding 不接受变更后的 snapshot，不证明真实竞态或原子磁盘写入。

### 5. Outcome / rollback

原研究 schema 绑定 Outcome 的 ledger owner、run/scope、subject bundle/generation、terminality 和 receipt 引用；它并不认证活动 Decision、签名、权限或账本事实。此次所有记录的 authority 均为 TEST_ONLY，禁止把任一合成返回上传为生产 Outcome。

回滚计划必须在新 generation/epoch/revision 引用 retained payload。资格覆盖错误 payload、旧 generation、缺 retained、错误 evidence subject 被拒绝，并保留原输入 SHA。真实失败写入后的 read-only recovery、日志/witness 一致性和原子 root swap 仍需未来明确的 owner 实现与单独准入。

## 可以和不可以据本资格得出的结论

若未来唯一资格通过，可以声称原冻结 schema 对本次 64 个有区分力合成接口调用给出预定完整返回或拒绝，并保持所传声明不变。不能称其完成以下事项：

- 认证真实 field、lease、permit、witness、Outcome 或 payload。
- 安装真实 owner，改变活动模型/Cell/NDU 或跨主机发布。
- 把 Q24/16 动作接口映成 F32/50304 词表接口。
- 证明任何真实并发、断电、partial journal、network partition 的原子性。
- 将旧固定12球、同一个 W1 的 schema 悄悄扩成 indexed12 不同 patch、可变 N/R0 codec 或 append-only 版本。

本包仍锁旧 bool/shared-W1 field V1。后续新 field 类型必须另立版本和实际权限/生命周期合同；不能把本次结构检查通过当成真实跨主机 CAS 已闭合。
