# 当前自然四模态通路与模型能力边界审计

## 结论与范围

**当前实现确实把文字、像素、音频特征和视频帧送入冻结的多模态 EmbeddingGemma2。** 把后三种模态概括成“转成字符串后交给文字 embedding”不符合本次实际源码和 64 份 forward 原件。模型是固定 revision `f9972ac22e696a105c482202646979e33e4b5a1e` 的 `google/embeddinggemma-2`；实际 vision32、audio16、language64 次调用与本次逐原件合计相同。[D1、D2、D7；S1、S10–S13]

**目前实现的是小规模条件恢复与控制实验。** 每个上下文是一秒自然素材：32×32图像、四张32×32视频帧、一秒16kHz单声道、最长63 UTF-8字节的原叙述。四种损坏输入分别编码、池化，再经四个类型专属768→4投影形成16维状态。输出是827,123参数模型的四个小头和格式编码器，没有预训练语言生成器、图像生成器或声码器，也没有训练大型encoder。[S1–S3、S6、S9；D1–D4]

**已读调用路径未发现把评估标签作为encoder输入、actor输入或训练选择输入；但评估并非完全独立。** 16参与者互不相同；eval P07_18与train P14_03拥有完全相同的文本目标、损坏文本和text unit768。八个eval还已被历次研发查看，应作为开发验证集，不能继续称未查看的最终测试集。代码直接越界、数据任务重叠、适应性评估风险必须分别判断。[D2–D5；S6–S8]

本次只做固定Git原字读取、全文静读、标准库JSON/SHA/Git blob/整数张量字节核对。**1,924项纯数据检查通过**；没有候选import/compile/AST、H、媒体下载、encoder forward、训练、评分重跑或ref修改。报告写作期间ROOT另通知margin作业已成功；本报告仍只认证下列encoder/数据来源范围，margin新结果另作独立原件分析，不据消息预填其结论。

## 1. 全文阅读和原件清单

“全文”指本次连续审计完整阅读固定原源码。字节/SHA/Git和64份record的全针列于AUDIT_RESULTS.json。项目仓库为TrillionniumFoundation/hepta-private-ci；官方仓库为huggingface/transformers，固定commit `c4c4605f961877852b89b97478536bb3a26b6fd1`。

| 编号 | 全文文件 | Git blob | 行 / 字节 |
|---|---|---|---:|
| S1 | encode_epic64.py | 07ba1c6ca18c173835879fe355edb44ce5f7bd21 | 359 / 21015 |
| S2 | prepare_epic16.py | d803671691b91416f0c6ee7f7b22a0aa0fc53502 | 386 / 26171 |
| S3 | epic_media_windows.py（v11） | 4cb5612adcb230f6de51143502be0525395e6af1 | 264 / 14653 |
| S4 | epic_bank_support.py | 596b95927f701b6469535990a843d64197625f70 | 172 / 6452 |
| S5 | 制备 neural_media_codecs.py | 7f2c83f45169bc53bdc63029402d00bc070f9ceb | 194 / 7793 |
| S6 | 当前 margin neural_media_model.py | d04a0e3519fa555361b0de2bdd6708120834cbaa | 411 / 20923 |
| S7 | 当前 margin neural_media_worker.py | f68d986eab4690f0190275914694321b2f8c6361 | 510 / 27500 |
| S8 | 当前 completion / μ neural_media_tree.py | a7a224d1490d709f61f760cd1213bbcb05403793 | 359 / 18204 |
| S9 | 当前合法 UTF-8 neural_media_codecs.py | 1e6ede5207f0a41ab642e5d551460e025e1b5f97 | 292 / 11489 |
| S10 | 官方 processing_embedding_gemma2.py | bb8e30a10de574acd6f34f4fdd7b95f9d4f84866 | 410 / 20321 |
| S11 | 官方 modeling_embedding_gemma2.py | 0a3a1b0ddfd79b8945a803484f438647774e7c9a | 933 / 43805 |
| S12 | 官方 video_processing_embedding_gemma2.py | edd2c4011842e683ca8a1eab86bb7f3d40fd7f46 | 374 / 15288 |
| S13 | 官方 gemma4/feature_extraction_gemma4.py | e1259fea2cc92e6052491ef376717c34ef3792ce | 297 / 13988 |
| S14 | 官方 gemma4/image_processing_gemma4.py | f48515ebb8bd9d35d29d4045601c39aa46554d9b | 277 / 10845 |

