# Natural 36：图像特征接线语义独立审计

## 1. 结论

**PASS，限本次冻结源码的接线语义：未发现应据此修复的 raw-CLIP／L2、均值方差、后验条件、CFG 或反标准化错位。** 原负结果应保留。本审计没有重新执行模型、采样、指标或训练，没有 H 调用、ref 写入或原件改动。

一项必须明确的表述是：**1／7／25 步分别从同一已保存初始噪声出发，使用各自完整网格到 u=1；它们不是同一数值轨迹的前缀。** 本地循环每次创建 adapter，官方 sample clone 初噪声并构建自己的 steps+1 网格。[R1, F1]

审计对象是图像→CLIP 特征→MUNI 图像后验→图像特征重构。它不输出像素，不执行 caption→image，不训练 NDU 或停止策略。PASS 不代表正收益、完整官方环境逐位等价、八图泛化或全 42 文件逐行审阅。

根代理提供的原摘要是：1 步 MSE 约 7.5、初噪声约 2；7 步约 1.05／1.086、标准化零基线约 1.029；25 步约 .972／1.009。本次只将其视为既有观察，没有重新读取 NPZ 复算，也没有以负结果反推 bug。

## 2. 来源身份与阅读范围

入口 run_quality blob `cd8c8fd0e6c9705c3bda62476b7cb953a37ecd40`；隔离 loader `9bdc72851d5a4ee9dd6dd9efcf7e75fdd163d1e0`。冻结 42 件清单 `d310f9f97328a2966270d38cffe7ffbf065721a9` 与既有 stage 原件 `285ae36f481076fe582205b142960bbc7ccd4cab` 的 path／bytes／SHA256／Git blob 描述符本次全部比较一致：42 件、597103 B。此为两份原记录的比较，不是新的主机字节读取。

官方固定版本为 MUNI `581bcab7921f2046342c294dc4559c806d5e301c` 与 OpenAI CLIP `d05afc436d78f1c48dc0dbf8e5980a9d471f35f6`。已实际取回官方 source/tree；MUNI 的 base／encoder／MLP／transformer／core／flow blob 与冻结副本对应，CLIP model／loader 还做了返回文本逐字比较。

完整／局部阅读逐项列在配套 JSON。flow 的 scheduler、sampler、decoder sampling 段已读，未重读的 prior 段不计全文；base、CLIP model、官方 framework/models/feature-source/metric-encoder 只计明确范围。权重和统计量张量本次未重新加载；其身份引用既有 inventory 和入口检查。

## 3. 边界映射

| 边界 | 实际冻结操作 | 判定与来源 |
| --- | --- | --- |
| 图像预处理 | RGB、官方 Resize／CenterCrop 224、ToTensor、像素 Normalize | 相同 `_transform(224)`；不是 feature L2。[R1,R2,C2,O1] |
| CLIP 输出 | ViT-L/14 visual，B×768 CLS 投影 | raw projection；L2 在完整 CLIP.forward 相似度分支，当前未调用。[C1] |
| 特征输入 | `(raw.float()-mean)/std` 一次 | 与官方 encode_images→standardize 相同。[R1,O1] |
| 统计量 | 原 unclip_img_mean/std，F32 1×768、正 std、文件及逻辑 SHA | 无 variance/std 互换，无本八图重新拟合。[R1,R3,O2] |
| MUNI encoder | image 权重前缀，B×768→B×1×1536 | 配置、类、权重映射一致；非同形 text/audio encoder。[R2,M1,M2,W1] |
| posterior | 末轴平分；logvar=(raw_logvar−2).clamp(−15,5) | mean 或 mean+exp(logvar/2)×epsilon，与官方 adapter 相同。[R1,F2,O3] |
| context | matched 或循环移动一行 | target 和对应 flow noise 不移动；mean latent 不等于输出条件均值。[R1] |
| decoder | feature layout、768 context、v、Euler、linear、CFG4 | 25 与 base 一致；1/7 为已冻结的粗网格比较。[R1,M1,M3,F1] |
| metric | MSE 在标准化空间；cosine 前 inverse affine 一次，再除范数 | 未把 standardized feature 直接当 raw cosine。[R4,O2] |
| 输出 | 特征数组与描述指标／ledger | 未调用像素 renderer，不能称像素质量。[R1,R4,O2] |

### 3.1 标准化与反标准化

