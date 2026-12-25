# 四模态 encoder → 联合初态 → completion-aware NDU → decoder：定点接口审计

本次结论：已有可复用的 encoder、联合经验律、完成感知 owner 和输出 codec 源码，但它们尚未形成已验证的自然四模态训练／推理闭环。最小下一补丁应先暴露现有 Dream 的实际联合输入 embedding，保留原调用图，再由现有控制与执行 owner 消费；不要重新写一个生成器或把四个特征摘要当作完整状态。

## 1. 快照与证据边界

- 主干固定 c85ff8b89a7111f5deb37e0c42434ab78dac2026；研究分支观察固定 31ef028e31b828d6987b38128baf22d85ead1fb9；Final Native V3 独立固定 ca4bf923d0be4ce3679f4a067134b1d0a81513c3。三者不混成一棵已经部署的代码树。
- 本次只读已有代码、公开报告与官方已保存源码，生成一个未应用的源差分。没有 H process、模型、Rust tests、Python import／AST、媒体解码、provider 或 Git 写入。
- 自然 E64 的现有主干报告记录 16 个上下文、64 个真实 encoder forward、16×4×768 bank。本次只采用该公开汇总，不恢复已撤回输入、逐样本 bank 或旧私有包，也不给未重新核验的 encoder 实现补造名称。
- 全文件／片段审阅范围及 Git blob、已保存官方源码 SHA 在 SOURCE_BINDINGS.json。不是再次逐行全仓审计；本报告接续原全仓审计并核对下面这些接缝。

## 2. 每个模态当前确实有什么

| 模态 | 实际输入代码／函数 | 已有输出代码／函数 | 当前能成立的证据与最小缺口 |
| --- | --- | --- | --- |
| 文字 | 主干 qualification/memory-cell-v6/v6/encoder.py::MiniLMEncoder.encode：真实 ONNX、逐请求 batch=1、384维 pooled feature；Omni DreamModel.generate 的 embed_tokens 把 token IDs 变成共享初态 embedding | DreamGenerationMixin._sample 返回 token canvas/history，tokenizer.decode 产出文本；研究 audio_text_request.run_audio_text 检查无 mask、无媒体码、非空文本 | MiniLM 用于已执行的有限 memory 路由／关联研究，其负结果保留；它不是 NDU 自由文本生成。Omni 的已核完整加载尝试 ba1f 失败，actual_requests／actual_backbone_forwards 为 null；源可调用不等于该大模型已生成成功。 |
| 图像 | 官方固定 image_processor.py::ImageProcessor.process_images_with_subpatch(path, resolution) → get_image_token → MagVITV2Tokenizer.encode；tools/inference.py::S2SInference.run_infer 将 image_i 码放进 input_ids | 同一 run_infer 调 image_tokenizer.decode_code，save_output 写 PNG | MAGVIT 输入／输出代码存在；prospective 权重 revision/hash 已保存，但没有本检查点训练时恰用该版本的闭合绑定，也无此链的实际解码资格。现有 digits 图像分支与自然图像生成分开记。 |
| 声音 | audio_input.py::prepare 的固定 PCM→resample→fbank；modeling_sensevoice.py::AudioEncoder.forward／SenseVoiceSmall.inference_encode；ResamplerProjector.forward；DreamModel.generate 按 audio_indices 注入 | SenseVoiceGLM4VoiceTokenizer.decode → AudioDecoder.token2wav；save_output 写 22050Hz WAV | 已有完整 SOURCE ONLY 音频→文本适配 run_audio_text，未实际执行该请求。CTC 识别、连续输入 encoder、离散 WhisperVQ、flow/HiFT 输出是不同部件；不能用一个完成记录替代其余部件。 |
| 视频 | 官方 image_processor.py 导入 decord 并登记 VID token，但所读固定 S2SInference.run_infer 只有 audio_path/image_path；固定 Dream.generate 无 frames／PTS 输入。公开 E64 汇总另报告真实视频 encoder forward | 这条固定 Omni 源链没有可核的 video decode／时间轴／容器完成函数 | 不能写成“项目从来没有视频 encoder”；也不能把 E64 特征、单帧图像或 VID token 当成视频输出。需要显式帧时序、音轨、跨帧状态及最终容器 validator。 |

