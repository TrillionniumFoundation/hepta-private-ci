第 46 轮完成。在 8 名留出受试者的 161 个真实手机—手表配对窗上，固定权重、前端和校温，只改变输运步长。外生不规则间隔给首达带来的额外收益为 **−0.00032 NLL**，受试者配对 95% 区间为 **[−0.00226, +0.00128]**，低于预设的 +0.01 收益门。原生间隔的估计为 **+0.00104 NLL**，区间跨零。原生 R@1 为首达 **21.62%**、Transformer **18.69%**、泄漏积分 **22.95%**，机会值为 **10.03%**。[中文报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0046/work/REPORT.zh.md)

证明并用有理数核验了一个新反例。两臂共享不应期规律，平稳占用、发放率和一阶时钟效应均匹配时，仅交换长短间隔的位置，就能反转累计放电的暂态效应。独立求解器复核了 240 组留出分数，空目录复跑逐字节重现了 49 份输出。[证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0046/work/PROOF.zh.md) · [复跑命令](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0046/work/REPRODUCE.zh.md)

本轮使用历史受试者的新试次和固定壁三态模型。下一步最值得检验的是，在有硬件同步的独立受试者队列上，预先让长间隔与驱动事件对齐或错开，看暂态方向能否复现，并转化为超过 **0.01 NLL** 的检索收益。