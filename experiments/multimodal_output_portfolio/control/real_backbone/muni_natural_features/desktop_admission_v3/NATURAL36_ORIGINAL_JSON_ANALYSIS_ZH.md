# Natural36 原始 JSON 描述性结果与数组复核清单

## 已读原件与范围

唯一科学任务为 desktop `1a286f5a904-774e-3f92`。Root 已取得权威 exit0；本审阅完整读取 result 与 manifest，独立复算其 UTF-8 bytes/SHA256：

- result：`962107653e30439a7a1bf80d42f8d40699bc3da1`，83,278 B，SHA256 `86facfde1fb698b71768d0862239fb775e2279f433b0d3295bfa5c72d60b9819`。
- artifact-manifest：`b47526826e25e68866a5b747c8be127f6a8199e1`，1,650 B，SHA256 `abd0bedbe4b74e8459e9e819ae36164f9084e159d000694eb56e76f570eee153`，声明10件、5,467,581 B payload。
- 配套只读 JSON 复核：`c9a26680c9d0d2f78ee78c49f9af194fab53e00a`。它保留全部三seed统计、五baseline、30组逐图配对原摘要及原runtime/cost；没有改写原result。

已逐项读完36结果、5baseline、30逐图配对摘要及36次输入前后哈希记录。只做原JSON统计整理、整数账本和hash字段一致性检查；未导入Torch/NumPy、未打开NPZ、未重算模型或指标、未创建随机数。原JSON complete=true、failures=[]、training_steps=0、all_weights_unchanged=true。**这些是原报告的描述性结果；尚不是独立数组复算通过。** 权威终态原文由Root归档，本审阅不把Root转述伪装成本地见证。

## 固定任务和解释边界

冻结科学源 `cd8c8fd0e6c9705c3bda62476b7cb953a37ecd40`；冻结指标 `36fc044ea3ea6d67d102711dc7765f2ae5571c6c`（3,780 B，SHA256 `0b2b849311a8accebd3f52ac694d6d48ed96b15275364563f18217bf39e4e67e`）；协议 `40b109bdbaa504f0c4f576ef3f97778b4ef6ff8e`。

8张固定图片经官方CLIP ViT-L/14 visual形成768维raw features，按原训练均值/标准差标准化，送入冻结MUNI image encoder与image flow。matched给本图后验；cyclic_shift_1给下一张图后验，保留相同噪声。3seed×2posterior×2conditioning×Euler1/7/25共36批，均执行并保留。

这里检验自然特征回路的条件身份保持，不是像素生成、caption→image缺失模态、文本/音频/视频最终解码、学习的STOP/portfolio策略或一般递归NDU基础模型收益。图库与目标均为同8图；图、重复噪声和条件干预相关，不作IID总体、显著性或置信区间声明。没有选择最好seed、图片、步数或新加权质量分数。

## 三seed全部等权摘要

下表均为原3个seed的8图均值再等权平均。NFE为每个8图batch模型调用；CFG4每步两次field调用。

| posterior | steps | batch NFE | matched MSE | cyclic MSE | matched cosine | cyclic cosine | matched R@1 | cyclic R@1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| mean | 1 | 2 | 7.534132 | 12.513463 | 0.819443 | 0.375528 | 1.000000 | 0.000000 |
| mean | 7 | 14 | 1.050456 | 3.336538 | 0.887361 | 0.502677 | 1.000000 | 0.000000 |
| mean | 25 | 50 | 0.972217 | 3.179560 | 0.887468 | 0.506361 | 1.000000 | 0.000000 |
| sampled | 1 | 2 | 7.494114 | 12.366374 | 0.813382 | 0.373486 | 1.000000 | 0.000000 |
| sampled | 7 | 14 | 1.086307 | 3.340413 | 0.881295 | 0.499184 | 1.000000 | 0.000000 |
| sampled | 25 | 50 | 1.008881 | 3.183295 | 0.881379 | 0.503063 | 1.000000 | 0.000000 |

18个matched组合全部R@1=R@3=MRR=1。18个cyclic组合对原目标全部R@1=0、shifted-context mean rank=1。每个rank至少1，所以后者表示所有8个输出都首先检索到实际提供的下一图条件。它支持此固定回路“输出跟随条件身份”，不能扩张为未见图泛化或开放图库检索。

原30配对摘要中，6组MSE与6组cosine的8个逐图三seed均值均为正；R@1 gain均为1，R@3 gain平均0.5。全部图级均值在配套JSON保留，未剔除任何图片。

## 必须同时保留的弱点与负面比较