文字代码与结果：[MiniLMEncoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/qualification/memory-cell-v6/v6/encoder.py)、[既有结果及负项](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/qualification/memory-cell-v6/RESULTS.md). Omni 四模态来源与层级：[固定接口审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31ef028e31b828d6987b38128baf22d85ead1fb9/research/ndu_completion_20261219/omni_modality_interface_20261222/v1/MODALITY_CAPABILITY_AUDIT_ZH.md)、[codec 具体来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31ef028e31b828d6987b38128baf22d85ead1fb9/research/ndu_completion_20261219/omni_real_audio_text_adapter_20261222/v1/source/CODEC_FINDINGS_ZH.md)、[音频调用源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31ef028e31b828d6987b38128baf22d85ead1fb9/research/ndu_completion_20261219/omni_real_audio_text_adapter_20261222/v1/source/audio_text_request.py).

### 已确证的视觉 helper 断点

官方固定 c4f4625f84197a72d556ea00f10e5b2775524252 的 image_processor.py::add_image_input_contiguous 不能直接接入当前路径：它构造 ImageProcessor 时漏必需 model_path；随后调用 process_images_with_subpatch 时漏 image_resolution，并期望该方法当前不返回的二元结果。此为静态签名矛盾，不是一次实际运行失败。对应原件 12,504 B，SHA256 52b95f780bc07997e351e6d1959eca24475d6365de84fba2a63858d62dff8b2c。

正确可复用的现有视觉入口是上述离散 image token 分支。Dream.generate 的 **kwargs 不代表实现了任意 images/pixel_values 参数：所读函数显式拒绝 inputs_embeds，由自身构造 embedding，再把它交给 diffusion_generate。即使修掉旧 helper 的 Python 参数错误，也没有完成 Dream 的连续视觉接口。

## 3. 共有链路与真实接缝

| 阶段 | 已有精确入口 | 已实现职责 | 尚未接通的实际接口 |
| --- | --- | --- | --- |
| 模态特征汇合 | hepta-neuron/src/multimodal_stem.rs::MultimodalStemProjectionV1::project | 有界 Q24 affine、固定模态顺序、缺失零槽及 mask、源／generation 摘要 | 输入已经是 features_q24；不读取自然音视频，也没有自动学习到完整生成状态的映射。 |
| 共享编码与 Cell | shared_encoder.rs::SharedEncoderDriver::encode、SharedEncoderOwnerV1::encode_for_cells；cell_types.rs::CellInputEncoderV1::encode | 每请求一次实际 driver 调用；不可变特征扇出；Cell 有显式 admit/commit/reconcile | 外部具体 driver、原始媒体对齐和训练出来的 adapter 仍须提供。共享特征上限4096；当前 worker neuron-feature 路径上限512，不能直接塞入长序列×3584的 Dream embedding。 |
| 联合律 | hepta-bellman-operator/src/joint_world_model.rs::fit_joint_transition_model／predict_joint_transition | 保留同一观测的 outcome、next_state、计数和来源；不是边际独立积 | 没有自动从自然生成器收集、标注、校准各合法动作后的共同结果和后继。 |
| continuation／候选表 | joint_entropic.rs::FrozenJointEntropicTargetV1::new／evaluate_joint_entropic_controlled_v1；joint_action_table.rs::evaluate_joint_action_table_controlled_v1 | 冻结目标下 E[exp(-eta·(net_reward+V(next)))] 的经验 backup；同 model/state/target 的完整动作表；3ΣN 结构预算 | 是有限经验估计，数值／总体误差界仍未自动提供；3N 不是物理 MAC、总 CPU 或所有证明工作的上界。 |
| 完成感知控制 | 研究 generation_completion.rs::solve_generation_completion_v1；generation_execution.rs::GenerationExecutionSessionV1::{plan,begin,observe_refinement,observe_emission,stop} | emission=None 禁止 Emit；有限支持中每个正概率后继都须有可达完成路径；begin 前计划、收费后等待实际观察；失败／unknown 不续派 | 主干本快照没有这两个模块；该有限 solver 自己不运行 decoder、不认证 completion validator，也不提供一般共享网络全局最优。 |
| MP1 联合 owner | Final Native V3 hepta-agentd/src/joint_portfolio.rs::JointPortfolioHostV1::{decide,confirm} | 完整 owner 合法菜单、统一 state/action ID、联合 outcome/successor 匹配、累计3N预约、真实反馈后推进 | 代码已经存在，不能再列成完全待开发。但它明示不 dispatch、不认证媒体；MP1 的固定费用及“未选 latent 不变”合同不能原样套到共享非因果 Dream canvas。 |
| 物理 worker | 主干 hepta-infer-worker-host/src/model_worker.rs::InferenceWorker::run／ModelDriver::run | 模型／payload／reservation 绑定、实际 terminal status、token和内存、unknown poison | 还需将所选生成动作映射成真实 WorkerRequest，再把完整观测与完成 validator 回填同一个 owner。output_digest 不是媒体质量证明。 |

