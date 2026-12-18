# 普通 Kaggle model-source 路线：实际部署源码闭合

状态：本次只读源码与公开元数据审计。普通 `--model-source` 参数到实际 `SaveKernel.model_data_sources` 的窄调用链已闭合；实际资源准入、Version 1 全部资产身份、挂载、依赖导入、四模态前向和下游 NDU 接受仍均为 false。未调用 H、evaluate、plan、execute、collect，未分配资源或下载权重，未读凭据，未修改 profile、限制或 refs。

## 1. 实际普通入口与选中的 release

`/home/qian-qi/.local/bin/hepta-compute` 的普通、非 adoption 分支交给已读 base Launcher，再调用 `/home/qian-qi/.local/bin/hepta-kaggle-account`。实际 1076 B shell 的 SHA256 是 `38019d7c7fbdf23d07c22e81e40a8e5ea5a15c7cf90e919888e172ae2410d59b`。下表路径来自该原件及两个实际 launcher；未用同机历史副本推断。

| 账号分组 | 实际 account_launcher.py | 其设置的实际 batch release |
|---|---|---|
| qiqian、tomas | /home/qian-qi/.hepta-kaggle-adoption-releases/ordinary-account-private-inputs-196d-20261203-v3/account_launcher.py | /home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-196d-20261203-v3 |
| sunfo | /home/qian-qi/.hepta-kaggle-adoption-releases/ordinary-account-private-inputs-nbm-20261204-create-ref-v1/account_launcher.py | /home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-nbm-20261204-create-ref-v1 |

普通 source 链为：plan 冻结 `intent.kaggle_model_sources` → base `kaggle_submit_args` → 实际 account shell/launcher → 选定 release 的 `hepta_kaggle.py` → `CreateOnlyKaggleAdapter.submit(model_sources=...)` → `values.model_data_sources` → 实际 transport 的 `kernels.KernelsApiService / SaveKernel / ApiSaveKernelRequest`。公共模型引用不是源码上传中的权重内容，也不是返回产物。

两个实际 CLI 原件均为 10637 B、SHA256 `a7c0f17d16f1f7cde6a8687998f1d471f1b5f20db35a5bb2905ef862e0efc3de`；两个 CreateOnly 原件均为 19000 B、SHA256 `cf47a57c22447a2b018d9613dc4b52a6b7bfa30eb76a6a0f930a8d5a11f7d5d1`。两个分组各自 transport、contract 原件的完整身份见 SOURCE_SCOPE.json 和 INSTALLED_CHAIN_READS.json。

实际 backing `kaggle_jobs.py` 为 **66760 B**、SHA256 **`5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef`**。ROOT 对两个实际路径的 file_info 给出相同身份；本审独立核对了完整传回的 qiqian/tomas 原件，并读相关 receipt、ref、status/resume、manifest、artifact 函数。不冒称又传输了第二份 sunfo 全字节，也不冒称审计了每个第三方包的全部实现。

此前 70039 B 的 v13 jobs（SHA b361…）及 57631 B 的旧 batch jobs（SHA 44405…）保留为历史证据，均不是此 shell 当前选中的 ordinary backing source。`qiqian input-diagnose`、signed adoption、private dataset input-*、recovered cache 导入均不属于本方案。

## 2. 正常生命周期及边界

实际 readiness 是 `authentication_and_targetless_creation_protocol`，明确 `inventory_verified=false`、`quota_checked=false`、`allocation_guaranteed=false`。正常 base probe 另行核认证、配额和本地 reservation；不能把旧的 owned-notebook 枚举作为当前协议的必备门，也不能把认证成功当成分配成功。

正常 plan 冻结 source SHA、完整意图、model refs、产物、timeout、账户和 900 秒 lease。实际创建协议是 `SaveKernel.targetless-new-title.v1`，使用新 title，不向已有 id/slug 提交；源码的 `atomic_create_only=false` 必须如实保留。实际 submit 要核返回的原 owner/ref、数值 ID 和 notebook version=1；已有请求包括 UNKNOWN/SUBMITTING/REJECTED 不会自动重发。

GPU image 在实际 CreateOnly 意图中固定为：
`gcr.io/kaggle-private-byod/python@sha256:151618ddd491958a87b4badd21e5e9fb646f408ad4582dcdde1c331f53864d71`。
这不证明 image 已含 EmbeddingGemma 2 所需依赖。没有运行导入探针。

正常 inspect 保持同一 provider request 与原 notebook/version/source。正常 collect 要求实际 REMOTE_TERMINAL，先保留日志；成功产物以原 session 完整路径 catalog、完整 execution manifest、普通 HTTP 长度和本地完整 SHA 核验。CreateOnly override 在显式 manifest 模式下把显示 basename/size 冲突记 warning，不能把 warning 消失当哈希证明。原 notebook version 与模型输入 Version 1 是两个独立身份。

