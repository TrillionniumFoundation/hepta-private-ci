# R4 执行封装：完整回收的执行前上界

科学核心保持 commit `6fd1319f87bfb5ccc57a26c3f9bf8d2e746a0329`，没有修改优化算法或原训练输入。此文约束独立 Linux CPU 执行封装；它不新增训练结果或评价比较。早期 helper v1 的源和合成资格已保留在 `/home/agent/ndu_monotone_r4/helper_v1_before_bounded_logs/`，没有运行真实 R4 作业。

## 修复的失败边界

v1 在超出 artifact quota 时把完整包移入 `UNCOLLECTED_R4_ARTIFACT.zip`，只在 receipt 中要求先回收再释放。云端 collect 可能自动释放运行时，因此这个字段不能防止丢失。v2 在执行前证明完整包上界、限制子进程日志，并只使用两个既定回收文件：`r4_artifacts.zip` 与 `r4_receipt.json`。不再将完整结果移到第三个未列入回收契约的文件。

## 固定科学输出的上界

一个 seed 至多保存 16 个完整梯度、16 个接受权重、1 个所选初值和 1 个最终权重，共 34 份参数型 NPZ。每份固定为 22 个 F64 数组、18,220 个数值。最终训练 law 另含 1,078 行的 id、moment、quality、macs、mass、net，共 6 个八字节数组。提前失败只会减少完整文件数量；正在写的单个部分文件不新增另一个副本。

| 上界项 | 字节 |
|---|---:|
| 34×18,220×8 原始参数/梯度数值 | 4,955,840 |
| 34×22×3,072：每个 NPY/ZIP 头及内层 Deflate 扩张余量 | 2,297,856 |
| 1,078×6×8 最终 law 数值 | 51,744 |
| 6×3,072 最终 law 头与 Deflate 余量 | 18,432 |
| 全部 JSON、源码、来源记录、traceback、字节码余量 | 2,097,152 |
| 两路子进程日志，各 163,840 | 327,680 |
| 外层 stored ZIP 目录/文件头及独立 receipt 余量 | 131,072 |
| **两项回收产物合计上界** | **9,879,776** |

这低于 profile 的 32 MiB。每个数组的 shape、dtype 与名称均由冻结科学源限制；最大的原始单数组为第一 encoder 的 4,096 个 F64 数值。3,072 字节的每数组余量覆盖短名称、NPY header、ZIP local/central header 和这一尺寸的 Deflate 最坏扩张。外层 ZIP 使用 `ZIP_STORED`，避免再依赖外层压缩率。

最多 16 个 full-gradient、16 个 accepted 和 2×336 个 trial-start/trial-result 事件，即最多 704 个历史事件。字段结构和固定科学源的错误信息短且有界；这两份历史、initial comparison、candidate seal、manifest、运行配置、源码和异常回执共用 2 MiB 余量。没有将原训练输入或两个 R3 输入权重打进最终 artifact。独立 receipt 保留 65,536 字节；终端 checkpoint 核对实际 archive 与事前上界。

## 子进程日志与超时

直接复用已审阅 paired-evaluation helper 的 `run_child` 函数。它在 Linux 上预设 stdout/stderr pipe 容量不超过 65,536 字节，非阻塞每次读取至多 4,096 字节。任一路已收集日志超过 65,536 字节就终止本任务拥有的整个子进程组，再完整排空两个 pipe，不截断已写入 pipe 的日志。

单路日志的保守上界为 163,840 字节，覆盖停止触发阈值、一次读取跨阈值和停止前 pipe 中的尾部。超时也先终止任务进程组并完整排空 pipe。正常退出、`wall_timeout` 与 `log_budget_stop` 分别保留退出码、日志字节数和 `logs_truncated=false`；后两种不产生科学完成声明。已有梯度、接受权重、进度与 traceback 一并纳入相同回收 ZIP。

科学子进程的内部截止为整个 worker 开始后 540 秒，为 600 秒资源限额保留打包时间。这不是把运行时长作为优化成果；更早完成就结束。若冻结 schema 的实际体积违反事前界，封装失败且不得声称完成；合成资格检验正常退出、实际短超时和实际日志突发停止，以及 checksum、错误 IDs、恶化 moment、源篡改、失败 partial 等回收条件。

## 打包与执行顺序

builder 必须读取实际通过的科学 `QUALIFICATION.json` 与 `WORKER_QUALIFICATION.json`，核对当前源 SHA。三个 worker 只绑定同一冻结科学核心与各 seed 的旧 R3 两候选、原训练集；12 个源/输入身份均验证后才启动科学子进程。真实训练仍须在主审确认这个修复后提交。该修改不涉及既有 21 个新输入比较。
