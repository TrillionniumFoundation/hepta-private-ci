# BATCH05：固定 canonical worker / Cell 接线全文审阅

固定 ref：28cb55193e2fb9373c293635dd464d9910f3790b。新全文 11 个唯一 blob、179,819 B；复用第一批已全文 model_worker.rs，只重看 ledger 指定区段，不增加覆盖。累计本轮 149 个全文；metadata canonical 候选加旧27为163/4081，未读或历史未解3918；priority161/532，尚371。全树元数据不是全树语义完成。

## 实质结论

已把 BATCH04 的具体 Q24 Reader 继续接到 Cell pending、独立 grant、authorized worker、control 数值 journal 与 worker metric。这里有真实执行与恢复代码，不只是 trait。另一方面，旧 gated CPU driver 和 V1 batch 受父 model_worker.rs 的 #[cfg(test)] 限制，不能称当前产品入口。本批全部只读：0 candidate/model/solver/native/reference/cargo/test/H/普通 ref。

| 源 | 已实现 | 外部责任或范围 |
|---|---|---|
| cell_sequence_input_v1.rs | HCSQ0001 有界解析；expiry、mask、coordinates、Q24 values 重建后与选定 sequence 全等 | 虽实现 CellInputEncoderV1，实际不运行文本/图像/声音 encoder，也不建立 source 准入 |
| neuron_feature_plan_v2.rs | 完整 request/runtime/snapshot/scope/NDU/worker/reservation/deadline 绑定，私有 inner plan 和独立 V2 域 | host selection、source、当前 lease 必须外供 |
| neuron_feature_grant_proposal_v2.rs | 完整 source 与 model runtime 分别声明，用原 constructors 重算 plan，deny_unknown_fields | 数据提案不是 authority，不假设 source/model normalizer 是同一 stage |
| final_use_feature_grant_v2.rs | 单次独立 Unix acquisition，核 schema/op/digest/binding/epoch/expiry、同步撤回 | 返回 unclaimed wire grant；无 signer、retry、turn_start fallback 或 nonce 消费 |
| neuron_feature_acquisition_fence_v2.rs | 原 regular fd 独立打开，exclusive lock，40 B magic+plan，先写且 fsync 再联系 issuer | 稳定 request→path 与目录 durability 由 host 保证；不是 antirollback oracle |
| cell_sequence_bridge_v1.rs | opaque preparation 与原 Assigned owner→witnessed pending→await acquisition/worker→原 readback/commit | 不构造 source/reservation；恢复只读原事实，不重跑、换 cohort、释放预算 |
| neuron_microbatch.rs | custom backend 必须独立 FinalUse claim、当前 epoch/真实clock、同步撤回围栏；先 durable intent，再执行，最后 metric 同步 | unsigned run_reference 只能使用固定 reference backend，其 drive 是输入循环复制、prediction 为零 |
| neuron_feature_control_v2.rs | 核 ordinary request/model/principal/reservation/worker/deadline；intent fsync 后再核 deadline；数值 observation 先写 control，之后确认 worker metric | 不结清 token reservation；缺一边 journal 不是补跑许可 |

recover_neuron_feature_v2 同时验证原 control runtime/完整 receipt 与 worker after-intent execution_digest；poison、缺失和 unknown 保持 unresolved。Cell exact completed retry 从原事实恢复，不重新调用模型。桥接错误优先级也须如实描述：若已得到 backend/outcome 后 record_deferred_dispatch 写入不确定，源码明确让 Cell journal 错误优先返回；不能把单 error 返回叙述成所有阶段异常均已并列持久化。本批不改这项已声明的围栏策略。

## 确切 cfg 和数值能力

父 model_worker.rs 原 blob7404e20f3871aee3540f78aa822352a93d28b121，967-973将 batch 置于#[cfg(test)]，975-977将 gated_cpu 置于#[cfg(test)]；1001-1011另公开 sequence Reader 数值 API。本批保存完整父原字并标明只是区段重读。

