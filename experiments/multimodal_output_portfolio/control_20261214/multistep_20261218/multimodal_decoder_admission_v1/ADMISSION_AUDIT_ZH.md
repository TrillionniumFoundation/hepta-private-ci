# MUNI 真实多模态输出：源、现存资产与最小准入审计

## 结论与本轮边界

在本轮实际检查的 **desktop 当前 MUNI 任务资产、相关默认 Hugging Face 缓存，以及 ROG 的命名任务资产目录/默认缓存** 中，尚无一条已具备全部必要权重与依赖、可在不取得新大模型资产的条件下执行的 MUNI 媒体输出路径。已实际打通的是图像条件的 **768维 feature 生成与控制**；它不能算已经生成像素、音频波形、文字或视频。

最小可补的真实输出路径是：使用已经保全的单个 MUNI 图像 feature → 原图像 mean/std → Stable UnCLIP → 一张真实PNG。这样不必重跑 encoder/MUNI，也不必把1.315GB MUNI检查点搬到云端；但 **Stable UnCLIP完整解码snapshot仍未准入**，目前不能把该方案写成“无需新大下载即可运行”。

本轮只进行了原始源码、已有结果清单、文件元数据与普通资源资格读取。没有新模型加载/forward、采样、训练、内容质量计算、依赖安装或大权重下载。ROG metadata 的实际完整结果与一个 desktop metadata 的历史未知分别保留，未重放未知请求。此审计没有声称全盘、所有主机、所有账户或任意云会话都不存在这些权重。

## 1. 绑定的真实源

MUNI官方代码固定到 commit `581bcab7921f2046342c294dc4559c806d5e301c`。GitHub完整递归树返回171项、truncated=false；本轮读取17件官方文件（含MIT LICENSE），每件路径/blob/字节在 SOURCE_MANIFEST.json，原文在 UPSTREAM_SOURCE_SNAPSHOT.json。视频结论还使用实际 routing 和 codec 的封闭模态分支，不能仅凭文件名搜索推断。

核心来源：

- [基础模型/路由配置](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/configs/image_text_audio/base.yaml)：modalities=[text,image,audio]，image用FlowDecoderAdapter，audio用LatentFeatureMMSEDecoderAdapter，text用GemmaARTextDecoderAdapter。
- [媒体codec](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/evaluation/image_text_audio/models.py)：只有image/audio/text构造器；[输出转换](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/evaluation/image_text_audio/decoding.py) 将feature解码成媒体，已经解出的文字list原样通过。
- [原始输入特征编码](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/scripts/data_prep/image_text_audio/features.py)：图像CLIP ViT-L/14、文字EmbeddingGemma、音频CLAP及512→768桥接。
- [Gemma AR adapter](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/modules/gemma_ar.py)、[Gemma LoRA LM](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/models/text/gemma_lora.py)、[训练后的prefix projector](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/models/text/gemmae_projector.py)：区分实际MUNI文字分支与独立feature codec。
- [依赖要求](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/requirements.txt)、[README](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/README.md) 指定外部基础模型和FlowBind资产，不把MUNI自身的训练检查点当成所有媒体解码器。

## 2. 逐输出模态的精确链与缺件

|目标|真实的源级路径|必须具备的额外资产|本轮准入结论|
|---|---|---|---|
|图像|image latent/flow输出768标准化feature → unclip mean/std反标准化 → StableUnCLIPImg2ImgPipeline → 像素张量 → PNG|完整 `sd2-community/stable-diffusion-2-1-unclip-small` snapshot及其model_index闭包；已具备图像mean/std|desktop默认该命名cache路径明确Path not found；当前任务assets未列出该模型。现有ViT-L/14是编码资产，不自动满足Diffusers媒体解码器。未准入|
|音频|MUNI audio MLPFeatureDecoder输出768feature → clap mean/std反标准化 → 两层decoder 768→768→512 → AudioLDMPipeline（源码固定20 inference steps）→ float32波形 → WAV|完整 `cvssp/audioldm-m-full`、FlowBind `lightweight_audio_ae.pth` 的decoder权重、clap_audio_mean/std、音频写出依赖|desktop FlowBind默认cache明确不存在；当前assets没有audio bridge/stats。AudioLDM具体目录读取为SSH255，保留“该精确路径未直接验证”；递归命名匹配无文件，ROG该模型cache明确不存在。尚无完整可执行链|
|文字：MUNI实际AR分支|latent context → 训练后的feature_head → text mean/std → 训练后的prefix projector → Gemma3 1B + MUNI LoRA → 真实token/text|Gemma3-1B基础权重/配置/tokenizer；FlowBind `gemmae_3.pt` 初始化；MUNI检查点中的text projector/LoRA；gemmae_text_mean/std；transformers/peft等|desktop Gemma3和FlowBind默认cache均明确Path not found；当前组件loader没有构建此AR链。MUNI检查点中的text训练状态已在，但不能替代完整基础LM。未准入|
|文字：独立GemmaE feature codec|已有768 text feature → text mean/std → FlowBind prefix_proj → 载入FlowBind model state的Gemma → 最多64 token的确定性生成|Gemma3目录/tokenizer + `gemmae_3.pt`（含prefix_proj与model两部分）+ text stats|这是辅助feature-to-text路径；不等同于加载MUNI训练后的LoRA/新projector。相同大缺件仍未准入|
|视频|固定源没有video modality routing、encoder/decoder adapter或raw video输出合同|需要另立真正的时序模型/权重、时间轴和音画/帧成本合同，而非把图像帧列表改名|本固定版本源级不支持；缓存补齐不能单独闭合此项|

