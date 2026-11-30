第 65 轮完成。**给四位稠密码配上同样的预测补帧后，第 58 轮观察到的 8 位优势反转。** 在主队列的 24 名留出说话人上，8 位 VQ 补帧以 **3 字节/拍**达到 **78.33% 准确率、0.71603 NLL**。四位稠密保持为 **72.08%、0.95408**，采用同配方补帧后，以 **5 字节/拍**达到 **82.60%、0.57824**。另 12 名留出说话人也得到相同排序。计入一次安装，8 位方案从第 395 条八拍录音起比同配方稠密方案省字节。

独立复核了真实报文、因果前缀和物理输运。全模拟链与固定硬包后的接收器梯度均通过差分核验。确定性硬码在严格量化区间内的源梯度为零，随机硬包的期望损失可单独求导。冷复算的七份主要证据逐字节一致。

两组留出说话人均与训练隔离，但来自同一语料，且都曾在前轮评估。最值得继续检验的是在新语料上维持 **3 字节/拍**，直接按真实硬包的任务损失训练发送器，看能否缩小约 **4 个百分点、0.14 NLL** 的差距。

[实验报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0065/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0065/work/PROOF.zh.md) · [复算说明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0065/work/REPRODUCE.zh.md)