1. **检索饱和不等于数值重建好。** matched的1步已经R@1=1，但MSE约7.5，明显差于原初始噪声baseline约2.0。其raw norm约52.3–52.7，而identity为19.48；cosine方向指标不能代替幅值误差。
2. **固定零特征baseline不能省略。** standardized-zero的MSE为1.029228。mean/sample的7步均值1.050456/1.086307均更高；25步0.972217/1.008881才在此统计量上略低。zero的R@1只有0.125，说明两指标关注不同性质，不新造权重决定赢家。
3. **7→25的额外调用没有提升已饱和的R@1。** batchNFE14→50，MSE下降约0.0782/0.0774，cosine均值只增加约0.000107/0.000084；seed1011103的两posterior cosine都反而下降。不能声称每seed/每图单调改进。
4. **posterior采样没有统一收益。** matched7/25步的sampled平均MSE更高、cosine更低；1步MSE方向相反。该描述不证明后验采样总体有害或有益。
5. **identity-copy是已知目标重建参照。** MSE0与R@1=1来自复制已知target，不是额外生成器胜利，不把同图输入说成盲测。

全部五个预声明baseline：

| baseline | MSE | cosine | R@1 | R@3 | MRR | raw norm |
|---|---:|---:|---:|---:|---:|---:|
| identity_copy | 0.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 19.478824 |
| standardized_zero | 1.029228 | 0.717248 | 0.125000 | 0.375000 | 0.339732 | 13.076157 |
| initial_noise_seed1011101 | 2.016988 | 0.503595 | 0.000000 | 0.500000 | 0.304315 | 18.444871 |
| initial_noise_seed1011102 | 2.012861 | 0.490590 | 0.000000 | 0.500000 | 0.283482 | 18.160010 |
| initial_noise_seed1011103 | 2.089885 | 0.487400 | 0.125000 | 0.375000 | 0.327083 | 19.009543 |

## 原报告费用与真实执行范围

792 batch / 6,336 sample flow NFE。CLIP dense MAC648,102,150,144，MUNI encoder239,075,328，flow434,752,192,512；神经1,083,093,417,984，图库2,015,232，总1,083,095,433,216。已独立以36行检查2×steps、各计划MAC和连续traceindex；完整executed_ledger的原字节/逐层加总仍待回收核验。

MAC是观测形状/调用的稠密数学计数，不含bias、LayerNorm、activation、softmax、RNG、预处理、归一化、MSE、序列化、搬运，不把这些说成免费。不是硬件吞吐量或CUDA加速测量。

原result sourceelapsed153.085798秒，明确在最后result/manifest publication之前；Root原stdout最终publication约153.108秒。CPU121.980546秒，RSS峰值1,801,265,152 B。36个plan elapsed之和约50.636680秒，与整个任务时间不同；计划间无受控计时比较，不宣称加速。

实际CPU reference / Python3.12.3 / Torch2.14.1+cpu / NumPy2.4.6，intra/inter线程1，highest/IEEE、autocast/TF32 false，全权重未改。原300source/360outer/4GiB没有改变。CPU科学决策另见唯一launchmanifest b46fce0862655ca2d1da64a0794b7b9feae2f812；成功admission绑定的旧route_evidence仍是历史准备记录。当时正常Colab控制host ROG不可达；此前T4 ready=true保留，不改写为T4容量不可用或现FSIZE已拒绝。

## 全部36个原计划

下表保持冻结顺序与全部seed。图级数组、其余指标及hash保留原件，不以摘要替代。

