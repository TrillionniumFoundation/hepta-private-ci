第 36 轮用 480 位和 544 位区间证书验证了：从同一标准复位可以到达两个不同的十二格状态，六项摘要在实数域严格相等。原始 FP64 候选的四项矩残差均严格非零，精确相等由闭盒内的唯一根保证。 [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0036/work/PROOF.zh.md)

第 29 轮见证在每拍误差允许 \(2\times10^{-7}\) 时，最早可在**第三拍**分开。但沿本轮冻结的 32 拍激励，新见证的壁差始终小于 \(6.618\times10^{-8}\)，且 32 个舍入码完全相同。两种读数协议下，这条激励的最坏单格恢复误差均超过 **\(1.58049\times10^{-4}\)**。独立 Taylor 回放通过，五份输出冷复跑逐字节一致。 [报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0036/work/REPORT.zh.md) · [复跑记录](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0036/work/REPLAY.json)

32 拍反例针对已冻结的激励。最高价值的未决问题是，能否找到另一条 32 拍激励，在整个有界可达集合上把最坏单格恢复误差压到 \(10^{-4}\) 以内。