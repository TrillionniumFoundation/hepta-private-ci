# 共享 owner 的事务状态与输出队列

## 1. 本次解决的缺口

原真实三模态接口先提交 `state_digest`，再由调用者另写 tensor snapshot。
两步之间崩溃时，摘要不能重建状态。本版把当前状态的实际序列化字节、其摘要、
owner frontier、operation outcome 和待交付输出一起写入同一个 SQLite 事务。
这是独立研究 profile，不修改已发布的原 owner 或 adapter 资格。

同一所有者仍使用原四轴整数预算、operation quota、epoch、revision、immutable
binding和前置admit。原 `shared_budget.py` 与 `budget_types.py` 保持原字节。
新数据库使用独立schema标识，旧BudgetOwner构造器拒绝把它当作摘要-only数据库。
新类也拒绝直接调用旧register/complete/restore入口。

## 2. 提交规则和状态不变量

admit事务先扣四轴预算、增加一次used_operations并将process标为pending。实际
计算只能在admit返回后进行。complete_state要求精确pending ticket及前一revision，
在一个BEGIN IMMEDIATE事务中完成以下变化：替换最新snapshot bytes，建立该
operation唯一outbox，写最新state_digest/outcome并清除pending。事务提交前不会
返回真实输出。数据字节不写入公开事件日志。

注册初态也同时写process与snapshot。对每个active或stopped的已提交过程，
snapshot.revision与process.revision一致，snapshot.state_digest与frontier一致，
snapshot.payload_digest绑定实际bytes。对pending过程，snapshot仍是前一revision，
其资源已扣除。failed过程保留此前状态仅作取证，不允许自动重启。

owner只验证字节身份，不解析tensor或判断模型语义。真实bridge必须在提交前用
已冻结codec验证payload的shape、phase、绑定和语义state_digest；恢复后仍做同样
验证。给这个owner任意bytes不会自动得到一个有效HCSN状态。这一信任边界与原
adapter实际资格分开，不把通用字节测试称为真实模型恢复测试。

## 3. 崩溃边界的条件性证明

假定同一受信任主机的SQLite文件未被回滚或外部改写，且SQLite/文件系统遵守其
事务及FULL同步契约。BEGIN IMMEDIATE串行化竞争写入。每个complete事务只有
“全部提交”和“全部未提交”两个持久化结果。

若在完成事务提交前退出，先前admit事务仍在：预算已扣、状态pending、旧snapshot
保留、新outbox不存在；新执行不能从旧snapshot免费重试。若完成事务已经提交，
即使调用者尚未收到返回就退出，最新payload和outbox都已随frontier一起提交。
新进程可从同一个owner读取最新bytes，并原子增加epoch，封住旧worker。它不需
调用者手工保存的snapshot文件，也不会恢复资源余额。

这消除了“已提交frontier但没有对应payload”的应用层窗口。进程强制退出实验
不等于真实断电、磁盘失效或整个SQLite实现的形式化验证。SQLite的事务语义见
[官方事务文档](https://www.sqlite.org/lang_transaction.html)和
[锁与日志机制](https://www.sqlite.org/lockingv3.html)。

pending状态故意不承诺恢复计算：worker可能尚未执行，也可能已执行但未提交。
没有持久化结果或可验证的幂等协议，无法仅从pending摘要判定这两种情况。本版
允许把它标为failed，保留预留且不退费；进一步尝试必须另行获得新的合法资源。

## 4. 输出队列与确认

read_committed只读已成功或stopped operation的持久outbox，返回同一operation_id
和输出bytes。查询不会再次调用模型、增加operation数或扣神经预算；查询本身
仍有实际CPU/I/O开销。收到完成调用的异常后可以先查询，而不是重复完成或计算。

acknowledge绑定run、operation、immutable binding和输出摘要。第一次确认清除
对应outbox bytes，重复确认返回false；任何确认均不增加四轴余额。该确认仅是
显式本地消费者声明，不自动证明远程服务或最终用户已经收到内容。外部exactly-once
效果仍需消费者按operation_id做幂等应用；重复读取可能导致重复传输。

## 5. 大小与资源口径

每个序列化payload/outbox最多4MiB。每run另有最多512MiB、默认64MiB的当前
逻辑保留bytes上限，计算为最新snapshots加未确认outboxes的实际blob长度。
替换state释放旧逻辑bytes，确认释放outbox逻辑bytes；余额字段在同一事务更新。
这个上限不等于磁盘文件大小：SQLite页、journal、元数据及空闲页需要另外核算。
serialized bytes也不等于原四轴中的返回tensor logical bytes，二者明确分列。

完成时若逻辑存储不足，整个完成事务回滚，process仍pending，已有计算及预算
不会消失。不得把这类失败描述成无资源消耗的预检查成功。真实部署可在调用前
预留最坏存储包络；本版固定小规模资格不宣称完整系统资源最优。

## 6. 固定资格计划

先审源码再冻结运行。17案标准库人工状态机检查正常提交/恢复、双向旧schema拒绝、
错误binding/epoch/重复ticket、逻辑存储事务回滚、明确failed、terminal输出、确认
幂等与不退款。独立OS子进程分别在admit后、完成事务内提交前、完成提交后返回
外部之前以固定退出码退出；主进程查owner，不把reservation当成神经计算证据。
两个子进程在barrier后竞争同一个frontier，验证只有一个admit成功和一个模拟动作。

程序整体单CPU、每进程AS256MiB、完整60秒；每child等待最多10秒，竞争重复4轮。
保留逐案partial、child退出码、stdout/stderr、完整报告和失败trace。该资格不执行
Torch、不训练、不生成任何媒体；真实adapter序列化接线作为下一份独立资格。

多步案在第一次完成后恢复新epoch，再实际admit/complete第二步，核对latest
snapshot已替换、两个旧/新outbox可分别读取、确认其中一个不释放另一个，且两次
资源预留均保留。它覆盖单次成功提交无法检查的实际forward持久化路径。
