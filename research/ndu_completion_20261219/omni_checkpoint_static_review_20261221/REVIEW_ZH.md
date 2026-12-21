# Omni-Diffusion 固定来源的加载与依赖审阅

## 结论

固定主检查点为 lijiang/Omni-Diffusion@2233ee1ae2aa2b63e00466197afdeea0ca9e0901。八个源码/配置文件已按原 SHA256 与 Git blob 核对。原样代码存在重复加载、非固定音频下载、构造中安装 requirements、音频 BF16 硬编码等具体问题。它们应在新的兼容候选中逐项显式修正并保留补丁；当前没有安装包、导入模型、下载模型权重或运行推理。

根端后来选定的 FunASR 1.4.30 wheel 是新候选来源，不是原作者环境证明。本审阅按其固定 URL、1040926 B 和 SHA fdf2ab3c6c0e63fead5def2f555894894e34576ba739e6292265f598d959f53f 只下载并解包，同时读取 SenseVoiceSmall@b89267fa807589e4cdafce084da4ed022326d062 的 config.yaml/configuration.json/requirements.txt。唯一字节获取作业 1a2993fbe8f-d253-439e 的权威终态为 succeeded/0、output_complete/durable/terminal_confirmed；实际没有安装或执行这些包。

## 最小加载约束

| 组件 | 可证实约束 |
|---|---|
| Transformers | checkpoint config 与官方 Omni requirements 固定 4.51.3 |
| Hugging Face Hub | TF 4.51.3 要求 >=0.30,<1；现有1.33不在范围内 |
| tokenizers | >=0.21,<0.22；0.21.4 有官方 cp39-abi3 manylinux x86_64 wheel |
| safetensors | >=0.4.3 |
| Accelerate | TF 4-bit 门 >=0.26；Omni 官方项目更强地要求 >=1.1.1 |
| bitsandbytes | TF 4-bit 门 >=0.39；0.51.0 官方构建表包含 CUDA13.0–13.5/sm75 |
| Torch | TF >=2.0，bnb0.51.0 >=2.6；根端观察2.14.1+cu130满足声明下界 |
| 普通 TF 依赖 | filelock、numpy、packaging、PyYAML、regex、requests、tokenizers、safetensors、tqdm |
| 音频构造 | 固定FunASR及OmegaConf、NumPy/Torch、librosa、kaldiio、rapidfuzz、six、SentencePiece；真实波形特征还需已验证fbank后端 |

这些是来源声明和静态调用约束，不是一个已安装通过的完整 lock。所选 FunASR wheel 的完整 METADATA 单独保留；普通安装应正确解析其基础/传递依赖，不能把这里的局部调用清单冒充全部安装依赖。

DreamTokenizer 是 regex + Python 字节级 BPE，读取 vocab.json/merges.txt，自身没有 SentencePiece/tiktoken 调用。音频 tokenizer 则确实是 SentencepiecesTokenizer，二者应分别处理。官方项目 requirements 同时服务训练、评测、图像/语音解码，不应整体盲装到最小加载候选。

## 主模型的确定问题

1. DreamPreTrainedModel.from_pretrained 先把 superclass 返回值解包为二元组，任何异常后再次完整加载。TF4.51.3 默认返回一个model，output_loading_info=True才返回二元组。默认加载成功也可因解包错误触发重载。根端选择显式单次调用补丁；只在调用端打开loading_info并没有修复宽泛重试。
2. Deepspeed 是模块顶层硬导入，唯一使用在 gradient_checkpointing and training 分支。推理候选可以把真实导入移入该分支；不需要伪模块。
3. DreamDecoderLayer 硬接 DreamSdpaAttention；FlashAttention helper 没有被调用。ALL_ATTENTION_FUNCTIONS 在TF4.51.3确实导出，Cache接受无参数构造。未证明任意5.x接口一致。
4. output_attentions=True 会进入 manual attention，并把mask加到logits；不能将布尔mask与SDPA的语义未经核对就视为相同。
5. 普通forward直接使用position_ids与attention_mask；自定义generate走forward_dream，不是所有自回归接口的替身。应固定实际入口、长度/步数/温度/算法，而非依赖默认512步。
6. _sample强制保留history，另收集all_logit索引；显存不只是参数。sample_tokens会在Categorical异常后转argmax；质量实验需要明确记录这种分支。

## 音频构造与固定 FunASR 的闭包

DreamBaseModel 总是 AudioEncoder()，包括文字请求。其构造忽略传入model_dir，重新 snapshot_download("FunAudioLLM/SenseVoiceSmall")，不传revision/local_files_only，再调用build_model(...,trust_remote_code=True)。主检查点的固定revision不能自动约束它。

在选定1.4.30 wheel中，download_model默认hub="ms"，但对已有本地目录先解析configuration/config。trust_remote_code=True且requirements存在时调用install_requirements；该函数使用PATH上的pip或uv执行install -r，并且安装返回False不被download_model拒绝。随后动态导入remote_code（默认"model"），失败主要打印记录。这些都是实际代码路径，不是推测。