S10–S13的bytes/SHA/Git与实际E的transformer_sources逐项相等。S14是同一官方commit的补充源码；E十个显式安装源码核针未列它，因此不冒称已独立读回现场S14文件。它用于解释官方patch/resize算法。

| 编号 | 实际或冻结数据 | Git blob | 字节 |
|---|---|---|---:|
| D1 | E_RESULT | d43d32b08b4043cf9b0917f7a477cf4fc61aa946 | 51958 |
| D2 | BANK_MANIFEST | 1c61fff70a9bb4362400984fae84118aee0fa431 | 61803 |
| D3 | P_RESULT | 426be53f88f6fddd68de196095832cdc64c5a37b | 25986 |
| D4 | MEDIA_MANIFEST | 3d9d8d2cbba7e0d78a37137432fea477756fc232 | 23320 |
| D5 | CANDIDATES | da04c042773e088f0e6a4d17b158d497e5c135c6 | 37741 |
| D6 | ROOT_RECEPTION | cc4c7386439c66fe6a9d4a58f4ed9336e9907e18 | 122567 |
| D7 | MODEL_API | 666e56891299a6b1e8bda3674c1d46bca97e3237 | 6684 |

另完整取得并解析commit `d583413ebc4cbffbf8154f9388ebc2dd7ac7eb0a` 的 `experiments/multimodal_output_portfolio/control/continuation_20261217/epic16_encode_e11_actual_v1/originals/forwards/` 下00_text.json至15_video.json全部64原件。每份全字Git/SHA、字节、输入与分支字段都核对；保存的token IDs/attention mask重新编码为little-endian int64并核SHA。浮点processor张量及hidden原字没有保存，不声称重算这些浮点SHA或重放网络。

D5的media_received=false是早期候选历史；实际后续成功由D1–D4证明，不改写D5。D7 API safetensors total为744,371,512，D1实际sum(model.parameters().numel())为744,371,488，差24。保留这两种计数，本次未独立确定具体tensor/buffer原因；参数结论使用D1实际值。

## 2. 自然素材怎样成为四种输入

P按16个原视频的publisher MD5及完整SHA读取素材，总原视频1,956,384,776字节。每个上下文只选一个处于标注动作内的一秒窗口；源视频长11.13至68.94秒不表示encoder看了全段。窗口由动作起止中点规则确定；视频查询偏移1/8、3/8、5/8、7/8秒，图像1/2秒。[S2、S3；D2–D5]

| 模态 | 清洁目标及降采样 | encoder实际可见的损坏输入 | 当前任务 |
|---|---|---|---|
| 文字 | 不改写publisher narration，1–63 UTF-8字节；不是ASR结果 | 保留空白及偶数Unicode codepoint位置，其他置下划线 | 有部分答案提示的文本恢复 |
| 图像 | 中点覆盖帧；RGB24后确定坐标取32×32像素 | 中心16×16置RGB128 | 低分辨率补全 |
| 声音 | 各通道均值；相邻样本线性插值到16000samples；PCM16 | samples4000–11999置零，即中间半秒 | 一秒单声道缺口恢复 |
| 视频 | 四查询时刻的32×32RGB帧；封成4fps、一秒raw-DIB AVI | 中间两帧置RGB128，首尾不变 | 四帧中间帧恢复 |

S3明确resampling_is_bandlimited=false，线性音频重采样没有抗混叠保证。32×32图像也采用确定坐标抽样，没有先抗混叠滤波。后续processor插值放大不能恢复已丢弃的源细节。[S3 video_pixels/audio_samples；S14]

