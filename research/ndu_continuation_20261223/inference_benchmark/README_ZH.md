# 冻结策略推理性能实验

这是原始确认研究之后的独立工程阶段。原确认 ZIP、输入、生成器、策略、费用、主结果与置信区间保持原样。本实验检验一次准备策略系数是否降低实际延迟，以及原生 HIA 动作门在相同准备条件下是否带来额外收益。

## 五组与比较边界

| 组 | 执行方式 | 可归因的差别 |
| --- | --- | --- |
| raw_json_frozen | 原始 JSON 列表与冻结 rollout | 完整原实现参考 |
| prepared_arrays_frozen | 不可变 float64 数组与原 rollout | 去掉重复列表转换，保留逐请求检查 |
| prepared_numpy | 一次检查后的共同 prepared loop | 再去掉冗余策略检查和兼容分支 |
| prepared_hia | 相同 prepared loop，原生 choose 决定动作 | 保留实际 Q24、Python 分发、ctypes 成本 |
| static_t | 原始通用 rollout 的固定 T 路径 | 原研究静态实现的实际延迟对照 |

静态组使用原 mode=1 随机流，四个动态组使用原 mode=0。静态与动态的路径差异不构成优化等价失败。静态组仍是原通用实现，不能将此结果表述为与最优静态实现比较。

## 预先固定的运行方式

使用已发布确认 ZIP 中全部 3823 个输入和三个原 checkpoint，三轮共 172035 条计时路径。每个 seed、每组先对前 32 行预热，共 480 条。每轮、每个 seed 和每行按固定旋转顺序交错五组；预热的 round 取 -1。各轮重新建立完全相同的随机流，不换种子、不重抽有利结果。

每组使用相同外层计时器。主计时包含实际 rollout；另保留 RNG 建立加 rollout 的时间。所有五组计时结束后，才比较路径、计算摘要、存储结果或调用整数参考核验。真实生成器计算与 trace 建立仍在计时内。HIA 没有额外的内部计时器或逐调用 oracle 负担。

共享权重每个 checkpoint 只加载一次。三个 prepared 组共享字节精确的 float64 头；数组由不可变 bytes 支撑，不能重新启用 writeable。输入只读，原始 JSON、权重、输入、策略缓存及科学源码运行前后核对身份。加载、检查、准备、预热和稳态分别记录。

环境变量只表示请求两个线程。程序还记录 CPU 型号、可用 CPU affinity，以及已安装 threadpoolctl 报告的实际 BLAS 线程配置；库不可用时如实记录，不安装新依赖。GC 对所有组共同开启。结论限这次 CPU、NumPy 和 ctypes 进程。

## 等价门槛与完整保留

原始 JSON 在同一分配环境中的新输出是优化参考。NumPy 两组必须在全部计时与预热路径上逐字节一致；不调整容差。整数 HIA 核验必须零错误，Q24 误差上限为 2^-25。阈值或候选近平局引起的动作变化必须保留，禁止回退到浮点动作。只有 HIA 所有轨迹也完全一致，才能作同一策略的速度比较。

`completed=true` 仅表示运行完成；`semantic_gates` 独立记录上述门槛。全部首轮路径、图像和 trace 存在 `canonical_outputs.npz`；每轮每条路径的时间、摘要与差异存在 `all_timed_paths.npz`。后两轮若偏离本组首轮，完整变化记录保留在 `repeat_changes.jsonl`，因此不能用均值掩盖非确定性。仅首轮输出计算质量、准确率、像素误差、费用和 utility，评分发生在生成封存后。

报告所有组、所有速度比和所有变慢结果。注册 MAC 不包含 Python、数组转换、采样和 FFI，因此 MAC 节省不能代替墙钟收益。

## 重跑

合成门槛：`python test_benchmark.py`。它只从固定 ZIP 读取模型源码，使用合成权重和合成输入，覆盖五种路线、严格阈值、平局、不可变数组、Q24 拒绝与真实动作变化、记录无损回放和随机流身份，不评估官方输入。

正式入口：`python benchmark.py --confirmation-zip <固定ZIP> --hia-dir <固定HIA目录> --output <不存在的新目录>`。

`build_cloud.py` 不下载数据或运行正式实验，只打包源码并生成 `cloud_entry.py` 与 `CLOUD_BUILD_RECEIPT.json`。云端从固定 GitHub commit 下载确认 ZIP 和五个 HIA 文件，逐个核对 SHA256。声明输出为 `benchmark_results.zip` 和 `execution_status.json`。600 秒 CPU profile 下保存完整科学 ZIP；失败时保留明确的诊断状态和文件清单，不把裁剪结果冒充成功。正式派发必须在源码冻结、审查和发布后进行。
