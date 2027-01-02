# 历史 027 B1：旧 11 次 dense 路径的成本画像

## 结论

这次原始 App 会话支持继续验证六组后端能否减少重复的 QNN 执行成本，但不支持把它认定为当前工作流延迟的主要解决办法。工作流内 14 次数值事件的已测边界合计 **967.378 ms**；同一工作流中 10 个已记录的界面观察调用区间合计 **13,397 ms**。对应的工作流观测跨度为 **22,751 ms**。这三个数字有明确边界，不能据此预测加速比。[S1]

分析使用同一次已成功运行的 027 NPU Notes B1：任务 `62c324d39d904cf7a1ef61246efe32e8`、Start job `1a2d0f4c095-5600-567`、App UID 10481。195 份不重复 JNI 原件包含 open 1、begin_event 16、dense 176、retire 1、close 1。**这是一个历史 episode，176 次 dense 调用并非 176 个独立实验。**没有新手机操作、新 benchmark、权重修改或 group6 性能测量。[S1]

## 3004 的真实含义

从原编译依赖所用的 QNN **2.37.0.250724** `QnnHtpProfile.h` 原字节核对：事件 3004 为 `QNN_HTP_PROFILE_EVENTTYPE_GRAPH_EXECUTE_ACCEL_TIME_MICROSEC`，单位是微秒。它统计加速器上的 graph execution，并可包含多线程场景下适用的等待与资源获取时间。3012 才是排除这些等待的对应事件；本批原回执没有保存 3012 值或完整 profile 树。因此 3004 不能称为纯算术耗时、完整 JNI 延迟、HMX 利用率或 TOPS 测量。[S2]

每个 dense 原回执恰有一个正值 3004，全部 176 个数值均纳入。初始化 affine 的单独 3004 值为 **3,526 µs**，未混入 dense 总计。虽然每次原回执记录了 profile_events=6，缺失的其余事件值没有被补造或假定为零。[S1]

## 按 slot 的 3004 分布

下表单位为 **µs**。每个 slot 的 n=16，p50/p95 使用 `(n−1)×q` 线性插值；它们只描述本 episode 内相互依赖的观测。矩阵为 rows×cols；Java 权重索引等于 2×slot。[S1, S3]

| slot | 矩阵 | n | min | p50 | p95 | max |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 64×32 | 16 | 2243 | 3042 | 3117.50 | 3161 |
| 1 | 64×64 | 16 | 2613 | 2635 | 2667.00 | 2670 |
| 2 | 64×64 | 16 | 2626 | 2640 | 2680.75 | 2686 |
| 3 | 64×64 | 16 | 2610 | 2633 | 2665.00 | 2674 |
| 4 | 64×64 | 16 | 2602 | 2636 | 2651.00 | 2654 |
| 5 | 64×64 | 16 | 2594 | 2637.5 | 2680.50 | 2685 |
| 6 | 64×64 | 16 | 2609 | 2638 | 2663.25 | 2670 |
| 7 | 64×64 | 16 | 2608 | 2642 | 2673.50 | 2687 |
| 8 | 64×64 | 16 | 2602 | 2647 | 2672.00 | 2678 |
| 9 | 28×71 | 16 | 2188 | 2225.5 | 2256.00 | 2271 |
| 10 | 28×71 | 16 | 2206 | 2227 | 2257.75 | 2263 |

全部 176 个 dense 的 3004 总和为 **453.381 ms**。原始逐次值、原文件名与 SHA256 保存在 `results-r1/dense_calls.csv`；slot 聚合同时给出 native 边界 p50/p95。[S1]

## 测到的 native 成本与未分解的时间

原 `htpa_jni.c` 在 native 函数进入后采样开始时间；`htpa_bridge.c` 在 JSON 格式化之前采样结束时间。故下表称为 **native 入口到 receipt 时钟的边界**：它包含输入拷贝、校验与后端工作，但不包含之后的 JSON 格式化、输出数组和对象创建，以及 Java 层回执验证/持久化。原件没有完整 Java→JNI→Java 调用结束时间，不能把这一边界改称完整 JNI wall time。[S3]

| 176 次 dense 的合计边界 | 时间 ms | 边界说明 |
| --- | ---: | --- |
| native 入口→receipt 时间戳 | 564.365828 | 所有下列 native 子区间的总和 |
| native 入口→raw started | 4.773485 | 原生输入与前置校验等 |
| raw started→execute returned | 553.870367 | 包含输入转换、profileCreate、检查和同步 graphExecute；无单独 graphExecute 入口时钟 |
| execute returned→admission | 2.022023 | profile 遍历/释放、输出转换和 admission 等 |
| admission→raw finished | 0.177823 | 最后有效性检查和输出拷贝等 |
| raw finished→receipt 时间戳 | 3.522130 | 后端返回到 receipt 采样 |

16 次事件的边界定义为 **nativeBeginEvent 入口→该事件 slot10 receipt 时间戳**。它们合计 **1,133.909064 ms**，p50 **70.885703 ms**，p95 **86.643281 ms**。其可加分解为：begin_event 原生边界 0.062707 ms + dense 原生边界 564.365828 ms + 调用之间的间隔 **569.480529 ms**。每个事件逐项相加已精确校验。[S1, S3]

