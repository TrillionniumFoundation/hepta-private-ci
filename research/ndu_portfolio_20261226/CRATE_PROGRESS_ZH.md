# Hepta 顶层 crate 进度与 NDU 全模态方案接口审计

## 结论与基线

**这个基线已经具备相当完整的控制、事实存储、资格评估和产品宿主接口；它还不是一套已经闭环训练和运行的 NDU 全模态基础模型。** 关键区分是：现有 neuron 的数值 feature/时序状态机制、NDU 的估值/递归效用核、Bellman 的有限表格/联合分布基准，与一个真实接收文字、声音、图片、视频并联合生成最终内容的学习系统，仍隔着 encoder/decoder、完整动态生成状态、联合动作与最终输出收益、训练器及实际设备执行等接口。

本报告固定读取 `26eb2d635916be55600fdd1c47cc4d07d24e2805`，不把同一工作区正在进行的 Rust 接线、joint Emit 扩展或 HIA 实验回填为该基线已经拥有的能力。覆盖对象是全部 `codex-rs/hepta-*` 顶层 crate 的 Cargo、公开 lib/main 入口、相关 MODULES / IMPLEMENTATION_MAP，以及关键产品消费方。分组仅为本次审计方便：学习生成 13、运行治理 10、存储协议 17、产品集成 9。

**49 是覆盖清单的完整性检查，不是功能通过率、成熟度分数或全仓逐行验证比例。** 本审计未新增运行这些 crate 的测试，也不把已有测试名称、注释或地图中的状态当成本次执行结果。逐 crate 的 Cargo 依赖、feature、公开入口、源码 blob、文档声明和人工语义判断保存在 [CRATE_PROGRESS.json.gz](CRATE_PROGRESS.json.gz)，可按固定基线复核。源码链接均固定到上述 commit。

## 判断依据与装配层次

每项分别记录公开能力、实际消费方/装配状态、对 NDU 方案的作用、尚缺接口。这里的“产品源装配”指可定位的非测试调用链；“命名 host 组件”指已经存在可调用的 owner/adapter，但没有把它等同于默认启动或目标设备上的运行；“研究/控制/shadow”指候选、估值、资格或建议路径；“共享协议/存储”指稳定数据和事实所有权；“独立验收工具”不被当作在线训练器。

MODULES 的 `production_implementation=false` 和 IMPLEMENTATION_MAP 的 `productCallerState=not_composed` 不能单独作成熟度裁决。基础类型本来就不应独立启动；另一些映射的状态比现有调用链保守。报告保留文档原值，并额外核对源代码：

- Agentd `runtime.rs` 实际启动 embedded App Server、可选 automation service、配置后的 operation reconciler 等；`app_runtime.rs` 调用 `codex_app_server::run_main_with_transport_options`。这证明存在产品宿主接线，不证明本次环境的 provider/authority 已激活。
- Matrix 的地图仍写 `not_composed`，但 `matrixd/main.rs → runner.rs` 已调用 store、runtime、SDK login/restore 与 outbox sender。supervisor 有 main→daemon，CLI 有 native gateway 调用。
- `AgentdNeuronOwner` 的公开注释明确说构造不等于 daemon startup 激活。Agentd canonical intelligence 的 invocation provider 默认 `None`。NDU/learning/policy 的候选与产品闭环必须分别判断。


相关证据：[MODULES](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/MODULES.json)；[Agentd runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/runtime.rs)；[App Server 装配](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/app_runtime.rs)；[configured provider 默认值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/config.rs)；[neuron owner 边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/neuron_runtime.rs)；[Matrix runner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrixd/src/runner.rs)；[CLI gateway 调用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/cli/src/main_impl.rs)。


## 学习生成（13 个）


### hepta-bellman-operator

**公开能力。** `build_targets`、`fit_tabular_operator*`、`fit_joint_transition_model*`、`evaluate_joint_entropic*`、`freeze_terminal_cell_from_owner_v1`；包含冻结数据、有限表格 world model、联合转移分布和有界控制估值。

**装配与边界。** 研究/控制核；有命名只读消费者。Agentd 的 `PinnedCognitiveRanker` 消费固定 operator，不能据此声称默认训练循环已运行。

**对本方案的作用。** 可作为有限状态、有限动作下的 Bellman / 条件联合分布基准，以及 NDU 数值解的独立参考。

**尚缺接口/证据。** 原始多模态状态到可训练表示、连续高维转移模型、带约束的可微策略训练及与最终输出收益的闭环。表格拟合与独立评估通过不等于通用全局最优。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-bellman-operator/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-bellman-operator/src/lib.rs)；[learning.operator 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/learning.operator/IMPLEMENTATION_MAP.json)；[cognitive_ranker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/cognitive_ranker.rs)；[joint_entropic.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-bellman-operator/src/joint_entropic.rs)。


### hepta-compact-engine

**公开能力。** `compact`、`build_qualified_candidate`、`prove_compaction`、`durable_v2`；构建带保留条件与损失报告的 cognitive checkpoint。

**装配与边界。** 有命名 host 组件；`AgentdCompactionCheckpointHostV1` 所在适配文件接入 durable coordinator。模块地图仍写 `not_composed`，不能仅据该字段抹去 host 源代码，也没有本次默认启动/部署验证。

**对本方案的作用。** 为长轨迹上下文压缩、重放与有限记忆状态提供可审计接口。

**尚缺接口/证据。** 压缩前后的任务效用损失界、对跨模态依赖的保留策略，以及该 host 与实际训练/推理循环的端到端测量。它不是原始媒体 encoder。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-compact-engine/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-compact-engine/src/lib.rs)；[compact.engine 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/compact.engine/IMPLEMENTATION_MAP.json)；[compaction_checkpoint_host.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs)。


### hepta-compiled-use

**公开能力。** `propose_compiled_use_v1`、`ActionVerifierV1`、`SharedMemoryQueueV1`、`SandboxActionPortV1`；固定 ABI、五类有界 UI 动作的 proposal/queue scaffold。

**装配与边界。** 候选组件；未发现其他 Cargo 包对本包的直接依赖。公开注释明确不执行机器码、OS 或 browser 调用。MODULES 无该 crate 的直接 root/evidence 映射。

**对本方案的作用。** 未来可承接已获准的动作输出 ABI，帮助把控制决策与执行端分开。

