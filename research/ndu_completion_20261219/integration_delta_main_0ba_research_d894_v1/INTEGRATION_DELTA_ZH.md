# main / research 定向集成差量：固定 0ba77fe 与 d894c038

## 结论与本批范围

**当前主要缺口是正常分支合流与真实 caller 装配，不是再写一套 NDU owner。** research 已有完整有限生成 DP、真实 Native 循环的每步 Cell/NDU 绑定、完整 continuation 输入和编码器完成适配；main 尚未包含这批模块。main 自己又新增了 research 尚未包含的联合结果模型与 entropic Bellman 原语。两边都已有 Hepta Neuron、共享编码器和有限反馈 owner，不能用整分支覆盖或“main 没有生成控制”概括差异。

| 固定对象 | commit | Git 根树 |
|---|---|---|
| main | `0ba77fe1205dcee1074c200341fbf7996fa9bb68` | `b2f5e51dc216909ba77b97c4b886590f4375ad58` |
| research/ndu-completion-control-20261219-ec2b | `d894c038cc23d6c2f4d846d7ba745d019aafa8fd` | `0017e7ee5b592b5d18768520923107983019f197` |

本批完整获取并首末逐字核同 **57 个 blob / 1,161,538 B**；其中 **39 件全文语义阅读、3 件 Root 验收 JSON 全文阅读**，其余为指定函数、章节、差分或仅取回。完整读取不等于完整语义审阅，逐件范围见 `FILE_COVERAGE.json`。没有运行 H、宿主程序、Cargo、模型或训练，也没有修改任何 ref。

库存比较覆盖两边非截断的 `codex-rs`、`docs`、`tools`、`scripts`、`experiments` 五个递归子树，并定向读取研究报告/实际记录目录。本批不是重新获取整个仓库所有子树，更不是全仓语义审计。排除 vendor/generated 的语义阅读、无关历史回执、外部 HIA 仓库与私有大模型产物、密码分析方向。每个相关文件的固定 ref、原 blob、bytes、SHA256 和阅读范围均已保留。

## 1. 开发文档承诺与实际调用边

`docs/DEVELOPMENT.md` 与共享 Stem 设计文档在两个固定树中逐字相同，要求真实编码/状态、合法输出组合、资源约束、实际推理路径以及完整执行费用。文档相同不能证明运行路径相同：本批 `codex-rs` 有 156 个路径不同，而 `docs` 仅两项模块索引不同。[DEVELOPMENT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/docs/DEVELOPMENT.md)；[shared Stem 设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/docs/design/shared-stem-multimodal-ndu-fastpath.md)。

| 调用边 | main | research | 仍须闭合的实际条件 |
|---|---|---|---|
| 模态输入 → 共享编码表示 | 有 `hepta-neuron/src/shared_encoder.rs`；owner 调 driver 一次，验证 Q24 输入/输出，再共享 batch | 同一文件、同一 Neuron crate | 接入者仍须提供真正 encoder driver、权重/归一化/输入来源；接口不会自动执行音视频 decoder |
| 已有模态特征 → Stem | 有 `MultimodalStemProjectionV1`，确定性 Q24 仿射投影及 missing mask | 同字 | 输入是已提供特征；不能把这个投影称为完整文本/图像/音频/视频感知模型 |
| Cell 状态 → 生成调用上下文 | 有原 `cell_sequence_bridge_v1.rs` 与真实 readback/lease 基础 | 增加 `cell_sequence_generation_v1.rs`，绑定当前 Cell/源/运行时/输入到生成 observation | 需真实 Cell owner port 产生当前 observation，不由模型外观或任务 ID 自填状态 |
| 共享编码器 observation → 实际输出完成 | 缺 research 的适配模块 | `model_worker_encoder_completion.rs` 复用原 session 和 validator，匹配同一 Q24 输入、模型/运行/输出关系 | 本模块不代替 encoder dispatch、神经后端或 artifact validator；不能从小 fixture 推到全部模态 |
| continuation / 完整图 → 预算内动作 | 有外供值的两动作反馈 owner 与 MP1；没有 research 的 `generation_control.rs` / execution 图求解器 | 有有限图 DP、Emit 完成条件、完整 g/c opt-in；原路径预算逐步扣除 | 转移 law、目标单位、完整未来 payoff 与可观察状态的真实性仍需 producer；当前 head 不能伪造全未来 |
| Native 动作 → 实际结果 → 新状态 | CLI 的模型路径是 `run` / `run_intelligence` | CLI 增加 `run_generation` / `run_generation_exact_candidate`；库另提供每步 provider/完整 continuation | CLI 默认调用仍传 None/None；具体 provider、Cell 数值来源和完整 continuation 的部署装配尚未接入默认 CLI |
| 观察结果 → 完成回执 | 原 Native owner 存在 | 原 claim/dispatch、fresh FinalUse、journal、enter/abort 路径复用；V2 可本地 seal 已观察的成功输出 | JSON 字段齐全、output digest、local seal 不等于媒体语义质量、远端交付或自然模型端到端完成 |