正常 router collect 最大 1 GiB；底层 adapter 64 GiB 的接口范围不授权扩大任务。四输入候选仅提议返回 16 MiB 以内小原件，绝不回传权重。生命周期入口、字段和拟议 argv 均在 KAGGLE_VERSION1_READONLY_PLAN.json。execute/inspect/collect 不带 `--json`；evaluate/plan 支持该参数。

## 3. 32 MiB 的正确作用域

已读 Colab runner 把 profile 的 max_artifact_bytes 同时施加为 child 的 RLIMIT_FSIZE；因此该 child 新建或扩大的下载文件、缓存、checkpoint 同样受限，不能称“只限返回产物”。已有只读文件读取不属于文件增长。不得通过拆权重、改 profile 或修改限制来绕过它。

普通 Kaggle 的实际源码把模型引用送入 provider input 声明。官方 Kagglehub 文档说明 notebook Input 资源可由 Kaggle shared cache 提供；**如果**正常 provider 在有界 workload 之前挂载这些只读输入，模型读取就不是 child 新建 1.49 GB 文件。这个条件推论不等于本账号、本 Version 1 已实际挂载。当前 mount path、权限、asset bytes、缓存可用性、container 限额及工作负载限制尚未观察。

实际选中 CLI/CreateOnly/backing jobs/transport 的全文文本检查未见 resource/RLIMIT_FSIZE setter；该负面范围仅覆盖这些已读文件，不证明整个 provider、host、container 或科学子程序没有限制。当前正常 Colab router 不接受 model/input refs，也没有已验证的可复用完整权重，因此不能直接把 Kaggle 路径外推给 Colab。

## 4. 固定模型与四输入最小下一步

候选引用是 **`google/embeddinggemma-2/transformers/embeddinggemma-2/1`**，由 Google 官方 Kaggle 卡片的 owner/model、Transformers variation、Version 1 与官方五段语法推导。公开卡片可读；数值 model/instance/version ID、完整文件清单、Kaggle 资产 hashes、该账号可访问性和实际 Input 挂载仍未取得。

HF revision `f9972ac22e696a105c482202646979e33e4b5a1e` 的 advertised 1488915288 B 权重及 LFS SHA 197a…仅作比较基准；没有把它转移成 Kaggle 的实际资产身份。官方 Version files API 类型只列 name/size/creation_date，不含 SHA 字段；后续必须对正常挂载的完整文件实际哈希。公开 API/web 读取失败只证明这次检索未获数据，不证明模型不存在或账号被拒。

最小候选 smoke 是一次加载完整 vision/audio towers，依次编码固定短文本、小 RGB 图、≤1 秒 mono 16 kHz WAV、≤2 秒视频的显式两个采样时刻。四个原输入和处理后输入都要记录完整身份，分别得到有限、非零、归一化后的 (1,768) FP32 向量。模型、processor、环境、真实采样/截断、成本、原始日志、terminal 和 release 证据都要保留。输入目前只是规格，未创建、未取 SHA、未执行。

依赖候选锁到 SentenceTransformers 6.1.0 与 Transformers 5.19.0 的已读源码版本，实际 wheel/ABI/CUDA/解码器和固定 image 的安装状态仍须验证。只在设备实际支持时用 BF16，否则按 FP32 估计；FP16 不准入。按 744371512 参数推导的 FP32 参数存储 2977486048 B 不是 peak RAM/VRAM。600 秒只是待正常 plan 审查的候选时限，未证明能完成加载和四次编码。

没有继承 MUNI/CLIP 坐标基底或已有 NDU/质量保证。即使四输入 smoke 成功，也只是 encoder 接口工程证据，不是生成、训练、最优动态控制或全模态大模型接受。

## 5. 来源与未执行项

实际安装源码来自 ROOT 保存的正常 H 原件，路径在 `publication_queue/runtime_resource_read_20261218/`；原 transport JSON 保留完整版本与分块身份。本次只读副本，没有调用那些模块。base 原 Git blob 是 `7b440647992d6a19747b72552a3be602a9542584`。可发布身份表见 SOURCE_SCOPE.json；逐文件本地核验见 INSTALLED_CHAIN_READS.json；外部固定源码 URL/SHA 见 SOURCE_EVIDENCE.json。

公开主来源：[Google 模型卡片](https://www.kaggle.com/models/google/embeddinggemma-2)、[Kaggle model_sources 语法](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels_metadata.md)、[固定 Kagglehub README](https://github.com/Kaggle/kagglehub/blob/03c1f544fb5e87019f5d77e4fc129455aa573278/README.md)、[固定 SDK 模型类型](https://github.com/Kaggle/kaggle-sdk-python/blob/0d773843bd91f26f34d1f61636ce4dec2f5a98c6/kagglesdk/models/types/model_api_service.py)。

本报告 supersedes 早期仅凭 public/v13/旧 batch 判断的同名稿；旧 Git blobs 保留。SOURCE_SCOPE/PLAN 明确 source_closed=true 与所有 live admitted=false。ROOT 最新已恢复正常管理入口、同一旧 Colab 业务进入 inspect-v5；那是独立业务的实际进展，本报告没有执行或重放它。