**尚缺接口/证据。** 真实 SandboxActionPort 实现、终态观察、NDU 动作/成本绑定及产品消费者。此处的 compiled 不能作为 HIA 已嵌入证据。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-compiled-use/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-compiled-use/src/lib.rs)。


### hepta-context-compiler

**公开能力。** `compile*`、`compile_to_wire_v2`、`prepare_provider_bound_delivery_v2`、tokenizer/serializer/admission/delivery verifier ports；隔离可信 instruction 与不可信 evidence。

**装配与边界。** 命名 owner 适配；Agentd `intelligence_product.rs` 调用 legacy 编译路径，地图明确 verified V2 入口尚未产品装配。

**对本方案的作用。** 将目标、记忆和预算整理为可归因的模型条件输入。

**尚缺接口/证据。** 真正的多模态 encoder、媒体时间轴/分辨率预算、V2 exact-tokenizer/serialization/provider-delivery 的实际装配和训练梯度接口。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-context-compiler/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-context-compiler/src/lib.rs)；[context.compiler 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/context.compiler/IMPLEMENTATION_MAP.json)；[intelligence_product.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/intelligence_product.rs)。


### hepta-infer-core

**公开能力。** `InferenceLedger`、`cell_batch`、`durable_control`、`ModelRuntimeTupleV1`、shared stem / sequence feature receipts；冻结 request、reservation 和模型/特征身份。

**装配与边界。** 控制组件；被 neuron 与 infer-worker-host 引用；该 crate 本身不 dispatch provider 或执行模型。

**对本方案的作用。** 为多 output process 固定模型版本、共享 feature、批处理请求和资源归属。

**尚缺接口/证据。** 实际张量执行 backend、端到端梯度、跨设备调度，以及预算/终态成本与 NDU 时间步的一致语义。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-core/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-core/src/lib.rs)；[inference.control 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/inference.control/IMPLEMENTATION_MAP.json)；[native_control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-core/src/native_control.rs)。


### hepta-intelligence-eval

**公开能力。** `estimate_ope`、`estimate_cluster_intervals`、cross-fold/final-holdout plans、`ProductEvaluationRunnerV1`、NDU convergence/well-posedness evidence admission。

**装配与边界。** 独立资格评估；product qualification receipt 被 `run_evaluated_shadow_v1` 消费，非默认在线策略 promotion。

**对本方案的作用。** 评估固定策略的收益、统计不确定性、分布外失效与候选是否可进入下一阶段。

**尚缺接口/证据。** 真正多模态独立 holdout、生成质量/成本/耦合指标、行为概率与反事实可识别性、目标设备上的校准。接口名含 convergence 不代表已证明任意 NDU 收敛。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-intelligence-eval/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-intelligence-eval/src/lib.rs)；[learning.eval 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/learning.eval/IMPLEMENTATION_MAP.json)；[evaluated_shadow.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-intelligence/src/evaluated_shadow.rs)；[product_runner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-intelligence-eval/src/product_runner.rs)。


### hepta-intelligence

**公开能力。** `prepare_intelligence_run`、`build_legal_candidates`、`assemble_context`、`run_shadow_pipeline*`、`run_qualified_evaluated_shadow_v2`、`append_outcome_credit_v2`；组合 owner ports、弃权与建议。

**装配与边界。** 组合控制器；Agentd 有 configured canonical ingress 和 product runner，但 invocation provider 默认为 `None`；crate 自身不能调用模型/工具或激活学习产物。

**对本方案的作用。** 适合做一次 NDU 决策的编排层：取同一快照、构造可行集、取估值、关联后续独立 outcome。

**尚缺接口/证据。** 默认可用的动态多模态 process driver、跨时序可学习策略、与终态输出的因果闭环及重复求解/反馈调度。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-intelligence/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-intelligence/src/lib.rs)；[intelligence.control 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/intelligence.control/IMPLEMENTATION_MAP.json)；[intelligence_product_runner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/intelligence_product_runner.rs)；[config.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/config.rs)；[state.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/state.rs)。


### hepta-intuition

**公开能力。** `decide`、`decide_calibrated_v2/v3/v4`、完整候选集/分配概率、OOD 与风险阈值、slow-path/abstention。

**装配与边界。** 建议策略组件；Agentd 可配置 policy host，公共输出仍为 advisory；legacy-intuition-api 为默认 Cargo feature。

**对本方案的作用。** 适合作为冻结 NDU policy 的廉价近似决策或可信度不足时触发慢求解。

**尚缺接口/证据。** 从 NDU teacher 蒸馏的模型、分布覆盖与校准证据、连续组合权重和动态预算控制；不自动拥有 provider dispatch。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-intuition/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-intuition/src/lib.rs)；[intuition.policy 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/intuition.policy/IMPLEMENTATION_MAP.json)；[runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/runtime.rs)。


### hepta-ndu

**公开能力。** `evaluate_candidates_with_policy`、`evaluate_recursive_utility`、`solve_backward_regression`、covariance/Z conversion、feedback generation、SNGR shadow；另有单注册 utility 轴的 `information_pre_spend_v1` / `information_backup_v1` 和 group continuation。

**装配与边界。** NDU 核与 shadow；Agentd `evaluate_utility` 有实际源级调用；durable owner/writer 仍未据本次审计证实激活。基线 Cargo 不依赖 bellman-operator。information cost 是声明费用/预付的 pure gate：Q32 输入以精确 Q64 乘积计价，Unknown 单位/价格不会置零；`information_backup_v1` 用原权重线性求和，不是 entropic backup。group 组合外部提供的 current/continuation/cost/risk，并返回 advisory budget quote，不实际 reserve 资源。

**对本方案的作用。** 可行性、全局 utility 聚合、条件统计与递归效用是本方案最直接的复用核心。

**尚缺接口/证据。** 基线尚无 Bellman 联合分布到最终 Emit 的统一产品合约、连续多过程权重/停止控制器、训练目标梯度及原始多模态生成闭环；信息成本的价格/覆盖/来源、group 外部估值和实际资源预留仍由真实 owner 提供，已存在的 pure gate/标量排序不能代替这些接口。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-ndu/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-ndu/src/lib.rs)；[utility.ndu 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/utility.ndu/IMPLEMENTATION_MAP.json)；[intelligence_product.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/intelligence_product.rs)；[feedback_generation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-ndu/src/feedback_generation.rs)；[generation_rollout.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-ndu/src/generation_rollout.rs)；[information_action.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-ndu/src/information_action.rs)；[group.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-ndu/src/group.rs)。


