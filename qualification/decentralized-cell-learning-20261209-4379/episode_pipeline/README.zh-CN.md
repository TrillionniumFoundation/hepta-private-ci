# 已签 Episode 消费与真实 CellHead artifact 执行

## 本轮实际完成

本目录把两个原来断开的软件环节补成可审阅实现：从唯一 `LedgerWriter` 当前认证切面得到 input/target 分离的 Episode，以及把实际模型字节解码为 `CellHeadV1` 后执行 candidate/base 的 holdout provider。另在已经公开给优化过程的 16 个真实 3,072 维状态上，实际运行了 parent 和 candidate 各 16 次，验证新 artifact codec 的读出与此前 native Circuit 读出一致。

这关闭的是指定软件合同和实际字节执行缺口。没有新用户轨迹、没有新盲测任务、没有新的 encoder 调用，也没有把软件测试中的行为概率当成真实 teacher propensity。当前仍缺少从原生产调用点到用户动作前语义正文、实际 encoder feature 的完整可认证关系。

源码基线固定为 `3ffe1e370c2759322f6598b1221e11e7521f4c8e`，不是构建机上找到的旧工作树。Linux 独立构建区域核对了完整构建范围的 10,398 个 Git blob；基础 tree 为 `74d100da675b92997f6fd3fa9871eb2130d586cc`，Cargo.lock SHA256 为 `fb44c80635050e54d2afa5a6bef3412be804b7f83585c683f3c111cb45e0b1d2`。本目录仅发布资格材料与补丁，未把 Rust 模块直接写入 main 或其他产品分支。

## 可审阅的源码与顺序

[SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) 固定 14 份最终源码、来源 tree、每段 patch 的 hash 与修改规模。[完整补丁](patches/complete_source.patch) 和下面五段顺序补丁分别在独立 Git index 上验证，应用后 tree 完全相同。每段都小于 800 行；它们是同一最终实现的审阅拆分，未声称各中间阶段都独立编译过。

| 顺序 | 改动 | 修改行数 | 作用 |
| --- | --- | ---: | --- |
| [01](patches/01_real_cell_head_codec.patch) | HCHPOL01 codec、动作合同、3 项测试及共用测试 fixture | 431 | 实际解码参数、重算 head 身份、原生 forward |
| [02](patches/02_actual_holdout_provider.patch) | 真实 artifact holdout provider 与 cohort digest | 449 | 在已有 holdout owner 合同下实际执行 candidate/base |
| [03](patches/03_provider_integration_controls.patch) | 4 项真实 runner/provider 合同测试 | 388 | 验证消费后执行、错误绑定、未知 propensity 等边界 |
| [04](patches/04_sealed_owner_episode_projection.patch) | sealed Episode 投影与 4 项签名 ledger 测试 | 520 | 保留原 Decision、当前 Outcome、correction/revocation |
| [05](patches/05_actual_artifact_replay_cli.patch) | 实际 artifact 冷解码与录制 feature replay CLI | 174 | 在独立进程读实际模型字节并核对真实参数输出 |

完整源文件在 [source/](source/) 中。未添加依赖或修改 Cargo.lock。并行实现的 `cell_head_edit` materializer 及其 7 项新测试由相邻 `action_edit/native_materializer` 资格包管理；本目录保留共同 Linux 构建的原始收据，避免对同一构建重复计数。

快照另外保留精确 `3ffe1e370c2759322f6598b1221e11e7521f4c8e` 的原 workspace 与两个所属 crate 的三份 `Cargo.toml`，让仓库 formatter 按实际 Rust 2024 edition 解析这些源文件。身份见 [FORMAT_OWNER_CONTEXT.json](validation/FORMAT_OWNER_CONTEXT.json)。`SOURCE_MANIFEST.json` 仍只列 14 份研究源文件；这三份上下文文件另由 `PACKAGE_MANIFEST.json` 绑定，没有修改依赖。该片段目录不是可独立构建的完整 workspace；重建必须在完整精确基线应用本包补丁。

## Episode 数据合同

唯一入口是 `LedgerWriter::rebuild_learning_episodes_v1`，实现见 [episode_projection.rs](source/codex-rs/hepta-learning-ledger/src/episode_projection.rs)。它读取当前 owner 持有的 ledger，而不是接受任意 JSON 自称为认证轨迹。

投影先核对当前 objective、完整 dataset receipt 与 ledger 的关系、backend/witness frontier，以及 1..4096 的有界记录范围。输出类型的构造字段保持 private。`revalidate` 要求当前 objective 和整个 frontier 仍与原切面一致；后续任何 append，包括无关 append，都要求重新冻结并重建。

| 视图 | 保留内容 | 使用含义 |
| --- | --- | --- |
| `input()` | 原签名的 run snapshot、objective、policy、candidate roster 及 completeness commitment | 仅动作前上下文的承诺视图，不是可解码语义特征 |
| `teacher_decision()` | 原 Decision 与精确 Q32 chosen propensity | teacher target；未选择动作的完整概率分布仍未知 |
| `current_outcome()` | 原当前 Outcome，或没有记录；terminality、单位、原因、watermark、修正谱系均保留 | pending、censored、unknown 均不会自动变成零奖励 |
| `terminal_value()` | 仅实际 Terminal 且存在的 scalar value | 调用者仍须按原 unit profile 解释 |

