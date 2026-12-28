# Strict SourceSet durable owner：第二份独立静态审查

审查者：`/root/chain_audit`。只读取代码与固定清单，未修改生产/测试源码，未启动编译、测试、模型调用或训练。

## 结论与固定版本

**在以下冻结版本的修改范围内，未发现阻止进入 root 受控 native gate 的 P0/P1。** 这是源码审查结论；不是已通过编译/测试、生产 Memory 授权、跨用户有用性或 PoUW 的证明。

- 基线：`61361a05ab7e5f57e301d2472ac258a83ff66c62`。
- 16 生产文件清单 `production-review-before-format.json` SHA-256：`b33d7111db691816ed483e25f5e890b450e72bae5062e04741ab5a49593e0914`。16/16 实际文件 hash 匹配。
- 最终 24 Rust 文件清单 `source-review-before-format.json` SHA-256：`0644314f22d093dce612b9106ed5d8540402e8690d2246fc1f0d032d754ebb8f`。24/24 实际文件 hash 匹配。
- 最后两文件测试 delta 已单独复核：`cell_head_source_set_training_test_support.rs` 为 `0185c620b31229e5a57be15c287fb3901d44c74dd0517413b2ebb0d80ba42b6a`；`cell_head_source_set_training_tests.rs` 为 `b285d268e4642c36ca03b4d318280565025a86578f7f567898b8ab16fdb053cf`。其他 22 项与上一清单一致，16 生产源不变。

审查覆盖 16 生产文件的变更、所调用的原始 learner/codec/权限路径、共享 frame store 提取与新测试。没有声称对整个仓库逐行审完。

## 原始 attempt 与冷恢复

`cell_head_source_set_training.rs::admit` 从真实私有 learner 导出原 parent、strict source/group assignment、完整 ordered dataset 与 moments，先写入并 witness admission，才返回非 Clone 的借用 `CellHeadSourceSetTrainingPermitV1`。返回 permit 同时借用 journal、learner 与 authorization；外部 JSON/status 不能构造它。

`run` 必须面对现有 `AdmittedUnknown`，逐个重读原 source grant 并与 admission 的完整 readback 相等，再进入 mandatory `with_model_update`。实际 `learner.propose`、原 attempt/result 一致性检查、candidate/artifact 冷 codec 检查以及 completion 的 fsync/witness/persist，全部发生在该 consumer closure 内。

冷 `open/recover/readback` 仅返回 `Empty / AdmittedUnknown / Completed` 数据。Cold UNKNOWN 不能重新 admit；完成态也不能重跑拟合来“恢复”相同结果。request 的完整 canonical bytes 与原 admission 比较，不能只复用 proposal ID。cold completion 保留实际 Candidate、NoUpdate 或拒绝结果，检查原 request/data/parent/generation、frozen readouts、changed parameters、budget 与记录成本。

这仍依赖宿主把同一个原 attempt 路由到原文件和原 witness。API 不是全网唯一 attempt 注册表；换一个全新宿主存储并不构成此层可以自动识别的全局重放攻击。

## 共享 frame store 没有放宽旧 raw profile

对照基线 `cell_head_training_storage.rs`，新 `cell_head_training_frame_store.rs` 保留原锁、header、长度上限、写入/fsync/witness 次序、healthy 状态和恢复算法。变化是把 profile 的 owner 编码、域与冷状态转换作为私有参数抽出。

| 核查项 | 结果 |
|---|---|
| 原 raw 格式 | 仍为 `HPTCTB01` 和 `hepta.cell-head-training.budgeted-raw.frame.v1`；raw budget 上限仍由原 validator/encode wrapper 约束 |
| strict 新格式 | `HPTCSS01`，独立 original-owner / admission / completion / frame / complete-use 域；无 raw fallback |
| header | 8-byte magic + 原 owner canonical bytes 的 32-byte hash；budget、原 grant set/assignment 和 owner identity 均进入绑定 |
| 帧数 | 最多两帧；第三个 anchor 拒绝，不回绕为新 attempt |
| lost acknowledgement | 完整帧保留；recover 可 witness 原已写帧，不重新生成 learner 或 permit |
| 回滚与 partial tail | 先确认独立 witness 所确认的前缀仍存在，再允许截断未完成尾巴；缺少已确认历史时不截断来掩盖回滚 |
| 原始锁 | 仍复用 `LockedFile::acquire`；本次没有新增失败构造器解锁另一个 owner 的路径 |

原 raw lost-ack、acknowledged-history rollback/partial-tail、独立进程 lock 测试继续覆盖共享存储机制；这些文件的既往通过不能代替提取后新 native gate。新增 strict 进程测试对 `admitted` 和 `completed` 两阶段要求真实 child exit 42，因此 `--exact` 错误地跑到 0 个测试不能伪造通过。冷读对原 completion/artifact bytes 和原文件 bytes 做比较，不再跑原拟合。

