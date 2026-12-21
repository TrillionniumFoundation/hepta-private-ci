# B35 真实消费者与原全模态目标的映射

## 已显示的产品链

1. `model-provider/src/provider.rs:497–519` 用当前 ProviderInfo/AuthManager 与 codex_home 构造目录 manager；`models-manager/src/manager.rs:339–438` 根据原资格/刷新策略调用 endpoint 并更新 ModelInfo/ETag；`476–515` 是实际 cache 输入消费。这是 F35-01/02 的真实消费者证据，非仅类型声明。
2. `amazon_bedrock/mod.rs` 的 Mantle/Runtime 分支及 `auth.rs` 的已选 source 决定请求路由和合法凭据来源。固定目录、region allowlist、能力开关不会产生本地神经参数，也不保证外部资源现时可用。
3. `models-manager/model_info.rs` 把 context/truncation/personality 配置应用到 metadata；`model_presets.rs` 仅兼容旧提示键。test_support 特意绕过远端与 cache，是 fixture。
4. `hepta-evidence/authbus_outbox.rs` → `authbus_outbox_worker.rs` → `authbus_recovery.rs` 实现消息持久准入、当前 owner lease、重放 witness 与退休责任。payload 在此是有界 opaque 字节；下游是否把它解释为训练样本必须另证。
5. `hepta-supervisor` 两个 CLI 调用已存在的 read/diagnose/directive 函数，显式恢复资格不等于执行成功。原进程测试区分 kill 请求和已观测退出。
6. `hepta-operator-acceptance` 明确是固定历史候选与 product oracle 的 bounded soak receipt 验证。source 要求 authority=false，不能把其 report/seal 字段迁移成当前模型权威或产品部署结论。

## 不可混同的四类 checkpoint/模型对象

| 对象 | 本批消费者 | 能证明的内容 |
| --- | --- | --- |
| models_cache.json | ModelsCache/ModelsManager | 某目录快照及其 freshness/ETag/version；当前默认身份绑定尚有缺口 |
| prompt/personality metadata | ModelInfo config overrides | 模板与预算描述，不是参数张量 |
| ReplayCheckpoint / WriterHandoffCheckpoint | evidence/supervisor | 重放/责任/owner 恢复状态，不能自动扩展到 numeric weights |
| frozen qualification receipt | operator acceptance | 固定历史证据绑定与限制，不是当前训练 loss/质量/最优性 |

## 原目标尚需独立证据

真正新增的 encoder 初值必须绑定实际输入和该次前向计算，不能只读取 cached memory。若要用 Markov/HJB 表达，还须证明或假设该 state 对未来 transition/reward 充分；目录中存在 modality 字段不提供这个条件。

NDU/portfolio 需要同一合法 generation process 的明确 law、utility、预算、stop/jump/cost 及可微/伴随合同。这里的默认模型选择和认证 retry 不是该优化控制。exact 小型实验的有限证明与当前大模型产品闭环范围必须分开，ROOT 的既有正负结果不因本批静态阅读而变化。

数值训练更新与 checkpoint 冷加载需要实际参数文件身份、完整数值 shape/dtype/finiteness、加载入口及其进入真实 forward 的调用证据。消息 ack、semantic ledger、prompt personalization、历史 witness 恢复不满足这些条件。本批没有新 optimizer/encoder/head-loader 执行，不能给这条原目标链新增“已闭合”标签。

## 后续范围

下一固定50路径依 ROOT 当前优先级转向尚未读的 native neuron/head、learned/numeric/task bridge、递归数值通道与 checkpoint 源；逐项核哪些是研究 harness、合成 world，哪些有实际生产消费者。这里只静态读，不把 native/production 路径名当执行证明，也不为任何 UNKNOWN 操作重发或放宽资格。已有神经/训练模块的完整审计记录沿固定树继承，不重复给信用。
