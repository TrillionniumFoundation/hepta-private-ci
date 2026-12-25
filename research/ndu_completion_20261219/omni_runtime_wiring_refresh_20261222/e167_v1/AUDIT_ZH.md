# e167 多模态运行接线定点审计

## 结论与范围

固定基线：e167b8595493fa045abe03a34f76531b1cc6248b。本轮找出并交付两处正常树修复；第三个重点是已有真实媒体调用与生成 owner 的具体接点。没有重写 codec、建立另一控制框架或扩大原科研门。

相关固定文本／结果完整取得30项391,935 B；Root生产接线后另从正常ref全文核5项49,323 B。35个版本化读取对象共441,258 B；model_worker_tests语义只审相关夹具/资源门，composition只看相关符号，READ_IDENTITIES逐项列明。11,659条完整codex子树库存只用于定位和相同blob核验，不代表全树语义审查。

0 H、0 host写、0 import/AST、0 Cargo/模型/decoder/SMT、0 ref写；只创建不可变Git blobs。两份候选各有独立完整source/diff/manifest，未把源审写成实际测试。

## 一、路径／符号与实际职责

以下生产路径均相对 codex-rs；精确blob/SHA在READ_IDENTITIES。

| 路径／符号 | 已有实际代码 | 尚未由该代码建立的连接 |
|---|---|---|
| hepta-neuron/src/shared_encoder.rs：SharedEncoderOwnerV1::encode_for_cells、SharedEncoderDriver::encode | 每请求一次driver调用；核request/generation/encoder/input/feature身份；同一私有Arc特征给多个Cell | 输入和输出均有界Q24特征，不是PCM/RGB/视频解码器；4096特征不能默默承载Dream任意长序列×3584 embedding |
| multimodal_stem.rs::MultimodalStemProjectionV1::project；worker model_worker_stem_v4.rs::FrozenQ24ProjectionStemV4::encode_and_read | 有界Q24 affine、模态/缺失槽、既有头读取。当前blob与先前全文审计相同 | 是已有数值特征的投影；不是raw-media encoder或BF16/F64原图的无损替代 |
| cell_types.rs、cell_binding.rs、cell_inference.rs | 显式snapshot/checkpoint、writer epoch、scope、source frontier、objective/NDU摘要、候选许可和先登记后调用；operation digest绑定完整当前输入/状态 | drive/prediction Q24表示不是共同物理转移概率；Cell不会自行产生自然输出完成值 |
| inference_control.rs::InferenceControlModelPort → worker model_worker.rs::run_neuron_features_receipt | 调用受控feature port、核runtime tuple与输出并给typed receipt；失败/unknown保留 | 与普通ModelDriver::run是不同接口，没有自动将Cell状态投影成生成有限状态索引 |
| hepta-ndu/src/generation_completion.rs::solve_generation_completion_v1 → generation_execution.rs | 有限完成模型、预算/深度、所有正支持后继可完成；plan→begin扣费→observe/stop | utility、law、cost_units、validator由调用者固定提供；不认证实际MAC或通用全模态训练律 |
| worker model_worker_generation.rs::GenerationWorkerSessionV1::{new,execute} | loaded manifest、worker/generation、决策和request绑定；begin后才worker.run；validator的task/output身份核同才推进 | 构造器没有Encoder/Cell receipt。validator须通过artifact store检查实际输出；modeled units不能直接改名为MAC |
| native_generation.rs::run_generation | 已有App Server调用与durable owner、完成控制结合 | V1的Emit仍发生成请求，不是零调用停止 |
| native_generation_exact_candidate.rs::run_generation_exact_candidate；model_worker_local_candidate.rs | V2/local opt-in封存上次成功观察到的确切bytes，Emit不新调用模型；保留source request/revision/principal/model/worker与未知usage | 是真实exact-candidate封存，不是任意摘要即成功；任务validator仍须证明requested media确已完成 |
| hepta-infer-core/src/{native,local}_candidate_completion.rs | 原durable record、原bytes、版本/状态/已释放来源、prepare/commit、只读恢复、不重派 | 当前日志内候选16KiB；自然音视频大载荷不能未经合同塞入或截断，需原artifact owner的固定引用及消费门 |

