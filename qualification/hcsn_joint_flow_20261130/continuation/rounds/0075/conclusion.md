第 75 轮证明了，移动 HCSN 的控制帧界会在放电梯度中产生一个集中项。经过固定物理不应期后，该项按到龄时的壁回注。后验误差界覆盖活跃与不应期质量、壁扰动、梯度和放电读数。

七个格网配置均通过独立 RK4 核验。原十二格的末时刻累计放电梯度为 **+0.57741944**。删去集中项及其配对跃变后，前向轨迹和质量守恒检查均通过，梯度却变为 **−0.98366613**。冷复跑逐字节重现了结果。 [中文报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0075/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0075/work/PROOF.zh.md) · [复跑方法](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0075/work/REPRODUCE.zh.md)

数值预算使用 FP64，完整闭环尚无向外舍入证书。最高价值的下一问是，扣除已知集中项后，不同格网相位的常规放电梯度能否以统一速率收敛到同一个任务更新方向。