上表直接对照了 [shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-neuron/src/shared_encoder.rs)、[multimodal_stem.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-neuron/src/multimodal_stem.rs)、[Cell bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)、[Cell generation adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-infer-worker-host/src/cell_sequence_generation_v1.rs)、[encoder completion adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-infer-worker-host/src/model_worker_encoder_completion.rs) 与两边 CLI（[main](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs) / [research](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs)）。

### Native 已有 opt-in，缺的是实际装配

research `native_generation.rs` 的默认 `run_generation` 调 `run_generation_inner(..., None, None, ...)`；`run_generation_with_provider` 和 `run_generation_with_continuation` 是独立显式库入口。exact-candidate 路径作相同区分。默认 CLI 调的是前一组入口，没有构造新 provider 或 continuation。后续应接这两个现有入口，不复制第二个 Native provider/Owner。[真实 Native loop](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-infer-worker-host/src/native_generation.rs)；[exact loop](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-infer-worker-host/src/native_generation_exact_candidate.rs)。

`NativeProjectionStepProviderV1` 已有实际 Q24 encoder/consequence 调用；它通过 `NativeProjectionCellPortV1` 要求真实 source frame 与 Cell dispatch/readback。完整 query 含当前 task/prompt/previous output、session/version、剩余预算与 action/profile 身份；Admission 和 fresh FinalUse 使用同 query，真实结果出现后才更新 mask。完整 continuation 的 admitted-model digest 由原构造器返回，随 query/FinalUse 绑定，不由 caller 提供替代值。这些是已实现的库语义；**具体训练模型、Cell port、调用配置和 CLI 发布仍是独立工作**。[numeric provider](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-infer-worker-host/src/native_generation_numeric_provider.rs)；[query](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-infer-worker-host/src/native_generation_binding_query.rs)；[gate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-infer-worker-host/src/native_generation_binding_gate.rs)；[continuation receipt binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-infer-worker-host/src/native_generation_continuation.rs)。

## 2. 三条已知修复仍应从 research 合入 main

### NDU 可行集与 intuition 选择

在 main `hepta-agentd/src/intelligence_product.rs`，utility 阶段返回摘要后，`decide_intuition` 独立消费 intuition 请求并记录选择。research 已在私有 per-run owner 保存原 `NduEvaluationReceiptV2`，后续用 `take` 一次消费；Selected 候选必须属于该次 `evaluated_candidates` 且不在 `rejected_candidates`。这是具体分支差异，不能继续写成 research 尚有 rejected-candidate 重注入漏洞。[main owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-agentd/src/intelligence_product.rs)；[research owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-agentd/src/intelligence_product.rs)。

此修复没有让 host 自供的贡献/资源数值成为实际观测；数值来源仍是 producer 义务。此前私有 receipt 重放检查已有阶段/所有权约束，不能仅因为 receipt 没有另一个字段就再造一层会破坏合法 deferred context 的 gate。本次不重复提交已存在的修复。

### Scalarization 配置必须在任何候选分支前验证