源码入口：[fixed worker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e167b8595493fa045abe03a34f76531b1cc6248b/codex-rs/hepta-infer-worker-host/src/model_worker_generation.rs)、[Cell binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e167b8595493fa045abe03a34f76531b1cc6248b/codex-rs/hepta-neuron/src/cell_binding.rs)、[exact native completion](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e167b8595493fa045abe03a34f76531b1cc6248b/codex-rs/hepta-infer-worker-host/src/native_generation_exact_candidate.rs)。

此前main c85ff8b8的joint_world_model.rs/joint_entropic.rs/joint_action_table.rs不在当前研究父树。它们可作明确移植来源，不能由旧main报告推成e167已编译连通；本轮没有merge或恢复撤回材料。

## 二、四种媒体与已有真实入口

| 模态 | 现有固定入口／出口 | 本轮判断 |
|---|---|---|
| 文本 | Dream已发表45行初态提取候选encode_generation_initial_v1，原generate/_sample，tokenizer.decode；Native text/JSON profile | 原调用顺序/no_grad/sampler保留。Native profile仅检查有界JSON字符串及field mask，不认证其他媒体 |
| 音频输入→文本 | research/.../omni_real_audio_text_adapter_20261222/v1/source/audio_text_request.py::run_audio_text，配套prepare/AudioObserver | 本轮全文核：完整checkpoint READY后一次SenseVoice/projection、一次generate、至多8 Dream body；保存真实tokens/history、无mask/媒体码、非空文本与Linear/Conv MAC。尚未接入上述Rust generation receipt/validator；没有新增实际请求成功证据 |
| 图像 | 官方ImageProcessor.process_images_with_subpatch→MAGVIT encode；S2SInference.run_infer→decode_code→PNG | codec源实在存在。旧add_image_input_contiguous签名错是历史已核缺口；run_infer走另一条分支，不把未调用helper列成本轮新主blocker。训练checkpoint与codec版本的真实绑定/解码资格未由本次建立 |
| 音频输出 | SenseVoiceGLM4VoiceTokenizer.decode→AudioDecoder.token2wav→WAV | SenseVoice、WhisperVQ输入及flow/HiFT输出是不同来源；统一token head不等于可播放波形。需完整codec身份/有界执行/载荷验证 |
| 视频 | VID标记/decord导入；旧公开E64另有视频encoder汇总 | 不可说项目没有视频encoder；所读固定Omni run_infer没有frames/PTS/container完成入口。未恢复撤回媒体或bank，也未造新视频codec |

自然媒体来源复用[原四模态精确审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e167b8595493fa045abe03a34f76531b1cc6248b/research/ndu_completion_20261219/omni_joint_interface_20261222/source_v1/AUDIT_ZH.md)和[codec来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e167b8595493fa045abe03a34f76531b1cc6248b/research/ndu_completion_20261219/omni_real_audio_text_adapter_20261222/v1/source/CODEC_FINDINGS_ZH.md)。本轮只新读相关代码/证据，不重下权重、不把SOURCE ONLY改为已运行。

## 三、两个已落实的确定修复

### 1. observed_path正常依赖缺失：源码接线现已闭合

e167的worker已调用GenerationExecutionSessionV1::observed_path并返回GenerationOwnerObservedPathV1，同树hepta-ndu却缺方法、导出和两个模块。原v5构建采用明示patched crate，不能代替正常树。

本次严格复用原10hunks +56/−1，并加入原244/235行evidence/tests，五完整文件均与v5实际输入相同。Root正常发布后，本审从506d85fd0ff0319c272e0650ab2be4872f24bb74再次全文核五件一致。索引blob：083263e94f7fbc100ee93fda5179a66020514214。

正常源码依赖现已接上；当前normal ref的整体worker/媒体构建未由本审执行。原八例资格只认证其原隔离构建实现。evidence仍明确列出counterfactual law、physical MAC/path budget、validated decoder、bound root moment等缺项，不会把单条observed path伪成完整策略列。

### 2. 普通run漏计其它resident：候选已冻结，测试未运行

InferenceWorker::run仅比较selected的max(handle resident,driver observed)与整个grant。两个handle各1024 B、grant4096 B、selected返回3073 B时，旧门接受，但已登记总量至少4097 B。原load累计门只约束加载时；同文件feature路径已经计其它resident。

