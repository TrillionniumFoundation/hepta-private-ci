# C32：同步回放的时钟、计数器窗口与相位采样覆盖候选

状态：**SOURCE_ONLY / HOLD_NO_GO**。本包是独立候选，0 次 Rust 编译、0 次测试运行、0 次格式执行、0 次原生业务回放；没有创建 Chain source/metadata 提交，没有移动任何 Git ref。私仓 blob 只保存不可变文本，不代表发布资格。

## 1. 固定来源与变更边界

基线为 Trillionnium-Chain 已提交 C30 metadata 节点 `720d318ed183b0fd8cc5da7d19731a9f8021a954`，tree `4c7ba23413d7ea9c34ee8df42dfaf093e2744e4f`。四个原有修改路径均已按该完整 ref 读取，返回 blob 与 SOURCE_PINS 一致。两个文件是新增文件。18 个新增测试方法来自源码枚举，不是通过数。

原 C31 的 32 路径及作业 `mac / 1a2ce18f20a-13a23-5e95` 保留原样。最后一次正式只读结果是 tunnel_client_not_seen，终态仍 UNKNOWN。没有重启、取消、推断其未执行，也没有把旧 C31 的测试数记给 C32。C31 完整 32 路径与本候选的重叠尚未逐文件重新核对，本包不宣称可直接无冲突叠加 C31。

| 路径尾部 | 候选作用 |
|---|---|
| src/ingress/history_import.rs | 声明 coverage 模块，导出新的可选包装类型 |
| history_import/observation.rs | 显式共享调用方 Instant epoch；另立 runtime 包装；3 个方法 |
| history_import/kernel_cpu_observation.rs | 原文本完整保留为前缀，只追加保存行的 coverage 读取；1 个方法 |
| history_import/sample_coverage.rs | 新的纯数据区间验证和五段分解；5 个方法 |
| tests/public_v3_from_zero.rs | 在原同步 parse/import 调用外增加一次观测；新 JSON namespace |
| tests/public_v3_from_zero/request_cost.rs | 进程计数器包围窗口、真实 OS 线程端点、严格 unknown；9 个方法 |

本候选保留原四边界 PhaseCost 文件、19 个 native phase 槽位、3 个选中相位 × 17 个任务的 51 区间/102 样本容量、原 cpu.stat reader、Host verifier、原期限及最终确认门。没有增加第二套边界回调、全局账本或服务进程。

## 2. 共同 epoch 必须来自实际调用方

原 harness 的 replay_started_ns 使用 traffic epoch；原 HistoryImportObserver 构造函数内部另取 Instant::now。二者都标成纳秒也不是同一坐标。新构造函数 `new_with_kernel_cpu_observation_at(epoch)` 接受原有 harness epoch，并在构造现场计算 observer_created_ns；它不把 replay_started_ns 当成 observer 的实际创建时刻。

原 new()/new_with_kernel_cpu_observation() 仍保留各自单一 observer epoch。旧 snapshot 字段集合不增加新的 clock/runtime 字段。使用新构造函数的调用，其 phase 数值改为共同 epoch 坐标，不能将这一变化说成旧数值不变。新 runtime wrapper 明示 caller_supplied_process_local_instant，external_clock_join_qualified=false。跨进程、跨主机或历史 JSON 的时钟拼接均未获资格。

未来 epoch、超过 u64 的时间转换不能记成 0。本候选 stamp 使用 checked_duration_since 和 checked conversion；相位已有逻辑保留缺失值。同步包围窗口的任何必需时间缺失会使计数器界返回 unknown。

## 3. 同步进程计数器窗口：能承诺什么

调用顺序为：线程端点 → before 进程计数器读数 → 目标开始 → 原 parse/import 恰一次 → 目标结束 → after 读数 → 线程端点。计数器复用 harness 原 process_cpu_ns()。闭包为 FnOnce，原 Ok/Err 原样返回；panic 不被转成成功报告。读数错误是诊断数据，不能替换业务错误或延长 deadline。

设目标窗口 [s,e]，before 实际计数器读取时刻在 [b0,b1]，after 在 [a0,a1]。只在 b0≤b1≤s≤e≤a0≤a1、所有时间/计数器存在、同一活进程同步调用栈与单调差分成立时，输出 process_cpu_counter_window_upper_bound_ns = P(after)−P(before)。对相同进程的单调累计计数器 P，其窗口增量满足 P(e)−P(s)≤该差分。

这是**内核已报告累计计数器语义下的包含窗口增量上界**。它可能含其他线程、无关并发工作和探针自身；没有把差分分摊给某请求。计数器的字段单位 ns 不证明物理纳秒精度，故 physical_cpu_upper_bound_ns 始终 None。若未来要声称物理 CPU 上界，必须另给两端分辨率/误差的已知界。

上界承诺只覆盖读数包围的同进程同步时间窗口；不覆盖子进程或目标结束后才运行的工作。同进程在窗口内执行的其他延后任务可能被累计计数器包含，因此字段写为 child_or_deferred_work_coverage_claimed=false，而非声称这些工作绝不在读数中。exact_request_cpu_ns 始终 None，business_acceptance_authority=false。

## 4. 真实线程端点与寿命范围

Rust ThreadId 是 Rust 线程实例身份，不是 OS TID。本候选保存实际 ThreadId 用于内存中的相等比较；Debug 文本仅供显示，不参与身份判断。同步 guard 含 Rc 的 PhantomData，使 guard 不可 Send/Sync，并检查末端进程与 Rust 线程仍相同。这是局部调用栈约束，不是工作归属证明。

