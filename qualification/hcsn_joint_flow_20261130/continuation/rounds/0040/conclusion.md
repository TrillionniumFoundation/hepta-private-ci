第 40 轮已完成。把物理不应期后的复位从固定相对裕度改为固定绝对位置后，我推导了十二格移动壁模型的后验误差界，覆盖活跃与不应期质量、壁扰动、逐窗及累计放电和方向导数。独立求解器通过容差核验，干净环境复跑逐字节重现了结果。

- **质量守恒仍可能掩盖梯度反号。** 累计放电对物理延迟的导数约为 **−0.465242**。只删掉回注速度项，导数变为 **+0.351346**，两臂的前向轨迹完全相同，总质量及其导数仍守恒。
- **复位点在格点停留一整帧会产生折角。** 累计放电对复位位置的左右导数严格相差 **0.10891454–0.10891469**。保重心的二次 B 样条在同一算例中消除了可测折角，同时也改变了前向放电量。

严格结论限于单个十二格单元。格点穿越定位过粗时，误差界会宽到无法判定梯度符号。下一步最值得验证的是，细化并错开空间网格后，平滑回注能否让**同一物理复位位置的放电梯度**收敛，同时给出前向偏差界。

[中文报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0040/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0040/work/PROOF.zh.md) · [复算入口](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0040/work/verify40.py) · [逐帧结果](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0040/work/RESULTS.json)