# Omni 原始检查点的 RAM 流式加载候选

## 当前状态与交付边界

这是 SOURCE ONLY 设计与三个函数模块，不是已经通过的模型加载器。候选只经过源码阅读和 AST 检查；没有导入候选、构造模型、下载任何检查点张量、安装依赖或提交云作业。固定普通 NF4 小矩阵探针的成功仅提供已有环境兼容证据。

三个模块分别负责：`meta_candidate.py` 的真实依赖、文本/音频资产与全键 meta 构造；`stream_reader.py` 的原四个 safetensors 完整顺序读取及 SHA；`install_candidate.py` 的逐张量 F16/NF4 安装与最后提交。当前故意没有网络入口、依赖安装器、CLI 或云调度器；它们需要后续独立冻结的调用层，不应直接用于正式作业。

## 资源合同及读取范围

已有官方 research-3600s-128m-v1 合同 SHA 为 `9f75cbf3fc26a1b8f99e79fd89c6446f5d021cd4e94cfc6bcab66dcbc9143eb3`。以实际 RESOURCE_CONTRACT 的完整值为准：单文件/工件上限 134217728 B、输出上限 8388608 B、墙钟上限 3600 s。本文及候选不修改任一限制、release、profile 或管理 journal。

已读普通 remote_runner.py（16690 B，SHA `33fbb94bd16a5c652ccae44cc5494966f8fa5744efa5c1e8702de7ad77e89778`）显式设置 RLIMIT_FSIZE，并核墙钟、输出和工件；未在该普通公开 HTTPS 路径发现总 HTTP 输入字节限制或显式 RLIMIT_AS/RSS。这一源码事实不代表宿主没有继承的 rlimit、cgroup 或供应商内存限制。正式资格必须读取其实际值；不够则保留失败并停止，不能放宽限制。private-inputs 的额外小归档/CPU 合同不移植为普通 HTTPS 分支的规则。

正常方案是响应流进入有界 RAM，再安装成参数；不创建权重文件，不使用 memfd、虚拟文件、拆文件写盘或关闭限制。没有重新打包量化检查点。原四个完整文件各读取一次，整体身份逐项按原 LFS SHA 检查。

## 固定原件与模型范围

检查点为 `lijiang/Omni-Diffusion@2233ee1ae2aa2b63e00466197afdeea0ca9e0901`。模型原头部有 1260 个 BF16 键、8037762367 个元素；`model.audio_model.` 前缀为 917 键，`model.audio_projection.` 为 4 键。旧头部报告的 audio=921 指两者合计。

四 shard 共 16075690238 B；其中张量数据 16075524734 B，8 B 长度前缀加 JSON 头共 165504 B。另有 127992 B 的 index；不能把含 index 的 16075818230 B 写成四 shard 总量。已取得的头部不等于已经验证整个 LFS 文件。

候选采用已审的 local-audio-compatibility v2 两源码：真实 AudioEncoder/SenseVoiceSmall 及 projection 保留；固定本地配置、BPE、CMVN；模型本体不再下载 SenseVoice 的单独 model.pt，不改变进程 seed/线程，不用空音频类替代。全部音频参数必须由主 HF 检查点相应键填入。

`tie_word_embeddings=false`：176264×3584 的 embedding 与 lm_head 分别加载，不能合并。候选明确选择 eager attention，196 个 decoder q/k/v/o/gate/up/down 矩阵使用 NF4、F16 compute、double quantization；audio encoder、audio projection、embedding、lm_head 和其余参数使用 F16。它是一个新兼容部署变体，不声称与原 BF16 输出等同。

## 零权重资格必须先于完整读取

零权重阶段安装范围、包 hash 和启动环境另行审阅冻结。候选要求已有成功探针对应的 CPython 3.13.18、Torch 2.14.1+cu130、NumPy 2.4.6、Transformers 4.51.3、Accelerate 1.6.0、bitsandbytes 0.51.0、Hub 0.30.2、tokenizers 0.21.4，加固定 FunASR 1.4.30。缺依赖不得在模型构造异常后隐藏安装或自动重试。

实际 FunASR 1.4.30 import 会记录被捕获的子模块异常；必须保留 `get_import_errors()`，逐一核对这里用到的四个 registry 类，而不能以顶层 import 成功代替真实 AudioEncoder 可构造。直接路径还需要 kaldiio、librosa、omegaconf、SentencePiece 和可用 fbank 后端；暂不把全部 FunASR 训练/其他模型 requirements 装入。

旧成功探针只查询过 torchaudio 2.11.0+cu130 metadata；其与 Torch 2.14.1+cu130 的 ABI 未被验证。FunASR 的 fbank 会捕获 torchaudio 导入异常并尝试 kaldi-native-fbank；后者当时 metadata 缺失。零权重资格必须验证实际后端并运行一次真实 WavFrontend，任何必要新增 wheel 均须先固定版本、来源、hash。记录实际后端，不把 fallback 当作原环境等价。

资格使用真实三音频资产，验证 CMVN [2,560] F32/CPU、BPE 25055、前端 560 维；一秒 440 Hz 合成波形只跑非神经 fbank/LFR/CMVN，保留原 dither。它不调用 encoder、transformer、生成或真实 ASR。该前端 probe 的数值不被当作模型质量结果。