### hepta-neuron

**公开能力。** `NeuronRuntime`、cell enter/prepare/infer/decide/commit、`MultimodalStemProjectionV1`、`SharedEncoderDriver`、temporal credit、task heads、HCSN/QVI 与 state split。

**装配与边界。** 有界 neuron 机制和命名 owner；`AgentdNeuronOwner` 明确说明构造不等于 daemon startup 激活。

**对本方案的作用。** 承载共享表示、cell 状态、局部输出 head、时间信用分配与可治理的结构变化；是 NDU 状态演化的自然载体。

**尚缺接口/证据。** 当前 multimodal stem 接收有界 Q24 feature vectors，做仿射投影与缺模态 mask；仍需文字/声音/图片/视频原始编码器、同步融合、真正的多模态 decoder/生成过程以及联合训练。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-neuron/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-neuron/src/lib.rs)；[neuron.runtime 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/neuron.runtime/IMPLEMENTATION_MAP.json)；[multimodal_stem.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-neuron/src/multimodal_stem.rs)；[neuron_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/neuron_runtime.rs)。


### hepta-objective

**公开能力。** `admit_and_compile_objective_v1`、`compile_admitted_objective_v1`、`check_feasibility_v1`、结构化 intent/constraint/resource/risk profile。

**装配与边界。** 无执行权的目标编译器；有 authenticated/configured Agentd objective host。legacy compile 默认 feature 不开启。

**对本方案的作用。** 把跨模态任务、资源与硬约束固定为 NDU admissible control set 和效用语义。

**尚缺接口/证据。** 可标定的跨模态目标量纲、路径依赖约束、训练用收益标签与可信 outcome 观察；自由文本不会自动成为可执行 authority。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-objective/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-objective/src/lib.rs)；[objective.compiler 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/objective.compiler/IMPLEMENTATION_MAP.json)；[objective_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/objective_runtime.rs)。


### hepta-plasticity

**公开能力。** `generate_parameter_candidates_v3`、`propose_v2`、`propose_topology_v2`、`plan_cell_split_v1`、durable proposal registries、structural canary。

**装配与边界。** proposal-only 学习治理；Agentd 有可选 process bootstrap 与命名 producer，自动自迭代触发尚未装配证明。真正 topology 执行另在 runtime owner。

**对本方案的作用。** 给参数更新/结构分裂提供版本、候选覆盖、独立评估与回退边界。

**尚缺接口/证据。** 从实际全模态损失产生更新的训练器、可持续 producer trigger、训练/验证隔离及参数落地后的后续收益实测。治理 proposal 不等于 SGD/反传训练器。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-plasticity/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-plasticity/src/lib.rs)；[learning.plasticity 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/learning.plasticity/IMPLEMENTATION_MAP.json)；[plasticity_learning_producer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/plasticity_learning_producer.rs)；[runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/runtime.rs)；[topology_execution.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-runtime/src/topology_execution.rs)。


### hepta-prompt-optimizer

**公开能力。** `optimize`、`optimize_with_factor_graph`、`select_resource_portfolio_shadow_v1`、action covariance/risk 与 resource vector。

**装配与边界。** 只读 shadow portfolio proposal；被 intelligence/Agentd 代码引用，地图未声明独立产品装配。

**对本方案的作用。** 可提供有限动作、资源与相关性管理的基线，帮助比较 NDU 控制器相对 prompt 干预组合的增益。

**尚缺接口/证据。** 多输出生成状态/可观测反馈、完整联合分布、学习到的动态 portfolio policy；prompt action portfolio 不能直接等同于输出过程 portfolio。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-prompt-optimizer/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-prompt-optimizer/src/lib.rs)；[prompt.optimizer 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/prompt.optimizer/IMPLEMENTATION_MAP.json)；[resource_portfolio.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-prompt-optimizer/src/resource_portfolio.rs)。


## 运行治理（10 个）


### hepta-authbus

**公开能力。** 现有 signed admission、issuer lifecycle、replay window、持久 policy/quota/time-floor 与 settlement 接口。

**装配与边界。** 安全/准入组件；被 Agentd、Evidence、Bao 消费；map 的 not_composed 不提供部署结论，验证 receipt 保持 deny-all。

**对本方案的作用。** 约束谁能申请资源、写事实、使用模型或输出；对 NDU 求解器构造安全可行域。

**尚缺接口/证据。** 目标训练/推理 host 的实际 owner 配置与最终使用绑定。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-authbus/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-authbus/src/lib.rs)；[auth.authbus 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/auth.authbus/IMPLEMENTATION_MAP.json)；[authbus_dispatch.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/authbus_dispatch.rs)。


### hepta-authbus-p1-3-qualification

**公开能力。** `NegativeCase`、`bind_positive_receipt`、`qualify`；封闭世界负例资格报告。

**装配与边界。** 独立资格工具；无其他顶层 Cargo 包直接依赖。

**对本方案的作用。** 可用来回归已有 admission 边界，不承担 utility、encoder 或学习。

**尚缺接口/证据。** 不能据有限负例报告宣称所有环境安全或产品已启用；NDU 接线需要自己的合法调用与拒绝用例。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-authbus-p1-3-qualification/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-authbus-p1-3-qualification/src/lib.rs)；[auth.authbus 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/auth.authbus/IMPLEMENTATION_MAP.json)。


### hepta-automation

**公开能力。** `AutomationStore`、`AutomationScheduler`、durable occurrence/TaskFlow、calendar V2、circuits、`HcsnTaskFlowDriver`。

**装配与边界。** 产品源装配：Agentd startup 调用 `spawn_automation_service`；队列与 durable schedule owner 已有源码。外部 effect 要经过独立执行边界。

**对本方案的作用。** 管理实验/训练作业、恢复、租约、取消和完成状态；可承载持续研究工作，但不替代研究方法。

**尚缺接口/证据。** 实际训练 job adapter、数据/模型版本、GPU 作业成本与 terminal quality 回传；任务被排队不能当作训练/效用已完成。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-automation/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-automation/src/lib.rs)；[kernel.operations 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/kernel.operations/IMPLEMENTATION_MAP.json)；[automation.taskflow 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/automation.taskflow/IMPLEMENTATION_MAP.json)；[runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/runtime.rs)；[automation_service.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/automation_service.rs)。


