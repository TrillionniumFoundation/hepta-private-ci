# 生产训练—推理接线：定向语义审计增量

## 结论

本轮核到的生产入口仍有三个具体接合缺口：Agentd 没有把现成 Neuron owner 装入 daemon 生命周期；真实训练、候选发布、独立接受、选用和下一次推理之间仍需要宿主连接；research 的 Native 完整续值与逐步数值 provider 已有库入口，但现有 CLI 没有构造这两个输入。当前已有真实数值算子、终端数据训练和可加载 PEN 推理，不能据此说系统“只有接口”；这些局部实现也尚不能证明原始四模态输入到递归 NDU 全局控制、实际多模态完成及后续学习的整条生产链已经闭合。

本报告只覆盖下面列出的源码和入口。没有运行 H、宿主命令、Cargo、模型、训练或测试，也没有改动任何 ref。没有发现需要本轮立即重写数学核的确定错误；建议优先补一个已有 owner 的生产组合点，并用实际调用和失败路径验收。

## 1. 固定来源与覆盖范围

仓库：`TrillionniumFoundation/hepta-private-ci`。

| 角色 | 实际观察的 commit | root tree |
|---|---|---|
| main | `e97eadd75d6da5222614c97b18b021cb025544c8` | `829a43f9b2034c3ff828d84d842964a12a0eb2d7` |
| research 审计起点 | `5831f971882a1abd851f056bb004de94cd2ea25a` | `7e08ed6493f20fd006a0deb22fff9d7a7ea2141c` |
| research 末次只读观察 | `3aba60be3354d55f194799ace99cd9d326815ab2` | `8e01e2815475e8fc777bca5483d717615c0398ab` |

末次 research 的 codex-rs、docs、experiments、scripts、tools 五个树 SHA 与起点相同，因此本轮读到的这五个子树字节可直接关联到末次 HEAD。research 回执目录有新提交，本报告没有据此重新认证所有新回执。完整树身份及投影规则在 SCOPED_INVENTORY.json。

已取得非截断的 codex-rs 递归目录：main 10,423 个 blob，research 10,486 个 blob。交付的定向库存是十个相关 crate 的完整路径并集 760 项：main 691 项、research 753 项，618 项同 blob、66 项同路径不同 blob、69 项 research 独有、7 项 main 独有。142 项差异包括测试、文档和配置，不等于 142 项生产实现变更。

本轮语义台账是 54 个 blob、49 个不同路径、656,344 字节：43 个完整阅读，1 个以完整同源文本加精确单行可见性差量覆盖，6 个只读指定区间，2 个仅符号扫描，2 个只取回而未作语义审阅。每件状态、范围、字节和 SHA 均列在 SOURCE_COVERAGE.json。根目录库存、完整子树库存、定向路径库存、语义覆盖是四种不同证据；本轮没有声称全仓语义读完。

排除与限制：不把 vendor/third_party/generated、二进制 fixture 内容、重复的 cloud/local_fallback 源码、海量研究执行回执当作本轮新的语义覆盖。相同 blob 只阅读一次。搜索工具只覆盖默认分支且有返回上限；搜索没有命中只作定位辅助，不能证明整个仓库不存在实现。对 research 的不存在判断限于已取得的非截断树及明确路径。

## 2. 从输入到完成：逐边实现与断点