## 每个 grant 的覆盖与读取

`cell_head_source_set_training_grants.rs` 将 source owner + authorization ID 作为独立 grant identity，不把 numerical context 当作用户身份或许可。每个 grant 的 row list 独立排序、重复/空项拒绝；同一个 context/row 可以合法需要多个共同授权方，这些 grant 全部单独读取。一个 grant 也可以覆盖多个 context。

coverage 校验来自真实 ordered dataset 和 strict groups 重建的 `(Training/Retention, row ID) → context` 映射。未知 row、错误 context、缺失 row、重复 grant/assignment 均拒绝。完整 row cover 只说明声明覆盖，不自动证明没有漏掉外部世界中的共同授权方；实际 owner adapter 必须核对完整所需 grant set，API 的 use 对象给它完整 owners/material 数据。

Admission 对每个 readback 检查 owner、authorization ID、非零 revision/frontier/authorization digest、完整 use digest 和原 frozen frontier。run 对所有原 readback 再次精确比较。ModelUpdate 也通过独立 owner/authorization/use 身份检查，并在 compulsory consumer closure 中复核。新 strict authorization trait 没有把旧 raw adapter 自动视为可用实现。

最后的两文件 delta 填上一个具体测试缺口：普通 model readback 仍完全不变时，独立 `strict-consumer-state` fence 关闭，必须拒绝进入 consumer，不能拟合或产生 candidate；另一个分支让 source grant 1 的实际文件不可读，必须停止在第二个 source 查询。reads `[2,2,2,2]` 与 `[2,2,1,1]`、consumer entries 0、learner attempt/artifact None，以及原 UNKNOWN 冷读相等，区分了真实分支。这些仍是 file-backed fixture，不是生产 AuthorityRegistry/Memory lease 的资格。

## 冷数据、标量和资源边界

`cell_head_source_set_training_rows.rs` 校验原 dataset 的 canonical bytes/digest、scope/source frontier/credit、parent/binding、完整 trainable mask 和 adjacent generations。Training row ID 与 retention row ID 全局唯一；合法的重复 training input 保留原权重含义；retention input 与所有 training/早先 retention input 相交时拒绝。One-hot targets、Q24 bounds、encoder/feature commitments 均校验。

`cell_head_source_set_training_material.rs` 从原 scalar rows 重新计算每个 contribution 的 i128 Gram/RHS，并重算 contribution/union commitments。不能通过同时重写所有公开 hash 让任意 persisted moments 冒充原 private SourceSet。SourceSet 的原 normalized contexts、每个 source 的 supervision、完整 row commitments、strict paired retention groups 及其分配均被绑定；普通 JSON 没有 private Statistics/Encoder/learner 的反向构造能力。

原 retention constructor 在 build 阶段要求 paired before/after 的 encoder、input、feature digest/vector 一致、generation 相邻，因此 dataset 中共享 scalar vector 加两个 generation 足以重建本 profile 的 paired digest；并未拿不同 before/after 输入冒充同一 holdout。

最大 retained material 为 16 MiB，最大每帧 payload 为 64 MiB，独立于 learner 的 solver payload/step budget。16 个 grant × 至多 512 row assignments 与 16 normalized sources 也分别有界。最大合法矩阵形状 `(p=65,a=15,s=16)` 的 17 组 i128 moments 为 1,414,400 bytes；不能沿用 raw 的 1 MiB material 假预算。JSON/解码/clone/recovery 临时内存、预处理与 hash CPU、文件 I/O 不是训练内部数值 meter 的实测 RSS/CPU；源码已明确交给宿主预算。

## 保留的真实边界与下一验证

本轮静态检查没有发现必要的生产代码修正。但以下项仍不能因审查结论被抹去：

- 新 strict authorization owner 的实际生产 source adapter 尚未接入；测试中的多个 context 不是已验证的独立用户。
- source grants 是逐个 owner 的顺序读，未形成覆盖整个拟合的跨 owner 原子撤销事务；后续真实 adapter 必须按自己的 source/processing/model scope 承担相应许可责任。
- preview/accumulation/serialization 已经处理数据，必须有宿主事先的 source/processing 许可；后来的 grant 不能回溯授权早先处理。
- mandatory model consumer closure 是接口要求；本轮 file fixture 不等价于生产 registry/token 生命周期已经实现。
- 尚未运行新 native gate。开发者报告预期新增 16 项、其中 1 项为 child helper，完整 Neuron 预期 428 项；最终数量/耗时/skip/retry 必须来自真实运行报告，不能把预期写成已通过。

建议按 root 当前唯一 gate 的安排验证这个冻结版本，修复具体编译或测试问题后只审实际 delta。无需为了此审阅重训模型或启动另一条大型并发 CI。
