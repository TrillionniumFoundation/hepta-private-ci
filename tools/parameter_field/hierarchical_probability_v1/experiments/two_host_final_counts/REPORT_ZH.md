# 两台真实异构 CPU 主机的冻结 digits 分片计数

## 结果

**本轮已闭合“实体两机计数—下载原始结果—按真实权重合并—独立区间验证”这一具体缺口。** ROG 和 desktop 各运行一次标准 HeptaRuntime `process_start` 科学任务，两个 durable job 都以 `succeeded`、退出码 0 结束，没有自动重试。没有训练、更新或覆盖任何模型，也没有接管其他请求。

收集器确认 1,347 条训练样本完整覆盖、没有重复，两个分片分别为 337 和 1,010 条。原始权重保持每样本 1，合并的真实权重为 `337 + 1010 = 1347`，采用原始计数求和。分片均值没有被无权平均。

两台主机的原始计数经过下载字节哈希核验、核心实现的全量重新计算，以及单独编写的有理数 oracle 复核。最终区间 gap 与已保存 digits final gap **每个有理数字段完全相等**：

```text
mean_gap_lower = 1740862105270976190994792644281 / 17786722484452343789750616850432
mean_gap_upper = 5222586315812928572984377935713 / 53360167453357031369251850551296
raw_count_L1_error = 5783 / 79228162514264337593543950336
```

`mean_gap_upper` 的浮点显示约为 **0.0978742489962775**，保持原实验相对于固定 dyadic gates 目标的 `epsilon = 0.1` 判定。这是原有冻结解的跨主机复核，不是一次新的优化或精度提升。

## 预先冻结的合同

协议和执行源码在第一条科学任务之前冻结，见 `PROTOCOL.json`、`SOURCE_MANIFEST.json`、`BUNDLE_MANIFEST.json`、`FROZEN.json`。准备程序只提取既有输入并做入场检查，没有预先执行分片计数。

| 项目 | 本轮固定值 |
|---|---|
| parent model identity | `d3514a0c43547b36ee13a1451e62dfd937095d37ef90d95d9be3a30118dcefc0` |
| full dataset identity | `607df1af5a4c76e61d2f232db68fb690976730e82721191e33e2d2f24fb3c574` |
| 原始 frozen_data.npz SHA-256 | `96fd374d610fe583b67dd76c5f95d68771933feb4d67f9719262c1d2fe4896a3` |
| protocol SHA-256 | `1d762b980f079c8e1a7a9508d274d736a310e1c3b835db35cbb7655f4f4d204d` |
| source manifest SHA-256 | `e88932c49f071ebcc6ae098233fb4ecd31d8e061bea0b09faa155104315329b3` |
| bundle manifest SHA-256 | `ab6593e8d757cbca824851f570925bebf2e33a51c9859cf713426ccac5a7dcfe` |
| gate grid | 24 bit，直接读取原始整数 gates |
| 保存的 node 条件概率 | 原 final.f64，53 bit dyadic node；路径使用精确有理数乘积 |
| 责任区间 / gap DP | 96 / 96 bit，逐行先外包再累计 |
| 原始 node floor | `1/16` |
| 划分 | frozen train_ids 顺序位置 0–336 给 ROG；337–1346 给 desktop |
| 算术预算 | 每主机各 2,000,000 次，包括完整输入入场；核心 collector 另有 2,000,000 次 |
| 有界执行 | supervisor 180 秒，worker 子进程 120 秒；CPU，nice 10 |

复制的核心模块来自 `evidence/digits_first_run/execution_source/`，逐文件比对原 digits `result.json` 的源码哈希。当前正在开发的 core 没有被修改。两机收到相同的完整公开 gate 数据，只有责任计数的样本位置互不重叠；完整输入入场成本因此在两机各支付一次。

## 真实执行身份和成本

| 项目 | ROG | desktop |
|---|---:|---:|
| CPU | AMD Ryzen AI MAX+ 395 | Intel Xeon E5-2673 v3 |
| Python | 3.14.4 | 3.12.3 |
| 样本数 / raw W | 337 / 337 | 1,010 / 1,010 |
| durable job | `1a2d67be1d3-2493-1dc6` | `1a2d67bf5f9-2493-1dc7` |
| 科学任务执行次数 | 1 | 1 |
| 数据/模型入场墙钟 | 0.03365 秒 | 0.16562 秒 |
| 责任计数墙钟 | 0.09707 秒 | 1.20530 秒 |
| worker 总墙钟，导入之后 | 0.13155 秒 | 1.37397 秒 |
| 远端 bootstrap 总墙钟 | 0.23490 秒 | 1.55344 秒 |
| 发送输入并启动的工具往返 | 6.317 秒 | 13.355 秒 |
| 结果下载工具往返 | 2.558 秒 | 2.687 秒 |
| Budget 操作，包含入场 | 64,757 | 169,650 |
| 算术峰值位数 | 331 | 331 |
| 请求 stdin 字节 | 265,701 | 265,705 |
| 下载原始 counts 字节 | 18,328 | 24,587 |

完整成本账见 `cost_account.json`。两个启动请求并发发出，其工具调用窗口为 13.355 秒；两台主机报告的 worker 科学阶段没有时间重叠，因此本轮不声称已经演示同时科学执行。跨机 UTC 时钟没有另做同步认证，应以客户端工具请求的经过时间为主要端到端依据。

