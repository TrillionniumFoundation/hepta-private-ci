# 真实文本：冻结随机 HCSN 解析 readout 与 full BP 的探索性对照协议

日期：2026-12-29。此协议为执行前版本；根代理审阅并推送固定 commit 后，才允许 Colab plan/execute。原资格重放的 ZIP 与统计结果不改。

## 问题与既有观察

本轮测量一个限定问题：在相同随机初始 HCSN encoder、相同真实训练窗口流下，冻结表示后用解析 ridge 更新 next-byte readout，能达到怎样的实际 Brier/NLL 与训练/推理成本？与同一架构全参数 BP 及 train-only bigram 比较。它不测试通用深层权重编辑，不证明 foundation model 已成立，也不把“零 BP”解释为零计算成本。

已读主线 `489409ae14c07c2c8cded4b9ecb9719625cb45ad` 的实际 `corpus.py`、`text_models.py`、`train_text.py`、HCSN `model.py` 和 `config.py`。模型明确返回真实 `hidden`，并支持 `return_logits=False`；无须 shadow 模型或复制近似 encoder。输入是 0..255 原始 UTF-8 字节，HCSN 是两层输入条件 phase-type affine scan。

同书 pilot 已公布测试结果：seed 2911、width 32、2 层、batch 8、length 64、100 steps、2 CPU threads；HCSN mean 测试 NLL 2.4387575063，仍弱于完整训练章 bigram 的 2.2894023731。此次书的测试章已经被人看过，**仅作探索性比较，不是新的盲测或确认性显著性检验**。不加载、复用或读取 pilot 的权重。

## 精确数据与隔离

原文本由官方 URL 独立取数；要求 174,311 字节且 SHA-256 为：

```text
01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e
```

若当前下载不匹配，只保留实际版本及差异回执，不静默替换冻结来源。使用原 `corpus.load_book` 和章划分：训练 I–VIII，验证 IX–X，测试 XI–XII；不跨章训练窗口、不归一化文本，不从测试构造词表。每次评价中，验证的 26,149 个与测试的 23,638 个 next-byte target 各覆盖一次；按真实 target 数加权，chunk 以原 API 重置 state。同书重复短语不去重。

固定 paired seeds 为 **2941、2942、2943、2944**。每个 seed 只生成一次 100 × 8 × 64 的训练目标流，调用原 `corpus.sample_batch`，记录该 API 的真实随机 draws、源章/offset、窗口输入/target 摘要，并对源字节切片核对。三种神经方法使用完全相同顺序、相同窗口重置规则。每臂 51,200 个目标更新包含重复抽样，不称作同样多的独立数据。

## 预定方法

### 1. zero_bp_ridge

从该 seed 的全新随机 HCSN 初始化出发，在任何 BP 前固定其所有参数。所有参数 `requires_grad=False`，全部特征 forward 使用 `torch.no_grad()` 和真实 `model(..., return_logits=False)["hidden"]`。初始和结束的全部 encoder 参数逐字节 SHA 必须相同，所有 grad 必须 None。解析更新只生成新的 readout；它不是从 BP 权重提取的表示。

训练 hidden 转成 float64，累积 N、Σh、Σhhᵀ、Σh·onehot(y)ᵀ 与 label counts。均值/标准差只由训练流得到，标准差下限固定 1e-6；不读取 validation/test 特征决定缩放。中心化后，截距等于训练 label 均值，截距不受惩罚。求解：

```text
min_W (1/N) Σ ||z_t W + mean_y − onehot(y_t)||² + λ ||W||²_F
W = (ZᵀZ/N + λ I)^−1 (Zᵀ(Y−mean_y)/N)
```

实际调用 `numpy.linalg.solve`，不显式求逆。记录每个 λ 的矩阵 condition、相对残差、solve 时间及非有限失败。预定 λ 为 **[1e-6, 1e-4, 1e-2, 1, 100]**；验证平均 Brier 最小者入选，完全相等时取列表中靠前者。任何候选失败都保留；不得事后补选 λ。

原始线性输出先作逐行 Euclidean simplex projection，再使用固定 δ=1e-6 与 uniform(256) 混合，得到非负、总和为一、严格正概率。这是 ridge surrogate 后的概率化，不声称在 simplex 约束下找到了联合 encoder/readout 的全局最优。投影需排序，成本计入 validation 和 inference。

### 2. full_bp_brier（主要算法对照）

与 zero-BP 的**全参数初始张量 hash 完全相同**，随后全参数训练，包括 embedding、两个 HCSN block 和 vocabulary head。100 steps；AdamW lr=0.003、weight_decay=0.001；clip_grad_norm=5；训练损失为逐 target 的 sum-of-squared probability error，再对 batch/length 取均值。概率为 softmax 后相同 δ uniform 混合。每次训练真实执行 backward；记录全部 100 次及首次三组有限非零梯度、入选参数变化。

这是全参数 softmax/Brier 与冻结表示线性 ridge surrogate 的实用比较，函数族和正则不同；它不隔离为“只有求导算法不同”的因果实验。

### 3. full_bp_ce（预定强参考）

相同初始化和窗口流，使用已实际运行的 mean cross-entropy 训练规则，其余训练设置相同。保留该臂避免只和可能不适合短预算的 Brier-BP 比较。该臂也按下述共同验证规则选 checkpoint。所有参数初始值必须与其他神经臂相同；绝不把训练后的值传给 zero-BP。