源PTS与音频覆盖被检查和记录；查询帧再放入等间隔AVI，查询时间偏移与AVI从零开始的帧时间不相同，源码保留该区别。当前有序四帧不能等同原完整时钟、长程运动或音视频同步生成。[S3、S5]

损坏输入是同一清洁目标的确定函数，属于公开的条件恢复设定。不能称输入与目标统计独立，也不能把保留一半字符的恢复成绩称为仅凭图像/声音自由caption生成。叙述与视频语义匹配没有程序验真，D3/D4保持semantic quality/caption truth未建立。[D3–D5；S3 extract]

## 3. 64次实际encoder的输入与模型分支

S1 processor_arguments先真实解码PNG、PCM WAV、AVI，再构造数值对象。没有将图像、音频或视频base64/hex后交text tokenizer，也没有用caption/类别/prototype查表替代媒体。每次forward只给一种模态，四路结果之后才在bank拼接。[S1 99–164；S10；D2]

| 模态 | processor接收对象 | 全16原record一致的关键张量 | hidden与分支 |
|---|---|---|---|
| text | 损坏UTF-8字符串 | input_ids/attention_mask，长度10–23 | [1,L,768]；language1 |
| image | PIL RGB32×32 | pixel_values[1,630,768]；image_position_ids[1,630,2] | [1,68,768]；vision1+language1 |
| audio | PCM/32768的float32波形，sampling_rate16000 | input_features[1,99,128]；input_features_mask[1,99] | [1,29,768]；audio1+language1 |
| video | uint8[4,32,32,3]；4帧/4fps/1秒metadata | pixel_values_videos[4,630,768]；video_position_ids[4,630,2]；num_frames_per_video[1] | [1,266,768]；vision1+language1 |

image的68个IDs含64个image placeholder；audio29个IDs含25个audio placeholder；video266个IDs含256个video placeholder。99声学特征帧按固定两层stride2规则变50、25，与实际计数一致。官方model把vision/audio数值特征替换进对应embedding槽，再进入双向语言backbone。Placeholder是原生多模态位置，并非媒体的文字描述。[S10 270–281；S11 626–930；64 records]

图像processor有patch-budget resize、patchify及padding；630是padded patch轴，不代表630个原像素或630个有效语义token。video把四帧展开到同一vision tower再组织特征，并非独立3D视频塔。当前do_sample_frames=False、add_timestamps=False保留四帧次序，不附显式时间戳字符串。[S1、S12、S14；actualvideo records]

每次attention-mask mean pooling产生raw768，再L2归一化为unit768。6144字节文件保存两半；四个unit拼成每packet12288字节。模型以eval/inference_mode、CPU F32、local-only加载。四模态未在同一次encoder forward内联合融合。[S1；D1/D2]

D1实际64forward全成、744,371,488参数、CPU442.138295秒、wall449.036807秒、峰RSS5,146,935,296字节；15模型资产磁盘身份前后一致。本次源码/原件支持这些观察，不能把磁盘未变和inference_mode说成“全部驻留参数字前后哈希”。完整295二进制/norm接收是ROOT的D6验收，本次不冒领重读大媒体或raw/unit二进制。[D1、D6]

## 4. 四个decoder/head的真实能力

S6初态是有类型的四路投影，不是不分模态平均：每unit768经独立768→4 tanh，按text/image/audio/video合为16维。类型保留，但每路只剩四个标量；此前token维均值池化又已压缩空间/时间结构。[S6 18–28、76–82；S1]

