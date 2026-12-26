# 实际 validation 的 1,024 例原生执行复核

冻结 [887c7e8139cacac1f154e58485311b3a47608164](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/887c7e8139cacac1f154e58485311b3a47608164/experiments/multimodal_output_portfolio/hepta_all_boundary_control_20261225/native_validation_replay_v1) 后，首次完整矩阵通过：两个实际 240-step joint checkpoint、原 256 行 validation、sampled 与 greedy，共 1,024 个原生调用及 1,024 个独立 NumPy lazy 调用。没有训练、重选模式、调用完整 digits loader 或读取 confirmation 数组。

## 补上的覆盖

原 72 例资格中的两个 trained actor 在四个合成输入上都立即 Emit。本次使用全部原 validation 行，实际覆盖了 learned actor 的深层执行；没有挑出深层样本再删掉其余样本。旧输出、新原生输出、新 NumPy 输出的下列计数完全一致：

| 面板 | depth 0 | depth 1 | depth 2 | mean work |
|---|---:|---:|---:|---:|
| cold sampled | 222 | 4 | 30 | 8.25 |
| cold greedy | 226 | 1 | 29 | 7.91796875 |
| warm sampled | 251 | 5 | 0 | 4.33203125 |
| warm greedy | 256 | 0 | 0 | 4 |

59 条 depth-2 路径实际均为 BB。depth-1 的实际 A / B 路径分别为 cold sampled 的 1 / 3、cold greedy 的 0 / 1、warm sampled 的 2 / 3。warm greedy 仍全部立即 Emit。不能把这个固定矩阵写成所有 learned 路径或所有输入的覆盖；旧静态路线资格与本次实际 actor 资格分别保留。

总计 128 次 refinement，即 2,048 个实际 QVI tick-example；1,152 次 controller；每例一次初态和一次最终配对 head，共各 1,024 次。抽象费用总计 6,272，每例严格为 `4+17×depth`，最大 38。depth-2 强制 Emit 的第三次 controller 仍实际执行并收费。

## 数值与实际产物

初态、每个已访问 controller 前状态及终态的完整 400 个存储坐标全部比较，同时核对 encoder、readout、head、token law、图像、actor 输入/logits/概率、event 和质量守恒。累计比较 1,580,928 个标量项；这包含重复状态、历史对照和归一校验，并不是独立自由度的数量。

最大绝对差为 `1.1546319456101628e-14`，最大缩放差为 `6.439293542825908e-15`，使用原冻结的 `1e-10` 容限。route、depth、token、64 个 uint8、全部整数费用和调用计数精确相等；保存了 1,024 个由原生 uint8 实际编码并解码核对的 PNG。全部结果还与旧实际 validation 输出一致。

1,575 个实际 token / sampled-controller CDF 诊断中，最大 CDF 差为 `2.3869795029440866e-15`，最小原 uniform 到参考 CDF 边界的距离为 `0.0003219531565914098`；全部距离大于对应误差。greedy 已访问非强制节点的最小 top-two logit margin 为 `0.33368467388396417`。这些是原随机数上的观测，不能推广为所有 CDF 临界值的逐位等价。

该已资格二进制不导出每个内部 tick 的完整状态，因此本次状态核对范围是初态、访问的决策节点和终态。研究权限仍为 `deny_all`；没有生产 dispatch 或 MP1 权限变化。

## 原件恢复与执行成本

首次 prepare 后本地执行环境重连丢失临时文件。原生任务的输入包和原件已保留在远端，源已发布于 Git；恢复时复制原输入 ZIP，按原 SHA 精确恢复参考 NPZ、PNG provenance 及 prepare 记录。只重复工程上的原 PNG 解码和文件验证，未重复 native 调用或任何训练。原四段 checkpoint ZIP 只核外层身份并提取 manifest / summary / checkpoint，不解压其内嵌完整 digits 数据。

原生使用同一 `223bba3e…` 二进制，未重编译、未重跑原 350 个单测。实际 runner wall 为 5.649381 秒，native 子进程 CPU 合计 1.933826 秒。NumPy 比较核心为 6.812331 秒，外层命令为 8.065014 秒。这包含不同的启动、写文件、PNG 和检查开销，不作为公平硬件加速比。

## 保存与限制

小结果见 [SUMMARY.json](results/validation1024_v1/SUMMARY.json) 和 [ARCHIVE_IDENTITY.json](results/validation1024_v1/ARCHIVE_IDENTITY.json)。完整包 `native_validation_replay_comparison_originals_20261225.zip` 为 15,643,480 字节，SHA256 `ffedb739e1282fb6bbdd3c695e2667fe0d78e530cea4a37e1fdc7e9160a2b9ba`；含 5,727 个 payload 加一个 manifest，全部逐项校验。实际 Library locator 单独保存在 [LIBRARY_LOCATOR.json](results/validation1024_v1/LIBRARY_LOCATOR.json)，大原件未推入 Git。

该结果关闭的是指定真实 validation 矩阵的原生/NumPy执行一致性缺口。它不增加独立 holdout 证据、不证明动态策略胜过静态策略、不证明自然四模态语义质量，也不证明整个多模态 NDU 问题的全局最优。此前的训练和选择结果，包括负结果，均未更改。
