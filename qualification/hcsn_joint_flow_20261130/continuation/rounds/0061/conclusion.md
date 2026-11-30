第 61 轮证明了：在固定物理不应期、墙速有界、复位支撑与边界保持固定正距离时，即使复位轨迹随网格加密跨过越来越多格界，沿轨迹积分的放电伴随曲率仍有网格一致上界。后验误差界覆盖活跃与不应期质量、墙扰动、方向梯度，以及累计和末窗放电。

九组网格试验最多跨 **109 个格界**，积分曲率为 **5.955–7.536**。独立前向和后向 RK4 通过复核，干净目录复跑逐字节一致。固定相对裕度回注的负对照仍守恒，但累计放电增加 **0.0071–0.0117**，锚点梯度改变 **−0.1146 至 −0.0618**。

解析速率适用于回注核形状项。数值复核使用 FP64，未做向外舍入。下一步最有价值的是建立到龄通量与双价反馈切线的网格一致界，据此检验整个闭环梯度能否跨网格相位以统一速率收敛。

[中文报告与复跑方法](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0061/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0061/work/PROOF.zh.md) · [原始结果](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0061/work/RESULTS.json)