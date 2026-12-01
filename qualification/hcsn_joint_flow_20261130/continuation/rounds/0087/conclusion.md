第 87 轮完成。仅用终端标签从零训练了双层共壁美式看跌网络。在语音主留出上，无 BP 前向法达到 **82.92% 准确率、0.4131 NLL**，拟合中位耗时 **0.920 秒**。同图逐层起点 BP 达到 **85.83%、0.3464 NLL**，原始岭回归为 **85.00%、0.3475 NLL**。 [中文报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0087/work/REPORT.zh.md)

固定 40 个旧锚后，按实际旧 logit 响应选锚降低了六个训练折的最坏线性放大率，但三个留出面板的旧 logit 漂移均高于均衡随机锚。一个有限步反例中，锚内 RMS 为 **0.00150**，未选旧记录为 **0.06269**。独立输运核复算了 288 个提案，冷复跑逐字节复现 226 件证据。 [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0087/work/PROOF.zh.md) · [复跑命令](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0087/work/REPRODUCE.zh.md)

本轮复用了历史队列，惯性任务提供了跨任务检验。下一项最值得验证的是，在全新受试者上固定 40 锚及前向预算，让选锚和参数更新共用实际步长的有限响应方向，检验能否同时改善旧任务保留与新任务 NLL。