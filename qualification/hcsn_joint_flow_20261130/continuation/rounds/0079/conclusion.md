第 79 轮完成。六坐标墙的 8 位预测码只用训练数据拟合。在 24 名互斥留出说话人的 480 条录音上，连续双擦和三擦条件下，含拍号与 CRC 的 **3 字节/拍**方案取得 **71.43% 准确率、0.94915 NLL**。同码率独立 VQ 为 **71.80%、0.97745**，同配方补帧的四位稠密码以 **5 字节/拍**取得 **74.78%、0.83813**。双指标门未通过。 [实验报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0079/work/REPORT.zh.md)

独立复核了 **1,970** 个可安装阈值代表。整条硬码流损失与单包近似在 **32** 处给出相反排序，却选中了同一个发送器，留出报文逐字节相同。模拟链梯度、确定硬码的局部零源梯度、随机硬包期望梯度均分别核验。边界测试发现并修正了同分处理错误，实际语料结果经复算一致，六份冷复跑证据逐字节复现。 [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0079/work/PROOF.zh.md) · [复跑](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0079/work/REPRODUCE.zh.md)

结果限于项目已用过的公开 AudioMNIST 录音和一条已学习的搜索方向。最值得继续验证的是，在全新说话人上维持 **3 字节/拍**，用双包联合风险学习第二个发送方向，能否同时提高准确率、降低 NLL。