### hepta-control-plane

**公开能力。** `collect_snapshot`/`prepare_plan`/`evaluate_prepared_plan_with_ndu`/`finalize_plan`、CNS organ graph/host、runtime topology、timing、weight evidence/cost contracts。

**装配与边界。** 控制器与运行组件混合；全局 planner 保持 advisory/deny-all，runtime 等产品包依赖其 graph/控制类型，不表示 NDU planner 自动执行。

**对本方案的作用。** 汇总 owner 的预算/状态，承载候选资源组合与可行性，组织 cell/organ 拓扑。

**尚缺接口/证据。** 动态 output process 的观测/动作/转移 law、HJB/BSDE 或离散 DP 求解器到真实执行的绑定；离散计划得分不是一般全局最优证明。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-control-plane/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-control-plane/src/lib.rs)；[control.runtime 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/control.runtime/IMPLEMENTATION_MAP.json)；[planner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-control-plane/src/planner.rs)；[topology_execution.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-runtime/src/topology_execution.rs)。


### hepta-evidence

**公开能力。** `HeptaEvidenceStore`、`QualificationEvidenceStore`、receipt/query/chain、provider attempt/intent/uncertainty、AuthBus outbox 与恢复 frontier。

**装配与边界。** 产品源装配但配置门控；Agentd `EvidenceHost`，App Server/ext 也有直接依赖。

**对本方案的作用。** 记录独立 outcome、真实模型尝试、成本与终态，为可复核训练数据/评估提供事实来源。

**尚缺接口/证据。** 多模态 perceptual/semantic quality 的独立观测器、延迟/删失 outcome 规则；receipt 存在本身不证明输出质量或最优性。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-evidence/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-evidence/src/lib.rs)；[kernel.evidence 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/kernel.evidence/IMPLEMENTATION_MAP.json)；[evidence_host.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/evidence_host.rs)。


### hepta-fleet

**公开能力。** `FleetRegistry`、release/agent lifecycle、resource budget、local allocation calculator、lease ledger 与 authority port。

**装配与边界。** 生命周期产品源装配：Agentd config 读取 registry 并校验 generation；通用资源分配/租约内核须另行接入，map 仍未声明产品 activation。

**对本方案的作用。** 描述多 host/worker 的容量、故障域、世代与模型发布归属。

**尚缺接口/证据。** Colab/Kaggle 等真实 provider adapter、GPU telemetry、可中断训练恢复与动态成本计价；存在 fleet 不代表这些平台已连通。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-fleet/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-fleet/src/lib.rs)；[runtime.fleet 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/runtime.fleet/IMPLEMENTATION_MAP.json)；[config.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/config.rs)；[lease_ledger.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-fleet/src/lease_ledger.rs)。


### hepta-operations

**公开能力。** `DurableOperationStore`、`DurableDispatcher`、`DestinationDedupeStore`、intent/outbox/reconciliation；同时保留内存 reference ledger。

**装配与边界。** 有 durable 产品 owner 路径；memory 的 production writer 消费，Agentd runtime 配置后启动 operation reconciler。

**对本方案的作用。** 保证生成/训练执行、参数发布等 effect 的可重放标识、未知结果隔离与终态归属。

**尚缺接口/证据。** 实际 output artifact 发布/训练作业 destination、费用结算 observer 与 NDU 动作一致性；去重语义不提供生成算法。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-operations/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-operations/src/lib.rs)；[kernel.operations 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/kernel.operations/IMPLEMENTATION_MAP.json)；[production_writer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-memory/src/production_writer.rs)；[runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/runtime.rs)。


### hepta-operator-acceptance

**公开能力。** `prepare`、`verify_and_seal`、`verify_receipt`、G5 assessment、cell-split target-host lifecycle/evidence adapter；独立 CLI。

**装配与边界。** 独立验收工具；Cargo 有 acceptance/G5 binaries，没有从学习 crate 发起的自动 promotion。MODULES 无该 crate 的直接 root/evidence 映射。

**对本方案的作用。** 为未来训练结果/拓扑变更准备独立人/host验收材料和真实资源测量。

**尚缺接口/证据。** 被验收候选的真实运行事实与目标任务质量证据；验收壳不能补出缺失实验或理论证明。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-operator-acceptance/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-operator-acceptance/src/lib.rs)。


### hepta-shadow-qualification

**公开能力。** `QualificationTrial`、`AppServerDriver`、`McpDriver`、`FrozenOracle`、`SemanticVerifier`、product child / terminal seal。

**装配与边界。** 独立 qualification harness；Cargo 的 Bellman/NDU/eval 等引用是 dev-dependencies，不能当作主产品链接。

**对本方案的作用。** 可组织固定输入、冻结 binary、观察终态的可复核实验。

**尚缺接口/证据。** 全模态任务 oracle、独立 holdout、真实跨过程组合收益评估及目标设备结果。MODULES 未直接绑定该 crate。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-shadow-qualification/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-shadow-qualification/src/lib.rs)。


### hepta-supervisor

**公开能力。** `Supervisor`、`run_supervisord*`、process driver、runtime module lifecycle、deadline enforcement、writer handoff/recovery。

**装配与边界。** 独立 daemon 的产品源码入口；main 调用 run_supervisord。生产 authority 是非默认 feature；source lifecycle 不等于已部署的多机学习集群。

**对本方案的作用。** 管理持续训练/推理 owner 的进程世代、超时、失败隔离和恢复。

**尚缺接口/证据。** 具体训练 worker/数据流接入、平台资源生命周期、作业级学习指标与受治理发布；它不执行 token 或模型推理。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-supervisor/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-supervisor/src/lib.rs)；[runtime.supervisor 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/runtime.supervisor/IMPLEMENTATION_MAP.json)；[main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-supervisor/src/main.rs)。


## 存储协议（17 个）


### hepta-agent-protocol

**公开能力。** `AgentdRequest/Method/Payload`、run/cancel/context/evidence/objective/taskflow DTO、能力协商与 frozen-credit contract。

**装配与边界。** 已被 Agentd/supervisor 直接消费的 owner-local 控制协议；MODULES 无该 crate 的单独 root/evidence 映射。

**对本方案的作用。** 承载一次 NDU run 的目标、版本、生命周期与观测引用。