一个实质修复是把 Decision 的 `support_digest` 排除出模型输入。原 `evaluated_shadow` 的 support 包含 `intuition.receipt_digest`，后者可能提交已选动作；即使只是一个 hash，把它当作动作前 feature 仍会混入动作后的信息。原 support 完整保存在 target 侧的认证 Decision 中。测试实际改变 teacher action 和其 postdecision support，要求输入视图保持不变。

Correction 只改变重建切面中的当前标签，保留相同输入。Unlearning/revocation 使新切面不再含被撤销标签；已生成投影在使用前会因旧 frontier 被拒绝。缺失记录不会被补成终止观测。代码不执行外部工具、不重放真实效果、不消耗 holdout，不产生 source-use 或模型发布权限。

### 原生来源仍由原 owner 负责

原 `hepta-agentd` 的 `native_terminal_capture` 协议保留原 Observer 身份、Memory Replay 来源和当前 Decision/live run 校验，并在写入前后复查来源；丢失回复沿 exact append intent 对账，不重新执行工具效果。`DecisionReplayBindingV1` 则要求原 Generator 为 Decision 与 Replay source 的关系签名。这两项现有合同必须保留，Episode 投影不替代它们。外部物理执行成功也不自动等于任务效用。

当前已签字段没有绑定任意数值 feature 的生产关系。`CoherentLaneFSnapshotV1` 的可复算内容是版本号和模型/算子/checkpoint digest；它没有用户文本或工具执行前的语义状态正文。把 snapshot digest 编码成数字、给 JSON 加上 `available_at`，或仅把 witness 构造器设为 private，都不能补出这个缺口。下一增量应在拥有实际正文的原生产调用点，调用真实 `SharedEncoderOwnerV1` 并绑定原输入、request、encoder/generation、feature 和当前授权关系。

## 真实 artifact 与 provider

[cell_head_policy_artifact.rs](source/codex-rs/hepta-intelligence/src/cell_head_policy_artifact.rs) 定义明确的 `HCHPOL01` 二进制 profile。它包含完整实际 CellHead、generation/encoder/head 身份、有序 action labels、独立 abstention label 和 minimum margin。解码有 16 MiB 上限，拒绝缺字节/尾随字节，最终调用真实 `CellHeadV1::new` 重算 canonical 参数 digest。

策略执行直接调用实际 Q24 `CellHeadV1::evaluate`：共同 i128 累加、向零截断、原生输出范围和 U/abstain 检查保持原样。只有唯一最大动作且达到 minimum margin 才选该 action，否则选显式 abstention。该确定性策略自身的 evaluation probabilities 可以是 0/1；这不是 teacher 的行为概率估计，也没有用 softmax 虚构 teacher 分布。

[cell_head_holdout.rs](source/codex-rs/hepta-intelligence/src/cell_head_holdout.rs) 实现现有 `ProductArtifactHoldoutProviderV1`。它在消费收据下解码两份实际字节，对所有 feature/action/runtime/encoder/generation/cell 绑定做完 preflight 后才开始真实 forward。执行计数记录 attempted/completed；exact-plan retry 会重复纯 head 计算并累计成本，不会把它记为新的独立样本。

Cohort 由可信数据 owner 供给。其 manifest 是完整性绑定，不能把任意输入认证为真实轨迹。`available_at` 只能承载上游已经认证的因果元数据。当前 OPE 接口需要完整已知行为分布；仅有 chosen propensity 的真实 Episode 不会被自动转换成这个 cohort。软件集成测试中的概率和标签是明示 fixture。

## 验证结果与证据分层

原始日志在 [validation/raw_logs/](validation/raw_logs/)，权威终态及 job 启动原件在 [PROCESS_RECEIPTS.tar.gz](validation/PROCESS_RECEIPTS.tar.gz)。本次共同构建的 test 总数为 **438 passed，2 skipped**：

| 作用域 | 实际运行结果 | 新增测试范围 |
| --- | --- | --- |
| `just test -p codex-hepta-neuron` | 201 passed，0 skipped | sibling materializer 7 项 |
| `just test -p codex-hepta-intelligence` | 94 passed，0 skipped | codec 3 项、provider 4 项 |
| `just test -p codex-hepta-learning-ledger` | 143 passed，2 skipped | sealed Episode 4 项 |

两项 ignored 的原因不同：`feedback_projection_crash_child` 是由父测试调用的 subprocess helper；`signed_product_history_curve_append_lookup_reopen_and_exact_retry` 是显式 target-host 历史增长 benchmark。本轮没有运行后者，不能把它列为通过。