| seed | posterior | context | steps | MSE | cosine | R@1 | R@3 | MRR |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1011101 | mean | matched | 1 | 7.597437 | 0.819223 | 1.000000 | 1.000000 | 1.000000 |
| 1011101 | mean | matched | 7 | 1.056946 | 0.886372 | 1.000000 | 1.000000 | 1.000000 |
| 1011101 | mean | matched | 25 | 0.981140 | 0.886860 | 1.000000 | 1.000000 | 1.000000 |
| 1011101 | mean | cyclic_shift_1 | 1 | 12.470749 | 0.376229 | 0.000000 | 0.500000 | 0.292857 |
| 1011101 | mean | cyclic_shift_1 | 7 | 3.341257 | 0.504500 | 0.000000 | 0.500000 | 0.293899 |
| 1011101 | mean | cyclic_shift_1 | 25 | 3.184158 | 0.507635 | 0.000000 | 0.500000 | 0.293899 |
| 1011101 | sampled | matched | 1 | 7.596904 | 0.813171 | 1.000000 | 1.000000 | 1.000000 |
| 1011101 | sampled | matched | 7 | 1.089668 | 0.881217 | 1.000000 | 1.000000 | 1.000000 |
| 1011101 | sampled | matched | 25 | 1.016125 | 0.881597 | 1.000000 | 1.000000 | 1.000000 |
| 1011101 | sampled | cyclic_shift_1 | 1 | 12.327910 | 0.375363 | 0.000000 | 0.500000 | 0.297024 |
| 1011101 | sampled | cyclic_shift_1 | 7 | 3.331441 | 0.504122 | 0.000000 | 0.500000 | 0.293899 |
| 1011101 | sampled | cyclic_shift_1 | 25 | 3.179179 | 0.507415 | 0.000000 | 0.500000 | 0.293899 |
| 1011102 | mean | matched | 1 | 7.451657 | 0.820999 | 1.000000 | 1.000000 | 1.000000 |
| 1011102 | mean | matched | 7 | 1.040104 | 0.887156 | 1.000000 | 1.000000 | 1.000000 |
| 1011102 | mean | matched | 25 | 0.966584 | 0.887505 | 1.000000 | 1.000000 | 1.000000 |
| 1011102 | mean | cyclic_shift_1 | 1 | 12.672911 | 0.374203 | 0.000000 | 0.500000 | 0.292857 |
| 1011102 | mean | cyclic_shift_1 | 7 | 3.318038 | 0.501232 | 0.000000 | 0.500000 | 0.296131 |
| 1011102 | mean | cyclic_shift_1 | 25 | 3.164209 | 0.504644 | 0.000000 | 0.500000 | 0.293899 |
| 1011102 | sampled | matched | 1 | 7.387225 | 0.815505 | 1.000000 | 1.000000 | 1.000000 |
| 1011102 | sampled | matched | 7 | 1.092616 | 0.879678 | 1.000000 | 1.000000 | 1.000000 |
| 1011102 | sampled | matched | 25 | 1.015845 | 0.880241 | 1.000000 | 1.000000 | 1.000000 |
| 1011102 | sampled | cyclic_shift_1 | 1 | 12.525782 | 0.373746 | 0.000000 | 0.500000 | 0.294048 |
| 1011102 | sampled | cyclic_shift_1 | 7 | 3.342158 | 0.498216 | 0.000000 | 0.500000 | 0.296131 |
| 1011102 | sampled | cyclic_shift_1 | 25 | 3.182563 | 0.502237 | 0.000000 | 0.500000 | 0.296131 |
| 1011103 | mean | matched | 1 | 7.553302 | 0.818108 | 1.000000 | 1.000000 | 1.000000 |
| 1011103 | mean | matched | 7 | 1.054318 | 0.888556 | 1.000000 | 1.000000 | 1.000000 |
| 1011103 | mean | matched | 25 | 0.968927 | 0.888039 | 1.000000 | 1.000000 | 1.000000 |
| 1011103 | mean | cyclic_shift_1 | 1 | 12.396728 | 0.376153 | 0.000000 | 0.500000 | 0.292857 |
| 1011103 | mean | cyclic_shift_1 | 7 | 3.350321 | 0.502297 | 0.000000 | 0.500000 | 0.293899 |
| 1011103 | mean | cyclic_shift_1 | 25 | 3.190312 | 0.506803 | 0.000000 | 0.500000 | 0.293899 |
| 1011103 | sampled | matched | 1 | 7.498212 | 0.811469 | 1.000000 | 1.000000 | 1.000000 |
| 1011103 | sampled | matched | 7 | 1.076636 | 0.882989 | 1.000000 | 1.000000 | 1.000000 |
| 1011103 | sampled | matched | 25 | 0.994672 | 0.882298 | 1.000000 | 1.000000 | 1.000000 |
| 1011103 | sampled | cyclic_shift_1 | 1 | 12.245429 | 0.371349 | 0.000000 | 0.500000 | 0.294048 |
| 1011103 | sampled | cyclic_shift_1 | 7 | 3.347640 | 0.495214 | 0.000000 | 0.500000 | 0.293899 |
| 1011103 | sampled | cyclic_shift_1 | 25 | 3.188143 | 0.499537 | 0.000000 | 0.500000 | 0.293899 |

## 原数组只读复核清单

1. 绑定唯一job的最终status/exit及实际launch源，manifest与result分别匹配外部SHA。全部10成员按原bytes/SHA核验；前后保持原件，失败/partial不覆盖、不补算、不换seed。
2. NPZ只用allow_pickle=False；先查重复/危险成员、普通文件类型、压缩方式与解压总量。不加载PT/checkpoint、不importTorch或调用生成器。
3. 对41个生成/基线组复用同次hash后compile的冻结quality_metrics.py，重算原15数组及summary。整数/布尔/rank完全一致，浮点采用声明的工程复现容差；它不是新增科学通过阈值。保留原NaN/defined语义，不epsilon归一。复用原公式的复算不称第二套独立数学实现。
4. 逐键核固定36grid、5baseline、14input、12noise/state、615output、138paired数组。flow-noise/context对应原row和before/afterhash；meancontext与原posterior mean一致。sampledcontext只核原件与使用身份，不用新RNG重造。
5. 按原顺序复算18个seed配对×6数组、30个逐图三seed均值，全部8图/3seed及正零负结果保留。无p值、置信区间、最好seed或事后加权quality。
6. 独立加总逐计划/逐调用/每层MAC，包含conditional、unconditional、CLIPattention/parameter-matmul、encoder、gallery。精度/限额/权重producer记录与原字节验证分别标注，不把回收成功当硬件见证。
7. 明确区分artifact_integrity、frozen_metric_reproduction、original_science_complete，不把后验reader成功当第二次科学试验。当前仅原JSON读取/算术已完成，NPZ复算未执行。

本note在原结果已给本agent后完成，使用更早冻结的指标/配对解释，不伪称本后验脚本或工程容差在结果产生前已注册。0新forward、训练、RNG、H或ref修改。
