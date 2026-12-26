# 固定 main / research 的生产接线与研究完成度审计

## 结论与固定范围

本轮确认了真实运行库、模型装载、Cell、终端训练和生成完成接口；但这些实现尚未构成一个已验收的“四模态输入 → 共享语义状态 → 一般递归 NDU → 动态输出组合 → 真实完成 → 训练更新”生产闭环。优先事项是把现有接口接到明确的真实模型和调用配置，保留目标、输入来源、资源、当前状态及完成授权的区别。此结论不否定已经完成的有限目录、PEN 双输出或 HIA 固定控制器资格，也不把它们扩大为全模态质量证据。

本包固定 main `113d455d8a9c2365f1a107788b589d474d428015`、research `39548fd48727ea860aedd97d08e2464ef4d89c58`，共同祖先 `a7c6c37848ffaddba8f4addd808c4a97945b3975`；研究相对 main ahead 3994 / behind 708。完整树含 main 20,211 个文件、336,167,901 B，研究 31,574 个文件、1,249,277,929 B。九份 TSV 保存全部文件与目录身份。codex-rs 完整差量为 170 路径：82 修改、8 main 独有、80 research 独有；不是 Git compare 返回的前 300 项。

语义范围另计：61 个对象完整首末字节核同，共 708,154 B；其中 47 个对象全文语义阅读（423,072 B，包含文档和原报告），1 个主文全文加完整差分，10 个仅完整分支差分，2 个仅列出的完整接口与调用点，1 个仅状态文件标题/开头。逐项见 SEMANTIC_COVERAGE.json。未列对象不算已读。vendor/generated 大部、重复研究回执、其他应用代码不作全文结论；与密码分析或破解密码学基础有关的目录只作不透明路径库存，不读取或分析正文。

本轮开始与结束时两个分支都曾前进，但最终增量只在 research/ 目录。已审生产代码、docs、qualification 的根身份未改变。HIA 名称搜索完整得到 383 个匹配分支，精确 FinalNativeV3 查询为空；没有足够依据指定“当前 HIA 分支”，因此本包不猜它的 HEAD 或合并关系。实际 HIA 证据按具体提交和产物区分。

## 1. 主线变化会否使研究代码失效

六个“双方相对共同祖先都改过”的代码文件已逐条核对：worker-host 的 BUILD.bazel、cell_sequence_bridge_tests.rs、cell_sequence_reader_v1.rs、lib.rs、sequence_reader_provider_v1.rs，及 neuron/lib.rs。当前研究版本均为当前 main 完整文本加附着/导出行，没有发现由这六个文件造成的签名删除或正常路径接口破坏。具体增量保存在 CODE_DELTA.json，不能把“双边改过”直接叫作冲突。

这里有一个真实的身份变化：[CellSequenceReadoutV1::new](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs) 将 reader 源文件和 input 源文件字节纳入 digest。研究添加四行模块附着后，源身份及随后 profile/readout 身份会改变。API 仍兼容不代表旧 main receipt、模型绑定或来源清单仍有效。合流后应从实际目标源重新生成和核验身份，不能把旧资格直接移植。

main 还有 30 个已相对共同祖先前进、研究仍在旧基线的路径，涉及 joint world/action/entropic、dataset bound、taskflow、lease ledger、prompt delivery、cell split、parameter mutation 及终端捕获测试。必须按路径合流；以整个研究树覆盖 main 会丢掉这些实现。本文完整阅读了 main 的 joint_world_model/action_table，其他相关路径的正文范围仍按覆盖表，不声称全体已验。

### 一个可直接复现的主线布局缺口

两分支的 [v6/encoder.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/qualification/memory-cell-v6/v6/encoder.py) 相同，构造器在选择语言前先读 qualification/memory-cell-v2/MODEL_SOURCE.json。完整 main 库存没有该文件，research 已恢复原 [MODEL_SOURCE.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/qualification/memory-cell-v2/MODEL_SOURCE.json)。因此仅凭当前 main checkout 进入此构造器会先遇到缺文件；这不是模型准确率问题。最小集成动作是恢复研究中已核同的原件和其路径，不重复生成模型清单，不用假 embedding 绕过。其后仍须真实权重/runtime 准入和维度匹配。

## 2. encoder → 状态 → 控制 → 完成的逐边证据

