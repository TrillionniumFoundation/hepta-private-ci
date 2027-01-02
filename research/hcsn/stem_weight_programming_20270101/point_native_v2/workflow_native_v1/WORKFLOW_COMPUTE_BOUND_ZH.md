# Workflow 的原生调用上界与预扣资源合同

日期：2027-01-01（America/New_York）。本稿为源码推导，没有新增模型执行。

## 1. 固定对象与资源单位

本稿绑定原生接线候选 `549122ec23e20b3440e0282fae69d361e8669b69`：
`tools/hcsn/program_cell_20261231/object_tasks/workflow_owner.py`，
Git blob `36c489a11eff2a9a36a9ced362ea8eb86442a5ab`，
SHA-256 `d98bb03fb24995b6d1749827ce4fc7c463d34ece30c63e2c186a933f31545ee9`。
Session 对应 `0583697510166c60384088d26f08fd06e7ba1144` 的已冻结原生实现。

一个 Program 调用表示一次原整数后端 forward；一个 Point 调用表示一次坐标轴的原生入口。
完整点通常使用两个轴。库加载、Python 校验、矩形选择、floor、数据库及I/O另有真实成本，
不能因为本稿没有将它们换算成神经调用就视为零成本。注入返回与真实FFI分别记录。

提案预算 B 统计已发布的 WorkflowProposal 数量。下面的 N 统计已进入方法主体的调用次数，
包括后来被拒绝、候选状态未发布和实际计算后抛异常的调用。因此 B 与 N 的单位不同。

## 2. 每次方法调用的结构上界

假定使用固定的原 Session 与两个原生适配器，没有调用者篡改私有方法、后端或入口。
按固定源码可逐段核验：

| 入口 | Program 调用至多 | Point 轴调用至多 | 关键路径 |
| --- | ---: | ---: | --- |
| Workflow 构造 | 1 | 0 | 可达计划只打开第一个 Session；阶段数下界失败时不打开 |
| observe | 1 | 2 | 一个 Session.observe；仅动作候选计算点 |
| feedback | 2 | 0 | 当前 Session.feedback，及至多一个未来 Session.start |
| revalidate | 0 | 0 | 原句柄与矩形复核 |
| poll / snapshot | 0 | 0 | 读取或更新宿主前沿，不调用模型 |

其中 feedback 的第二次调用可能发生在当前 verified 结果之后、
新的前沿发布之前。第二次调用失败时，当前 Workflow 的前沿保持原值，
但已经执行的第一次反馈计算不会从现实成本中消失。

令 N_c、N_o、N_f 分别为外部已允许的构造、observe、feedback 调用数，
无论返回成功或失败。则
\[
 C_P\le N_c+N_o+2N_f,\qquad C_Q\le2N_o.
\]
因此等价入口调用数满足
\[
 C_P+C_Q\le N_c+3N_o+2N_f.
\]
这是固定控制流的调用次数包络，不是运算时间、MAC或能耗的精确上界。
失效校验通常使实际次数更少；预扣策略可以保守地使用包络而不自动退回差额。

## 3. 已发布提案预算不推出全部计算有界

取 B=2 的两个阶段。第一阶段已经发布一个待验证提案。
反馈语义为 verified，当前 Program 返回 complete；未来 Session.start 随后失败。
固定 Workflow.feedback 在 _open 成功前不会发布 after，因此调用后仍保留原 pending。

只要调用者继续提交同一合法句柄、满足原revision条件和非递减的合法时间，
就可以再次到达当前反馈计算及未来start。每一次都可能消耗真实 Program 调用，
而已发布提案数始终为1。对任意有限 n，若后端在未来start重复失败，
调用总数可随 n 增长，B 不变。原状态保持和预算不增加均不能推翻这一点。

另一个独立例子是在observe中第一轴成功、第二轴失败。Workflow不发布提案，
但第一轴真实计算已经发生。仅按发布的proposal收费会漏记这部分成本。

