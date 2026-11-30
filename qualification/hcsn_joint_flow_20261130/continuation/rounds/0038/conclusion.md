第 38 轮完成。只用末端标签从零写入两层共壁 put 网络，留出准确率为 **63.59%**、NLL 为 **0.63427**，冷拟合中位数 **0.636 秒**。同图端到端 BP 达到 **81.57% / 0.42258**，用时 **11.810 秒**。原始线性岭和核岭均取得更高准确率。 [实验报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0038/work/REPORT.zh.md)

**新反例**经独立输运复算确认。两层可以在低秩终端切线中互相抵消，但切线预算为 **0.20** 时，有限更新的真实旧锚 logit RMS 达到 **0.206156**。计入谱尾后，三个续学端点均选回冻结父模型。完整冷复跑的 **390 个拟合数组和 135 个评分数组**逐位一致。 [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0038/work/PROOF.zh.md) · [复跑命令](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0038/work/REPRODUCE.zh.md)

本轮使用两个新二元任务，复用了历史 22 名说话人的官方留出。下一步最值得验证的是，能否在全新语料上从末端标签提取与任务残差相关的跨层更新方向，并在固定缓存预算内给出可核验的有限步保留界。