| 输出 | 学习模块 | 实际byte格式 | 现阶段能力边界 |
|---|---|---|---|
| 文字 | affine16→64×257 logits | 合法UTF-8 greedy argmax；首EOS禁止，末槽保留EOS；≤63bytes | 非自回归语言模型；合法不保证词语、语义或指令响应 |
| 图像 | affine16→3072+tanh | 量化32×32RGB8，真实PNG | 无多尺度spatial decoder或预训练生成先验 |
| 声音 | affine16→16000+tanh | 一秒单声道PCM16 WAV | 无声码器/频谱生成结构；MSE不证明可懂语音或语义 |
| 视频 | affine16→12288+tanh | 四帧32×32RGB、4fps raw-DIB AVI | 无长程temporal generator、运动一致性或联合声音生成 |

四头数值确实写成可解码实际媒体并进入byte反馈，不是只有文件头的假输出。但PNG/WAV/AVI格式编码器不是学习的语义decoder。当前text所有槽的神经logits由同一个h一次产生；grammar依赖前缀，logits本身不随已生成文本自回归更新。[S6 head；S9 utf8_tokens/emit/decode]

反馈取实际解码值的15个连续块均值及有效性标志，进入16维状态更新；没有重新调用大型encoder理解输出，没有把target分数给actor。它是低阶数值反馈，不能自动视为语义识别器。[S6 advance；S9 feedback；S8 emission/build_tree]

评分仍是文字byte edit distance、其余三模态归一化平方误差，联合分数为四项和的1/8加最小项的1/2，再扣预设depth费用。费用不是实际CPU秒/传输字节/能耗。严格区间认证固定经验分布、该分数/费用下的CE；四项严格μ门阻止policy重权重掩盖内容无改善，仍不推出自然视听/语言语义正确。[S9 quality/joint_quality/fee；S8 strict_batch/improvement/content_summary]

soft proposal的文字cross entropy与soft反馈是连续代理。实际UTF-8 argmax、量化、完成菜单和byte编辑距离不能等同该梯度。当前margin修正只在八个训练根锚上处理合法竞争logits，再交原真实CE∧四μ门；它没有将代理梯度变成全树实际byte目标梯度，也不增加媒体分辨率或一般生成能力。[S6 119–173、234–411；S7 324–369]

## 5. Train/eval与标签边界

### 5.1 已核的调用与实际身份

1. D5/D2/D4的16个ID、participant、split逐项相同：前8 annotation validation→experimental eval，后8 annotation train→experimental train，16participants唯一。旧下载目录名不是annotation split；例如P09_01 URL含videos/test，但固定annotation/experimental为train，不能仅按URL推断串组。
2. 全64record的input/input_sha256均匹配BANK损坏输入，同packet/mode的clean target SHA均不相同；完整record身份与E/BANK/ROOT接收列表闭合。
3. E只从packet.inputs取raw，one_forward没有target、annotation ID、split、评价分数参数。E为完整交付复制targets/provenance，因此这是审计过的数据流边界，不是“进程无权访问标签”的OS隔离。
4. S7 load_bank同时读输入/目标做契约核验，再分training/evaluation；S8 build_tree只接model、embedding、mask和public history，完整树建完才evaluate_tree(targets)。
5. S7 propose只传training；S6监督loss/root margin只用这八个packet。全部四臂四轮之后才跑evaluation，不按eval quality选接受或步长。
6. representative按最大概率/并列最小叶index选取，不按target质量挑好样本。四臂共享初始checkpoint与输入法则；ungated明确允许提交不满足门的proposal。
7. 全16输入只做冻结encoder特征提取，L2逐向量独立，无全数据集拟合normalizer；处理eval输入本身不是用eval标签训练。

这些结论来自S1、S6–S8全文与D1–D5身份链。repo_audit_v2互补只读核到admission51318固定cohort条件和worker相同路径，结论一致；没有执行admission或尝试安全攻击。

### 5.2 实际任务重叠

跨split完整SHA比较发现一对文本精确重叠：