随后按仓库要求完成 scoped `just fix` 和 `just fmt`，没有在 fix/fmt 后重复这些 scope tests。最初 test fixture 在两个测试模块重复加载，后改为 crate 内单例 fixture；最终 Clippy 编译过测试模块。数值 codec/provider 实现与已测版本只发生格式化。ledger 的最终格式化源码以及所有 pre-test 输入快照分别保留；[EXACT_SOURCE_SNAPSHOTS.tar.gz](validation/EXACT_SOURCE_SNAPSHOTS.tar.gz) 记录原件，不能把最终格式化源码 hash 冒充先前 binary 的源码 hash。

统一交付的第一次 formatter fixture 只复制源文件、没有复制所属 Cargo 元数据，原 formatter 因而默认 Rust 2021，并在 `production.rs` 的既有 let-chain 处退出 1。[原失败回读](validation/QUALIFICATION_FORMAT_V1_FAILURE.json) 完整保留。修复仅恢复上述原 owner 上下文；随后重新执行必要格式门，并逐文件比较 SHA。没有把修改后的源码冒用为先前实测源码，也没有因此重跑 438 项 scope tests。

`cell_head_policy_replay` 例子使用最终源码另行真实构建并运行。其 binary SHA256 是 `a4cfd7e51ecb41d2b8c0f20bce90ab2cf4b36c6d9cc2a8c0d1a362bbcb1cf2f8`。sibling materializer 使用的是更早已编译 binary `f4f2721a1405799d2188b03c0e9d3c0d99a1a19f09277f955f6312eb674dfca7`，有独立 pre-format 来源证据。

### 32 次真实执行

[actual_model/RESULT.json](actual_model/RESULT.json) 和 [ACTUAL_EVIDENCE.tar.gz](actual_model/ACTUAL_EVIDENCE.tar.gz) 保留两份实际 artifact、冷解码后的 canonical 字节、16 行录制 feature、完整 logits/value/U/abstain 输出以及四个独立 CLI 进程的 stdout/stderr。

| 对象 | head digest | HCHPOL01 字节 SHA256 |
| --- | --- | --- |
| parent | `1242aaf5a09b2320b6bf7892f57fb5b645b7d89003213eb1d334e039bbfddd6c` | `8b282d15e81e7338e17d9facc8bd28253d4d22e229d2d06b41790015569e1dbd` |
| LP candidate | `0946d32269323c1ca0244f8ae58ddf2b9c1006d506e02d27c0a82cd4b5e664bd` | `13fcd03ca3a29c96b68759563cbf579a8f3ae4a577663602cb3c998e5cf04517` |

每份 artifact 为 98,521 字节，decode/re-encode 完全相同。实际 parent/candidate 各 16 次读出与此前 native 结果逐行相同。原 native router 在 tie 时取第一个 maximum，而 HCHPOL01 对 tie abstain；这 16 行均有唯一 maximum，因此本次一致不能推广为所有输入下两种 profile 语义相同。

这些状态此前已用于生成、选择和检查编辑；本轮目标是实际 artifact 执行合同，不是重新宣称 16 个盲测任务成功。没有 teacher 调用、fresh encoder、未知 teacher 分布补全、OPE 通过或新任务泛化结论。四个进程合计约 0.967 秒属于本次运行 wall time，不能据此推导训练加速比。

### 失败与排除项

初次直接拉取目标 commit 超时；随后离线 pack 首次只建立外部 index，未安装到 repo object store，导致 checkout 失败。通过 `index-pack --stdin` 安装精确对象后才完成目标 tree 验证和编译。Episode 第一轮因 fixture glob import 带来的 `assert_eq` 宏歧义编译失败；显式导入后第二轮通过。原始失败日志/终态保留，未计为成功测试。

Clippy 建议修复的既有 `intuition_qualification_v3.rs` lambda 与本任务无关，已排除并恢复；它不在最终 14 文件补丁中。没有重复运行真实工具效果，没有访问 Mac，没有创建定时任务。

## 独立数学复核

[独立复核报告](independent_review/REVIEW.zh-CN.md) 记录实际 head 身份替换问题的修复、逐行 Q24 interval 的充分条件、robust LP 的量化和全维度扰动余量、以及 r=0 退化合同控制。身份控制验证实际 parent/candidate/两个 child；有限枚举用于发现符号/边界错误，不替代 3,072 维一般论证。原生调用数和新任务数均为零。

## 仍保持 open 的集成条件

1. 真实外部 Agent 的可授权动作前语义正文，以及由原 owner 实际调用 encoder 产生的 feature witness。现有已签 run snapshot 不包含该正文。
2. 该 witness 与原 Generator、Observer、当前 Replay grant、epoch 和 Decision/Episode 的精确关系；action digest 单独不足，因为原 native action digest 不包含 request_id。
3. 正确处理缺失 teacher 完整行为分布的监督学习路线；不能为接入 OPE 而猜分布。
4. 新的独立任务和效用标签、隔离后的泛化测量、真实用户规模/并发负载及成本。软件认证、局部整数证明和历史反馈修复分别解决不同问题。

后续应沿这些具体调用点继续补接口和实测；本目录没有把仍缺少生产来源和新任务证据的总目标标成完成。