gated CPU driver 确实执行 immutable gate、两组 dense readout、i128 checked accumulation、Q48→Q24 ties-even 和真实 tensor catalog load；通用 provider run 直接拒绝。它接受预先生成的 Q24 特征，不运行 Transformer。一次 batch 只是一次 driver 函数入口，内部仍 scalar 逐 head 运算，不是 GPU 融合。其 observed_memory_bytes 明确只计 parameter tensors，不是完整 RSS。

batch_calls 只计完整成功。源码测试允许首 row 已算完、后 row 失败而该计数仍0；它是 completed-batch 指标，不能用来抹掉失败已付工作。所有24个内嵌测试定义只阅读，未运行。

## 新的局部预算缺口（资格路径）

model_worker_batch.rs blob3d6629e95daab4d918c8fc399bdd564a95a89b75：
run_neuron_features_batch_receipts 在任何原 batch admission 前先 requests.clone()，该副本一直存活到物理 batch 返回后 receipt projection。原 minimum_neuron_batch_input_bytes 只计一份各 row len×8；父 neuron_batch_memory_fits_grant 只在这个 floor 上加 selected resident 增量与 backend reported scratch，没有计入外层保留的第二份 Q24 Vec。

单 row 即可说明：原 input payload I，独立 outputs O，resident R；gated backend 还有 gated scratch I。既有检查计 R+I+O+I，而 wrapper 同期还保留 clone I，已知 payload 至少 R+I+I+O+I。这来自源码所有权和生命期，不需执行模型或测 RSS。input capacity 大于 len 的一般情形也不能被长度账本自动覆盖。

该路径仅 cfg(test)，不称已经导致真实产品超额。公开 single-request receipt 父实现790-803调用 borrowed request，再把原 request 移入 projection，没有该复制。最小修复方向是批次 admission/backend 借用原 requests 后一次消费，或在 clone 前计算并贯穿全执行后验门的额外 live-buffer floor；不得放宽 grant。建议有意义回归：单 row 紧预算、driver未进入且slots不变、正确完整预算成功、大capacity小len、失败不补跑。此处只设计，不修改代码或执行。

## 授权和完整费用边界

final_use_authorizer.rs 是真实 Unix transport，保护 config/socket/peer UID，可选 Linux executable/cgroup/boot/starttime 前后 pin；request16KiB、response64KiB、timeout1..30000ms。worker不持私钥；feature与turn_start分开，最终token在原worker的effect fence内使用。独立issuer的业务准入服务不是由本文件凭空提供。optional pin未启用时不能说它已启用。异步timeout也不证明已经启动的spawn_blocking身份读取被物理抢占。

资源 None 由 measurements_mask 保留为未观察，数值槽的0不是实测0。metric elapsed不含全部host排队、issuer等待和最后metric commit；tensor/scratch逻辑账本也非全系统CPU/RSS。NDU snapshot digest只标识用了哪个快照，不证明law校准或外部质量credit。

本批终点是 feature/Cell Decision；没有新证据把实际媒体生成、固定外部效用、完整同目标NDU导数、受限learner、独立评估、publication/selection与下一请求消费全部贯通。此前 hcsn_candidate 对NduCredit拒绝不变，不以放开guard代替训练边。

## 原件与覆盖

authority/下11源全文；reused_parent/.../model_worker.rs为父原字、不增加已读数量。SEMANTIC_READ_LEDGER.json逐path/blob保存身份、compile gate、发现、限制；IDENTITY_CHECKS.original.json只做UTF-8/Git身份和去重，非Rust资格。

canonical/priority均是固定metadata候选分类，本批2件cfg(test)仍明确分开。legacy647最终ledger未解，只有49 READ_LOG/63 aliases有依据；ORDERED_PLAN不计已读，d16d7为strict Rust/FIX/FMT包。未读不称不存在，历史actual和负结果均不改。