| 调用边 | 已读到的实现 | 尚缺的生产接合 / 证据 |
|---|---|---|
| 原始媒体 → encoder 输入 | shared_encoder 接收带身份的数值请求；multimodal_stem 接收按模态分组的 Q24 输入，缺失模态有显式 mask | 这些函数不生产原始文本/图像/音频/视频的 tokenizer、解码和归一化证据；上游宿主必须交付与选定权重相符的真实转换 |
| encoder → shared state / heads | 共享编码一次，产生共享 feature；真实 worker Q24 stem 计算所有已声明 heads，并记录累计 MAC | task_head_native 的已读 profile 限 zero_state_only / shadow；不能据其 logits 声称实际递归 belief 已学习或已用于生产控制 |
| inference.control → Neuron journal/state | 原 feature receipt 适配器核请求身份、终态、数值/资源观测；runtime 用私有 prepared token、journal 与 witness 提交 | AgentdNeuronOwner 是可调用组合，但当前 daemon 配置/启动路径没有装入它；现成 Agentd 专属测试只检查 type_name |
| 状态/数值 → NDU | 候选评价器聚合器官贡献，施加风险/资源门，再输出 Pareto 或显式标量化建议；research provider 可从同 query 的真实 Q24 observation 产生贡献 | 这不是自动从一个 head 获得全部未来状态、转移或价值；完整 future law / g,c 的选择与训练来源仍是独立输入 |
| 完整有限模型 → action | research finite DP 和 Native continuation opt-in 真正消费全部 g/c，保持原状态图、分支概率、预算、horizon 与 Emit 语义 | 默认 Native CLI 调用不带 provider/continuation 的入口；需明确 host factory 和完整 scope，不能从 JSON 字段 mask 推出充分状态 |
| action → 实际输出完成 | 已读 Native profile/入口对接原 App Server 生成路径，投影实际 text/JSON 输出；完整执行/FinalUse 的既有实现保留 | 当前 profile 的质量是 JSON 结构属性。没有在这些入口中看到通用音频/视频/图像 decoder 完成链；正常 worker 树也没有 audio_owner/audio_text overlay 的那组新源 |
| 实际 outcome → 学习 → 下一次加载 | 终端 owner 从真实 ledger 冻结因果可观测目标；原 artifact owner 可发布/加载；PEN owner 可加载精确 HCSNPD01 并 predict | 神经任务 BP 的正确导数、独立评价、候选选用与新 run 的真实加载仍需 producer/caller 闭合；receipt 一致不自动建立这些事实 |

编码与 Q24 路径证据：[codex-rs/hepta-neuron/src/shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-neuron/src/shared_encoder.rs)、[codex-rs/hepta-neuron/src/multimodal_stem.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-neuron/src/multimodal_stem.rs)、[codex-rs/hepta-infer-worker-host/src/model_worker_stem_v4.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-infer-worker-host/src/model_worker_stem_v4.rs)、[codex-rs/hepta-neuron/src/task_head_native.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-neuron/src/task_head_native.rs)。共享批次证明的是共同编码与身份，不是原始媒体转换正确性的替代。

## 3. 第一优先缺口：把现成 Neuron owner 接入真实宿主生命周期

[codex-rs/hepta-agentd/src/neuron_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-agentd/src/neuron_runtime.rs) 的 AgentdNeuronOwner 持有 NeuronRuntime 和 NeuronInferenceControlPort，tick 委托原 tick_with_inference_control；其文件明确说明构造 owner 不会自动启动 daemon。已读 [config.rs 的相关 bootstrap 区间](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-agentd/src/config.rs)、[runtime.rs 的相关启动区间](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-agentd/src/runtime.rs) 有可选 shared_terminal/plasticity owner 组合，却没有该 Neuron owner 的组合点。[docs/modules/neuron.runtime/IMPLEMENTATION_MAP.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/docs/modules/neuron.runtime/IMPLEMENTATION_MAP.json) 也明确 productionImplementation=false，并把 daemon activation 留作缺项。

这不应通过复制新 executor 或另写 journal 解决。最小实现位置是现有 Agentd config/bootstrap 和 run 生命周期：显式 opt-in 提供原 owner 所需的实际选定模型/feature port、原 journal/witness，以及身体/目标/时钟身份。类型参数或 trait object 的具体形式应沿现有宿主约束选定；缺失真实 port 时维持不可运行。

现有数值—提交顺序必须保留：
1. inference_control 取得真实执行 receipt 并核 exact request/终态；
2. runtime_prepared 只执行一次模型，生成不可复制、绑定 owner incarnation 的 prepared token；
3. 原 journal commit 与 witness CAS 形成状态提交；
4. 失败后按原 pending reconciliation 恢复，不能为了重取回执重复数值执行。

证据是 [codex-rs/hepta-neuron/src/inference_control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-neuron/src/inference_control.rs)、[codex-rs/hepta-neuron/src/runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-neuron/src/runtime.rs) 和 [codex-rs/hepta-neuron/src/runtime_prepared.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-neuron/src/runtime_prepared.rs)。其中绑定的 NDU digest 是外部输入身份，不是在该 tick 内自动训练或重算的全局效用。

应补的最少验收是一次真实宿主启动→选定 feature port→tick→journal/witness 读回；以及选定模型不可用、请求身份错误、epoch 漂移、journal 已提交而 witness acknowledgement 丢失的拒绝/恢复。后者必须证明同一模型调用不重放。现有 [codex-rs/hepta-agentd/src/neuron_runtime_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-agentd/src/neuron_runtime_tests.rs) 的唯一测试只取 AgentdNeuronOwner 的 type_name，不能覆盖这些行为。本轮没有执行这些建议测试。

