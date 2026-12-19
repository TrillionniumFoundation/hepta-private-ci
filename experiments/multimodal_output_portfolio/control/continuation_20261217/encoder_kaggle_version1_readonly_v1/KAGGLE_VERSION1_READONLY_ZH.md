# Kaggle EmbeddingGemma 2 Version 1：固定候选与四输入最小计划

状态：prepared only。普通 model-source 的真实源码调用链已闭合，模型资产和运行验收仍未完成。完整字段、拟议 argv、来源及全部 false 准入项在 KAGGLE_VERSION1_READONLY_PLAN.json；实际部署路径和限制结论在 ../encoder_resource_routes_v1/RESOURCE_ROUTES_ZH.md。

## 已知身份与准确缺口

候选是 `google/embeddinggemma-2/transformers/embeddinggemma-2/1`。它由 Google 官方 Kaggle 卡片中的 Transformers variation / embeddinggemma-2 / Version 1 和官方五段语法推导。官方页面还声明 Apache 2.0、740M、四模态、768 维。本次未获得完整 Version 1 API JSON，所以数值 model/instance/version ID、全部文件、总 bytes、实际 SHA 和当前账号的挂载许可均未验证。

直接页面和 API 工具读取没有可读正文；PUBLIC_LOOKUP_OBSERVATIONS.json 保存返回的工具文字，不能把检索失败解释成模型不存在、账号被拒或某个未观察到的 HTTP 状态。它不是原 HTTP bytes。

HF revision `f9972ac22e696a105c482202646979e33e4b5a1e` 的 15 资产、1525810627 B 和 advertised 权重 1488915288 B / LFS SHA 197a…仅作比较基准。没有本地权重 SHA，也没有 Kaggle=HF 的推论；同为 768 维不转移 MUNI/CLIP 坐标或 NDU 质量保证。

## 正常路径已核实到哪里

实际 ordinary account shell 分流到两个 private-input launcher/release；它们的 CLI 导入 CreateOnlyKaggleAdapter。实际 backing jobs 是 66760 B / SHA256 `5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef`。plan 的 immutable model refs 最终进入 SaveKernel.model_data_sources，完整记录见 SOURCE_SCOPE 和 INSTALLED_CHAIN_READS。70039 B 的 v13 副本和 57631 B 的旧 batch 都不代替当前普通实现。

实际 readiness 是认证加 targetless creation；base 另查 quota。不能要求旧 owned-notebook 枚举，也不能把 readiness 等同分配成功。创建和收取保持原 request/source/notebook version，未知提交不自动重发。notebook version=1 与模型 Version 1 分开验收。

## 最小只读资产协议

官方 SDK 固定 commit `0d773843bd91f26f34d1f61636ce4dec2f5a98c6`。先 GetModel、GetModelInstance、ListModelInstanceVersions 精确识别 Version 1，再 ListModelInstanceVersionFiles(version_number=1)。拟议每列表最多 4 页×100 条，仅跟随原 cursor，超限保留原件并报告未完整，不能扩大后假称原预算内完成。

实际 SDK 用 POST JSON 调用 `https://api.kaggle.com/v1/models.ModelApiService/<RPC>`；请求类的 REST endpoint 字符串不等于实际 SDK 传输。直接 web GET 的失败不构成 SDK 服务失败。所读 hepta-compute/batch parser 没有 model-files 子命令；官方 CLI 示例仅作协议参考，不授权绕过正常 H 入口，本机该 CLI 位置和版本未核。

ApiModelFile 类型只有 name、size、creation_date，没有 SHA 字段。metadata 后还须正常 provider Input 挂载和完整文件哈希。尺寸一致不能证明权重相同；挂载时再绑定 config/tokenizer/processor/template/pooling/normalization 的全部 bytes。

## 四输入 smoke：一次加载，四次有界编码

