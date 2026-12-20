# B25：真实计算、当前 owner 与训练闭环

## 本批能确认到哪里

| 环节 | 本批实际实现或调用 | 证据边界 |
|---|---|---|
| 数值配置 | 注册 scale、rounding、unit、normalization；checked i128 有理缩放与精确误差界 | 是固定点算术转换，不是文字、声音、图像或视频 encoder |
| Cell 评价 | typed metric 观察、单位/样本约束、policy 阈值计算与结果重算 | 观察身份和阈值结果不是测量 producer 或训练收益证明 |
| Split 计划 | 完整 child/route/state/bundle 计划与预先给定模板、telemetry、评价引用的组合 | 大张量、状态转换与最终安装仍由各 owner 持有 |
| Authbus | 当前 owner/readiness/trust 检查，队列提交及原身份 reconcile | QueueAccepted 只说明入队；不说明 forward、输出或训练成功 |
| 策略 host 测试 | 真实 prepare/commit API、durable Decision ledger、幂等与 cold reopen | 候选 utility、模型/scorer 身份、校准值是测试手工输入 |
| Prompt 管线测试 | 真实 registry/pipeline 的编译与 staged bytes | ByteTokenizer 和手工选定的 HeuristicNoCertificate portfolio；无 live provider 或全模态生成 |

固定点代码确实做数值运算。[codex-rs/hepta-types/src/numeric_conversion.rs:1–260](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/numeric_conversion.rs#L1-L260) 的目标舍入规则来自完整 profile；[codex-rs/hepta-types/src/fixed.rs:1–125](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/fixed.rs#L1-L125) 的旧算术有独立语义。因此把同一 raw i64 当成兼容张量并不足够，还要绑定量纲、归一化与舍入。这里没有对 encoder 原始媒体作特征提取，也没有 NDU reverse-mode 梯度。

## 不能把 supplied score 当作 actual forward

V1 产品测试构造一个 utility 原始值为 7、confidence 为 ONE、OOD 为 ZERO 的候选，再提交 scoring commitment；V3 改为原始值 17，仍是手工填值。两个文件调用了真实策略 host 的检查和决策接口，但没有 numerical model loader、encoder、训练步骤或参数保存调用：[codex-rs/hepta-agentd/tests/intuition_policy_product.rs:77–178](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/tests/intuition_policy_product.rs#L77-L178)；[codex-rs/hepta-agentd/tests/intuition_policy_product_v3.rs:205–311](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/tests/intuition_policy_product_v3.rs#L205-L311)。

V3 的 `IntuitionPolicyLearningSink` 在这条路径中负责把 Decision 写入 ledger。源码中的 cold reopen 恢复 ledger/witness 并检查一条记录，不读取网络参数或 optimizer 状态：[codex-rs/hepta-agentd/tests/intuition_policy_product_v3.rs:338–560](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/tests/intuition_policy_product_v3.rs#L338-L560)。因此不能用测试名称中的 product、learning 或 model digest 声称全模态 learned forward 已经连接。

此前已覆盖的 `hepta-agentd/src/intuition_policy.rs`（blob `1cb7ac1d96134ea35f5fda4aaaab702f40376461`）确有 prepare/commit 生产边界；本批测试与其语义相符。此前 `objective_frozen_credit.rs`（`01b9fe97bd4fe77ac47c669e3fae41b8db8b8f28`）有窄 Q24 eligibility 更新预览；此前 `hcsn_pen_model.rs`（`bfcfb952621d4603b6853455ffb329663b501336`）有固定 PenDigits 模型的数值加载/预测。**这些已有实现仍保留其窄任务信用**，不能由本批“未调用模型”反推全仓没有数值模型，也不能用这些窄实现代替全模态 NDU 训练闭环。

## 三类恢复各自有对象

`authbus_checkpoint.rs` 保存的是 owner/generation/replay witness；`prompt_runtime_tests.rs` 重开的是 staged attachment、dispatch 与 terminal bookkeeping；V3 policy 重开的是学习事实 ledger。它们与 tensor checkpoint 的恢复是不同对象：[codex-rs/hepta-agentd/src/authbus_checkpoint.rs:1–266](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/authbus_checkpoint.rs#L1-L266)；[codex-rs/hepta-agentd/src/prompt_runtime_tests.rs:264–516](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/prompt_runtime_tests.rs#L264-L516)。

派发代码在 ACK 丢失后使用原身份 reconcile，UNKNOWN/indeterminate 保留并阻止盲目重发。当前 owner 的 readiness/trust 检查支持请求资格，不产生模型训练授权或下一次调用的完成证明：[codex-rs/hepta-agentd/src/authbus_dispatch.rs:1–334](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/authbus_dispatch.rs#L1-L334)；[codex-rs/hepta-agentd/src/authbus_ingress.rs:1–264](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/authbus_ingress.rs#L1-L264)。本次没有对这些状态做远端重放或故障复现。

## 真实状态投影也不是完整权重安装

为核对 split 契约，补读了既有覆盖的 `hepta-neuron/src/cell_split.rs`（blob `8bb63c98841c35f1c387c7a96cfca5c1280f87bc`）1–250 行。它明确将已提交的 neuron checkpoint 投影为 child 状态向量；132–208 行要求 recurrent/eligibility 的精确 Partition mapping 和 optimizer Reset。返回的 migration payload 不自行发布 checkpoint、切换 artifact 或更改路由，外部 owner 仍须验证父配置、writer handoff 和 child artifacts。这一段是实际 Q24 状态机制的正证据，不应被报告成完全没有实现。

既有 runtime 消费者（blob `7f376c82a3d8d36344ba67254244b6ad797c0811`）651–760 行检查父 checkpoint 已提交、generation/fence、candidate weights、selected weights 保持、cache/message fence 与 byte bound。它不在这个片段里验证四个语义 bundle mode，也不能替代外部数值张量身份。补充读取范围逐项存于 `SUPPLEMENTAL_CONSUMER_READS.json`；新覆盖信用为零。

## 下一条必须能被实际验证的训练链

后续闭合应绑定同一个受许可的数据和参数版本，逐项留下可复核产物：真实输入/encoder 特征；被加载的数值 head/生成器参数；实际 forward 输出与对应 NDU law；对这些参数的真实 loss/adjoint 或资格允许的 update；新参数字节的持久化；冷启动加载同一新版本后的数值 forward。当前 owner、Replay/FinalUse、generation、预算和 UNKNOWN 保持原界限。成本应按原研究合同只计一次，不能由新增记录字段推断收益。

这是后续普通功能验收需求，不是本批新增运行。B25 未修改研究参数、阈值、科学菜单或任一实验结果，也未为已有失败补写通过结论。
