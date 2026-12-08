# Harmonic NDU actor 的五项数学推进

这些结果延续本目录已经发布的倾斜路径梯度与误差分析。所有参考运算采用精确有理数；每份结果均已独立完整复跑，并逐字节核对。这里没有新增神经训练、随机采样或云端任务。

## 闭合的具体问题

| 问题 | 本次结果 | 条件与边界 |
| --- | --- | --- |
| 原生 actor 的高斯状态使统一 score bound 不成立 | 给出实际 MLP 的二阶矩界、原生电压矩递推，以及物理占用到倾斜占用的密度公式 | 完整 MLP 需要状态矩；仅训练最后一层另有统一 bound；外部反馈和数值失败 law 仍须验证 |
| STOP 无法直接塞进同一个 harmonic action lottery | 在固定、动作无关的流效用下，用正值 affine lift 构造与纯 Bellman 最优值一致的随机松弛 | 必须 F_STOP 大于当前流效用；不能逐样本变换随机 G 后声称得到同一目标 |
| 连续状态上的 uniform critic error 难以验证 | 用原物理占用的加权残差控制 actor 偏差，并给独立双样本验证的置信上界 | 可能空泛；不由训练 MSE 推出；需要正确条件 law 或明确的保守共享 latent 条件 |
| 不训练 critic 能否获得真实 continuation coin | 构造递归 Bernoulli oracle，成功树 score 给精确 actor 梯度，全部重试成本的期望仍为线性 | 固定生成核、固定 STOP、正值边界与正确条件状态；完整成功树不能只取成功 spine |
| 能否进一步压低成功树梯度的二阶矩 | 将递归 oracle 与 killed tilted path 组合，仅累计外部返回 edge 的 score | 内部 queries 和外部后续必须独立；固定 profile 下二阶矩不随时域增长 |

## 对应文件与实际核验

1. [原生矩与密度转移](NATIVE_ACTOR_L2_AND_TILTED_MOMENT_TRANSFER.zh-CN.md)：168 个精确 prefix 检查；核对真实原生源码和参数块。
2. [Learned STOP lift](LEARNED_STOP_HARMONIC_LIFT.zh-CN.md)：16 个有限模型、11,664 个纯策略穷举、384 个有限 cap 行；独立 actor 方向为 2 个。
3. [加权残差偏差界](WEIGHTED_RESIDUAL_ACTOR_BIAS_BOUNDS.zh-CN.md)：1 个三步有限模型的 2 个 critic profile、10 个行、160 个 iid pair outcomes、4 个 cap 情形。未抽取 native holdout。
4. [递归 Bernoulli oracle](RECURSIVE_BERNOULLI_ACTOR_ORACLE.zh-CN.md)：36 个有限模型、时域 0 至 5、174 个递归行、30 个错误成功-spine 反例。
5. [组合精确 sampler](BERNOULLI_TILTED_ACTOR_COMPOSITION.zh-CN.md)：1 个两步模型，两个 cost profile 共 6 个 marked-PGF 行；解析求和无限重试，没有假称实际运行无限树。

每个参考源码和完整 JSON 结果均位于本目录。共同的 Dual/hex 依赖是本目录已经发布的 tilted_actor_path_reference.py，SHA-256 为 3c08c4993bfb17b2bbbe6f8b40153d3e369cf116a3854cb5315d286e841e7c99。独立审查文件说明了实际执行范围和未验证事项。

## 如何进入 Hepta 原生实现

最直接的下一步是一个明确的新 actor 资格 profile：冻结 encoder、原生生成核、固定 STOP 和公开可计算的正值 preference；从完整合法状态 fork 原 proposal，使用独立子查询实现 continuation coin；只保留外部 returned-edge actor graph；所有内部/外部工作计费并完整留存。

公开 preference 可以避免一个隐藏 target 的后验采样问题，但它也改变了学习目标。它不自动具有自然数据分布的严格 propriety，不能冒充现有 proper-pair 全局训练目标的同义实现。若使用隐藏自然目标或反馈，需要先提供正确的信息条件 oracle。

本批 actor 推导不同时更新生成器或 encoder；它们仍需要各自的路径导数、hitting/transport 和输出分布导数。Learned STOP、动作相关流效用或不同 utility 区间也须使用对应的新常数，不能直接继承固定 STOP 的数值界。

这些文件关闭了有明确假设的算法和数学问题。原生 sampler 的实际接口资格、失败 law、墙钟与媒体成本、训练效果和规模扩展仍需独立完成；没有据此宣称全模态大模型已经训练完成或获得全局最优。
