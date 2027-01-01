# 在现有观测边界上补齐 request / TID / phase 关联

## 判断与本次已完成部分

固定审阅版本为 `720d318ed183b0fd8cc5da7d19731a9f8021a954`。完整来源、Git blob 与 URL 见 `SOURCES.json`。不需要新建一套请求追踪器、重写 History importer 或替换 Host 检查器：已有 request lifecycle、worker scope、19 个固定 phase、page/packet 归因、Host phase buckets 和 kernel boundary sidecar。主要缺口是实际 Linux TID、线程实例身份和可与外部 scheduler 记录对应的时钟绑定。

本次已经实现 **只读统计增强**，未修改任何运行时源码或原已审阅提取器：`analyze_existing_phase_edges.py` 读取两份原 CI ZIP，把同一 observer epoch 内的 phase 与 kernel sample 边界分成互不重叠的 wall 区间，保留 Host scope、worker entry/return、reserve sleeps 与持久化 substeps。缺失 TID 或 scheduler 数据明确留空。11 项读回控制测试实际通过；这不是原生性能实验或观测方案的 Rust 实现资格。

新读回定位了两处原父计数样本范围之外的明显尾部间隙：

| 原运行 | page / packet / phase | 最后 kernel sample 结束至 native phase 结束 |
|---|---|---:|
| enabled / pressure | page 0 / page scope / `cpu_wait` | **95,098,574 ns** |
| enabled / baseline | page 6 / packet 0 / `work` | **78,357,927 ns** |

第一处的完整 `cpu_wait` 为 494,145,794 ns；native reserve-attribution span 约 398.797 ms；kernel 最后 sample 在本地 epoch 的 400,988,973 ns 结束，但 native phase 到 496,087,547 ns 才结束。源码 `SubmitPhaseGuard::drop` 的顺序为 `boundary.end`、清理 active mask、获取结束时刻、记录 CPU 和 phase。现有数据能定位这个尾部，却不能区分它发生在采样收尾、调度延迟还是其他暂停。不能把 95 ms 直接标成 Host 读取成本或 quota throttling，更不能据此删掉检查。

这也说明只在原 `Slot::begin/end` 内再加两个计数器，仍不保证覆盖 phase 最后的全部 wall 时间。增强必须保留原 phase 边界和 sample bracket；完整调度分解需要能关联到这些边界的实际 TID 和 scheduler 事件。

## 1. 现有组件的复用位置

下列路径均相对 `trillionnium/crates/trnm-pon-node/`，只读检查没有涉及密码算法或其安全性。

| 文件 / 现有入口 | 已有能力 | 最小新增内容 |
|---|---|---|
| `src/ingress/public_v3/request_observation.rs`：`PublicRequestObserver`、`ConnectionObservation` | connection id、operation、body digest、排队、响应、关闭、计数丢失与失败状态 | 可选的真实 worker thread identity 引用；不改 wire bytes |
| 同文件：`TaskObservation::worker_scope`、`RequestWorkerObservation::drop` | worker entered/returned 时刻已经导出到 `cancellation`，内部检查实际 Rust `ThreadId` | 在同一 scope 绑定 OS TID；不另造入队或退出时刻 |
| 同文件：`PhaseRecorder`、`SubmitPhaseGuard`、`PhaseBoundaryObserver` | 固定 19 slot、single-entry、parent links、active mask、caller CPU、未知/失败处理 | 继续使用这组 phase；保留 native end 与 sample end 的尾部差值 |
| `src/ingress/history_import/observation.rs`：`HistoryImportObserver` | 单次调用、最多 16 packet、tip/after、page/packet、Host 调用与 owner-phase 分类 | 可选 invocation context、线程 registry 和按线程的 Host buckets |
| `src/ingress/history_import/kernel_cpu_observation.rs`：`KernelCpuSidecar::attach/bind`、`Slot::begin/end` | 已绑定原 native Host handle；3 类选择性 phase × 17 slots；51 interval / 102 sample 上限 | 将线程样本作为同一 sidecar 的可选伴随记录；复用原 parent sample，不重复读一套 parent counters |
| `src/ingress/history_import/attribution.rs`：`CpuWaitGuard`、epoch / persistence attribution | reserve attempts、预算拒绝、requested/actual sleeps、durable begin、SQLite substeps | 直接关联 invocation/packet；不能把 sleep 超额推断成某种调度原因 |
| `src/host_kernel_parent.rs`：`checked_parent`、`reader_for_observation`、`cpu_stat_for_observation` | 每次重新核对 boot、当前 parent、调用线程 membership、当前 limits；有界读取 parent counters | 保持原调用与新鲜检查；仅引用其 identity 与既有样本 |
| `tests/public_v3_from_zero.rs`：`signed_confirmation_phase_with_builder` | 原 epoch、绝对 `end`、History call index、回放开始/结束、最终确认阶段 | 为原逻辑附加本地 invocation key 与时钟 anchor |
| `tests/public_v3_from_zero/phase_cost.rs`：`PhaseCost` | 四个固定 setup/service/join/readback 边界，复用 harness 的 `process_cpu_ns` | 原四边界不变；另加有界 window cost bracket，不能继续调用旧 `.mark()` 塞入新边界，其计数断言会失败 |