**尚缺接口/证据。** 完整的 multimodal process state/action/emission 协议、媒体 artifact 引用与版本协商；控制 DTO 不是神经网络。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agent-protocol/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agent-protocol/src/lib.rs)。


### hepta-cognitive-read

**公开能力。** `read`、`read_v2`、`read_ids_v1`、`read_authoritative`、snapshot provider 与 canonical shadow adapters。

**装配与边界。** 产品源装配：Agentd cognitive_context 有 read/revalidate；保持只读。

**对本方案的作用。** 从相同逻辑快照提供记忆条件，避免 NDU 估值和执行读取不同版本。

**尚缺接口/证据。** 任务充分状态、缺失/过期模态策略与跨过程共享记忆的因果约束；读接口本身不学习表示。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-cognitive-read/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-cognitive-read/src/lib.rs)；[cognitive.read 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/cognitive.read/IMPLEMENTATION_MAP.json)；[cognitive_context.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/cognitive_context.rs)。


### hepta-cognitive-store

**公开能力。** `CognitiveStore`、`DurableCognitiveStore`、`AdmittedCognitiveStoreV2`、append/correction/tombstone、production writer capability 与 snapshot paging。

**装配与边界。** 有配置后可用的 Agentd writer host 与 durable owner；部分 durable 类型由 memory owner 提供，不能重复算作第二份训练存储实现。

**对本方案的作用。** 保存状态事实、来源、撤回/遗忘与版本，支持重放和数据治理。

**尚缺接口/证据。** 高吞吐多模态样本/blob 存储、训练 shard reader、数值 checkpoint 和学习梯度的消费路径。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-cognitive-store/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-cognitive-store/src/lib.rs)；[cognitive.store 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/cognitive.store/IMPLEMENTATION_MAP.json)；[production_writer_host.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/production_writer_host.rs)；[durable.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-cognitive-store/src/durable.rs)。


### hepta-cognitive-types

**公开能力。** `MemoryRecord`、`CognitiveSnapshot`、`build_snapshot`、bounded memory-cell/inventory programs、HNMF 与 lane-C/wire contracts。

**装配与边界。** 共享类型/有限程序组件，被 read/store/memory/intelligence 引用；无 SQL/网络/模型 owner。

**对本方案的作用。** 定义记忆状态与输出协议，帮助统一 state identity 和可观察性。

**尚缺接口/证据。** 原始多模态数据语义、模型专属张量布局与训练器；类型/API覆盖不是模型效果验证。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-cognitive-types/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-cognitive-types/src/lib.rs)；[cognitive.types 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/cognitive.types/IMPLEMENTATION_MAP.json)。


### hepta-contracts

**公开能力。** Agent/operation/receipt IDs、`FinalUseAuthority`、grant/revocation/witness、resource lease/quota/secret-ref/memory contracts。

**装配与边界。** 跨产品共享协议与既有授权接口；fleet、model-provider、memory、Matrix、Agentd 等消费。local qualification feature 默认关闭。

**对本方案的作用。** 为预算、输出 effect、模型调用和版本更新提供已有权限及身份边界。

**尚缺接口/证据。** NDU 特有的 action-to-effect / resource accounting 合约和产品 owner 配置。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-contracts/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-contracts/src/lib.rs)；[kernel.authority 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/kernel.authority/IMPLEMENTATION_MAP.json)。


### hepta-kg

**公开能力。** `rebuild`、`build_complete_generation`、`apply_incremental_delta`、`query_relations*`、prompt factor projection。

**装配与边界。** 可重建投影；memory retrieval 的 relation channel 与 prompt optimizer 有消费者；不是独立事实真值 writer。

**对本方案的作用。** 给共享语义约束、证据关系和模态间一致性提供结构化条件。

**尚缺接口/证据。** 从原始媒体/模型输出到可靠关系事实的独立观察及效用标签；graph 存在不能推导组合协方差或 joint law。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-kg/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-kg/src/lib.rs)；[knowledge.graph 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/knowledge.graph/IMPLEMENTATION_MAP.json)；[cognitive_retrieval.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-memory/src/cognitive_retrieval.rs)；[graph.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-prompt-optimizer/src/graph.rs)。


### hepta-learning-artifacts

**公开能力。** immutable manifest/lineage registry、dataset withdrawal、`LearningArtifactOwnerService`、cell parameter bundle、learning iteration coordinator、HCSN/PFT handoff。

**装配与边界。** 命名 read 与 writer service 已有源代码；artifact eligibility 不等于选择、激活或发布。

**对本方案的作用。** 冻结 encoder/decoder/operator/policy 的模型版本、数据谱系和每轮候选。

**尚缺接口/证据。** 实际多模态参数 payload/训练器输出适配、真实 owner service 部署和独立 acceptance；只登记模型不能训练模型。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-learning-artifacts/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-learning-artifacts/src/lib.rs)；[learning.artifacts 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/learning.artifacts/IMPLEMENTATION_MAP.json)；[owner_service.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-learning-artifacts/src/owner_service.rs)；[cognitive_ranker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/cognitive_ranker.rs)。


### hepta-learning-ledger

**公开能力。** `LedgerWriter`、`DurableLearningJournal`、`freeze_dataset*`、Decision/Outcome/Credit、run-start journal、revocation/unlearning lineage。

**装配与边界。** 学习事实 owner；evaluated-shadow 和 outcome-credit 代码消费，live-product learning closure 未据本审计建立。run-start 持久化与完整训练闭环应分别判断。

**对本方案的作用。** 关联行为概率、生成过程、独立终态与 credit，冻结可重放训练集。

**尚缺接口/证据。** 多模态延迟/删失回报、组合动作完整日志、可信训练样本抽取与真实在线 producer；不能把 self-report 当作独立 outcome。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-learning-ledger/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-learning-ledger/src/lib.rs)；[learning.ledger 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/learning.ledger/IMPLEMENTATION_MAP.json)；[outcome_credit_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-intelligence/src/outcome_credit_v2.rs)；[run_start.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-learning-ledger/src/run_start.rs)。


### hepta-matrix-protocol

**公开能力。** Matrix identity/binding、`MatrixdRequest/Method`、local approvals、sync batch/outcome DTO、幂等标识。

**装配与边界。** Matrix sidecar/supervisor 的共享协议；Matrix timeline event 不会自动成为控制授权。

