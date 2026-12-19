# Natural36 原始数组的一次只读复核合同

## 1. 唯一对象与执行边界

本入口只复核原 desktop 科学作业 `1a286f5a904-774e-3f92` 已经产生的原件。原作业已由 Root 取得权威 exit 0；本 reader 本身不重新访问 H、证明原进程退出或执行科学。原 result 为 `962107653e30439a7a1bf80d42f8d40699bc3da1`，83,278 B，SHA256 `86facfde1fb698b71768d0862239fb775e2279f433b0d3295bfa5c72d60b9819`。原 manifest 为 `b47526826e25e68866a5b747c8be127f6a8199e1`，1,650 B，SHA256 `abd0bedbe4b74e8459e9e819ae36164f9084e159d000694eb56e76f570eee153`。这两个外锚写死于源码；其余十件按原 manifest 的精确 bytes/SHA 校验。

目录必须恰有该 manifest 加其十件 payload，合计 5,469,231 B。原 manifest 的 `complete` 与原 `result.complete` 不作任何改写。原失败、缺件、哈希不符、复算不符或新 reader 资源失败均使本次复核失败并保存已有新输出；没有自动重试、挑 seed、改容差或重跑模型。

源 `review_natural36_arrays.py` 是 462 行，Git blob `5e9f9ccbbee2dc100ec78d2f60cfb9adf5417731`，26741 B，SHA256 `75ca216dc9c8af2f640f4b615db3a51a7ac97ff3e1a43676c398352c2019dd38`。当前仅源码和静态审阅候选；尚未 AST、import、打开 NPZ 或执行该 reader。

## 2. 原件身份与安全读取

先核精确 manifest，再逐项核文件；JSON 拒绝重复键、NaN、Infinity 和浮点溢出为 infinity。每次读取必须普通文件、无文件 symlink、至多 8 MiB，同一次文件描述符前后 dev/inode/size/mtime/ctime 一致。记录已读取身份，worker 在结束前重新读取它们；parent 对自己读取的源码、快照和结果重新核对。普通读取可能更新 atime，不宣称禁止读取产生的 atime 更新。

四个 NPZ 均只作内存读取，`allow_pickle=False`。每包至多 1,024 个唯一、不含路径分隔符的普通 `.npy` 成员；拒绝目录、链接、加密与非 STORED/DEFLATED 压缩。每成员声明大小至多 8 MiB，每包解压声明总额至多 16 MiB；实际读出的数组类型只准 float32、float64、int64、bool、uint8，单数组元素数至多 2,000,000。外部 manifest 身份先于 NumPy 解析；这不是允许任意未锚定 NPZ 的通用服务。读取全部成员时 NumPy/zipfile 执行 CRC 检查，不解包文件、不反序列化 pickle/PT。

input 必须为稳定、由本任务正常控制的原件目录；output 必须不存在，且与 input 及三个执行源互不包含。只在新 output 中建立 source、results、日志和回执；不覆盖旧目录。合同不声称能防御具有同账户写权限的恶意并发目录替换。

## 3. 固定指标与精确覆盖

原 `quality_metrics.py` blob `36fc044ea3ea6d67d102711dc7765f2ae5571c6c`（3,780 B，SHA256 `0b2b849311a8accebd3f52ac694d6d48ed96b15275364563f18217bf39e4e67e`）先核同次 raw，再 compile 同一 raw。它是原科学使用的冻结指标，故结果明确为 `frozen_metric_reproduction=true`、`independent_metric_implementation=false`。不导入 run_quality、quality_components、Torch 或任何 backbone。

固定检查如下：

1. inputs 的 14 个原字段、noises 的 12 个原字段与形状；outputs 恰有 615 字段、paired 恰有 138 字段。原三个 seed 1011101、1011102、1011103，mean/sampled，matched/cyclic_shift_1，1/7/25 步顺序保持。
2. 36 个原生成 plan 加 identity-copy、zero、三个 initial-noise baseline，共 41 组；各组全部 15 原指标数组和全部原 summary 字段复算。相同 dtype/shape、整数与 bool 必须精确相等；排序沿冻结 stable argsort 和原 undefined 规则。
3. 保存的 flow noise、context 与原 row、before/after checks、实际 trace context SHA 一致；cyclic 仍按固定八图加一置换。只核保存的输入及 producer trace，不重新生成随机数、encoder context 或 flow 输出。
4. 18 组逐 seed 的 matched-minus-cyclic 原六数组，以及两 posterior × 三步数 × 五效果的 30 组原图像均值全部复算。原每 seed 数组和八图顺序完整输出，不选最好 seed。
5. 每 plan 的 CFG batch NFE、MAC、trace 连续区间；全部 792 batch NFE / 6,336 sample NFE；CLIP/encoder/flow 的原调用与层账本；合计 1,083,095,433,216 counted dense MAC 必须一致。它是记录的数学 MAC，不是 FLOPs、实测能耗或硬件吞吐证明。
6. 两份 weight-bindings 的 unchanged 是经外部哈希绑定的 producer 声明。reader 不重新装权重或执行前向，不能独立证明权重→输出的计算。