设 visual 输出 f，原统计量 μ、σ>0。输入/目标 x=(f−μ)/σ；生成器输出 x̂；MSE 是 mean((x̂−x)²)，raw 比较使用 f̂=x̂σ+μ。代码按此顺序实现。官方 feature-preparation 也先 encode_image，再标准化，没有中间 L2；额外单位化反而改变冻结输入约定。[R1,R4,O1]

官方独立 evaluation CLIP 的 ViT-B/32 与 L2 属于另一评分器，不能替代这里 ViT-L/14 的表示输入。标准化零向量对应 raw 均值 μ；identity-copy 的标准化 MSE=0 是直接使用 target 的恒等基线，不是 decoder 成绩。F32 标准化后 F64 反变换也不保证逐位恢复 raw。[R4,O5]

### 3.2 权重、后验和 wrapper

入口选择 checkpoint 的 `model.encoders.image.backbone.*` 和 `model.decoders.image.backbone.*`，逐键、shape、dtype、原 inventory logical SHA 绑定，再 eval/freeze。映射给 encoder 29924864 参数／28 张量、decoder 69275136／75 张量。原 inventory 的根键只有 model；官方选择器无 model_ema1 时也回落 model，未发现错选 EMA 的证据。[R2,W1,W2,O6]

官方 conditional_sample 的 reconstruct/direct 单 source 分支直接使用该 encoder posterior；aggregate 分支才做融合。冻结 base 没启用 private latent，因此 image posterior→image decoder 没有遗漏必需融合。singleton PoE 且无 prior expert 在实数代数上也回到该 posterior，但不据此主张浮点逐位相同。[M1,O3,O4]

latent 的 mean/sample 两臂都仍保留 flow 初噪声。selected MLP/LabelEmbedder 的随机 dropout 仅在 training 模式生效；加载后已 eval。AST 抽取保留原类/函数 body 与显式依赖，只支持本次已核 feature inference 分支；这不是完整官方安装，不能由此推广到全部训练、prior 或 image-layout 方法。[R2,M2,M3,M4]

## 4. CFG、时钟与步数

noise_scale=1 使 τ=u。sample clone 同一 init_noise，然后各自创建 linspace(0,1,N+1)；N 次 Euler 到 u=1，末步也是 Euler。最后一次求值点分别为 0、6/7、24/25。共享初值/条件并不使这些中间状态成为同一轨迹的前缀。[R1,F1]

在 v、cfg_rescale_phi=0、noise_scale=1 的分支，速度直接来自网络输出。每步一次带 context、一次 context=None，两次类标签均为 0，组合 `v_unc+4*(v_cond-v_unc)`。null class 1 不用于这个有 context 的 CFG 分支。这是官方 sampler 的行为。[F1,M3,M4]

源码因此要求每计划 2N 次 batch backbone calls。3 seeds×2 posterior×2 context×3 steps=36 组、288 个生成输出；源码计划总 batch NFE=792。这是有限整数/源码计数，不是本审计的新执行观察。[R1,R3]

eps=.05 是相应公式的分母下界，不是终点 .95；当前 direct-v 分支不走 x0 round-trip 的 eps 除法。上游 training v target 仍有 max(1−u,.05)：25 步末次 u=.96 在该训练公式 clamp 区域，1/7 的末次不在。这只是同一冻结源的语义限定，没有据此归因原结果或提出改模型/采样器。[F1]

本地构造未传 timestep_dist，默认 logit_normal，而 base image 写 uniform。静读调用链可见差别只影响训练 sample_timestep；当前 sample 用确定性网格、不调用它，因此不改变本次生成。未来若训练须重新完整绑定参数，不能沿用这个 inference 结论。[M1,F1]

## 5. 负结果的可解释边界

原数值说明这些冻结计划在本八图/三噪声下的表现，不能单凭它们识别 normalization bug、证明 MUNI 普遍失败或证明更多步必然更优。

两个数学事实与此相容，但不构成本次因果归因：固定 target x、独立标准正态 n，有 E mean((n−x)²)=1+mean(x²)，故 zero MSE 约1与 noise MSE 约2可并存。固定条件/target、有限二阶矩输出 Y，有 E||Y−x||²=||EY−x||²+tr Cov(Y)；latent 后验 mean 不会自动消掉 decoder 的噪声方差。两式均不假设当前生成器已拟合真实条件 law。