**容易踩中的复用限制：**`TaskObservation::set_boundary_observer` 仅允许 local History task，且是 `OnceLock` 单次安装。它明确拒绝 network task 或第二个 sidecar。不能安装一次 kernel sidecar，再安装一个 TID sidecar，并忽略第二次返回的 `false`。优先在现有 `KernelCpuSidecar` / `Slot` 中增加可选伴随采样；或在第一次安装时组合两个内部观察分支，不能替换已安装对象。

## 2. 最小实现范围

### P0：已完成的无运行时改动读回

复用现有数据获得 phase 五段 wall partition、sample 区间未覆盖的 prefix/tail、reserve sleep 差值、真实 worker scope 与 Host bucket 完整性。新脚本不赋予任何 qualification，也不补造 OS TID。这一步已经落地，可作为后续修复的基准。

### P1：先补失败的独立 History 路径

最小生产候选范围是 History observer、现有 kernel sidecar、一个仅用于观测的 Linux thread reader，以及原确认 harness 的 context/clock 绑定。构造器例如 `HistoryImportObserver::new_with_runtime_observation(context)`；现有构造器输出保持不变。新增数据以 `runtime_attribution: Option<...>` 扩展，并使用独立 schema `pon-local-history-runtime-attribution-v1`，关闭时省略，沿用现有可选 sidecar 模式。

线程 reader 仅在已选 phase 边界采样，并给每个 reader call 保留开始/结束 bracket、错误与自身成本。每个 Host checkpoint 不再读取一次 `/proc/.../schedstat`，避免把 1000 余次检查膨胀为 1000 余次额外 filesystem probe。HostGuard 只在新线程第一次出现时登记身份，随后在有界线程/owner-phase bucket 中累计已有 call clocks。

针对这次失败，runtime 分支的最小选择是原 `cpu_wait / work / admission_prepare`，再加 **page scope 的 `history_epoch_close`**；其上限为 `17 × 3 + 1 = 52` 个 interval / 104 个样本。原 kernel 分支仍是 51 / 102，不增加 kernel parent 读取次数。新增 epoch-close 分支只存 runtime 的独立记录；不能拿原三元素 kernel slot 数组索引第四种 phase。owner TID 必须在实际 `HistoryImportObserver::enter` 处绑定，不能假定创建 observer 的线程就是随后执行 importer 的线程。

原 kernel 分支和新增线程分支分别记录 begin/end 成功与错误。一个可选线程样本失败，不能阻止原 kernel end sample，也不能改变 native 返回值、截止时间或错误优先级。不得用 `kernel_ok && thread_ok` 作为整个 callback 是否进入的标记，从而丢掉已开始的原 kernel interval。

### P2：确有需要时关联服务器 worker

在原 `worker_scope` / `RequestWorkerObservation::drop` 位置加相同 thread identity 引用，并保留现有 observer flag 与固定容量。它无需扩大 `set_boundary_observer` 对 network task 的权限。当前服务器 worker 的 entered/returned 时间已经存在；需要的是实际线程身份，不是另一套生命周期计时。

外部 scheduler trace 是另一个明确的可选诊断层，不在应用内自动打开、不提高权限、不改变 quota/priority。只有 P1 的 counter 仍无法解释目标间隙时才需要它。

## 3. 建议数据结构与身份范围

以下为设计接口，不是已编译的 Rust 补丁。

