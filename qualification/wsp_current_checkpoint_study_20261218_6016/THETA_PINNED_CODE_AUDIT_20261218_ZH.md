# Theta 最新公开代码：方法、成本和 Hepta 接入边界

日期：2026-12-18，America/New_York。审计固定官方仓库提交 e389fc60f3961e72bec04a58a647c07d8971f879。本文件记录实际源码读取和数学分析，没有下载 Theta 权重、安装新依赖或执行 Theta 模型；不能将本文件称为 Theta 实验复现。官方 WeightCode SCAN 的已完成复现是另一项实验。

## 1. 本次读到了什么

已完整读取固定提交的 README、pyproject、train.ipynb、refine.ipynb，以及 pipeline_weight_space.py、tokenizer.py、lape.py、windowing.py。官方仓库报告 MIT 许可；模型权重和数据集各自的许可、Hugging Face revision 与实际文件 SHA 尚未核定，因此没有把仓库许可推广到全部下载物。

| 文件 | 固定 Git blob |
|---|---|
| README.md | 52c8f34e954e0b1219b58ed3ece3dd89a464a2ae |
| pyproject.toml | 5658759312e7b677d71e49db4e2ff17505024a47 |
| notebooks/train.ipynb | 81a8802a053b3ae1dd1cd3ab953dd531cb7e76fb |
| notebooks/refine.ipynb | bb12afa28e2b51c836e9c1dded78cdda28697e1e |
| src/theta/pipeline_weight_space.py | 7c85a163f117024a218483610c51c16129b3be41 |
| src/theta/tokenizer.py | 6a8424c7eff4bb9014585601a0671725d12ed900 |
| src/theta/lape.py | 8ceaa55538c5a542cc78000aa184550e3c2c9b1c |
| src/theta/windowing.py | 59c68728dc2c2bd671499a64cb9ed2556f027feb |