Linux 端点读取 `/proc/thread-self` 的 PID/task/TID，校验 PID 等于当前进程；读取有 4097 字节上限的 `/proc/thread-self/stat`，按最后一个 `) ` 处理 comm 内括号，核验首字段 TID，解析字段 22 starttime ticks；另保留 PID namespace 的 device/inode。非 Linux 或读取/解析失败保留结构化错误，不用 Rust ThreadId 假充 OS TID。有限长读取和严格整数转换不等于 proc 身份认证器。

两端 TID/starttime/namespace/实际 Rust ThreadId 相同，只标 matching_endpoints_only。它不排除期间离开再返回同一 cgroup，不证明没有其他线程、异步派生或子进程，也不证明真实调度轨迹。continuous_tid_or_cgroup_residency_proven 永远 false。两端 Linux 身份不可得不必抹掉独立可成立的同进程累计窗口界，但精确请求归属始终 unknown。

## 5. 内部相位采样的尾段不能藏掉

原 PhaseRecorder 在开始相位墙钟之后调用 before sampler，并在 after sampler 返回后才取相位结束墙钟。因此原两次读数处在相位内部。不能将外侧包围窗口的上界论证套到这些内侧采样。

对原生相位 [s,e] 与内部读数 [b0,b1]、[a0,a1]，coverage 组件要求 s≤b0≤b1≤a0≤a1≤e，并逐项验证 native、before、after 三份 wall 与端点差相等。它也要求原动作完整及原采样验证成立；缺失、倒序、墙钟不符、原样本未获资格均输出 Unknown，所有数值字段为 None。

合法窗口的五段为 [b0−s, b1−b0, a0−b1, a1−a0, e−a1]，总和恰为 e−s。最后一段 tail 是 after 读数返回以后仍在相位内的工作。实际读取点只知道位于 bracket 内，故可能未覆盖的前沿为 b1−s、后沿为 e−a0；两计数器读取点之间的时间分离界为 [a0−b1, a1−b0]。这些都是报告时钟坐标中的几何量，不是 CPU 份额。

外层 prefix/tail 恰为 0 但任一 reader bracket 有宽度，仍标 Partial。只有 b0=b1=s 且 a0=a1=e 才标 ReportedClockEdgesCoincide；同值仍不证明物理同时，qualification 依旧 false，cause=Unknown，exact_request_cpu_ns=None。

adapter 只读取现有固定 slot 中保存的 before/after，保留原 qualified_delta 检查，不重复 OS 或 parent 采样。snapshot 与记录若并发不一致、try_lock 失败或计数不符，另存 snapshot_errors。这个报告没有增加原边界回调，也不提升旧 kernel_cpu_observation 的资格。

## 6. 未闭合的资格与下一步

这六份 Rust 文本尚未经过编译器、Ruff/Rustfmt、Clippy 或实际运行。AGENTS 要求在真实 checkout 编辑/构建/提交前执行 project-preflight，并对实际 source commit 做完整来源续接。当前文件位于隔离研究候选目录，不是已合格的 Chain 工作树；没有运行 preflight，不声称违反当前版本化来源守卫也能发布。应先恢复并核对原 C31 状态，再按真实父节点和路径重叠决定后续来源版本，不能猜测 C31 未执行。

后续有限测试只限新增的普通时间/解析/计数器边界方法。需要先核对 Cargo test target；不能执行整套 from-zero/密码分析/攻击或困难性研究 runner 来获得绿灯。若完整发布资格要求越出允许范围，该资格保持未完成，不削弱门。

新增方法对实际回放接线的 ABI、serde 行为、Linux proc 格式与跨平台配置仍需正式编译和选定功能测试。日志 I/O 和计数器读数有开销：原 replay wall/thread CPU 可能变大，旧观测数值不能追认新源；保留原 deadline 意味着新增开销可能导致原业务门拒绝，不能事后延长窗口。

即使未来 18 个方法全部通过，也仅证明所覆盖边界行为。它不证明请求精确 CPU、持续 cgroup 归属、全局资源公平、模型收益、独立 operator、生产激活或任何密码资格。本轮没有执行新的测量，因此没有新的性能数值或归属实证。

## 7. 依据

- 固定源码目录与 blob：本包 SOURCE_PINS.json；R3 来源目录原件 Git blob `61e2a12f4c839812572faad3e76e67a36f71bc4e`，基线固定 720d，runtime_patch_applied=false。
- 原 C31 状态原件：R3 FINAL_CHAIN_STATUS.json，Git blob `452621ff517bb0e783757d25eb07ec8dc50b91c3`；不能把该历史记录当成 C32 执行回执。
- Rust 官方 ThreadId 文档：https://doc.rust-lang.org/std/thread/struct.ThreadId.html 。Rust 线程标识不与平台线程标识直接对应。
- Linux clock_gettime 文档：https://man7.org/linux/man-pages/man3/clock_gettime.3.html 。Process CPU clock 累计本进程所有线程的 CPU；时钟分辨率与字段单位不同。
- Linux proc 文档：https://docs.kernel.org/filesystems/proc.html 。本候选只读取有限端点信息，未把两次快照提升为全程调度证据。

本轮新增源码中没有攻击、查询复杂度、困难性或密码算法研究。既有大 harness 的非目标部分只作为固定完整源文本保留；不分析其算法、不执行它。