**对本方案的作用。** 作为用户输入/输出通道的身份与终态关联基础。

**尚缺接口/证据。** 全模态媒体 artifact/同步时序和最终输出合约；现有 chat/control 协议不是生成过程状态。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrix-protocol/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrix-protocol/src/lib.rs)；[channel.matrix 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/channel.matrix/IMPLEMENTATION_MAP.json)。


### hepta-matrix-store

**公开能力。** `MatrixDurableStore`、inbox/outbox、dispatch attempt/fence、sync checkpoint、room-thread binding 与恢复。

**装配与边界。** 产品源装配：matrixd runner 实际打开 durable store；map 总体 not_composed 不覆盖这个已存在的源级调用事实。

**对本方案的作用。** 保存对用户可见输出的队列、尝试与观察证据，避免把 enqueue 当作 delivered。

**尚缺接口/证据。** 多模态大对象所有权/生命周期、NDU emission 标识与独立消费收益观察；该 store 不生成内容。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrix-store/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrix-store/src/lib.rs)；[channel.matrix 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/channel.matrix/IMPLEMENTATION_MAP.json)；[runner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrixd/src/runner.rs)。


### hepta-memory-federation

**公开能力。** V2 `execute_once`、`observe_cancellation`、scoped lease/transport/authority ports、bounded coverage/failure observations；legacy V1 显式 feature。

**装配与边界。** 有本地注册 owner 的产品组合候选，经 memory 层消费；不能据此声称跨 host 信任/传输已解决。

**对本方案的作用。** 为多个生成过程或 Agent 提供可撤销、带范围的共享记忆观察。

**尚缺接口/证据。** 跨设备/跨 host 实测、统一时间与训练数据隔离；联邦记忆读取不是分布式梯度训练。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-memory-federation/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-memory-federation/src/lib.rs)；[memory.federation 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/memory.federation/IMPLEMENTATION_MAP.json)；[runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/runtime.rs)；[federation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/ext/hepta-memory/src/cognitive/federation.rs)。


### hepta-memory-retrieval

**公开能力。** `retrieve_v2`、`recall_generated*`、candidate union/completeness、engram settling、fast-memory 与 source revalidation。

**装配与边界。** 显式 profile 下有 Agentd/SQLite owner 消费；默认产品资格和长期收益仍需独立证据。

**对本方案的作用。** 生成过程的检索条件、候选覆盖、记忆成本及检索 credit 来源。

**尚缺接口/证据。** 跨模态 embedding/index、任务充分状态检验、检索与生成共享信息造成的相关性处理。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-memory-retrieval/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-memory-retrieval/src/lib.rs)；[memory.retrieval 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/memory.retrieval/IMPLEMENTATION_MAP.json)；[cognitive_context.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/cognitive_context.rs)；[cognitive_retrieval.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-memory/src/cognitive_retrieval.rs)。


### hepta-memory

**公开能力。** `CognitiveRuntime`、SQLite `CognitiveStore`、revision/provenance、KG projection、retrieval/federation、compaction、production operation writer。

**装配与边界。** 真实产品存储 spine；Agentd、App Server、MCP 和 ext/hepta-memory 引用，Agentd 在 generation fence 后打开 owner。写入仍由既有 capability 控制。

**对本方案的作用。** 统一输入证据、长期状态、重放和末端事实；是训练数据链的可复用底座。

**尚缺接口/证据。** 大规模音视频训练存储/流水线、可微记忆、真实多模态 outcome dataset 及吞吐测量。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-memory/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-memory/src/lib.rs)；[kernel.operations 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/kernel.operations/IMPLEMENTATION_MAP.json)；[cognitive.store 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/cognitive.store/IMPLEMENTATION_MAP.json)；[lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/app-server/src/lib.rs)；[runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/runtime.rs)；[lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/ext/hepta-memory/src/lib.rs)。


### hepta-paths

**公开能力。** `HeptaStateRoot/Layout`、`HeptaFleetRoot/Layout`、`HeptaAgentLayout`；typed state/release/run path geometry。

**装配与边界。** 广泛消费的基础路径组件；不创建/迁移状态、不授予 mutation 权限。MODULES 未直接映射此 crate。

**对本方案的作用。** 隔离实验、运行实例、模型缓存与 owner 数据，支持可复现路径约定。

**尚缺接口/证据。** 训练 artifact 存储策略、远端 GPU 文件传输、资源配额与权限仍须由各 owner 实现。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-paths/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-paths/src/lib.rs)。


### hepta-prompt-registry

**公开能力。** `PromptRegistry`、`DurablePromptRegistry`、factor graph、realization/model tuple、admission、withdrawal/revocation 与 bounded delivery。

**装配与边界。** registry 组件；intelligence/Agentd/KG/optimizer 直接依赖。map 未建立独立产品 caller，不能把所有 realization 都视为已被 provider 使用。

**对本方案的作用。** 冻结可比较的 prompt/条件因子与模型版本，支持训练/推理条件归因。

**尚缺接口/证据。** 实际 exact provider delivery 的闭环、原始媒体条件结构、参数学习/生成器更新；prompt 注册并不是模型权重训练。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-prompt-registry/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-prompt-registry/src/lib.rs)；[prompt.registry 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/prompt.registry/IMPLEMENTATION_MAP.json)。


### hepta-types

**公开能力。** `FixedQ32`/`ProbabilityQ32`、bounded bytes/text、identity/generation、cell role/split/execution contracts、numeric conversion/error receipts。

**装配与边界。** 无 authority 的共享基础类型；MODULES 的 not_composed 对这类值对象不是未实现判据。

**对本方案的作用。** 为成本、概率、权重、模型身份与跨语言数值合约提供稳定基础。

**尚缺接口/证据。** 为本方案明确 utility 单位、clock、trajectory/joint-action schema 和精度预算；不能仅凭定点类型宣称数值求解正确。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-types/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-types/src/lib.rs)；[platform.types 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/platform.types/IMPLEMENTATION_MAP.json)。


### hepta-wire

**公开能力。** `WireEnvelopeV2`、capability/version negotiation、schema registry、typed encoding 和 bounded streaming decoder。

**装配与边界。** 协议组件；runtime status V2、context 与 Codex adapter 有直接使用；wire 不携带执行 authority。

**对本方案的作用。** 承载 HIA/模型/control owner 之间的有界状态、决策和 receipt。