```text
ObservationLinkV1
  run_id, source_manifest_ref, clock_domain_id, invocation_seq
  origin = History { client_call_seq, history_call_index, tip, after }
         | Listener { listener_instance, connection_id }
  packet_index: optional

ThreadIdentityV1
  local_registration_seq, process_id, os_tid
  pid_namespace_identity: optional
  task_starttime_ticks: optional
  identity_state, read_error

RuntimePhaseSampleV1
  invocation_ref, packet_index, phase, thread_identity_ref
  sample_started_ns, sample_ended_ns
  scheduler_runtime_ns, scheduler_runqueue_wait_ns, scheduler_timeslices
  schedstats_enabled: observed / disabled / unknown
  original_parent_sample_ref, original_thread_cpu_scope_ref
  measurement_state, measurement_error, sample_cost

HostThreadBucketV1
  invocation_ref, thread_identity_ref, owner_phase_context
  calls_started, calls_completed, calls_unfinished
  measured_host_call_cpu_ns, measured_host_call_wall_ns
  unknown_clock_calls, overflow_or_capacity_failure
```

`run_id + invocation_seq` 由本地真实调用所有者分配，计数溢出只使观察不完整。History 的 `history_call_index` 复用原 harness 字段；tip/after 作为观察上下文，不创造新的验证许可。listener 的 `connection_id` 与客户端的本地 call sequence 属于不同身份域，不能因为序号接近就合并。现有 first-business body digest 的记录明确来自 hello claimed 阶段；若同一 digest 有多个连接，关联必须保留歧义，不做唯一请求或跨主机因果证明。

真实 Linux TID 可以沿用本仓库已经测试的 `/proc/thread-self` 解析方式；`ThreadCpuStamp` 的 Rust `ThreadId` 仍用于同线程 finish 检查。不能将 Rust `ThreadId` 的打印形式当作 Linux TID。需要对接外部 host tracer 时，再记录 PID namespace 身份及可用映射，避免容器内 TID 与 host TID 静默错配。线程身份缓存只适用于同一个仍存活的本地 Rust thread instance；绝不缓存 Host 授权、quota 值或 membership 成功 verdict。

