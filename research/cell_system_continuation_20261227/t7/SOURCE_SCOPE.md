# T7 的 MEM 源码依据与未覆盖范围

本次材料提取固定于仓库提交 `bf0c17bac93e3cabe991dc5b399316f579554117`。六文件的 Git blob、字节、行数和 SHA256 见 `AUDITED_SOURCE_IDENTITIES.json`。这是一段有界机制审查，不能代替整个仓库逐行语义审计。

## 已核实的三个层面

1. [memory_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-neuron/src/memory_model.rs) 已有真实整数推理：HMCELL3 加载、manifest/runtime/source 绑定、Q12 hard-tanh 与位输出。其 `prediction_q24` 明确为零。这里没有在线梯度或快慢巩固。完整阅读363行。

2. [MEMORY_CELL_LAB.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-intelligence-eval/MEMORY_CELL_LAB.md)、[model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-intelligence-eval/examples/memory_cell_lab/model.rs)、[controls.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-intelligence-eval/examples/memory_cell_lab/controls.rs) 和 [transfer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-intelligence-eval/examples/memory_cell_lab/transfer.rs) 已有真实 SGD 与迁移。32维冻结词特征、tanh 隐层、两个四分类头；rank8／两个rank4均为320参数。动态臂最多一次 split 和一次 merge，generation 至多3；合并初始化后再训练。共享8M声明训练操作估计上限包含被拒候选，不是实际完整系统 FLOPs 或墙钟等价。Select 门检查各观察域 joint correctness 与固定损失／尺寸／cell数处罚，未来窗口不进入门。来源撤回阻止 bundle 使用，不等于选择性参数遗忘。四文件分别完整阅读143、270、227、98行。

3. [generation_bound.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf0c17bac93e3cabe991dc5b399316f579554117/codex-rs/hepta-memory-retrieval/src/generation_bound.rs) 是带完整 observation cut、source generation、冲突与拒答条件的八通道召回路径，适配结果保留 DENY_ALL。它不能单独充当参数巩固或有来源权限的在线学习。此1176行文件已完整取回并核对身份，语义阅读仅覆盖424–520、790–1023及方法索引；其余不计全文审阅。

已有 `semantic_batch2` MEM 审阅还指出源根均值准确率与按行的损失估计量不同、合成 root 标签不证明来源独立、旧任务2%点估计筛查不是保留概率保证。T7 不复算这些历史实验，也不把历史实验结果混入新样本。

## T7 增补的验收对象

上述代码证明可执行推理、训练、单次结构选择和来源绑定；它们尚未提供完整顺序任务流的快状态／慢参数巩固机制对照。T7 新建有界四维计算实验，使用真实、已冻结 HIA Q32 增量核；前向和数据仍是宿主合成实验。没有将此新四维模型替换进既有 HMCELL3 或 Neuron owner，也没有产生生产 adoption、授权、来源撤回或真实 Agent 行动。

T7 结果即使有利，也只支持该固定表征、共享稳定目标、有限新任务流上的机制比较。原 MEM 的真实数据来源、长期概念漂移、可扩展容量、选择性遗忘与产品调用仍需分别验证。