Stable UnCLIP的官方 [model_index.json](https://huggingface.co/sd2-community/stable-diffusion-2-1-unclip-small/blob/main/model_index.json) 指定image_encoder、feature_extractor、image_normalizer、image_noising_scheduler、text_encoder、tokenizer、UNet、VAE和scheduler。即使当前输入已经是image_embeds，原MUNI loader仍按整个pipeline构造。若后来希望省去unused image encoder，必须先对实际Diffusers版本和新loader另行审阅，不能凭已有CLIP文件宣布等价。

AudioLDM的官方 [model_index.json](https://huggingface.co/cvssp/audioldm-m-full/blob/main/model_index.json) 指定DDIM scheduler、ClapTextModelWithProjection、Roberta tokenizer、UNet、VAE和SpeechT5HifiGan vocoder；bridge本身不能产生波形。上述网页是本轮只读元数据，仍须在未来取得权重前固定完整revision和各文件身份，不能用main页面替代科学资产freeze。

[FlowBind官方文件页](https://huggingface.co/yeonwoo378/flowbind/tree/main) 显示 `gemmae_3.pt` 约4.02GB、`lightweight_audio_ae.pth` 约7.88MB、`clap.pt` 约2.35GB。这些是页面展示的约数，不是本轮下载或SHA验收；尤其不能把名字里的adapter理解成小型LoRA文件。Gemma [官方文件页](https://huggingface.co/google/gemma-3-1b-pt/tree/main) 显示基础model.safetensors约2GB且有文件访问条件。本轮没有登录、接受新条款或变更账户。

## 3. 输入侧也不能由768维统一形状替代

图像输入路径已实际使用OpenAI CLIP ViT-L/14及image stats，再经MUNI image encoder。原始文字输入另外需要 `google/embeddinggemma-300m` / SentenceTransformer 与text stats。原始音频输入需要CLAP `clap.pt`、HTSAT音频分支/projection、`lightweight_audio_ae.pth` 的encoder半部512→768以及音频预处理/统计量；代码将音频重采样至48kHz、截断/填充到480000样本。视频没有对应入口。维数相同不代表可以把image feature直接送text/audio decoder并保持同一语义基底。

最小图像解码演示复用已生成image feature，所以不新增输入encoder，也不要求本轮补齐其他输入模态。那只能关闭单图像的交付接口，不能据此宣布跨模态组合、联合质量或全模态NDU训练完成。

## 4. 现存资产与实际读取范围

### Desktop 的当前MUNI任务

根为 `/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1`。

实际读回的当前assets目录列示为：ViT-L-14.pt、muni_poe.pth、8张原始图片、unclip_img_mean.pt、unclip_img_std.pt。已有准入文件/本轮读回inventory绑定如下：

|资产|字节/参数范围|已绑定身份|
|---|---:|---|
|MUNI `muni_poe.pth`|1,315,848,919 B|HF revision `052aabbb6f07673a671edae187280a4196fb5917`；SHA256 `067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523`|
|OpenAI ViT-L/14|932,768,134 B|SHA256 `b8cca3fd41ae0c99ba7e8951adf17d267cdb84cd88be6f7c2e0eca1737a03836`|
|image mean/std|4,297 / 4,292 B|SHA256 `c527e28857926ac5e46ea28aa7362600d582685d10dafcf58d1fb45b9b2ab357` / `e02f59a07ebd5df04425f0243e48283375bda00aeba33e62987f108d46a49763`|
|MUNI整体训练状态inventory|692 tensors，328,901,888元素|summary SHA256 `a4077cbeb51224a73163bb983cdb70c8054823f85c0e1bdc367779c82a74cc71`|
|现有组件loader|3个feature encoder、prior、image flow、audio MLP|Git blob `110e88133373ddc78a04f12de9d110116fd2cccf`，本轮原文读回|

上表大权重SHA来自原准入与已经实际执行的严格模型绑定；本轮只读metadata没有再次读取2.25GB大文件去伪造“新hash实验”。inventory按组记录text decoder 85,816,064、image decoder 69,275,136、audio decoder 41,918,976元素；它没有宣称存在外部媒体基础模型。现有组件loader开头明确只加载feature组件，避免Gemma/rendering包；WEIGHT_MAP也没有standalone text AR loader。

该venv已准入的是Python3.12.3、Torch2.14.1+cpu、torchvision0.29.2+cpu、NumPy2.4.6、Pillow13.0.0、einops0.8.2。读回的原完整installed distribution记录不含diffusers/transformers/peft/omegaconf等；本轮site-packages目录读取SSH255，故不把旧依赖记录升级成“当前所有package均已重新枚举”。原五包准入不能充当全部MUNI官方环境准入。官方requirements另有transformers5.4.0、diffusers0.37.1、sentence-transformers5.4.1、peft0.19.0等；其Pillow区间也与现有pilot不同，后续须独立固定适用环境，不能悄改原实验venv。

默认HF hub先读浅层版本文件，后补max_depth=8的8个命名模型递归匹配（无匹配），并分别直接读Stable UnCLIP、Gemma3、FlowBind具体路径（均Path not found）。浅层列表本身不被用作缺模型证明。AudioLDM精确路径的SSH错误单列，未伪写为不存在。没有扫描用户其他项目、所有磁盘或任意自定义cache路径。

### ROG 的完整有界metadata结果

实际job `1a289a9d110-774e-5a59`，14:59:08 UTC（纽约09:59:08），exit0，内部0.11154s，完整stdout10,986 B、stderr0。脚本只读metadata：扫描123个 `ndu-*` 任务根下已存在的assets/weights/checkpoints/models/flowbind/cache目录及指定默认缓存；无Torch导入、权重内容读取或网络请求。文件数/时间/深度限额未触发，errors=[]。

8个命名HF repository目录均不存在（MUNI、FlowBind、EmbeddingGemma、Gemma3、Stable UnCLIP、AudioLDM、两个Cascade）。默认CLIP cache不存在；torch checkpoint cache只有46,830,571 B的ResNet18权重。这个结果不包含任务根任意文件、其他目录、其他主机或其他用户，不能写成“ROG全盘无模型”。

### 保留的未知与读取失败

desktop metadata请求 `1a289a7d358-774e-5a4a` 返回launch_unknown；digest `4046485c2976e954d45ef48dba818b5d4741956a1f7036736e00759f42ad9e1b`。两次正式status均报原job目录未找到。它仍为历史未知，不是成功空清单，也不证明以后不会启动；未重放。其提交payload仅为已保全stdlib metadata脚本，无模型指令。其他正常逐文件/目录读取得到上述独立证据，没有把它们追认成该unknown job的结果。

## 5. 云端优先：新的资格事实与资产准入分开

2026-12-18 **15:06:36 UTC / 纽约10:06:36**，普通HeptaRuntime Colab T4 evaluate原文返回qiqian ready/authenticated/eligible/profile_binding_ready=true，active_runtime_count=0、blockers=[]；job `1a289b04e1c-774e-5a90` 实际succeeded/exit0。旧busy只能作为历史。原资格stdout Git blob `c0bb754d284cae65ab1c35da6e51ab2de5bd4352`。

同轮Kaggle T4 evaluate实际exit0，但qiqian/sunfo/tomas三个候选都ready=false、HTTP_ERROR；job `1a289b08ca5-774e-5a94`，stdout `3e8a54bdda42de4bc4312d7f285386f9d5ad8b38`。自动账户轮换=false；没有执行账户轮换、plan、allocation、model或配额/锁变更。

本轮还独立读取已保全的 [普通Colab接口及资产合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/af9c6f4cac7cdd53eab583ffe0f77c137e339eea/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/runtime_recovery_round4/colab_cpu_interface_20261218/INTERFACE_AND_ASSETS_ZH.md)：10:57那一版普通router的source上限256KiB，无独立Colab input upload/mount；runner在任务前施加RLIMIT_FSIZE，legacy单文件32MiB，已宣告research profile单文件128MiB。该冻结路线无法创建1.315GB原样MUNI文件，更不能据ready推断多GB媒体decoder可写入。本轮没有重新声称当前router与旧字节完全一致；负责runtime的并行任务正在核实当前可用route/环境。资格可用性、T4真正分配、权重预置、依赖环境、产物收集/释放是不同条件。

正常后续只能使用已验证存在的云端snapshot，或该服务正式支持并审阅通过的大输入预置/模型挂载路径。当前未发现或使用这样的媒体资产入口。不能更改限制、拆分/另造格式绕过文件限额，或把desktop路径写进Colab当成已挂载。Kaggle已有正式dataset/model输入机制的可能性也不等于当前HTTP_ERROR已闭合。

## 6. 最小后续方案：单个真实图像交付

本方案是具体待准入设计，**未执行，不是新增质量结论**。

1. 固定已经完成的learned-native FINISH结果为输入来源：科学源173b3411，完整结果证据commit `d015e2899823c67a1a5c29003fc692dbd348afa4`。其OUTPUTS.npz 114,992 B，SHA256 `5f18ae4949688139adccb6ea58757e0ef7084f4ac26bfe8a94cb1cc838b78b87`。固定使用其中由真实FINISH写出的 `terminal` member，选择已登记第一cohort的第一个generated feature，绝不按未来图像质量重新挑选。现阶段不提取新质量、不重新跑这2个MUNI forward。
2. 准备仅含该1×768 float32 feature及两条image统计向量的小输入包，绑定父NPZ/member/数组dtype/shape/字节SHA。其张量原始字节只有9,216 B；序列化开销与最终source/artifact包仍实际计量，不能只用这个理论payload数代替传输receipt。
3. 为Stable UnCLIP固定完整模型revision、model_index以及它要求的权重/config/tokenizer文件身份；存在完整合法本地/云预置snapshot才通过。在模型import前验证完整清单、准确依赖、device/dtype及可用资源。所有加载显式local-only/offline，不使用缺件时自动hf_hub_download的fallback。
4. 冻结一张图像、固定随机种子、scheduler、num_inference_steps、guidance、尺寸及输出格式。原MUNI UnCLIP closure没有外露步数控制；要做到可计量有界执行，需新小wrapper明确参数并单独审阅，不能冒充原默认采样已验证。可行的最小步数须依据实际scheduler准入，不能任意写1或2就保证能运行。
5. 真实成本分开记录：输入/模型加载，UnCLIP每次实际进入/完成的UNet调用，VAE decode、其他实际模块调用、墙钟/CPU/GPU/峰值显存和PNG写出；每个失败亦保留。独立只读读者核原始feature/stat/model/source绑定、实际调用账本、PNG头/尺寸/可解码性、完整输出hash。先验证交付接口，再另立独立内容质量协议。
6. 承认新的实际终端成本。当前owner的FINISH=2是**MUNI feature flow**两个CFG分支调用，不是Stable UnCLIP或“整个图像输出”的费用。真正媒体FINISH必须保留renderer费用/资源reserve并在原owner单位与新renderer账本间明确映射；不同backbone的NFE不能无说明相加当成等成本。现有HIA gate仍只验证原有限MUNI动作合同，不自动覆盖新renderer。

如果正常已存在snapshot不能提供，当前“无需新大下载”约束下就没有可执行的官方媒体解码路径。此时仍可继续CE/critic/预算/数据合同工作，但不能把原8张输入图、最近邻检索、伪造波形或768向量改名成生成媒体。新增decoder资产是具体未闭合项，不是延迟任务或反复空跑的理由。

## 7. 尚未闭合的精确项

- IMAGE_MEDIA_ASSET：Stable UnCLIP权重闭包、固定revision/hash与合法位置。
- TEXT_BASE_AND_ADAPTER：Gemma基础/tokenizer、GemmaE初始化、正确MUNI projector/LoRA加载及text stats；辅助codec与实际AR链语义不混淆。
- AUDIO_BRIDGE_AND_RENDERER：audio统计量、bridge decoder、AudioLDM完整闭包；其desktop精确cache直接查询未成功，不能隐去这个不确定性。
- VIDEO_SOURCE_AND_WEIGHTS：当前固定源无video入口/输出/时序合同；需要新模型设计与数据/权重，而非一个缺文件。
- MEDIA_ENV_AND_STAGING：上述pipeline依赖及精度/资源尚未通过；T4 ready优先用于正常路径，但不替代资产准入。
- TERMINAL_MEDIA_ACCOUNTING：把真实media renderer费用接入reserve/失败不退款/完成封闭状态；现有2NFE feature FINISH不能冒充整个模态交付。

这些项目是本次准入审计的可行动结论，没有被计作已关闭。所有原始请求、资格、失败、源码身份与现存资产清单随本目录保全，根分支由root统一发布。