从并发启动请求发出到所有原始 artifacts 下载结束为 **46.319 秒**；到独立 collector 完成为 **73.727 秒**。这个端到端观察值包含工具调度、模型发起后续调用的间隙、下载和本地验证，不能当成纯网络延迟或基础设施最短执行时间。协议冻结至验证完成为 93.326 秒。第一次硬件检查至验证完成为 374.101 秒，包括编写协议、源码冻结、工作盘空间问题及协调开销。两台主机的任务在 2027-01-02 美东 07:59 分完成，本地完整验证在 08:00:41 完成。

本地 collector 子进程墙钟 3.643 秒；其中核心全量重算约 1.453 秒、独立 oracle 约 0.237 秒、拒绝控制约 1.210 秒。collector 核心主验证使用 229,110 次 Budget 操作。负控制另用有界验证预算；独立 oracle 以固定 1,347 行、8 个分量、10 个 token、深度不超过 4、最多 2,048 bit 中间值限制，并单独计入墙钟。上述数字不能合并解释成“全任务只有一份 2,000,000 次预算”。

两机各接收 198,754 字节解码后的 bundle，总计 397,508 字节；base64 JSON stdin 共 531,406 字节，另外 argv 中 bootstrap 源码共 5,796 字节。原始 counts 合计 42,915 字节；counts 加两类 receipt 合计 48,159 字节。工具返回的下载文本共 51,442 字节；额外读取 stdout 5,480 字节用于保留原始进程日志。TCP/TLS/MCP 外层开销没有被测量，不能把这些应用层字节称为完整网络流量。

## 独立校验覆盖

`collector.py` 的独立 oracle 不调用核心的责任计数或 gap 实现。它从 final.f64 重新解析 binary64，以 Fraction 还原每个 dyadic node，沿 parent 边重新计算全路径概率，再以完整路径似然和 gate 计算逐行责任；分别构造 floor/ceil 区间及确定性 largest-remainder producer，最后独立计算带原始 floor 的有向舍入树 DP。每台主机的 lower、producer、upper 均与此 oracle 完全相同。

核心 verifier 另外对完整训练数据重新计算所有责任区间。收集器还检查原始训练 ID、位置、parent、完整数据 identity、源码/协议身份、实际读回字节哈希、真实 W 和完整覆盖。七项负控制全部拒绝：不同 parent、重复分片、遗漏样本、错误 raw W、不同 protocol、保持总质量的一格计数篡改、重复 JSON 键。

关键文件：

- `collected/rog/raw_counts.json`、`collected/desktop/raw_counts.json`：实际下载原始计数，未从 stdout 重建。
- `launch_*.json`、`status_*.json`、`log_*.json`、`download_*.json`：原始 runtime 工具回执与客户端时间。
- `collected/*/shard_receipt.json`、`bootstrap_receipt.json`、`stdout.log`、`stderr.log`：实际进程证据。
- `merged_counts.json`、`collector_verification.json`、`collector_execution_receipt.json`：合并、证明性数值检查和本地执行结果。
- `train_data.json`、`final.json`、`final.f64`、`frozen_hpv1/`：可脱离 numpy、scipy、sklearn 复核的固定输入与标准库执行源码。

## 这次关闭的 blocker 与尚未证明的目标

已闭合的是两台已授权异构 CPU 主机执行相同冻结合同、各自生成计数、传回原始字节、精确合并并复现最终区间证书的缺口。HIA、GPU、Colab 没有参与这次运行；此前独立 Colab 28 项真实执行证据保持原样。

**高效去中心化生产执行仍需独立验证。** 这次控制面开销远大于科学计算，1:3 静态划分也没有匹配两台主机的速度。当前完整数据 staging 把公开 gate 数据发给两台主机；全量 verifier 为获得这次强校验又重复执行计数。它没有提供数据隐私机制、敌对主机执行证明、通用原生 HIA 高精度算子或端到端提速证据。

从本轮证据可直接导出的下一步工程目标是复用常驻 worker 与已校验输入、把原始计数打包成批、按已测工作量分配异构节点，以及在不放松数值接受条件的前提下单独设计远端摘要的可信验证接口。每个目标都需要自己的固定协议和端到端比较，不能用本次 0.097 秒的局部计算时间代替。

本地共享 `/workspace` 在写新文件时报 ENOSPC，留下空的新文件 `wire.py` 和写入探针，未覆盖原件。协调进程授权将本轮新目录迁到 `/tmp/pft_80a60dcb04f5/distributed_hierarchical`，该独立 tmpfs 当时约有 4.3 GiB 可用。ROG 第一次硬件快照连接中断，随后一次只读重试成功；两次科学作业均没有重跑，也没有接管、停止或释放其他会话的任务。

## 本地复核方式

在一个新的空目录，按 `BUNDLE_MANIFEST.json` 的 `files` 清单复制冻结文件，再复制 `BUNDLE_MANIFEST.json` 和完整 `collected/`。使用 Python 3.10 或更高版本执行该新目录的 `collector.py` 即可复核。collector 会以独占新建方式写输出；不要在已有结果目录中重复执行并覆盖证据。复核不需要 numpy，不会重跑远端科学任务，也不会修改模型。
