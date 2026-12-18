# EmbeddingGemma 2：官方身份核对与最小 encoder 协议

## 已确认的结论

可以把 EmbeddingGemma 2 纳入 Hepta 的四模态输入编码候选。Google 的固定版本模型卡确实存在：`google/embeddinggemma-2@f9972ac22e696a105c482202646979e33e4b5a1e`；它标示 Apache 2.0、四模态共用 768 维，以及约 740M 参数。模块划分约为文字 270M、视觉 170M、音频 300M。固定提交的文件树列出模型、处理器、分词器及 Pooling/Normalize 模块。这些是已读取的官方发布事实，不是本项目已经加载模型的结果。 [S1,S2]

本核对只使用 Git/Web。没有 H、权重下载、模型推理、训练、API 重试、资源申请或 ref 改动。root 独立读取了小元数据，报告原 job `1a2879079a0-774e-44b1` exit0，API/config/README 三个 HTTP 200。其报告的数据为：

| 固定元数据项 | root 观察 |
|---|---:|
| API/config/README 字节 | 6684 / 4455 / 22234 |
| gated/private | false / false |
| model.safetensors 大小 | 1,488,915,288 B |
| 15 项资产声明总量 | 1,525,810,627 B |
| API safetensors 参数声明 | 744,371,512，BF16 |

API 的 LFS SHA256 与预声明
`197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79`
一致。原 H receipt 为 3238 B，SHA256
`d88eb65c5b49d2084b14c89e1ba091fa507447ac470f91c90f55dae2e9c9b4f6`。
这批元数据由 root 实际读取；本 agent 尚未读取其原始文件。API 声明的模型摘要、参数数量和 dtype，均不等于已经取得本地权重并逐字节哈希、加载清点。固定文件树显示的 1.49 GB 只是舍入值。小元数据完成也不能替代模型全部资产、依赖和实际设备的准入。

root 报告固定 config 的 `sliding_window=512`，模型卡表格则写 1024；`max_position_embeddings=262144` 也不能覆盖官方使用说明中的 8192 token 上限。两项差异原样保留。首次协议按文档支持的 8192 设限，同时执行并记录固定配置；不声称验证了 262K 上下文。config 内的 `transformers_version=5.18.0.dev0` 是序列化元数据，不是本任务已安装的依赖锁。

## 最小输入/输出协议

优先使用官方 Sentence Transformers 路径。Google 指南要求 6.1.0 或以上；本次另读了 Transformers 5.19.0 的版本化文档，但没有验证实际安装组合。首次实验应锁定具体包版本及文件哈希，不能把文档中的升级命令当成复现协议。 [S3,S4]

协议将最终输出固定为有限的 F32 `N×768` 单位向量。低层实现应对投影后的 token 表示按真实 padding mask 求均值，再用 F32 做 L2 归一化；不能在已经投影到 768 维的表示上再凭空补一次投影。官方文档将任务前缀包含在均值中。首个准入保留全维；若后续截断，截断后的向量需要重新归一化，且两侧维度一致。 [S4]

必须固定文字的用途、前缀与标题处理规则。检索的 query 和 document 有不同角色；单独图像、声音、视频不附加文字任务前缀。混合输入要记录有序的媒体序列及占位符，不能依赖一个序列化过程偶然保留对象键顺序。 [S3,S4]

图片和视频的视觉预算、视频帧率/帧上限/时间戳，以及音频解码重采样，都属于模型输入身份。建议首个小范围协议显式冻结默认形态，并记录实际样本数量；不要把理论上下文容量等同于实际默认帧上限。视频入口处理抽样画面，并不自动证明视频声音也进入了 encoder；需要声音时应显式提供音频输入。Google 的多模态指南还给出内存波形、媒体路径及手工帧输入方式。 [S5]

首次准入可以直接拒绝超预算内容，防止静默截断造成不同实验读到了不同数据。数值类型采用已准入设备支持的 BF16 或 F32；官方模型卡明确不支持 FP16 激活范围。实际模块配置仍以固定原件为准，JSON 中处理器参数目前只是前瞻选择。 [S1]

## 不能直接替换原 MUNI 的 768 维基底

此次全文读取了 MUNI 固定源码两个原 blob，而不只复述旧审计：

- features.py：`0671928b5a13723f982926d2ea6bbde3e8ce2ca3`。
- image_text_audio.yaml：`377b6b78870ac1043c01b237bc406924af45d24c`。

