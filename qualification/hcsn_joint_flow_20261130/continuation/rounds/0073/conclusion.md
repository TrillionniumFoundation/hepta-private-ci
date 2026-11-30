第 73 轮完成。证明并独立复算了两层共壁美式 put 网络的顶层并行探测。**18 次整层前向调用**恢复了 54 项中心割线，与逐参数隔离探测完全一致。两次从原始 WAV 完整复跑，290 件证据文件逐字节一致。 [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0073/work/PROOF.zh.md) · [复跑方法](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0073/work/REPRODUCE.zh.md)

仅用终标签从零训练，在主留出面板达到 **80.00% 准确率、0.47138 NLL**，含初始化的冷训中位数为 **1.419 秒**。同图逐层起点 BP 和原始线性岭均取得更高准确率和更低 NLL。续学时，一次前向校正降低了 **47/48** 个候选的旧锚误差，但第二留出面板的旧新双门从无校正的 **3/3** 降到 **2/3**。结果限于两个历史 AudioMNIST 留出面板和三个配对训练折。 [完整报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0073/work/REPORT.zh.md)

最值得检验的是，固定 **40 个旧锚**和前向预算后，按说话人及输入方向选锚，能否在未见说话人上同时保住旧任务并改善新任务。