候选只加checked aggregate，复用原ModelCapacity、poison、validate_current_grant和active清理。返回observation仍是selected数值；后续run/unload在原fence拒绝，不新增状态机。三项回归/六固定场景覆盖floor、恰等、超一字节、u64溢出、failed terminal和cancel零dispatch。

索引blob aaee673914d75dd48eb2b26ab1df7ba2d75cc349；MF 4cf48d51d7628686248418390a458165a7d1f1bb。生产14+/1−，测试105+，共120实际改行，两完整文件及literal diff齐全。它修返回后准入和隔离，不声称事前预防OS峰值或认证driver报告真实性；所有旧科学/授权/HIA/FinalNative合同不改。

## 四、第三个关键接点：真实媒体证据进入现有生成owner

最小后继落在GenerationWorkerSessionV1的调用者及GenerationOutputValidatorV1实现，先接已有的一次有界真实宏动作，不另造owner。

1. **初始化绑定。** Q24 profile直接消费已有私有SharedFeatureBatchV1，绑定request/generation/encoder/input/feature、具体Cell checkpoint/writer epoch、任务和已注册状态投影，再形成initial_observation_digest/initial_state。缺投影或单位合同就Unsupported。Dream保留原input/tensor layout/dtype/position/mask及被依赖cache/RNG作为独立artifact，不能静默压进Q24上限或以摘要声称Markov充分性。
2. **实际宏动作。** 先用已有run_audio_text作为audio→text动作，requested output=text。现有执行owner、完整checkpoint READY和原请求记录不变。薄adapter只把decision/version与实际model/input/AUDIO_REQUEST原件连接；读取真实attempt/return/失败与MAC子计数，不能只映射passed。明确Linear/Conv MAC覆盖范围及其余前端/算子/验证费用，未知费用继续未知。
3. **完成validator。** 从同一个artifact owner取确切tokens/text或codec载荷，核当前decision、任务、输入、模型/codec、payload身份和格式后才给Refined/Completed。mask未解、请求模态错、缺codec、未声明补齐/截断、非有限输出及backend unknown均不完成。封存继续走已有exact-candidate协议；大媒体用明确artifact引用，不能截短成日志内假完成。

单宏动作实际观察只闭合一条执行来源，不生成反事实转移律。有限完成模型和完整政策列所需的同context/model/eta/target、物理law、成本、完成状态和数值证据仍须真实提供。现阶段缺已冻结完整codec/epoch/费用输入，所以仅给上述具体接线建议；没有生成不可运行的假全模态driver。

## 五、HIA与本轮digits训练的位置

本轮全文读固定publish-copy实际RESULT：16/16，12 queries=5 SAT/7 UNSAT/0 UNKNOWN，源码/编译器/输入首末同；同时明确production_adopted=false、whole_affine_proved=false、0 neural/native calls。201 B/40指令窗口的条件复制与归纳已有实际证据，caller到达、frame/data/code分离、whole f0、硬件/原子发布没有由此成立。[实际原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e167b8595493fa045abe03a34f76531b1cc6248b/research/ndu_completion_20261219/affine_publish_copy_20261222/v1/actual/RESULT.json)

所读ModelDriver/GenerationWorker回执没有消费该image/proof身份；旧completion_admit也只是六ABI整数预算门。HIA后继应给现有driver增加固定kernel/ABI/input/receipt适配并核caller域，不能把Torch成功或有限复制证明替代完整神经lowering。

digits新root_moment_eta5沿原320叶共同概率/reward图算M_x=Σp·exp(−5r)，fit最小化mean(M_x)，保留概率/reward两梯度通路。它是实在的小模型root目标接点；仍是连续F64 surrogate、1078训练输入与已知512前缀，不是q+可微证明或自然四模态训练。本篇源审之后，Root报告seed1103两600步训练及固定三端点评分均H0：训练域root CE为初始0.34264186840658706、mean600为0.3882551203427299、moment600为0.39015382583671376；同时moment600的quality/utility低于mean600。本审未独立回读这些actual原件，以上严格标为Root终态报告，不扩大为外部域、物理q+或160bit认证结论。

该完整小树可提供同law的moment及路径费用producer对照，Rust observed_path可给实际执行来源；二者不能互相代填。已曝光外部负结果保持，不更名holdout，不改旧门，新训练根NDU由固定三端点后评实际结果决定。
