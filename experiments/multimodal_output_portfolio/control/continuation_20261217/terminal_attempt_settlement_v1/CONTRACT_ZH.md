# Terminal-table attempt settlement V1：实现合同与待执行回归
基线 f2db14d04e31a842105cc7ae7454cdf804333b4f。新版本只给既有 TrainTerminalTableV2 包裹真实 attempt 事实；原 V2/旧训练入口保持可用且没有自动迁移。本补丁未编译、未运行。

## 1. 实际消费者与权限
Bootstrap 新 opt-in 方法接收 host 已合法打开的两个不同、独占 regular File；不接路径、caller cost、预训练 artifact 或新签名者。
attachment 先走原 require_identity，scope 绑定真实 agent 与 workspace。原同 learning Arc、LedgerWriter Mutex、Memory grant、Evaluator freeze、Generator relation、resident base/current registry、generation/full-mean mask 和控制检查均保留。
TrainTerminalTableSettledV1 由正常队列进入同一 owner；原真实 train_terminal_table_update_v2 被调用一次。ReadTerminalAttemptV1 只读历史；只有内部 owner 能写 start/final。
历史/成本数据不授予 Memory、publication、选择、执行或 NDU improvement 权限。读回从不交出 candidate；成功 live candidate 仍须原 publication/load/current-use 检查。
按 ID 复交即查询原历史，即使新请求体不同；不声称请求等价，也不将历史成功解释成本次新请求成功。调用者应保存 ID 与 scope 的原请求。
未入队或 admission 不就绪沿原 Busy/NotReady/Closed；不假造训练 attempt。Closed 本身仍不能证明未执行。

## 2. Durable 状态机
CreateEmpty 只接两个空文件；RecoverReadOnly 要求两个历史文件和原 header 存在。历史缺失不得改用 CreateEmpty、换路径或清空同 witness。
host 保全原 journal 与独立 witness 的文件身份/权限/共同 scope；文件或 hash 不是任意进程的授权。攻击者同时替换两份历史超出本格式可证明范围。
start 原字帧先同步 journal，再调用原 FileAnchorWitnessStore 严格递增 CAS，确认后才进入真实 fit。
final 在 runtime.run 原最后 admission 检查之后、oneshot send 之前生成；原错误、完成前缀、两次进程观测窗口来自实际 attempt。
final 的 journal 和 witness 均确认才返回 settled reply；出版失败活回复同时保留原失败/work和存储失败，原成功 candidate 被销毁。
panic/强杀可只剩 start，读回 started_outcome_unknown；不补零、不退款、不自动续训。
完整 final 缺 witness 时只报 final_unacknowledged，不自动 CAS。可解析且有界的部分尾帧保留原字、不截尾；此时未见 ID 报 history_unknown，不能推出未执行。非法完整长度字段、完整坏 JSON/链等仍直接 open 拒绝，不承诺所有损坏均可查询。
完整已 witness 历史未见 ID 可报 not_started；RecoverReadOnly 仍禁止所有新写和 fit。恢复没有新训练、修复、签名或作用域迁移。
本阶段恢复模式永久只读；宿主另行生命周期决策才能开始明确的新存储版本，不是自动重试服务。

## 3. 格式、资源与成本口径
每 store 最多 8 attempts / 16 records；每帧 1 MiB、journal 16 MiB；start 预留最大 final 字节和第二 witness 槽，pending attempt 阻止新 ID。
record 是版本化 JSON 原字与 header/前 anchor/sequence 的 SHA256 链；先限外层长度再 parse。完整错误/请求 Debug 文本各限 65,536 B，超限 fail closed，不截断后假称完整。
Debug 描述仅为本版本实际请求诊断，不是跨 Rust 版本 canonical wire，也不能恢复 WorkControl 的 Instant/cancellation。旧 control 原样执行，持久化耗时不延长 deadline。
cached_base_before_current_validation 是实际 resident 缓存承诺，不代替随后 current base 检查；成功 final 另存真实 artifact/binding/source digest。
完成 sample/cell units 是结构工作；required_units 溢出仍 None。elapsed 保留整数纳秒字符串，旧 peak_working_bytes=None 不变。
process 保存原 /proc/self/status 原字 hex/digest、PID、报告字节数、前后 error；basis 仍 linux-proc-self-status-reported-process-hwm.v2。
这是含历史/并发的 OS 近似全进程高水位，不是 fit-exclusive working set 或物理上界；不用 HWM 差值填旧 working bytes。
普通 final 的 fit_work=None 表示没进入 fit，不表示预检查/Memory/ledger I/O/观测/排队/结算零成本。没有 final 时 fit entry 本身未知。
complete_cost_accounting=false、settlement_io_cost=null、cost_authorization=false 固定；没有构造累计收费、预算退款或完整 CellUpdate 成本。
只同步写元数据，无新线程/模型/网络；文件锁持有整个 owner 生命周期，原 LedgerWriter guard 仍不跨 await。外部监督/磁盘故障处理仍属宿主。
final 描述原最后 admission 切点的事实；它仍只是 proposal，不替代未来 publication/use 的当前权限重验。

## 4. 待执行必要回归
正常工程门须编译真实 Agentd crate；本交付无候选执行/AST/模型/测试，不能把计划当 PASS。
新增六个 Unix 存储测试（非 Unix 不编入这六叶）：final 只读恢复；start 缺 final；两字节尾保留及 absent-ID unknown；缺失已 witness 历史/错误 scope；完整未见证 final；八 attempts 容量/预留。
存储 payload 明确是人工 storage-only 数据，不充当训练观测。未见证情景只在独占 fixture 中构造明确崩溃窗口，不在生产回滚 witness。
新增一个 Unix native 测试复用完整签名 sink→bound fit→真实 publication→load 链及 Fleet/Memory/owner；原完整链测试保留所有原断言与路径。
新分支真实提交：正常下一代训练；同 ID 不同 request 只读；预取消；minimum_samples=2 的失败；每次读回；停止原 owner 后同原文件/原 trust 与当前 clock 恢复只读。
Linux 应观察成功 (2 sample,2 cell)、不足样本失败 (2,0)、取消未进入 fit，原错误包含 InsufficientCellSamples。Unix 非 Linux 沿原 memory-unobserved 拒绝，不冒称覆盖 Linux 部分 fit；非 Unix 附加 attempt 文件被实现直接拒绝，不列为这些 Unix 实现测试的平台。
只读恢复使用正常重建 owner、同 learning Arc/source scope；原 artifact 文件、签名 trust/lease 复开，不创建替代空 publication 历史；当前 clock 不延长旧 lease。
测试应核原 learning snapshot 未追加伪 CreditBatch、恢复前后 journal/witness 字节不变、重复 ID 不返新 candidate。
未增加概率竞态测试去声称覆盖所有 admission 竞争；准确 final-admission→settle→send 顺序由源审及正常工程门核验。

## 5. 剩余范围
旧 Train/TrainBound/TrainBoundObserved/TrainBoundProcessObservedV2/TrainTerminalTableV2 没有统一迁移；生产宿主须选择新方法并提供原独立文件，不能写“所有训练已有 durable settlement”。
异常强杀可能没有完整末帧，实际 CPU、排队、I/O、allocator 与净收益仍未知；保留 unknown，不伪造 0。
这是 terminal mean-table 真实消费者的持久事实接线，不是 SparseConfig、反向传播替代、全局 NDU 最优或自然任务改进。
