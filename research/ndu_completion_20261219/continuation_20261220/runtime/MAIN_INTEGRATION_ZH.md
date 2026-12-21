# 主线与候选的产品整合核查

## 1. 固定源版本与结论

本报告比较两个不可变源码快照：

| 角色 | 固定 Git SHA |
| --- | --- |
| 主线基准 | `dd25ea192c1be82044066706d38d894f74865ee6` |
| 候选研究分支基准 | `5e6e4981f4884f45ff521e55207f83af7692f335` |

**候选中存在可整合的有限状态生成控制和已有候选完成接口；直接用候选树覆盖主线会丢掉主线已增加的 Sequence Reader / Cell 接线和 Neuron journal 支持。** 最小正确方向是在主线上增量整合候选功能，同时保留两类持久化记录、原有 acquisition fence、主线模型身份与 source fingerprint，并补齐每次生成动作的 intelligence/context owner 绑定。当前两个快照的 Agentd 默认配置都没有完整连接 canonical intelligence 的 runner 与 invocation provider；这一事实不能解释为主线没有可用的库级推理能力。

核查范围为：完整阅读主线的两份契约文档；阅读 Agentd config/state/runtime/ingress 中相关完整实现块及完整 CLI `main.rs`；完整阅读候选 `native_generation.rs`、`native_generation_profile.rs`、`model_worker_local_candidate.rs` 和 `local_candidate_completion.rs`；核对 CLI 组合约束及共享文件的精确差异。没有以文件名搜索代替内容审阅，也没有在本轮执行 Rust build、远程作业、部署或产品源码修改。本报告不把历史测试结果视为未来合并版本已经通过验收。

## 2. 主线已经具备的能力及其边界

### 2.1 Sequence Reader Host V2

主线具有 opt-in 的异步宿主组合入口：已有 Unix acquisition client、provider 和 authorized worker 消费已经处于 `Assigned` 的 ordinary inference control owner。`UnixFinalUseAuthorizer::into_sequence_reader_host` 消费原 authorizer，并保留原 verifier、nonce store、metrics owner 和唯一 worker claim；其职责不是发行 authority、选定 artifact/source、预约算力或结算 token。

`run_existing` 的恢复契约具有实质性内容：两个 execution WAL 中存在匹配结果时返回 `Recovered`，不再获取许可或运行模型；已有 host attempt 或不完整执行事实时返回 `ReconcileOnly`；fresh Assigned 请求在 issuer await 前写入并同步 40-byte acquisition fence。取消、连接中断、拒绝或数值失败都不会抹掉 fence。宿主必须保存原请求与 attempt file 的映射，不能换文件名后把不确定执行当新请求再跑。该 fence 与两个 WAL 并不是一个三存储原子事务，未解决的 acquire 状态仍须 reconcile。

模型 receipt 是模型计量，不等于完整宿主延迟、能耗或 token settlement。文档中的 real Unix / CPU Q24 Reader 测试使用本地 authority/source fixture；同进程 drop/open 也不等于进程或机器重启验收。

来源：[SEQUENCE_READER_HOST_V2.md（主线固定 SHA）](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-infer-worker-host/SEQUENCE_READER_HOST_V2.md)。

### 2.2 Cell Sequence Bridge V1

主线还具有将上述执行生命周期接入 Cell 的分阶段桥。其输入是**已经获准的、有界 canonical Q24 feature sequence 序列化**，不是直接接收自然语言、声音、图片或视频的通用 encoder。它核对 tag、source identity/expiry、维度、数值、mask 与时空坐标，重建原有 V3 sequence 并要求与宿主持有的 source 一致。

Reader 的 scalar 输出通过明确的模型 profile 映射为 `drive = scalar * e_index`、`prediction = 0`；width/index 和零坐标是声明的一部分，新的 head/manifest/runtime 绑定 projection 与 codec fingerprints。它不是把旧 scalar receipt 填零后改名为任意宽度 Cell 模型。

