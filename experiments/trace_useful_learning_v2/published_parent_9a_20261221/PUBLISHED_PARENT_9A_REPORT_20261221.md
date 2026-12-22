# §9A 当前已发布父模型与新增唯一行编译器

日期：2026-12-21（America/New_York）。实施范围：独立 main + research 组合副本中的来源读取与有界输入编译；root 负责发布。

## 已完成的能力

本变更新增 `CurrentPublishedRidgeParent`：从实际 Memory、Ledger、LearningArtifactOwnerService 与固定 payload/snapshot 文件读取并复验已发布的 V1 g2 ridge 父模型，然后在同一 owner、原 profile 与原 Replay 授权范围内，编译相对该父模型的新增唯一 Decision 行。继续编译和显式复验会重新读取实际所有者。旧来源被撤回、Ledger correction/unlearning、真实 artifact source withdrawal 或祖先到期，都不能由已经缓存的“曾经有效”状态越过。

这一阶段交付真实的 published-parent 与输入闭包。原 g1→g2 首跳 fit 限制保持；新 opaque 结果没有 fit/publish/install 消费入口。它不能充当 installed-parent 证明，也不能据此宣称多代在线训练、学习收益或原总体目标已经验收完成。

## 固定来源与代码组织

原组合树为 `ee850c3f8d29da5bac7260d9399b173acfb3f6f8`，codex 子树为 `0040786aab89b22d17cdd5331437fe5abdd838ad`。完整 13,585 路径/type/mode/blob 已在隔离时核验；输入 archive SHA256 为 `48df64144d0e5d1796778794c5f2c672e536cb67df48d93228eea3ca3b76bdc7`。本地 baseline commit `8bc7ddeaacbb2f25aa9b0fbcd97d56788beaac7b` 只是该完整树的本地快照，不声称拥有原 upstream 祖先关系。规格为已审 §9A 原件 SHA256 `bfc24e55d0aec593e108a080e103631b5c0e1ddc02b176b0721926703a960c5a`。

共 9 个生产/测试路径，分为三个可审阅部分：

1. 从旧 `shared_ridge_source.rs` 提取 row parser/compiler 到 `shared_ridge_rows.rs`，保留原一热、action 集、row-manifest 与 statistics 语义，并保留真实 Decision 成员 key。
2. 新增 `shared_ridge_parent.rs` 与 `shared_ridge_continuation_sources.rs`；LedgerWriter 只增加返回真实 durable backend binding 的只读 getter；lib 显式导出 opaque API。
3. 独立测试文件与 fixture，通过原 integration target 接入 8 项真实 owner 回归。

完整代码与 patch 见本包 `code/`、`published-parent-9a.patch`，逐文件身份、最终树及机械差分见 `FINAL_SOURCE_MANIFEST.json`。没有修改 Cargo.lock、密码学算法、原 first-hop guard、全局运行时安装槽位或 Chain。

## 来源、成员与撤回语义

### 当前 published 父模型

新 reader 继承实际 `load_ridge`，保留原源、绑定、manifest、真实已加载 head 与 Ledger 身份。它不能仅凭历史 ACK、传入 manifest 或调用者布尔值构造。支持范围是原 V1 g1 dataset-independent zero genesis → g2；原 g1 manifest/registry/有效期与零 head 合同仍由既有验证器检查，不宣称重新打开了任意深度祖先的 payload 文件。

Ledger 身份取自真实 storage binding、activated scope 和 trust distribution；编译还绑定原 Memory consumer、Cell、principal、feature/action schema。getter 不授予权限；每次当前性判断仍通过实际 owner 完成。

### 精确 Decision 去重

成员 key 为同一受检 Ledger 内的 `record_id + event_digest`，不是 Memory wrapper、snapshot digest、数值行 hash 或参数 hash。

