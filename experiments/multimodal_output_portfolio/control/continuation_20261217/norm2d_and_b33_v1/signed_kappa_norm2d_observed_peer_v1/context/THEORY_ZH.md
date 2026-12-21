# 5-lane 等价归约与只读阶段观测

## 1. 独立身份与保留范围

本版任务为 ndu-full-theta-phase1-signed-kappa-norm2d-observed-v1。旧 signed-κ v1 正常科学退出码 1、INCOMPLETE_FIXED_MENU、25 个已保存 native norm、0 个实际端点保持不变。独立前缀接收成功不构成提案成功或不可行性证明。

实现变化只限已审阅的整数桶归约，加上只读阶段观察。旧五次 scatter 改为 (5,N) 的一次 dim=1 int64 scatter；正加数小于 2^37、任意桶部分和小于 2^57，所以成功完成时桶/Q/最小 dyadic σ 完全相同。完整证明及两 hunk 快照见 DEL a993de3522bf9b712fd7ced9a53e2632df15d451；peer DEL 968fcd30d2c15cd9be119fb97f7546b71e8f1a91。

| 源 | Bytes | Immutable Git blob |
|---|---:|---|
| signed_kappa_restoration.py | 43,360 | e4e26ebb2498bf8839db8e6d6c92059269591c31 |
| run_signed_kappa_restoration.py | 77,758 | 437d509f24305e894c3ca8e2935832ae36a74a27 |

两源已 normal create/fullfetch。完整差分为 CORE_DELTA 6a935cdd0331179adff0717e2bc68040d0a9ac80（7 hunks），DRIVER_DELTA e93cd5ba56225dc70e8bdf9f04aefbb8b1f4306a（11 hunks）。文本操作已逐字重建前后完整源码；没有 import/AST/compile 或科学执行。

## 2. 固定观测菜单

| 阶段 | 完整进入数 | 范围 |
|---|---:|---|
| admission | 1 | 原源码/输入/runtime 准入 |
| data_load | 1 | 原 train bank 和保存 anchors |
| native_admission | 1 | 原 48 VJP 身份消费接口 |
| proposal | 1 | 单轮完整提案 |
| norm | 56 | 8 fixtures +48 native 的 exact_square_sum |
| basis_row | 48 | 单行读取、mask/headroom、norm、σ、基底检查 |
| native_read | 96 | norm 与方向合成各 48 次原 reader |
| gram | 1 | 原 202 块完整 2304 项 GᵀB 与哈希 |
| model_build | 1 | 原 195 行/γ/行预条件 |
| finite_solver | 1 | 原 16×16×195 有限访问 |
| model_check | 1 | exact 与 upper-F64 RHS 原有检查 |
| direction_composition | 1 | 原 48 列 F64 顺序组合 |
| endpoint_freeze | 1 | 三个 F32 checkpoint 先全部冻结 |
| endpoint | 3 | 每 λ 装载、8 树、实际质量/分区/比较 |
| postimage | 1 | 原输入与已写科学产物回读 |

合计 214 个范围、428 个边界。固定容量 512，嵌套深度 ≤8、label ≤128 字符。完整正常状态要求 entered/closed/normal 三张计数表全部等于固定菜单；失败保存缺失、异常和未关闭范围，不补完成数。

## 3. 原始值与测量语义

每个 begin/end 只读 process_time、monotonic、getrusage(RUSAGE_SELF)，保留原始累计值。rusage 字段是 user/system CPU、minor/major faults、block input/output、voluntary/involuntary context switches、max RSS。没有现场计算利用率、等待原因、性能评分，也不按这些数值改控制、步长、候选或验收。

正常路径有 428 个边界快照，加构造原点与发布快照，共 430 次 observer getrusage、430 次 observer process_time、430 次 observer monotonic。它们不包含原 deadline 检查自身的读时钟。事件只保存在既有 PROGRESS_FINAL.json 的 phase_observations；RUNTIME.json 保存无 events 的摘要。无新增科学输出文件、模型调用、梯度或 codec 案例。观测 JSON 单独受 1 MiB 帽限制，原 8 MiB 单文件与 256 MiB 总输出帽不变。

