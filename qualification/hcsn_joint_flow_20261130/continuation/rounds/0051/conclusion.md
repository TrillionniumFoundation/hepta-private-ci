第 51 轮完成。在 AudioMNIST 的 **12 名留出说话人、240 条录音**上，六坐标历史补偿以 **3 字节/拍**达到 **83.00% 准确率、0.61237 NLL**。同开销时钟补偿为 **82.83%、0.60719**，历史补偿未通过双指标优势门。混合通道中，历史补偿优于独立 8 位 VQ 保持，每路 4 位的稠密码仍取得更高准确率和更低 NLL。计入一次安装，本方案从第 **462** 条八拍录音起才比稠密码节省总字节。 [实验报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0051/work/REPORT.zh.md)

证明并复算了一个实际反例：在同一因果补偿器中，墙重建误差可以下降，任务 NLL 同时上升。独立检查区分了连续模拟梯度、确定硬码在码区内的零源梯度、固定硬包后的接收梯度，以及随机硬包期望的梯度。冷复跑逐字节复现了五份证据。 [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0051/work/PROOF.zh.md) · [复跑入口](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0051/work/replay51.py)

结果限于一个语料、一套词表和指定的短擦除分布。下一问是在相同字节和参数预算下，去除历史差中可由当前码和时钟解释的成分后，剩余历史信息能否在全新说话人上同时改善准确率和 NLL。