# Colab 固定源包传输资格：已完成并释放任务资源

本次通过已安装 HeptaRuntime 的原有 Colab 路径，完成一个固定源包的传输、逐文件校验和受限物化。实际执行未导入 Hepta、CASES 或数值框架，没有调用编译器、Core、native、oracle、模型、训练或 source-contract generator。

| 项目 | 原始记录结果 |
|---|---|
| 固定输入 ZIP | 255,253 B；SHA256 `45202112b3f0f8ea84370bfd1da657b712542672914c79acf5c93035d0006bbf` |
| 实际执行源码 | 9,722 B；SHA256 `4f75f822481b6e41fd3a0390ef023862f76008bc67de8d849fd02aaa6b37da8d` |
| 完整物化 | 44 个成员，共 876,069 B；CRC、SHA和完整文件集合通过 |
| 原始 RESULT | 1,259 B；SHA256 `4f64a7aa525aaba7a35ed6e7952387cb15100edeef87e9f4b48af590829f2ab3` |
| 源包/实际执行源码 | 执行前后字节一致 |
| 本地原件独立对账 | 44项原 ZIP 成员身份与云端 FILE_MANIFEST 一致 |
| 路由/控制/输入后核 | 38 项原 pin 一致 |
| 最终路由状态 | COLLECTED；原 provision key 的任务自有 kernel/runtime 均确认 released |

## 实际资源与成本

云端实际解释器为 CPython 3.13.18，运行二进制 6,536,120 B / SHA256 `dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f`。进程实际 affinity 为一个 CPU。原私有 CPU600 profile 保持，资格程序进一步收窄为 CPU 15/20 秒、地址空间512MiB、单文件4MiB和45秒alarm。环境工件记录了相应实际rlimit。官方资源回执明确 `cgroup_enforced=false`，本报告不声称云端有整组 cgroup 强制限额。

资格代码自身 wall 为0.064362052秒，CPU为0.062429697秒，记录的最大RSS为113,172 KiB。从已冻结plan到COLLECTED的可观察时间为308.539962秒，包含分配、传输、路由、人工编排间隔、收集与释放；不能用代码自身时间代替这个流程成本，也不据此推断科学计算吞吐。

原plan在2026-12-26 05:59:49 UTC取得即时ready、authenticated且无既有runtime的观测。分配、绑定、提交、运行和释放均确认一次原任务身份。三项预声明工件RESULT、FILE_MANIFEST、ENVIRONMENT及两项官方输入/资源attestation全部完整回收，stdout108B、stderr0B。ROG控制层stage、plan、execute、inspect、collect和后核六个原durable作业均有成功且输出完整持久的终态。

## 保留的边界与失败

此次没有关闭 Hepta 77092a8 完整4,516文件checkout或generator `--check` 门。这个原私有profile单文件4MiB，上述完整树包含更大的原文件；不能借分块传输冒充已满足最终文件上限。当前云端Python也不是原CI固定的3.14.10，不能宣称CI环境等价。

本地生成控制请求时曾因 `Path('.')` 的词法parent仍为当前目录而发生一次FileNotFoundError；当时未创建plan请求、未发起远程plan或科学调用。原失败记录保留，随后仅修正本地物料定位为绝对路径，资格源码、输入、阈值和云任务ID均未改变。原完整Git source-fetch的180秒超时属于另一项准备工作，没有在此重试，也不能写成generator失败。

本门提供一次真实可用的Colab源传输与完整回收通道证据。后续数学、HIA或模型任务仍需各自冻结输入、环境、资源与数值协议；本次没有授予其执行或生产采用权限。
