# 主分支、研究分支与真实多模态接线刷新

## 结论与审阅边界

当前 main 固定为 `c85ff8b89a7111f5deb37e0c42434ab78dac2026`，根树 `83d6fe615215f8d2b1b6b0edc34e96d89c1634ad`，首末 ref 观察一致。它与此前本代理四模态审阅所用 main 相同，未发现本轮读取期间有主分支代码替换当前固定依赖。相对更早的全仓审计，main 已新增可复用的联合经验转移律、固定 continuation 的熵型 backup 和完整 action table；不能再把这些列为尚无代码。

仍缺少的是把真实媒体编码、具有充分状态的联合控制、实际 decoder 完成与训练目标接成同一条有可核收益及费用的链。现有 moment 参考是完整有限策略列上的 root 混合与期望物理成本；main 的逐动作 F64 值、MP1 的逐路径预算、研究分支的完成 owner 分属不同合同，不能直接相互代填。

本次完整获取 main 的路径和 Git 对象库存，全文读取 44 份固定 Git 文本共 447,633 B，另复读 3 份本地 moment 源／协议共 16,242 B。44 份中 main 34 份、研究快照 9 份、merge-base BUILD 1 份。没有执行 H、模型、训练、LP、AST、SMT、import、Git 写入、provider 请求。目录完整不代表 18,326 个 blob 都经语义审查；逐文件身份见 READ_IDENTITIES.json，未覆盖的变更代码见 CHANGED_CODE_REVIEW_SCOPE.json。

## 一、完整库存与准确比较基线

| 比较对象 | 固定身份 | 本次独立库存／差异 |
|---|---|---|
| 当前 main | c85ff8b89a7111f5deb37e0c42434ab78dac2026 | 20,794 entries；18,326 blobs；2,468 trees；无 gitlink |
| 最初全仓审计 | dd25ea192c1be82044066706d38d894f74865ee6 | 14,307 entries；12,636 blobs；当前比它新增 5,698、修改 65、删除 8 个 blob 路径 |
| 后来的公开审计 | 17568f4011b1947a3731dbc764689244b6ef0ac5 | 20,781 entries；18,322 blobs；当前比它新增 59、修改 483、删除 55 个 blob 路径 |
| 本代理此前四模态源码审计 | 同一 c85ff8b8 | 当前 main 差异为零 |

最初基线来自本次全文复读的 [原全仓审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d05c133417907cb23a60fc664524e5ab827b0d5/research/ndu_completion_20261219/repository_review_20261220/AUDIT_ZH.md)；第二个基线来自 [已发表 SCOPE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/experiments/multimodal_output_portfolio/native_joint_20261223/SCOPE.json)。后者文件内日期为 2026-12-23，本报告保留该来源字面值，不把它当作本次用户时区日期或新的实际运行日期。

库存采用根层非递归查询和全部 23 个顶层子树的递归查询，24 个成功响应均 `truncated=false`。四个 TREE 分片合起来是完整库存。初始整根递归请求发生 transport 失败，之后以完整分片闭合；未把失败响应或 Git compare 的 300 个 filename 当作全树。历史删除／撤回材料仅读取路径、大小、mode、blob 身份，没有取回正文。

从 dd25 基线看，变更分别为：codex-rs 7 新增／18 修改；experiments 52 新增；research 4,935 新增；tools 704 新增；evidence、qualification、scratch 另有 55 条修改／删除。docs 子树逐字身份未变。该统计说明增量位置，不说明所有新增研究或工具已经审过。完整 5,771 条记录保存于 FROM_DD25 四分片。

## 二、当前开发路线与训练／推理入口

[总开发计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/docs/DEVELOPMENT.md)、[并行开发规则](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/docs/readiness/PARALLEL_DEVELOPMENT.md) 和 [来源规则](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/docs/readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)仍将共享 backbone、任务 heads、显式 owner、阶段资格和实际运行证据分开。文档里的规划并不构成 production 模型已训练或已部署的证据；CURRENT.json 所含历史基线也不能替代实际 main ref。

