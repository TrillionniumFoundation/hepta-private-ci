# v4 真实运行锁回归：独立源码审查

审查对象为冻结增量 `5b1591416115d46f857ffbcffb2f3ec56808774ac47e9d708faa08e766c6b97c`，以已审 v4 core 为前置。结论：在本次审阅的新增逻辑范围内，未发现阻塞性的源码问题；**这不是编译或测试通过结论**。候选文件没有被本审查修改。

## 生产代码与真实回归路径

独立读取 core 和候选源码后，移除唯一 `cfg(test)` 观察语句，抽出的生产正文与原正文逐字节一致：5,517 字节（不含末尾换行），SHA256 为 `b91b76815c6efd8e837b9f4b27caa97508ab8bafeb201ce593d6fe7bfe702e35`。逆转新增模块声明、测试字段及调用替换后，整个 `state.rs` 与 core 相同。`intelligence_product.rs` 的增量只有测试条件下的两个重导出。现有七 owner 夹具在原默认绑定下的函数正文也可精确还原。

新测试先通过现有 Control/AuthBus/Objective/WAL 路径获得真实签名发布记录，并核对 owner 记录及 publication digest。观测 provider 在此明确返回未准备错误。后续 fixture 将该记录的 Objective 内容、run ID、generation 和 authority epoch 绑定到现有七 owner 输入，再通过真实 runner 和 signed evaluator 生成 Ready；没有直接构造 Prepared。

策略 fixture 安装真实 product host，使用三个不同的测试签名密钥、principal 和 controller 执行现有资格验证。准备阶段只产生待签 Decision 材料，不写账本。真正的 durable ledger/witness commit 发生在生产仍调用的同一个准入方法中。Development profile 在这个测试里有 product host 和 product 输入，因此该调用不会走无 host 的兼容分支。

测试持有 `AgentdState.runs` 原 mutex guard；观察点只读取真实 `try_lock()` 是否返回 `WouldBlock`、Prepared 保存的原 deadline，以及已经提交的完整回执。观察之后，生产调用仍执行原来的 `runs.lock()`。测试在 deadline 尚未到达时要求已观测阻塞，跨过原 deadline 才释放 guard；随后检查精确的 `TimedOut` 错误、完整回执相等、没有新 run、账本记录不变和原 WAL 记录不变。

## 锁、生命周期和可见性

新增观察锁只存在于 `cfg(test)`。观察函数拿该锁后对 runs 使用非阻塞 `try_lock()`，随后发送 oneshot，不在观察锁内等待 runs；生产构建不含这条路径。测试持有的真实 runs guard 在正常释放和断言展开时均会 Drop。阻塞 worker 接收拥有的 state/record/Prepared/product，不借用测试栈；释放原锁后通过带 3 秒上限的 join 观察其结果。观察 oneshot 有 5 秒上限，Prepared 的总预算为 10 秒。这里没有暂停或替换时钟。

父子模块的私有访问与测试重导出在源码上相符；新文件均处于相应 Rust 模块声明下。原真实 Control server 取消只结束 listener 并删除 socket，不改变 Agentd 的 Running/readiness 状态，因此其结束本身不会令后续准入 fixture 自动失效。

## 必须保留的验证边界

- 尚未运行 Rust 编译、标准 `just test`、Clippy、`just fmt`、Bazel 或 mutation 检查。Rust 类型、链接、lint 和实际调度行为须由标准门确认。
- 这是对同一个生产**后准备准入方法**的真实锁回归。fixture 在取得 durable Objective 后用单独的 runner 准备 Ready，再进入该方法；测试不证明普通生产 provider 已安装，也不证明整条请求闭环已接通。
- 测试输入、评价数值、密钥和信任根都是明确的测试 fixture。真实签名验证和真实账本写入不等于独立外部评测或生产质量证据。
- `WouldBlock` 观测证明该时刻原锁确实被持有；不单独度量操作系统把 worker 阻塞在 `lock()` 内的持续时长。worker 可能在观测点之后被调度器暂停，测试依然验证晚到准入会被拒绝。
- 10 秒真实预算可能因非常慢的测试环境在 setup 阶段耗尽，此时测试明确失败，不能解释为预期的“跨锁等待后失效”。应保留实际失败原因，不能通过改时钟或跳过断言消除。
- 这项检查不提供硬实时响应、强制终止 blocking worker、并发撤销原子性，或 start 成功后 attach 失败的原子回滚。当前回归在 start 之前拒绝，不覆盖 attach 中途失效后的状态回滚。

`SOURCE_CHECKS.json` 记录本审查独立执行的哈希核对和字节重构；其成功只表示这些静态检查通过。`REVIEW.json` 记录源码审查结论和仍待执行的标准门。候选原身份文件及 core 未作修改。