这些调用间隔约占事件边界的一半，但没有细粒度计时把它们归因到 JSON/JNI 发布、Java 回执校验/落盘、F64 递归计算、调度中的哪一项。最后一次 dense 的发布，以及之后的 candidate/commit 记录仍在该事件边界之外。也不能把 raw 执行边界减去 3004 后的差值直接命名为 RPC 或 CPU 成本。[S3]

## 初始化、清理与工作流时钟

| 原件可支持的边界 | 时间 ms | 限制 |
| --- | ---: | --- |
| model owner 记录的 start→ready | 1853 | 首次模型 owner 准备；未证明硬件/缓存是冷态 |
| 第一次 nativeOpen 入口→receipt 时间戳 | 1417.747656 | 含 runtime/图构建与首次 affine；不含先前 nativeAllocate |
| nativeRetire 入口→receipt 时间戳 | 0.012187 | retirement gate，不是资源释放 |
| retire receipt→nativeClose 入口 | 1869.423229 | 未归因的间隔，不能算作 QNN close 时间 |
| nativeClose 入口→正向 cleanup receipt 时间戳 | 252.568489 | 原 owner thread 的 cleanup_known=true |
| workflow begin→最后内容 AX 读回完成 | 22553 | 内容验证边界，不是整个 workflow 方法返回 |
| workflow begin→最后记录的 model selection | 22751 | 最后模型记录边界，未提供完整方法返回钟 |
| model owner start→cleanup evidence end | 28031 | owner 记录跨度，不是用户点击 Start 到任务终态 |

前两次数值事件发生在 `workflow.began_elapsed_ms` 之前。因此，与 22,751 ms 工作流跨度比较时只计算事件 3–16：它们的事件边界为 **967.377502 ms（4.252%）**，其中 dense 原生边界为 **491.687755 ms（2.161%）**。同一跨度内可完整取到的 10 个 AX 调用区间互不重叠，合计 **13,397 ms（58.885%）**。AX 数字包含各调用内的传输、等待等，不能称为纯 accessibility 树解析时间；缺失的其他细分计时没有被补齐。[S1]

## 对 group6 优先级的含义

重复的小矩阵调用均有毫秒级的 3004/原生边界，值得使用已准备的同输入 old11/group6 候选做实际配对资格与费用比较。但不同 slot 的形状、执行顺序、内容和运行状态存在混杂，当前数据不能拟合出可靠的“固定调用税”，也不能推出 11/6 的加速比。

六组候选的意图是把每事件 11 次 fresh physical execution 降至 6 次，同时保留 11 个 logical slices；逻辑调用与 Java 记录不一定一同消失。即使后续证明减少了 QNN 执行成本，这份历史工作流仍提示要优先理解 AX 等待和调用之间的未分解成本。**本报告没有 group6 手机测量或 HMX 执行证据，没有将 scalar FP32 的通过解释为充分利用 Hexagon。**

## 原件与复核入口

- **[S1] 同一 B1 原始归档**：`ORIGINALS.private.tar.xz`，577612 B，SHA256 `96a4d648de734f4a08277ca9b825a0390a4d28a921950a0700847085b671c82a`。原 HOST 路径 `/home/qq/hepta-razr-daf91a-20261231/release022/continuation029-notes-b1-originals-a1/ORIGINALS.private.tar.xz`，归档 job `1a2d0fc19cc-5600-5d6`。只计 `session/entry-1798802067394922274-capture/` 下直接 JSON 原件，不重复计 commands 中的副本。195 回执均来自同一任务/UID/owner/binding；close 原件 `after-capture-general-230.json` 为 cleanup_known=true。
- **[S2] 原 SDK 读取回执**：`JNI-SDK-READ.original.private.json`，43775 B，SHA256 `175201fa2140aad822215de9ad1483cf8c01ce6f5a0aba43ea987287810e0788`。其中完整 `QnnHtpProfile.h` 为 24480 B，SHA256 `33f77196cc27519dc115a02fca4490d997a15d50e4872465d71dbe59125a3ed2`；此头还由原实际编译依赖清单独立绑定。本交付仅引用定义，不复制完整 SDK 头。
- **[S3] 原 native 编译清单**：`NATIVE-SOURCE-MANIFEST.json`，81994 B，SHA256 `381960e6e919350d1215362204335e4f174c4a95fbe0aae24c2b4acc7530b6a3`。`SUMMARY.json` 保存实际 `lsq_qnn_bank.c`、`htpa_bridge.c`、`htpa_jni.c` 的源文件 pins 及各时钟边界的解释。

`results-r1/SUMMARY.json` 给出输入绝对路径、原始 HOST 路径、所有聚合和主要证据 SHA256；各 CSV 保留逐次数据。`profile_b1_cost.py` 只读取固定原件，验证完整哈希和序列后生成结果，实际命令与 stdout/stderr/退出码保存在 `EXECUTION.*`。源文件与输出清单见 `MANIFEST.json`。本包不包含 SDK、native 二进制或原大型归档。