main 的完整 scalarization 检查依赖后面的 `score_frontier`；research 把验证放在候选处理和 singleton/only-abstain 早退前，沿用原权重完整性与有限性规则。合流应复用 `hepta-ndu/src/evaluator.rs` 与 `scoring.rs` 的现有变化和原回归，不只摘走一处函数调用。[main evaluator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-ndu/src/evaluator.rs)；[research evaluator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-ndu/src/evaluator.rs)；[research scoring](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-ndu/src/scoring.rs)。

### Worker RAM 必须覆盖其他已驻留模型

main `model_worker.rs` 对返回 peak 的检查只用所选模型值。research 在借用所选 driver 前 checked-sum 其他 loaded residents，返回后将其加到所选 peak；溢出或超 grant 沿原失败/poison 行为处理。已读三个 `ordinary_*` 回归覆盖正常边界、失败后 fence 与取消不 dispatch。此次应合入原两处差分及这三个测试，不再构造新计量定义。[main worker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-infer-worker-host/src/model_worker.rs)；[research worker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-infer-worker-host/src/model_worker.rs)；[相关 memory tests](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-infer-worker-host/src/model_worker_tests.rs)。

## 3. 生产 NDU 与固定 eta=5 实验不能互相替代

| 层 | 实际输入与目标 | 不能扩张的结论 |
|---|---|---|
| 生产候选评价 `evaluate_candidates_with_policy` | 已给 ContributionSet，注册目标/风险/资源轴，Q32 数值，硬 feasibility / Pareto / 可选 scalarization | 不会自动训练未来 law；也不是此次 digits 的根 eta=5 CE |
| 两边相同的 `hepta-ndu/src/recursive.rs` | 确定性、零噪声、固定 Q32 折扣递推 | 不是连续随机 BSDE、完整神经价值学习或动态最优证明 |
| research 有限生成 DP | 完整有限图、概率、终端值 g、动作费用 c、horizon 与 path budget；ExpectedValue 或指定正 eta 的 nested entropic | eta 并非固定 5；正确求解只相对于完整且真实给定的有限模型 |
| main 联合 Bellman | `joint_world_model.rs` 从绑定的计数建立 joint outcome/next-state law，`joint_entropic.rs` 评价净 outcome + continuation 的一步正 eta CE | 不包含 STOP、decoder、预算 owner、真实执行；不自动等价于一般递归 NDU |
| digits 研究 | 固定 320 叶、eta=5、训练域和指定 C 集合，后续 canonical 路径、Q52、有限列 LP 各自有明确数值语义 | 实验目录、保存表可行或收益，不等于上述生产入口已使用这些权重/目标 |

依据：[生产评价](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-ndu/src/evaluator.rs)；[确定性 recursive](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-ndu/src/recursive.rs)；[有限 DP](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-ndu/src/generation_control.rs)；[Emit / completion DP](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-ndu/src/generation_completion.rs)；[完整 continuation g/c 输入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-ndu/src/generation_continuation_input.rs)；[main joint entropic](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-bellman-operator/src/joint_entropic.rs)。

`NativeGenerationContinuationV1` 明确要求首动作前提供全部既有 g/c slot，同 scope、目标/单位/profile/任务/observation。它只修改原模型 payoff 并委托原 session；当前单步 head、JSON 字段 mask、单次 output 都不能替代完整未来输入。因此“有限 DP 已接回真实 loop”成立于显式 opt-in 的源码层；“未来模型已训练且语义正确”仍不能由该接口推出。

## 4. main 新增内容应保留，不能被 research 旧树覆盖

四个核心 crate 的完整路径/mode/blob/size 清单在两树逐项相等：`hepta-neuron` 137 件 / 4,153,677 B，`hepta-intuition` 17 / 169,305 B，`hepta-learning-artifacts` 72 / 858,014 B，`hepta-runtime` 11 / 187,773 B。该比较是字节库存等价，不是这些 crate 已全部语义审过。

main 独有的 `hepta-bellman-operator/src/joint_world_model.rs`、`joint_entropic.rs`、`joint_action_table.rs` 与对应测试应保留。已读实现用同一 joint law 保留 outcome/后继相关性；完整动作表受控入口预检累计结构工作，不能把结构 work unit 当实际 MAC、延迟或媒体质量。[joint model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-bellman-operator/src/joint_world_model.rs)；[完整 joint action table](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-bellman-operator/src/joint_action_table.rs)。

