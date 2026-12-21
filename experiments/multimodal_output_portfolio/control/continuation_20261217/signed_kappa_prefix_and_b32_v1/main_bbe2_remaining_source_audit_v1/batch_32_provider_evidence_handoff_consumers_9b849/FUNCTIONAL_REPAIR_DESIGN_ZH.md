# B32 普通功能修复设计与未运行回归

本文件是静态最小设计，没有执行代码、测试或数据库，没有生成生产 postimage。所有现有 admission、租约身份、fence、UNKNOWN、历史记录、整数边界和测试 deadline 保持。四个编号是 Batch 32 发现编号，与 F32 浮点实验无关。

## F32-01：分离 provider payload 幂等与恢复观察身份

### 保留的合同

外部 effect 不因查询结果重复而重新 dispatch。隔离后的 raw dispatch ACK 仍不能代替 StatusLookup。旧行与原来源证据不可改写，旧 NULL 来源仍按原规则保守处理。状态迁移合法性继续由原 typed status/fence/owner 规则约束，不能把 AlreadyPresent 一律解释为当前状态已恢复。

### 最小修改边界

先统一内存与 durable 层的状态投影输入：内容记录可去重，合法的新观察必须有独立身份、顺序与来源；同一观察再次提交仍幂等。可以新增只追加的 observation 记录，并由同一事务记录观察及其 payload 引用；不要仅更新旧 recorded_at。若维持现有表，必须证明唯一键和冷恢复能够区分新观察与同观察重放。具体 schema 需经过原迁移与 schema validation 约束，而非在审计中直接补 SQL。

contracts 的 record_ack_from_source/reconcile 应使用该明确观察结果更新内存投影；evidence 的 current state 必须使用同一观察规则。来源验证、合法终态、未知状态与冷开恢复都作为公共约束。先审真实已注册消费者，再决定生产接线，当前 façade 注释不证明已经部署。

### 正常回归需求

覆盖同一 operation 的合法新 lookup 与同一 lookup 重放；检查内容去重不抹掉新观察的来源和顺序。覆盖正常 Unknown/Accepted 状态变化后，再次出现相同内容的正常观察，并比较内存与 SQLite 冷开视图。核验旧历史未改变、原 raw-dispatch 隔离仍生效、终态不被任意倒退、失败事务不留下半个观察。这些是普通恢复和幂等契约，不执行外部请求或攻击性输入。

## F32-02：递归分支只撤销本层集合项

在 qualification.rs 的候选回溯中，记录 principal/key 是否由本次成功插入。已有项不能由当前层撤销；任何失败返回都保持调用前集合。可用早 continue 加对称 cleanup 实现，避免引入共享全局状态或放宽候选独立性。

窄回归只验证纯集合/候选搜索的正常功能：成功分支保留所选项、被跳过项未取得所有权、失败分支结束后输入集合完全恢复、兄弟候选能按原规则继续。不得编写授权绕过演示、构造攻防流程或更改验证阈值。原角色与历史条件仍是前置。

## F32-03：shadow recovery 的错误原子性

先计算并检查所有 epoch/revision 后继值，再构造独立候选 state，刷新候选 digest 并按原规则验证；仅在全部成功后提交。错误构造所需的 expected 值也必须采用明确的可失败运算，不能在返回路径上发生新的溢出。

只增加普通状态转移和已定义整数耗尽处的 Err 原子性测试：操作前后对象、last_receipt、epoch、revision、digest 全等。不得改变允许的恢复状态、原 fence 比较、shadow authority=false 或错误种类。当前范围不扩到真实云部署。

## F32-04：PairFleet 在所有退出路径保持收尾所有者

### 必须保留的语义

两个真实 OS 子进程场景仍运行，所有现有健康、drain、stop 和总 deadline 不变。故意 drop supervisor 后由 recover adoption 的测试目的保留。固定 nextest 已有串行组，不新增调度修复。不可通过忽略测试、增加 retry、改 timeout 或生产 Supervisor 自动终止来掩盖问题。

### 最小 owner 方向

在第一次 spawn 前建立测试专属 owner，逐步登记正常取得的身份；在 Option<Supervisor> 被取走或 recover 返回 Err 时，owner 仍保持收尾责任。正常成功路径可显式完成 shutdown 并关闭 owner；失败或 panic 路径请求收尾，保留必须观察的状态。应复用已有 exact process identity 与 stop/kill 合同，避免仅凭缓存裸 pid 操作。

逐个资源执行现有关闭流程，并收集各自结果；一个错误不能让剩余资源无人处理。终态未证时报告未决，不能将 Drop 或 abort 请求写成“进程已停止”。Drop 的同步局限与异步观察责任应在测试 owner API 中写清；必要时有外层有界显式 closeout，保留原错误因果。

### 正常回归需求

使用受控正常任务/进程抽象覆盖构造早退、两个资源之一关闭失败仍处理另一个、adoption 空窗后的普通恢复失败，以及成功 shutdown 后不重复收尾。核验原错误被保留和每个资源 outcome 可见。未获 ROOT 授权与固定执行合同前，不启动真实子进程或重现资源泄漏。

## C32-01：先明确写入成功是否承诺冷可用性

现有测试已经要求有界读取失败保守关闭。若 API 需要成功追加后仍能按同版本 cold open 使用，则需单独设计投影容量、历史保留和必要的终止/撤销余量；若不需要，应显式返回该可用性限制。不能只把 512、256 或 8192 改大，也不能删除既有记录。该项比上述局部修复更需要产品契约决定，当前不生成补丁。

## 后续门槛

修改前核对实际分支 preimage 与 AGENTS。按仓库既有 just fmt、必要的 scoped fix/clippy 和 just test 门执行；不以直接 cargo test 替代原合同，不改 CI 的 timeout/retry/skip。若 schema、依赖或生成契约变化，先明确对应迁移、锁文件和构建图范围。仅 ROOT 可安排项目运行、远端操作和 refs，本代理当前交付不附任何实际测试通过声明。