`prepare_deferred_step`、匹配已有 Assigned owner、`admit_deferred_step`、acquisition、真实 Reader dispatch、原队列时间写入以及 Cell recover/decide/commit 分阶段完成。原 Cell clock 的 queue sample 在实际后端运行前取得；写入不确定时仍需 recovery，不能编造零费用。`recover_cell_step` 本身不重新调用 issuer、预约或运行模型；缺原 queue sample 时保持 pending 并返回 `UnmeasuredQueueCost`。

这已经提供真实产品所需的多项运行与恢复接口，但 Cell 的稀疏 checkpoint / execution receipt 不自动构成 optimizer 更新、训练观察消费或完整多模态训练闭环。

来源：[CELL_SEQUENCE_BRIDGE_V1.md（主线固定 SHA）](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-infer-worker-host/CELL_SEQUENCE_BRIDGE_V1.md)。

## 3. Agentd 默认接线：两个快照相同

以下五个文件在两个固定快照中字节相同：`codex-rs/hepta-agentd/src/config.rs`、`state.rs`、`runtime.rs`、`intelligence_ingress.rs`、`main.rs`。因此，候选新增 generation 文件没有自动改变 Agentd 的启动组合。

| 接线位置 | 已核实行为 | 整合含义 |
| --- | --- | --- |
| `AgentdConfig::load` / `from_process_environment` | `intelligence_product_runner` 与 `intelligence_invocation_provider` 都默认 `None`；环境加载不会补齐 provider | 不能仅凭存在 trait 或配置字段认定默认产品链已经打开 |
| 显式 config setters | runner、provider 可分别通过 `with_*` 附加，重复附加会被拒绝 | 宿主有明确的组合入口 |
| `runtime::run` / `AgentdState::new` | 仅在 config 为 `Some` 时填充相应 `OnceLock`；初始锁为空 | 缺失的 owner 必须由真实宿主提供 |
| `canonical_intelligence_enabled` | 同时要求 runner 和 provider | 单独启用 runner 不完成 canonical composition |
| `start_canonical_intelligence` | 先检查 serving/intuition 配置；部分接线会报 `agentd.intuition.service.canonical_composition_required`；完整接线才进入 current RunStart 校验、provider build、invocation validate、runner prepare 与后续 durable admission | 不能用未经验证的默认值跳过当前 owner 与世代关系 |
| Agentd CLI `main.rs` | 三个 `--intelligence-authority-*` 参数必须成组，构造并附加 product runner；没有相应 invocation provider 构造/附加路径 | 这些 CLI 参数本身不足以启用完整 canonical intelligence |

Invocation provider 是 **host-owned** 接口，应从权威 owner state 构造七项 owner 输入。Ingress 校验 run/objective/epoch/generation/candidate fence 及 intuition material 一致性；外部请求字节不应决定内部 model/trust/artifact/currentness/evidence/learning-ledger 前驱。这里的缺口是可部署宿主组合及其验收，而不是建议降低现有输入和 owner 条件。

固定主线来源：[config.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-agentd/src/config.rs)、[state.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-agentd/src/state.rs)、[runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-agentd/src/runtime.rs)、[intelligence_ingress.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-agentd/src/intelligence_ingress.rs)、[main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-agentd/src/main.rs)。

## 4. 候选独有的两种生成 / 完成语义

| 候选路径 | 实际提供的能力 | 必须保留的语义边界 |
| --- | --- | --- |
| `native_generation.rs` | 在 async native App Server 路径上执行有限组合决策，固定 task/profile/session，使用稳定的逐步 request ID；每一步调用原 driver，保留原 final-use、connection generation 与 durable execution 语义 | **Refine 和 Emit 都调用模型。** Emit 是一次新生成；投影状态不变不代表文本字节没变 |
| `native_generation_profile.rs` | 1–8 个 JSON 字段、最多 256 个状态、输出最多 16 KiB 的有界文本结构 profile；按字段存在 mask 映射状态；支持 expected-value / entropic 有限控制 | 验证 JSON/字段/字节约束，不验证语义质量；转移概率由宿主提供，本文件不证明它们校准，也不提供四种自然模态 encoder 或 decoder |
| `model_worker_local_candidate.rs` | 独立的 opt-in 本地停止接口：重新核验最后一次实际观察到的 candidate，并完成其已有字节 | 不再调用模型；必须由相同 validator 判为 Completed，绑定原 decision、model manifest、worker generation、source request、reservation、usage 和 output digest |
| `local_candidate_completion.rs` | 在同一 ordinary durable owner journal 中保存 Prepared / Committed 状态；replay 要求 source request 已完成且具体身份、原使用量和字节匹配；精确重复具有幂等性 | 这是内部候选完成，不等于外部发布、模型 adoption 或训练更新；保存的 source usage 是原模型用量，不是新增 completion I/O 的完整成本 |

