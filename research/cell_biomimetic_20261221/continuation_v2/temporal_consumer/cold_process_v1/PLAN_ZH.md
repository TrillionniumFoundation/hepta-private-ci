# A5c 独立进程 cold adoption：最小实现边界

本文件是 2026-12-21 的实现设计，尚未执行新的 Rust 测试。既有 A5c 的 25 项 targeted tests 与原证据保持不变。目标是让一个已真实完成、发布、经过有限任务资格选择并激活的 temporal 候选，在原 warm 进程退出后由第二个进程恢复，并实际参与新 AuthBus 任务的正常 policy commit。普通 AgentdConfig 部署、开放任务收益与 RSI 不在本切片结论内。

## 1. 原有记录必须保留

原 `temporal_consumer/agentd_tests.rs` 在完成第三任务后，明确撤销 good 的 `source-policy.json`。不能重新启用这个旧目录，再声称原候选自然恢复采用。新切片使用单独的 warm fixture，完成选择和激活后封存并退出，不重跑原 25 项测试。

原 `source_fixture::Fixture::drop` 会删除原 Artifact owner 目录。Warm 必须保留真实目录和绑定，不能删除后重新发布同值模型作为替代。原 AuthBus/Fleet 目录也要在 warm 进程退出后继续存在。

## 2. 分开的进程阶段

| 阶段 | 动作 | 证据 |
| --- | --- | --- |
| Warm | 真实正 credit 候选完成 temporal journal，其后创建有限 holdout，原 Artifact Owner 发布，独立本地 selector 签名，原 registry 写 activation lease；关闭服务并退出 | 原材料、Completed、两种候选字节、ACK、完整公共配置与原签名、有限质量、activation state/frontier、原 AuthBus/Fleet 存储、PID/退出码 |
| Cold | 新 nextest 进程恢复原 source/Artifact/selection/activation，接收新 AuthBus 任务，实际 score，并用正常角色证据 prepare_v3/commit_v3 | 外层 warm 封存身份、不同 PID、入场记录、输出、新任务 checkpoint、durable receipt、真实计数和逐路径变化 |
| Cold refusal | 独立 activation 存储副本缺少原 frontier；恢复必须拒绝，不走 genesis/create 或补发 lease | 拒绝类型、未进入 scorer、未发授权、原成功场景不变 |

外层分别使用 `just test --lib -E` 精确 nextest target。Warm 进程退出后才产生外部封存清单并把预期 SHA 交给 Cold。同一测试函数中 drop/reopen 不满足独立进程要求。

## 3. 使用现有真实接口

- `TemporalCreditJournalV1::open/readback` 恢复原 training/witness，要求 Completed，不调用 admit/run。
- `prepare_action_publication` 和私有构造的 `load_published` 维持原 handoff/material/predecessor/exact issued request/ACK；不公开私有构造器。
- `LearningArtifactOwnerService::open` 带原 required_current_head，读取原 ACK，核对原 registry prefix 与 storage binding。
- `ArtifactSelectionVerifierV1::verify` 使用保留的公共 trust 和原 selection/signature；Cold 输入不含 selector 私钥，Cold 不重新选择。
- `FileAuthorityFrontierStoreV1::open` 与 `AuthorityLeaseRegistry::open_state_dir_with_trust` 恢复原 state/frontier；缺失报错，不调用 create/put_lease。
- `CellHeadSourceColdPolicyV1::load/score/new_policy_host` 保留来源、profile、selection、activation 和 admission 的现有检查。
- 原 Fleet、AuthBus、predecision capture 与 prepare_v3/commit_v3 在原身份下处理新任务。正常新任务角色签名仍然需要；它不等于重新选择模型或发放 activation。

## 4. 新的恢复记录与明确边界

现有 fixture 未持久化完整 issued request、owner 配置/签名、selection/public trust、policy profile、handoff 描述性样本、bundle records 与身份路径。新增有界 wire 保存原值，读取后使用产品验证器核对。Debug 文本不充当恢复记录，封存 SHA 不充当权限或抽样独立性。

`CellParameterBundleOwnerV1` 当前是内存 CAS owner。最小实现保存其原 records，在 Cold 的受信任宿主中按原顺序重建视图，并逐项绑定原 scope、组件、bundle digest、原训练 material 的 bundle_owner_head。该投影不发新 artifact publication，也不声称生产 durable bundle owner 已完成。

Cold source authority 只读取原 source policy，每次检查 owners/material/use digest、revision、enabled 和有效期。model-update 方法直接拒绝。原 source 撤销或 current owner 不符均停止。

Selector 私钥只在 Warm 的进程内生成和使用。只输出公共 key、原 signature、trust 与验证 digest，拒绝含私钥的 Cold wire 字段；Cold 仅构造 verifier。独立 PID、明确导出 schema 和 Cold 调用路径共同限定本次检查范围，不声称能凭一个字段证明任意宿主没有秘密。

## 5. 数值和持久变化必须照实记录

prepare_action_publication 会经 read_candidate_handoff 重算原 1 行描述性 paired 输入，包括一次 baseline 和一次 candidate 评价。这是恢复开销，不是新的独立质量评价，也不能记为全程零推理。新任务 source scorer 另计一次。

Cold 新增训练、artifact publication、selector 签名和 activation lease 发放均应为零，并用实际路径/入口计数与原历史绑定核对。任何失败都保留原训练、ACK、选择与激活事实。

文件审计分为原训练/source/Artifact/selection/activation 的保护范围，以及预声明的新 task、AuthBus/Fleet 合法状态更新、policy receipt 输出范围。恢复 open 如只同步或修改合法元数据，也要逐路径记录 size/SHA/mode/时间变化；不能笼统宣称全目录不变。原来源内容发生未解释变化时保留差异并失败。

## 6. 实现与运行范围

源码只新增在本目录，按 codec、owner restore、warm export、cold task 和 overlay 拆分，单模块小于 500 行。原 A5c 源/证据不改；隔离 overlay 对原私有 fixture 加测试子模块，保留挂载 diff 和输入身份。

编译完整真实 codex-hepta-agentd，沿用三个既有 research crate 的 dev-only 挂载；不添加 canonical 生产依赖、不裁剪生产 crate、不暴露私有 capture。执行由 root 在冻结审阅后安排 just test → fix → fmt，不复跑旧 25 项或事后复测。
