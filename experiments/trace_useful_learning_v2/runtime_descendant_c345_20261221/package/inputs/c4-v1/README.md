# §9C.4：真实 g3 readout 候选的发布与冷加载草案

本增量以已冻结 §9C.1/9C.2 全树 `45caf5b958603099b5e0ed19745fa2d8d1c53647`、codex 子树 `5ee4032550726466e550087f3015dbf110788a8b` 为接口基线。它只构造、发布、恢复和只读消费 **g3 readout candidate**；没有完整 `CellDefinition` 安装，没有 canonical CNS 采用，也没有新权限 owner。

**当前资格：新增生产代码与测试源码已写；尚未编译、尚未执行这些测试。** 独立 rustfmt 只用于语法解析和排版，不代替正常 `just test`、限定 `just fix` 或最终 `just fmt`。统一组合与正常 Rust 门槛由 `/root/source_checkpoint` 执行，C5 持久采用由 `/root/joint_review` 执行，发布由 root 执行。原 C1/2 的 62 项通过不计成本增量的通过。

## 1. 三个不同的模型角色

| 角色 | 本增量实际保存和检查的对象 |
| --- | --- |
| 原 g1 数值 anchor | 原 profile 对应完整 canonical head、原 g1 manifest、固定 numerical contract、实际原始矩快照身份和 λ。 |
| 实际 g2 predecessor | 当前 slot 真实 owner 读出的 g2 head/manifest、精确 parent binding、原 g2 source frontier；保留所有非 action 权重、bias 与 abstain threshold。 |
| g3 candidate | C3 私有数值结果的 `head()`，不是 `training_fit().head`；新 operation/artifact ID、generation 3、g2 predecessor/rollback、完整旧新来源联合。 |

依赖的纯数值 C3 文件为 `fixed_anchor_readout.rs`，6170 B，SHA-256 `43e12a8cdbd64c1ab595882ec60c4a6c83cccd1bc88985a69a917d3673aa260d`。依赖 root 的真实 slot wrapper v2 为 `shared_ridge_readout_fit.rs`，9952 B，SHA-256 `018527049f1159ab579881eb95b51730dc7dc20813c842357ca626762c2d7072`。这两个依赖不在本增量中新实现；hooks 明确按 `mod fit` 接线。

## 2. 六个新增生产模块

| 文件 | 职责 |
| --- | --- |
| `hepta-intelligence/src/cell_ridge_readout_artifact_v3.rs` | 独立 V3 pin/provenance、三模型角色、非 action 保持、源集合/兼容与谱系绑定。`NoParameterChange` 不生成 artifact。 |
| `hepta-intelligence/src/cell_ridge_readout_artifact_owner_v3.rs` | 复用原 `LearningArtifactOwnerService`、当前 registry、withdrawal registry、pinned bytes 和 `RevalidatingCandidate`。历史 ACK 与当前可用性分开。 |
| `hepta-agentd/src/shared_ridge_readout_publication.rs` | 只能从真实 slot 的私有 fitted candidate 构造；双 scope 来源前后复验；新鲜完整 CAS；失败关闭 slot parent。 |
| `hepta-agentd/src/shared_ridge_readout_cold.rs` | 当前双 scope + 原 g2 parent + 实际 g3 native loader；只读预测与 C5 所需零 forward 的当前绑定复验。 |
| `hepta-agentd/src/shared_ridge_readout_restore.rs` | 有界原请求/原签名恢复，六个 caller-opened File；完整真实 owner 冷重建入口。 |
| `hepta-agentd/src/shared_ridge_readout_restore_codec.rs` | 规范字节与计数边界；复用原 Wire/签名/manifest/receipt codec，不序列化 capability、路径或信任根。 |

### 在线 CAS 与历史 prefix

fit 捕获的 checkpoint 必须仍在当前实际 journal 的已验证 receipt 前缀里，且同 binding、同 epoch。普通 `begin/complete` 追加尾部后，调用方取得新的完整 Version，仍可发布该 candidate。发布同时要求无 pending，并比较当前完整 CAS。显式 epoch advance 或冷重开后的旧捕获不能重新获得发布资格。捕获摘要本身不是安装权限。

实际采用另由 C5 完成。`LoadedSharedRidgeReadoutCandidateV3` 的私有原 owner/source obligations 由 C5 再检查；`manifest()` 返回历史身份，并不跳过 `with_head` 的当前检查。

本草案的 `NoParameterChange` 会把原 fitted 对象交回，未删除其中新增成员，但目前 C3 对象还没有公开按值取回原 `FixedAnchorRidgeStateV1` 的接口。因此，单凭“私有持有 Prepared”不能声称真实调用方已经可以继续累积。该窄回收接口及实际续累积测试由 source_checkpoint 在 C1/C3 后续组合中实现；后续 extend/reprepare 必须重新读取实际 owners，不能从 snapshot 元数据制造状态。

### 当前有效性与历史记录

