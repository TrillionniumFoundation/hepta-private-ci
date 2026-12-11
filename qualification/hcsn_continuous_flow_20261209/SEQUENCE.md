# Hepta 连续脉冲网络的时序、编辑与原生验证

本页接续 2026 年 12 月 9 日的仓库扫描和早期标签解研究。主线扫描覆盖 11,653 个文件对象，SHA 固定为 7b19b2269f57776d464d0f5364dd601a2765ba2b。具体模型、训练和控制问题在下列来源逐一固定。历史审计的 18 项状态需按本页的技术范围更新。

## 定理、反例与程序

|要核查的命题|结果与来源|
|---|---|
|原金融模型有两个满足同一平滑粘贴条件的期权|原论文股权与吸收债务有不同条件。独立构造[风险干预价值](math/dual_contact/README.zh-CN.md)，并[核对最优性](math/dual_review/README.zh-CN.md)。|
|双通道能否固定外生流和事件费|[同一最优复位墙](math/clocked_control/README.md)含全解析构造、JVP/VJP、异质贴现和只调等待的反例。|
|用任意逐时改变的复位点仍能逐时套用平稳解|[切换计划](math/clocked_schedule/)中有静态墙相同而最优时序策略分裂的反例。运动墙通道的[逆向设计](math/clocked_risk/README.zh-CN.md)有独立的等待与速度假设。|
|只传墙就足以精确描述未来|[稀疏变量](math/scan_review/THEORY.zh-CN.md)可有条件地可辨识。[时钟退化](math/reset_channel/README.zh-CN.md)表明仅改变观测条件即可完全丢掉信息。完整群体仍需[密度、年龄与历史](math/temporal_flow/README.zh-CN.md)。|
|滑过阈值是否保留有用梯度|[高阶接触](math/dual_contact/HIGHER_CONTACT.zh-CN.md)、[穿越](math/dual_review/crossing/)和[深停止尾区](math/dual_review/tails/)分别考察形状、群体和下溢。数值可估计性与训练梯度的大小应分别评估。|
|直接编辑能否精确再现重拟合|[隐藏层谱方向](math/hidden_solve/README.zh-CN.md)、[低秩修订](math/dual_review/schur/README.zh-CN.md)和[变化的基函数](math/optical_review/edit/REVIEW.zh-CN.md)给出不同条件。|
|锚点不变是否保证全体旧能力|[锚点反例](math/optical_review/guard/REVIEW.zh-CN.md)之后以[连续支持门](math/optical_review/support/REVIEW.zh-CN.md)和[概率质量守恒](math/optical_review/mass/REVIEW.zh-CN.md)给出逐样本、逐步骤保证。|
|何时可免反向传播|[计数反演和响应拟合](math/reset_channel/README.zh-CN.md)能分开直接学习响应和读出。[联合训练](math/optical_study/JOINT_PROTOCOL.md)固定同一经验目标，区分读出优化与中心位置优化。|
|能否用现有 Rust 模型做直接编辑|[原生组合程序](math/native_contact/README.zh-CN.md)使用真实冻结推理。另有[独立对照与不变集](math/native_review/REVIEW.zh-CN.md)。尚未接到线上调度。|

## 使用哪些实验判断收益

- [PenDigits 连续递推器](math/hx_sequence/README.zh-CN.md)与[同规模基线](math/matched_baselines/FINDINGS.zh-CN.md)在固定 1,504 次 Adam 更新下比较。Flow 95.693%，双接触精确矩 96.045%，LIF 95.312%，Transformer 96.369%，GRU 97.475%。同核交织的单秒对照需要另读 [重放结果](math/matched_baselines/recovered/README.zh-CN.md)。
- [直接构造的有序原型](math/pulse_scan/COMPACT_PROTOCOL.md)、[固定最优墙的响应读出](math/reset_channel/README.zh-CN.md)、[反演与量化独立检验](math/reset_review/README.zh-CN.md)共享输入。带宽 4 的整轨迹模型达到 97.303%，与同一距离核逐行同判。模型预算须计入物理常量、原型及任何支持索引。
- [音频读出](math/dual_review/relay/README.zh-CN.md)和[有限比特传输](math/dual_review/channel/README.zh-CN.md)使用重复说话人组合。发送端只传每单元的边界。区间解码需接收端预置分类器。[视听研究](math/av_review/REVIEW.zh-CN.md)另有[同台词、绝对时间和演员负控](math/av_review/DONOR_RESULTS.zh-CN.md)。
- [文本模型](math/language_flow/README.zh-CN.md)比较了隐状态重抽和分阶回退。四阶平滑有用，等待的独立贡献不稳定。[独立验证](math/language_review/README.zh-CN.md)包括全部词典重新计数及参数等价性。
- [T4 图像对照](math/optical_study/CLOCK_SUMMARY.json)覆盖 1,797 张独立图像。固定带宽 4 的物理版和直接版均为 5,110/5,391。物理版用时较长。时间只适用于这些实现及各自回执的设备。Kaggle R12 为 CPU，另在 Colab T4 复跑。原始[运行记录](math/hx_sequence/cloud/receipts.json)保留失败和终止状态。
- [多步标记期望](math/scan_review/THEORY.zh-CN.md)需要区分确定性门和真实 Bernoulli 过程。R7 在 Tesla T4 上，1024 帧与 256 通道的时间串行、通道并行的融合内核耗时 1574.64 微秒，通道内并行扫描耗时 72.52 微秒，计入八次布局转换后为 298.40 微秒。在 256 帧和 16,384 通道时三者依次为 994.59、611.94、2985.04 微秒，布局转换会逆转排序。逐通道独立时预先算好全部条件风险才能直接扫描。完整密度模型与这个内核的训练复杂度不同。

以上任务均为历史公开回归、小规模真实任务或明确标注的合成检验。该分支不含全模态预训练权重、生产接管、硬件能耗比较或新盲测结论。复现细节见 [REPRODUCE.md](REPRODUCE.md)。