Linux `/proc/.../schedstat` 提供 CPU runtime、runqueue 等待和 timeslice counter；需要保留 feature/enable 状态。`sched_schedstats` 可以关闭，读取失败或不可用不能退化成“等待为 0”。线程退出、重用、starttime 或 namespace 不匹配时，丢弃差值并记录原因。task starttime 是身份辅助量，不能把 tick 值当作单调纳秒。来源：[scheduler statistics](https://docs.kernel.org/scheduler/sched-stats.html)、[sched_schedstats](https://docs.kernel.org/admin-guide/sysctl/kernel.html#sched-schedstats)、[proc task identity](https://docs.kernel.org/filesystems/proc.html)、[proc stat](https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html)。

同一实际 Rust thread instance 内的本地 counter 差值，与外部 trace 身份匹配是两种资格。前者可依赖该 scope 的同线程检查和实际 TID；后者还需要 boot / namespace / 生命周期映射。辅助身份字段缺失时，不把本地差值自动提升成可以与任意 host trace 拼接的记录。

HostThreadBucket 的 phase 必须叫 `owner_phase_context`：当前 HostGuard 读取的是已打开的 native owner phase，其他工作线程的 callback 继承这个上下文，并不拥有该 phase 的完整 caller CPU 区间。新增 TID 不会自动把它变成每个 worker 自身的完整执行区间。

建议线程 registry 采用显式有限容量，例如每个 invocation 64 个线程槽。这个数字是观察容量，不是给运行时增加 worker 配额；溢出时保留已记录数据、增加 dropped/failure 计数、将 attribution completeness 置为 false。既有 16-packet 与 51-interval 限制不变；不在 request 热路径进行无限 vector/map 增长或同步写文件。

## 4. 时钟和 parent 采样边界

### 同进程关联

继续使用原 `Instant` 和原 `end = epoch + 4 s`。为 History observer 记录其自身 epoch 相对原 traffic epoch 的明确偏移；不要把 `replay_started_ns` 冒充 observer 创建时刻，创建发生在它之后。提供一个同进程 `MonotonicRunClock` 只用于做相对时间换算，不参与 deadline、credit、admission 或 consensus。

若需要跨进程 host trace，记录 `Instant-before / CLOCK_MONOTONIC / Instant-after` 的成对 anchor 与观测误差窗口，保存实际 trace clock 配置。不同 clock domain 没有可验证转换时，不把两个整数时间直接相减。ftrace 支持多种时钟；`mono` 和 `mono_raw` 也不是同一个假设。还要保留目标 kernel release、实际可用 events、各 CPU buffer 丢失/overrun 状态。来源：[ftrace clock / event documentation](https://docs.kernel.org/trace/ftrace.html)。

### 不把 counter delta 当成整个 native span

对于原 native 区间 `[s,e]`、before sample `[b0,b1]` 与 after sample `[a0,a1]`，先验证：

```text
s <= b0 <= b1 <= a0 <= a1 <= e
native_wall == e - s
```

可精确分解已记录的 wall 为 `b0-s`、`b1-b0`、`a0-b1`、`a1-a0`、`e-a1` 五段。两次 counter 的实际读取瞬间位于各自 bracket 内，分隔时间只能给出 `[a0-b1, a1-b0]`。原 parent delta 没有覆盖 `b0-s` 与 `e-a1`；新增脚本明确输出这两段。sample 和 native clock 缺失、倒序或不一致时不补 0、不截断负数、不宣称完整归因。

现有 `cpu.stat_for_observation` 通过原 native handle 的 observation reader 执行当前 parent 的 fresh 检查。继续复用它，不从任意路径打开第二个“预算 owner”。`cpu.stat` 是 group 范围；各 counter 的层级与调度类语义需根据实际目标 kernel 解释，不能将当前文档的新字段视作原 CI 内核已经支持。`cpu.stat.local`、PSI 等仅可作为明确可用时的附加诊断，不能代替现有固定 parent 验证。来源：[cgroup v2 CPU interfaces](https://docs.kernel.org/admin-guide/cgroup-v2.html)。

### 原始窗口成本只能按实际采样 bracket 报告

复用现有 `process_cpu_ns` 与 same-parent counter reader，保留旧 PhaseCost 的四个边界。新增独立、固定容量的 window-cost observation，记录实际 counter call 的开始/结束时刻与值。截止时刻的采样线程可能延迟运行；不能因为 timer 目标是 4 秒就声称 counter 恰在 4 秒采到。

若有完全位于原窗口外、分别在开始前与结束后的样本，可得到窗口成本上界；若有完全位于窗口内、分别接近开始和结束的样本，可得到下界。在 counter 单调、身份和范围相同的条件下：

```text
C(end_inside) - C(start_inside) <= original_window_cost
original_window_cost <= C(end_outside) - C(start_outside)
```

这里的 inside/outside 指整个读取 bracket 满足相应时间关系。缺任一端或 membership/identity 不可确认时，该界为 unknown。仍单列 setup、cleanup、记录开销；不能相加 nested Host、caller、whole-parent 和 whole-process CPU。完整物理成本还需要能耗、真实网络字节等另外的观测。

## 5. 可区分的假设与仍不能证明的事

| 假设 | 现有直接证据 | 最小新增帮助 | 不能推出 |
|---|---|---|---|
| 业务请求仍在服务器队列 | 原 challenge/grant/paid queue span 与 worker entry | 同一 `connection_id` 的 worker TID | 其他请求造成了该队列延迟的完整因果链 |
| 独立客户端等待原 CPU account credit | reserve budget refusals、睡眠次数和 requested/actual sleep | 同一 owner TID 的调度 counter / 事件 | sleep 超额全部等于 quota 限流 |
| native phase wall 包含 parent bandwidth throttling | 原绑定 parent 的 `nr_throttled` / `throttled_usec` delta | TID、真实调度时刻和可用的 kernel bandwidth 事件 | 把整个 group delta 分配给该请求或某一个线程 |
| caller 正在运行或在 runqueue 上等待 | 当前只有 caller CPU 总量，缺 OS TID | 可用时的同线程 schedstat 差值 | 未观测区间没有排队；所有 `wall - CPU` 都是磁盘 I/O |
| Host callback 主要发生在哪些真实线程 | 现有 owner-phase buckets | 有界 HostThreadBucket | 这些 Host span 等于各 worker 的完整 CPU 时间 |
| 延迟集中在 epoch/persistence 某个步骤 | 原 durable begin 与四个 admission persistence substeps | 同一 owner TID 关联 | SQLite wall span 自动等于 fsync 时长或物理 I/O 成本 |
| 计数器 sample 后仍出现较长暂停 | 本次读回的 95.099 ms / 78.358 ms tail | 绑定 phase owner TID 的完整 scheduler trace | 单凭短代码段推断一定是内核限流或观测器自身计算 |
| 最终 confirmation 本身变慢 | 两压力 lane 的 final confirmation stage 均为空 | 无需新增观测就能排除此种描述 | ACK、页面网络成功或部分 commit 已经构成确认 |

精确分开 runnable、running 与 blocked，需要完整、同 clock 的 scheduler 事件及其丢失状态。至少应根据目标内核实际提供的 `sched_switch`、wakeup 类事件建立状态区间；不能假定一个未提供的 throttle tracepoint 存在。即使得到线程 runqueue 延迟，也不能仅靠它区分 quota、普通竞争、虚拟机宿主暂停等原因。per-TID throttled time 在证据不足时继续为空。

## 6. 最小验证设计

这组测试验证的是拟议观测实现的边界，不等同于解决原性能目标。首先运行局部、确定性控制，不启动重复长压测。

1. **默认兼容。** 关闭新增 mode 时，旧 schema/序列化形状、wire 请求、响应和 native 行为保持原状；已选 kernel mode 的 existing samples 仍保留。
2. **一次原动作。** 用真实已有 wrapper fixture 或计数 closure 证明 action 只调用一次。新增 reader 返回错误、缺字段或 unknown 时，原 deadline、resource-check 顺序和原错误优先级不变。
3. **单 callback 与独立失败。** 第二次 `set_boundary_observer` 仍拒绝；TID branch 失败不会吞掉已经开始的 kernel end sample；kernel branch 失败也不能变成 qualification 成功。page `history_epoch_close` 只触发 runtime 分支，不触发不支持该 phase 的原 kernel end。
4. **线程身份。** 两个真实短生命周期线程得到不同本地实例；wrong-thread finish、TID 重用、starttime/namespace 改变、退出导致读取失败，都产生 unknown/mismatch，不能把两线程 counter 拼接成正收益或完整 CPU。
5. **调度数据可用性。** disabled、missing、畸形、超限、负值/倒退与零值区分；不修改 `sched_schedstats`、priority、quota 或 capability 来让用例通过。
6. **有界并发。** 多线程 Host callbacks 在同一 observer 下保持实际 call 数与每线程 bucket 数一致；容量耗尽、重复 phase、overflow、try-lock 失败均记录不完整，native 操作仍走原路径。bucket 继续标为 owner context，不冒充 worker 自身 phase。
7. **时钟与尾部。** 注入同一 phase 内的长 post-sample gap，五段和严格等于原 wall；没有 TID/scheduler 证据时 cause 保持 unknown。跨 clock、倒序、缺任一 bracket 端点时不计算伪精确差值。
8. **deadline 与清理。** 原动作成功但观测/cleanup 后跨过原截止时间，仍由已有 final fence 拒绝晚成功；不新增截止时间，不给 observer 重开 budget，不把部分 commit 改成 final confirmation。
9. **成本界。** 对单调 counter 的内/外样本验证上下界；延迟 endpoint sample 不变成精确 4 秒值；parent identity 或 membership 失败时拒绝相应成本结论。
10. **外部 trace 的不完整性。** 若启用该独立诊断层，错误 trace clock、namespace 不匹配、buffer loss、缺少起止状态应保留未分类区间，不用 `wall - CPU` 填补。

随后才在原固定 envelope 下做一次有明确假设的原生验证：同样的 16 worker、4 秒、parent、packet 序列、独立 verifier、完整 source before/after；同时报告新增观测开销。只有真实到达并按时完成最终 confirmation，才支持关闭原 `CONFIRMATION_TARGET`。本设计和本次只读统计不授予该结论。

## 7. 本次文件与复现

`existing_phase_edges.json` 是已有 ZIP 的派生读回，不是新 runtime receipt；`analyze_existing_phase_edges.py` 和 `test_existing_phase_edges.py` 是本次唯一新增可执行代码。它们不依赖旧 extractor 的导入或修改，也不接触冻结 V31 文件。

在该目录执行：

```bash
python analyze_existing_phase_edges.py --artifacts-root /path/to/original-artifacts --output existing_phase_edges.json
python -m unittest test_existing_phase_edges -v
```

新增统计显式保留 `os_tid: null`、`scheduler_runqueue_delta_ns: null` 和 `per_thread_throttled_ns: null`。原始 source identity、原业务确认失败和原 kernel qualification 均原样保留；新增报告自己的 qualification 始终为 false。