| 输入关系 | 结果 |
|---|---|
| 同一 Decision 成员、相同数值，换 wrapper/重新冻结/续授 | 不增加行 |
| 同一成员、数值冲突 | 整批拒绝，消费者关闭 |
| 不同真实 Decisions、数值相同 | 分别保留 |
| 全部只是父模型已含成员 | `NoUpdate`，不创建空 statistics、新 generation 或发布 |
| 多个新来源提供同一新成员 | 数值行只保留一次；每个对历史父提供新增成员的来源都进入闭包 |

最后一条使来源并集与批次顺序无关，并避免以“恰好后出现”丢掉原授权来源。父的原 source 永远保留；其 manifest 中的完整 source_dataset_digests 进入 prospective union。只含历史重复成员的额外 wrapper 在本次调用仍复验；它不产生新训练产物依赖。

### 时间顺序与失败关闭

编译先 take 原 loaded capability，然后复验父；每个新 batch 通过原 prepare_ridge 读真实 Memory/授予、Ledger dataset 和 relation；结束时重新检查观察到的新源与父。prepared 的后续复验重新检查全部保留源和父。错误路径不恢复 opaque 消费者；公开 summary 只保留历史诊断信息。

实际时序测试先读取父，随后撤回旧 Memory、提交 Ledger correction/unlearning 或安装实际 artifact source withdrawal frontier，再尝试编译包含新 Decision 的 batch，必须失败。历史 ACK 不删除。当前 named artifact service 没有独立 registry Revoke/Quarantine durable writer，本变更没有伪造这个接口或用内存 append 代替实际撤回。

这些检查使用原接口的时钟/有效期规则。两轮跨 owner 读取仍不是跨存储原子 fence；调用者提供的固定 now 不等于未来运行时单调时钟或提交时授权。

## 数值与资源边界

原 profile 与原 Replay parameter_scope 精确匹配，不扩大到 descendant training。仅对新唯一行构造 `HeadStatisticsV1`，预览合同写入实际 g2 generation/prior digest；这是 moving-prior 输入预览，不是 fixed-anchor 累积 ridge，也没有调用新的 learner/update owner。

每次最多 63 个新 batch，加上父源；每个 batch 的 relations 与 snapshot 成员数为 1..4096，原源内容解析仍有 1 MiB 上限。总输入按去重前累计最多 65,536 行、64 MiB 源内容；最终 prospective source digest union 必须 ≤64。摘要明确暴露历史/新增/总行数、保留来源数和完整并集，不截断、采样或悄悄降级。

64 源回归在同一真实 fixture 中，30 个新 wrappers 加父源产生恰好 64 个 dependency digest 并通过；第 31 个新 wrapper 使并集超过 64 并拒绝。这一边界结果只描述该固定 fixture 的构成，不能当作所有部署的通用“30 sources”容量。

## 实际验证

### 普通测试

两次正常 `just test` 均为第一轮 exit 0，使用 Rust 1.96.0、nextest local、jobs=2、锁定离线依赖、独立 target；没有 raw cargo test，没有删测或重试筛选。

| Gate | 结果 | 编译+运行 wall | 子进程 user+system |
|---|---:|---:|---:|
| agentd decision_replay_binding | 37 passed；2 既有 skipped | 270.685995 s | 424.981701 s |
| hepta-learning-ledger | 129 passed；1 既有 skipped | 52.993916 s | 16.158273 s |

其中 8 项新测试全部通过。agentd 的两个 skipped 是仅由父回归显式调用的既有独立进程 child 入口；两个相应的父恢复回归在本轮通过。Ledger 的 1 个 skipped 是原来的显式主机 growth-curve profile；本轮没有将它计为通过。原始完整输出与状态保留于 `gates/`，ignore 源文保留于 `provenance/EXISTING_IGNORE_CONTEXT.json`。

两个测试事件最大单个子进程 maxrss（Darwin 原始字节口径）分别为 3,861,315,584 与 369,950,720；这不是总并发内存峰值。耗时包含编译与 fixture/回归，不是训练加速、吞吐、用户增长或模型质量实验。

