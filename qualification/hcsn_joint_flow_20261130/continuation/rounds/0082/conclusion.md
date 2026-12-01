第 82 轮完成。推导了移动壁和固定物理不应期下，活跃与不应期质量、壁扰动、方向梯度及放电读数的后验误差界。证明了到龄与反馈采样重合时，两种事件次序的闭环雅可比之差至多为秩一。 [中文报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0082/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0082/work/PROOF.zh.md)

原十二格算例中，固定采用早采样分支的负对照给出累计放电导数 **+0.0008296923**，按实际事件次序计算为 **−0.0008185713**。两种实现均通过质量守恒检查，独立 RK4 扰动确认了反号。冷复跑逐字节复现四份输出。 [复跑说明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0082/work/REPRODUCE.zh.md)

同一末窗梯度在 24、48 格时随格点相位反号，96、192 格两相均为负。数值预算仍含未全程向外舍入的 FP64 运算。下一步最有价值的是建立跨相位的空间误差界，检验细格上的共同负号能否延伸到连续空间极限。