## 4. 训练实现已经有什么，尚不能连接什么

### 4.1 真实终端训练可复用，但目标有限

[codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs) 将实际 Memory/replay 绑定、签名 decision profile 和 frozen ledger 交给 terminal owner。[codex-rs/hepta-bellman-operator/src/owner_terminal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-bellman-operator/src/owner_terminal.rs) 要求实际终端 outcome、原 selected action、同单位、因果时间和完整匹配记录；之后 [codex-rs/hepta-bellman-operator/src/learned.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-bellman-operator/src/learned.rs) 与 [codex-rs/hepta-bellman-operator/src/learned_strict.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-bellman-operator/src/learned_strict.rs) 做完整 sensor/action 网格的逐 cell 均值拟合、最少样本与精确 Q32 舍入。

该 owner 版本用一个固定 sensor 和每个动作的终端目标。它是可复用的受约束终端估值路径；这里没有深网络 BP、未来状态 bootstrap 的在线更新，也没有自动变成 η=5 的 entropic 根目标。主分支 dataset_bound 对 caller 提供的 target 作成员/身份约束，不应将 frozen membership 写成对所有 target 数值来源的证明。

### 4.2 Head statistics、局部可塑性与任务 BP handoff 是不同接口

[codex-rs/hepta-neuron/src/head_learning_contract.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-neuron/src/head_learning_contract.rs) 生成按 objective/schema/units/generation/action IDs 绑定的 Q48 Gram/RHS；完整读到的函数没有求解器或优化器。[codex-rs/hepta-neuron/src/cell_update.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-neuron/src/cell_update.rs) 是受预算和 frontier 检查的 proposal 接口；[codex-rs/hepta-neuron/src/plasticity/real_time_credit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-neuron/src/plasticity/real_time_credit.rs) 做独立的 eligibility/reward/clock 计算并保留 DENY_ALL。这些都不能充当任务 BP 或 NDU 全局改进的同义词。

[codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs) 真正闭合了 worker handoff 到原 fenced publisher 的请求/载荷身份。它只接受 TaskLossBackpropagation；NduCredit 与 EligibilityModulation 在这个 profile 被明确拒绝。它核 completed steps/parameter/cell counts，却按原注释保留“回执不证明正确导数、独立评价或 NDU gain”的边界。

本轮完整读的 [codex-rs/hepta-learning-artifacts/src/hcsn_candidate_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-learning-artifacts/src/hcsn_candidate_tests.rs) 使用 synthetic tensor checkpoint 和构造的 receipt，覆盖发布/撤销/代际/不完整训练拒绝。它们没有实际训练神经模型。[codex-rs/hepta-learning-artifacts/src/learning_iteration.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs) 是学习阶段 owner receipt 协调器，并要求下一次使用属于新 run；它不生产梯度。

最小下一实现应选一份已有真实 trainer/exporter 的固定 profile，生成原 HcsnTrainingBinding/Outcome，并经现有 owner 发布、独立接受、选用，再在新 run 由真实 loader 消费。需对同一份权重证明目标/梯度输入/实际 steps、训练数据分组、评价暴露、转换数值和加载结果。不能仅放开 LearningRule 枚举，也不能以构造 receipt 代替真实训练。

### 4.3 PEN 实际加载已经存在；停止区间接口由相邻任务处理

[codex-rs/hepta-agentd/src/hcsn_pen_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-agentd/src/hcsn_pen_model.rs) 按精确 HCSNPD01 固定布局和原 artifact owner 读取权重，并消费当前 replay lineage/withdrawal 证据；[codex-rs/hepta-agentd/src/shared_terminal_pen_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-agentd/src/shared_terminal_pen_runtime.rs) 管理实际 opaque resident handle、predict、失败后失效与重载。该数值 profile 的原始输入、FP32 运算、输出类 logits/spikes 均受限，不是一个通用模型格式。

HCSNPD01、HCSNQ001、joint 85→48→4 的解释器与载荷合同分别保留，不能跨格式加载。PEN 核 hcsn_pen_phase.rs 两分支 blob 都是 `74946f3a54486a8d9f191001baa418d0e1bd1ea7`；本轮把数值核/真实 trace/停止接口留给 ndu_theory_v2，其已交最小 trace 索引 `86df2dac556e6298e643fffca46bd7e63fbfbefc`。该 peer 信息不是本轮对其源码的完整独审，也没有据此把未合入 trace 当作生产能力。

