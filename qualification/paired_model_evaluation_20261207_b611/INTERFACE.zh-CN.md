# 同一原始 owner 借用下的候选／基线 Evaluation 与延后账本提交

冻结基线：本地已资格提交 `0a73da43eb1348bce88bb0ed0cb2ba27232a5304`，`codex-rs` tree `f83be666c16fbc2f610598c7c5f6278db6f70ed7`。Linux 独立工作树 `/home/qq/work/hepta-evaluation-owner-b611/paired-source`，branch `fix/hepta-paired-evaluation-b611`。原先测试树和 Mac 已封存树不再修改。Chain 条件账本代码基线为 #1078，native 私有 panel 基线为 #1077。

## 1. 两个模型、三个明确目的 grant、两个真实来源 owner

此片仅支持已闭合 Stage9 来源结构：gen3 candidate 由 A/B 两来源组成，gen2 comparator 由 A 来源组成，固定 gen1 起始模型继续由既有 seed/ACK 检查约束。它不是任意深度来源图的通用授权。

candidate 保留已有两个原始 Evaluation grants。comparator 另需 A 原 registry 签发的新 `CellHeadBaselineEvaluationLeaseV1`，operation 分别为 `cell.head.baseline-evaluation.prepare.v1` 和 `cell.head.baseline-evaluation.execute.v1`。baseline selector 不能接受 candidate、ParentUse、ModelUpdate 或同名新 registry 的 lease。

baseline binding 从真实不可构造的 `CellHeadSourceAuthorityPreviewV1` 产生，包含全部已 ACK 的 gen3 origin 和其中的实际 inherited gen2 origin，以及 owner A、consumer/workspace、完整 attempt／phase／phase-work、CURRENT 和同一预算。它独立钉住 comparator artifact／binding／strict completed-use 和完整 publication identity。旧 candidate 的两份 grant 不自动产生这第三份权限。

新 `CellHeadPairedEvaluationEntryV1` 在既有真实 A/B Current 和 metadata 借用内部创建。它直接使用同一 A 的原始 verifier 检查 baseline grant，**不会递归调用 A 的 Current／Memory 入口**。它不可公开构造、Clone 或 Deserialize。公开 origin、lease selector、manifest 和 JSON 仍只是描述。

公共 paired 入口的第一条实际计时语句创建 `Instant`；随后所有 binding、baseline 参数、原始 Current／metadata、数值回调和全部 release 后验都使用该起点。内部现有 candidate 入口只接受私有传入的起点，不给外部调用者重置／延长 deadline 的参数。现有 30 秒上限不变。

## 2. 两份 Artifact 各自完整恢复

candidate 继续使用已测试的 dedicated Evaluation completed／published／shadow 路径。comparator 新增专用恢复路径，不导出可执行 ParentUse 的 ordinary shadow。

comparator 的恢复必须同时检查：

1. 原 A `CellHeadSourceSetTrainingJournalV1::with_completed_readback` 的真实 gen2 completion、完整 usage 和 payload；实际 `CompletedCellHeadPublicationV1::from_completion` 验证，而不是从公开 receipt 构造。
2. gen2 generation、一个 gen1 ancestor、full manifest 与 gen3 descriptor 的 `first_manifest`／parent bytes／parent binding 一致。
3. inherited publication identity 的 completed-use、artifact、binding 与原 completion 一致；读出的实际 original ACK、storage binding、trust、祖先、acknowledged-at 重新算出的 publication identity 也一致。
4. 固定 gen1 的原始 ACK 和现有 `verify_baseline` 条件；当前 withdrawal／eligible／CURRENT／witness／trust 均由实际 Artifact owner 重验。
5. 每次数值使用之前和之后重新检查全部来源及 baseline 新 grant，已有结果与所有后验字段独立保留。

实际绑定借用的是 gen2 和 gen3 的数值模型，不是把公开 source descriptor 的数据相等视为 Evaluation 权力。C 的评估输入／标签正文用途权仍未实现，资格字段继续单列为 false。

## 3. 跨仓 owner 与原账本的必要顺序

原 `NativePanelJoin.execute()` 会在 `panel-run` 返回后立即调用 `LocalEvidenceLedger.complete_cluster()`。若仅在其外层加 Hepta guard，则原 ledger 可能在来源／模型／Artifact／release 后验失败之前已经计入效用。这条原流程必须拆开才能接通，不能只加一个 `permission=true` JSON。

下一真实 join 使用以下顺序：

1. 原 owner 先持久承诺完整预声明 slot 计划；Prepare 在明确新目的借用下启动固定本地 Chain child。每个完成只由实际拥有 child PID、wait 和原 durable intent 的父 owner 收敛。随机 panel／最终 cluster 身份此时才生成。
2. 所有实际 Prepare 产物完整 fsync；原 conditional ledger 在一次事务中保留 alpha、整个 manifest 和全部 member；任何 Execute 反馈之前不得改变成员集合。
3. 每个成员独立完整重入 paired Evaluation，绑定实际 Prepare owner continuation、全部真实 panel commitment、整个已承诺 cluster 和该成员。reservation 与 `TargetIntent` 在实际模型计算前持久化。
4. 计算／grade 的实际输出、原 child 状态与已观察成本先持久保存，私有 panel 的一次 grade/retirement 顺序不变。暂不调用 ledger completion，也不把同名文件解释为来源能力。
5. 实际 Hepta 父 owner 取得 candidate、baseline、所有来源、Artifact、deadline 和 release 的全部后验；仅在全部通过且该 owner 的原 private phase state 完成后，才让原 ledger 消费完整成员测量。
6. 后验失败或未知保留所有结果／cost、成员占用和 alpha；不删除失败、不重新取 panel 分、不退 sample，不从缺失值补零，不自动重派未知 intent。原 ledger 的 conditional cost upper/lower 仍依赖显式外部完整包络，不能由本地测量认证其真实性。

同 UID 私有 SQLite 是本地 trusted owner 的持久状态，不是去中心化执行证明。公开 serialized continuation 不能单独构造 live owner completion；任何跨进程 writer 操作必须由实际原父 owner 的固定受信适配器发出。远程不可信 worker／硬件证明仍另立边界。

## 4. 实际控制与保留失败

先用真实两源 gen3 fixture 补以下 pair 资格：候选两 lease 合法而 baseline 缺失；只撤销 baseline A lease；旧 ParentUse／candidate lease 冒充 baseline；错误 gen2完成、publication、全 ancestry 或 binding；A/B policy 变化；baseline／candidate Artifact 撤销；callback 后撤销、admission／数值后截止时间以及结果不丢失。测试将直接恢复真实原 gen2 journal 和真实 ACK，避免人工构造 completed token。

随后在同一 Linux 宿主使用实际固定 Chain ELF，完成 prepare→整簇承诺→受 guard 的逐成员执行→保留成本→后验→ledger 的闭合路径，并加入真实进程死亡、并发、重复、后验失败不得计效用、换源／换 ELF／换 manifest 等负控。新的 dev qualification 会明确保持 C purpose、independent administration、FinalUse、adoption、PoUW 和 settlement 为 false。

这份接口冻结是实现约束，尚不是上述后续测试已经通过的声明。当前 draft 发布因 GitHub 只读请求超时受阻；完整 source/bundle 已封存，网络不阻塞此独立实现。
