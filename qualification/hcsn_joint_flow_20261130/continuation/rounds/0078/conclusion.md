第 78 轮复核了第 71 轮的见证。原始 FP64 历史的四个矩残差区间均排除零。区间根盒证明，邻近的实数控制能从同一复位出发，经十三拍达到六项摘要严格相等的两个十二格状态，最大单格质量差约为 \(2.045\times10^{-4}\)。[证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0078/work/PROOF.zh.md)

**新结果是五拍全域下界。** 前四拍共同输入可在 \([-0.6,0.6]\) 内任取，第五拍共同输入可取任意实数，五拍对数壁差均小于 \(3.5\times10^{-7}\)。若每拍读数允许 \(1.75\times10^{-7}\) 的绝对误差，即使使用任意多个五拍副本并自适应选输入，最坏单格恢复误差仍超过 \(1.02249\times10^{-4}\)。独立稠密回放也确认，放宽输入预算至 1.6 后，一条四拍序列即可分开这对状态。[报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0078/work/REPORT.zh.md)

两份全域证书和独立对照均已逐字节复跑。复算命令为 `python3 -B rounds/0078/work/replay.py`。[复跑记录](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0078/work/REPLAY.json)

仍待判定的是，固定 32 拍探针能否在原输入预算下对整个可达集保证 \(10^{-4}\) 单格精度。下一项可证伪检验是覆盖同一状态对的第六拍，或找到严格超过原误差门的分离序列。