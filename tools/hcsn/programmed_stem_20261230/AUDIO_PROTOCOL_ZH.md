# 说话人隔离的数字语音读出

## 固定范围

使用 [Free Spoken Digit Dataset](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1)，FSDD 贡献者，许可 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。逐录音核对 hepta-private-ci 提交 cd79f5edd17f6e50c24c00702c6d1b12644d28ad 的 research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction/FSDD_RECORDING_PINS.json。清单 SHA-256 为 37d95fa941611bea4c083304397551154c9323d16608c335cf23487bd17fbd8d。

沿用原说话人隔离，另设均衡子集。每人每个数字的 50 个文件按 UTF-8 字符串 `hepta-fsdd-subset-v1:2961:{speaker}:{filename}` 的 SHA-256 升序取前两条。george、jackson、lucas、nicolas 共 80 条拟合，theo 20 条验证，yweweler 20 条最终评估。读取过拟合和验证集的文件名、原始音频与掩码长度，制定此协议时尚未计算分类得分或读取最后一人的波形。该划分与仓库旧研究可能重叠。原始音频与剪辑不随代码分发，派生音频须保留原署名和相同方式共享条款。

## 固定处理与权重

- 单声道 PCM16，8 kHz，除以 32768，最多 4,096 个有效样点。只对有效前缀分帧。去直流并预加重 0.97，窗长 200，步长 80，Hann 窗，256 点 FFT。手写 24 个 60–3950 Hz 的 Mel 三角带。按原始帧能量较最大值不低于 −32 dB 选首尾，向两侧各扩一帧。每条录音等时分为 8 个事件，每事件平均对数滤波能量的 1–15 阶 DCT 和 1 个相对对数能量，缩放后截至 [−1,1]。
- 主要臂 full 使用共享 stem.recurrent，单步 dt=2，8×16 驱动，保留 boundary、ready、θ 共 384 项。五个相同数据与原型编辑对照固定为 reset（逐帧重置）、mean（先对时间求均值并重复 8 次，完全消除事件顺序和帧间变化）、raw（直接驱动）、no_theta（只保留前两状态）和 attention（仓库实验的单个固定权重注意力块）。另测 full 的输入事件逆序，使用相同已冻结读出。它检验顺序敏感性。
- 读出是明确的监督编辑。每个特征用 80 条拟合记录的均值和标准差作尺度校正，逐行 L2 归一，每个数字的 8 条表征求平均再单位化，直接写为输出行。未用 GPU、反向传播或验证集选参。读取与调用耗费实际 CPU。主臂另用 HIA 高位与宿主低位 Q48 执行 θ，双精度是正式计分。
- 主指标为十分类正确数，分数相等取最小类号。另报每类正确数、相对不同对照的独有正确数与错误数、HIA 与双精度最大绝对 logit 偏差和决策一致数。所有臂在同一说话人上比较，随机等概率期望 2/20。单个未见说话人的 20 条语音无法识别跨说话人群体优势。只把严格多于每个对照的正确数称为本面板的优势。失败保留，不按验证结果改变主臂。此实验只评价孤立数字分类。

## 复现

在同目录使用 `python audio_cell.py prepare ROOT PINS OUT fit`。ROOT 指固定版本 recordings 目录，PINS 指上述 JSON，OUT 是空输出目录。把末参数改为 validation 或 test 可重建相应分片。随后依次调用 `python audio_cell.py freeze OUT`、`python audio_cell.py validation OUT` 和 `python audio_cell.py test OUT`。发布目录中已有的权重与收据不会被重写，重建时将代码、协议、共享层与 HIA 引用置于新工作副本。加载已编辑参数仅需 `from audio_cell import logits`，调用 `logits(x, lengths)`。输入采用上述尺度，x 为 N×4096 浮点，lengths 为每行有效样点整型数。输出 N×10 余弦分数，没有经过概率校准。