| 已全文读取的入口 | 实际实现 | 对原目标的限制 |
|---|---|---|
| hepta-neuron/shared_encoder.rs：SharedEncoderDriver::encode、SharedEncoderOwnerV1::encode_for_cells | 一次 driver 调用后的不可变特征共享；Q24 特征与 encoder 身份 | 最多 4,096 特征；原始媒体 encoder 与跨模态充分状态由外部具体 driver 提供 |
| hepta-neuron/multimodal_stem.rs | 对已提供的数值特征做固定 Q24 affine 投影、slot／missing mask 合成 | 不是 raw text/image/audio/video tokenizer；截断 Q24 算术不是本轮 binary64 图的无误差替代 |
| model_worker_stem_v4.rs：FrozenQ24ProjectionStemV4::encode_and_read | 一次冻结 CPU affine 编码和既有 head 读取；单请求有 2M MAC 等明确帽 | 宽度最多 512、行数最多 256；保存 tokenizer/preprocessor digest 不代表该代码执行真实媒体预处理；authority 为 DENY_ALL |
| neuron/head_learning_contract.rs：HeadStatisticsV1::from_rows／merge_exact／merge_permuted | 冻结来源下的精确 Q48 Gram/RHS、prior 一次合并与分片顺序一致性 | 是训练充分统计量合同，没有在此实现共享 backbone 的梯度优化或全模态 NDU 训练 |
| bellman/lib.rs：train、build_targets | train 直接复用已有 target 构造，继续依赖外给 continuation | “train” 名字不证明有学习出的策略／world model 参数优化器 |
| qualification/memory-cell-v6/v6/encoder.py：MiniLMEncoder.encode | 真实 ONNX/tokenizers、batch=1、384 维 masked-mean/L2 文本表示 | 已有可调用 encoder；是路由表征，不是自由文本生成 decoder |
| qualification/memory-cell-v6/train_router.py | train／selection 分离、classifier fit/calibration、保存重载 | 有真实训练脚本，但本次未执行；不能外推为共享四模态生成器训练成功 |
| hepta-control-plane/planner_ndu.rs：evaluate_prepared_plan_with_ndu | 将已准备候选、policy、owner contribution 接入现有 NDU 评分 | 属于建议性计划选择，不是 completion-aware joint moment 生成控制 |

对应全文源码：[shared_encoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-neuron/src/shared_encoder.rs)、[multimodal_stem](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-neuron/src/multimodal_stem.rs)、[worker stem](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-infer-worker-host/src/model_worker_stem_v4.rs)、[head statistics](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-neuron/src/head_learning_contract.rs)、[Bellman exports/train](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-bellman-operator/src/lib.rs)、[router training](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/qualification/memory-cell-v6/train_router.py)、[planner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-control-plane/src/planner_ndu.rs)。

Neuron 实际执行接口已有相当部分：[infer_cell_with_clock](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-neuron/src/cell_inference.rs)在接触 host 前准入，保留排队／失败成本；[Cell sequence bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)使用既有 Assigned owner 和 WAL，先登记 pending，再 dispatch，恢复只做 readback；未知结果不自动重放。[propose_cell_update](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-neuron/src/cell_update.rs)构造受 trainable mask、代次和预算约束的不可变候选，并不就地 adopt。应复用这些 owner 接缝，不能为了新实验再引入一个同职责执行器。

## 三、联合律、完成控制和费用现在分别在哪

