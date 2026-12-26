# 七处声明和预测读取已在一个候选里出现

[独立可运行检查](dec26_joint.py) · [两次主干变化和候选路径清单](dec26_joint.json) · [此前分支及文本清单](DEC26_TEXT.md) · [宿主测试](FORECAST_JOIN.md)

截至 [26eb2d63](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/26eb2d635916be55600fdd1c47cc4d07d24e2805) 的 main 全树，以及本研究分支的独立提交 [a1eb97fc](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a1eb97fcdcf44970b2ee58e4e4cc82a20dc687ba) 分开统计。前者用于了解同期研发，后者是本次测试和接入的位置。没有向主干、其他研究或重写分支写入。

| main | 新提交 | 路径总数 | 唯一对象 | 展开路径字节 | 新增路径 |
|---|---:|---:|---:|---:|---:|
| 94019531 | 见上次 | 20,402 | 19,429 | 337,508,871 | 见上次 |
| 55a5ac90 | 5 | 20,503 | 19,528 | 338,784,065 | 101 |
| 26eb2d63 | 7 | 20,586 | 19,607 | 339,474,261 | 83 |

两次新增均限于同一 WSP 研究目录。逐对象重读、验证 Git blob、重算有序摘要。新增 Python 和 JSON 解析 10、71 份和 26、39 份。第一次串联八个 Git 对象库时 Git 对过深的引用报缺失。改为直接列出实存对象路径，重读全部 19,607 个不同对象，共 332,752,427 字节。目录清单和文件内容的散列分别记录。完整读取不等于所有代码都已建立行为测试。

## 候选树中的变化

[上一轮 5,907 个分支头](DEC26_AUDIT.md)的历史清单中，七处指定 Rust 声明同时出现的分支头为 1 个，再要求预测读取则为 0 个。本次单独重读候选 `codex-rs` 下 6,785 份 Rust 路径，共 94,143,867 字节。所有内容与相应 Git 文件身份相符。八处条件现在都可在同一目录树定位。没有重新估计其他分支的实时总数。

| 检查内容 | 位置 |
|---|---|
| 功能分类和通用接口 | [CellRoleV1](../../codex-rs/hepta-types/src/cell_role.rs) · [CellKernelV1](../../codex-rs/hepta-neuron/src/cell_kernel.rs) |
| 记忆信用和分化 | [CellMemCreditOwnerV1](../../codex-rs/hepta-neuron/src/cell_mem_credit_owner.rs) · [CellSplitPlanV1](../../codex-rs/hepta-runtime/src/cell_split.rs) |
| 运行时学习所有者和迭代 | [AgentdLearningOwnerV1](../../codex-rs/hepta-agentd/src/learning_owner.rs) · [LearningIterationCoordinatorV1](../../codex-rs/hepta-learning-artifacts/src/learning_iteration.rs) |
| 真实学习入口和预测读取 | [run_intelligence_with_learning](../../codex-rs/hepta-infer-worker-host/src/native_terminal_learning.rs) · [预测读取引用](../../codex-rs/hepta-agentd/src/intelligence_forecast_owner.rs) |

这些是**源码共存条件**。它们与 PERC、MEM、PRED、CTRL、ACT、VERIFY、LEARN 七种功能职责没有逐项一一映射。能否在同一普通任务中调到、能否授权读取及更新、选择后是否发生外部效果、冷恢复是否保留收益，需要分别提供行为证据。

## 主干的最新证据对路线的约束

- [E6 容器登记验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/research/wsp_continuation_20261226_e044/registered_e6_profile_v1/RESULTS.zh.md)报告 32 项通过，覆盖两个不同的真实容器。[P641 事务](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/research/wsp_continuation_20261226_e044/registered_p641_runtime_v1/DESIGN.zh.md)在该提交只有预注册方案和假服务资格程序。不能把前者计作后者通过，也不能由任何一项推断允许切换活跃实例。
- [终端偏移诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/research/wsp_continuation_20261226_e044/terminal_offset_development_v7/result/RESULTS.zh.md)在已暴露的 48 个环境上重建 24,760 个实际预测。原模型合法提交时若概率偏离一半，两个相反分数至少一个严格为正，STOP 为零，因此 STOP 无法胜出。固定共同偏移能改变这一限制。沿用训练阶段阈值后，训练 32 个环境的混合目标提高 0.003759680123，平均回报下降 0.000625065824，调用增加 0.035351234303。旧选择组 16 个环境根分布未变。权重修改次数为零。
- [本分支终端判决](TERMINAL_CHOICE.md)检验的是数值实现和受限动作集合。把方向分数和费用尺度一起处理时，需要同尺度地校准继续行动的价值。只验终端两项的比较不会确定何时应该继续读取。对照、观测和计价都要保持一致，部署仍需独立任务和版本裁决。
- [配对不确定性](PAIRED_CELLS.md)与[十六条时间序列](SHARE.md)分别给出误差和跨任务迁移限制。[动作更新](SHARE_ACTION.md)及[实际读取](JOINT_READ.md)显示，概率、行动、费用要分别验收。下一轮以[真实回复](RECEIPT_PLAN.md)检验保留已付费数值的增益。

## 复现

MAIN 包含表中主干提交及完整对象。BRANCH 包含研究提交及父树。CHECKOUT 是检出 a1eb97fc 后的目录。允许额外给出只读工作目录，逐文件校验身份后才读取，缺失时回到 BRANCH 的 Git 对象。无需执行任何附带的模型训练、资格或预注册命令。

~~~sh
python3 -B -S dec26_joint.py "$MAIN" "$BRANCH" "$CHECKOUT" | cmp - dec26_joint.json
~~~