这些例子没有破坏owner的状态原子性：它们区分了状态发布与实际执行。
给定可信时钟和物理调用耗时可获得另外的时间约束，但当前接口只接收调用者提供的时间，
源码没有给出可用于证明的正最小耗时，因此不能用deadline代替显式操作资源上限。

## 4. 复用仓内已有共享预扣owner

当前main `877d36426a16b8c628fa87870e252856cfdd88ac` 下已有：
`research/ndu_portfolio_continuation_20261229/natural_inputs/durable_state_v1/shared_budget.py`，
Git blob `251e997b3cbddff90f031ba7635f99bef5e0a2f0`；
`budget_types.py` blob `b97c8b8e5b12a00a1f0554997f9eb673cf3a4e8a`。

BudgetOwner.admit在BEGIN IMMEDIATE事务中检查唯一operation_id、当前frontier、
动作集合、剩余四轴整数资源和maximum_operations，随后先扣余额、增加used_operations，
把process设为pending，再返回ticket。complete和restore均没有补余额逻辑。
restore还增加epoch，拒绝持旧frontier的执行者。

由事务串行性和非负整数检查作归纳：
- 初态剩余向量为L，已准入操作数为0。
- 每次成功admit将剩余变为R-c，要求逐轴c<=R，并将操作数加1。
- 其余公开方法不增加R或减小已使用操作数。
因此任意已提交前缀都有逐轴总预留不超过L、准入次数不超过固定quota。
即使声明费用向量为零，operation quota仍限制已准入次数。

若原生Workflow每次进入计算前必须成功获得一个新ticket，
并按上表预留构造1、observe3、feedback2个入口调用单位，则固定包络给出
实际入口数不超过累计对应预留。这里的“若”是实际接线义务；
已有数据库文件或相同函数名本身不能证明调用已经经过admit。

## 5. 接线应守住的事件顺序

应复用原共享owner及其持久状态扩展，明确以下顺序：

1. 固定模型代际、全部阶段、目标、资源profile和允许的方法集合。
2. 对构造本身也在Session.start之前预扣；不能先打开Workflow再注册为免费初态。
3. 每次会进入原程序的方法调用先预扣新operation；同一operation不得重新计算。
4. 保存完整Workflow状态、原Session状态、pending句柄身份及实际返回/异常语义。
5. 在共同持久事务中提交资源操作结果、状态bytes与待交付返回；对提交异常先查询。
6. 未决执行保留预留，不以重新初始化或另开子细胞退回费用；明确停止或按新资源再次准入。

原BudgetOwner只保存state_digest。仓内DURABLE_PROTOCOL_ZH.md描述的扩展会把真实
snapshot bytes、frontier和outbox一起提交；应复用这一层，而不是误称摘要足以恢复。
序列化必须为Workflow另给严格codec，数据库通用bytes检查不理解模型语义。

仅在同一受信任主机、所有消费者确实经过同一owner且数据库不被外部回滚的条件下，
上述结论才约束所有这些消费者。物理设备效果、跨主机重复执行和远端费用仍须各自owner。
本稿未建立新的资源账本，也未把研究资格的声明资源当作完整操作系统计量。

## 6. 对RSI采用准则的影响

一次编辑的成本应包括候选生成、拒绝候选、验证、重放、已执行但未发布的计算，
以及采用后的真实任务费用。对一个固定评价集合，净增益必须扣掉这些实际或明确保守预留。
状态回滚可以恢复业务前沿，却不能作为负计算成本；子细胞分裂也不能复制资源余额。

因此可组合的RSI单步应同时提交三类对象：行为候选、状态迁移、资源预扣/结算。
单独证明行为映射满足目标，或单独证明状态可回放，都没有给出系统长期净增益。
本稿给出固定调用包络与已有预扣owner的条件组合证明；实际Workflow持久接线仍待独立执行。
