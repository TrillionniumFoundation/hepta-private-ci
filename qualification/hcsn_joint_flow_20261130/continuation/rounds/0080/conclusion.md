第 80 轮完成。固定同一双层共壁 put 父网络、40 个锚和前向预算后，几何选锚在三个训练折都降低了最坏线性放大率。但与按说话人均衡的随机选锚相比，两个留出面板的旧 logit RMS 都上升，双门仍为 **1/3、3/3**。严格反例在同一物理图上保持锚分数完全相同，同时使漏掉的输入方向产生 **0.18184** 的 logit 变化。 [中文报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0080/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0080/work/PROOF.zh.md)

从零逐层无 BP 的冷拟合中位数为 **1.253 秒**。同图逐层起点 BP 用时 **2.295 秒**，在两个面板都取得更高准确率和更低 NLL。原始线性岭更快，分数也更好。独立输运复核了 **192 个**物理提案，从原始 WAV 冷复跑逐字节重现 **293 件**证据。 [复跑命令](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0080/work/REPRODUCE.zh.md)

本轮复用了 36 名历史留出说话人。最值得继续验证的是，在全新说话人上维持 40 锚及同等预算，按**实际旧 logit 响应方向**选锚，能否同时降低旧分数漂移并提高旧新双门通过率。