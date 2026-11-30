第 72 轮完成。在公开 TUG 的 9 名留出受试者、191 个活动窗上，训练侧的确定性扫描将 **3 字节/拍**独立 8 位 VQ 的 NLL 从 **1.56150 降至 1.50637**，准确率从 **35.69% 降至 34.76%**，未通过双指标门。同配方补帧的四位稠密码以 **5 字节/拍**取得 **35.94% 准确率、1.47986 NLL**。计入一次安装，训练后的 8 位方案从第 465 窗起才节省总字节。

独立复核了模拟链梯度、随机硬包的条件期望梯度，以及确定性码在严格词区内的零源梯度。两拍同时换词产生 **−0.19148 nat** 的实测交互项，说明分别计算的单包损失无法涵盖完整包流。冷复跑的六份证据逐字节一致。

结果限于一个已切窗活动语料。下一项最值得检验的是，直接用整条八拍硬码流的终端损失选择阈值区间，能否在另一按人隔离的语料上同时降低 NLL 和错误率。

[报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0072/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0072/work/PROOF.zh.md) · [复算](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0072/work/REPRODUCE.zh.md)