Python 官方说明 process_time 反映进程 user+system CPU，不包括睡眠；monotonic 的绝对参考点未定义，仅同钟差值有意义。getrusage(RUSAGE_SELF) 包含当前进程各线程。原始三种读数按顺序读取，不是原子同步采样；不能把 CPU 两种读数当逐位相等。块 I/O 字段是操作计数，不是字节数或等待时间。Linux max RSS 字段按 KiB 标记，并非当前驻留内存。

官方来源：[time](https://docs.python.org/3.12/library/time.html#time.process_time)、[resource](https://docs.python.org/3.12/library/resource.html#resource.getrusage)、[Linux getrusage](https://man7.org/linux/man-pages/man2/getrusage.2.html)。

嵌套范围不得直接相加：proposal 包含 basis_row、native_read、norm、Gram 等子区间。将来可用完整 begin/end 原字作同钟差分，但本稿不执行该诊断，不预填阶段耗时。记录含观察器本身开销，不是隔离 microbenchmark。

## 4. 对科学运算的条件不干涉

观察器仅收到固定 phase 名与短 label，不接触或保存模型张量、Gram、系数、方向、payoff 或质量数组。它只维护自己的事件/嵌套/计数表。正常返回 None；所有科学原调用的参数、运算顺序和回值继续传递。

若记录与原预算检查均正常，则插入的 context 不改变原科学表达式；唯一算术实现差异是第 1 节已经证明等价的整数归约。原固定 σ 菜单、2304 新收缩、195 行、16×16 有限步骤、精确 L1 和两项 proxy 门、三 λ、真实原 96 κ/filter/文本/domain/F32 norm 门均不变。额外 Q≥Q0 仍只是诊断，不恢复成硬门。没有 heldout、新 VJP、目标臂或额外候选。

此结论不表示资源轨迹等价。时钟调用、事件存储、stack 临时存储和控制流包装可能改变何时到达原 wall/CPU/内存门。未证明实际耗时更短，也不保证完成。API 语义证明不是整个 backend 的实测一致性证明。

## 5. 异常与发布

ObservationSpan 的 __exit__ 总返回 False。科学代码已经抛出异常时，关闭观测若也失败，会标 recording_failed，并尽可能保存短异常类名；不得把原科学异常替换成观察器异常。没有原科学异常时，记录失败正常向外传播。内层异常可以在其所有正常可执行的外层边界留下 exception 标记。硬杀或资源耗尽仍可能使记录/发布不完整；不能保证有尾记录。

正常完成要求固定计数齐全、无打开范围、无记录错误。未达此条件，不能用正常科学结果填满菜单。主发布仍沿原 final reserve 处理 PROGRESS_FINAL、RUNTIME、RESULT 和完整 manifest；没有自动重启、补跑、放宽预算或把部分成功说成全量成功。

SOURCE、INPUT、PROCESS 必须以新身份完整绑定。原 source/helper/失败原件均不覆盖；ROOT 独占 stage、科学启动和远端 ref。作者只作文本构造、静态阅读、不可变 Git create/fullfetch 和允许的纯 metadata。

## 6. 原资源与未闭合事项

单核 CPU 0、100% quota、nice 15、1 GiB cgroup、swap 0、180 CPU/240 工作 wall/250 发布 wall/255 service 秒保持不变。5-lane stack 的一般上界仍为 33,084,920 B，原 parts 同时存活；不把它宣称为整个 backend 的全部内存增量。原 native 全字节/hash、2304 收缩、全部实际三端点与输出回读继续共用原预算。

ROOT 后续当前 CPU 样本不是旧作业的逐阶段记录，不能据它单独断定旧失败是 CPU 争用或 I/O。本版只为未来正常/失败结果增加可解释的原始观察。未执行的新程序没有实际性能、完整候选或共同可行点结论。

完整接收仍需要真实终态、所有文件/布局/源针、模型与 codec 数据、三个分配律、原 κ/filter、四保护块原字复制和自由词 F64→F32 更新关系。只有 metadata 观察齐全不足以验收这些科学对象。
