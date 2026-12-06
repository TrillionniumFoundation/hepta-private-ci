# 流式读出：唯一 development 运行的完整结果

144 个固定 T 读出候选中，140 个满足原先冻结的逐输出经验容差，4 个失败。全部 148 个原始 data 文件，包括 144 份逐输出 comparison 数组和全部原 timing arrays，均保留。

源固定于 01c1d4be55e28a650f022e1b23b4a0170e42ea6a；拟合结果固定于 b977d75a3483ea57641b266db36f11fc7eb02b5c。运行仅使用既有 development validation 数据；0 新 fit/SVD/network forward/fresh 访问/候选选择变更。

## 数值与成本边界

原 FP32 每坐标归一化保留；流式版本使用 FP64 累加，因此不承诺原 FP32 dense reduction 的 bitwise identity。四项失败保持原容差 1e-4+1e-5|dense|，没有提高阈值或替换 reference。

状态包含 query 未知时的两条分支：affine 每 episode 16 B numeric + 1 B query；affine+RFF64 为 1040 B numeric + 1 B query。这些仅为动态数值数组，不包括 model tables、Python/allocator 对象、incoming buffers、临时数组或网络 framing。完整 model-table 与算术计数逐行保留。

当前 Python 流式实现的 paired CPU 延迟高于 dense，因此不能称加速。下表 stream/dense 大于 1 表示更慢；每个 group 先取单个 seed 的原 5 对 batch median，再取 6 seeds 的 median。single 列采用每个 seed 原 8 个预选 episode 的 median，再取 6 seeds 的 median。它们是同机该实现的有限运行，不是 HIA、训练时间或端到端部署 benchmark。

| family | law | policy | basis | 容差通过/6 | batch stream/dense | single stream/dense | 最大绝对偏差 |
|---|---|---|---|---:|---:|---:|---:|
| frozen | late | dense | affine | 6/6 | 24.839 | 50.109 | 2.7179718e-05 |
| frozen | late | dense | affine_rff64 | 6/6 | 16.982 | 48.761 | 7.27176666e-06 |
| frozen | late | periodic8 | affine | 6/6 | 3.748 | 23.603 | 1.21593475e-05 |
| frozen | late | periodic8 | affine_rff64 | 6/6 | 3.579 | 20.741 | 3.75509262e-05 |
| frozen | late | rise1 | affine | 6/6 | 4.165 | 24.344 | 3.09348106e-05 |
| frozen | late | rise1 | affine_rff64 | 6/6 | 3.910 | 21.455 | 3.03387642e-05 |
| frozen | wide | dense | affine | 5/6 | 24.899 | 50.622 | 0.000142216682 |
| frozen | wide | dense | affine_rff64 | 5/6 | 17.124 | 48.723 | 0.000109218061 |
| frozen | wide | periodic8 | affine | 6/6 | 3.805 | 23.222 | 1.1920929e-07 |
| frozen | wide | periodic8 | affine_rff64 | 6/6 | 3.536 | 20.589 | 4.23192978e-06 |
| frozen | wide | rise1 | affine | 6/6 | 6.460 | 24.284 | 6.65187836e-05 |
| frozen | wide | rise1 | affine_rff64 | 6/6 | 5.957 | 21.518 | 7.9870224e-05 |
| program16_11 | late | dense | affine | 6/6 | 25.324 | 50.357 | 7.9870224e-06 |
| program16_11 | late | dense | affine_rff64 | 6/6 | 17.768 | 48.486 | 5.90085983e-06 |
| program16_11 | late | periodic8 | affine | 6/6 | 3.832 | 23.950 | 8.94069672e-06 |
| program16_11 | late | periodic8 | affine_rff64 | 6/6 | 3.567 | 20.674 | 1.94311142e-05 |
| program16_11 | late | rise1 | affine | 6/6 | 4.157 | 24.734 | 4.58955765e-06 |
| program16_11 | late | rise1 | affine_rff64 | 6/6 | 3.911 | 21.642 | 9.53674316e-06 |
| program16_11 | wide | dense | affine | 5/6 | 25.343 | 51.030 | 0.000154554844 |
| program16_11 | wide | dense | affine_rff64 | 5/6 | 17.086 | 48.797 | 0.000138044357 |
| program16_11 | wide | periodic8 | affine | 6/6 | 3.821 | 23.594 | 8.34465027e-07 |
| program16_11 | wide | periodic8 | affine_rff64 | 6/6 | 3.527 | 20.548 | 2.07126141e-06 |
| program16_11 | wide | rise1 | affine | 6/6 | 6.590 | 24.673 | 4.79221344e-05 |
| program16_11 | wide | rise1 | affine_rff64 | 6/6 | 6.035 | 21.508 | 2.64644623e-05 |

原外层 wall 21.524997812 秒，child user 20.851328000 / system 0.186958000 秒，max RSS 70416 KiB（Linux 原单位）。

相同既有 episode 被 timing 重复调用，不是独立新数据。独立 development 轨迹数、调用数和边界用例均保留于原 SOURCE/RESULTS/BOUNDARIES 与 stdout 中。40 项边界用例的通过不取消 4 项数值失败。此包仅归档与计算既有计时的描述统计，没有再次执行预测、边界测试、拟合或训练。
