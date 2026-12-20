# HiGHS 显式单线程小探针

## 实际结论

ROG 既有 Python 3.14.4 / NumPy 2.3.5 / SciPy 1.16.3 的新进程中，一个两变量、两个不等式的小 LP 设置 options["threads"]=1 后完成一次 highs-ds 求解。实际 native banner 为 HiGHS 1.8.0，不能仅凭 SciPy 版本推测其原生版本。

Job：1a290cd1a14-774e-a415。稳定 key：ndu-3179-highs-threads-one-small-lp-20261219-v1。权威终态 succeeded、exit 0，日志完整持久化，无重试。LP 关闭 presolve，执行两次 simplex 迭代，得到预声明的 x=(2,1)、目标 −4。

| 观测点 | 原生线程数 |
|---|---:|
| 导入前 | 1 |
| 导入后 | 1 |
| 求解前 | 1 |
| 求解后 | 1 |

实读 memory.max=2147483648、cpu.max=100000 100000，外层超时 30 秒。LP wall 0.006926783 秒、CPU 0.002899079 秒；峰值 RSS 71,932 KiB。没有额外 observer 线程，也没有对求解全时段连续监控。

## 接口确认

先通过正常 host 接口只读检查当前源码并计算完整摘要，再运行该 LP；源码检查 solver_calls=0。_linprog_highs.py 对它不识别的选项警告并原样合入传给 HiGHS 的 options。现行 _highs_wrapper.py 检查 native option 类型和值，通过后写入 HighsOptions，在 run 前 passOptions。两个源码摘要在小探针内再次核对。

官方 HiGHS 文档将 threads 定义为整数选项，0 是自动值，1 用于限制线程数。URL 与版本适用范围见 INTERFACE_SOURCES.json；实际部署行为以当前源码、native banner 和本探针为准，不把新版调度器细节套到 HiGHS 1.8.0。

本次 SciPy 确实发出 OptimizeWarning，明确说明 threads 会原样传给 HiGHS；这不是 native 参数被丢弃的证据。完整原 stderr 保留为 PROBE_STDERR.log，原 stdout（含 banner、迭代日志及结果）保留为 PROBE_STDOUT.log，没有只留 JSON 摘要。

## 后继用途与边界

后继新冻结代码可在首次 linprog 的 options 显式加入 threads=1，并在新进程保留同样资源和线程观测。仅设置 OMP/BLAS 环境变量不能替代 HiGHS 参数。此前校准结束时 16 个线程的记录继续保留；其单核 CPU quota 和 2 GiB cgroup 限制仍真实有效。

此次仅一次小 LP，没有重跑 4,915,200 个 episode，没有追认原校准严格单线程合规，也没有修改冻结研究源码、旧结果、执行权限或 router。一次前后观测不是任意未来问题、版本和调用顺序的普遍保证；本证据绑定当前部署源码及一次新进程调用。