**尚缺接口/证据。** HIA ABI/FFI adapter、媒体外部引用、张量布局/零拷贝协议、每次输出作用域与版本绑定。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-wire/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-wire/src/lib.rs)；[platform.wire 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/platform.wire/IMPLEMENTATION_MAP.json)；[lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-runtime/src/lib.rs)。


## 产品集成（9 个）


### hepta-agentd

**公开能力。** `run`、`AgentdConfig/Client`、embedded App Server、cognitive/context/objective/intelligence/evidence/plasticity owner adapters 与本地控制 socket。

**装配与边界。** 产品源码主机：main→run→run_app_server/automation/reconciliation；多项能力由配置/feature 启用。它组合已有 runtime，不是第二个模型内核。

**对本方案的作用。** 最合适的 NDU 试验集成宿主：在准确请求/版本/authority 下调用旧推理 spine 并收集终态。

**尚缺接口/证据。** 默认的 NDU multimodal invocation provider、持续闭环 producer、真实多过程 decoder/backend；main 配出 runner 不等于全部 owner 已运行。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/lib.rs)；[kernel.operations 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/kernel.operations/IMPLEMENTATION_MAP.json)；[runtime.agentd 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/runtime.agentd/IMPLEMENTATION_MAP.json)；[main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/main.rs)；[app_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/app_runtime.rs)；[runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/runtime.rs)。


### hepta-bao-adapter

**公开能力。** `resolve`、opaque secret/lease references、`BaoFinalUseHost`、HTTPS consumer、durable lease registry。

**装配与边界。** 注册 host/协议组件；无其他 Cargo 包直接依赖，不能据源码声称实际 provider 凭证已配置。

**对本方案的作用。** 给未来 Colab/Kaggle/模型 provider 接入复用现有凭证引用与受控使用边界。

**尚缺接口/证据。** 具体 provider 集成、合法 host 配置和运行证据；不需要为了 NDU 研究修改安全方案。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-bao-adapter/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-bao-adapter/src/lib.rs)；[secrets.heptabao 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/secrets.heptabao/IMPLEMENTATION_MAP.json)。


### hepta-codex-adapter

**公开能力。** `adapt_request`、`adapt_observed_event`、`adapt_codex_cell_intent`、exact-connection terminal/retry reconciliation、prompt runtime/Delivery 和 wire V2。

**装配与边界。** 产品适配 spine；Agentd/worker host 消费，现有 App Server 路径有源码装配。普通 DTO 不能冒充真实 terminal event。

**对本方案的作用。** 把 NDU 决策绑定到真实模型请求，区分 accepted、executed、failed、uncertain 与完成输出。

**尚缺接口/证据。** 面向多个 decoder 的组合/同步/停止接口、最终多模态 artifact identity 与效用观察；现有 turn receipt 不自动成为 joint generation receipt。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-codex-adapter/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-codex-adapter/src/lib.rs)；[runtime.codex 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/runtime.codex/IMPLEMENTATION_MAP.json)；[app_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/app_runtime.rs)。


### hepta-infer-worker-host

**公开能力。** `model_worker`、`native_app_server`、`AppServerModelDriver`、cell microbatch、shared/sequence reader、final-use authorizer；具备真正调用配置 provider 的 native profile。

**装配与边界。** 真实执行边界组件，但 MODULES 未建立默认 worker host 产品部署；Agentd 对本包的引用为 dev-dependency，不能据此画成默认循环。

**对本方案的作用。** 可把冻结 neuron/sequence 请求接到已配置 provider，保留实际 turn/feature receipt。

**尚缺接口/证据。** 所选 GPU/模型 driver 的具体实例、原始多模态 encoder/decoder、高吞吐批处理与自动微分训练；load_model 校验后调用注入 driver，设备加载属于 driver owner。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-worker-host/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-worker-host/src/lib.rs)；[inference.worker 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/inference.worker/IMPLEMENTATION_MAP.json)；[model_worker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-worker-host/src/model_worker.rs)；[native_run_control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-worker-host/src/native_run_control.rs)。


### hepta-inferd

**公开能力。** `DispatchRequest`、`DispatchPlan`、`plan`；冻结 worker/request/reservation/lease digest。

**装配与边界。** 纯 dispatch planning；没有实际 provider 调用，未发现其他 Cargo 包直接依赖。虽名含 d，Cargo 无 daemon binary。

**对本方案的作用。** 未来可以作为多 output worker 调度决策的有界描述。

**尚缺接口/证据。** 实际 scheduler owner、GPU worker transport、终态反馈及与 NDU 动态组合权重的一致绑定。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-inferd/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-inferd/src/lib.rs)；[inference.control 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/inference.control/IMPLEMENTATION_MAP.json)。


### hepta-matrix-sdk

**公开能力。** `MatrixSdkClient`、ingress、session、sync、`dispatch_outbox_once`/`run_outbox_sender`、outbound authorizer。

**装配与边界。** 产品源装配：matrixd runner 调用 login_or_restore 和 outbox sender；这不构成目标 homeserver 的实测资格。

**对本方案的作用。** 把已批准的最终输出交付用户，并提供交付观察。

**尚缺接口/证据。** 多模态生成/解码、内容质量评价与输出 portfolio 语义；transport receipt 不是 utility label。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrix-sdk/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrix-sdk/src/lib.rs)；[channel.matrix 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/channel.matrix/IMPLEMENTATION_MAP.json)；[runner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrixd/src/runner.rs)。


### hepta-matrixd

**公开能力。** `MatrixAppServerBridge`、`connect_via_agentd`、`MatrixRuntime`、room/project/thread binding、durable inbox/outbox orchestration。

**装配与边界。** 独立 daemon main→run，runner 组合 SDK/store/Agentd/App Server；文档 not_composed 需要与这条实际源码事实分别报告。

**对本方案的作用。** 完整用户交互通道，可用于未来小规模多过程推理试点及可见输出终态关联。

**尚缺接口/证据。** 尚不能视作全模态基础模型；需要媒体输入/输出 artifact contract、NDU driver 与真实端到端实验。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrixd/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrixd/src/lib.rs)；[channel.matrix 映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/modules/channel.matrix/IMPLEMENTATION_MAP.json)；[main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrixd/src/main.rs)；[runner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-matrixd/src/runner.rs)。


### hepta-native-gateway

**公开能力。** `run_serve_ui_if_requested`、`run_native_gateway`、loopback live shell/read-only status routes。

