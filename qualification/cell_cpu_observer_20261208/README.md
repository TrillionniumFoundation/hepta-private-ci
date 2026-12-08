# C4：明确测量范围的真实 CPU readout observer

本补丁把现有 `CellReadoutHostObserverV1` 的 fixture 数值替换为可显式使用的 Linux
观测实现：读取当前 executable 身份、实际 RSS，以及应用拥有的 Rust 分配计数器。
它保留原 Q24 port、数值 kernel 和 owner，只在一个新 runtime profile 下解释观测字段。
基底是 C1 #8220 `c54a7787103a01af897c686005d5b313951b710d`，
完整 `codex-rs` tree 为 `ac56ef43eee0d787d55b220da69555accb68164f`。

**实际 native 验证为 5/5，通过 7 次 Q24 计算，其中 2 次返回成功模型输出。**
另外 4 次在实际计算之后由计数器故障拒绝，1 次由原 port 的 8Q 输出界拒绝。
11 条诊断 measurement、21 次计数器采样和 21 次 RSS 读取包括直接 observer 的负例，
不是 11 次模型成功或 21 个独立实验。没有新 encoder、训练、任务族或行为重跑。

## 新增接口

`LinuxCpuReadoutHostV1::probe()` 对当前 `/proc/self/exe` 做有界 SHA256 读取，
将 executable digest 与明确的 measurement profile 绑定成 runtime identity。
device identity 是 Linux boot 与架构的逻辑身份，counter epoch 另绑定 PID 和启动 ticks。
这不是硬件证明，也不覆盖所有动态库、内核或编译来源。

`LinuxCpuReadoutObserverV1::new(host, definition, counter)` 检查完整 CellDefinition 的
semantic digest、runtime/device/quantization 与实际 host profile 的一致性。
`CpuAllocationCounterV1` 是应用持有的受信任观测接口；实际 `GlobalAlloc` 只安装在
本次 integration binary，生产 library 的 `#![forbid(unsafe_code)]` 未改动。
宿主必须提供满足契约的计数器，不能把任意实现视作独立认证。

`begin/finish` 将完整请求配对，检测重叠、请求替换、进程/epoch 不一致、计数倒退、
溢出和观测不可用。已开始采样或已建立窗口的失败会关闭该 observer，保留已知原观察；
未知值仍为 `Result`/`Option`。`CpuReadoutReadbackV1` 只保留最近一次内存诊断记录，
不是 ledger、receipt 签发器或 recovery authority。

## 每个数值究竟测了什么

| 字段 | 本 profile 的含义 | 不包含或不能推出的结论 |
|---|---|---|
| `resident_bytes` | 窗口前后两次实际 `smaps_rollup` RSS 的较大值 | 不是窗口峰值，不是单模型独占内存，也不是跨进程总量。 |
| `transient_allocation_bytes` | 两次 counter snapshot 之间成功 Rust `alloc`/`alloc_zeroed` 的请求 size，加成功 `realloc` 的 new_size | 不是瞬时存活量；不含 stack、预分配/借用、FFI/mmap、allocator overhead。其他线程在窗口内的 Rust 申请会混入。 |
| `allocation_window_micros` | 包住 counter snapshots 的计时区间，包含该区间中的原 `artifact.evaluate` 与 observer 小量簿记 | 不等于纯 kernel，也不含两次 RSS 读取或完整 port。 |
| 原 `runtime_receipt.latency_micros` | 原 port 单独计量的 `artifact.evaluate` 时间 | 不含 observer begin/finish、输出构造或 owner 持久化。 |
| `whole_port_call_micros` | 本次测试包住完整 `ModelPort::execute` 的墙钟观察 | 不含模型冷载、host probe、外部 worker/owner、授权或完整 tick。 |
| `queue_age_micros=0` | 这个同步 observer 本身没有内部队列 | 不会消除外部 scheduler/worker 的等待时间。 |

分配窗口从 `begin` 最后的 counter snapshot 到 `finish` 最初的 counter snapshot。
request/feature digest 校验、request clone、RSS-before 都在它之前；RSS-after、
runtime tuple 构造、drive clone、output digest 与输出校验在它之后。
因此不能把窗口中的 280 字节写成完整调用的内存成本。

