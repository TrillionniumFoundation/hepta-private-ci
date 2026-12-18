# Native owner observed-fit consumer：第三阶段

## 固定身份与结论边界

源固定为 `6c3bc487a5636b656719f0a9b0f734b96e6f19d5` / tree `0509a6c3214e09ecad0536d9af552048f1aa1b1e`。候选尚未编译、运行、测试、lint/fmt，不继承独立 2bc2d45 numeric 门。
原来已经有真实 source→signed relation→fit→publish/load/use。本阶段把已发表的真实 fit 工作回执接进这个 native actor，新增 `TrainBoundObserved` 与 `TrainingAttempt`；不声称之前没有 learner。
本阶段不实现完整 `CellUpdatePortV1`。既有私有 candidate 保留实际 source/dataset/profile/generation/artifact 身份；neuron owner credit、parameter mask、frontier、bundle 更新批准仍未接通。

## 实际生产顺序

1. 真实配置的 native owner 接收原 dataset、profile、Generator 签名关系和 WorkControl。队列检查关系数量、新请求 action/dataset 长度；保留原队列容量与 Fleet/runtime admission。
2. 对进入队列前已建立的同一 control checkpoint，再正常读取 Memory Replay source。Memory await 不持有 learning writer。
3. 实际 `learning.with_writer` 中再次检查 native admission，取 fresh native millisecond clock，冻结真实成对 Decision/Outcome，并验证原 Generator 对每条 Decision↔Replay 的签名关系。
4. 直接调用私有 owner plan 的 `fit_observed_v3`。API 不接受 caller 的预训练 artifact、成本数字或批准布尔值。实际原 Result 和实际工作回执一起返回。
5. 成功后私有构造函数编码真实 artifact，保留完整 GeneratorAttested relation；再次核 ledger/source relation。编码或后续失败时仍保留实际 fit 工作。
6. 退出 writer 后调用现有 Memory + fresh-clock ledger 重验，再用原 control 最终 checkpoint。调用者必须检查 attempt 内部 Result，收到回包本身不等于 fit 成功。
7. actor 最终 admission 失败时销毁成功候选，以 `ObservedTrainingAdmissionChanged` 保存真实工作；已经产生的 fit Err 不被后发生的拒绝替换。旧 Append/Publication/Historical 恢复语义保持。

原 admission 恢复映射移到小模块；新分支之外逐 arm 保持原义。runtime 主文件 492→473 行；两个新非测试模块 115/93 行。没有去掉 cfg(test)、改 DENY_ALL、创建 signer/trust root 或公开私有构造字段。

## 成本与授权口径

- fit_work=None：未进入 fit，例如取消、source、relation、freeze 拒绝；不是零成本或可退还 credit 的证明。
- fit_work=Some：同一次真实 fit 的不可由 caller 构造回执，保留 dataset/artifact ID/generation、required units 与真实 completed samples/cells。
- N+S×A 是原循环结构单位，不是 source I/O、签名、分配、hash、encoding 或 CPU 指令总量。max_operations 是每次 fit 上限，不是复用 control 后的跨调用累计扣额。
- elapsed 只含 Bellman fit 入口到原 Result 被捕获的 monotonic 区间；不含队列、Memory、freeze、外部签名、encoding、末端重验。不能当 whole-request 或 CPU 时间。
- 同一 deadline 继续流逝、不重建 control。checkpoint 是协作检查，两点之间或 I/O await 没有强制抢占；只在实际返回点许可候选返回。
- memory 仍是 None，`require_cell_update_memory()` 明确拒绝。旧 maximum_working_bytes/peak_working_bytes 未被改义，也没有填 0、Vec 长度、RSS 差值或 /proc 值放行。
- 普通 Result 错误保留；panic、allocator abort、强杀、response channel 丢失不在此内。attempt 非耐久账本记录，丢回复不能重建不存在的持久化成本记录。
- 目标仍是既有 terminal profile 的观测单位值，不冒称 Outcome.value 是全局扣费净效用或多模态生成收益。

## 必要原生集成验收（尚未执行）

沿用已有 `native_original_sink_to_bound_training_publication_load_and_current_use` 的实际 Fleet、Memory grant、durable ledger 与真实 fixture 签名。新独立 test 文件的 helper 在同一 fixture 发出五个真实请求：
1. 成功：整 artifact 与旧 TrainBound 相等，source-use identity 相同、DENY_ALL；required=4，完成(2,2)，dataset/artifact/generation 与 elapsed 向上取整及 memory 拒绝均检查。
2. budget=3：原 OperationBudgetExceeded，实际 fit admission 工作(0,0)，没有候选。
3. 预先取消：原 Cancelled、fit_work=None，不伪装为进入 fit 后测得零。
4. 每动作 minimum=2：实际 sample loop 完成后原 InsufficientCellSamples，工作(2,0)。
5. 去掉一条真实签名关系：剩余数量仍可入队列，完整关系验证在 fit 前拒绝，work=None。
每次比较完整 ledger snapshot。以真实成功/失败 attempt 直接调用实际 post-admission 转换，核成功候选被销毁、先前 Err 与工作保留；这不是活体 Fleet 竞态试验。
原测试继续完成 publication、load/current use 和 source revocation 等已有断言。本次是扩展一个既有 test leaf，不能称五个独立测试。
实际候选发布后应正常 `just test --locked -p codex-hepta-agentd`；必要时编译核 infer-worker-host 的 enum 消费兼容。成功后 scoped `just fix -p codex-hepta-agentd`、`just fmt --base 6c3bc487a5636b656719f0a9b0f734b96e6f19d5`，保存真实 patch，后处理内容不得冒称 pre-fix 测试源。
根 AGENTS 已读，codex-rs / hepta-agentd / src 的嵌套 AGENTS 正常固定源读取均 404。Agentd 无 pretty_assertions dev dependency，因此沿原 fixture assert_eq，不为这个偏好新增依赖/改 Cargo.lock。

## 下一可实装的 V2

OS 观测成本应另设带 basis/version 的类型，例如 LinuxProcStatusVmPeak，保存真实 PID/启动身份、前后原读数/时间与缺测原因；预算名为“最大可接受 OS-reported whole-process peak”，与旧 working-bytes 并列而非替代。
whole-process 观测包含 baseline、此前峰值和并发任务；不能把 RSS(after)−RSS(before) 当 fit allocation。官方 proc_pid_status(5) 明示 VmRSS/VmHWM 不准确，Linux v6.12 的实际 VmPeak 也是独立快照，不承诺本 fit 严格物理上界。观测超阈拒绝不等于 OS 已强制限额。
真正 OS 上限需正常受信的独立 Rust fit worker/supervisor，保留 MemoryMax/cgroup/进程身份与成功失败原件；当前尚无已可调用通道，不虚构它存在。
完整 CellUpdate 还要 owner 生成的版本化 binding：实际 cell definition/base bundle/generation/frontier、dataset、credit、真实 trainable parameter map、成本 basis 和 candidate digest。Ledger witness frontier 不自动等于 neuron CellStateOwner frontier，HEPTTB01 artifact 不自动是 SparseConfig 参数 bundle。
本次已写的是实际 native consumer；上面的 V2/credit/mask bridge 仍是下一阶段，不将 B1 全部标闭。

## 静态状态

仅隔离文件、精确文本差分与 hash，允许 Git blob/readback。没有 H/ref/AST/import/编译/tests/science。实际编译、lint/fmt 后字节及未模拟的并发失效情形等待正常工程原件。
