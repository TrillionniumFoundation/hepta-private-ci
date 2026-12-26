# V51：最新 Weight-Space Programming 主源核验

下列外部结果来自作者论文及官方仓库，不是本任务的新实测。

| 工作 | 主源 | 与 Hepta 相关的结果和边界 |
|---|---|---|
| CoreTab / CoreWSP | [arXiv:2612.01168](https://arxiv.org/abs/2612.01168)，2026-12-01 | Agent 依据开发集统计直接构造稀疏 ReLU 权重。作者报告同结构梯度训练在 30 任务中有 22 个较差；120 次构造仍耗费 80.5 小时与 26.1M 输出 token。小模型推理优势不直接证明构造总成本优势。 |
| Bench the Weights | [arXiv:2611.37936](https://arxiv.org/abs/2611.37936)，2026-11-27 | 42 个预训练网络加入已知可逆结构缺陷，考查有限前向预算中的修复。作者报告最佳 Agent 平均恢复约 80% 的损失；恢复人为破坏与提高未破坏模型是不同命题。 |
| NeuralOS | [arXiv:2612.11933](https://arxiv.org/abs/2612.11933)，2026-12-07 | 后继可执行编辑依赖当前权重；移除早期编辑需要从保留前缀重算后继请求和准入。作者报告 23 次生命周期删除及 60 次双程序删除一致，本任务未复现。 |

CoreWSP 官方主分支固定为 `996acb066e45753a0e597afefd0709a8b194ee98`。[v1.0.0](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/releases/tag/v1.0.0) 实际存在。353,270,127 字节论文包的发布声明 SHA 为 `c88f7d470a47888b3d4f318b7a09fdca36116efccf12e814ddac956fdadb9d67`；本轮没有下载大论文包。README 的待发布文字落后于 release 状态。

官方[复现说明](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/docs/reproducibility.md) 区分汇总表重建、固定网络评分和重新运行 Agent。基线重训及若干论文消融没有包含在发布实现中，不能把重新汇总当作独立重训。

本任务实际下载了 102,006 字节的官方小 fixture，SHA `2517f7035e06ee6b42f914e48fb37c38ccfe469e51699c1bd7f47e5ead531e2a`，安全展开 12 成员 149,812 字节，并取得同 commit 的 25 个原源码/网络文件。它提供 churn、credit-g、blood-transfusion 三个任务的固定开发数据和折号。准备固定 18 次 build、15 次折外 forward、折内 AUC 与 pooled AUC，以及三次全开发集模型和原 network.npz 的比较。当前这些仍是执行前准备。

[Bench the Weights 官方仓库](https://github.com/Rhine-AI-Lab/BenchTheWeights) 读取时主分支为 `57f94f81aa6e643b6c056830aef15ddcfc738403`，完整递归树不含 README 预告的 problems/ 与 bug_injection/，releases 为空。这只描述所读官方端点，不推断其他分发渠道不存在；没有导入或执行其框架。

NeuralOS canonical 页面与后续读取失败，首次 [PDF 镜像](https://arxiv.cnoctave.top/pdf/2612.11933) 返回题名、作者、版本及前部。没有声称读完全部证明或取得官方实现。

## Hepta 的下一步：本任务推论

固定 H48 的 Q56 编辑只回答一条读出轴的问题。表示修改、读出修改和联合修改应分别消融；表示层的信息缺失不能由 head 约束求解成功自动排除。

新策略分区推导把参数区间接到完整价值，可能找出充分内层遗漏的可行编辑，也可能排除整个固定轴。内层为空不等于不可修复，外层非空不等于共同策略可行。精确方法需要计入宿主整数运算、输入绑定与验证成本。

单次失败恢复与撤回历史中间编辑需要不同协议。后者应记录每次请求读到的参数、证据、准入条件和前缀状态；写入位置互不重叠也不足以保证后继结果可复用。

训练与直接编辑对照应固定初始 checkpoint、可见数据、表示、参数范围、选择集和停止规则，分别记录 Agent 推理、候选验证、前向、价值分析和梯度成本。已有 R1、e6、Adam 实测全部保留，构造预算不同，尚不能宣布公平总成本优势。