一步 Euler 使用全长一步和 CFG4 外推，源码没有 MSE≤初噪声保证；网格加密也没有针对此指标的单调性定理。必须保留所有 seed、1/7/25、mean/sample、matched/cyclic 与原负收益，不选择性留下好结果。

输入图与 feature target 来自同一图像 encoder，是自图像特征重构诊断；raw cosine/八图检索不是独立外部语义或像素质量。当前静态证据不能分离有限网格、CFG/posterior、checkpoint 重构表现或有限数据因素的各自贡献。

## 6. 处置

不提出科学源码修复；不改指标、seed、checkpoint、预算或旧原件；不重跑。结果正文应明确“各自完整终点网格”、feature reconstruction、raw/standardized 两种空间及负结果。本审计并列于原结果，不能覆盖原结果。

CPU reference 使用冻结 precision 合同，不等于官方可选 CUDA/autocast 的逐位复现。source/descriptor 审计不能替代新的执行证据。

## 7. 固定来源索引

R/M/F/W 位于 `TrillionniumFoundation/hepta-private-ci`。完整 repo path 与全文/局部范围见配套 JSON。

| ID | 文件 | 完整 Git blob |
| --- | --- | --- |
| R1 | muni_natural_features/run_quality.py | cd8c8fd0e6c9705c3bda62476b7cb953a37ecd40 |
| R2 | muni_natural_features/quality_components.py | 1b61738753f7738f0b7c263694757be2267faa2f |
| R3 | muni_natural_features/quality_contract.py | 3483f8f79bc9b66949f51962c85ebb1925ed2df7 |
| R4 | muni_natural_features/quality_metrics.py | 36fc044ea3ea6d67d102711dc7765f2ae5571c6c |
| R5 | immutable isolated_entry.py | 9bdc72851d5a4ee9dd6dd9efcf7e75fdd163d1e0 |
| M1 | muni_pretrained/upstream/base.yaml | 0d0ae3da8a6999e3c1df3248ce68e2b05904fba9 |
| M2 | muni_pretrained/upstream/encoder.py | bb535df23e50cec6a47790c6ff4afa65b5ac531e |
| M3 | muni_pretrained/upstream/mlp.py | 78250faa1392b28dc4f49c034592a083459ddccb |
| M4 | muni_pretrained/upstream/transformer.py | 493b1dfc93b63dae8d1232e79aaac3177430a743 |
| F1 | muni_flow_cursor/upstream/flow.py | 1a159225ca2c8322f024a24d00e5d55afc52e662 |
| F2 | muni_flow_cursor/upstream/core.py | b673cb78e8c74f16de1de37cadb8ce0de7a5b045 |
| W1 | muni_pretrained/WEIGHT_MAP.json | 79a0a44d2899591fa164a3998ad171fc1d1c64df |
| W2 | muni_checkpoint/results/actual_v2/summary.json | b65e66fc66db7813a872fed12087cdaf95c2f19b |

官方链接均固定到所读 commit：

- [C1 CLIP visual／encode_image](https://github.com/openai/CLIP/blob/d05afc436d78f1c48dc0dbf8e5980a9d471f35f6/clip/model.py)：232b7792eb97440642547bd462cf128df9243933。
- [C2 CLIP preprocess／CPU loading](https://github.com/openai/CLIP/blob/d05afc436d78f1c48dc0dbf8e5980a9d471f35f6/clip/clip.py)：398a6282cc243e449430d91c2562491fc799929d。
- [O1 MUNI feature preparation](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/scripts/data_prep/image_text_audio/features.py)：0671928b5a13723f982926d2ea6bbde3e8ce2ca3。
- [O2 Statistics／pixel decoder](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/evaluation/image_text_audio/models.py)：d50885848d2dd5986380ebc6a0ab6b2a67058ade。
- [O3 Latent adapter](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/modules/latent.py)：28ae8b82e98219d0ee12dcfc1214596b8a1cf304。
- [O4 Conditional wrapper](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/framework/model.py)：ddf95948aa300749b0ce72ef7f89430a2663c7a0。
- [O5 独立 metric encoders](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/evaluation/image_text_audio/encoders.py)：39c47c225e95a1e3daaab3e9e0f90f7ee271f652。
- [O6 Checkpoint selection](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/evaluation/checkpoints.py)：21a0508f7d08412aad7033fa4501a80f068a9392。
