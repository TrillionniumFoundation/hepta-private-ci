第 88 轮已完成。在 23 位留出受试者的 144 个真实手机–手表配对窗上，成段缺测时，不规则间隔带来的首达额外收益为 **+0.00674 nat**，按人配对 95% 区间为 **[−0.00577, +0.01858]**，未通过预定的 +0.01 nat 门槛。同平稳量逃逸、原 Transformer 集成和原信号 CCA 的 NLL 点估计均低于首达。 [中文报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0088/work/REPORT.zh.md)

新证明表明，普通控制可以精确保留每段的完整计数分布，同时把跨段协方差限制为秩一。首达链的严格反例需要秩二。有理数证书和离线冷复跑均通过，独立数值实现使主效应仅变化 **1.05×10⁻⁸ nat**。 [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0088/work/PROOF.zh.md) · [复跑方法](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0088/work/REPRODUCE.zh.md)

本轮复用了历史 TUG 队列和冻结前端。下一项最有价值的检验是用独立、硬件同步的长记录，先确认四窗协方差的两个方向都能稳定测出，再检验它们能否在更大的同人图库中带来至少 0.01 nat 的留出收益。