第 50 轮严格证明：从同一标准复位出发，在每拍原始输入绝对值小于 0.6 的条件下，两个不同的十二格状态可以具有完全相同的六项摘要，并在同一条探针下产生 **17 个完全相同的实数壁值**。最大单格质量差约为 \(1.51835\times10^{-12}\)。第 17、18 拍都取零输入时，第 18 个壁值出现严格非零差。

直接代入 FP64 候选时，四矩和七拍放电的十一项残差均严格非零。精确等式由区间根盒和逐拍异号检验保证。1024 位秩证书进一步证明，固定起始摘要后，17 拍碰撞仍存在于一组探针的开邻域中。独立稠密回放复核了支架端点和第 18 拍的分离。

结论限于冻结的十二格模型。最高价值的未决问题是，能否找到一条固定的 32 拍探针，在每拍壁读数误差至多 \(2\times10^{-7}\) 时，对整个有界可达集合保证 \(10^{-4}\) 的单格恢复精度。

[研究报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0050/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0050/work/PROOF.zh.md) · [复算入口](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0050/work/replay.py)