## 5. NDU 名称下的目标必须逐接口区分

| 接口 | 已实现的数学/控制对象 | 不能自动推定的对象 |
|---|---|---|
| evaluate_candidates_with_policy | 按轴 Sum/Max/Min/RequireEqual 聚合 Q32 器官贡献；风险/资源门；Pareto 或显式加权和 | 非固定 η=5 CE；没有从 encoder 生成所有 future law |
| evaluate_recursive_utility | 给定单条路径，逆序 `clip(instant + discount × next)`，Q32 明确舍入，最多 512 步、零噪声窄 profile | 非完整随机控制、BSDE 或动作优化；没有神经训练 |
| build_targets / legacy train | supplied reward 与 supplied next value 的 Q32 target 构造 | 不产生 next value，不运行优化器 |
| fit_tabular_operator / terminal owner | 冻结有限网格的 cell 均值；terminal owner 使用实际终端回报 | 不自动等价 entropic certainty equivalent 或动态预算控制 |
| research generation_control | 完整有限图的 budget/horizon DP；ExpectedValue 或指定正 risk_aversion 的 Entropic；每个正支保留 Emit 预算 | 未证明 caller 给的图就是实际媒体/环境完整 law，eta 不固定为 5 |
| 本轮之前的 digits 320-leaf 研究 | 该实验明示 η=5、根 moment `Σ p exp(-5r)` 与对应 CE | 不自动替代上述 production objectives，也不由两训练输入推广四模态 |

评价器/标量化证据：[codex-rs/hepta-ndu/src/evaluator.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-ndu/src/evaluator.rs) 的已列区间、[codex-rs/hepta-ndu/src/model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-ndu/src/model.rs)、[codex-rs/hepta-ndu/src/scoring.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-ndu/src/scoring.rs)。递归与 DP 证据：[codex-rs/hepta-ndu/src/recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-ndu/src/recursive.rs)、[codex-rs/hepta-ndu/src/recursive_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-ndu/src/recursive_tests.rs)、[codex-rs/hepta-ndu/src/generation_control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-ndu/src/generation_control.rs)。generation_control 的最优性还限定在每个中间状态都保留立即 Emit 可行性的策略子集；源码没有把它声明为所有预算可行控制的全局最优。本轮不重新执行或认证此前研究实验。

还需防止一个名称混淆：[codex-rs/hepta-intelligence/src/canonical_continuation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-intelligence/src/canonical_continuation.rs) 的 canonical continuation 是 Objective/NDU 已执行后的 owner 生命周期暂停/恢复，保持原借用、freshness 和绝对 deadline。它不是 Bellman continuation value。合法 deferred context 的既有语义保留；本轮不重开已修的 rejected-candidate gate，也不因字段名称相似另造门。

## 6. 生产 Native 的最小接入点

当前 research [codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs) 的 output-generation 分支调用原 run_generation / run_generation_exact_candidate。已读 [native_generation.rs 106–217](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-infer-worker-host/src/native_generation.rs) 与 [native_generation_exact_candidate.rs 70–179](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-infer-worker-host/src/native_generation_exact_candidate.rs) 明确：默认 wrapper 传 None/None；opt-in 方法接受原 provider 与完整 continuation，原 session 在首动作前实际消费它。

[codex-rs/hepta-infer-worker-host/src/native_generation_continuation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-infer-worker-host/src/native_generation_continuation.rs) 要求全部 g/c 与完整 scope，原 realized-model digest 绑定全部槽。[codex-rs/hepta-infer-worker-host/src/native_generation_numeric_provider.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-infer-worker-host/src/native_generation_numeric_provider.rs) 能对同 query 使用真实数值 observation，并在 FinalUse 对同一 Cell lease 重新核 currentness/原 NDU evaluator；但它的 NativeProjectionCellPortV1 仍由宿主实现，代码显式保留 semantic_model_validation=null。不能从当前 action 的一个 head 伪造该完整未来表。

因此最小下一 patch 应在现有 Native 宿主构造层增加明确 opt-in：选定 encoder/consequence weights 与当前 Cell source port，绑定 task/observation/objective/units/physical profile/value model 的 scope，在首动作前交全部 g/c，调用已有 with_continuation。默认调用路径保持原语义；缺少独立 future producer 时显式拒绝 opt-in。依赖既有 original owner、原 Cell writer/readback、原 FinalUse 和 completion，不能再建立一个平行 executor。

