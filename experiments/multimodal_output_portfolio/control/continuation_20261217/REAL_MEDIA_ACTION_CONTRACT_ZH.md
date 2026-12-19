# 从特征生成到真实多模态输出：MUNI 接入与 NDU 成本合同

## 当前结论

encoder 初始化受控生成过程的方向可行，实际输出接口必须分清三层：原始媒体的特征编码、共享 latent 与模态特征的生成、把生成特征转成可播放或可阅读媒体的解码。当前 Hepta 的自然图像 36-plan 首跑仍未执行；既有 MUNI 实际 CPU 记录是合成特征输入的组件与 cursor 对照。它们都不能代替真实跨模态质量结果。

本次直接读取 MUNI 官方 main 的固定提交 [581bcab](https://github.com/KAIST-Visual-AI-Group/MUNI/tree/581bcab7921f2046342c294dc4559c806d5e301c)。完整非截断树有 171 个节点；下列相关文件已全文阅读，未声称逐行审完该外部仓库。本文给出下一步实现合同，不触发新的下载、采样、训练或模型推理，也不改既有自然图像首跑的 36 个计划。

## 1. 同为 768 维，不等于同一种输入

| 阶段 | 官方固定实现 | 对 Hepta 接入的直接约束 |
| --- | --- | --- |
| 原始文字 → 文字特征 | 本地 google/embeddinggemma-300m，经 SentenceTransformer，normalize_embeddings=False，再按文字统计量 standardize | CLIP 文字向量不能因维度相同就传给此文字 encoder |
| 原始图像 → 图像特征 | OpenAI CLIP ViT-L/14；224 输入、1024 通道、24 个 block，再按图像统计量 standardize | 已恢复的 ViT-L/14 权重和图像 preprocessing 是这一接口的前置条件 |
| 原始声音 → 声音特征 | 48 kHz，10 秒 crop/pad，CLAP HTSAT-base 非 fusion 分支、512 维 projection、512→768 bridge，再按声音统计量 standardize | 评测用的另一个 CLAP 路径不能自动视为训练特征接口 |
| 模态特征 → posterior 参数 | 各模态独立 ResidualMLPFlatEncoder，将 768 维特征映射到 1536 维，再拆 mean/log-variance | 编码输出描述条件分布；不能把所有噪声与不确定性删成一个确定向量 |
| 已解码媒体的对齐评价 | 另用 CLIP ViT-B/32、LAION larger_clap_music_and_speech、Wav2CLIP 等 | 评价 encoder 与训练 encoder 有不同作用；每次实际调用都要入成本账本 |

依据：[features.py](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/scripts/data_prep/image_text_audio/features.py)、[data.md](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/docs/data.md)、[评测 encoders.py](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/evaluation/image_text_audio/encoders.py)、[latent.py](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/modules/latent.py)。

Gemma 模型的下载可能需要既有正常账户许可；README 说明先接受对应模型许可并认证。本文没有检查或改变账户许可，也没有用替代凭据获取这些权重。图像输入到声音输出的路线可以避免将文字 encoder 作为必需前置，但仍需声音 decoder 和 bridge 的实际准入。

## 2. 三个输出端不是三个同构 flow

官方 base.yaml 与其 PoE override 给出：

| 目标 | 共享 latent 之后的原模型输出 | 真正媒体交付还需要 |
| --- | --- | --- |
| 图像 | 10 层 MLPFlowDenoiser；默认 Euler 25 steps、CFG scale 4 | 默认 Stable UnCLIP 接收 image embedding；可另选 Stable Cascade，后者另有 prior 与 decoder 两阶段 |
| 声音 | 6 层 MLPFeatureDecoder，经 LatentFeatureMMSEDecoderAdapter 直接回归特征；sample 只有一次 backbone 调用 | 反标准化，768→512 audio bridge，再调用 AudioLDM 的 20 个 inference steps |
| 文字 | GemmaeReuseProjector 与 Gemma LoRA LM 的自回归 adapter，配置上限 64 new tokens | 主路径已经可以输出文字列表；通用特征解码路径则另有 Gemmae prefix projector 和 Gemma-3-1b |
| 视频 | 此固定 image-text-audio 配置没有 video route | 需要独立的视频编码、时间状态、视频 decoder、声音同步和真实评价合同 |

因此动作不能只有一个没有类型的“再算一步”。image-flow step、audio MMSE、audio diffusion step、text token、媒体 render 都有不同状态和费用。应按实际可暂停的模型接口定义动作，未提供 resumable 接口的整段 decoder 要计作完整动作。不能将 MMSE 声音特征回归描述成已运行声音 flow。

依据：[base.yaml](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/configs/image_text_audio/base.yaml)、[muni_poe.yaml](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/configs/image_text_audio/muni_poe.yaml)、[models.py](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/evaluation/image_text_audio/models.py)、[decoding.py](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/muni/evaluation/image_text_audio/decoding.py)。

Stable UnCLIP 的该调用没有在这份包装代码中显式固定 inference-step 数；需要在具体已准入 pipeline/config 上读取并冻结，不能凭记忆填一个默认值。默认 Cascade 设置是 1024 分辨率、prior 20 steps、decoder 10 steps；这是设置，不是实际 GPU 时间或所有输入的费用上界。当前 Cascade 包装器按每个 feature row 分别调用 prior 和 decoder；scheduler steps、token 数与实际 backbone dispatch 必须分别记账。

## 3. 真实 NDU 应覆盖整个输出，而不只覆盖 latent 的相似度

令 \(z\) 为控制器交出的联合模态特征，\(\xi\) 为后续 decoder 的联合随机性，
\(y=D(z,\xi)\)，外部质量为 \(Q(y,x)\)，后续实际费用为 \(C_D(z,\xi)\)。
这里的条件状态必须足以确定固定 decoder 的联合 law；若 z,x 仍遗漏相关历史或风险 belief，应将其加入条件。
在本项目当前研究的恒定风险参数、终端指数效用子类中，交给前一级控制器的正确终端值是

\[
G(z,x)=-\eta^{-1}\log
E_\xi\{\exp[-\eta(Q(D(z,\xi),x)-C_D(z,\xi))]\mid z,x\}.
\]

这一个条件指数矩同时覆盖输出质量、随机 decoder 费用和它们的相关性。
若三种媒体共用 latent、条件或噪声，必须保留联合 decoder law；分别计算三个边际均值再相加通常不是同一个全局 NDU。
如果最终应用要求图像与声音描述同一个事件，外部 \(Q\) 必须直接评价联合一致性；
单个 CLIP cosine 不能证明该联合目标已经优化。

当前 36-plan 图像 pilot 的 feature cosine 是明确定义的前瞻诊断量。将其当作真实媒体终端值，需要额外的校准证据。仅仅完成 feature→latent→feature 的自重构，也不能证明缺失模态被正确生成。

### 一个可直接用于工程验收的误差传递命题

固定同一上游受控状态、合法动作集合和前期成本。假设真实 decoder 聚合值为 \(G\)，代理为 \(\widetilde G\)，且在所有可达终端状态上一致满足

\[
\sup_{z,x}|G(z,x)-\widetilde G(z,x)|\leq\epsilon.
\]

由条件 entropic operator 的单调性和 cash translation，
任一固定策略 \(\pi\) 都满足

\[
|V^\pi-\widetilde V^\pi|\leq\epsilon.
\]

证明：将 \(G-\epsilon\leq\widetilde G\leq G+\epsilon\) 逐层放入同一条件算子；
终端常数偏移沿这一未折扣、恒定-\(\eta\) 合同保持不变。
若使用折扣或一般递归 NDU，须改用其对应的稳定性模量，不能直接套这个常数。

若候选 \(\widehat\pi\) 对代理目标只差 \(\delta\)，
\(\widetilde V^*-\widetilde V^{\widehat\pi}\leq\delta\)，则

\[
V^*-V^{\widehat\pi}\leq2\epsilon+\delta.
\]

该式不要求最优策略达到 supremum：对任意策略应用两次一致误差后再取 supremum 即可。
它也明确说明缺失的证据是什么：有限八张图上的 feature cosine、平均预测误差或一个成功 render
都不能自动提供覆盖所有可达状态的 \(\epsilon\)。
若前期费用模型还存在逐路径累计误差 \(\kappa\)，相同单调性论证给出每策略 \(\epsilon+\kappa\)
以及优化 regret \(2(\epsilon+\kappa)+\delta\)。
当前没有给这些未知量填入伪造的数值。

## 4. 实现时保留的状态与账本

控制状态至少含：原始输入与已知模态 mask、各 encoder 身份与标准化统计量、
共享 posterior 或充分 belief、每个输出支路的当前状态与噪声游标、
已完成/仍必需的输出 mask、剩余预算、当前时钟、decoder reserve 与累计费用。

逐次动作账本分开记录：

- 初始化与已实际调用的 raw encoder；可以复用的缓存按真实命中记录。
- 每次策略推理、真实 backbone dispatch、CFG 条件/无条件分支、batch NFE 与 sample NFE。
- 特征输出之后的 text/audio/image 媒体解码、预处理、外部评分与发布成本。
- 在线交付成本、离线候选 bank 的全部构建成本、训练成本和一次性权重载入成本，各自给出量纲与摊销规则。

算力组合权重控制的是实际动作与预算。用户要求的输出集合仍是硬合同；
不能把某模态权重调成零就将必需输出从成功条件中删除。
STOP 只可在合同允许的终态被采用；FINISH 若意味着完成剩余积分区间，就必须把那些真实调用计费。

## 5. 已有实测与下一段最短路径

已保存的 MUNI CPU 原记录
[9e13e11](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/9e13e11a3c74548715cd719db9bad8f286c2e176)
报告 243,085,824 个已选参数、251 个 state tensors，
text/image/audio feature encoders 各一次、prior 一次、audio decoder 一次；这三个 encoder 调用是输入已给定 768 维特征的 posterior MLP，未执行 raw Gemma/CLIP/CLAP。该原件还包含
image flow 的 original/cursor 对照合计 352 batch NFE、704 sample NFE。
四个 image-flow 对照输出逐字相等；它明确标注 synthetic_feature_inputs=true、
natural_media_evaluated=false、training_steps=0。本次只读该原件，没有重跑。
这里的原记录是 Git blob 身份；具体已发布路径见现有 real_backbone 归档。

接续路线保持依赖清楚：

1. 完成现有自然图像 36-plan 的首次实际 forward，保留所有输出与负结果，判定特征控制是否有可用信号。
2. 在新增、预先冻结的 missing-modality 合同中接入真实输入和目标，采用正确特征 encoder；不把这一步混入原 36-plan。
3. 至少补一条真实媒体解码路径，并把 decoder 随机性和费用并入同一目标；之后才比较全链路预算优势。
4. 将已冻结的 Hepta policy-only 学习接到外部质量；真实配对数据、joint quality、独立 heldout/OOD 与重复训练种子仍各需证据。
5. 视频作为独立实现缺口处理；现有三模态代码不能自动支持 temporal coherence 或音画同步。

HIA 当前可用于已验证的整数资源控制、STOP 准入、账本和原生调用边界。
本次最新 main 审计没有建立 HIA 原生 F64 超越函数、tensor/GPU/autodiff 的执行合同；
不能据此宣布整套特征模型或媒体 decoder 已由 HIA 原生实现。