| 固定源码 | 已有能力 | 仍需接线／不得混淆 |
|---|---|---|
| main joint_world_model.rs：fit_joint_transition_model、predict_joint_transition | 保留 outcome 与 successor 的成对经验计数及每样本来源；缺 state/action pair 拒绝 | synthetic／DENY_ALL；没有通用 duration、first-passage、reset、innovation 或真实 backbone 产生的联合样本合同 |
| main dataset_bound.rs：fit_joint_transition_model_verified_v1 | 对既有 frozen dataset receipt 做 evidence membership 核验 | 成员身份不是质量、奖励、成本语义真实性证明 |
| main joint_entropic.rs：evaluate_joint_entropic_controlled_v1 | 固定正 eta、固定 continuation、成对原子上的稳定 F64 entropic backup | numerical_error_bound 和 population_error_bound 均 None；不是 certified moment 区间或全局 NDU 最优解 |
| main joint_action_table.rs：evaluate_joint_action_table_controlled_v1 | 完整有序 action 集、同一 state/model/target、最多 64 actions；累计结构工作先预约 | 3×原子数不等于 MAC；不做 decoder dispatch，不替调用者承担跨请求预算 |
| main modality_portfolio.rs／protocol | MP1 状态、完整合法菜单、选择和反馈；费用先扣，Emit 保留完整 decoder 储备 | 外部提供 F64 value；没有自行训练／计算 completion 价值，也没有四模态 backend |
| 研究 generation_completion.rs／generation_execution.rs | 有限完成模型、非法 Emit 拒绝、全部正概率后继可完成、有限深度／费用；begin→observe→stop | 仍需完整真实状态、边成本、产物 validator 和实际执行 owner；不直接实现媒体 |
| 独立 Final Native V3 joint_portfolio.rs | JointPortfolioHostV1::decide／confirm 已把 joint table、owner 菜单和真实反馈相接 | 固定 ca4bf923；不在上述 main 或 completion 研究分支当前 codex-rs 树内，且不 dispatch／认证 codec |

源码：[joint law](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-bellman-operator/src/joint_world_model.rs)、[dataset admission](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-bellman-operator/src/dataset_bound.rs)、[entropic target](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-bellman-operator/src/joint_entropic.rs)、[action table](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-bellman-operator/src/joint_action_table.rs)、[MP1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-ndu/src/modality_portfolio.rs)、[completion](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d05c133417907cb23a60fc664524e5ab827b0d5/codex-rs/hepta-ndu/src/generation_completion.rs)、[execution](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d05c133417907cb23a60fc664524e5ab827b0d5/codex-rs/hepta-ndu/src/generation_execution.rs)。Final Native V3 的 [JointPortfolioHostV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-agentd/src/joint_portfolio.rs)本次只复用先前独立审阅，未重新读全件或运行。

MP1 现行注册数为总额 351,232、初态 3,584、每次 refine 8,704、最多两次 refine；text/audio/image/video decoder 依次 6,656／69,632／53,248／200,704，总计 330,240。它们是该 profile 的注册成本合同，不是这次刷新测得的 CPU/GPU/MAC。未选 latent 不变、phase/version/joint digest、四个最终产物都非零等门应保留。共享 Dream 非因果 canvas 可能同时改多模态状态，不能直接假冒成 MP1 的单 latent refinement。

E64 顺序 text/image/audio/video 与 MP1 text/audio/image/video 不同。接线必须按名称映射，不能按数组位置；完整 state ID 还须覆盖 phase、预算、版本、合法后继及充分历史。一次 encoder output 或 joint_digest 本身不能证明 Markov 充分性。停止／reset 应继续走既有终态、新 session 或明确完成图转移，不能把“清零预算／历史”当作免费动作。

## 四、四种媒体的具体可复用点

下表复用已全文读过的 [固定四模态接口审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d05c133417907cb23a60fc664524e5ab827b0d5/research/ndu_completion_20261219/omni_joint_interface_20261222/source_v1/AUDIT_ZH.md)及 [Dream 窄补丁说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d05c133417907cb23a60fc664524e5ab827b0d5/research/ndu_completion_20261219/omni_joint_interface_20261222/source_v1/NEXT_PATCH_ZH.md)；本刷新没有重新下载模型、媒体、撤回文件或官方大源码。这里的“源存在”与“本轮实际推理完成”分开。