| 项 | eval P07_18 / train P14_03共同身份 |
|---|---|
| clean narration | pick up plate |
| damaged text | p_c_ _p p_a_e |
| clean text SHA256 | 14da9470aa742d143a5a99b68a8e6b63b7d81189028cc4332d2a939bf2a1cc2b |
| damaged text SHA256 | 06f039516b81290a8600ad81e5db08e757f1c49991ff579619c4ea03d53f261b |
| text unit768 SHA256 | d910b844c35029e93f09e2b45cd9075f60cd50064890dd325f915a25b056a357 |

四模态input/target/unit已记录身份中没有其他跨split精确SHA重复。这不排除近重复语义、同厨房物体分布或预训练重叠；本次没做媒体内容近重复检测。旧样本及不利结果应原样保留，后继可预先分层“见过/未见过narration”，并建立新的未查看测试集。[D2、D5；1924检查]

选取依赖标注动作窗口、文字字节上限、视频长度排序，不是自然总体随机抽样。全部16文本是短英文；底层多语言模型和支持Unicode的decoder不等于本实验已验证多语言。参与者不交只能证明身份集合不交，不能证明IID、自然总体泛化、研究者没有反复适应验证集或预训练无污染。

## 6. 原目标差距与可实现后继

以下是设计建议，不是本次新增执行、已完成结果或隐含预算增加。已运行margin、旧实验和接受门不变。

| 优先级 | 要补的能力/证据 | 最小实现范围 | 预先冻结的检查 |
|---|---|---|---|
| 1 | 独立泛化评价 | 保留8eval作开发；新增未查看参与者/视频/叙述，报告文字重叠层 | 数据版本、排重规则、唯一测试时点、完整失败；不得据新分数改旧实验 |
| 2 | 区分提示文字恢复与跨模态生成 | 明确damaged-caption、无caption、audio-only、video-only任务和mask | 文字单模态、留一模态、打乱配对等有界对照；all1结论不外推 |
| 3 | 保留空间/时间信息 | 新schema保留固定数目frame/audio/image tokens或多尺度池化，不立即每路压到4 | 声明新增存储/forward成本，同预算对照，完整重验bank |
| 4 | 匹配输出域的学习decoder | 前缀条件文字decoder、spatial图像decoder、频谱/波形结构声音decoder、时间视频模块 | 实际byte仍解码验收；结构与语义分别报告，单独准入资源 |
| 5 | 自然媒体保真 | 抗混叠、更多分辨率/帧率/更长窗口，先独立固定数据管线 | 原PTS和同步规则；不能把插值放大称新增信息 |
| 6 | 有意义的反馈/接受 | 定义真实语义/感知测量及其误差；如需重新编码输出则明确成本 | 原byte指标与新指标并列，固定门不偷偷换分数，成本不塞入旧depth费用 |
| 7 | 超出8根锚拟合 | 增加冻结训练样本/受控参数，再决定是否解冻encoder | 独立train/dev/test、固定预算和所有失败；根margin不推全树或全域最优 |

全树枚举、实际byte反馈、严格有限法则接受可以作为后续控制/验收基础。能力扩展首先应落在任务定义、未查看评价、信息表示和输出模型。仅多跑当前16维系统几轮、或把现有限法则区间算得更窄，不会恢复已丢失的媒体细节，也不会自动得到长文本、可懂语音、高分辨率图像或长程视频生成。

## 7. 证据边界

可以支持：固定revision原生数值多模态输入；64实际forward分支/输入/输出身份闭合；分离四路编码、小型四头及固定train/eval调用边界明确；未发现直接标签越界；实际存在一对跨split文本目标/输入/embedding精确重叠。

不能支持：所有浮点hidden或驻留模型参数已外部逐字验算；原视频语义逐条人工验证；已掌握一般四模态生成；现8eval仍为未触碰最终测试；预训练无污染；所有counterfactual媒体重新评分；margin新结果可由本审计预判。

审计器首轮把audio placeholder假定为24，纯数据核立即拒绝。按实际record和S10两次stride2规则修成25后，1924核全过。修正只涉及审计断言，科学源码和原件没有变化。此过程没有运行候选模型或补作科学实验。

