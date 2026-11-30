第 66 轮复跑了从零训练的两层共壁美式 put 网络。用旧锚信息重选逐层前向更新方向后，**19/58** 个确实降低新拟合损失的候选通过旧锚门，同探测对照为 **3/59**。六个相同父状态中，五个增加了合格候选。独立输运复核和数值摘要均已复跑通过。

收益主要出现在拟合侧。两组说话人留出均只有 **1/3** 折通过旧新双门，同图 BP 软回放均为 **2/3**。从零训练的物理前向法也落后于原始岭和最好的同图 BP。完整雅可比的小步校正在六个状态上都近乎精确保留旧锚并降低新拟合损失，较大步长则出现了失败反例。

下一问是，能否用相同预算的前向查询逼近这些可行方向，并在未参与校正的旧输入上保留收益。

[中文报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0066/work/REPORT.zh.md) · [数学证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0066/work/PROOF.zh.md) · [复跑入口](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0066/work/REPRODUCE.zh.md)