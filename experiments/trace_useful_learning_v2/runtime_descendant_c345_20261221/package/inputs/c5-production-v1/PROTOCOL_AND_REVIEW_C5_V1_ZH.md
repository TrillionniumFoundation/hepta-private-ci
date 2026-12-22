# §9C.5 真实注册 readout owner、g3 采用与恢复

日期：2026-12-21。对应独立 production-v1 与 tests-v2 候选。本文记录实现合同与文件身份，不把尚未执行的 C5 集成测试记为 PASS。

## 1. 能力边界

C1/C2 持有实际 g2 owner-loaded head；C3 以原始 g1 锚、累计统计与原 λ 生成 g3 数值候选；C4 发布并冷载候选。C5 补上由真实 native owner 明确提交的 g2→g3 采用，并让该 owner 执行实际 g3 forward。发布、读取、采用分别验证。

范围仍为同 Cell 有界 readout，不是完整 CellDefinition、CNS/global slot registry 或任意多代 foundation model。采用后不开放 g4，旧 V1 首跳条件不放宽。

## 2. 原生注册与固定 namespace

AgentdSharedReplayHostV1::register_ridge_readout_owner_v1 消耗真实 RidgeReadoutSlotV1，核实际 parent、host Memory Arc、LedgerWriter 和 artifact CURRENT。RegisteredRidgeReadoutOwnerV1 字段私有、没有 Deserialize；没有接受任意 namespace 字符串或 installed 布尔值作能力的构造器。

namespace 绑定实际 journal/witness File 对身份、原 g2 完整 binding、Ledger 持久 binding/scope/trust distribution、selector trust、artifact trust 和实际 artifact storage binding。Ledger 引用固定同一进程内实例，Memory 要求同一实际 Arc。跨进程 B 则重新打开原持久存储，用自己的新实例，不要求 A 的旧地址。

current.receipt().binding 是 storage binding：既有 owner_service.rs 的 revalidate_current_registry_view 将其与 service 私有 self.storage_binding 比较，正常 CURRENT head 推进不改变它。tests-v2 主正向路径先 Register(g2)，随后由 registered owner 发布 g3，再 selection/adopt，直接检验此稳定性。

RidgeReadoutRegistrationIdentityV1 是观察值，不是能力。冷恢复 expected 来自 host 配置或独立可信测试 bootstrap，不是模型 sidecar 自授。namespace 只覆盖实际注册的原文件对，不承诺任意新文件对之间同 slot_id 全局唯一，也不授权复制到新 inode 的迁移。

## 3. Selection 的真实依据

沿用 ArtifactSelectionVerifierV1::verify，对真实 CURRENT 核独立 selector key/role、原签名、head/witness/trust、manifest、有效时间、eligibility。authority 保持 DENY_ALL，没有改成采用权限。

采用能力属于实际注册 runtime owner。Selection 只是规则的一个输入；还要求真实 loaded g3、原 g2 父、完整 pin/manifest、来源闭包、同 Cell/形状、真实 capture、当前 head/epoch CAS、noPending 和持久提交。生产代码没有 signer。

基线三 crate 定向检索未发现可直接复用的生产 selection issuer：agentd/intelligence 原代码无 SignedArtifactSelectionV1 使用，artifacts 提供类型/verifier/测试。测试独立 signer 是可信测试输入，只证明 verifier 接线，不是已上线 issuer/密钥管理。

owner_host.rs 的 V2→registry 真实映射把 bytes_digest 映为 content_digest、objective_class_digest 映为 objective_digest、validated manifest digest 映为 support_digest。C5 按实际 Loaded manifest 逐项匹配，没有以参数 hash 替代来源。

## 4. 原 g2 header 不变

原日志 magic、g2 binding/header、witness scope/generation 与旧事件字节保持原义。新增 Registered 和 AdoptG3，当前模型由事件状态推导，不把旧 header 改成 g3。