新测试覆盖：真实重开后的 payload/缺失祖先拒绝、原首跳仍关闭、历史重复/续授 NoUpdate、等值独立 Decisions、顺序不变来源并集、成员冲突关闭、读取父之后的旧来源撤回传播、新贡献 Memory 撤回后 prepared 关闭、g1 ancestor expiry 与不同 Ledger storage binding、64 源边界。新 fixture 在同一测试进程内真实关闭并重开三个 owner；不把它写成新的跨进程安装测试。

### 独立静态审阅

joint_review 独立阅读 3 个核心模块、原 prepare/load/fit 边界、Ledger getter、8 项新测试及 fixture，未发现阻断已声明范围的问题。报告原件 SHA256 `2ad47d6b69bb5b848c25301ed4edd9c1ab8e565f73f4aac6798ad0f02460e47b`，见 `review/`。它未运行本实现的测试；本报告的运行结果来自上面的实际事件。

审阅还将原 compile_rows 与新函数的 5 处显式 metadata/包装变更反向还原，取得逐字节相等；记录 SHA256 `b7b7f039a07191d740bc3e1af8c58a4aa122a33d51640cd683fdd6f2ec07b3e5`。本轮已有 original-source Ledger correction/unlearning 与 new-source Memory 撤回；没有另外专门注入“仅新源 Ledger correction/unlearning”，保留这一覆盖边界。

### 机械收尾

两个受影响 crate 的 `just fix -p codex-hepta-agentd -p codex-hepta-learning-ledger --locked --offline` exit 0，wall 115.758274 s。Clippy 没有改动上述 9 个实现/测试文件；仅在一个无关既有 compaction 文件提出两处 PoisonError 闭包改为方法引用的机械修改。完整修改前/后文本和 delta 已保存，并将该无关文件精确恢复到 baseline SHA256 `1df528acb7dc1cae1c7dec872ab641df907691f6433aba0f9e59aa0e60e48576`。

随后正常限定差异的 `just fmt` exit 0，wall 0.372617 s，仅格式化其中 6 个路径的布局/导入顺序。原始差分 `gates/fmt-v1/MECHANICAL_FORMAT_DELTA.patch` SHA256 为 `bcf7ab8d6cc36ffd56bbe62483427a6f9a76abb3c3aaac96b660ed72fffea68f`。按照仓库 AGENTS 的顺序要求，fix/fmt 之后没有重跑功能测试；测试通过数绑定 `pre-mechanical/code/` 与对应 START.json，最终格式化文本另行列出 SHA，不冒称最终字节被再次执行。

所有本实现 gate 均在 main 的 macOS Apple Silicon 隔离副本上执行。另一个 agent 对未含此 §9A patch 的 ee850c3f Linux 组合树进行验收，不能把那轮结果归给本补丁。

## 剩余 installed-owner 缺口

§9A 闭合了 published-parent/新增唯一行的实际输入边界，后续有副作用的多代训练仍至少需要：

- 真实 runtime 当前安装槽位与参数 owner 的读取；不能由 CellPopulationRunV1 的 host table/version_vector、Selection、ACK 或本次 summary 代替。
- 显式 descendant 授权或版本化新 grant 合同，不能继承原 V1 target 就扩大训练范围。
- 在执行 fit/publish/adoption 的时点复验来源与实际安装身份，并建立资源、提交/fence 与失败恢复合同。
- 版本化多代 source closure、祖先 payload/授权继承及冷恢复；本次只接受真实 V1 g2 父模型。
- 独立 registry Revoke/Quarantine 提交接线，如后续产品需要此 authority。

此包没有运行新世界、Actor、模型训练收益实验或推送 GitHub。测试 fixture 为构建真实 V1 已发布父模型调用既有 first-hop fit/publish；新 §9A 生产入口本身没有 fit/publish/install。发布状态以 root 的独立发布 receipt 为准。
