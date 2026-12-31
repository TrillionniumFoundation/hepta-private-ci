# 三个参考周期时长的连续伴随资格

固定源 c3baa3ee1f774b9dee7487b78bd13a60bca09bbb 的 three-period 面板已完成。实际执行 ID：8449915f-1f5e-4890-bc87-8271daf4e139，平台为 **HeptaRuntime ROG CPU fallback**。Colab 的三次计划均未取得可用执行资源；ROG 以 1 CPU 配额、2 GiB、nice=10 和 600 秒外部时限运行同一冻结科学源码。之前一次本地执行在环境断连后未收回输出，结果与成本记为未知，未记成通过，也未从新运行成本中推断。

本例有 12 个固定分段输入，时长 63.61731915477061，等于保存参考周期的三倍。它是一条受迫轨迹，初值也不是新的完整四状态周期根。资格的导数语义是固定时长、输入和初态下的连续伴随；周期根随参数变化的导数由 phase_orbit_20261230_r2 另行验证。

## 已观察结果

67 次模型调用、68.3161 秒科学程序，完整包装 68.8152 秒；3 项总体检查和9项轨迹检查通过。无源码变化，无预算扩展。每次实际模型调用和 RHS 次数均保留在 [THREE_PERIOD_RESULTS.json](THREE_PERIOD_RESULTS.json)。

| 对照 | 相对 L2 误差 |
|---|---:|
| 伴随 vs 前向变分：14个缩放参数 | 1.6050e-11 |
| 伴随 vs 前向变分：12个输入 | 6.1068e-11 |
| 伴随 vs 前向变分：4个初态 | 7.7042e-11 |
| 参数有限差分，步长2e-4 | 3.4356e-8 |
| 参数有限差分，步长5e-5 | 1.9963e-8 |
| 输入方向有限差分，步长2e-4 / 5e-5 | 2.6059e-7 / 1.3554e-8 |
| 初态方向有限差分，步长2e-4 / 5e-5 | 1.3579e-7 / 1.7099e-8 |

12个观测时刻均应用正确的伴随跳跃，终端右侧伴随为零；前向轨迹最大差 8.8136e-12。十倍收紧ODE容差后，参数、输入、初态导数的相对变化分别为 2.2049e-11、6.3226e-11、7.6113e-11。保证的两个 continuation 裕量下界为 0.2152 和 0.1552，采样最小 log-distance 为 0.2618952。

## 时间与存储的范围

本次单样本伴随用时 2.3350 秒，前向变分 1.2257 秒，伴随较慢。伴随前向积分维度4、反向维度19；前向变分积分维度132。保留的 dense interpolation NumPy 后备数组合计24,384字节，另有384字节端点状态；该计数不含Python对象、积分器工作数组或进程峰值。它会随步数增长，不能声称总内存恒定。单次时长也不是统计性能基准。

此结果闭合当前冻结受迫轨迹上长于先前单周期面板的梯度交叉验证。任意长时域、临界/混沌分支、真实触边reset和任务学习效果仍需要各自的模型与验证。

## 完整记录

- [THREE_PERIOD_RESULTS.json](THREE_PERIOD_RESULTS.json)：原始科学结果。
- [THREE_PERIOD_WRAPPER.json](THREE_PERIOD_WRAPPER.json)：原始包装记录，provider明确为ROG。
- [THREE_PERIOD_EXECUTION.json](THREE_PERIOD_EXECUTION.json)：资源、之前失败尝试与归档身份。
- [ADJOINT_THREE_ROG_RESULTS.zip](ADJOINT_THREE_ROG_RESULTS.zip)：实际回收ZIP，SHA256 12d4acc08c951618213b69fd9f9c0d1121de06c78688223ce6bd09c6913a1d07。
- [THREE_PERIOD_STDOUT.log](THREE_PERIOD_STDOUT.log)、[THREE_PERIOD_STDERR.log](THREE_PERIOD_STDERR.log)：原始标准输出与错误流。