| 模态 | 源中已有入口／出口 | 最小剩余接点与验收 |
|---|---|---|
| 文字 | MiniLMEncoder；Omni Dream 的 embed_tokens、DreamGenerationMixin._sample、tokenizer.decode | 将已经发表的 45 行 Dream 初态提取候选与正常真实 checkpoint 准入相接；同 token/input 身份、原 no_grad／sampler／RNG／mask／position／缓存顺序，且完成产物非空、无未解 mask |
| 图像 | image_processor.py::process_images_with_subpatch→MagVITV2Tokenizer.encode；S2SInference.run_infer→decode_code→PNG | 复用现有离散 image token 路线；固定训练 checkpoint 对应 codec/preprocess 身份及完整解码。已知旧 add_image_input_contiguous 的参数／返回签名不相符，不能直接调用 |
| 声音 | prepare PCM/fbank→AudioEncoder／SenseVoiceSmall.inference_encode→ResamplerProjector→Dream audio_indices；SenseVoiceGLM4VoiceTokenizer.decode→AudioDecoder.token2wav | 接已保存 audio_text_request.run_audio_text 的源合同及正常 runtime；输入声学 encoder、离散 VQ、flow/HiFT 输出各有不同来源，不能用一个通过记录代替整链 |
| 视频 | 固定 Omni 源有 VID token／decord 引入；另有 E64 公开 encoder 汇总 | 所读固定 run_infer 无 frames/PTS，缺可核视频输出时序／容器完成入口。需先定义已有帧 encoder 之上的有序帧／音轨／跨帧状态、最终 container validator，不能把单帧图像当视频完成 |

官方固定 image_processor.py 的已知签名问题来自原 c4f4625f84197a72d556ea00f10e5b2775524252；它缺 model_path 和 image_resolution，并期待不符的返回形状。Dream 候选补丁则已经由 Root 独立字节应用并发表 5f93d32571232eb97000080264f0d1d8ca53f2ad；这仅是已保存工作记录，不在本刷新新增一个模型运行结论。

具体来源：[官方模态来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31ef028e31b828d6987b38128baf22d85ead1fb9/research/ndu_completion_20261219/omni_modality_interface_20261222/v1/MODALITY_CAPABILITY_AUDIT_ZH.md)、[codec 边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31ef028e31b828d6987b38128baf22d85ead1fb9/research/ndu_completion_20261219/omni_real_audio_text_adapter_20261222/v1/source/CODEC_FINDINGS_ZH.md)。Dream 长序列×3,584 维 embedding 也不能截断／展平后冒充最多 4,096 特征的共享 owner 或 512 宽 worker profile。

## 五、哪些实际证据已存在，哪些仍只是源

main 新增的 [完整 scoped test log](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/experiments/multimodal_output_portfolio/native_joint_20261223/verification/stage4_test.log)记录 65 项通过；本次全文读了该日志，没有重跑。SCOPE 明确 tests 先于 clippy fix 和 format，之后未重跑；没有 full workspace 或 GitHub Actions 全绿声明。这是联合原子／backup／完整 action table 的有限资格证据，不是自然四模态生成。

[机制实验报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/experiments/multimodal_output_portfolio/native_joint_20261223/cloud/RESULTS.md)与 [独立重折叠摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/experiments/multimodal_output_portfolio/native_joint_20261223/independent/full_local_fallback_audit/audit_summary.json)确实保存一阶段、四原子、eta=1、STOP=-0.2 的本地合成实验：335,872 计数行、57,098,240 抽样转移；独立 checker 摘要列 171,712 数值比较。只读报告不等于本次重读其完整 archive；同 seed 的预运行也没有被算作独立重复。其云失败／取消未确认记录与本轮 qiqian 任务是不同历史，不能混并。

SCOPE 另列 E64 的公开汇总：16 contexts、4 modalities、64 次 encoder forward、[16,4,768] bank，无训练或语义质量增益声明。本次只读公开汇总，没有取回私有媒体或原私有 archive。因此“从无视频 encoder”不成立，“已有视频生成/NDU 成功”同样不成立。

本研究线当前应保持下列证据层级；这是复用本代理此前已封审阅及 Root 实际终态消息，本刷新没有重新读取全部原始数组：

