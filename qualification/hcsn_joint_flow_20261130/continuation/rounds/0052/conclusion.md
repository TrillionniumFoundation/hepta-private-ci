第 52 轮完成。仅用终端标签从零训练两层共壁 put 网络，逐记录独立扰动的留出 NLL 为 **0.7350**，同查询预算的共享方向为 **0.6905**，同图端到端 BP 为 **0.5702**。BP 在 5/6 个端点更早达到同一开发质量门。带保留约束的前向续学通过 **0/3** 折，BP 通过 **2/3** 折。 [实验报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0052/work/REPORT.zh.md)

证明并实测了一个反例：样本梯度相互抵消时，独立扰动反而增大方差。本轮 12 个子问题的极限方差为共享扰动的 **4.15–29.61 倍**。独立输运复算了 12,000 条物理分数，最大 logit 差为 \(2.67\times10^{-11}\)。全套冷复跑逐字节重现了 99 件 NPZ。 [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0052/work/PROOF.zh.md) · [复跑方法](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0052/work/REPRODUCE.zh.md)

本轮复用了六名说话人的 FSDD 存档。最高价值的下一问是，一次平衡分组能否跨更新复用，在独立说话人上抵消额外探测成本，并同时达到早停 BP 的新任务质量和旧任务保留门。