原图像流程使用 OpenAI CLIP ViT-L/14 原始视觉向量，然后只做一次发布的 image mean/std 标准化。文字资产路径则是 embeddinggemma-300m；它通过本地 SentenceTransformer、BF16、无显式 prompt，调用 `normalize_embeddings=False`，再转 F32 并使用发布的 text mean/std。该参数只说明这个调用没有要求额外归一化；不能据此推断模型内部模块绝无归一化。 [S6]

相同维数没有给出跨基底映射。例如对一个向量施加未知正交变换，形状和长度都可以不变，已经训练的 posterior 或 decoder 所依赖的每一坐标含义仍会改变。新模型的均值、范数、任务前缀与训练目标也不同。因此把新 768 维向量直接塞入旧 MUNI，并套用原来的 mean/std，缺少相容性依据。图像基底、文字基底都需分别处理。

有两条具体实现路径。第一条保留旧生成过程及其目标基底，新增条件分支或显式 adapter；用训练集配对数据学习映射，再固定 adapter 与所有拟合统计量，在独立评估集检验。第二条在新编码空间中训练新的 posterior、flow 与 decoder，使用新的身份和科学协议。两条路径都不能继承旧模型的质量保证，也不能用评估目标图像作为在线输入。

旧 caption 准入草案仍有效：其原件
`6141f6690dc8cf0735f463937d7b33e314f62143` 与
`ada52db968ee92240e7500bf27e17eec05250461`
本次均全文读取。新候选不能把旧的历史 revision 缺口、文字 stats、自然数据切分及真实初始化接口自动变成已解决。

## 与 forward output process 的连接

新 encoder 可以提供条件 `e=E(x)`，但“共享语义向量”不是“任意输出过程已训练的初值”。每条输出链还需要明确定义初始化映射或条件先验，例如
`z0_i = A_i(e, task, noise_i)`，并训练或验证与该输出 decoder 的关系。输入语义、精确任务约束、输出模态、预算和随机律身份应共同组成初始控制状态。

若把所有原始输入压成单一向量而不保留任务相关信息，不能直接假设控制问题满足 Markov 性。后续状态还需要包括已支付计算得到的观测、剩余预算和能够表征不确定性的统计量。是否足够应通过具体任务与预测/控制误差检验，而不是从 768 维这个数字推导。

本次最小相容性验收可用每模态一个固定例子加一个混合例子，检查实际 preprocessing、数量、有限值、归一化、批次一致性与计费。这只验接口。它不证明检索质量、自然生成质量、动态控制收益或全局 NDU 改善。那些仍需要固定外部质量函数、真实 decoder、训练与未触碰的评估集，以及成本匹配的强静态对照。

HIA 可承担有类型的基底标识、模态序列、初始化/预算约束、控制决策和原始回执接口。encoder 的数值内核仍应作为有固定身份的外部 provider；语言本身不能补齐未训练的映射或遗漏的生成能力。

## 交付和使用边界

`MINIMAL_ENCODER_CONTRACT.json` 是可审查设计，`admitted=false`；没有启动任何 conformance 或科学计算。root 可将其公开小元数据原件挂在同一证据链，逐项填入事实，而不改写本文件所记载的观察范围。

### 官方和项目来源

- [S1] [Google 固定模型卡](https://huggingface.co/google/embeddinggemma-2/blob/f9972ac22e696a105c482202646979e33e4b5a1e/README.md)。
- [S2] [固定文件树](https://huggingface.co/google/embeddinggemma-2/tree/f9972ac22e696a105c482202646979e33e4b5a1e)及[固定提交页](https://huggingface.co/google/embeddinggemma-2/commit/f9972ac22e696a105c482202646979e33e4b5a1e)。
- [S3] [Google Developers 指南，2026-10-06](https://developers.googleblog.com/en/embeddinggemma-2-the-developer-guide/)。
- [S4] [Transformers 5.19.0 官方模型文档](https://huggingface.co/docs/transformers/v5.19.0/en/model_doc/embedding_gemma2)。
- [S5] [Google 多模态推理指南](https://gemma.ai/models/embeddinggemma/multimodal/)。
- [S6] [MUNI features.py 固定源码](https://github.com/KAIST-Visual-AI-Group/MUNI/blob/581bcab7921f2046342c294dc4559c806d5e301c/scripts/data_prep/image_text_audio/features.py)；同 revision 的 configs/data/image_text_audio.yaml；项目 quality_contract.py blob `3483f8f79bc9b66949f51962c85ebb1925ed2df7`。