**装配与边界。** 产品 CLI 源级入口：cli/main_impl 调用 gateway，再打开 HeptaRuntime；没有 model/outbound/operator mutation 路径。MODULES 未直接映射此 crate。

**对本方案的作用。** 可观察研究系统状态、显示已有 receipt/能力边界。

**尚缺接口/证据。** 训练/推理执行、GPU backend、输出 artifact 和实时 NDU metrics；网页可访问不代表模型已训练。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-native-gateway/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-native-gateway/src/lib.rs)；[main_impl.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/cli/src/main_impl.rs)；[lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-native-gateway/src/lib.rs)。


### hepta-runtime

**公开能力。** `HeptaRuntime`、`RuntimeStateAdapter`、existing-schema read-only status、wire V2；另有 cell split migration 与经最终授权的 topology execution owner。

**装配与边界。** gateway 真实消费的运行组合层；read-only compatibility 与单独受授权 topology executor 应区分。MODULES 没有此 crate 的直接 root/evidence 映射。

**对本方案的作用。** 为产品状态、拓扑切换和迁移提供现有 owner 边界。

**尚缺接口/证据。** 本 Rust 包不是 h 连接器的远端 GPU 平台实现；没有因此获得 Colab/Kaggle driver，也不包含通用全模态训练器。

证据：[Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-runtime/Cargo.toml)；[公开入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-runtime/src/lib.rs)；[lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-native-gateway/src/lib.rs)；[topology_execution.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-runtime/src/topology_execution.rs)。


## 从现有接口到目标系统的最短实质路径

| 目标系统接口 | 基线可复用部分 | 尚需交付的内容与判断标准 |
| --- | --- | --- |
| 原始多模态输入 → 初始状态 | neuron multimodal stem/shared encoder seam；context compiler；memory read | 为文本、音频、图片、视频分别确定实际 encoder、时间与缺失模态语义、统一状态维度；用真实输入检验表示保留的信息与训练可用性。Q24 feature 投影通过不等于原始 encoder 已完成。 |
| 多 output process 的受控状态转移 | neuron cell/runtime；infer-core 的模型/feature 身份；Bellman joint world model reference | 明确每个过程的状态、随机性、共享预算、跨过程协方差/耦合、动作、停止/Emit、反馈可见时间，接到真实 decoder/worker；保留条件联合分布，不能只传边际分数。 |
| 全局递归 utility 与动态选择 | NDU、objective、control-plane、有限 Bellman/entropic/reference 工具；information pre-spend 与 group continuation | 固定 utility、约束、filtration、终态 payoff 和精度预算；将优化动作落实到共同生成状态。单轴声明成本 pure gate、线性 information backup 和 advisory group quote 尚需真实价格/观测/资源 owner，不能当作 entropic 联合求解或实际 reservation。区分有限候选最优、网格近似最优与连续控制原问题。 |
| 学习更新 | Bellman 拟合、temporal credit、plasticity、learning ledger/artifacts | 真正训练 encoder/decoder/world-model/value/policy 的损失、优化器和数据管线；固定 holdout 与因果 outcome；对照非组合/静态组合/动态组合策略。proposal registry 不替代训练循环。 |
| 真实执行与最终输出 | Agentd、Codex adapter、worker host、operations/evidence；Matrix 可作为交付渠道 | 已选择的模型/device driver、组合输出 artifact 合约、terminal observer、独立质量/成本记录和恢复路径；将输出收益回连到产生它的联合动作。 |
| 持续运行与计算资源 | automation、supervisor、fleet、artifact owner | 具体 Colab/Kaggle/其他 host adapter、资源事实、取消/恢复与数据同步。API 名含 runtime 或 fleet 不能替代可达性与 GPU 执行证据。 |
| 快速确定性数值核 | types 固定精度与 wire/adapter 边界；本轮独立 HIA 微核实验 | 将已冻结的小核以明确 ABI 装到真实调用路径；验证精度/溢出/拒绝输入与真实延迟。HIA 不自动补出张量 autodiff、GPU decoder 或全局训练收敛。 |

这一接线路径不会把全部 49 个 crate 都放入每个生成步。状态表示、生成、数值估值和预算决策应保持有界数据路径；事实落盘、独立评估、候选注册、发布/回退继续由现有 owner 分工。这样可以复用项目已做成的运行和治理结构，同时让新研究的有效性由实际模型、任务数据和终态收益证明。

本轮新增实现与实验应阅读同目录研究报告和 [HIA 实验记录](hia/README.md)。该微核的 native execution、冻结输入验证和局部误差界属于单独证据，不被本审计扩展为全模态训练或端到端加速结论。

**离散遍历与统计保证分开。** 已拟合 count-law 给出完整有限 atoms 时，可以直接遍历得到该拟合模型内的联合期望/entropic 值；这类数值误差与未知总体的统计误差不同。本轮新增 Rust 遍历属于前者。anytime 区间适用于未来满足其采样假设的新样本情形，反复重采同一拟合表不会产生新的独立总体证据，也不能把模型内精确估值升级为真实环境总体保证。

## 可复核范围与保留问题

1. JSON 中每个 crate 都保留 Cargo 与公开 lib/main 的固定基线 blob、依赖区分、features/binaries、对应模块映射及关键消费方。Cargo `dev-dependencies`、可选 feature、注入 port、默认 `None` 必须保留，不能把测试中的闭环画成默认产品闭环。
2. `hepta-agent-protocol`、`hepta-compiled-use`、`hepta-native-gateway`、`hepta-operator-acceptance`、`hepta-paths`、`hepta-runtime`、`hepta-shadow-qualification` 没有被此次 MODULES root/evidence 匹配直接覆盖；这说明 registry 与 Cargo 粒度尚不完全一致，不证明这些 crate 缺少代码。实际入口已单独检查。
3. 源码中声明的“生产”“global”“convergence”“multimodal”必须回到具体输入/输出与调用方式理解。它们分别可能指受授权的写入形式、多个 owner 的计划视图、证据 admission 或已数值化特征的投影，不应被合并解释为“全模态大模型已经实现并全局最优”。
4. 本报告没有修改原有 crate、重新开放权限、开启长期作业或更改线上服务；只增加审计文档/索引。它与运行测试、端到端样本验收、数学定理和部署资格是不同证据层，不能互相替代。