真实 DreamTokenizer 必须从固定本地 vocab/merges/added tokens/config 构造，长度 176264，实际编码固定短文本并核 ID 域。原 generation_config.json 的 mask_token_id=null，而 model config 为151666；候选保留文件值，并单独验证原默认 from_model_config 路径的有效 mask，不悄悄修改原文件。

meta 构造采用 no_init_weights 加 init_empty_weights(include_buffers=False)，随后强制 state 键与全部 1260 原头部精确一一对应、shape 全同、全部参数 meta、无意外 tied 参数。保留真实非持久 buffer；29 个 DreamRotaryEmbedding 的 inv_freq 是 F32，original_inv_freq 是非注册 alias。不会先创建随机完整权重再替换。

## 完整原文件的提交门

正式读取层必须固定 index、全部原小源与 v2 补丁、三音频资产、文本资产、已保存头部及包/runtime 身份，先有独立真实资格退出收据。这里没有虚构 HF `output_loading_info`：自定义加载返回自己的全键/shape/原 SHA 报告。

每个原 HTTPS GET 要使用正常 TLS 校验、identity 编码和流式响应，记录实际响应/跳转元数据；禁止自动 retry。网络 read 有限超时，外部进程仍受原 3600 s 合同约束。所有源身份和资源值必须在前后复核。打开响应的 callback 尚待实现审阅。

reader 同时检查原头 SHA、JSON 无重复键、BF16/shape/offset 与固定 index 相同、数据区无重叠/缺口、长度/EOF 正确；每次最多保留一个张量 bytearray，read chunk 上限 4 MiB。完整 shard SHA 通过前，已安装张量仍标为 uncommitted。任何短读、额外数据、非有限值、F16 溢出、安装错误、日志失败或全文件 SHA 不符都立即失败；不能沿用部分模型做推理。

原 BF16 tensor 通过 `torch.frombuffer` 零额外拷贝视图，再显式转 CPU F16。两种源值都检查 finite，禁止静默 clamp。对 decoder 使用固定 TF4.51.3 `Bnb4BitHfQuantizer.create_quantized_param`；其余使用 Accelerate `set_module_tensor_to_device`。TF 的 preprocess_model 是原地修改且此子类返回 None，不能覆盖 model 变量。

最终须全 1260 键安装、四原 SHA 均通过后，逐 buffer 保持原 dtype 移到 CUDA，显式修复29个 RoPE alias；前端 kwargs 中的 CMVN 保持 CPU。不调用整个 model.to(...) 以免破坏 NF4 或误转 F32 buffer。再核全部模型 parameter/buffer 不含 meta/CPU、distinct head/embedding、真实 tokenizer/generation config，生成独立提交报告。

候选 root-forward hook 只是意外调用保护，不是沙箱或所有子方法的安全边界。零权重 Q 作业先取得独立真实 OS 退出；后继 L 加载和预先固定的首次生成必须在同一个受管进程中完成，按 `LOADING → READY → GENERATING → FINISHED` 顺序推进。四原 SHA、1260键和最终 ready 日志全部成功才进入 READY；此前不暴露推理路径，失败不得运行子模块。合并 L/生成阶段结束才取得真实 OS 退出，不能虚构加载进程退出后仍保有其 RAM/CUDA 模型；持久 worker/RPC 不属于本候选。

按固定 bitsandbytes 0.51.0 `quantize_4bit/quantize_blockwise` 源码，CUDA 输入的五个 QuantState 张量（absmax、code、offset、state2.absmax、state2.code）应与 packed parameter 同处 cuda:0。安装逐项记录 device/dtype/shape 并核设备及 finite；不以仅检查 packed weight 在 GPU 代替统计张量的设备核验。

## 内存账本与适用范围

从保存头部仅做整数算术：196 个 decoder 矩阵共6525288448元素，原始4bit packed数据3262644224 B；其余F16参数3024947838 B。合计6287592062 B只是参数载荷下界，尚不含NF4统计、quantization workspace、CUDA context、allocator保留、buffer和激活。

最大单个原张量是 head/embedding，各1263460352 B；largest decoder BF16 matrix135790592 B。CPU瞬时预算至少含一个原bytearray加一个同大小F16副本，以及4MiB读取块、分块finite检查、导入/前端开销和allocator余量。GPU还需当次未量化矩阵、量化统计和临时空间。已有T4空闲显存15527116800 B不能替代实际加载峰值测量。

零权重资格只解决依赖/真实类/资产/结构；完整加载只解决身份与放置。后继固定 ASR/文本调用须单独保留输入、输出、实际显存和费用，不能由 loaded 推断质量。图像输出、语音输出的独立 codec 尚未加载，视频路径也未闭合。本候选不宣称全模态已可用、加速或计算费用按被更新 token 比例下降。

## 一手源码

主要 API 来源及返回文本身份写入 SOURCE_BINDINGS.json；private API_SOURCE_RECEIPTS 保留原连接器回包。TF4.51.3 的 quantizer/base/integrations/modeling_utils、Accelerate1.6.0 的 meta/setter、bitsandbytes0.51.0 的 Params4bit 都按固定 tag/blob 阅读。部分回包为函数摘取，capture SHA 与完整 Git blob 分别记录，不把摘取内容当完整源码文件。