必要对照：同一 profile/default 不变；完整表能改变原 DP 的真实首动作；漏槽、异任务、异值模型或状态过期时首 effect 前拒绝；实际 output 才更新 mask；FinalUse 失败按原 abort；没有第二次数值 forward 或重复 dispatch。已存在的研究测试与先前实际记录保留，本轮只给下一宿主组合的验收需求，不把未执行建议记录为通过。

[codex-rs/hepta-infer-worker-host/src/native_generation_profile.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/codex-rs/hepta-infer-worker-host/src/native_generation_profile.rs) 的实际完成 profile 是有限 text/JSON 结构生成。继续音频/视频/图像之前，需要实际 decoder artifact、时序、字节、载荷来源和全成本完成合同。已存在 E64 编码、HIA selector、audio23 隔离 overlay 等证据各有原范围；本轮没有把它们重标为正常 CLI 四模态完成。

## 7. main / research 合流边界与最新主线实验

十个 crate 中 hepta-neuron 的 137 项路径全部同 blob。差异集中在 research 的 Native/generation/completion/NDU 接线，以及 main 独有的 joint world-model/entropic/action-table 路径。SCOPED_INVENTORY 列出准确逐路径关系；不要以任一整树覆盖另一边。

当前 main 独有且 research 对应路径不存在：
- hepta-bellman-operator/src/joint_world_model.rs：`3b2712484c257e5ae2d61fb57fa523c6669e0cd3`；
- joint_entropic.rs：`95c1739f70cd8a1baeb2be15a8c8cd9574be668c`；
- joint_action_table.rs：`17acd6a685cb78b9a304fcee34b5c446b8e9de1c`。

这三项本轮为 tree identity/existence 比较，未重复全文审阅；此前 MP1 最小 adapter 交付保持独立。research 已有 continuation/numeric/loop 不应被旧 main 覆盖；尚未在正常 crate 出现的候选也不能按 immutable blob 已创建便称集成完成。audio bridge overlay 同理。

最新 main [native_joint cloud/experiment.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e97eadd75d6da5222614c97b18b021cb025544c8/experiments/multimodal_output_portfolio/native_joint_20261223/cloud/experiment.py) 是明确声明的 stdlib 合成单阶段四 atom 实验：eta=1、固定 q 网格、估计 joint 与 product/risk-neutral 对照，再按固定真模型评价。代码明确 is_real_multimodal_training=False，没有使用真实 encoder、decoder 或神经训练。[native_joint README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e97eadd75d6da5222614c97b18b021cb025544c8/experiments/multimodal_output_portfolio/native_joint_20261223/README_ZH.md) 的已有运行/E64 记录是有来源的文档声明；本轮未重新读取其全部原始 actual，故不把 README 文字当新实证。

DEVELOPMENT 文档要求真实权重、预处理、运行库/设备、快慢闭环、更新和独立评价，且明确区分 artifact generated/selected、offline loss/policy gain。参见 [docs/DEVELOPMENT.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3aba60be3354d55f194799ace99cd9d326815ab2/docs/DEVELOPMENT.md) 的本轮覆盖区间。其“Initial truthful state”是文档初始梯度，不能机械当作今天所有模块的实测等级；本报告按当前源码逐边定位。

## 8. 下一步给实现者的最短顺序

1. **先接一个真实 daemon Neuron tick。** 改动范围优先限定 Agentd 的现有 bootstrap/run 和专属测试，消费原 NeuronRuntime/InferenceControlModelPort/原 journal/witness。先把实际选定权重与 port 来源补齐，避免使用只拒绝的 stub 充当成功生产路径。
2. **再连一条固定模型的学习—选用—新 run 加载。** 复用真实终端 owner 或已有 task trainer 的准确 profile；保留原 artifact owner、selection/withdrawal、因果数据截止与 loader 数值合同。梯度、递归目标、独立评价分别验证。
3. **用现成 Native opt-in 消费完整 future law。** 先完成 current Cell/source factory 与独立完整 g/c producer，再连原 CLI/host 入口。现有 text/JSON 流完成这一条后，按媒体添加真实 decoder 完成合同与成本。

这些步骤给出独立、可审的小改动范围，未假设新算法收益或部署权重已具备。PEN stopped/trace 的相邻工作、Native artifact 恢复、云资格与固定表研究继续保持各自来源和实际状态；本轮不改变它们的实验计划、历史失败或既有门。