| 边 | 已有真实实现 | 尚未闭合的生产输入或证据 |
|---|---|---|
| 原始文本 → embedding | v6 的真实 tokenizer / ORT / MiniLM；128 token 截断、CPU session、mask pooling、归一化、384 维 | main 缺来源文件；当前真实 modeldir / runtime 和训练 head 不能由源码默认猜出 |
| 外部特征 → SharedFeatureBatch | SharedEncoderDriver 与原 SharedEncoderOwner，验证输入/Cell generation/digest、共享结果 | trait 需要真实 backend；该 owner 本身不产生语义特征 |
| 多模态特征 → Q24 stem | 有界、提供权重的真实 affine projector、mask 和坐标 | 不包含文本 tokenizer、图像/音频/视频预训练 frontend 或完整 decoder |
| Cell → Native NDU 准入 | 原 readback lease/currentness；NativeProjectionCellPortV1、原数值 projection、完整 query | 部署 caller 必须提供真实当前 Cell/model/profile/action/input/resources；现 CLI 不构造该 port |
| 完整有限 g/c → 原 DP | 显式 continuation opt-in，沿原完整模型、图、概率、预算、receipt | 当前单步 head 或 JSON 字段 mask 不提供完整未来条件 law |
| 原生生成 → FinalUse → completion | 原 claim/dispatch、真实 output、fresh FinalUse、原 enter/abort；成功输出后更新状态 | 库接口存在不等于 CLI 配置已启用；真实语义效用和完整物理费用仍需模型/任务证据 |

[shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/hepta-neuron/src/shared_encoder.rs) 的宽度和 Q24 容器边界只证明可表示性；[multimodal_stem.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/hepta-neuron/src/multimodal_stem.rs) 的真实矩阵运算也不能自动认证 384 维 MiniLM 与任何现有低维 head 兼容。当前 CellSequenceReadout 是 5..256 宽度的限定 readout，其语义不是已训练的 384 维 head。需要显式模型形状、权重来源、转换数值合同和训练/验证记录；不能拆行、hash/random features 或任意降维代替训练投影。

研究 [native_generation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/codex-rs/hepta-infer-worker-host/src/native_generation.rs) 已有 with_provider 与 continuation 入口，[native_generation_numeric_provider.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/codex-rs/hepta-infer-worker-host/src/native_generation_numeric_provider.rs) 保留当前 Cell 和两阶段 NDU 检查。但 [研究 worker CLI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs) 的 output-generation 分支仍调用默认 run_generation / run_generation_exact_candidate，没有实例化数值 port 或显式续值入口。最小后继应复用这些类型：新增 opt-in 配置解析及既有 port 的真实实现；必要模型/输入缺失就拒绝，默认分支原行为不改；不要再造一个 Owner。

[continuation 入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/codex-rs/hepta-infer-worker-host/src/native_generation_continuation.rs) 接收同 scope 的完整 g/c 并保持原概率图/代价/时域；[native_generation_profile.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/codex-rs/hepta-infer-worker-host/src/native_generation_profile.rs) 目前是受限文本/JSON 输出结构与投影。字段出现 mask 不是已证明的充分状态，也没有自动预测语义质量。建议验证顺序是：真实语义 packet → 同当前 Cell 的 Admission → 原 dispatch → fresh FinalUse → 原完成收据；另设错误 model/profile、过期 Cell、缺完整 g/c 拒例，不以通过 fixture head 当语义质量成功。

## 3. 已有真实训练链，及它与一般递归 NDU 的差别

本轮新增完整阅读确认：[shared_terminal_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs) 是原 runtime 中真实的有界 actor，不只是类型名。它用同一个 intuition LedgerWriter、原 Replay/owner，实际调度 Decision/Outcome/Freeze/Train/TrainBound/Publish/Load/Predict 与 PEN load/predict。[bound training](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs) 和 [publication](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/hepta-agentd/src/shared_terminal_publication.rs) 已把数据绑定、参数/模型身份、原 artifact owner、签名信任、加载贯通。[HCSN PEN model owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/hepta-agentd/src/hcsn_pen_model.rs) 则实际加载 HCSNPD01 与 16-byte 输入、logits/spike_count，并保留原使用身份；不是 USPS，也不能与 HCSNQ001 互载。

但实际 [owner_terminal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/hepta-bellman-operator/src/owner_terminal.rs) 明确是 constant-sensor terminal baseline：从真实已终结 decision/outcome、相同 run/objective/action/units 严格构造样本，要求 action coverage；[learned.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/hepta-bellman-operator/src/learned.rs) 做有界 Q32 tabular 均值及证据。这里没有 transition/bootstrap、随机时长、一般 recursive driver 的训练目标，也不能把选中动作的观察结果自动当其他动作的反事实标签。可复用的正是这个数据来源和发布/加载链；缺的是新的、明确的状态/动作/联合后果/时长目标合同及验证，不是再写一个训练 Owner。

三种“递归”须分开：

