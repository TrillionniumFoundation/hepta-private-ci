# 第三轮 · 未读片段的固定子像素外推

这一步沿用 [前一轮实现](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d12111372542a8eaaf71f45892b315c74477fa47/tools/hcsn/causal_subpixel_20261229) 和 476e0a4c 的三份解析写入权重，不再修改任何空间、时间参数或模型。前两轮先后发现整数估计持平和子像素估计改善。第三轮在读取下列片段的 JPEG 或任何新成绩前，冻结本协议、获取程序和计分脚本。这里的未读只指本次模型研究流程不曾读过这些新片段的图像与成绩，不能保证外部预训练从未出现过这些公开画面。

## 来源和样本

采用 [DAVIS 2016](https://davischallenge.org/davis2016/code.html) 数据包官方 val.txt 的全部 20 个拍摄片段。按 [上游固定清单](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a8119162d689c9b5ee950ff85bad29226a501c78/research/ndu_portfolio_continuation_20261229/natural_inputs/video_source_inventory) 中的第三方来源例外排除 5 个，排除原试验使用的 camel、goat。余下全部 13 个，按名称排序，不按内容和效果抽选。每个取 00000 至 00023，合计 312 个 JPEG，对应 37,895,030 个压缩成员字节。仅检查过目录和旧样本清单。

blackswan、bmx-trees、car-roundabout、car-shadow、cows、dance-twirl、dog、horsejump-high、kite-surf、libby、paragliding-launch、scooter-black、soapbox。

这是研究用的运动预测实验，不是 DAVIS 官方分割榜成绩。来源与边界遵循上游 [ATTRIBUTION.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction/ATTRIBUTION.md)，按其中的 CC BY-NC 4.0 研究范围处理。只保存非公开的临时研究副本，公开内容限程序、来源校验摘要与聚合数值。不得将图像、视频、字幕、音频等放入提交。数据贡献引文为 F. Perazzi, J. Pont-Tuset, B. McWilliams, L. Van Gool, M. Gross, A. Sorkine-Hornung, “A Benchmark Dataset and Evaluation Methodology for Video Object Segmentation”, CVPR 2016。

## 实验与判定

固定 ETag、ZIP 对象大小、目录身份、局部头、长度、解压终点和 CRC，严格范围读取。不切换输入。缺一帧不计分，也不替换片段。Pillow 13.0.0 转 RGB 后双线性缩放到 32×32，不做其他增强。每段 17 个窗口，四帧预测四帧，一次处理全部 221 个窗。按片段排序、窗口起点升序。旧训练目标均值只作对照。沿用早已封存的投影、双路、全宽 HIA、后处理、各项对照和消融。置换在 221 个窗口中循环一次。每个窗口独立冷启动。无优化和梯度，原权重、计分器和计划的所有摘要都要通过。

- 主候选 0.1B 加一致性系数。另列 0.5B、1B，禁止替换主分析。按原有门槛报告函数有效性、每一片段和每一预测步严格优于持久性、各片段比全部对照和消融 MSE 至少降低 1% 三个条件。所有测试片段必须单独保留，不能用合并改善补救。
- 补充项目按片段等权，比较各个方法的平均 RGB MSE、逐片段胜平负、逐次删去一个片段后的改善范围和单侧精确符号检验。平局按双精度计算结果相等剔除。主候选对全部基础对照与非正常消融的检验合为一家，按 Holm 校正至 0.05。只作统计说明，不能借此更改上述门槛。窗口重叠不能当作独立重复，片段之间还可能有相关性。
- 只有在新的 13 段同时达到原有三个门槛才主张本实验存在主干特有的效果。即便成功也不能扩展为通用视频生成、跨模态理解或 RSI 证明。不得调整读出、空间估计、增益、动作或解码器后回填本次结果。
