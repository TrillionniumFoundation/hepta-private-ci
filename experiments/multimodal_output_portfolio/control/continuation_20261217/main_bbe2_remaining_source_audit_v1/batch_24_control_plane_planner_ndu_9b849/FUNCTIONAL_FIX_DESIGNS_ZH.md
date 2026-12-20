# Batch24：两项最小普通功能修复设计

两项均来自固定 9b849 源的全文静态审阅。没有运行复现、修改原件、生成或应用生产补丁。设计保持已有 admission、当前 owner、撤销及 UNKNOWN 门槛；是否进入 ROOT 的生产修复队列应按实际消费者与平台验证决定。

## F24-01：旧文件后端的锁生命周期不覆盖普通冷恢复

### 精确范围与证据

`planner_journal_store.rs` 157–253 行的 FilePlannerJournalStoreV1 在写入路径取得 FileLockGuard；546–577 行的 guard 以 create_new 创建独立标记，仅由 Drop 删除。已存在标记被解释为 Busy。`control_runtime_publication.rs` 319–378 行以及 691–716 行采用相同模式。若拥有标记的进程在 Drop 前正常故障退出，文件系统中的标记不随 OS 文件句柄自动解除；下次实例仍看到 AlreadyExists，源码未提供普通恢复机制。这是持久化可用性边界的直接源码结论，不是本批观测到的生产事故。

这里不能把所有 planner 路径一概而论。`planner_store_fs.rs` 已使用保留 File 的 OS 文件锁；`scope_lane_wal.rs` 459–478 行同样用 try_lock/解锁。因此新实现具备可复用的生命周期模式。`control_runtime_owner.rs` 365–392 行仍参数化持有旧 DurablePlannerJournalV1，但嵌入测试 1028–1090 行采用内存 store/anchor/publisher。当前可见源码只能确认旧文件适配器导出、可用且有普通文件测试，不能把它写成已确认的全部生产部署。

### 最小方向

将两个旧 FileLockGuard 改为保留独立 lock 文件的 OS 独占锁，Busy 只代表当前锁争用；正常句柄关闭或进程结束由 OS 释放锁。锁文件路径、journal/publication 字节、CAS、备份和身份合同不变。Drop 释放锁而不删除该 inode，避免以移除文件名替代锁所有权。

兼容性前提必须独立处理：混用旧 create_new 与新 OS-lock 实现不能被声称安全互操作；原旧进程、旧标记与升级维护窗口应由实际宿主所有者正常确认。不能添加“标记足够旧就删掉”的猜测恢复，也不能绕过未决写入、anchor 或 publication 对账。普通 Windows/macOS/Linux 文件锁和目录持久化语义仍需要各自支持的 native gate。

### 窄功能验证要求

在隔离临时目录中验证互斥、正常关闭后再打开、存在无持锁者的稳定 lock 文件时按新协议可继续、Busy 不改变 journal/publication 原字节。用受控生命周期测试确认重开后的原头、完整历史与幂等重放保持一致；测试记录不能用“目录存在”替代锁释放观察。原 stale-head/conflict、idempotence 与 backup/anchor 测试必须继续通过。平台级故障恢复尚未执行。

## F24-02：独立 ExecutionAttempt API 的拒绝路径不是原子状态更新

### 源码事实与当前隔离

`execution_attempt.rs` 300–333 行先给 grant/authority/dispatch digest 字段赋值，再调用 transition；359–398、401–416 行对 uncertainty 或 terminal/late 字段也采用相同顺序。transition 在 493–508 行才检查 now 是否早于 updated_at，并检查 transition_sequence 的加一。

因此直接调用这个公开可变对象时，一个被拒绝的回退时钟转换可能已改动字段，但 phase、updated_at 与 state_digest 仍是前态；之后 verify 或 export/reopen 不再代表先前完整状态。该判断只依赖正常错误返回顺序，没有运行样例，也不涉及伪造能力或绕过检查。

`control_runtime_owner.rs` 674–697 行先克隆已保存 attempt，只有转换与发布成功后才安装新值；此包装路径保护了其原实例。不能把独立 API 的缺口夸大为当前 owner 必然丢失历史或允许重复执行。

### 最小方向

保持所有转换门槛，先在局部候选副本上做字段变更及 transition 验证，全部成功才替换 self；或者把单调时钟与 checked sequence 的纯预检前移，并保证此后的提交不再可能返回错误。副本提交方案更容易逐项保全错误原子性，且当前 owner 已采用相同模式。

不要放松 Authorized/Dispatched/Indeterminate 的禁止重试语义。超时与撤销不等于终态，只有原 dispatch 对应的独立 terminal observation 才能结清；晚到的正常观察仍保留原身份与 late 标志。

### 窄回归要求

对每个修改 digest 的公开转换，固定一个合法已建立前态，验证拒绝的回退时钟后 export_bytes、state_digest、phase、sequence 与全部可观察字段逐字保持前态，verify 仍正常；再验证合法单调转换仍产生原预期后态。既有 late terminal、pre-dispatch timeout、authorization 后 revoke→Indeterminate 和 codec 测试保留。不得把新增测试源当作已执行结果。

## 不混入本批两个修复的部署问题

ControlRuntimeOwnerV1 将 journal 写入与 publication 分开提交，PendingPublicationV1 仅存于内存（358–375 行）；open 在 415–421 行拒绝未发布 journal 尾部。该拒绝保护不确定性，但没有完整的跨日志冷恢复 outbox。后续部署闭合应保存可精确对账的原 publication 意图，并只按已持久身份恢复，不能删除未发布 journal 尾部、生成新 attempt 或把 UNKNOWN 改成成功。这个设计需要跨组件合同，不能冒充 F24-01 的文件锁替换已顺带解决。

4096 条 legacy journal/publication 容量与新 PlannerStore 的明确 backpressure 也不能简单靠扩大阈值处理。先按真实长期消费者决定终结责任、保留与轮换合同，本批不设计任意越限或利用行为。
