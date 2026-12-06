# 固定 HCSN 的动态跨 Cell 消息诊断：实际结果

## 结论与范围

本轮已验证一个比“学出了 Neural Circuit”更窄、但实际有用的命题：**三个已冻结 HCSN 模型在旧 validation 数据上的预测，依赖本 episode 的动态跨 Cell 消息。** 保留全部权重、标准化和最终 head 后，将跨 Cell 消息清零、替换为训练均值或跨 episode 置换，三个 seed 的 MSE 均上升。self-feedback 在所有条件中保持原值。

原通信的训练/验证 features、验证标准化 features 和最终 scores，先与上游保存结果逐 bit 完全一致；全部三个 baseline 通过后才开始九个干预。原始 `Network32.forward` 与本轮带观测的执行路径也逐 bit 一致。21 份冻结源码/输入的 hash 在执行前后相同。

这些是已经用于原 head 选择的 64 个 validation episodes，**属于观察结果后的诊断，不是 fresh test**。本轮没有重训任何 head 或 hidden weight，也没有学习拓扑。结果不能证明通信优于重新拟合的无通信 Cell，更不能证明去中心化训练、生产网络或 foundation model 已成立。

## 固定来源

上游仓库固定提交：
[951e6f06b6b5a0595a3714df7767426f8e71c546](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/951e6f06b6b5a0595a3714df7767426f8e71c546)。

使用 `qualification/hcsn_continuation_20261205/dynamic_network/standardized_fp32_readout/fp32_run/`
的三个 `*_hcsn_standardized_fp32.npz`，seed 为 65201、65203、65209。输入来自原
`task_run/data_{seed}.npz` 的 128 个 train_x 与 64 个 validation_x/validation_y。
数值 runner 没有解码 train_y、test_x 或 test_y。

源文件和输入的逐项摘要位于 `SOURCE_SEAL.json`，它在数值执行前封存。
seal SHA-256：`b787020265b61f83638d33b9c33005337c36a50e67e85172d006d47cf79bfc3f`。
实验脚本 `diagnostic.py` SHA-256：
`4930d144dd62f34ffc1880e21cc7df704ed1af0b4bd77a5b01f5361970468e35`。

## 四种通信条件

每步从 8 个 Cell 的状态产生各 3 维 FP32 摘要。对于某个接收方，自己的三维
摘要始终保留；只对另外 7 个发送方应用以下操作。

| 条件 | 处理 |
| --- | --- |
| original | 使用本 episode、同一时刻的真实摘要 |
| zero_cross | 用精确 FP32 零替代跨边消息 |
| mean_cross | 用该发送方的固定训练均值替代跨边消息 |
| permuted_cross | 用另一个 episode、同一时刻的摘要替代跨边消息 |

均值来自原通信下 128 train episodes × 40 个 pre-step 时刻的消息，先用 FP64
求均值，再一次转换到 FP32；不接触训练标签。每发送方的置换由
`default_rng(model_seed + 772000 + sender)` 产生一个 64-cycle derangement，
没有固定点，并在所有时刻和接收方复用。置换和训练消息原数组全部保留。

为了不把 FP32 reduction order 的变化误当成消息效果，四条件都进行八次同形
完整 GEMM，每接收方只保留自己的输出列。原条件的这一执行方式与原 backend
及保存结果的逐 bit 检查全部通过。原数值 state step 直接复用固定 backend；
`BACKEND_DIFF.patch` 保留了 forward 中增加观测和消息替换的明确差分。

最终预测始终按原合同执行：先 `(features-center32)/scale32`，再乘原 FP32
head。没有把标准化 head 错用于 raw features，没有重算 center/scale，也没有
改动原候选或根任务的任何已封存制品。

## 实测结果

每个数值是该 seed 的同一组 64 个 validation episodes 的 MSE。

| Seed | 原通信 | 跨边清零 | 训练均值替代 | 跨 episode 置换 |
| --- | ---: | ---: | ---: | ---: |
| 65201 | 0.0000491329895665 | 92.1014641652 | 24.0687720306 | 0.1774459822 |
| 65203 | 0.0000478636362498 | 538.390165619 | 0.5149598516 | 0.0493856566 |
| 65209 | 0.00000743948247595 | 499.725301707 | 10.5010745466 | 0.9326553357 |

