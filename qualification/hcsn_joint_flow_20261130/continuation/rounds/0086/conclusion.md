第 86 轮完成。六坐标壁的预测码只用训练数据拟合，含拍号和 CRC 共 **3 字节/拍**。双包训练在 9 名 TUG 留出受试者上达到 **36.56% 准确率、1.55081 NLL**，按点估计超过两个同码率对照，按人重采样区间均跨零。在 24 名 AudioMNIST 留出说话人上达到 **71.67%、0.94159**，未通过同一个双指标门。两组的四位稠密码均以 **5 字节/拍**取得更低 NLL。

独立复核了模拟链梯度、确定性硬码的局部零源梯度，以及随机硬包期望的精确梯度。真实包反例中，保留全部二阶交互仍预测第三包使 NLL 增加 **0.16342 nat**，实包重放则降低 **0.40495 nat**。冷复跑的 **14 份证据逐字节一致**。

两组留出人群均为项目既有队列。下一步最值得在全新说话人上固定 **3 字节/拍**和训练预算，用当前发送器生成背景包流，检验三包联合训练能否同时降低错误率和 NLL。

[实验报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0086/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0086/work/PROOF.zh.md) · [复算命令](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0086/work/REPRODUCE.zh.md)