native 层对 g1、g2、g3 的实际 manifest/registry/withdrawal 状态重新检查；当前 manifest 时间遵守原 `now > expires_at` 才过期的规则。Agentd 层重新读取两套 Memory/Ledger 来源。Memory 使用自身墙钟；显式 `now` 用于既有 Ledger/artifact 接口，不冒称跨 store 原子时间。

发布实际 ACK 后若来源后检失败，返回带真实 receipt 的 `AcknowledgedUnavailable`；无输出、无安装。`publication_history` 可在当前句柄关闭后核对原 request 的历史 ACK。冷加载/只读消费会在来源后检后再次检查实际 g3 native owner。任何错误或取消发生在句柄取出后时，不把私有 loaded 句柄放回。

## 3. 真正从原文件恢复

V3 envelope 保存：V3 pin、原 publication request 的完整元数据与原签名字节、原 9B canonical state 的完整字节，以及全部新 scope batches 和已签 Decision relations。原 9B 字节包含旧来源、成员和精确 i128 矩；仅解码这些字节不会生成可用 `HeadStatistics`。

总 envelope 上限 32 MiB；新 batches 为 1..64；每批 relations 和 dataset source members 为 1..4096；总 relations 不超过 65536。长度和计数先检查再分配。旧 9B decoder 的原界限保持不变。规范重编码必须逐字节等于输入；每个 head 使用原 native canonical payload decoder。

`RidgeReadoutRestoreFilesV3` 只接受原 g2 的 restore/snapshot/payload 和 g3 的 restore/snapshot/payload 六个 File。冷加载依次执行：

1. 核对调用方独立保留的 V3 envelope 长度与摘要；读取原 V1 g2 envelope 并从原 payload 文件恢复原 g2 request。
2. 通过真正的 Memory、Ledger、artifact owner 读取 g2 parent。
3. 从保存的旧 batch claims 重新编译全部原状态，并要求整个 canonical 9B 字节相等。
4. 从当前真实 parent 派生后代 target，使用保存的原新 scope relations 重新执行 C1 双闭包检查。
5. 从原 g3 payload 文件恢复原 request；执行 V3 原 ACK、当前 owner、实际 snapshot/payload 和源绑定检查。

路径中没有 signer、fitter、publish 或 install 调用。旧 request 的 `now` 原样保留；当前 load 的 `now` 是独立参数。保存的 old capture 只作为历史 provenance，不复活已退休 epoch。

`write_shared_ridge_readout_restore_v3` 只写并 sync 空的 staged regular file；调用方负责 `create_new → rename → directory sync` 和独立保留返回 identity，必须在发布之前完成。它与 publication 不是原子事务，也不提供 rollback-proof storage。测试 A 按这个顺序保存。

## 4. 实际测试源码与待运行门槛

新增测试挂在现有 `shared_ridge_descendant` 私有 child，复用原 Ready 和真实签名/Memory/Ledger/artifact fixtures。三项 active parent 和一项 ignored child 已写，**这些数字是源码计划，不是运行通过数**：

- `published_readout_accepts_new_log_tail_but_rejects_epoch_and_reopen_aba`：真实追加第三条唯一 Decision，原 g1 矩拟合 g3；普通 readout 尾推进后发布；同模型显式 epoch advance 与冷重开 ABA 分别拒绝旧 candidate。
- `loaded_readout_closes_on_either_source_revocation_without_erasing_ack`：当前候选先真实预测；旧或新 grant 分别撤回，首次使用拒绝、第二次保持关闭；历史 ACK/registry 不改变。
- `published_g3_readout_restores_in_new_process_with_original_signed_owner_files`：live / old_revoked / new_revoked 三个固定场景，各 A/B 两进程。A 保存 envelope 后才发布；B 从原 durable owner 文件与独立可信 bootstrap 恢复。live 下还检查重新计算 expected byte pin 的坏原签名、实际旧 registry snapshot、实际不同 payload 三种拒绝。
- `artifact_process_child`：默认 ignored，由 active parent 明确以 `--exact --ignored --nocapture` 运行；不能把默认 skip 报成 0。

B 使用原 `shared_ridge_restore_circuit_trust.rs` 的纯 restore/verify 分支，不调用会重新签发测试 trust 的 `Fixture::recover_writer`，也不调用 `PublicationFixture::new`。A 比较保存再恢复的完整 request 字段和 trusted owner 配置。B 的原 envelope/payload、registry/head、Ledger frontier 和实际 `owner.status().successful_requests == 0` 均有断言。没有用硬编码的“fit/sign 调用次数为零”替代路径审阅。

## 5. 接线与证据边界

`hook-basis/SOURCE_PINS.json` 是最终 C1/2 的 8 份精确只读源；`assemble_hooks.py` 只在本隔离目录按这些字节生成 private module/export hunks。旧 V1/V2 artifact、旧 restore、原授予和验证语义均未放宽。额外四个测试支持文件不属于生产 owner。

这里没有训练速度结论、泛化结论或 proof-of-useful-work 结论。它只补既有固定特征 numerical readout 的来源、发布与恢复连接。完整 Cell/Neural Circuit 采用、唯一 durable fit-once、跨 store 原子撤销以及通用 foundation-model 训练均不由这份代码宣称闭合。