12 条件都产生有限的 FP32 features、状态和预测。整个 validation 诊断的最大
概率质量漂移为 `1.0728836059570312e-6`，最小状态为 0，满足原
`1e-4 / -1e-7` 不变量门；没有 clipping 或重新归一化。

每个条件的 NPZ 保留 64 个预测、原标签、raw/normalized features、全部最终
状态、40 步不变量记录，以及相对原通信的逐样本 squared-error difference。
`RESULT.json` 保存精确 MSE、差值、预测差、各阶段时间和所有结果摘要。

## 为什么不能把巨大 MSE 差写成“组织结构已证明”

清零同时改变了跨边动态信息和原常量 drive；均值替代保存一部分常量基线，
但也移除了时间变化。跨 episode 置换保留时间位置和消息形状，却破坏本
episode 的对应关系；它在三个 seed 上同样恶化，因此失败不能全部解释为
“只删掉了一项常量 bias”。

同时，本实验故意冻结 head 和标准化。原 head 针对 dense reservoir 的 features
拟合，干预改变 hidden trajectory 后可能产生很强的分布失配。在线性实数表达
中，其敏感性包含 `readout_k/scale_k`，小 feature 变化就可能变成大预测差。
所以 MSE 达到数十或数百说明这一冻结系统对指定干预十分敏感，不能解释为
重新拟合的无通信模型必然失败，也不能将其数值倍数称为 Neural Circuit 的
普遍收益或扩展规律。

当前三个候选的 hidden weights 仍是固定随机初始化，全连接边集合也固定。
本轮关闭的是“当前预测是否真正依赖动态跨 Cell 消息”这个局部问题。
同预算 learned-vs-fixed 图、重新拟合的稀疏/无通信对照、独立新用户数据和
通信必要性的输入合同仍需单独验收。

## 实际资源与完整计时

| 项目 | 结果 |
| --- | ---: |
| 整个子进程墙钟（含启动、imports、读写和退出） | 1.570230174999 秒 |
| 子进程 user CPU | 1.403177 秒 |
| 子进程 system CPU | 0.166824 秒 |
| 带观测 train forwards | 3 |
| 带观测 validation forwards | 12 |
| 未修改原 backend validation 对照 | 3 |
| fit / gradient / 外部 API / GPU | 0 / 0 / 0 / 0 |
| 数值线程 | NumPy 与 SciPy 的实际 OpenBLAS pools 均为 1 |
| 原定上限 | 60 秒 wall / CPU；runner 在 55 秒自停 |

source seal 的 hash/diff 准备另计 0.010598577 秒。代码编写和人工/独立审查
没有伪装成上述数值运行耗时。`EXECUTION_RECEIPT.json` 是外部父进程对实际
启动、返回码、总 wall/CPU、log 和 seal 的回执；实际返回码为 0。
没有为凑时长启动额外 seeds、训练任务或长期后台作业。

## 文件与复核

- `PROTOCOL.md`、`diagnostic.py`、`BACKEND_DIFF.patch`、`SOURCE_SEAL.json`：执行前冻结合同和明确实现。
- `*_train_gate_arrays.npz`、`*_baseline_gate_arrays.npz`：原始基线与逐 bit 对照数组。
- `*_preprocessing.npz`：128×40 训练消息、FP64/FP32 均值、8 个固定置换及训练不变量。
- `*_{original,zero_cross,mean_cross,permuted_cross}.npz`：全部条件结果。
- `RESULT.json`、`EXECUTION_RECEIPT.json`、`run.log`：真实执行、成本和检查结论。
- `ARTIFACT_MANIFEST.json`：本轮完成制品的名称、字节数和 SHA-256。

根任务另派 agent 做独立只读复核。独立结果应以其新增 review 文件为准，
本报告不提前宣称审查通过，也不把作者自身的基线检查称为独立审查。
