# 低跨数据识别质量：隔离训练分布与 encoder 的小型后续方案

## 目标与现有结果的角色

先查明低识别质量来自训练分布、冻结表征还是分类 readout，再增加 portfolio 优化。R2/R3 的完整 MNIST 10,000 行已经用于研究判断；它从现在起属于历史数据。重新缩放、裁边、调噪声或更新模型后，在这 10,000 行上的结果只能标为历史诊断，不能再次称未见 holdout。当前新控制方法改善 root CE，同时真实 token accuracy 约 14%–15%，并且 static STOP 的 root CE 高于这些新策略；这不能说明生成器能力问题已经解决。[既有独立验收](../results_review_20261227/INDEPENDENT_REPORT_REVIEW.json)

本方案现在只完成设计、官方来源核对和与图像/标签无关的行号划分。没有下载 MNIST 60k 图像或标签，没有读取新 holdout，也没有运行新训练。

## 数据来源及分工

选择 MNIST 官方 training pool 的 60,000 张 28×28 uint8 灰度数字，类别为 0–9。Keras 官方文档同时说明 10,000 张 test split 及 CC BY-SA 3.0 数据许可；本方案不把这 10k 重命名为新测试。TensorFlow Datasets 的官方元数据独立列出相同训练/测试数量和图像形状。[Keras 数据说明及许可](https://keras.io/api/datasets/mnist/)；[TensorFlow Datasets 元数据](https://www.tensorflow.org/datasets/catalog/mnist)

原始入口只取 TorchVision 官方实现所列的两个 train IDX gzip 文件。其发布的 MD5 用于匹配该固定数据版本；实际下载后还要记录完整 SHA256、字节数、IDX magic、形状和解压边界，不能把 MD5 当作完整供应链证明。现在不填写未实际取得的 SHA256。[TorchVision 官方资源定义](https://docs.pytorch.org/vision/stable/_modules/torchvision/datasets/mnist.html)

| 角色 | 官方镜像 URL | 官方资源 MD5 |
|---|---|---|
| 训练图像池 | https://ossci-datasets.s3.amazonaws.com/mnist/train-images-idx3-ubyte.gz | f68b3c2dcbeaaa9fbdd348bbdeb94873 |
| 训练标签池 | https://ossci-datasets.s3.amazonaws.com/mnist/train-labels-idx1-ubyte.gz | d53e105ee54ea40749a09fcbcd1e9432 |

避免直接调用会遍历全部四个 resources 的通用下载器；输入准备程序显式只接收这两个 train 文件。原始 IDX 只含图像/标签，不据此宣称 writer 独立。

已经用 `PCG64(2026122711)` 对 `0..59999` 生成一份固定 int32 行号排列，不依赖任何像素、标签或评价结果。其 `.npy` 为 240,128 字节，SHA256 `1f08218eb483a888d5b072f1651d6968f3b31ca6acb9ee94274bfacfaaf2a382`；文件在普通 Git 单 blob 限额内。这仍是待主审发布的 draft，不冒称已经完成预注册。[划分源](freeze_split.py)；[划分记录](split_draft/SPLIT_DRAFT.json)

| 池 | 固定排列位置 | 名义行数 | 允许用途 |
|---|---|---:|---|
| fit | 0–49,999 | 50,000 | 梯度、训练损失、训练期成本校准 |
| development | 50,000–54,999 | 5,000 | 预先规定的 checkpoint 选择与诊断 |
| sealed | 55,000–59,999 | 5,000 | 全部候选封存后的第一次完整评价 |

独立输入准备阶段先做 label-blind exact-duplicate 审计。使用原始像素与固定 8×8 clean target 两种身份；不能利用标签、预测值或误差筛行。sealed 中若与此前已研究的 5,620 个旧数字或历史 MNIST test 的 clean target 重合，先隔离，不补行。fit/development 与保留下来的 sealed 重合时隔离前两池；fit 与 development 重合时隔离 fit。固定行号不重新抽选，原数量、隔离 ID、原因和最终计数均发布，且不据结果补满 50k/5k/5k。若任一池保留不足名义数量的 90%，暂停该数据方案并记录原因，不能悄悄替换抽样规则。相似笔迹和同 writer 仍不能由 exact-duplicate 检查排除。

准备程序可以在受控 ingest 环境内做拆分和身份核对；训练作业只获得 fit/development 成品，sealed arrays 不交给训练作业。完整原始 60k 本身包含待隔离的 sealed 行，因此这里只核元数据；真正取得原文件须在划分、输入处理及访问边界冻结后进行。

## 最小四组实验：相同推理路径与成本

所有组都从相同三个旧 generator checkpoint `1103/2207/3301` 各自的 F32 权重精确提升为 F64 开始；所有正式新比较均使用 F64，避免把数值格式变化混成训练收益。沿用 28→8 面积平均、`/255`、原固定噪声和可见掩码规则，不根据旧 10k 或新的 sealed 更换预处理。

本轮全部只执行 static STOP：输入 encoder 后直接产生一个数字类别 token 和 8×8 图像。推理仍真实执行，且均为 5,792 个已登记线性 MAC；不调用 policy head 或两个 refiner。这使识别诊断不被减少 refiner 调用的成本收益掩盖。

| 组 | 梯度数据 | 可训练参数 | 回答的问题 |
|---|---|---:|---|
| S0 | 无 | 0 | 相同 F64 起点的基线 |
| S_old | 原 1,078 个训练 clean target/label，重采样及同规则腐蚀 | encoder 两层与 token head，共 4,826 | 相同训练预算下，仅继续使用旧分布能否改进 |
| S_probe | 新 fit 池 | token head，共 170 | 冻结 16 维表征是否已经包含可用的类别信息 |
| S_encoder | 新 fit 池 | encoder 两层与 token head，共 4,826 | 允许 encoder 适应新分布是否带来额外收益 |

三个训练组的 image head 和两个 refiner 均保持原权重。训练目标统一为 token 交叉熵加 foreground-weighted pixel MSE；S_probe 的图像项在其参数上为常数，S_encoder/S_old 则允许该项通过冻结 image head 对 encoder 反传。这隔离了 encoder 可训练性的作用，暂不同时放开 decoder、增加隐藏宽度或更换目标函数。

因此三个主要对比分别是 S_encoder−S_old（梯度训练分布）、S_encoder−S_probe（encoder 更新）和 S_probe−S0（readout 适应）。每个 seed 都完整报告。此处检验的是现有小模型及其输入表征，不把结果上升为四模态大模型或 HCSN 主体的能力证明。

## 固定训练与候选选择

建议预注册：8 个 virtual epoch，每 epoch 恰好 50,000 个训练行访问，batch 128，最后一个 batch 80 行；每组共 3,128 次 Adam 更新。S_old 通过固定随机顺序循环其有效旧池；新数据组共同使用同一 fit 行顺序和同一腐蚀随机流。若 label-blind 去重减少 fit，固定预算通过预先规定的循环补访问次数，不加入新样本。损失按真实 batch 行数归一化，末批不能当 128 行。

Adam 参数可沿当前生成参数默认：学习率 `1e-3`，beta `(0.9,0.999)`，eps `1e-8`，全局梯度裁剪 5，不增加超参数搜索。保存初始及 8 个 epoch 端点；只按 development 上同一 `CE + weighted MSE` 选择，完全相等时保留更早端点。development 一经使用就明确属于已见选择数据。

先提交来源/划分/处理/训练规则，再实施并资格验证新的 base-only 解析梯度。资格至少包括独立有限差分、全部 10 个最终 token 的显式求和、目标盲实际生成、冻结参数逐字不变，以及每条实际路径的 5,792 MAC 核对。然后只跑 fit/development。三个 seed 的所有四组候选、来源摘要、训练/选择日志共同封存后，才授权 sealed 的第一次评价。

## 评价与成本上界

首要诊断量是完整类别 law 的正确 token 概率均值 `mean p(label|x)`。同时报告 argmax accuracy、固定共同随机流下实际抽样 token accuracy、所有输出的 weighted pixel MSE、joint quality、root CE、mean conditional CE、实际图像和线性 MAC。STOP 的精确矩可直接与 10 叶穷举互核：

\[
M(x)=e^{2\lambda\,5792}\{1-p_y(x)+p_y(x)e^{-2[1-e(x)]}\},\quad
CE=-\tfrac12\log\bigl(n^{-1}\sum_x M(x)\bigr).
\]

这里 `e(x)` 是所有像素计算的加权 MSE，`p_y` 只在离线 scorer 中使用真实标签；线上 forward 不接收标签或干净 target。仍取既有 `lambda=5e-6`。不得平均 conditional CE 来代替 root CE。

名义 sealed 5,000 行按固定至多 1,000 行分片，保留隔离后的原 row ID，不补结果缺失行。每 seed 四组最多 20,000 次真实 STOP forward；三 seed 共最多 60,000 次。实际图像以 float64 保存的原始数组上界为每 seed `4×5000×64×8=10,240,000` 字节，另加 token、law、成本、ID、日志和清单，按 32 MiB 产物上限预先核算。每条路径相同 5,792 MAC，不能借降低算力获得识别对比的表面优势。

训练的可核对规模是 9 组训练作业（3 seed×3 arm），共 28,152 次更新及 3,600,000 行访问。每 arm 的 forward 线性 MAC 为 `400000×5792=2,316,800,000`；反传、非线性、Adam、数据处理和 I/O 必须另计，不能把该数当完整 FLOPs 或 wall time。

原始 60k 图像 IDX 的像素负载为 47,040,000 字节；完整 float32 `x(60000,128)` 与 `target(60000,64)` 共 46,080,000 字节。保存原图、处理后数组、标签和旧输入仍可在 1 GiB work-file profile 内安排；这是文件字节规划，不是 RAM 保证。先使用既有 HeptaRuntime Colab/Kaggle CPU 队列，一个 seed×arm 一个最多 600 秒作业，内部提前保存完整 checkpoint/optimizer/RNG/已完成 step，并记录真实 wall、process CPU、peak RSS 和版本。若超时，只标 partial，不改变 epoch/样本/比较组。

可用的历史量级参照是旧 R3 seed1103 两 arm、各 272 更新，共约 6.10 秒 process CPU；它是完整 320 叶 law 的训练，不能直接当本 base-only 新训练的速度。后续若在 50k 上复用完全同一 R3 联合训练，更新数线性外推约 281 秒 CPU/seed 只是同硬件规划值，仍须实测，不能承诺 Colab 同速度。[旧候选 seal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/joint_training_20261227/results/seed_1103/CANDIDATE_SEAL.json)

首批成本校准只允许使用 fit，选择固定前 128 次更新，校准后必须从同一初始状态正式重跑，不把校准末状态混入候选。校准不改变学习率、架构或训练步数，仅确定相同训练计划的合法作业分段。

## 与后续 NDU portfolio 的衔接

若 S_probe 已明显改进，优先确认 readout/校准与旧分布差异；若 S_encoder 明显超过 S_probe，再把 encoder 训练纳入生成过程；若新 fit 的训练正确率仍低，应先查优化、8×8 信息损失与容量。以上判断只用 fit/development；不让 sealed 反馈决定新增模型。

之后才从共同能力 checkpoint 比较 matched-compute 的 joint moment 与 expected-net，再检查不同 portfolio 的质量/成本。若在这次 sealed 结果后改变模型、预处理或选择规则，这次 sealed 也立即变为历史评价；需要下一份预先隔离的数据或明确降为探索性结果。没有 writer 独立证据时，不声明总体 IID 95% 覆盖，也不把旧 21 项比较族复用到这些新比较。
