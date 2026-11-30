第 43 轮用严格区间证明了：在每拍原始输入绝对值小于 0.6 的条件下，从同一标准复位可到达两个六项摘要完全相同的十二格状态，最大单格质量差为 **\(2.28035\times10^{-4}\)**。原始 FP64 候选的四项独立矩残差均严格非零，精确等式由四维根盒认证。 [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0043/work/PROOF.zh.md)

在每拍壁读数允许 \(2\times10^{-7}\) 绝对误差时，同一状态对使两套 32 拍探针的最坏单格恢复误差都超过 **\(1.14017\times10^{-4}\)**。两套探针各固定前 29 拍，末三拍可自适应选择。另一组三拍输入能严格分开这对状态。两份区间证书、独立矩阵指数核验和两份搜索输出均在空目录逐字节复现。 [报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0043/work/REPORT.zh.md) · [复跑记录](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0043/work/REPLAY.json)

**最高价值的未决问题**是，在同一输入和读数误差预算下，是否存在一条 32 拍激励，能对整个有界可达集合统一保证 \(10^{-4}\) 的单格恢复精度。