这四个文件在上述主线快照中不存在。不能把两种 Emit 语义的费用和效果混为同一策略：原 native loop 的 Emit 还会生成新文本；local-candidate port 的停止动作保留最后已有文本。跨实验比较必须分别定义其 action、terminal reward、追加模型成本与完成 I/O 成本。

另外，候选 `native_cli.rs` 明确禁止 output generation 与 `--intelligence-*` 或 `--context-query` 同时使用，错误原因是 **需要分别为每一步绑定 intelligence/context**。这是一处具体的尚未完成产品整合边界。单独存在 native loop、local completion 和 canonical ingress，并不表示它们已组成同一可运行闭环。

候选固定来源：[native_generation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e6e4981f4884f45ff521e55207f83af7692f335/codex-rs/hepta-infer-worker-host/src/native_generation.rs)、[native_generation_profile.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e6e4981f4884f45ff521e55207f83af7692f335/codex-rs/hepta-infer-worker-host/src/native_generation_profile.rs)、[model_worker_local_candidate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e6e4981f4884f45ff521e55207f83af7692f335/codex-rs/hepta-infer-worker-host/src/model_worker_local_candidate.rs)、[local_candidate_completion.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e6e4981f4884f45ff521e55207f83af7692f335/codex-rs/hepta-infer-core/src/local_candidate_completion.rs)、[native_cli.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e6e4981f4884f45ff521e55207f83af7692f335/codex-rs/hepta-infer-worker-host/src/native_cli.rs)。

## 5. 为什么不能直接覆盖 main

### 5.1 共享 journal owner 的两个增量尚未合并

对 `codex-rs/hepta-infer-core/src/durable_control.rs` 的两个固定版本进行精确比较可见：主线具有 `neuron_feature_journal.rs` 模块、`NeuronFeatureJournalRecordV1` 导出、`neuron` owner 字段、相应 prefix replay、容量限制和 pending receipt 字节保留；候选把这些位置替换为 `local_candidate` 模块、字段和记录处理。

主线在打开 journal 后校验 `journal_bytes + capture.pending_response_bytes() + neuron.pending_receipt_bytes()` 的有界性。候选删除这段打开时的合计检查，并在 append 路径改用 native response 与 local completion 两项保留。候选并未同时支持主线的 Neuron 记录和保留额。**这是相对于指定主线的功能整合冲突，不能把任一分支的文件直接当作另一分支的完整升级。** 合并必须同时理解两个记录族，并在 open/replay/append 时保留所有在途完成义务所需的空间。

来源：[主线 durable_control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-infer-core/src/durable_control.rs)、[候选 durable_control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e6e4981f4884f45ff521e55207f83af7692f335/codex-rs/hepta-infer-core/src/durable_control.rs)。

### 5.2 主线公开入口与构建输入会丢失

同样的精确比较显示，候选 `hepta-infer-worker-host/src/lib.rs` 没有主线的 Sequence Reader artifact/runtime/provider 模块和相关 public exports，也没有主线导出的 Cell Sequence Bridge / Sequence Reader Host 类型。候选 `BUILD.bazel` 不含主线用于 source fingerprint 的六个 `compile_data` 输入：`cell_sequence_input_v1.rs`、`cell_sequence_reader_v1.rs`、`model_worker_sequence_v3.rs`、`sequence_reader_artifact_v1.rs`、`sequence_reader_provider_v1.rs`、`sequence_reader_runtime_v1.rs`。候选新增的 workspace launcher 设置需要与这些输入共同保留。