| 接口 | 实际目标/输入 | 不能自动推出 |
|---|---|---|
| [recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/hepta-ndu/src/recursive.rs) | 外供事件序列、终值和 Q32 discount 的反向 clip fold | 动作优化、η=5 entropic CE、完整动态控制 |
| 有限 completion / continuation | 完整固定有限图和外供 g/c，ExpectedValue 或指定 risk-aversion 的 Entropic | 真实未来模型、一般连续递归 NDU 或完整物理最优 |
| 研究固定树 / PEN / 一般有限递归证明 | 各自固定目录、指标、预算和实际样本范围 | 生产全模态训练闭环、独立泛化、停止过滤信息时序已齐全 |

main [joint_world_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/hepta-bellman-operator/src/joint_world_model.rs) 已有经验 joint(outcome,next_state) → Q32 law，[joint_action_table.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/hepta-bellman-operator/src/joint_action_table.rs) 要求完整行动和下一状态值。它们值得复用，但当前数据形状未包含真实停止区间的信息流、时延/创新和 reset 全部语义；结构 work 计数也不等于完整 MAC/价格。研究中的接口候选需要按真实模型 profile 逐项接入，不能因目录里已有文稿就称生产已合流。

Agentd 的 [neuron_runtime_task.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/codex-rs/hepta-agentd/src/neuron_runtime_task.rs) 与 config/run 接口已实际安装到 research 源码，沿原 AgentdNeuronOwner、RuntimeTasks、有限队列和身份检查；默认环境配置仍 None，必须显式 bootstrap，不能填虚假模型/journal。此处应完成现有独立编译/行为资格及真实配置，避免重复再实现安装层。本轮仅读指定 config/runtime 函数段，没有宣称整模块已复审或这八例已通过。

## 4. 四模态现有代码与未覆盖边界

| 模态 | 本轮确认的真实源码能力 | 参数/权重和执行范围 |
|---|---|---|
| 文本 | UserInput Text、AppServer 原请求、真实 MiniLM qualification encoder | MiniLM 固定来源；Native backend 是原 AppServer 模型。384→任务 head 和生产 provider 配置仍待实际接合 |
| 图像 | UserInput Image/LocalImage；本地 resize/data-URL preparation；ImagesClient generate/edit | preparation 不等于语义 encoder；生成 backend 是实际外部 provider 调用，未证明接入 Hepta NDU 动态选择 |
| 音频 | UserInput Audio/LocalAudio；realtime 的 sample_rate、channels、chunk/output 协议 | 此轮只完整读协议和输入类型，没有重新审 runtime audio 执行链或资格，因此不报真实音频 end-to-end 通过 |
| 视频 | 所读 UserInput enum 没有 Video 变体 | 这是该接口的明确缺口；未以局部 grep 推断全仓没有视频实现，完整视频 pipeline 仍未审/未绑定 |

来源：[UserInput](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/protocol/src/user_input.rs), [image_preparation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/core/src/image_preparation.rs), [ImagesClient backend](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/ext/image-generation/src/backend.rs), [realtime protocol](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/codex-rs/app-server-protocol/src/protocol/v2/realtime.rs)。shared stem 是已实现的有界算子；这些 raw transport/外部 provider 与它之间的语义权重、训练合同及效用监督不能省略。PEN 是 16 坐标/8 点分类任务，USPS 固定图像实验是另一模型任务，二者均不能抵四模态完成。

## 5. 实际证据的可用范围与最新负结果

本轮完整读了已发表 Root 报告，未重新执行或重收全部模型原件：

- [PEN portfolio actual report](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/research/ndu_completion_20261219/hepta_neuron_pen_stopped_option_20261222/portfolio_isolated_v1/actual/ROOT_REVIEW.json)：原 3 tests、40 Rust rows 与独立 oracle 的 280 字段组/320 标量吻合，双输出与 paid heads/15 维 work 已有实际。效用仍为合成 count table；不是任务准确率、真实物理价或随机全模态最优。
- [固定 at HIA actual](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/research/ndu_completion_20261219/at_q52_hia_control_20261222/generator_binding_v2/actual_v2/ROOT_ACTUAL_REVIEW.json)：1107 调用、1098 binding、618 FFI、1080 正叶和两已用训练上下文 1059/205 的有限结论。不抵新 portfolio 80 FFI 或全 USPS 留出。
- [一般有限 Rust26 source review](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/research/ndu_completion_20261219/general_recursive_ndu_finite_control_20261222/native_successor_execution_v1/ROOT_REVIEW.json) 明确 authority_approved=false、run_performed=false；其中引用的旧 unit29 通过不能当成这 26 项实际通过。
- [PEN build v4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/research/ndu_completion_20261219/pen_pair_task_critic_20261222/build_actual_v4/ROOT_REVIEW.json) 接受两独立保全 executable、8 wire tests 和 4 Owner 完成；[PEN data actual](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/research/ndu_completion_20261219/pen_pair_task_critic_20261222/data_actual_v1/ROOT_REVIEW.json) 为固定 fit/cal/test 选择并显式 fresh_independent_test=false。编译/data 通过不替代 QUALITY。
- [NumPy probe acceptance](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/research/ndu_completion_20261219/pen_pair_task_critic_20261222/numpy_probe_actual_v1/ROOT_ACCEPTANCE.json) 接受当前实际 numerical epoch，OpenBLAS 查询真实返回 1；不继承旧 venv 数值资格。
- [HIA operation08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/research/ndu_completion_20261219/pen_portfolio_hia_bridge_20261222/toolchain_actual_v2/operation_08/ROOT_CHECK.json) 仅 Core 接受及限定相等证明；[operation09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39548fd48727ea860aedd97d08e2464ef4d89c58/research/ndu_completion_20261219/pen_portfolio_hia_bridge_20261222/toolchain_actual_v2/operation_09/ROOT_CHECK.json) 已输出 native ELF，但 native_execution_observed=false、adopted=false。不能把 emitted ELF 当 Rust80 执行成功。

