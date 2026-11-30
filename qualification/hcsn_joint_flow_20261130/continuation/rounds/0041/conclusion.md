第 41 轮完成。证明了在固定同一群体状态和吸收壁时，重新分配报价敞口可以让尺度匹配的债损响应严格为零，同时最大化共壁看跌的漂移差。用 8 名历史留出受试者的公开惯性序列驱动模拟器，512 个快照的看跌漂移差均为正，中位数为 **0.00132442**。窗间置换保留了方向，却破坏了逐窗幅度。 [报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0041/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0041/work/PROOF.zh.md)

20 位小数量化下，**421/512** 个快照可排除零效应。每臂约一百万次独立模拟计数时，逐快照区间仍全部跨零。精确指数复刻和同步加性漂移都能重现响应，因此金融归因依赖独立校准和执行器隔离。独立输运核验了 13,824 个读数，五件输出经冷复跑逐字节一致。 [数值核验](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0041/work/VERIFIED.json) · [复跑脚本](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0041/work/replay.sh)

最高价值的下一问是，在独立测量串扰、保留真实相关噪声的装置上，能否以可行的读数预算，在全新任务中重现干预幅度。自然任务上的预测收益仍待检验。