Linux 文档将 `smaps_rollup` 定义为进程所有 mapping 的统计汇总；两次读取仍只是两次采样。
Rust 的 GlobalAlloc 契约要求保持原指针/layout 规则、禁止 unwind，并提醒优化器可消除
不必要的分配。这里观察实际 hook 调用，不从源码 `Vec` 数量反推分配必然发生。
一手依据见 [Linux proc 文档](https://docs.kernel.org/filesystems/proc.html) 与
[Rust GlobalAlloc 文档](https://doc.rust-lang.org/std/alloc/trait.GlobalAlloc.html)。

## 原始两次成功观察

两次输入均为 `[Q, -Q, Q/2, 2Q, -Q]`，实际权重为
`[Q/2, -Q/2, Q, 0, Q/4]`，`Q=2^24`。
原重建输出为 `[Q/2, Q/2, Q/2, 0, -Q/4]`，drive 保留输入。

| 调用 | forward（µs） | allocation window（µs） | 整个 execute（µs） | 窗口申请量（B） | RSS 两点最大值（B） |
|---|---:|---:|---:|---:|---:|
| measured-0 | 4 | 7 | 307 | 280 | 10,809,344 |
| measured-1 | 2 | 3 | 172 | 280 | 10,825,728 |

这里只有 2 个成功样本，不能推出 p95/p99、长期吞吐、部署资源预算或任务能力。
实际 RSS 也明显大于 fixture 的 16 KB resident envelope：本次直接调用 ModelPort，
没有声称已通过完整 CellOwner 的资源决策。若进入原 `decide_cell` 且通过前序步骤，
这个超限条件会保持 `Abstain`，仍可生成 proposal/cost；它不是加载前一律报错，
本轮也没有运行该链。fixture calibration 和资源 envelope 都没有经验资格，不能直接用于生产配置。

其余测量完整保留，包括成功的 observer 测量后被原 port 拒绝的 64Q 结果。
“measurement outcome 成功”与“模型输出成功”是两个不同事实。四个故障案例也明确保留
算术已经发生、实际 raw allocator snapshot 已取得的事实，没有把晚期拒绝改写成零计算。

## 冻结来源与实际验证

`PLAN.v1.json` 在编译之前冻结，SHA256 为
`0b61df0a99bec2c37cea4475f74b1acf19ad656664f1e28b2b8b6995d5697ff7`。
开始前逐一检查了完整 10,490 个 codex baseline blob 和 5 个原构建工具字节。
源码、编译日志、实际测试 ELF、原 command、JUnit 与所有测量均可追溯。

```text
just test -p codex-hepta-infer-worker-host --test cell_cpu_observer --test-threads 1 --retries 0 --success-output immediate
```

| 新用例 | 验证范围 |
|---|---|
| real_cpu_samples_match_two_calls_after_cold_load | 真实 host、冷解码 artifact、两个非平凡 Q24 输出、窗口计数及真实 RSS 对应。 |
| post_kernel_counter_faults_retain_actual_sampling_and_refuse_receipts | 实际计算后分别注入 unavailable、epoch、decrease、overflow，保留原采样且拒绝模型输出。 |
| runtime_device_and_quantization_mismatch_refuse_before_sampling | 三种 profile 不匹配在 counter/model 使用前拒绝。 |
| overlapping_and_wrong_request_windows_cannot_return_success | 重叠、错请求和两个窗口之间的非法 reset 被拒绝；这些路径不执行模型。 |
| numerical_range_rejection_still_finishes_real_measurement | 合法 8Q 权重和输入确实产生 64Q，原 port 保留 8Q 限制；finish 与测量照常完成。 |

原命令用时 18.940 秒，nextest 阶段 4.069 秒，零重试。
随后原 `just fix` 用时 9.195 秒，`just fmt` 0.129 秒，`just fmt --check` 0.101 秒，均 exit 0。
格式比较基线 `60db6df3ed96751cbf1cc9808e1422b842b315ba` 是本地完整比较 fixture，
不是上游 commit；上游身份来自上述精确 Git tree/blob 核验。
final diff 只有三处参数注释、布局/逗号及日志闭包的等价块格式；没有格式后行为测试。

实际测试 ELF 是 62,464,776 字节，SHA256
`314e5f5484353ff7b168f695be72f6636578b9437f4724f3ebacb824663e1cd9`，已独立复制封存。
本次测得的 runtime identity 绑定这个测试 binary；部署 executable 改变时必须重新建立
对应身份与资格，不能移植测试值。

## 原件与剩余边界

`SOURCE_MANIFEST.json` 记录 5 个最终源码与所测原源码的身份。
`VALIDATION.json` 分列计数、所有原始观察、命令、工具与审阅限制；
`INDEPENDENT_REVIEW.zh-CN.md` 记录没有重跑实验的独立静态复核；
`RESOURCE_SCOPE_REVIEW.zh-CN.md` 与 `SOURCE_IDENTITIES.json` 保留根节点对原资源决策/成本范围的只读复核。
`ORIGINALS_MANIFEST.json` 为归档每个相对路径普通文件提供大小与 SHA256。
归档保留完整依赖/source inventory、原 stdout/stderr/JUnit、冷冻计划、最终差异和只读取回错误。
由于完整原件超过默认 blob 上限，仅对该单一证据归档加入原仓库支持的精确路径例外，
并保留原 `check_blob_size.py` 的实际检查记录。

C4 没有训练、encoder 调用、FinalUse 签发、默认 Agentd 注册或 production adoption。
C2 的 artifact CURRENT/withdrawal、C3 的独立 issuer、普通 inference-control/owner 接线及
真实 calibration/资源 envelope 仍需按原边界组合和资格验证。局部真实观测补齐了一个
可用实现，不能替代这些条件，也不是七类必要性或 RSI 增益证据。