这些身份来自官方 [固定提交](https://github.com/weightspacelabs/theta/tree/e389fc60f3961e72bec04a58a647c07d8971f879) 的目录和完整文件读取。当前仓库代码身份已经补齐，仍须单独固定预训练模型、LAPE 表、数据集和执行依赖。

## 2. 它如何修改权重

Theta 将目标网络的权重分块编码到潜空间，再通过解码器生成权重。其 tokenizer 对非空浮点张量工作，每 token 最多 256 个数；宽度不超过 2 的行采用连续打包，其他行按通道分块。非浮点 buffer 在重建时继承参考 state_dict，解码出的浮点值转换回参考 dtype。位置必须与参考张量的层、行、列顺序一致。[tokenizer 源码](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/src/theta/tokenizer.py)

默认窗口含 2,048 个 token，尾窗补齐。解码需要参考 state_dict 和结构信号；它不是只输入一串无结构参数即可可靠识别任意电路的机制。LAPE 以张量名称和 shape 对应功能描述向量，先采用调用者显式提供的向量，再从内置表中按精确字符串查询；缺失条目直接拒绝。LAPE 的语义描述不能替代因果干预验证。[pipeline](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/src/theta/pipeline_weight_space.py)、[LAPE](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/src/theta/lape.py)、[windowing](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/src/theta/windowing.py)。

## 3. 官方训练示例仍有完整任务梯度

train.ipynb 默认使用 CUDA、Theta 200M、seed=2001 和一个四层 SmallCNN。两种训练都使用 Adam、128 样本 batch、最多 10,000 步，每 10 步计算一次 CIFAR-10 测试准确率，首次达到 66% 即停止。权重 Adam 学习率为 0.003，200M 潜变量 Adam 为 0.03；每个 arm 使用同一初始化和重新播种的 batch 顺序。[完整 notebook](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/notebooks/train.ipynb)

潜变量 arm 每步计算目标网络交叉熵，并调用 loss.backward()。Theta 的参数被冻结，梯度仍通过解码器回传到潜变量。冻结解码器的权重不会消除这部分反向传播。公共 pipeline 的 encode/decode 带 inference_mode；notebook 则直接调用底层 model.decode 保留梯度，不能随意替换成公共推理 API 后仍宣称复现了训练方法。

数据选择也必须精确记录：官方索引是 x_train[: -len(y_train) // 12]。由于负数整除的规则，对 50,000 行得到 45,833 行，而不是将正数整除结果取负后得到的另一个长度。该示例的测试集同时参与反复检查和停步选择，所以它是公开演示的选择集，不能作为复现方另行声称的独立盲测集。

### 3.1 壳层归一化的源码行为

前向始终使用 decode(shell(z))。只有每步之后的 z.copy_(shell(z)) 在第 1,500 步后停止。因此实际前向在第 1,500 步后仍执行归一化。对于范数大于 normalize epsilon 的潜变量，其传给 decoder 的范数仍固定；停止显式投影会改变参数范数、方向梯度和优化器轨迹，不能等同于允许 decoder 使用任意径向尺度。

这是固定源码的行为描述，没有运行对应消融，也没有将它直接判为论文错误。复现时必须先照原代码执行，再将“取消前向 shell”作为另一个独立标记的方法变体。

### 3.2 起点相同需要实际浮点检查

示例用原始权重减去初始解码权重作为残差基底，然后将当前解码权重加回去。理想实数下可构造相同起点；实际执行包含多次 shell、减法、加法和 CPU/GPU 传输，源码没有逐字验证初始模型是否完全相同。公平比较应保存两 arm 的初始完整参数和首批输出，报告浮点差异，而不只引用代数公式。

## 4. 重建精修也使用梯度，但目标不同

refine.ipynb 以 ViT 的已训练权重为目标，默认每窗口做 10 步 Adam、学习率 0.05，最小化带 mask 的相对权重重建误差。这里的梯度来自权重重建目标，不需要任务训练样本，但仍要通过 decoder 反向传播。之后才评价重建网络的准确率。该实验能衡量重建保真度，不能直接证明优于原网络，也不能证明修复了原网络的任务缺陷。[refine notebook](https://github.com/weightspacelabs/theta/blob/e389fc60f3961e72bec04a58a647c07d8971f879/notebooks/refine.ipynb)

## 5. 对 Hepta 的具体意义

Theta 可作为候选参数的生成或压缩工具，也可作为传统梯度对照中的一种参数化。它不能替代 Hepta 已经存在的解析状态、合法动作、固定终端分数、First-Passage/Reset 和 NDU 约束。当前 Hepta 实验已经固定 body 和 Belief；全 state_dict 解码可能同时修改它们，造成预算和行为合同改变。若采用 Theta，必须首先明确编辑域，并逐字恢复所有禁止改变的张量，再重新执行实际模型验证。

直接读写任意张量与理解电路是两个待分别验证的能力。张量名称提示、潜空间重建相似度或某次测试集提升，都不能定位唯一因果机制。Hepta 的可检验路线是先利用解析结构获得动作与价值约束，再检验一个共享参数化能否满足这些约束；无法实现时，明确区分标签选择、表示容量、数值预算和执行语义的问题。

本轮固定 2,241 标签的不可行性证明只适用于相应固定域。它既不否定 Theta 生成其他表示的可能性，也不允许在同一个失败标签域里声称“更强的编辑器必能成功”。三处强制 WAIT 的新闭包诊断提供了另一个策略分支，但仍须捕获实际 H 和验证共享权重。

## 6. 若开展 Theta 实验，必须分别报告哪些量

| 比较维度 | 需要固定或实测的内容 |
|---|---|
| 可训练域 | 原权重、潜变量、允许编辑的 Hepta 张量；禁止改动部分逐字检查 |
| 初始条件 | 完整 checkpoint SHA、初始输出、数据顺序、seed、dtype、设备 |
| 方法成本 | encoder/decoder、目标网络 forward/backward、编辑器推理与候选验证分别记账 |
| 参数修改成本 | 被修改参数数、有效矩阵范数、存储 F32 范数、不可变 buffer 和量化行为 |
| 质量选择 | 设计集、停步/选参集、一次性独立评估集分开；失败种子和未达目标结果保留 |
| 时间 | 冷启动与热执行、GPU 同步墙钟、总 GPU/CPU 时间、显存与下载/缓存开销 |
| 原生采用 | 所有候选通过原模型完整行为和价值门；生成参数成功不等于模型被采用 |

这里列的是复现约束，不是已经执行的 Theta 试验。最新代码审计已经完成；Theta 的预训练权重身份、实际运行和多种子独立质量对照仍未完成。已完成的 WeightCode、Hepta 直接编辑与 2,048 步真实训练比较继续使用各自原始结果，不用新方法名称替换它们。
