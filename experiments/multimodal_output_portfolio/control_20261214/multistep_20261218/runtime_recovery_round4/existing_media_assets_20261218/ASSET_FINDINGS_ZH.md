# 已部署 MUNI 媒体资产与下一轮独立内容审计

已部署的 CLIP 图像编码器、MUNI 图像 encoder/flow decoder、原归一化统计和 CPU 环境可以复用到一批新图像。当前审计范围中只发现原来的 8 张图；真实文本、音频、图像媒体解码所需的外部模型没有在这些已命名位置形成可用资产绑定。

只读 inventory job 为 `1a288f788f5-774e-525f`，UTC `2026-12-18T11:44:15Z`，实际 succeeded/exit 0，stdout 18719 字节、stderr 0，完整输出无截断。脚本只用标准库读取元数据，内部观测时长 0.032158678863197565 秒；没有模型导入、forward、网络请求、资产下载或文件写入。外部 H 监督为这个只读查询申请 60 秒、512 MiB、CPU 100%、nice 15，没有改全局账户、环境或资源限制。原始请求、状态、标准输出和失败的首次只读传输均保留于 execution。

## 1. 当前可以直接复用的资产

原资产根：
`/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1`。

| 组件 | 实际绑定与观测 | 复用范围 |
| --- | --- | --- |
| 原 Python venv | Python 3.12.3；torch 2.14.1+cpu、torchvision 0.29.2+cpu、numpy 2.4.6、Pillow 13.0.0、einops 0.8.2 | 已有 CPU float32 路线 |
| OpenAI CLIP ViT-L/14 | assets/ViT-L-14.pt，932768134 字节；历史准入 SHA256 b8cca3fd41ae0c99ba7e8951adf17d267cdb84cd88be6f7c2e0eca1737a03836，当前文件 stat 已读 | 新图像的原始 768 维特征 |
| MUNI-PoE | assets/muni_poe.pth，1315848919 字节；历史及本轮 preflight 已验证 SHA256 067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523，当前 stat 已读 | 原始各特征模块；本 inventory 没有再载入权重 |
| 图像归一化 | unclip_img_mean.pt 和 unclip_img_std.pt 存在；已冻结原文件及张量散列 | 维持训练时特征基底 |
| 官方图像变换及视觉类 | sources/upstream/clip_loader.py、clip_model.py 与 quality_components.py 已绑定 | 原 RGB、Resize/CenterCrop、ToTensor/Normalize；视觉模型 CPU float 行为 |
| MUNI 原图像模块 | image encoder 28 张量、29924864 参数；image decoder 75 张量、69275136 参数 | 现有加载器逐张量匹配原 inventory，不替换骨干 |

本 inventory 只读取当前大权重 stat，完整权重 SHA 的本次依据来自已经完成的同日 preflight 和科学准入；这里没有重复宣称再次计算大文件 SHA。新的科学 launch 仍应按冻结准入重新验证必要绑定。

## 2. MUNI 内部模块和完整媒体解码必须分开记账

从与运行端 SHA 相同的不可变 tensor inventory（Git blob `3b1c2d1482725c14e262954bd5bbf210c3019a39`）按 WEIGHT_MAP 的真实 container + prefix 统计：

| 已存在的内部模块 | 张量数 | 参数/元素数 |
| --- | ---: | ---: |
| audio encoder | 28 | 29924864 |
| audio MLP decoder | 45 | 41918976 |
| text encoder | 28 | 29924864 |
| prior backbone | 47 | 42117120 |
| text decoder 组 | 441 | 85816064 |

text decoder 组中的 364 个 LM 张量、13045760 个元素全部是 lora_A/lora_B；另外 77 个 projector/统计张量有 72770304 个元素。它们不能证明完整 Gemma-3-1B 基础模型已部署。audio MLP 的输出是训练特征空间中的 768 维向量，仍需要后续媒体解码。

执行脚本中最初的 alias 分组辅助字段把模块别名与 checkpoint key 的字段直接比较，故将全部 692 张量标成 other。这一字段不表示模块缺失。原生输出保持不变；[PREFIX_RECONCILIATION.json](PREFIX_RECONCILIATION.json) 使用真正的 WEIGHT_MAP prefix 纠正该解析，并逐组与原 summary 的张量数、元素数、字节数完全相等。没有为此重跑模型或重载 checkpoint。

## 3. 完整输入/输出链需要的额外组件

以下链路由部署绑定的官方 MUNI commit `581bcab7921f2046342c294dc4559c806d5e301c` 中 README、data-prep features.py、models.py 和 base.yaml 支持。审阅的原件与 Git blob 见 [OFFICIAL_SOURCE_BINDINGS.json](OFFICIAL_SOURCE_BINDINGS.json)。

| 角色 | 官方所需资产/行为 | 本次已命名部署位置中的状态 |
| --- | --- | --- |
| 原始文本输入 | EmbeddingGemma-300m，经 SentenceTransformer、normalize_embeddings=False，再用 gemmae_text_mean/std 标准化 | 没有绑定；相应统计文件也未出现在任务 assets/small |
| 文本媒体输出 | Gemma-3-1B、gemmae_3.pt/projector，原生 token 生成及 tokenizer；MUNI 文本 adapter/LoRA 还需按其原配置装配 | 基础模型、外部 adapter 文件及库未形成可用绑定 |
| 原始音频输入 | CLAP HTSAT-base 分支和投影、clap.pt；lightweight_audio_ae 的 encoder 将 512 维桥接到 768 维；48 kHz、10 秒 crop/pad；audio mean/std | 没有绑定 |
| 音频媒体输出 | 去标准化后，lightweight_audio_ae 的 decoder 将 768 维桥接到 512 维；AudioLDM-M-Full 以 20 次扩散步生成波形 | 没有绑定 |
| 图像媒体输出 | Stable UnCLIP Small，去图像标准化后把特征交给 DiffusionPipeline | 没有绑定 |
| 视频 | 已审阅的 image-text-audio 配置只有三个模态；视频时序编码、解码和质量/成本协议需要另行定义与准入 | 未在该部署链中证明 |

