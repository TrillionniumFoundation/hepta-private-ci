# Selected OCE：实际训练、冷恢复与全参数方差记录恢复

本次工作只读恢复已有成功作业 1a29b3a779f-d253-6ccd；没有重新训练或重新计算协方差。源实现固定在 ff0e5fa370c4b22dd374ea56ee904e658d8d8f58 的 research/ndu_portfolio_risk_20261221；原协议、首次失败资格和修复历史保留。

## 实际执行与对照

38 项资格通过，6 个 fit 共 360 次更新，其中 selected 180 次；3 个 seed 为 4103、5207、6301，每组 60 步、32 输入、4 次 iid draw。相同初态、批次和顺序 categorical 随机流，运行顺序为 dense/selected、selected/dense、dense/selected。此处只比较同一个条件 OCE 目标的两种实现。

| seed | dense 训练循环 ns | selected 训练循环 ns | selected/dense | 终点 CE5 |
| --- | ---: | ---: | ---: | ---: |
| 4103 | 785505416 | 419913735 | 0.534577772 | 0.6241739765506809 |
| 5207 | 849218580 | 416903851 | 0.490926436 | 0.6231027613944007 |
| 6301 | 737304792 | 403655404 | 0.547474272 | 0.6242484003853483 |

时间窗口包含训练 journal 和中点检查点，终点评价另计。所有 pair 的 60 次路径与 RNG 哈希逐步相等，终点 CE5 相等到记录精度；每对 91 个模型/critic/Adam/批次/RNG 数组按协议通过，最大绝对差分别为 1.1102230246251565e-16、6.938893903907228e-16、2.220446049250313e-16，不能称逐位相等。

selected 更新的 full-tree 调用为零。每个 dense fit 的 generator/actor 前向 MAC 为 1241149440；selected 分别为 22437056、22279264、22242336；每个 fit 的 critic MAC 均为 7925760。这是实际执行的前向账本，不推算反向 FLOP 或能耗。只有三对、CPU 测量和这一固定模型，不作一般速度结论。

## 冷恢复

原作业已用新 Python 解释器重放每个 selected fit 的第 31–60 步，共 90 次恢复更新。三组路径/RNG 相等，各 91 个保存数组逐位相等，最大误差为零；原中点输入哈希保留。90 次属于恢复核验，不是新增独立 fit。

## 协方差结果改变了原单坐标判断

固定初态、32 个训练输入、14471 个 generator/actor 参数坐标，不包含 critic 参数；枚举每个输入的 320 叶，离线验证 oracle CE5 零基线梯度。概率加权向量均值与 exact-CE autodiff 的最大差为 6.661338147750939e-16。

| 固定批次估计器 | covariance trace |
| --- | ---: |
| iid5 | 12.296410177751532 |
| 每族一次 family5 | 19.73128806671705 |
| iid10 | 6.148205088875766 |
| 已知真实矩的 trace 最优整数 allocation10 | 4.106296590899564 |

family5/iid5 的全参数 trace 为 1.6046380839196295，单独 beta[0] 方差比却为 0.6616187834598163；只有 13/32 输入的 trace 更低。因此单坐标下降不能解释成整体降方差。oracle allocation10/iid10 为 0.6678854285991985，但使用完整枚举和等 draw 成本，未建立含校准、共享计算和实际耗时的净优势。

## 原件与恢复范围

原 archive 为 18715847 字节，SHA256 为 2a07c9b1040197d79f9ad92b6183ebbc1680bc9f49b8f6cb8b5d8eccbd562ef4。本次恢复先流式核完整 archive，再只读 JSON 成员；没有执行或解包归档中的 Python。现存展开文件与 archive 成员的长度和 SHA256 一致。ACTUAL_STDOUT.jsonl / ACTUAL_STDERR.log 是原 H 作业完整流，不是本次恢复任务的训练输出。

TRAINING_RESULT.json、COLD_RESTORE_RESULT.json、EXECUTION.json 保留原字节。COVARIANCE_RESULT.json 为原 JSON 的紧凑投影；原字节 SHA、长度和完整解析值由 RECOVERY_RECEIPT.json 关联，原 32 行也在 stdout 中。恢复作业 1a2a04e6a29-d253-dbde 本身仅做读操作，退出 0，不计入科学训练次数。

输入仍是已经使用过的 512 条训练子集，没有新 holdout。该结果闭合固定条件 OCE 的 sampled-subgraph 执行和冷恢复资格，真实四自然模态、一般递归 NDU 梯度、学习风险覆盖及生产采用仍需各自证据。
