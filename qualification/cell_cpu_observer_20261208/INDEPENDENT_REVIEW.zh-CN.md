# C4 独立静态复核

复核者为并行审计的 seven_cell_audit 分工，依据父任务已完成的冻结源码、native 原件与
最终格式化源码。未重新编译、未执行任何新模型/测试，也未修改五份产品/测试源码。
基底为 C1 `c54a7787103a01af897c686005d5b313951b710d`。

## 结论

在本 profile 声明的范围内，未发现阻止本次草稿出版的行为变化或实现缺口。
这项结论限于局部 CPU 观测实现和已冻结的 5 项验收，不能推出普通 daemon 装配、
完整 owner 准入、资源 envelope 资格或端到端学习收益已经完成。

## 逐项核对

| 核对点 | 实际源码关系与判断 |
|---|---|
| runtime 身份 | `cell_cpu_host.rs` 对真实 `/proc/self/exe` 做有界摘要，并将明确的测量 profile 绑定进 runtime digest。前后 metadata 检查提供本地一致性检查，未被解释为完整软件栈或硬件远程证明。 |
| 进程 epoch | boot digest、PID、`/proc/self/stat` 的 start_ticks 进入计数器 epoch。解析从进程名右括号后开始，field 22 的索引对应正确。observer 在 begin/finish 同时检查当前 PID 与 counter epoch。 |
| RSS | 保留实际 `Rss:` 字段、body digest 和读取时间；按 kB×1024 转换且有溢出检查。`max(before, after)` 只是两点最大值，既不是峰值也不能按模型归因。 |
| 计数窗口 | 原 port 先验证请求，再 `begin`，然后实际 `artifact.evaluate`，最后 `finish`。两个 snapshot 确实包围该 evaluate；输出构造和 owner 不在窗口内。时间读数另包住 snapshot 自身，不能直接当纯 kernel。 |
| allocator forwarding | 应用级 integration binary 原样转交 System 的 pointer/layout/new_size；仅成功调用累加请求量。dealloc 不减累计计数；realloc 记 new_size 的语义与 profile 一致。 |
| hook 重入与溢出 | 计数 hook 只用数值转换、checked_add 与原子操作，没有日志、分配、锁或 panic。累计数饱和且有永久 overflow 标志；snapshot 同时检查标志和饱和值。它是受信任的实装，不认证任意 trait 实现。 |
| 请求与失败 | 完整请求相等检查、重叠标记、counter 身份/倒退/溢出拒绝均保留。已开始采样或已建立窗口后的错误不会以 0 成功返回；已知 raw 值仍可读。 |
| 普通 authority | readback 只是内存中的最近一条诊断；没有第二份 ledger、原 journal 写 token、FinalUse grant 或模型采用权限。 |
| 数值边界 | 原 diagonal Q24 算法没有改动；8Q×8Q 的 64Q 结果在既有 port 被拒绝，测量成功与输出成功分开记录。 |
| 生产资源解释 | fixture 16 KB envelope 没有资格化，且实际进程 RSS 约 10.8 MB。原 decide_cell 在通过前序后会保持 Abstain，仍可产生 proposal/cost；不是加载前必然报错。本轮没有执行该完整链。 |

## 所测源码与 final 源码

完整比较了冻结 `candidate/`、远端 `format-v1/as-tested/`、`after-fix/` 与 `final/`。
lib.rs 的新增导出保持不变；host 新增三处 `/*limit*/` 参数注释。
其余变化是原 formatter 的换行/逗号和两个 `json!` 日志闭包的等价块格式。
没有改变参数、数值运算、分支判断、failure/poison 逻辑或调用顺序。

辅助 token 比较忽略注释、空白和逗号，仅用于定位差异，不作为 Rust 语义等价证明。
它将换行前的 `.0.` 字段访问误分为 `0.` token，人工已按完整 diff 核对；
两个日志闭包增加块仍以原 `json!` 表达式为返回值。原精确差异与工具日志都保留。

## 证据可支持什么

5/5 原真实 crate integration tests、7 次实际 Q24、2 次成功模型输出、11 条 measurement
与 21/21 计数器/RSS 采样相互一致。4 次晚期故障不抹掉已经执行算术的事实；
直接 observer 的配对负例也没有被算成模型调用。两次正常 forward 是 4/2µs，
whole-port 是 307/172µs，allocation window 是 7/3µs；每个数字保留自己的时间范围。

两次正常窗口申请量都是 280B，来自实际计数差，而不是按输入维数估算。
二者没有覆盖整个函数的堆内存，更不支持跨线程/FFI/native encoder 的资源界。
两份正常 RSS 投影为 10,809,344 与 10,825,728B，不能据此作分配归因或峰值推断。
没有 p95/p99 或统计泛化结论，也没有新增独立任务样本。

## 一手参照及版本边界

[Linux proc 文档](https://docs.kernel.org/filesystems/proc.html)描述 smaps_rollup 汇总进程
mapping 统计；本复核据此核实字段解释，没有把采样当 high-water mark。
[Rust GlobalAlloc 官方文档](https://doc.rust-lang.org/std/alloc/trait.GlobalAlloc.html)要求
正确转交分配/释放契约，禁止 allocator unwind，并提醒优化器可移除分配与 hook 重入风险。
浏览时文档站为 1.100.1；实际编译与行为证据固定为 Rust 1.96.0。未将文档站版本冒充实测工具链。

源码身份、完整命令、原 ELF 和逐成员 SHA 才是本轮实际实现证据。
这份复核不是对恶意宿主、内核或任意外部计数器的安全证明。