用于 MUNI 文本条件的 EmbeddingGemma 特征与 CLIP text embedding 的语义和训练基底不同，即使长度都是 768，也不能互换。官方评价模块另用 CLIP ViT-B/32 做部分对齐指标；它也不替代原数据特征路径的 ViT-L/14。

这些依赖按任务角色选择。仅做 image→audio 输出，不需要为了读取原始音频而加载 CLAP 输入编码器；但仍需要 audio bridge/AudioLDM、正确统计以及单独的质量评价方案。仅做原图像特征重建不需要先加载所有媒体解码器。

## 4. 缓存与环境查询的精确范围

任务 assets 目录完成深度 3 的有界 listing，没有截断；它含两份权重、原 8 图及两份图像统计。以下默认命名位置不存在：

- /home/qian-qi/.cache/clip
- /home/qian-qi/.cache/torch/hub/checkpoints
- /home/qian-qi/.cache/scikit-image
- /home/qian-qi/.cache/skimage

默认 /home/qian-qi/.cache/huggingface/hub 存在，但没有名称匹配 gemma、clap、audioldm、unclip、muni、flowbind 的 models-- 目录。这个 H job 的环境中 DATA_ROOT、CKPT_ROOT 未绑定为绝对路径，因此无法由部署配置解析出另一组数据或模型根。没有检查凭据文件、token、登录状态，或修改这些变量。

在原 venv 中，transformers、sentence-transformers、diffusers、accelerate、huggingface-hub、safetensors、torchaudio、soundfile、librosa、laion-clap、audioldm、scikit-image、scipy、omegaconf、timm、pyarrow 的包元数据均未安装。该结论只适用于这个已准入 venv 和列明的缓存位置；没有进行全机器私有目录搜索，也不声称所有其他主机、容器或自定义缓存都不存在这些资产。

## 5. 原 8 图来源与独立内容的缺口

原图为 astronaut、camera、chelsea、clock_motion、coffee、grass、hubble_deep_field、rocket。原 image_assets.json 将文件固定到 scikit-image/data commit `5c090b56df3988d988ff97928e2ef2d2cbe38e1b`，并逐文件保存 SHA256；hash registry 来自 scikit-image/scikit-image commit `9d3d93d2c739288b0fa16c6505c79c5d954ec676`。原科学 image_metadata 另保存解码 RGB 与预处理 tensor 的 SHA。

该 manifest 中的“planning phase not downloaded”是创建 manifest 时的历史状态。当前文件 listing、历史准入和已完成的 CLIP forward 已证明这 8 个文件后来实际存在并被使用，不能把历史字样误读为仍未取得资产。

重复原图、裁剪、错配条件、噪声种子或后验采样都不增加独立内容数。当前命名缓存没有新增内容，需要先冻结 8 个与原内容家族独立的图像来源、原字节 hash、来源/使用条款和解码后重复性检查，再进行单次受限获取。本调查没有下载新媒体或接受条款。

## 6. 下一轮可直接实现的最小完整比较

建议保留 batch=8，因为已有 CLIP meter、形状契约和算账均针对 8 张图。复用原 Python/CPU/权重/归一化/官方变换，只新增内容准入和新的 encoder/context/noise 证据。

完整而仍很小的一轮为：8 个新内容，3 个固定种子，mean/sampled 两种后验，matched/cyclic shift 两种条件，三种已冻结的 16-NFE 方法 prefix7+FINISH、Euler8、Heun4。总计 36 条整批输出路径、576 个新 batch decoder NFE、4608 个 sample NFE；按现有 Linear 定义，decoder MAC 预期为 316183412736。CLIP 的一次新整批 forward 和 image encoder 的一次新整批 forward 分别记录实际费用，不能被“encoder 已缓存”的旧说法略去。

每种方法必须在同一组新 context/noise 上重新计算；原八图结果只能作为历史资料。生成和质量计算分阶段，质量值不能参与动作或步数选择；提前固定两个质量方向、保留全部条件，逐内容配对汇总。新图片只是对本研究未见，不能自动称为基础模型预训练未见或总体泛化证明。详细要求见 [NEXT_MINIMAL_PLAN.json](NEXT_MINIMAL_PLAN.json)。

若优先演示内部跨模态路径，现有 image encoder 的同一 posterior 可交给已存在的 audio MLP decoder，但要补齐 45 张量绑定和原类定义，记录真实新增成本。这只能得到 audio-basis feature，缺少配对音频参考和真实波形，不能关闭完整媒体生成或跨模态质量阻塞。真正 image→text+audio 的最小媒体演示，应先完成必要的外部 decoder、tokenizer、音频统计和依赖的合法资产准入，再冻结输出长度、音频时长、扩散步数与总成本。

Colab/Kaggle 的资源优先顺序继续适用。先前已观察到的普通 Colab 输入 staging 文件限额仍不支持不改协议地建立当前 1.3 GB checkpoint 路径；本调查没有调整该限额、切换账户或再次查询通用 readiness。当前可复用执行路线是已经获准且保持原始精度的 desktop CPU，后续科学请求仍须绑定新的完整协议。