本次固定SenseVoice requirements只有96B，却含 numpy<=1.26.4、gradio、huggingface，以及torch/torchaudio/modelscope/hub/funasr。不能在Python3.13隔离栈中允许构造时隐式安装它，再宣称环境仍由5个主框架pin决定。应显式关闭此构造副作用，使用已核对的本地配置和已注册的固定HF类。

FunASR包初始化会递归尝试导入整个包并捕获异常。import funasr成功不代表所需registry齐全；需核必需项及get_import_errors。load_utils顶层依赖kaldiio/librosa，还会尝试ffmpeg -version；选定wheel的fbank helper优先TorchAudio，否则尝试kaldi-native-fbank，均不可用时到实际特征提取才失败。TorchAudio若存在但ABI破坏也不能等同于“可选未安装”。

config.yaml要求SenseVoiceEncoderSmall、WavFrontend、SentencepiecesTokenizer；前端80mel、lfr_m=7，故输出560维。configuration.json把bpe.model、am.mvn、model.pt映射到构造参数。SentencePiece构造实际加载bpe文件，并提供CTC词表大小；不读取外部音频不等于可以略去这些构造资产。

load_pretrained_model默认ignore_init_mismatch=True，先保留完整dst_state，只有匹配键才替换，再strict=True加载。因此strict成功不证明每个参数来自checkpoint。根端看到主index有921个audio键是有用起点，仍须实际每键/shape与loading_info核对，不能用随机音频模块补缺后宣称完整多模态。

## F16 与设备边界

AudioEncoder.forward强制特征为BF16；SenseVoiceEncoderSmall.forward又用BF16的sequence_mask，forward_fsmn将inputs乘mask再送Conv1d。主from_pretrained的torch_dtype=float16不能自动改掉这两处。若特征改F16而mask仍BF16，中间类型提升可能与F16卷积权重不符。新的F16候选应使两者服从明确的计算dtype，并核全部音频Linear/Conv1d/投影器实际dtype。

inference_encode按构造时kwargs["device"]搬移特征与长度，不自动跟随HF device_map。build_model还重置Python/NumPy/Torch随机种子并设置Torch线程数。这些副作用应记录或在明确补丁中消除。

此AudioEncoder接受已经提取的特征序列；不能直接把原始一维波形当成它的输入。真实图片/波形输出还需要官方项目指定的MagVIT与GLM语音tokenizer/decoder。主检查点的模态token生成不等于完整媒体解码，更不构成视频模型或四模态训练的证明。

## 原件与一手引用

SOURCE_INVENTORY.json固定主八文件。official/保存TF4.51.3的dependency_versions_table、setup、quantizer_bnb_4bit、Cache片段和modeling_utils，以及官方Omni requirements快照。dependency_sources/保存固定wheel相关模块、METADATA、SenseVoice三配置和完整远端清单；其中MANIFEST.remote.json描述远端完整458文件，**不是本地子集闭合清单**。本地完整范围另由本目录MANIFEST给出。

主来源：
- https://huggingface.co/lijiang/Omni-Diffusion/tree/2233ee1ae2aa2b63e00466197afdeea0ca9e0901
- https://huggingface.co/FunAudioLLM/SenseVoiceSmall/tree/b89267fa807589e4cdafce084da4ed022326d062
- https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/dependency_versions_table.py （blob86cc5debec712fb82446d85cac7a7ec063644fe7）
- https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/quantizers/quantizer_bnb_4bit.py （blob7fb9176c4673a009914600ae47068c22826739d2）
- https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/modeling_utils.py （blobf51a0c1f8d0eeaf5f0c86a6a8b8610e29c21564f）
- https://github.com/MiG-NJU/Omni-Diffusion/blob/main/requirements_ds_gpu.txt （读取blobe2e461cb73929730d92f3f6a1acd91fce8cbfea5；不是HF固定revision）
- https://pypi.org/project/tokenizers/0.21.4/ （manylinux x86_64 wheel SHA51b7eabb104f46c1c50b486520555715457ae833d5aee9ff6ae853d1130506ff）
- https://huggingface.co/docs/bitsandbytes/v0.51.0/en/installation （所读构建表只支撑兼容候选，不支撑已运行成功）

全文阅读覆盖modeling_dream、generation_utils、tokenization_dream、三个主配置与projector；modeling_sensevoice审阅覆盖imports、完整AudioEncoder/build_model以及相关encoder mask、inference_encode/Conv1d路径，不声称逐行审完所有ASR训练损失/搜索代码。FunASR固定wheel审阅覆盖上述直接导入、loader/registry和前端tokenizer依赖；不声称动态自动导入的全部459成员都已运行验证。所有模型/张量/采样/native/训练执行次数为0。