新的独立业务 ID、已审 source、固定 model-source。拟议 T4 / 600 秒，返回五个小文件，collect cap 16 MiB；这些是待正常 plan 评估的新任务规格，没有执行，也不提高任何旧任务或 provider 限制。最小 plan 不请求 internet，不临时 pip -U；缺依赖要先单独审正常环境准入。

| 输入 | 最小固定规格 | 真实验收 |
|---|---|---|
| text_01 | 短 UTF-8 文本，处理后≤256 tokens | 原文 SHA、前缀、token 长度、截断 |
| image_01 | 小 RGB 图 | 原 SHA、尺寸、实际 resize/crop/patch |
| audio_01 | ≤1 秒 mono 16000 Hz WAV | 原 SHA、原/实际 samples、重采样和截断 |
| video_01 | ≤2 秒片段，1 FPS，拟议 timestamps 0 和 1 秒 | 原 SHA、真实解码器与帧时刻/身份 |

这些输入尚未创建或哈希。加载 vision/audio 两塔一次，不允许 text-only fallback。各输出为 (1,768)，归一化前有限且非零，归一化后 FP32，拟议 L2 容差 1e-5。固定顺序的 headerless embeddings.f32le 大小 4×768×4=12288 B 是协议推导，不是已有文件；另保存 model_identity.json、input_identity.json、environment.json、smoke_receipt.json。

receipt 记录完整输入与模型/processor identity、实际 tokens/samples/frames、dtype/device/库版本、pooling/normalization、阶段耗时/资源观察、精确输出 bytes/SHA、原日志、实际 terminal/collection/release。模型或依赖缺失如实报告，不下载替代 checkpoint，不换模型。

## 依赖、资源与结论边界

候选源码版本为 SentenceTransformers 6.1.0（b0bf39968ba461c34b29372144794eff1be06f6d）与 Transformers 5.19.0（c4c4605f961877852b89b97478536bb3a26b6fd1），Python≥3.10。具体交集和 image/audio/video extras 在 PLAN。它们不是已安装 lock、ABI 或最小解码器证明，固定 Kaggle image 里的实际安装情况仍未知。

只有观察到实际 native BF16 支持才用 BF16，否则 FP32，不用 FP16。744371512 参数对应 FP32 参数存储 2977486048 B 是推导，未包含激活、解码、load copy 和框架，未测 peak RAM/VRAM 或 600 秒能否完成。文档 context 8192；config 262144 不作为已验证长度。

正常 provider 预先挂载只读模型输入是 source 支持的条件路线。只读输入不增长 child 文件；实际 mount、访问和资源仍待观察。child 内下载大文件仍受真正 FSIZE，不能拆权重、改 profile 或借此改限。

source_closed 仅限窄普通参数/模块身份链。resource、model_identity、dependencies、four_modal_encoder、downstream_ndu 全部 admitted=false。四输入成功也只证明 encoder 工程接口，不证明生成、训练或最优 NDU 策略。

## 主来源

- [Google 官方 Kaggle 卡片](https://www.kaggle.com/models/google/embeddinggemma-2)
- [固定 SDK 模型类型](https://github.com/Kaggle/kaggle-sdk-python/blob/0d773843bd91f26f34d1f61636ce4dec2f5a98c6/kagglesdk/models/types/model_api_service.py)
- [固定 SDK HTTP](https://github.com/Kaggle/kaggle-sdk-python/blob/0d773843bd91f26f34d1f61636ce4dec2f5a98c6/kagglesdk/kaggle_http_client.py)
- [固定 Transformers 模型文档](https://github.com/huggingface/transformers/blob/c4c4605f961877852b89b97478536bb3a26b6fd1/docs/source/en/model_doc/embedding_gemma2.md)

文件级 SHA 和阅读范围见 SOURCE_EVIDENCE.json。实际安装源码是 ROOT 通过正常只读 H 取回的原件，本审只读副本，0 H、0 provider 调用、0 runtime、0 weights、0 imports、0 inference、0 training、0 ref writes。
