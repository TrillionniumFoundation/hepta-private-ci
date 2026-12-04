# Dust：无 BP 预训练成立，当前训练时间优势尚未成立

## 结论与证据身份

Dust 提供了真实的、从随机初始化开始更新 Transformer 全部参数的无反向传播实现。它能够作为 Hepta 研究隐藏层学习规则的参考；现有材料不能支持“直接替换 BP 即可在同质量下缩短总训练时间”。需要保留这两个不同结论。

本审查完整阅读作者公开最小实现的五个 Python 源文件，以及 README、依赖和许可；只做源码、AST、Git blob/SHA 校验与手工推导。没有导入作者模块、安装依赖、取得模型或数据、执行训练、运行基准或做新的数值试验。论文实验数值均属作者报告，并非本次复现。

| 项目 | 固定来源 |
| --- | --- |
| 作者论文 | [Dust: Pretraining Transformers Without Backpropagation](https://qlabs.sh/research/dust/)，页面标 October 2026 |
| 作者补充材料 | [Appendix](https://qlabs.sh/research/dust/appendix.html) |
| 官方代码 | [qlabs-eng/dust](https://github.com/qlabs-eng/dust/tree/b20f7c03eac630b6441ba6f254128c1761dc45ad) |
| commit / tree | `b20f7c03eac630b6441ba6f254128c1761dc45ad` / `840b6a8bc5d9105e02cc1dd2da8c00a448b68291` |
| commit 时间 | 2026-10-06T19:27:17Z；这是源码对象时间，不证明网页后来从未修改 |
| 覆盖 | 非截断树 13 条目：11 blobs、2 trees；读取 10 个文件、55,575 字节。tokenizer.json 仅记录原树身份，不下载正文 |
| 许可 | MIT；原 LICENSE 随源码保留 |

网页没有固定版本号，本次取得的是上述 URL 的当次作者页面；不得把网页后续版本与固定代码自动视为同一实验发行版。完整身份及定位见 `SOURCE_INDEX.json`。

## 1. 哪一部分确实没有 BP

[`DUST.step`](https://github.com/qlabs-eng/dust/blob/b20f7c03eac630b6441ba6f254128c1761dc45ad/dust.py#L354-L397) 在 `torch.no_grad` 下执行；[`make_model`](https://github.com/qlabs-eng/dust/blob/b20f7c03eac630b6441ba6f254128c1761dc45ad/dust.py#L437-L450) 随机初始化后关闭参数自动求导。算法自行计算各参数估计量，逐个赋入 `parameter.grad`，最后调用 SGD。使用 `.grad` 这个容器和 `optimizer.step()` 不代表调用了反向传播。对照实现明确在 [`train_step`](https://github.com/qlabs-eng/dust/blob/b20f7c03eac630b6441ba6f254128c1761dc45ad/baselines/backprop.py#L31-L42) 调用 `loss.backward()`。

其实际更新链是：

1. 干净前向保存线性层输入、输出和逐 token 损失。
2. 独立扰动激活，重新前向，用损失变化与噪声的相关性估计输出误差信号。
3. 对线性层做“误差 × 原输入”的外积；Embedding 使用 scatter-add。
4. Attention 内部单独扰动并重算本 block 的 attention，以估计的 attention 输出误差给局部变化打分。
5. 输出头在缓存 logits 的 256 列分块上重算交叉熵。16 个 residual mixing 参数用双边权重扰动。

对应入口为 `direct_errors:175–199`、`head_error:201–243`、`local_errors:245–323`、`reassemble:325–331`、`scalar_gradients:333–351`。这比仅拟合固定表示的最终线性头覆盖更广：实际代码更新了 token/value embeddings、Q/K/V、MLP、输出头及 residual scalars。它仍使用明确的语言模型 next-token 目标；不从观察记录中自动发现任务效用，也没有证明通用行动能力或保留所有知识。

无 BP 的范围是该训练更新路径。作者方法开发还用过真实 BP 梯度的 cosine 来挑选超参数；1B token 的结论来自 BP 训练的 checkpoint 上的方向诊断，并非 Dust 完成 1B token 预训练。外部程序回路和长循环网络是作者明确留下的后续方向。[论文 §2.3、§4.2、§5](https://qlabs.sh/research/dust/)

## 2. 人口规模不能换算成免费训练，也不能混淆两套实现

论文描述的执行优化从被扰动 block 开始重放网络后缀。固定公开实现的 [`direct_errors`](https://github.com/qlabs-eng/dust/blob/b20f7c03eac630b6441ba6f254128c1761dc45ad/dust.py#L175-L199) 则每个 chunk 都调用 `losses → model(x,y)`；[`GPT.forward`](https://github.com/qlabs-eng/dust/blob/b20f7c03eac630b6441ba6f254128c1761dc45ad/model.py#L184-L201) 从 token embedding 开始执行所有 block。缓存用于误差重组和局部 attention/head 计算，并未在这个公开版本实现 suffix replay。[README](https://github.com/qlabs-eng/dust/blob/b20f7c03eac630b6441ba6f254128c1761dc45ad/README.md) 对省略实验执行优化有明确说明。

以下为固定源码的控制流计数，不是测得 FLOPs 或速度。取 README 推荐的 `K=16,384`、8 GPU、每 GPU `nrep=16`，每个基础 batch 是 8×2,048 个预测位置：

| 每次更新的工作 | 由源码得到的数量或边界 |
| --- | --- |
| 直接损失扰动 | 各 rank 合计 K 个基础 batch 的完整前向；每 rank 128 次前向调用，每次装入 16 个扰动副本 |
| 干净前向 | 每 rank 1 次 |
| residual scalar 扰动 | 全 rank 合计 8 对、16 次完整基础 batch 前向；每 rank 2 次 |
| 上述三项合计 | 每 rank 131 次 Python 层完整前向调用；全 rank 16,408 个基础 batch 的前向工作单位 |
| 头部 | 额外 65,536 个 256-logit 分块扰动；不能算作完整前向，也不能漏记 |
| Attention 内部 | 独立 q/k/v/gate/value-embedding 采样和局部 attention；另有每种局部类型的干净 attention 基准 |
| 参数更新 | 全参数外积/scatter、有限性检查、动量状态和 SGD |
| 通信 | 8 个 attention 输出目标的 all-reduce，之后逐参数梯度 all-reduce |

这里两个 writer 输出在同一 draw 中一起扰动，已按一个 draw 计数，不能再重复加倍。1M 和 10M 的层间分配不同，但这两套 `recipe` 的直接 draw 总数均为 K。把 K 除以 GPU 数只改变并行分工，不消除总工作量；把一次 batched kernel 当成一个基础样本的工作量也不成立。

Attention 目标的单 rank 逻辑张量总量可由形状直接算得：8 个 block × 8 条序列 × 2,048 token × 512 维 × 4 字节 = 256 MiB。它不是网络实际发送字节数，也不是总峰值显存；all-reduce 算法、拓扑、临时缓冲和参数通信仍需另计。

这组公开源码计数不能移作论文优化版的运行时间。相反，论文的更快后缀重放也不能让公开代码自动取得相同资格。固定树没有完整优化实验 harness、EGGROLL 实现、Adam 训练入口或全部搜索程序；CLI 实际支持 1M/10M、256/1,024/4,096/16,384 population 和默认八层模型。论文其他实验仍属尚未在此树独立复现的范围。

## 3. 质量、规模与比较对象

作者补充表报告：SGD 在 1M token、Dust 16k 时 test loss 5.916，BP 为 5.959；10M 时分别为 5.049 与 4.989；20M 时为 4.802 与 4.633。20M 的 4.431 是无限 population 拟合值。模型大小实验到 243M 参数、固定 10M token；它不证明更大规模长期训练已经胜出。`10³–10⁴` 指相对 EGGROLL 的 population 外推，不能写成相对 BP 的实测提速。[Appendix C–F](https://qlabs.sh/research/dust/appendix.html)

作者本人将当前方法定位于更多计算换取学习能力，未声称已经具有实用的 BP 总训练成本优势。[论文 §1、§5](https://qlabs.sh/research/dust/)

从“同 token 预算更低损失”到“同质量更短训练时间”还需要一条独立证据链：相同可比目标与 held-out 门、完整训练到达目标所需更新数、实际硬件时间/能耗/费用、所有采样和通信、搜索与失败配置、准备与验证成本。这些条件不能由两个最终 loss 单元格或梯度 cosine 代替。

## 4. 源码中实际未纳入训练 token 数或简单 elapsed 字段的工作

[`prepare_data.py`](https://github.com/qlabs-eng/dust/blob/b20f7c03eac630b6441ba6f254128c1761dc45ad/prepare_data.py#L51-L97) 先跳过 200,000 文档，再编码约 20.5M token 的训练池，使 validation/test 的起点固定，最后只保存所需的 1M/10M 前缀。两个 held-out 集各保存 544 个 2,048 预测位置的序列。训练程序的 61 或 610 步实际分别消费 999,424 与 9,994,240 预测 token；命名的 1M/10M 是预算标签。

[`tokenizer/train.py`](https://github.com/qlabs-eng/dust/blob/b20f7c03eac630b6441ba6f254128c1761dc45ad/tokenizer/train.py#L11-L62) 的 BPE 另用前 200,000 文档学习合并表，不使用 BP；固定 tokenizer 的训练语料和准备成本不在 Transformer 训练 token 数内。正常运行复用保存的 tokenizer。`prepare_data` 没有固定远端 FineWeb revision，事后 manifest 会记录输出文件和 tokenizer SHA；因此代码 commit 固定本身仍不足以重建相同数据流。本文没有下载或验证 tokenizer 正文、FineWeb 或原训练输出。

[`dust.py:560–601`](https://github.com/qlabs-eng/dust/blob/b20f7c03eac630b6441ba6f254128c1761dc45ad/dust.py#L560-L601) 在数据加载、模型创建、首次 validation 和初始 checkpoint 保存后启动计时；每步先记录累计 elapsed，再做该步 validation/save。累计字段包含此前各步的验证与保存耗时，但不包含本步随后发生的验证保存；最后的 checkpoint 重载和 test 也在训练循环之后。它不能直接当作端到端总成本，也不是纯 optimizer step 时间。BP baseline 使用相同计时结构，而强制单 GPU；Dust 默认八 GPU。同样的字段名不能补足 GPU 资源归一化。

搜索方面，作者说明每个预算/population 先做网格，并扩展边界、加 seed、验证胜出配置；还有 BP cosine 辅助搜索。最终生产部署可以摊销一部分开发成本，但研究比较必须明确摊销方法，不能将调参、失败候选与 BP 辅助计算默认为零。[Appendix F](https://qlabs.sh/research/dust/appendix.html)

## 5. 独立推导：哪些噪声会随 K 消失，哪些条件不会

本节是根据已读规则的独立数学分析，不是作者新的实测结论，也没有运行数值程序。

给定一个确切输出误差 `g_t`，线性映射 `y_t=W x_t` 的局部参数导数确为 `Σ_t g_t x_tᵀ`。Dust 的重组部分复用这个等式。困难在于 `g_t` 的获得，而非把外积写出来。

对理想实数、独立零均值采样，若一个 chunk 有 n>1 次 draw，直接估计使用包含自己的样本均值：

\[
\widehat g=\frac1{n\sigma}\sum_i (L_i-\bar L)a_i.
\]

跨 draw 独立可得

\[
\mathbb E\widehat g=(1-1/n)\,\mathbb E[L(a)a]/\sigma.
\]

原 `direct_errors` 没有进行 n/(n−1) 重标定，config 也明确保存该选择；n=1 的另一分支不执行这项 centering。固定 n 增加总 draw 数减少方差，却不去掉这个缩放；这可以被学习率吸收，不等于实现错误，但反对把“大 K”解释为自动获得完全相同的 BP 梯度。此推导限定直接估计的理想实数版本，不冒充 bfloat16 舍入后每个机器结果的恒等式，也不套到 head 的不同 centering 轴。

还需区分有限噪声的平滑、跨 token credit、局部 attention surrogate。理想高斯 score 恒等式在相应可积性条件下得到平滑目标的梯度；只有正确覆盖所有受影响的损失，且满足小噪声等额外极限条件，才有进一步逼近原目标梯度的基础。原直接 loss stream 使用当前 token，attention 的 k/v 等用衰减的未来 credit；增加 K 不自动把缺少的未来目标或衰减改为完整的原目标。

一个只用于说明条件的解析反例：某线性模块两位置输入为 `(1,0)`，输出为 `(w,0)`；后续因果运算把第一个输出用于第二位置的目标，令第一位置损失恒为零，第二位置损失为 `(w−c)²`。只给每个扰动当前位置损失时，第一个误差为零，第二个误差乘零输入，因而该模块重组更新为零；真实总目标导数为 `2(w−c)`。这是一般因果结构下“无限采样就等于 BP”所需额外条件的反例，不宣称默认 GPT 的全部实验更新为零，也不否定文中测得的相近方向与有效学习。

独立 token 噪声可减少搜索维度和提供更多局部观测，但 attention 会耦合 token 的损失，不能把每个 token 自动当成完全独立的训练试验或效用证据。

## 6. 对 Hepta 的具体可复用部分与剩余门

可复用的是有实际数值定义的隐藏层学习规则：冻结本次 base 和输入，保存实际激活；用可重复的有限扰动与实际目标误差估计局部信号；再按线性模块外积或 embedding scatter 更新。它允许研究比固定 feature ridge 更广的变化。对于已知、低维、平方损失的线性头，Hepta 现有闭式更新仍有独立的结构优势；没有理由仅为“统一无 BP 名称”换成大量 Monte Carlo 采样。

进入现有 Circuit/Cell 产品仍须实际打通：

| 接口/证明条件 | Dust 提供了什么 | Hepta 仍需维持的实际条件 |
| --- | --- | --- |
| 目标 | next-token 交叉熵和可重算前向 | ordinary observation、teacher action 与 task utility 的区别；真实 TrainBound 和来源撤回门 |
| 当前模型与输入 | 每 GPU 相同模型、相同 batch、不同 RNG stream | 相同 base artifact、输入/target/recipe/generation；禁止跨 base 随意平均 |
| 合并 | 同步 all-reduce 目标与参数估计 | 分片采样覆盖、去重、完整归属和实际数值 ABI；Q24 与浮点不能借同名公式视作等价 |
| 数值更新 | SGD/动量、有限性检查 | 原发布 CAS、artifact/current/withdrawal、父 lineage、旧能力保持和失败恢复 |
| 成本/效用 | 有可研究的 estimator，论文有有限实验 | 同质量全流程成本与独立效用评估；源签名、loss 变动或 population 数不是发行奖励证明 |

最值得借用的不是“绕过所有学习限制”的结论，而是把隐藏层 credit assignment 化成显式、可记录、可核成本的候选算子。是否更快必须在同质量、同资源和完整门禁下另证；本审查不授权或启动这样的训练。

## 审查状态

`SOURCE_AND_PRIMARY_PAPER_REVIEW_ONLY`。源码身份、方法边界和控制流成本已核；作者实验没有独立运行。公开代码缺少完整实验执行优化，论文网页未提供不可变发行对象；它们均为明确的复现限制，而不是证明方法无效。
