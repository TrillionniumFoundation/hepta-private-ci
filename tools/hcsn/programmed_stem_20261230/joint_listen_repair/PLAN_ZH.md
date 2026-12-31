# 处理 eight 与 six 的混淆　开发前登记

[上一轮](../joint_listen/README_ZH.md) 48 个 AudioMNIST 声源各十个数字的编号 17 已全部计分，主头强制有 22 条把 8 当成 6，实际错收其中 17 条。此处明确把这 480 条已见录音当作开发诊断，允许看结果、比较机制和选择候选。参数如从含标签材料计算，只能使用原 FSDD 拟合四组编号 5 至 49 的 1,800 条。不会把 AudioMNIST 录音行、身份或逐组标度直接写入分类权重。所有模型只收 8 kHz PCM，按单条独立复位。只用 CPU，不取外部转录、ASR 权重、麦克风或设备。

- 原料沿用 [FSDD 26eb9aa](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1) 和 [AudioMNIST 630d7da](https://github.com/soerenab/AudioMNIST/tree/630d7dab4c040882834de6fa21baf9a60372accd)。FSDD 来自 Zohar Jackson 及项目贡献者，适用 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。衍生系数沿用此许可。AudioMNIST 来自 S. Becker 等，[论文 DOI](https://doi.org/10.1016/j.jfranklin.2023.11.038)，[项目 MIT 许可](https://github.com/soerenab/AudioMNIST/blob/630d7dab4c040882834de6fa21baf9a60372accd/LICENSE)。只保存代码、聚合、共享参数和摘要。临时区不保留个人元数据或语音模板。
- 全部新测试仍用目录 01 至 60 中除以五余数不为一的 48 个目录。主窗每个数字编号 37 一条，共 480 条。附加窗只取 6、8 的编号 43 各一条，共 96 条。未见的是新发音，所有说话人均已见。不把附加窗并入主窗，也不把噪声重放当新样本。原料取不全列缺失，不补选。正式读头、消融与计分在第二次提交后才开始取新录音。先冻结预测摘要，再开计分。
- 出发点是 six 的元音前后有擦音，eight 的元音后有塞音。拟检查频谱形状、谐波、元音两端的噪声及持续时间。只在与 6 和 8 有关的候选上分流或拒答。原主头保留同输入对照。另测仅加拒答、打掉时间或频带信息、去掉上下文及微型头。优先给不超过 1,152 字节的独立微型包，说明宿主依赖和代价。
- 主指标是主窗十选一正确数及强制 8→6、6→8 的单独计数。分开报告拒答前后正确、错误和拒答数及两类重点错收。另列其他八类的代价、按说话人重抽的配对差、相同 15 dB 全段白噪声压力和附加窗的同类复验。若仅靠减少覆盖降低错收，不当作辨音提升。不给任何动作授权。
