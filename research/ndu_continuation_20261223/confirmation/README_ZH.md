# 固定 V2 政策的官方未用分区确认

## 已核验的来源关系

UCI 的原始 [optdigits.names](https://archive.ics.uci.edu/ml/machine-learning-databases/optdigits/optdigits.names) 明确列出 `optdigits.tra` 为 3,823 行、`optdigits.tes` 为 1,797 行，并说明两部分分别由 30 人及另外 13 人贡献。[官方 sklearn 数据说明](https://scikit-learn.org/stable/datasets/toy_dataset.html#optical-recognition-of-handwritten-digits-dataset) 明确 `load_digits` 的 1,797 个样本是 UCI test 分区的副本。

这支持一个以前未用分区的确认实验。执行时还必须逐行验证来源关系：将官方 `tes` 的像素除以 16 并转 float32，按旧归档原始 ID 与 train/validation/test 全部 clean targets 和 labels 精确对齐。任何像素、标签、原始 ID、覆盖范围或文件身份不一致，都中止本设计。不会在失败后自行重排官方行或挑选匹配样本。

本目录建立时仅查询上述官方元数据及已知旧归档，没有下载或查看新 `tra` 样本，没有读取 V2 新结果。

数据署名：E. Alpaydin、C. Kaynak，1998，*Optical Recognition of Handwritten Digits*，UCI Machine Learning Repository，[DOI: 10.24432/C50P49](https://doi.org/10.24432/C50P49)。[UCI 数据页](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits) 标示 CC BY 4.0；结果归档保留官方原始 ZIP 和来源说明。

## 冻结协议

[PROTOCOL.json](PROTOCOL.json) 的 SHA256 为：

```text
d2cde87cfedbc1f6449d4c45fb995cd669f5077b3595a6fe4793c54644f6f611
```

协议在 V2 确认结果及新分区样本被读取前固定。无论 V2 开发结果正负，都采用各 seed 的旧 validation 所选 width100 policy 和静态路线，保留原 generator、G、费用和 18,000 MAC 预算。程序不训练、不拟合、不搜索新路线或超参数，不根据确认结果改变 fallback。

唯一新 corruption 主种子为 `2026122303`，每行使用 `[2026122303, official_tra_row_id]`，完全保留旧 `src/data.py` 的 noise levels、缺失概率和操作顺序。每行只有一次固定噪声实例，在全部 seed 和策略间共享。样本生成与 bootstrap 使用协议明列的分离 SeedSequence。

主结果是全部 3,823 行上，三个固定 seed 的 exact finite expected utility 差的平均值。全部重复像素行、跨官方分区的像素匹配都保留，只做单独诊断。不存在按新结果清洗或选择测试集的步骤。

5,000 次 bootstrap 以官方图像行 ID 重采样，每次同时带上三个 seed 和两种策略。数据的 65 个字段没有逐行 writer ID，因此这是 **image-row bootstrap**，不能称 writer-cluster CI，也不包含重新训练 seed 的不确定性。官方元数据中的 writer 分离与统计区间是否处理 writer 相关性，是两个不同问题。

## 执行接口

仅依赖 Python 标准库和 NumPy。输入的 V2 目录必须包含 `policies.json`、`SELECTION_FIXED_BEFORE_TEST.json`、`training_split.json`、`environment.json`。程序核验原政策封存、对应 V2 source hashes、固定生成器和旧数据文件身份。

`confirmation_data.py` 负责来源、封存检查、CSV、原始 ID 对齐、重复检查和 corruption；`confirmation.py` 负责评价、汇总、归档和执行顺序。两模块均低于 500 行，运行身份与归档源码同时收录两者。这是对原单文件实现的机械拆分，没有改变协议或预定数学规则。

```bash
python confirmation/confirmation.py \
  --bundle /path/to/hepta-ndu-joint-20261220 \
  --policies-dir /path/to/sealed-v2-output \
  --official-zip /path/to/official-uci-download.zip \
  --output /path/to/new-confirmation-output
```

上述命令应从 `research/ndu_continuation_20261223` 执行。程序自己不联网，不会下载新数据；官方 ZIP 由已授权计算流程在协议固定与源码审查后提供。输出目录必须不存在，以保留失败或先前运行。

小型机制测试使用合成数组，不下载或读取新分区：

```bash
cd confirmation
python -m unittest test_confirmation -v
```

代码先核验来源，再构造一次 corruption，封存输入，随后在固定 batch size 128 下求两种策略的有限期望。每个输入、每个 seed 另实际执行一次动态路径和一次已选静态路径；这些调用只接收可见输入、冻结权重及政策，最终质量评价在执行后进行。实际调用采用独立随机流，不声称是共同随机数配对。

## 输出与可重放性

| 文件 | 内容 |
| --- | --- |
| `SOURCE_RELATION_PASSED.json` | 官方 tes 与旧全部 1,797 行的精确关系核验 |
| `OFFICIAL_MEMBERS.json` | 解析的官方成员名称、字节数和原始字节 SHA256 |
| `DUPLICATES.json` | 分区内及分区间重复像素组、行号和标签 |
| `confirmation_inputs.npz` | 全部原始像素、clean target、label、可见输入、sigma 和行 ID |
| `exact_per_input.npz` | 三 seed、两策略、每输入的全部质量、费用和路线概率 |
| `actual_paths.npz` | 真实路线、最终 token/像素、实耗、时长及紧凑两步 trace |
| `bootstrap.npz` | 5,000 个 paired mean gap |
| `ARRAY_LAYOUTS.json` | 数组轴、route/action 编码、各数组身份 |
| `results.json` | 主结果、逐 seed 与逐质量/成本比较、旧 fallback 和解释边界 |
| `FILE_MANIFEST.json` | 原始输入、模型、政策、来源和结果文件身份 |
| `confirmation_results.zip` | 32 MiB 上限内的完整 payload |
| `ARCHIVE_RECEIPT.json` | 外部归档字节数、SHA256 和 manifest 身份 |

`exact_per_input` 的主要轴为 `[seed, mode, official_row]`；`mode` 顺序为 dynamic/static，seed 顺序为 1103/2207/3301。actual trace 额外有最多两个决策步和最多两个 score，缺失位置采用明确 mask/count，不写巨大逐叶 JSON。

归档包括官方 ZIP、用于源关系核验的旧数据与权重、V2 封存文件和运行所需源码。完整叶分布可由这些内容重建，不需要写入每叶重复像素。归档超限时保留 payload 并报告 packaging failure，不依据结果裁剪证据。

这里确认的是同一 Optdigits benchmark 以前未用的官方分区。即使得到正的净效用差，也不代表新 benchmark、自然语言/声音/视频、一般递归 NDU 或全模态大模型目标已经完成。