以上代码：[stem](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-neuron/src/multimodal_stem.rs)、[shared encoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-neuron/src/shared_encoder.rs)、[Cell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-neuron/src/cell_types.rs)、[joint model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-bellman-operator/src/joint_world_model.rs)、[action table](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-bellman-operator/src/joint_action_table.rs)、[completion model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31ef028e31b828d6987b38128baf22d85ead1fb9/codex-rs/hepta-ndu/src/generation_completion.rs)、[execution](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31ef028e31b828d6987b38128baf22d85ead1fb9/codex-rs/hepta-ndu/src/generation_execution.rs)、[Final Native host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-agentd/src/joint_portfolio.rs)、[worker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-infer-worker-host/src/model_worker.rs).

主干 intelligence_product.rs::evaluate_utility 当前仍调用 evaluate_candidates_with_policy，不是上述 generation-completion solver。主干 generation_rollout.rs::evaluate_generation_rollout_v1 接收已完成联合观测并核请求模态集合，不会产生这些观测。故不能用“公共 API 都存在”推成普通 Agentd 请求已走完整链。[实际调用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-agentd/src/intelligence_product.rs) · [rollout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-ndu/src/generation_rollout.rs).

## 4. 初态与控制接线的最小明确合同

现有共享 embedding 是初态的一个分量。外部控制状态至少还要绑定：原输入/顺序/时间与缺失 mask、模型和 tokenizer/codec 版本、共享 canvas、diffusion block/step/time、公开反馈和 completion mask、剩余物理资源、目标／联合律／continuation 版本。缓存及 RNG 的被依赖状态须可重复绑定；策略只能使用当时可观测信息，不能读取未来随机结果。

固定 Dream 生成路径把输入 embedding 交给 diffusion_generate(None, inputs_embeds=...)；_sample 此时创建零 token 前缀。因此返回 canvas 的前缀不能代替原 input_ids 或原输入身份。初始特征也不自动证明 Markov 充分性；若任务依赖被压掉的历史或模态对齐，就必须保留那些状态或证明充分统计量。

模态编号须显式按名字映射：E64公开协议为 text/image/audio/video；MP1 是 text/audio/image/video；rollout mask 是1/2/4/8。不能把数组位置、位值或连续特征宽度默认为同一合同。joint_state_digest 也不能替代 budget/version/phase 的完整 state ID。

物理资源和效用必须分账：net_reward 已含软费用时不能再重复减；硬路径预算仍约束真实物理支持。模型搜索、所有评估候选、共享 backbone、decoder、验证和序列化均有费用；只计算选中分支的逻辑 MAC 不等于本轮评价总算力。对于相关输出，经验律必须保留共同 outcome/next_state，不能将各模态分数先独立平均后拼接。

### 完成／停止不能偷换

