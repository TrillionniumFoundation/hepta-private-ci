# PFT F64 类型化参数读取与缓存 forward：唯一资格结果

## 结论

固定源码 **bc2c16c9cfe96243f9ced3a86713308428c833cb** 的唯一一次资格成功退出。实际两个 TCP peer 的 B200 参数经过既有 PFT shard/storage loader、F64 数值解码与 Neuron forward，完成 **96×50304 = 4,829,184 个 logits** 的跨语言比对。

最大绝对 logit 差为 **1.7763568394002505e-15**，达到冻结的 **1e-8** 阈值。全部 **6 个总体验收条件通过，16/16 个拒绝案例通过**。这里 6 个条件中的一项是拒绝案例汇总，不将重复汇总计作新的独立样本。

两个 owner 的 raw 参数分别为 25152×9 F64，总计 452736 个参数、3621888 字节；拼接参数与原中央 checkpoint 逐值相同。Rust scalar F64 与 NumPy BLAS 的 logits 存在上述微小舍入差，输出文件摘要并不相同。该结果给出了这批冻结缓存的实际数值闭环，不是所有可能输入的形式证明。

## 源码、构建与执行身份

- 源码预检 job：`1a2b8c5f087-49c7-957`，退出 0。
- 唯一资格 job：`1a2b8c86ab6-49c7-975`，退出 0；没有重试、补跑、重新训练或调参。
- 二进制在 Git 冻结之前编译；冻结后从完整 commit 新建干净 checkout，逐字核对 **304 个全部编译输入**、四产品文件、299 个真实 crate 文件与全部资格源码/profile。字节相同后复用既有二进制，没有无必要重建。
- 二进制：847456 字节，SHA-256 `1eb7cbf483c778636c4d4e3fc7fef6b356a1343a334f5673ae504c6843ca4aea`。
- Profile：`a83676c348a272a7c09dc73a0d97d2ba3651e38dac42e561818190ca583b30f9`。
- 科学协议：`fc39edbf1e377a48569d1d69bd61bbd15f4061cc2148c1130c80d064d29ad8ab`。
- Source manifest：`e32905d60cb995c0a1a26c7032006adb3b932fb17d3fe473c0365b3b927101f4`。

`FROZEN_SOURCE_PREFLIGHT.json` 保留冻结前编译与冻结后字节相同的明确关系。实际读取器是现有 `load_pft_parameter_shards_v1`；没有 mock loader 或另建 registry。

## 验证范围

只读取原 FIT_INPUTS 的 64 行 train、32 行 protection 的 z/phi，两个实际物理 TCP peer 的 B200，以及原中央 B200。没有读取 validation/test 或 AQ 数据。新独立样本数为 **0**，backbone/encoder 没有重新执行，既有训练参数没有改写。

原 basis、完整 checkpoint、六个原模型/分词器文件、hidden extraction 方式、特征列顺序和归一化公式，均由冻结 profile 保持独立身份。导出的是 **B 校正**，不是原 50304×128 LM head。

16 个负例覆盖 owner 调换、retention receipt 错误、布局错误、manifest 篡改、短张量、F32 长度、payload 篡改、NaN/Infinity 张量、输入绑定错误、短 base、NaN base、Infinity phi、phi 范数错误、常量特征错误和有限输入算术溢出。其中 NaN/Infinity 张量使用重新做过合法字节绑定的专门负例，经过实际 manifest/storage 验证后才触发数值拒绝。

所有输出仍为 **DENY_ALL**。没有启动生产 Agentd actor，没有发布或修改 CURRENT、签名、registry 或生产激活。完整 actor 生命周期、实时撤销/过期/源更新，以及在线 encoder→phi 路径仍需单独资格。

## 实际资源和成本

| 测量项 | 观察值 | 范围 |
|---|---:|---|
| Git 冻结源预检 | 33.057787087 秒 | 独立准备阶段，不计作 forward 时间 |
| 外层启动子进程至退出 | 2.468352229 秒 | Python 启动、源/数据校验、格式转换、Rust、NumPy 参考、结果与文件摘要落盘、子进程退出 |
| 外层入口至子进程退出 | 2.490316360 秒 | 再包含控制器前置检查；最终外层收据写入不在计时内 |
| 外层回收的子树 CPU 时间 | 2.193167 秒 | Python qualifier 及其完成的 Rust 子进程 |
| Rust 进程墙钟 | 1.016009913 秒 | 包含 96 行、raw 输出和 16 个负例 |
| Rust load | 0.006353593 秒 | 包含读取 pin/manifest 及真实 shard loader |
| Rust forward 与输出落盘 | 0.882010242 秒 | 含 38.6 MB 输出 I/O，不能解释为纯 kernel latency |
| cgroup memory.peak | 407883776 字节 | 子进程返回时实读的整组峰值 |
| 单个后代最大 RSS | 281832 KiB | 单进程最大值，不能相加成同时聚合 RSS |

执行前实读 `cpu.max=200000 100000`、`memory.max=1073741824`，与 CPUQuota=200%、MemoryMax=1 GiB 的已授权请求一致。OMP、OpenBLAS、MKL、VECLIB、NumExpr、BLIS 环境均为 1；实际参考 NumPy 版本为 2.3.5。外部 H timeout 为 300 秒。

这些数字是一次固定缓存和校正 forward 的资格成本，不是新训练吞吐、全模型推理速度或端到端大模型训练提速。所有时间比较使用同一个控制器的 monotonic 时钟；没有相减跨主机时钟。

## 证据与远端数组

`RESULTS.json`、`RUST_REPORT.json`、`PREPARED.json`、两个原始文件 manifest 和 stdout/stderr 按原始字节保存。公开外层测量只移除了私有 cgroup 路径；启动参数与控制器的私有任务目录另行脱敏，每一处都保留原始文件 SHA。12 个完整紧凑文件已回收并核对原始摘要及 outer manifest；还核对了协议精确负例名称、Rust 的 manifest/schema/input-binding 与冻结 pin。

8 个 raw 数组共 **123151104 字节**留在原 ROG 任务目录，没有为此次审阅下载到 root。`REMOTE_ARRAY_IDENTITIES.json` 保存每个相对路径、字节数与完整 SHA，包含两个 owner、base/phi、两个非有限负例以及 Rust/NumPy logits。

| 输出 | 字节 | SHA-256 |
|---|---:|---|
| Rust logits | 38633472 | `e8bbc85427830f348b877a3ba69b90568c4a7b371b6fd9cf1a4a7111c18da8f4` |
| NumPy reference logits | 38633472 | `63ba3cad8d1ac8e897a447559417dd8ab6908287d8038832c1fc92d2eaef6df6` |

这次闭合的是 **真实参数字节 → 既有 loader → typed F64 → base+Bφ 完整 logits** 的缓存数值验证缺口。它保留了上一阶段真实分布式训练的参数身份，并为后续生产 owner 的生命周期接入提供了实际可调用的数值消费者。