| 操作 | 持久变化 | epoch/consumer |
| --- | --- | --- |
| V1 初次打开 | Bootstrap | epoch=1，实际 g2 |
| Native 注册 | Registered | epoch 保持，g2 由 registered owner 持有 |
| 普通推理 | Begin→Complete | epoch 保持，执行当前实际 head |
| 采用 g3 | AdoptG3 | epoch+1，提交后换成实际 loaded g3 |
| 显式 fence | EpochAdvance | epoch+1，同模型 |
| 冷重开 | 无 pending：EpochAdvance；有 pending：Aborted→EpochAdvance | epoch+1，不重试旧调用 |

Registered 保存原生身份。AdoptG3 保存 operation、namespace、预期 active binding、原 capture epoch/sequence/digest 和原 SignedArtifactSelectionV1 全字段/签名。保留 MAX_FRAME=4096、总日志16 MiB、3..4096记录容量，以及原序号/前驱/完整帧/独立 witness 检查。

采用只允许一次 g2→g3，operation 不得与推理冲突。恢复 Complete 时按当时 active head 验证输出；旧 g2 与后续 g3 有明确归属，旧 g2 输出不作为 g3 当前输出返回。

V1 cold-open 遇 Registered 拒绝 g2 服务；registered g2 cold-open 遇 AdoptG3 返回 RetiredG2。采用提交后，错误、取消、重开均不能恢复旧 g2。

## 5. 模型 CAS 与推理 tail

RegisteredRidgeReadoutVersionV1 绑定 namespace、active binding、head digest、epoch，不包含推理尾序号。

capture 必须是原日志中真实存在的 no-pending 前缀，序号/digest/epoch 完全相等；采用时 capture epoch 必须仍为当前 epoch。普通 Begin/Complete 可推进 tail，不使原 capture 失效。真实 fence/reopen 改 epoch，旧 capture 必须拒绝，即使 head 参数相同。

Registered C3/C4 forwarding 先核模型 CAS，再从真实 slot 取得当前完整 V1 version；C4 继续验证历史 prefix。它是单 writer，拟合持有可变借用，未宣称同一 slot 的拟合/推理已无阻塞并行。

## 6. 提交、取消与真实 forward

采用在首次 await 前取走旧 parent/loaded；错误或取消会关闭消费者。提交前先重验 g2 来源，调用 C4 revalidate_loaded_readout_candidate_v3 复验 g1/g2/g3 与双 scope，再核实际父/head/manifest/compatibility/形状/capture，对真实 CURRENT 验证独立 selection，重读 owners/CURRENT，最后检查 noPending/current head/epoch/capture。

预留 AdoptG3 和恢复 fence 容量后，append、sync journal、真实 witness CAS；原 journal 在 ACK 前保持 poisoned。提交后再次通过 C4 真 owners 复验，再把实际 loaded g3 放入 owner。后检失败携原 receipt 返回 CommittedUnavailable；取消也只留下关闭 consumer 与可恢复采用，绝不放回 g2。

execute_v1 先持久 Begin，再走真实 loaded.with_head→features_for_head→head.evaluate，经真实来源/native owner 前后复验才持久 Complete。readback_v1 核精确 operation/request/features，新读 owners 后返回原 Complete，不重复 forward、不追加日志。

这是顺序 owner 观察与一个本地文件对事务，不是跨 Memory/Ledger/artifact 全局原子快照。Ledger/artifact 用调用方显式 now，Memory 用自己的当前 host clock；历史恢复记录里的 request.now 不续授权。

## 7. 真正 A/B 冷恢复

g3 冷入口接受 C4 经原六 File、原签名/payload 和真实 owners 重建的结果，再核原文件对、原注册身份、原采用 head/capture/selection 及新鲜来源。恢复 pending→Aborted、追加 epoch、后检。B 不 fit、sign、publish 或再次 adopt。

原 selection 是当时已验证并持久提交的输入，不因无关 CURRENT 推进而重签。恢复权限来自可信 native 注册、受保护原 journal/witness 和新的实际 owner 验证，不来自解码日志的布尔值。原文件对属于 native host 的受保护存储；本片不设计敌对 OS 任意重写两份存储时的新信任协议。