main 的 `experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md` 已明确写出适配函数未实现：应把 joint state/action/target 对应到原 MP1 owner，绑定完整状态、预算和 Emit 来源，合法但无支持的动作拒绝，实际 successor/decoder 完成再确认。E64 模态顺序 text/image/audio/video 与 MP1 text/audio/image/video 不同，须按名称映射；四个 latent digest 也不能代表完整控制状态。本批核到这是**真实且具体的待接接口**，不是需要再建一个通用状态机。[main 已写明的集成缺口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md)。

main 已有 `feedback_generation.rs` 两动作 owner 和 `modality_portfolio.rs` 四模态 MP1，不能把它们写成不存在。前者消费外供值，后者固定预算/profile，二者都要求后续实际确认但不认证 caller 自供四输出 hash。research 的 feedback 增加显式完成资格，MP1 增加成本/恢复接缝；本批只全文读了 owner 文件，没有把未读 recovery helper 的语义预填通过。[main feedback owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-ndu/src/feedback_generation.rs)；[main MP1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/codex-rs/hepta-ndu/src/modality_portfolio.rs)；[research MP1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/codex-rs/hepta-ndu/src/modality_portfolio.rs)。

joint 原 Python 相对依赖闭包已恢复到 research 的 `tools/hcsn/digital_joint_20261102/`：本次库存看到 15 个 Python/JSON 文件 main 同路径缺失，8 个原 Rust 文件两边都有。存在源码不等于 model format 可互载；HCSNPD01、HCSNQ001、joint-policy JSON/85→48→4 模型仍须各自 loader/数值合同。Root 给定 Golden14 实际为 `47243e67fead546d4c6d45d42969f2fe485a8807`；本批未重新独立核全部原模型/输出，**GoldenRust2 在比较时点仍待执行**。

## 5. HIA 与真实四模态：已做过的和仍缺的分开

main 最新研究报告记录实际 E64 encoder 前向、root Q32 choice、Q96 affine，以及 RN-F32 add/mul/dot64 原语工作；不能据源码文件少就说“没有真实 encoder/HIA”。同时这些报告也保留 whole encoder/Torch BLAS、ACT2/F64 softmax、完整模型数值等价和总体速度收益的限制。本批读取相应报告章节和 README，没有重取外部 HIA 仓库或私有 E64 大产物，不将报告引用升级为本批独立硬件复现。[main 研究主稿（限定章节）](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/research/wsp_continuation_20261225_3b67/Hepta_WSP_Research_20261225_ZH.md)；[native joint README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ba77fe1205dcee1074c200341fbf7996fa9bb68/experiments/multimodal_output_portfolio/native_joint_20261223/README_ZH.md)。

已全文读的 shared encoder、Stem、Cell bridge、Native loop 中，没有一个显式调用把这些 HIA primitive 自动变成四模态后端。它们保留 driver/port 入口，具体后端可以在该边界实现；这不是全仓不存在 HIA 调用的断言。下一步需要固定一个真实后端的权重、layout、输入/输出及资源协议，再让原 owner 观察它的实际结果，不把人工 Q、hash、JSON-mask 或测试定值模型当完成证明。

音频模块有一个容易误报的集成边界：**两个正常 `codex-rs` 树都没有名为 `audio_owner_*` 或 `audio_text_completion*` 的源模块**。原 audio23 已在隔离实际 worker overlay 中通过，说明那一构建/测试范围可运行；不能写成这些生产文件已进入当前正常 main 或 research。库存搜索的准确范围已保存，不扩张为“仓库没有任何音频代码”。

## 6. 真实验证状态：40 是 6 + 1 + 33

本批全文读取三个固定 ROOT_REVIEW，未再次下载它们引用的全部大 stdout/receipt/数组。因此下表是原实际结果与 Root 完整核收的可追溯汇总，并非本批重新执行或完整重放。

