# 直接写入的三档运动读出 · 实测与否定对照

[方案、写入程序和三份权重](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/476e0a4c37a0dc8486dfdf1f9d634e49ffa70f52/tools/hcsn/causal_motion_20261229) 先于新方法对图像数据的推断封存。每档 96 条解析等式，分别增加 32,800、65,568、81,952 个 FP32 读出标量。只用符号脉冲写入，不使用视频样本拟合，主干与七个头全部保持原摘要。三个档位均为条件运动输出，保留最后一帧和外部块匹配编码器。此处测试 4 帧输入对随后 4 帧的预测，不能替代完整状态瓶颈、帧间反馈生成或通用视频理解的资格。

**三档都通过功能检验，均未通过逐片段有效性与主干优势。** 每档主实验和末步重置共 1,088 个正负事件通路步，合计 199,426,048 对原生 HIA 状态逐对核对，读出为 CPU FP32。运行两次报告逐字节一致，复跑不增加样本量。测试窗口 34 个，来自两段各 24 帧的连续拍摄，同片段窗口互有重叠。

| 方法 | 测试集 RGB MSE |
|---|---:|
| 重复上一帧 | 0.003147469 |
| 训练目标分步均值 | 0.044886986 |
| 最后一对运动 | 0.003162066 |
| 三对运动的逐元素中位数 | 0.003222517 |
| 显式加权公式 | **0.003005024** |
| 0.1B 实际双路 | 0.003006189 |
| 0.5B 实际双路 | 0.003006138 |
| 1B 实际双路 | 0.003005575 |

0.1B 相对持久性的总体 MSE 降低约 4.49%，四个 horizon 的合并 MSE 都下降。拆开看，camel 两者为同一个 0.002735796，goat 从 0.003559141 降到 0.003276582。没有在两个片段上同时严格改善。验证组 boat 同样持平，hockey 从 0.000591886 上升到 0.000630781。给定三对运动后直接加权的算法更便宜，测试总体误差比三档都低。没有依据选择更大主干或把外部编码器的效果归给权重规模。

0.1B 测试组的最大绝对像素变化量，重置 0.28257，置换 0.29830，归零 0.39990。归零后逐值等于持久性。不同输入能改变结果，与有用且稳定的跨片段改进是两项独立检查。每档全分组的 MAE、分步误差、PSNR、帧差、峰值差和逐片段值在 RESULTS.json。相同数据已用于上游其他研究，公开计分属于旧面板上的新假设检验。未在此次实验中重跑上游训练。

## 复验

使用 Linux、Python 3.12、NumPy 2.3.5、原生 HIA 编译器及相邻两份研究目录。先校验结果及独立封存的读出。VIDEO_SOURCE 指向主线 a8119162 的 research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction 目录，RGB_SUBSET 是上游有权限使用的指定归档，SHA256 必须与计划相同。参见上游 [署名及研究使用范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction/ATTRIBUTION.md)。代码核对上游三件源文件及归档身份，不下载、输出或重新发布图像。

```bash
sha256sum -c SHA256SUMS
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$PWD/../../.."
python3 -B flow.py
python3 -B evaluate.py "$VIDEO_SOURCE" "$RGB_SUBSET"
```

数值路径受 BLAS 和 CPU 调度影响，本次只断言固定 CPU 环境复验一致。若无同一子集，仍可复核文件清单并执行 flow.py 中的方向、边界、静态与解码检查，但不能据此声称已重复实际视频实验。