冻结 HEAD 之后的补充已全文读取并原字节保留为 POST_SNAPSHOT_SCIENCE_SCOPE.json，来源 [ecc891fb / ROOT_PREFIX_SCOPE.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ecc891fb6f40b240c5f437f3d458370053d4f251/research/ndu_completion_20261219/pen_pair_task_critic_20261222/numpy_science_actual_v1/ROOT_PREFIX_SCOPE.json)。原 science H exit1，全部固定 5888 sessions / 35328 points / 5888 paid heads / 1 ridge / 2 certified exp 已返回，QUALITY=false；原 teacher/test receipt 与内存 RESULT 的唯一已报告差异是 disk_measurement.samples 长度 1→2。Root 原报告将原因定位到 Meter.report 暴露 live list，后续末次 sample 改写已序列化收据的内存对象。本包没有重验 24 个模型 shards；不升级为 whole experiment accepted，也不抹掉科学负结果。后继仅应修不可变收据快照并做保存原件只读 reconciliation，不能为收尾重跑模型或放宽质量门。

## 6. 最小可实施次序

1. **先修收据快照边界。** 在原 Meter.report 返回时隔离可变 samples；加入“返回报告后再 sample，旧报告原字不变”的定点资格。原 H/QUALITY=false 永久保留，现存 shards 只读收齐和校验。这是当前直接阻断验收的源代码缺陷。
2. **保留 main 独有实现，合流已有研究接线。** 对 170 路径逐文件选取；六双边文件无需重写。恢复原 MiniLM 来源文件并重新核 source-inclusive Cell identity。不要整体覆盖 main，也不修改已验失败历史。
3. **实配真实文本链。** 使用现有 MiniLM、SharedEncoder/Cell port、Native with_provider/continuation；明确合法 384 维训练 head 或保留未就绪。固定 tokenizer/权重/数值转换及 action/profile/scope，真实 packet + 当前 Cell + 原 completion 验证；缺输入拒绝。
4. **沿现有终端训练 owner 扩数据目标。** 明确终端 tabular baseline 与 continuation critic 的目标差异；新的联合后果、时长、预算、训练/校准/独立测试身份必须随 artifact 发布/加载。单步 logits、字段 mask、样本重加权半径都不能替代未来 law 或泛化证据。
5. **分别验收有限 NDU / PEN / HIA 新接口。** 原动态库加载和生成实际独立于新 portfolio selector；等待相应真实资格与 current artifact bindings。功能计数、utility、物理价格和授权完成分列，禁止把固定合成表的最优外推到未接的目标。

[DEVELOPMENT.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/docs/DEVELOPMENT.md) 的快/慢环、全 scope、完整菜单、实测费用和 held-out 要求是应满足的开发合同；[ALGORITHM_STATUS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/docs/learning/ALGORITHM_STATUS.md) 自身明确 documentation closure 不提升 capability。当前研究状态文件开头仍是旧 V49 指针，本包另附短 CURRENT_RESEARCH_STATUS_DELTA.md 供合并，保留历史、不改旧结论。

## 交付与不确定范围

完整目录、差量、逐对象覆盖、首末身份和本报告均为 Git 不可变对象；没有 H、host 操作、Cargo、模型、候选执行或 ref 写入。路径不存在结论来自固定完整 tree；运行结论仅来自列出的已发表实际报告。HIA 权威分支、未读模块、当前云认证、完整四模态训练效果以及一般递归全局最优均没有被本包认证。