| 已有工作 | 可据此陈述 | 尚不能据此陈述 |
|---|---|---|
| pure-interior stdlib word H 1a2a9ce605a-d253-20178，66 原件／57 API | 三份 alpha0 参考独立检查与 24 binary64 word 槽已保存通过；RESULT SHA c05a5a07d44b3a359b715b3e67e9d1a6d2df27b2cc28d95ce463157f0ec99d22 | 真实 pixel／MAC 或外部分布已改善 |
| 之前 robust96 实际端点、保存误差分解 | 有实际 mean 五门接受与完整保存诊断；所有负项留存 | 不能把较早 mixed96 的 epsilon 鲁棒 pixel／MAC 失败移给新的纯内点，也不能据参考正性免掉新物理端点 |
| 暴露过的 USPS 2007 固定复测 | 旧三个固定候选只有 MAC 门通过，root／quality／pixel 未过 | 新 holdout、可用作选候选／调阈值的未见测试集 |
| baseline cache 有限资格 115 项与新 NPZ/CE 保存诊断 | 源码合同与明确的新计算阶段各有证据 | 原 staged 数值 TRACE 缺失仍未恢复；新保存值诊断不放行旧历史 16-trial 对照 |
| HIA word／affine 有限实际证据 | 固定字／有限 affine、恢复和条件化 refinement 片段有具体实际记录 | 完整多模态 transformer、codec、GPU backend 或全 tensor 推理已部署 |
| protected-reference 108 项资格；正常 cloud bind 曾 AUTH_KEYRING_LOCKED | 新来源门有限资格通过，正常路径的真实阻断保留 | 真实完整 GPU checkpoint 请求已成功，或旧 5e UNKNOWN 已停止 |
| runtime C4／D3／最终纯内点 assembly | Root 已报告 C4 H0；最终 assembly 的源码独审已闭合 | 本刷新没有独立读取 C4 全实际输出，也没有收到足以代写 D3／新端点最终通过的全部实际证据 |

最终纯内点后继的确切批准源是 endpoint_assembly_review_v1（MF 3e1a7e74442f9002c9ec1131ba9897c7e3218fde9946d5172a448b83bd2ca1fc）。原 24 historical mappings、22 字节复用、2 explicit epoch、8 strict mappings 和 61 项旧资格复用范围必须保持；新 runtime 身份不能通过 monkeypatch 原门冒充旧 epoch。完成 assembler、metadata、同源有限 state cases、publication/prelaunch 后，才由 Root 在固定 24 槽与原五门下跑实际端点。

## 六、最小 moment 接线补丁应落在哪里

本次复读 `ndu-entropic-physical-budget-reference-282018167c22-v1/exact_budget.py` 的 `solve(columns,b,w)`／`verify(columns,b,result,w)`。它在最多 8 个完整有限策略列 (id,m,c) 上解 min Σx·m，约束 Σx·c≤b、Σx=1、x≥0；用单列／跨预算双列顶点与独立对偶验证。输入是有来源的正精确有理 moment 和物理期望成本，单输入 128-bit、返回 4,096-bit、50,000 操作帽。其意义不是逐 action 的 CE 分数排序，也不是共享神经参数可任意按节点拼接的证明。

**建议的一处新窄补丁**：在已有 joint-model／completion 调用者边界增加只读“完整策略列导出”适配件，并直接喂既有 moment 参考与独立 verifier；不要修改 MP1 费用或再造 owner。下列是待实现输出合同，不声称仓库已存在该新 API：

| 必须导出的字段 | 既有可复用来源 | 拒绝条件 |
|---|---|---|
| policy_id、完整动作图、source/model/target/context/eta 身份 | completion frozen model；JointWorldModelPredictionV1 原始 paired counts／sources | 只有单步 action value、缺动作／叶／continuation／终态 |
| 同一上下文混合下 root moment 及误差状态 | 完整叶 reward 和同一物理 joint law；本轮保存 moment 区间 | 用平均 conditional CE、F64 value 逆 exp、边缘独立拼接替代完整 root moment |
| 每列物理期望成本与逐路径预算可行标志 | 原完整叶／边 MAC 与完成 owner 的费用储备 | 用 tilted_weights 计物理成本，或以期望成本≤B 推出每路径合法 |
| 可实现政策／参数身份及 decoder 完成记录 | 既有 policy/snapshot owner、GenerationExecutionSession、各 decoder validator | 各节点任意拼接共享参数、只保 latent 摘要、产物尚未完成 |
| 数值 profile | 原精确 Fraction 参考；或另行明确且验证的区间扩展 | 把当前 160-bit 区间 silent-cast 成 128-bit 精确输入，或把 F64 无误差界标成 certified |

