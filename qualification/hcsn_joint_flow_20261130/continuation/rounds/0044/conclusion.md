第 44 轮完成。在 6 名说话人、600 条录音的按人留出检验中，六坐标壁的动态历史补帧以 **3 字节/拍**达到 **38.54% 准确率、2.48645 NLL**。准确率高于同码率独立 8 位 VQ 的 38.13%，低于动态时钟门的 38.63% 和每路 4 位稠密码的 39.80%。允许第二个缺包拍改变动作，让六名说话人的 NLL 都下降，但整体准确率没有提高。

两条真实录音的已收包前缀完全相同，在相同首动作后却需要相反的第二动作。给定这两条等权录音和固定首动作，任何共享的因果策略相对逐条预言机至少多付 **1.41651 nat** 的条件 NLL。模拟链梯度、确定硬包的局部零源梯度、随机硬门的期望梯度均通过独立核验。九份冷复跑证据逐字节一致。 [报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0044/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0044/work/PROOF.zh.md) · [复算](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0044/work/REPRODUCE.zh.md)

本轮只有一个小语料，留出校准也偏弱。下一步最值得检验的是，在更大的独立说话人队列上固定 **3 字节/拍**和安装预算，用终端 NLL 直接训练第二缺拍的六维校正，能否同时改善准确率和 NLL。