测试区分同进程重开与真正独立 A/B。B 新建 CognitiveStore，从原 ledger/witness 恢复 LedgerWriter，以原签名 bootstrap 重建 artifact owner，再打开原 readout 文件。expected identity 是独立可信测试 bootstrap，不来自 g3 不可信 sidecar。

## 8. C3 wrapper 与 NoActionChange 复核

已只读核 root 原 C3 wrapper v2：parent 在首次 await 前取走，prepared 按值消耗；前后实际 dual-scope revalidation，原 g1 anchor/moments/λ 与实际部署 g2 分开。取消或错误不恢复 consumer、不输出候选。

NoActionChange 保存完整 prepared。最新组合的 into_fixed_anchor_state 消耗式回收累计原 scope 输入，后续仍必须新读实际 owners。C5 NoChange 测试真实调用该方法并比较整个 snapshot，而非只比较参数或 row count；这个 C5 测试尚未运行。

## 9. 测试及资格状态

tests-v2 作者预期 6 active+1 ignored helper，helper 被 active parent 显式调用；A/B 三场景预计6 PID，实际数以正常门槛结果为准。

| 已编写测试 | 真实路径 |
| --- | --- |
| 主正向 | Register→推理→registered Publish→selection→Adopt→g3 forward/readback→同进程 reopen；核 namespace/header/ACK/外部 stores |
| 合同拒绝 | 坏签名、真实 epoch 变化、另一真实文件对 capture |
| 双 scope 撤回 | 真正撤回旧或新 Memory grant；关闭 consumer、保留采用 receipt |
| 取消 | 实际 SQLx worker 在真实 append 后进入来源读；覆盖 AdoptG3 已提交、g3 Begin 未完成 |
| NoChange | registered C3/C4 调用后完整 snapshot 回收，不采用、不发布 |
| 独立 A/B | live/old_revoked/new_revoked；B 新 owners/files，拒绝 g2、读回原结果并执行 g3；撤回场景拒绝 |

目前确定的是源码封存身份，不是 C5 集成通过。协调 agent 报告 neuron/intelligence 正常 lib gate429/429，含 C3 六个数值用例；这不等于 Agentd C5/A-B 已通过。没有重复无差异库门槛。

## 10. 固定交付

生产 production-v1/REGISTERED_READOUT_C5_PRODUCTION_V1.patch：62,787 B，SHA256 81fc0460c02191b44b3aec9d20e4a97f042057207dcc2879f1d233e4415663b1。MANIFEST：4,560 B，SHA256 af7c2067cc776096afe03ad7762c844f503077f90fd521f7dbf31b954036f585。12路径；create-only job1a29c565830-d253-81f3实际exit0，11原文件/依赖的实际主机字节核对成功。

测试 tests-v2/REGISTERED_READOUT_C5_TESTS_V2.patch：43,045 B，SHA256 497bc9da9a0611c38b2aca065bd6c984f6a35f5bf837ba1bd4b99f8e461f6301。MANIFEST：2,911 B，SHA256 cd363eb711b03e7406fd06976b578cf6d82d3de571733dbd1aa3be20d93059ea。6新文件+C4 fixture尾部child module；job1a29c616221-d253-833c实际exit0。tests-v1保留历史草稿。

C1/C2 baseline whole45caf5b958603099b5e0ed19745fa2d8d1c53647，codex5ee4032550726466e550087f3015dbf110788a8b。C4 patch SHA256 80dbde2fe41bd29bb90b73de6ada7de8ca67a48aa3db15463695c3b52837d158。

lib/shared_ridge_readout/C4 fixture 必须按hunk合入，不能用旧baseline整文件覆盖C3/C4。source agent已记录两处production hooks实际组合，另外10生产文件原字不变；正常just test、scoped fix、just fmt与最终全树清单由统一组合路径执行，未跑门槛不记PASS。

共享本地执行器中途offline，后续按留存原字与确切变更转至main独立create-only目录。没有复原退休target、重启以前取消的Linux门槛或改动publisher。
