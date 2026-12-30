# 普通请求到 Cell 学习的真实装配复核（2026-12-30）

## 固定来源与结论

复核主线 `db55ef2e792dd03a86b890ce6ad3e177fbaa083f`（tree `cc779099932e1876904c7bec33ed4d3580233805`）及研究后继 `a7bf2770d411519e27cfed52315d004a93b1d4e1`（tree `a6ac4efaa4d6ed2d9c5da8299cd07c0ebf4daec0`）。相对先前主线 `82165fa95b6b703256419d9e8ec070bcde0c8c90` 新增 98 commits。GitHub compare 只列前 300 files；另读取两端完整顶层 Git tree（均未截断），确认唯一变化节点是 research；其唯一变化子树为 ndu_portfolio_continuation_20261229。codex-rs 仍为 `899b9ba2c526fecd19c99c462736d79f7cbf3166`。

main/config/runtime/state、intelligence ingress/product/runner、intuition policy、Agentd neuron runtime，以及 neuron inference_control/runtime_types/memory_model 已逐 blob 核对，与研究后继相同。来源到期修正和 CellUpdate 泛型差异单独保留，没有外推整个研究分支已经集成主线。

有限 ridge 求解器和真实 artifact owner 接口已有实现；普通请求自动触发训练、独立评估、选择并在下一请求使用新权重，仍缺实际 owner 装配和有语义的接纳关系。填充 digest、模拟 evaluator 或另加转发 trait 不能消除这些缺口。

## 已有实现和准确缺口

以下路径相对 codex-rs。

| 边界 | 已有实现 | 缺少的接线 |
| --- | --- | --- |
| Ordinary ObjectiveStart | hepta-agentd/src/state.rs::start_canonical_intelligence 在持久 RunStart 校验后调用 provider.build；config.rs::with_intelligence_invocation_provider 是现有 seam | 默认 provider 为 None。仓内未找到具体 AgentdIntelligenceInvocationProviderV1 实现或 setter 产品调用；main.rs 只安装 authority runner，不能从请求自报七 owner 输入 |
| Neuron 长期 owner | neuron_runtime.rs::AgentdNeuronOwner 持有 runtime 与 NeuronInferenceControlPort；tick 使用既有 receipt adapter | 文件明确不自动进入 daemon startup；本次全仓搜索未找到产品实例化。MemoryCellModelPortV1 有真实数值执行，但 example/测试使用不等于普通后端已安装 |
| 受控 feature 执行 | hepta-infer-worker-host/src/neuron_feature_control_v2.rs::run_authorized_feature_v2 使用 DurableInferenceControl、SignedFinalUseGrant、worker WAL 和完整数值 receipt journal；sequence_reader_provider_v1.rs::run_authorized 有真实 CPU Reader consumer | 已有执行器不能写成不存在。其 sequence/head/runtime 合同不等于 CellHead ridge payload；不能跳过 source principal/purpose、Cell/Circuit lease、scope/NDU、grant 或到期检查去直调数值函数 |
| 已授权终端轨迹 | shared_terminal_runtime.rs::SharedTerminalRuntimeBootstrapV1 接受 Memory Replay host、与 intuition policy 相同的单 writer LearningSink 和真实 artifact owner；typed requests 包含 capture、freeze、TrainBound、Publish、Load、Predict | 训练为 terminal/tabular profile。setter 调用在测试及测试 driver host，尚无默认 CLI bootstrap；该路径不会自动产生 action-head 的 feature/action/parameter 语义声明 |
| Cell ridge 数据 | hepta-neuron/src/trajectory_head.rs 绑定精确 label/action map、projection、encoder request 与 occurrence；CellHeadRidgeUpdatePortV1 生成真实不可变 payload | TrajectorySourceV1、mapping、projection、semantic owner digest 是声明，不是 Replay 凭据。需要实际 source owner 当前状态、同语义 head/bundle/row 映射与可验证 dataset receipt |
| 独立评估 | intelligence_product.rs::evaluate_candidate 要求与选中 candidate 相符的 signed evaluation session；runner::with_evaluation_trust 接受宿主已认证 trust | runner 默认 evaluation_trust=None；配置调用仅见测试。普通 CLI 尚未安装该 trust/session 产生方；capture succeeded、自报成功或拟合损失不能替代独立评估 |
| 发布与读取 | cell_head_publication.rs::prepare_update 保留完整 request binding；实际 owner 提交 CURRENT/ACK，冷加载与每次预测重验 owner/withdrawal | CellHeadPublicationSourceV1 的两个 digest 不是凭据；宿主仍须认证外部 source/semantic permission 和独立评估。artifact CURRENT 不是模型选择或 FinalUse |
| 下一普通请求 | runtime/config 已有 encoder/head/weights/generation pins | 尚未找到把独立评估选定的新 CellHead 安装到下一 ordinary invocation 的 active owner；不能在原 generation/journal 下隐式替换 head，或把 registry 最新文件当成已选模型 |

## 最窄的后续实际接线

应由现有受控 owner 队列读取当前 Memory Replay 许可和已签名 Decision/source 关系，使用同一持久 LearningSink 的 dataset receipt。真实语义 owner 再解析获准的 encoder/projection/action-row 合同，进入有限 ridge port。exact payload、完整 request binding、dataset 和数值合同进入独立 evaluator 的真实任务，然后才交给已有 artifact publication。active model owner 必须在合法 generation 边界安装经选择的版本，下一请求通过实际 feature execution owner 消费；每次使用继续重验当前权限和来源状态。

该顺序复用已有 writer、artifact owner、FinalUse worker 和 registry，不创建第二账本、空 provider、测试签名者或隐含奖励。目前至少缺三项真实资源：action-head semantic/source resolver；普通路径已配置的独立 evaluator/session；普通请求 active-head adoption owner。本次未拿夹具替代它们，也未新增仅有 unit caller 的转发模块改写完成状态。

## 验证边界

固定 e9920642b2f2acb6fed9d1dcb1d0e13771635294 在完整原生 workspace 执行 just test -p codex-hepta-neuron，416/416 通过、0 skipped；命令总时长 143.046 秒，nextest 测试时长 12.231 秒。四个 publication targets 随后进入原生编译，本说明不提前声称它们通过。a7bf 的完整 receipt 匹配及 source-window 修正已保存源码，待固定前序队列结束后验证。最终结果以带精确 source SHA 的日志为准；下载/编译成本不计为训练收益。

本说明只审查实际代码装配，不构成多用户模型质量、替代 BP、链上奖励或全部 blocker 已闭合的证据。
