# 准备预算：最小修订设计（未实现、未编译、未执行）

本设计针对已核候选 `3bbfb27e…`，不修改原候选，不把独立的历史
`budget_v3 / bf964a4c…` 补丁重建为本设计。它解决的是预算覆盖范围，
不是对第三轮 35 个失败的原因归属。

## 已有行为

1. `state.rs` 在当前信任和 exact objective 检查后同步调用 `provider.build`。
   provider 具有借用的真实 publication/objective material；原 trait 没有独立 deadline
   或 cancellation 参数，但传入的 RunStartRecord 本身含 durable deadline。
   本设计讨论调用者的统一强制计账，不否认某个 provider 可自行读取并检查该字段。
2. 原 request 的 `budget.total_micros` 在 provider 返回后才可见。
   runner 在收集并比较候选 ID 之后取 `started_ms`，随后求预算与 durable
   objective deadline 的较早者。
3. signed-evaluation 的 authority 文件读取仍是 timer 外的同步工作。
   随后的 owner timer 已减去这段墙钟消耗，但不会中断文件读取。
4. 七 owner 的每个阶段在返回后用 `Instant` 检查本阶段预算。最终输出还有墙钟检查。
   四个 blocking worker 的 permit 由真正执行闭包持有，超时不会提前释放它。
5. 因此现有代码会拒绝部分迟到结果，并限制遗留 blocking worker 数量；
   它不提供 provider 的并发配额、总耗时或 CPU 截止保证。

## A. 可以小范围实施的单窗口计账修订

下列是待主审的新 API/接线设计，不是声称仓库已经存在这些接口。

在 `start_canonical_intelligence` 的 provider 调用之前创建内部 preparation
window，记录单调 `Instant`、墙钟起点及经过认证的 durable deadline。
window 由实际 runner 所属 semaphore 发出，容量仍为原来的 4，不增加预算。
若需在 provider 返回前拒绝超额，必须另外从已准入的 host policy 读取真实
preparation 上限；不能把尚未返回的 request 预算假称已知。

window 在 provider 返回、exact-input 校验后以真实 `request.budget.total_micros`
收紧自身上限。使用 `Duration::checked_sub(started.elapsed())`，零或耗尽即拒绝。
保持 request 和所有原 budget 字段原字，不为满足检查改写已绑定请求或七个阶段额度。
新的内部 runner 入口接收同一个 window；不可在进入 runner 时重启计时。

等待 owner 的时长取以下三个剩余量的最小值：

- 单调总 preparation window 的剩余量；
- 原 request 总时长扣除 provider、校验和其他准备耗时后的剩余量；
- 当前墙钟到已认证 durable objective deadline 的剩余量。

每个 addition/subtraction 均 checked。继续使用 durable deadline 向下取整的
毫秒 fence；不要为了填满预算向上延长 objective 有效期。运行时毫秒描述符仅是
原 ABI：更精细的单调等待时间与返回检查仍保留，不能据毫秒描述符宣称精确微秒截止。

window 的 semaphore permit 必须一直移动到实际 blocking closure 中，由真实
计算结束释放。provider 在同一 window 下持有 permit；provider 报错时直接释放，
owner 已启动时不能因请求超时或 future 被取消而释放。兼容入口仍需明确各自的
起算点，不能把新 ObjectiveStart 预算语义追认到旧调用。

返回前，尤其 policy authentication 和 runtime admission 前，继续检查单调余量
和当前 durable deadline。若 policy 已提交，迟到拒绝必须通过现有
`finish_canonical_admission` 结果通道保留真实 policy receipt；不得把已花费用或
已提交决策抹去。

## B. 上述小修订不提供什么

同步 provider 如果从不返回，返回后的余量检查不会执行。同步 authority I/O
同理。把该调用包进 `tokio::time::timeout(async { provider.build(...) })` 不能让
不 yield 的同步代码得到抢占式截止。`spawn_blocking` 的 abort 也不是运行中线程的
强制终止。

所以这版只提供统一计账、迟到拒绝及受界并发。硬性的进程 wall/CPU 上限需要独立
受监管进程或已实现的协作取消接口，并为 borrowed authenticated material 建立
受控 owned handoff。不能为了移动线程公开 material 的私有构造器、接受 wire
重造的 publication，或采用伪造 owner 的 stub。该更大接口不在本次最小修订中。

## C. 必要验收矩阵（本次零执行）

1. provider 消耗原总预算的大部分后，七 owner 只能获得真实剩余时间；原 request
   budget/digest 不变。
2. provider 返回时预算已耗尽：七 owner、policy admission 和 run/context mutation
   均不得启动；实际已发生 provider 工作单独保留。
3. 四个窗口被真实工作占用时，第五个 provider 在进入前拒绝；已启动 worker 超时后
   permit 不提前归还。
4. provider 返回时 durable objective 已过期，即使 request 预算尚余也拒绝。
5. authority 读取或 policy admission 消耗时间后，检查仍使用原单调窗口，不能重置。
6. clock error、duration overflow、budget zero、取消和 join failure 均有确定的
   错误与 receipt 保全结果；不伪称已经终止计算。
7. 既有七 owner 每阶段预算、候选集合、DENY_ALL、当前信任及精确 publication
   校验全部保留。

这些是未来 source/test 门，尚无编译、Rust 测试或运行结论。
