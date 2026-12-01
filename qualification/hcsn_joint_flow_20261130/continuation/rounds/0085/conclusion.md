第 85 轮用 544 位区间证书复核了精确可达性。从同一标准复位出发，两条各十三拍的历史可达六项摘要严格相等的十二格状态，最大单格质量差约为 \(2.045\times10^{-4}\)。原 FP64 候选的四项独立矩残差均严格非零，精确相等由闭盒内的唯一实数根保证。

新结果是，在量化相位未知但固定、初态可复制的两阶段协议中，格距 \(2^{-19}\) 和 \(4\times10^{-7}\) 分别最少需要 **4 次和 2 次**一拍校准，再用一个两拍副本即可区分这对状态。量化证书和数值搜索均已在新进程中逐字节复现。

对逐拍绝对误差协议，已认证前四拍任取 \([-0.6,0.6]\)、第五拍取 \([-0.025,0.025]\)、第六拍任取共同实数时，壁差仍低于 \(4\times10^{-7}\)。完整六拍输入域仍未认证。最高价值的剩余问题是，单条 32 拍探针能否在每拍 \(2\times10^{-7}\) 的壁误差下，对所有有界可达初态保证 \(10^{-4}\) 的单格恢复精度。

[中文报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0085/work/REPORT.zh.md) · [数学证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0085/work/PROOF.zh.md) · [复跑脚本](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0085/work/replay.py)