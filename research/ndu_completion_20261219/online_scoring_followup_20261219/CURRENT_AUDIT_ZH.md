# 当前源码与目标差距：aa7b639a 固定快照

本清单覆盖完整 Git 树盘点及 NDU 目标直接相关的源码/调用链阅读。
它不表示全部源码逐行审阅或整仓行为已被证明正确。

## 全树与来源

固定提交 `aa7b639acd3b3708f004fc6ee0c9791af3797a39` 共 13,294 个 Git blobs，
183,107,767 字节，239 个 Cargo manifests；`codex-rs/hepta*` 下 1,513 个
Rust 文件；`.hia`/`.hepta` 扩展名文件为零。HIA JSON Core 和留存实验存在，
扩展名计数不表示没有 HIA 工作。详细分布见 `REPOSITORY_INVENTORY.json`。

该分支相对旧报告提交 `257d63a3f10daa3ef09c10dce17676e8034695f0` 已增加
74 个可达提交（含合入主线历史）。原研究 `README` 与 `REPOSITORY_AUDIT_ZH`
仍保留旧调用链状态；当前状态应以以下源码和新执行证据为准。

## 已确认的工程进展

| 路径/入口 | 当前事实 | 证据范围 |
|---|---|---|
| `hepta-ndu/src/generation_completion.rs` | 有界有限状态、预算、horizon 和 expectation/entropic completion solver | 优化调用者给定的有限模型 |
| `hepta-ndu/src/generation_execution.rs` | solver-owned session 保留 refinement 索引、变量费用、支持的后继和显式 completion | 不能自行判断媒体语义，也不授予执行权限 |
| `hepta-infer-worker-host/src/model_worker_generation.rs` | `GenerationWorkerSessionV1` 接已有 worker 的真实 run，包含执行后的 validator 反馈 | 原集成测试为确定性线性 driver 与实际 bytes validator |
| `native_generation.rs` | 多步 session 接真实异步 App Server 边界，保留步骤与成本 | 原过程集成验证使用 mocked provider |
| `native_generation_profile.rs`、`native_cli.rs`、`bin/hepta-infer-worker.rs` | profile/session flags 安装到原 CLI；输出结构投影；journal 恢复 | text/JSON 合约、有限状态和真实输出来回，不是四媒体模型资格 |
| `continuation_runtime/native_capacity_v1` | 原保存门记录 166 包测试通过、0 skipped，同源 CLI 构建、fix/fmt/Bazel lock | 本审计读取原件身份，不把它计为本轮重新运行 |
| `continuation_runtime/generative_online_v1` | 32 测试输入，三策略实际 128 次 Qwen3-0.6B T4 调用，冻结输出完整 | text restoration，decoder 训练次数为零 |

前三个 Rust 模块路径以 `codex-rs/` 为根；其余 native 模块位于
`codex-rs/hepta-infer-worker-host/src/`。这些进展已经关闭旧报告中的
“completion solver 只有测试调用、worker 完全未接”描述所指的工程缺口。
当前 `NATIVE_GENERATION_CLI.md` 同时明确：此模式不能与
`--context-query` / `--intelligence-*` 组合，也没有安装
`AgentdIntelligenceInvocationProviderV1`。

## 仍影响根目标的具体差距

1. **当前 native 控制状态只包含字段存在性。**
   `NativeGenerationProfileV1::project_output` 从 declared string fields 的
   非空和字节范围检查得到唯一 `field_mask`，同一个 mask 只能声明一个状态。
   对于同样字段齐全但内容相反或正确性不同的两个输出，Bellman 状态一致。
   `previous_candidate` 被交给下一次模型 prompt，却不进入效用求解状态。
   因此该结构控制层还不能独立实现按实际语义质量重分配多模态计算。
   后续应引入目标相关、只使用可见信息的状态/critic 接口，并测量其转移和
   终端效用；不能把字段齐全直接当语义正确。

2. **当前已经训练的 gate 在全特征域都是停止。**
   `generative_controller/GATE_DOMAIN_PROOF_ZH.md` 固定真实权重后给出的
   实数优势最大值为 −0.005260619644827749；整数优势最大值为
   −176128/(4096×8192)，两头量化误差界约 0.000560095。
   本次实际 sealed scoring 与此相符：NDU 等同 always initial，四位参与者
   的所有缺失字符准确率仍为零。提高同一 gate 的量化精度不会创造缺失的
   refinement 收益。应首先建立有效生成/修订动作，再在独立评价条件下拟合控制。

3. **训练对象尚未覆盖用户要求的全模态生成模型。**
   早期四模态小网络虽更新 adapter/flow/policy/head，但其文本/媒体质量诊断
   仍未支持自然语义生成。后续真实 Qwen decoder 提供了可执行自然文本模型，
   但模型权重固定、无 encoder 新前向、无 decoder 训练；七维 critic 学习
   不能代替共享生成网络的 NDU 训练。应明确哪些参数参与目标、梯度或其他更新
   怎样穿过实际生成过程、模型更新后如何重新校准控制及评价旧能力。

4. **普通 agentd 完整启动组合仍有独立缺口。**
   当前 `AgentdConfig` 默认 runner/provider 为 None；`canonical_intelligence_enabled`
   要求两者同时存在；本次对 `hepta-agentd` 的符号搜索仍仅发现
   `with_intelligence_invocation_provider` 的定义。新增 worker CLI 解决的是
   显式 generation profile 路径，不能替代普通 agentd 组合验收。

5. **真实费用目标还没有全量闭合。**
   native session 的 units 是声明的逻辑费用，实际 tokens/memory 分开记录；
   在线研究 utility 只采用 output-token 费用。模型载入、输入 tokens、调度、
   设备分配、训练与评价开销尚未用同一固定价格规则进入总目标。
   本次报告保存了全部可观察原成本，未对共享 setup 费用任意摊分。

6. **HIA 的作用目前集中在可界定的小核。**
   相关记录已超出旧“从未运行任何 workload”的状态，但需要按每一个 kernel
   的实际 admission/emission/evaluation 范围阅读；小型质量/整数决策核不能
   推出完整张量反传、设备算子或端到端训练吞吐优势。

## 后续最小实质验收

先让一个生成动作在严格限定任务上取得可复核的缺失内容收益，再使状态/critic
能够区分何时值得继续、何时应停止；比较同一模型、同样允许的信息、同一费用
规则下的 static、greedy、期望效用和 NDU。再扩展到两种有明确同步关系的输出，
让联合效用真实约束共享状态；最后扩大模态和可塑参数范围。
普通 agentd provider 组合与张量/HIA 执行是分别需要实测的工程任务。
本轮评分已经关闭现有在线实验的评价缺口，没有把该结果计作这些任务的完成。
