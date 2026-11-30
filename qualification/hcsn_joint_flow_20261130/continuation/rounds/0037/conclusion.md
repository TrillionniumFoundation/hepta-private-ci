第 37 轮完成。六坐标壁的预测补帧只用训练折拟合，含拍号和 CRC 为 **3 字节/拍**，每坐标 4 位的稠密码为 **5 字节/拍**。在 22 名留出说话人上，历史门控达到 **87.97% / 0.39865 NLL**，独立 8 位 VQ 为 **87.08% / 0.42789**，稠密码为 **88.39% / 0.39281**。在 4,000 名 Set B 留出患者上，历史门控降低了独立 VQ 的 NLL，但类均衡准确率下降。历史特征没有稳定胜过同预算的时钟对照。[报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0037/work/REPORT.zh.md)

证明并用真实包重放验证了一个因果限制：同一已收前缀下，缺一拍和缺两拍可能要求相反的首拍动作，即使允许第二拍重新选择。数值核验分别确认了模拟链梯度、确定性硬量化的局部零源梯度，以及随机硬动作期望损失的精确梯度。空目录重跑的 **21 份证据逐字节一致**。[证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0037/work/PROOF.zh.md) · [复跑记录](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0037/work/REPLAY.json)

语音复用了历史留出人群，患者留出来自同一数据源。最值得继续检验的是，在同等传输与安装预算下，利用第二拍已经观测到的缺包延续重新决策，能否在一批有逐条说话人标识的新录音上超过直接时钟补帧。