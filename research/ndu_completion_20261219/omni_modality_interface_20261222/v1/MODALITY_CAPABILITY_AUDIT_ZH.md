# 冻结 Omni 输入、输出与 NDU portfolio 接口审计

状态：SOURCE AUDIT / DESIGN ONLY。没有导入候选或 Torch，没有模型、张量解码、训练、采样、媒体下载、云科学执行或 Git 写入；另有原 qiqian 作业的正常只读状态/资源观察及根明确授权的新分配，单独保存。
本稿审计 source publication a10a55064b6d37ef92f18e2956ec3f0d1670b9f1 的实际 stage；不据源码推断新的 Colab 已通过。原失败、null 与四文本请求合同保持。
模型原始 revision 为 lijiang/Omni-Diffusion@2233ee1ae2aa2b63e00466197afdeea0ca9e0901；实际冻结源码含既有兼容性修订，应以 SOURCE_BINDINGS.json 的字节为准。
stage freeze：a75ed3317ec21f4d03d8f31cac08f089f42c5b408b0843e2259d6fb0dfc60ce4，6070 B，21 source 槽位、30 input 文件。30 是资源文件数，不是 30 个多模态输入样本。
仓库接口以 71c95bc89fb6d69015108a45bd06ef07e6d09f7d 固定版本读取。[S#]/[R#] 精确映射在 bindings；代码位置说明已读依据，不是执行证明。

## 1. 核心结论

冻结模型有一个覆盖文本、音频码与图像码的统一离散词表输出头，以及音频特征到主干 embedding 的显式通道。
当前科学 worker 只调用原文本 loop；即使 loop 成功，也只能据实际记录报告文本请求、主干 forward 和费用，不能报告四模态全部完成。
在本次 21+30 文件闭包的显式模型和执行链内，没有已绑定的音频码→波形、图像码→像素、视频帧序列→媒体文件的输出 codec。
图像/音频离散码是实在的词表槽位；生成这些整数仍不等于交付可播放音频或可查看图片。
视频有边界/占位标记，但未给出帧、时戳和码序列的完整协议；没有独立 video 数字码族并不证明视频绝不可能复用图像码。[S1–S8]

## 2. 四类输入与四类输出分别计状态

| 模态 | 冻结输入链 | 冻结输出链 | 尚缺的实际完成条件 |
|---|---|---|---|
| 文本 | DreamTokenizer byte-BPE→input_ids→embedding | lm_head→diffusion token canvas/history→字符串 | 实际任务终态、文本有效性与质量；本审计不运行请求 |
| 音频 | 外部 L×560 特征→补4查询帧的 SenseVoice→512→3584→3584 投影→audio_indices 注入 | lm_head 可输出16384种 audio code；另有 CTC 文本识别头 | 原始波形前端至 Dream 的真实接线；兼容 audio-code codec/vocoder 与波形验收 |
| 图片 | input_ids 可承载8192种 image code；无 pixel_values/images 参数或注册图像编码器 | lm_head 可输出 image code；sampler 有 T2I/S2I CFG 分支 | 同义图像 tokenizer/decoder、空间布局、像素范围与文件验证 |
| 视频 | 有 video 标记；未见原始帧/时戳输入接口或完整序列化规则 | 可生成词表 token；无冻结视频解码/封装路径 | 帧码映射、顺序/时戳、容器、有效时长/帧数与时序任务验证 |

[S1] DreamModel.generate 1073–1124 显式接受 input_ids、audios、audio_indices，最后返回 diffusion_generate 结果，不返回像素或波形。
[S2] _sample 404–623 唯一返回为 (x, histories)。task="S2I"/"T2I" 是 CFG 分支名，不执行图像解码。
[S3] AudioEncoder.forward 1117–1154 接受特征张量列表，pad_sequence 后调用 inference_encode；不是文件路径或一维 PCM 的直接入口。
[S3] inference_encode 1022–1073 不运行 WavFrontend；接收特征并增加 language/event/emotion/text-normalization 的4个位置，编码器保留长度。
[S3] SenseVoiceSmall.inference 878–1019 可走外部音频加载/fbank，再用 CTC/去重/tokenizer.decode 得识别文本；Dream 音频注入不调用该 CTC 推理方法。
[S4] ResamplerProjector 的“例如视觉编码器”注释不等于视觉接线；Dream 中该实例名为 audio_projection，只承接512维音频特征。

## 3. 词表、head 与 checkpoint

只读解析冻结 JSON、核首末 bytes/SHA，得到：
- 普通 vocab 有151643项，ID 0…151642；added_tokens 有24621项，内容/ID 与 tokenizer_config decoder 映射完全相同。
- audio_0…audio_16383 连续映射151688…168071；image_0…image_8191 连续映射168072…176263。
- audio begin/end=151684/151685；image begin/end=151667/151668；video begin/end=151670/151671。
- lm_head.weight、model.embed_tokens.weight 均为 [176264,3584]。checkpoint 共1260参数键、4 shard。
- model.layers.* 为28×12=336键，audio_model917键、audio_projection4键；余下 embedding、最终 norm、lm_head 各1键。无另列视觉/媒体生成网络参数组。
- 音频 CTC weight [25055,512]、bias [25055]。该识别词表不同于统一 head 的16384种 audio code，不可把 CTC 输出当波形码。
- header 中 head/embedding dtype 为 BF16；实际 NF4/F16 放置另由 loader 合同决定，不能据 header 声称运行 dtype/设备已通过。

TOKEN_AND_HEADER_METADATA.json 与 SELECTED_HEAD_METADATA.json 保留完整推导。没有读取 checkpoint 张量内容。
metadata H1a2a418e31d-d253-14ce6、H1a2a41cf9b7-d253-14d3f 均 actual0、stderr0、双EOF；仅是字节/JSON观察，不是神经资格。[S5–S8]

## 4. 当前文本任务的准确范围

text_loop 固定同一文本 prompt、32新位置、32/8/8/32步、temperature=0、alg="entropy"、cfg=0、add_boa_token=False，四请求均 audios=None。
上限80次原 forward_dream，每次197个真实 Linear/Linear4bit 调用，记录实际shape/MAC；此MAC排除 attention、norm、softmax、量化等。
worker 在完整4 shard/1260键/来源与 READY 门之后才调用 loop；meta 阶段一个440Hz合成波形 frontend 调用不是 SenseVoice 神经forward，也不是真实语音理解/合成。
生成完成判定仅无 MASK 且 decoded_text.strip() 非空；原token/history/EOS保留。它不是四种媒体的格式或语义验收。
generation_config.json 的 mask_token_id=null 与 model config 的151666 是保留的两个来源；新 wrapper 不可盲用 null 或改旧文件。[S9–S12]

## 5. 必须处理的接口接缝

**音频索引。** generate 对三列表 zip，无完整长度一致性门。新 adapter 在 encoder 前核音频数量、特征维数/有限性、索引 [2,L+4]、批号/位置范围、唯一性与全部插槽覆盖；不能 zip 静默截短。[S1,S3]
**音频费用。** 原文本 observer 总 Linear 上限 steps×197。音频编码/投影发生在 generate 内、首次 forward_dream 前，不能直接套用该上限。新profile分开记前端、SenseVoice、投影、主干、codec；旧文本profile不改。[S9]
**联合状态。** Dream 是非因果attention；_sample 每步重算完整 inputs_embeds，当前调用不向 forward_dream 传递过去KV。prefix_lm 名称不等于已启用缓存。forward_dream 把 attention_mask 置 None；未经另证不能按局部token数计主干成本，或复用已受新canvas影响的旧hidden。[S1,S2]
**类别限制。** sampler 不自动为四模态施加互斥合法词表。增加类别mask会改变提案核，须单列profile、记录归一化/支持，不能暗中安装hook后称原law不变。[S2]
**候选费用。** maskgit/entropy 等分支也为未提交位置计算 logits/candidate/confidence，再选 transfer_index；全部实际工作收费。CFG 条件与无条件主干一起收费，不能只计最后被选分支。[S2]
**决策点。** generate 内部循环不是已封装NDU单步接口。首次接线可把完整封顶 generate 作为动作；逐步自适应须另抽精确一步，固定 canvas/block/step/timestep、候选和 RNG 消耗，与原整段路径匹配。
**梯度。** 当前 generate 为 no_grad，worker 全参数冻结。后继训练须另建可微接口，保留初始 encoder→共享hidden/cache→actor/proposal→decoder/评价的链；本轮推理不证明训练梯度已接通。

## 6. 仓库 owner 可复用与不可外推的范围

[R1,R2] MP1 管理四模态枚举、Emit/Refine、版本、pending、输出摘要和 registered/reserved/settled/uncertain 成本。
构造器只接受 budget351232、init3584、refine=[8704;4]、decoder=[6656,69632,53248,200704]、最多2次精修的研究profile；这些不是 Omni 的实测价格。
confirm_refinement 只许所选模态摘要变化；confirm_emission 仅核四个非零摘要及版本，不执行模型/验证媒体，不证明真实解码结果。
Omni 联合attention可改变全局hidden；即使只提交一模态token，也不能把共享cache当四个互不影响latent。须另有 joint_state_digest，并区分不变的是已提交payload还是全局数值状态。
[R3–R5] feedback/generation_completion/generation_execution 可复用先扣费→pending→支持的本版本observation→下一决策、完成验证者绑定、失败/未知终态保留。
这些模块明确消费调用者给定的有限模型和完成性。数值 utility 只有期望/固定风险系数的嵌套entropic特例，不是任意原递归NDU，也不证明媒体backend存在。
未知动作不退费、旧版本回执不推进新状态、未完成不以零效用“成功STOP”替代，仍须保留。

## 7. 可实现的 NDU 连接合同

状态 s=(task/version, public_history, live_encoder_state, joint_canvas, modal_layout, diffusion_position, cache_validity, codec_state, completion_mask, paid_cost, remaining_resources, physical_time, preference_state[,eta,z])。
public_history 仅含已观察事件；完整 PRNG 状态可存复现记录，不向策略暴露以推演未观察后缀。标签/未来完整树属于离线审计。
输入解码/重采样/encoder，以及critic、规划与资源查询，都在发生前准入和留预算；完成后按实际receipt更新状态。规划不是免费动作。
动作接口为 prepare/encode、bounded_generate 或 exact_refine、decode/validate、commit/STOP。未注册codec或无可支付完成路径的模态动作不可用。
每动作返回 (before_version, actual_duration, observed_charge, actual_receipt, next_joint_state, artifacts, complete/failed/unknown)；失败与未决费用也进入账本/终端损失。
真实转移核 K_theta(dτ,dC,receipt,s'|s,a) 包括实际随机候选、排序/选择、前端随机性与失败；动作律另记 μ。NDU child sensitivity/adjoint 不充当物理概率。
保持 V^π(s)=A_original(s,μ,K,{V^π(s')},driver/preferences,cost/time)。原 affine NDU 用原flow/discount；一般非线性递归保留自身aggregator，不用四个置信度之和或固定CE静默替换。
终端 Ψ 针对同一最终完整输出组合和固定外部偏好；跨模态一致性、媒体有效性及全费用入目标。多分支同时执行/择优是联合目标，全部分支收费。
硬完成合同要求每个正支持receipt后均有可支付、可按时交付后继；期望费用够用不充分。另准入失败终态时须事先定义损失，不标为四模态成功。
若加static-CVaR：root eta固定，子风险预算在动作/结果前可测，按真实μK继承；没有覆盖当前模型/codec/版本的界，就不继承旧有限例风险保证。
critic 绑定当前状态、任务/driver、physical kernel、sampler/codec/价格版本及误差域。value-small不保证gradient-small；未有这些量时只报告接口与执行成本。
同一共享θ限制下，逐节点最优不自动是可实现策略。更新须用全局链，包括初始encoder、概率、pathwise及递归伴随项；本次没有权重更新。
这份设计先建立实际receipt与可观测state，不宣称 learned risk、一般NDU最优性、四模态联合训练或全局PDE已闭合。

## 8. 最小后继

当前模块可首先支持新的“一段真实短音频→冻结前端→已加载SenseVoice→audio_projection→Dream→文本”接口资格。
音频输出、图片输入/输出、视频输入/输出先补与现有离散码同义的codec身份/格式合同；codebook大小相同不足以证明兼容。
固定工作上限、负例及媒体验收见 INTERFACE_QUALIFICATION_PLAN_ZH.md。计划不改旧四文本请求，不把未就绪codec写成通过。
能力审计只执行两次有界JSON/身份观察；另外的 qiqian 状态/资源操作不运行模型，也不修改原 job。模型成功/失败/请求数由根保存的原实际作业给出；旧null不倒填。
