# 59395：两项容量负载的阶段诊断仍为 TIMEOUT

本次独立插桩实际执行 **2 项测试，0 PASS、0 断言 FAIL、2 TIMEOUT，328 项未运行**。nextest 为 120.660 秒，含编译的原始 just 为 768.680756 秒。nextest、just、外层原生任务均返回 100。外层任务没有超时；两项用例触及原有 60 秒 watchdog，容量阻塞尚未闭合。

## 实际观察

| 包与用例 | 结果、用例耗时 | 最后 marker |
| --- | --- | --- |
| infer-core：`durable_control::neuron::tests::pending_receipt_budget_is_protected_from_other_appends_and_released_by_result` | TIMEOUT，60.090 秒 | fill，128 pending，预留 8,388,608 字节 |
| worker-host：`neuron_microbatch::tests::full_metrics_wal_rejects_batch_before_backend` | TIMEOUT，60.010 秒 | fill_256，1,024 组、262,144 帧 |

core 实际 2 条 marker：fill 开始为用例内经过 0.034337 秒；128 pending 进度为 15.815417 秒，journal 为 168,410 字节。没有后续 256 pending 或 fill end marker；其后具体完成多少工作未知。

worker-host 实际 9 条 marker：fill_256 开始为 1.233362 秒；128 组为 30.825303 秒，之后每 128 组为 35.063985、40.058177、44.246156、48.251666、52.017968、56.338225、59.865019 秒。最后记录 1,024 组，尚无 fill end、单条尾部填充、digest/reopen 或最后拒绝断言的 marker。

全部 11 条事件和原流行号见 `PHASE_MARKERS.json`。独立用例时钟测量经过的墙钟时间，不是 CPU 时间；没有 end marker 不能分解 CPU、clone、fsync 或磁盘等待的贡献。最终 summary 重复显示 TIMEOUT 不代表重跑。observer 只记录一次 metadata 返回 0 和一次 nextest 返回 100。

## 输入、工作量与范围

原始源为 `59395d7289d05f54dd4830a0a5c2d1843af79cd3`，tree 为 `ebb3f3afdb65f217a43c0dbf047c202583f60734`。唯一 job `1a293986a2d-774e-c62c` 使用独立 clone 和执行前发布的两文件 overlay；必要 fmt 返回 0，用时 0.967145 秒，完整后像匹配后才测试。原输入、循环、断言、持久化调用及 60 秒限制不变，线程 1、重试 0。

执行规格、正常 helper 资格与原清单已在提交 `c55c28eed71867fb249a328a1bd29ee5c9fd021a` 的 [execution capsule](../reservation_metrics_phase_20261220/execution_59395_20261220/) 公开，[overlay 协议](../reservation_metrics_phase_20261220/) 先于执行发布。实际 driver 为 12,171 字节/SHA `306465a6cf8eb6c1b38ca0ea3db019f8a8d5d68da408d672a44efb61242f1dcd`。

固定 metrics 实现为 48 字节 header、193 字节 frame、64 MiB 上限，需 347,714 帧填满：1,358 个 256 帧群组加 66 个单条追加。最后可见 262,144 帧约占 75.39%。core 每 pending 的 submit/reserve/assign/begin 包含真实同步与状态处理。静态成本不能代替根因证明，也不构成削减工作量、取消同步或放宽时限的依据。

原始未插桩 493 项与诊断 493 项清单分别通过前后身份核验；Cargo.lock、observer、helper 当次也不变。实际 instrumented manifest 原字节公开。helper SHA 是主机观察值，未下载完整可执行文件。本次不重分类 054cc 原失败，不将先前三个 fixture PASS 当作容量通过，也不证明后来的 930 候选准备或测试成功。旧 7fc 构建期 254 根因仍未确定。

## 原件与公开投影

完整 stdout 14,781 字节、stderr 82,410 字节已回收；原生终态 complete/durable，未截断、无自动重试。原件 bundle 为 283,526 字节/SHA `ee376eec24bf085eb6630fbc912bd0d34ce29e15471d01c38432fee6913734b2`。原 operator 私有 artifact 的同字节副本也已完整读回；该副本不是 Library 保存声明。

回收 SSH 255、deadline 等错误保留，未因此重启测试。日志只作声明的私有 home、目标、地址、邮箱和 nonce 替换后无损 gzip，不删行、警告或其余空白。公开 exit/witness/receipt 是派生表示；witness 的 exit SHA 仍指私有原件。投影与发布文件身份分别见 `ARTIFACT_IDENTITIES.json`、`ARTIFACT_MANIFEST.json`。