### 4. train_only_bigram

强基准固定为原 `corpus.fit_bigram(..., smoothing=0.1)`，只统计完整训练 I–VIII 章。固定平滑，不使用验证或测试频数。该基准接触全部 104,061 个训练转移，而神经臂只处理固定随机窗口流；明确报告这项不同，不掩盖数据预算。另报告同一窗口流统计出的 matched-window bigram，区分数据暴露与模型差异。完整训练章 bigram 只拟合、计时一次，重复列出用于配对比较不创造额外独立 baseline。

## 验证选择与评价

所有神经方法按**验证平均 Brier**选候选；BP checkpoints 固定为 step 0、50、100，平分时较早者入选。zero-BP 在固定 λ grid 选；验证候选个数与搜索成本如实分别报告，不声称等超参预算。全部四个 seed、全部神经臂的选择完成后才构造任何测试批次或测试 hidden；没有自动化测试分数反馈或重选。

主描述指标为 sum-of-squares Brier/target（不是除以 256 的版本）。同时报告统一 δ 概率下的 NLL nats/byte、bits/byte 与 top-1 accuracy。CE 训练目标本身使用原标准 CE，但测试指标全部基于统一概率定义。每次评价需核验覆盖数、有限性、非负性及概率行和。保留所有原始 seed/方法分数、paired 差值、均值、中位数、范围；4 个 seed 只是初始化/采样流，不是 4 本独立书或用户。不输出确认性 p 值、不追加 alpha、不自动采纳。

## 成本、资源和失败

CPU 2 threads，width 32、2 layers、parallel scan、batch 8、length 64、100 steps。每个 seed 的三神经模型都独立从随机种子初始化，先验证相同初值后再运行。顺序执行以限制峰值内存。

记录实际 perf_counter 墙钟：来源解析、窗口生成、模型初始化、encoder forward、统计累积、每个 solve、每个验证候选概率化/计分、BP forward/backward/optimizer、checkpoint 选择、单独 test inference、产物保存。统计训练/选择总成本时包含真实 forward、全部 grid solve 和所有验证；不能只报矩阵求解时间。CPU 上不存在异步 GPU 计时混淆。另记录 RSS 峰值和 tensor/array 字节；仅 RSS 不是 provider 计费。

粗略预估依据已执行 pilot：两个 BP 臂 × 4 seeds 的臂内部分约 68–100 秒；zero-BP 特征、五次 ridge/投影和完整评价额外预留 100–200 秒，准备/保存预留 60 秒。预测范围不作为测得时间。硬运行上限保持600秒，1 GiB工作文件/32 MiB产物合同不放宽；主脚本在520秒软截止前保留部分结果，不能为凑完整表悄悄减少seed/steps或重跑选好结果。实际超时/失败属于结果。

本地未安装 Torch；因此本地只做源码 pin、AST/编译与纯 NumPy 的解析 readout/概率化 oracle 检查，不能声称已执行真实 HCSN 训练。云端会记录实际 Python/Torch/NumPy、参数数、真实 source hash、输入 identity 和更新账本。不联网安装依赖，不读取其他任务的私有 checkpoint。

## 保存范围和未闭合范围

全部失败、partial JSON、参数/特征/样本摘要、实际计时和源文件都保留。原始文本、此次任务自己的 checkpoints，以及选定模型的 test 逐 target target/predicted/Brier/NLL/correct/chunk_lengths 保存在私有运行证据包；验证候选保留聚合值与摘要，不承诺保存全部验证概率；GitHub 仅发布协议/源码/来源 manifest/聚合报告/私有产物索引，不发布原始 CLI 账户回执。

即使 zero-BP 在此小预算中更快或质量接近，也只支持这个冻结随机表示/小文本 readout 条件；不能推出深层表示学习普遍不需要 BP、多用户协同已经发生、真实数据权限已经认证、HIA 已实现运行时加速或 foundation model 已完成。


## 实现审阅后的明确细节

训练/验证 hidden 实际缓存；五个 lambda 共享缓存与同一份充分统计量。测试 hidden 只在所有四个 seed、所有臂的选择完成后构造。任何 BP 权重从未进入 frozen encoder。

训练观测中 min==max 的严格常数特征，其中心化 Gram 行列和 label cross moment 精确设为零。这保留常数设计列的 ridge 目标，避免中心化浮点减法经 1e-6 scale floor 放大伪相关；初版数值发现与原源代码另存。其余求解仍为 float64 近似，残差/condition 不等于一般浮点域证明。

选中模型的逐 target test 输出使用 int64 标签与预测、float64 Brier/NLL 和正确性标记，另存 chunk 长度，避免静默整数截断；不保存完整256概率矩阵。共17份：12份神经臂、4份 matched-window bigram 和1份共享 full-training bigram。总未压缩数值条目约13.3MB；全部代码/数据/checkpoint 实际包尺寸在运行后核对32MiB合同。

测试计时区分完整 scoring/retention、NPZ写盘及文件hash、扣除该写盘后的 forward/probability/metric observation。后者仍包含观测和评分成本，不冒充单token产品生成延迟。每臂训练/选择总额明确计入初始化、实际cache/统计、全部候选solve/projection/validation、checkpoint留存；共同来源解析及窗口生成成本单独记录，不能通过遗漏共享成本宣称全流程速度。
