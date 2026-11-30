第 39 轮完成。在公开 TUG 数据的 8 位留出受试者、128 个真实手机—手表配对窗上，原生不规则时钟给首达模型带来的额外收益为 **−0.04964 NLL**，受试者配对 95% 区间为 **[−0.07569, −0.01645]**。固定权重、只改变输运步长时，估计为 **+0.00187**，区间跨零。Transformer 的双向 R@1 最高，为 **31.51%**，机会值为 25%。[实验报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0039/work/REPORT.zh.md)

新证明给出了多窗首达与端点事件首次分歧的精确概率，并构造了同总时长的反例：增大间隔方差可以缩小两者的事件差。独立数值核验通过，冷复跑的 **42 件封存文件逐字节一致**。[证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0039/work/PROOF.zh.md) · [复跑说明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0039/work/REPRODUCE.zh.md)

结果限于单站点短窗、固定吸收壁和窗末回注，效应量对选型与校准敏感。最值得继续验证的是，在有独立硬件同步参考的新队列上分离观测与回注时钟，冻结前端及校准后，单独更换首达输运核能否带来超过 **0.01 NLL** 的收益。