因此需要在主线基础上按依赖增量接入 generation 与 local completion，保留主线已存在的模块、导出及构建数据；不能只以候选生成实验通过为依据替换整个 crate。

来源：[主线 lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-infer-worker-host/src/lib.rs)、[候选 lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e6e4981f4884f45ff521e55207f83af7692f335/codex-rs/hepta-infer-worker-host/src/lib.rs)、[主线 BUILD.bazel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-infer-worker-host/BUILD.bazel)、[候选 BUILD.bazel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e6e4981f4884f45ff521e55207f83af7692f335/codex-rs/hepta-infer-worker-host/BUILD.bazel)。

## 6. 最小整合验收清单

以下是根据已读契约与差异提出的待完成验收条件，不是本轮已执行结果。先建立合并后的固定 SHA，再在该 SHA 上验证；分别通过两个旧分支的测试不能替代合并验收。

| 次序 | 必须补齐的工作 | 最小通过条件 |
| --- | --- | --- |
| 1 | 加法式合并共享 durable owner | 同一 owner 保留 Neuron、local candidate、native/capture 与 ordinary 记录；混合 journal 可重开/replay；容量与字节算术涵盖所有在途保留额；明确版本迁移与不兼容回退行为 |
| 2 | 保留主线 Reader / Cell 模型身份与入口 | 主线导出、source fingerprint compile_data 和 queue/fence/recovery 契约完整保留；主线及候选必要的目标测试在同一固定版本通过 |
| 3 | 完成明确的宿主 composition | 从权威 current owner state 实现并附加 invocation provider；runner/provider/intuition 等配置完整且匹配；部分配置仍明确失败；无需靠请求内容伪造 owner 输入 |
| 4 | 实现 generation 每一步的 intelligence/context 绑定 | 每次 Refine/Emit 关联其实际 request、generation、task/profile、当前 run/context/source；不确定执行保持原 request 身份并 reconcile；在满足这些条件后才移除现有 CLI 互斥限制 |
| 5 | 固定采用哪种完成动作 | fresh-generation Emit 与 local-candidate stop 分别有清楚的控制模型、输出字节来源和费用；local completion 真正保留原 candidate，recover 不重复推理；不将结构投影等同语义效用 |
| 6 | 连接输入和模型契约 | 清楚区分 admitted Q24 sequence、文本/JSON profile 与未来真实多模态 encoder/decoder；转换后的 manifest/profile/source 一致；自然模态功能需要相应真实输入输出实例验收 |
| 7 | 验证恢复与完整计量 | 除同进程 reopen 外验证真实进程重启与取消后的原 fence/WAL/Cell recovery；核对模型用量、issuer/queue、控制/FFI 和 completion I/O；未知费用保持未知，不写成零 |
| 8 | 产品默认启用前验证完整闭环 | 在同一固定组合版本上运行真实任务，留存实际输出、owner/receipt、预算及未完成状态；训练另须给出真实 observation consumption、参数更新和版本绑定证据；转移概率与效用校准另行验证 |

目前最短可执行的工程路径是先合并第 1–2 项并固定组合源码，随后实现第 3–5 项，使用已经支持的有界文本结构任务完成一次端到端验收。真实四模态 encoder/decoder、学习到的 NDU/转移模型及训练更新闭环仍应有独立证据。HIA 的数值核或策略桥结果可以成为其中一层的证据，不能替代上述产品 owner、模型身份、恢复和计量整合。

## 7. 阅读与结果边界

本报告只对上述两个固定 SHA 的列明内容负责。父任务之后发布的研究文件或远端分支移动不自动改变这里的产品事实。两份主线文档中的历史测试描述、候选实现提供的接口以及本轮内容审阅是三种不同证据：本轮确认了源码存在、默认接线和具体分支差异，没有新增运行时资格回执。只新增本报告，未修改产品源码、执行 Git 写操作或启动远程任务。