先用已经声明为精确有理的有限 profile 验证这一个适配件：全列 identity 相同、完整 paired law、固定 uniform/context 权重、独立 primal/dual 同值、物理成本与 owner 完成预算各自一致，并保留不可行／未决／缺证状态。真实 160-bit 保存 moments 需要明确的区间消费合同及其有限资格；应保留原字值，不通过截断到旧帽“兼容”。main 的 `JointEntropicEstimateV1`当前只有 F64 value／tilted weights 和空误差界，不能在无新证据时直接充当上述 exact column。

其后真实端点仍用原 root CE 严格增加、quality 不降、pixel 不增、actual path MAC 不增、quarter-Armijo 五门；24 槽按原 k 顺序 first-feasible，未计算 CE 标为 not_evaluated，未决／首错不能写成拒绝已证明。缓存节约的是评价工作，不能重写物理路径成本。固定 epsilon 顶点诊断使用同一上下文权重，不把根风险抵消比例与预算对偶比例相乘。

这条导出补丁先闭合一个可审数据缝隙；它不建立 population 误差、全局可实现策略最优性、一般含 Z 的 driver 比较或连续 HJB。main 源内的空 numerical/population bounds 必须保持为空，直到有对应证明／数据。

## 七、分支集成的真实差异与应保留的门

研究文本固定在 `3d05c133417907cb23a60fc664524e5ab827b0d5` 读取。封存前研究分支已前进到 `043c775268a2afc597624c1bd35580b4c3b225f1`，根树 `741e1457fe87a188ec5978274850bd0d84e64e5f`；三次观察的 codex-rs 子树均为 `632592bf531bcc323710151efef6bbdbefa63db6`，只 research 顶层子树变化。没有声称最新全部研究产物已全文审过。

main→初始研究 compare 显示 diverged、ahead 1,834／behind 663、merge-base `a7c6c37848ffaddba8f4addd808c4a97945b3975`。文件差异采用三个完整 codex-rs 树计算，未依赖 compare 的截断文件列表：共有 132 个变更路径，main 46、research 87，双侧都改的唯一代码路径是 `codex-rs/hepta-infer-worker-host/BUILD.bazel`。

该 BUILD 三版已全文读：main 增加 cell_sequence_input_v1.rs 和 cell_sequence_reader_v1.rs 的 compile_data；研究增加 `integration_test_use_workspace_launcher = True`。文本上可保留两侧，尚未做 merge 或构建，所以本报告不宣称“无 Git 冲突／集成测试通过”。

其余重要的是语义集成而非同文件冲突：main 的 joint_* 三模块、Cell sequence bridge、staged population、taskflow／lease／mutation 校验需要与研究 completion／execution 和 Native owner 的状态／来源保持一致。main 最新 `parameter_mutation_policy_v1.rs`还拒绝倒置 delta 区间；不能以旧研究整目录覆盖而丢掉此门。该源已全文读，其他 taskflow／lease 变更本次只列库存，未扩大为已审语义。

Final Native V3 的 ca4bf923 是另一固定树，不能把本轮两树差异表当作它已合入。隐私撤回的 main 变更也不能用历史研究整分支恢复。应做明确文件／blob 映射和小范围适配，保留原 unknown、owner、publication、epoch 与错误记录；真实整合后再在新固定源跑必要有限资格，现有旧资格不自动认证新组合。

## 八、交付与本次限制

INDEX.json 保存完整库存来源、三个基线、末次分支观察和失败读尝试；inventory_v1 四分片保存全部 main 路径；changes_v1 保存完整早期／近期差异及三方代码映射；READ_IDENTITIES.json 列本次全文文件与固定 blob／SHA。大型 JSON 分片均由本地文件工具全字节 SHA 回读，未把源码数或文件数当作运行资格。

没有读取任何凭据、.hepta 控制载荷、无关个人内容、撤回媒体或旧私有 archive。没有安装或执行候选，也没有移动 main／研究 ref。当前可行动的下一步是继续 Root 已批准的纯内点新 epoch 端点闭合，并实现上述完整策略列适配；自然四模态 decoder／checkpoint／充分状态／真实质量证据须按各自具体入口闭合，不能由有限合成实验或正参考裕量替代。
