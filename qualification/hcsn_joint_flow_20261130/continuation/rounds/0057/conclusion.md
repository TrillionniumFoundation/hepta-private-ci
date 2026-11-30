第 57 轮用严格区间算术复核了两个从同一标准复位出发的可达十二格状态。六项摘要在实数域完全相等，最大单格质量差约为 \(1.51835\times10^{-12}\)。原始 FP64 候选的残差严格非零，精确等式由区间根证书保证。

沿用第 50 轮的固定前缀，新的共同输入把精确壁碰撞从 **17 拍延长到 18 拍**。在 \(|u|\le0.6\) 下，任何共同续拍都无法让第 19 个壁继续相等，壁差严格大于 \(4.10\times10^{-23}\)。只将第 18 拍的预算放宽至 \(|u|<0.63\)，就能匹配第 19 个壁。两份数值证书均已独立复跑并逐字节复现。 [报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0057/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0057/work/PROOF.zh.md) · [复跑入口](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0057/work/replay.py)

十八拍上限只适用于这对状态和固定前缀。下一问是，在逐拍壁读数误差至多 \(2\times10^{-7}\) 时，是否存在一条固定 32 拍探针，对全部有界可达状态保证 \(10^{-4}\) 的单格恢复精度。