浮点数组和 summary 使用固定 `rtol=1e-12, atol=1e-12`，原允许 undefined 的指标 NaN 位置按 `equal_nan=True` 一致核对。该值是在原 JSON 结果已知后冻结的**后验工程复现容差**，不是原科学显著性阈值、精度定理或重新设计指标。任何实际不符原样留档，不自动放宽重跑。

## 4. 结论范围

报告保留全部 41 组 summary、18 组配对数组、30 组图像均值、原 scope/runtime 和完整成本检查。检索饱和、一步 MSE 更差、7 步相对 zero 的劣势、第三 seed 的 cosine 回落都不会触发删行或选优。

八张固定图像及三个共用随机 world 不是 IID 总体样本；不计算总体 p 值、置信区间或自然泛化结论。本任务为 identity/self-reconstruction 的 image-feature pilot；没有 pixel decoder、text/audio/video 生成或 missing-modality 任务。0 新模型调用、0 训练、0 显式 RNG API 调用；这些计数指 reader 源码的操作，不把库内部初始化等同新的科学抽样。

## 5. 固定资源与收尾

普通 Linux CPython 3.12，NumPy **2.4.6**，沿已安装环境执行；本包不安装依赖。父子均 `-I -B`、optimize 0。parent 在启动子进程前锁定现有 allowed CPU 中最小一核、nice 至少 15、CORE 0，并设置 OMP/MKL/OPENBLAS/NUMEXPR 四个线程环境变量为 1。worker 导入 NumPy 前再核验并设置实际 20/21 秒 RLIMIT_CPU。

parent 从模块开始到最后 stdout 后成功观察总上限 45 秒；worker 自己的进程时钟从入口模块开始计 30 秒，并有 SIGALRM。冻结 `frozen_phase.py` blob `b6e6ffa8e1fad77d9f23b217582d38409198567e`（5,614 B，SHA256 `20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71`）在父进程读取 source 前所定 START+40 截止监督唯一 child session，包含日志与最终哈希；超限或孤儿 group 均失败，killpg/reap 使用同一个最多 2 秒 cleanup 截止。此阶段剩余时间不会按 worker 启动重置。parent 总 45 秒为 publication 保留余量，外部监督建议固定 60 秒。

parent+child 的最终 observed ru_maxrss 峰值之和不得超过 512 MiB；这不是同步 RSS、硬 cgroup 或 RLIMIT_AS 保证。报告保留实际 AS、CORE、CPU、affinity、nice、CPU/wall 与峰值，若外部服务提供 MemoryMax，仍需外部原始回执独立证明。parent 不额外改变 AS，以免把 Python/NumPy 虚拟地址空间误当 RSS。

新 task 输出总限 2 MiB，包括三个源码快照、两个各 128 KiB 日志、至多 1 MiB analysis 和最后至多 512 KiB reader_receipt；parent 在写最终回执前为其预留 512 KiB。该输出量是成功前的最终静态包络检查，不冒称实时磁盘配额。只读原件的 5.47 MB 在外部 input，不复制进输出预算。所有源与结果读取的 unique paths 合计另限 16 MiB。

任何异常保留新日志/partial analysis；子结果 `complete=true` 必须同时有 phase complete、exit 0、group_absent 和父 receipt complete/exit 0 才能接受。最后 write/stdout 跨截止时只重写本次失败回执、返回非 0。外部 kill 或断线只能回收原 output/原执行身份，不能用同名新执行替代未知结果。

## 6. 精确调用与尚待绑定位置

Root 在原 11 文件完成正常回收并核定 local 路径、完成本候选源码审阅后，单独授权唯一执行。此时填实际路径，不在本协议伪造已恢复位置：

```text
ABSOLUTE_EXISTING_PYTHON -I -B -u /exact/source/review_natural36_arrays.py
  --input /exact/original/science
  --metrics /exact/source/quality_metrics.py
  --phase-source /exact/source/frozen_phase.py
  --source-sha256 75ca216dc9c8af2f640f4b615db3a51a7ac97ff3e1a43676c398352c2019dd38
  --output /new/disjoint/natural36_array_read_01
```

必须使用新目录，不能将 output 指向原 science。三个源的文件内容以闭包 manifest 为准；已有原科学11件不因 reader 发布改写。该包不触发 GitHub Actions，不访问 H、不分配资源、不读取凭据。