一个音频输入→文本输出任务的 requested output 是 text，不要求无意义地生成另外三种文件；全四输出任务则必须真实交付四种已验证载荷。所有 requested modality 的 validator 通过后才允许 terminal Emit；缺失 decoder 或尚有 mask 时 emission=None。费用不足但尚未完成，不是零效用成功停止。

先保留整个 generate 为一个显式宏动作：它消耗一次有限请求的全部实际成本。不得把重复重启 generate 当成原 diffusion 中间状态续算，也不得把一个宏动作伪称四个独立 refine。若要逐步控制 _sample，需另提供完整 step-state 及原调用图等价验证。

## 5. 代码存在与实际产物的证据分层

| 证据 | 实际能支持什么 | 不能外推什么 |
| --- | --- | --- |
| 主干 stage4_test.log：65/65 | 联合经验模型、固定目标与全动作表的既有 crate 资格 | 本次没有重跑；不等于模型／decoder 或完整workspace通过。 |
| E64 主干公开聚合 | 有自然四模态 encoder forward 的历史报告 | 不重取原私有包；不证明 feature→可训练初态→四输出/NDU收益。 |
| 当前训练线与保存NPZ诊断 | 固定 digits 模型、3 seeds、512输入、小参数块候选和完整负项；真实forward/优化工件已存在 | 不是自然四模态大模型。USPS的根CE/quality/pixel失败保留；训练均值微小改善不是跨域成功。 |
| HIA96实际结果 | 21角色119864B隔离模型副本、192字Native加2准入、实际commit及全量restore | 模型forward为0；不能把u64事务速度叫作F64神经训练加速。Root另行核F64能力。 |
| ba1f完整失败包 | 科学child exit1；official_reference_gate处目录门失败，归档完整 | full checkpoint真实推理未成立；actual_requests和backbone_forwards仍null，不能补零。 |
| real_audio_text_adapter | 固定预处理、原声学模型＋投影＋Dream请求的具体源码 | SOURCE ONLY，不能说它已经完成真实音频推理或NDU优化。 |

证据链接：[65原始测试日志](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/experiments/multimodal_output_portfolio/native_joint_20261223/verification/stage4_test.log)、[E64等既有范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/experiments/multimodal_output_portfolio/native_joint_20261223/README_ZH.md)、[V12实际训练／NPZ／HIA边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31ef028e31b828d6987b38128baf22d85ead1fb9/research/ndu_completion_20261219/OUTPUT_PORTFOLIO_PROGRESS_V12_ZH.md)、[ba1f失败原件说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31ef028e31b828d6987b38128baf22d85ead1fb9/research/ndu_completion_20261219/omni_fulltext/ba1f_complete_evidence_v1/REPORT_ZH.md). V12里的CE尚未派发是当时事实；Root此后已派发原H 1a2a82eb6d0-d253-1c94a，本审计未读取其终态。

## 6. 直接可做的下一补丁

交付 INITIAL_ENCODER_SOURCE_ONLY.patch：对已保存 modeling_dream.py 的45行增删，只把原17行编码体提成 encode_generation_initial_v1，再让原generate调用它；继续使用同一 embed/audio/projection/scatter 及原sampler。没有改 frozen 原件，未import、未AST、未运行或发布该补丁。

它让控制接线能在不额外运行 encoder 的情况下取得原始联合输入 embedding，并允许训练调用者显式保留该编码图；旧 generate 的 @no_grad 不变。具体基线 SHA、字节反构检查、后继验收和 owner 接线限制在 NEXT_PATCH_ZH.md。这个补丁只闭合“初始 tensor 无独立入口”，不会自行解决训练目标、充分状态、真实codec、联合律和收益问题。

本报告建议先落实这一最小入口与已有 text／audio→text 受控调用的绑定，再在真实完整checkpoint准入后取得一次可核的输出完成证据。图像使用已存在的离散MAGVIT路线；视频的时间和输出合同需明确之后才进入合法菜单。全模态最优训练仍须保留共享参数可实现性、真实联合律误差以及总费用比较这些原验收项。
