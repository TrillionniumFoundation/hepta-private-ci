# 通信干预诊断：独立复核

**复核通过。12 个条件的预测、特征、最终状态、逐步不变量和全部评分均独立复现；没有发现把截距、标准化或自身反馈误改成通信干预的实现问题。结果支持这三个固定 HCSN 模型在已使用验证集上依赖当前 cross-cell 消息，不能扩大为已学习拓扑、优于重新训练的无通信模型或 foundation model 的证据。**

## 复核方法与结果

独立脚本不导入原诊断的反馈、forward、readout 或评分函数；按 receiver 与 sender 重新构造消息矩阵，仅使用已封印的原 Network32 状态更新定义。重放三个训练序列和全部 12 个验证条件，另外调用原始未修改 forward 检查 baseline。未训练、未修改原制品、未读取 test 数组或 train labels。

- 21 个源码/输入文件、9 个预处理及 gate 制品、12 个条件制品 hash 均一致；execution receipt 的日志及 source seal 链一致。
- 三组 baseline 的原始训练特征、验证特征、标准化特征、已选择读出权重和最终预测，均与 pinned source 的原始制品逐 bit 相同。
- 三组 train messages 的 40×128×24 个 FP32 数值逐 bit 重放；FP64 跨 episode/time 均值及其 FP32 转换逐 bit 一致。
- 24 个 sender permutation 均符合固定 seed 规则、双射、无不动点且恰为一个 64-cycle。
- 12 个条件的 final state、raw/normalized features、prediction、target、invariant trace 和逐样本 paired squared-error difference 均逐 bit 一致。MSE、paired MSE、prediction delta、mass error、minimum state 与 JSON 完全相同，最大差异 0。

## 保存分数的独立重算

| Seed | Original | Zero cross | Train-mean cross | Episode-permuted cross |
|---|---:|---:|---:|---:|
| 65201 | 4.91329895665e-05 | 92.1014641652 | 24.0687720306 | 0.177445982197 |
| 65203 | 4.78636362498e-05 | 538.390165619 | 0.514959851578 | 0.0493856566234 |
| 65209 | 7.43948247595e-06 | 499.725301707 | 10.5010745466 | 0.932655335699 |
| 三 seed 描述均值 | 3.48120360974e-05 | 376.738977164 | 11.6949354763 | 0.386495658173 |

## 干预的因果含义

每个条件保留同一输入、同一权重、同一非线性状态更新、同一自身三维反馈、同一标准化与最终头。只替换非自身 sender 的消息。所有条件使用相同矩阵乘法形状和归约路径，baseline 又逐 bit 对上原实现，因此这些观察值确实反映该干预对完整冻结系统的总效应。

mean_cross 用全部训练轨迹的时间平均，而非每个 timestep 单独的均值；它会同时改变动态变化与阶段性的消息偏置。permuted_cross 置换的是 episode 索引，不是 cell 节点或边；sender 身份与 recurrent 权重始终未变。每一步使用当时被干预轨迹的消息，随后各验证 episode 会通过这些消息相互耦合。它是离线跨 episode 干预，不能把 64 个误差看成互不干涉的独立因果重复，也不是随机拓扑对照。

大幅 MSE 上升包含隐藏轨迹/联合特征分布改变及冻结读出头对变化的响应，不能把其全部幅度解释成通信的普遍收益、信息量或必要带宽。特征单坐标范围相近也不保证联合分布不变。本次没有重训 head 或无通信模型，因而没有比较这些模型在适应新特征后能达到的性能。

当前数据是先前用于选择读出头的原 64 个 validation episodes，属于事后诊断。结果证明当前固定模型的计算依赖，不证明未见任务泛化、跨用户迁移、自动电路生长、稀疏拓扑发现或独立 cell 协同形成新 foundation model。

## 证据边界与完整性

源码封印在执行前的时间记录与 execution receipt 顺序一致，但这些是本地可复现记录，不是外部认证时间戳。全部原始文件保持不变；本复核另记录 SOURCE_SEAL、RESULT 和 EXECUTION_RECEIPT 的 SHA-256，以固定本次所检视的结果。

独立复核耗时 1.2935 秒，单 CPU 数值线程。源实验外层进程耗时 1.5702 秒；这是小型诊断成本，不是训练或实际网络通信基准。

可运行 `independent_review.py` 复核；完整计数与绑定 hash 在 `INDEPENDENT_REVIEW.json`。