| 组 | 已保存实际 | 应保留的限制 |
|---|---|---|
| profile 6 | v16 H `1a2af053c97-d253-29971`；六项通过且真实 Cargo 成功 | 原整体 H 失败，随后 C01 E0463；不能改成 v16 整体通过 |
| C01 1 | H `1a2af20dcea-d253-29bed`；固定 host-deps 的 rustc probe 通过 | 仅此 1 项，未跑剩余 33 |
| remaining 33 | H `1a2af254e3e-d253-29c3a`；audio23 + memory3 + negative borrow3 + runtime4；7 owner closed | 本阶段 0 Cargo、0 C01 重放、0真实模型/decoder |
| 合并范围 | 原 40 名称分三独立 H 覆盖 6+1+33 | `single_run40_passed=false`；不能迁移到新 Native35 或正常分支所有模块 |

完整来源：[v16 Root review](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/research/ndu_completion_20261219/generation_worker_observed_path_20261222/revision_16/actual_v1/ROOT_REVIEW.json)；[C01 Root review](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/research/ndu_completion_20261219/generation_worker_observed_path_20261222/borrow_hostdeps_probe_v1/actual_v1/ROOT_REVIEW.json)；[remaining33 / 覆盖表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d894c038cc23d6c2f4d846d7ba745d019aafa8fd/research/ndu_completion_20261219/generation_worker_observed_path_20261222/remaining33_v1/actual_v1/ROOT_REVIEW.json)。

research head 已包含 Native opt-in production `5a8dee9a70c7f89417c3f43ba32df7a4c0580755`、tests `6efb4a68b939c2ad66ccb7f586913537e7e8e3bc`、support `f92427d8d1c5a35cc29164b938b79d762bea822b` 的后继内容；相关正常路径和最终 blob 在库存中逐项核出。**Native35 和 GoldenRust2 在此固定比较时点均未实际通过。** 本批也未把仅取回的测试文件计为全文审阅。

## 7. 最小实施顺序与验收点

1. **先合流现有正确性修复。** 从 research 选取 Agentd 私有可行集消费、NDU 无条件配置验证、worker aggregate RAM 及原回归。每项与当前 main 父逐字 join，保留 main 联合 Bellman 与共享 Neuron/Cell；不以整 crate 覆盖替代合并，不重复写已经存在的门。
2. **按完整依赖合流生成接口。** `hepta-ndu/generation_*`、worker 的 generation/encoder/Cell/Native 模块，及 `hepta-infer-core/native_ndu_evidence.rs`、原 journal/control、Cargo/export/test 附着须成组。只有 worker 新文件不足以编译或保留 effect 前顺序。156 路径差表只是可核库存，不意味着 156 项都应一次合并。
3. **在原 Native opt-in 上装配一个真实 producer。** 固定 Cell scope、编码器/数值模型、当前输入/资源、action catalog 与完整 g/c 来源；从原 CLI 或已有 host 调用现成 with-provider/with-continuation 方法。缺完整 future model 时显式拒绝，不用单步 head 或 mask 补值。验收应覆盖同一原 journal 的 Admission→claim/dispatch→fresh FinalUse→enter/abort，以及仅实际 output 更新状态。
4. **联合 Bellman 接原 MP1 的一个受限 profile。** 直接落实 main 已有 INTEGRATION 文档的 state/action/modality/Emit 映射，计入候选估值、真实 refinement、decoder 的完整工作与费用，缺支持整次拒绝。先单一固定 profile 和真实 trajectory；不要把同一个 continuation 在净 reward 和未来项中重复计入。
5. **分别补部署证据。** 正常分支音频桥、Native35、GoldenRust2、具体 HIA 后端和真实多模态权重各按自身范围验证。训练域 digits 表、有限列 LP 或 shared-TI 新候选均不能充当这些部署的通过记录。shared-TI 49 件源码交付索引 `d985a09b821a6dd33ce27f25f48226ef914809a0` 继续冻结，本批没有运行其 9 候选或改计划。

这批没有再提交生产补丁：主要修复在 research 已存在，而 main 新增联合 Bellman 接线需要真实 producer 输入。新增一个平行 owner 或仅添加 family/flag 会掩盖缺边，不能完成上述验收。
