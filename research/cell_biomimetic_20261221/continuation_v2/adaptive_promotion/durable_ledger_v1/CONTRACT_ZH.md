# Durable attempt ledger v1：合同与保证边界

## 1. 本切片解决的问题

原 adaptive_promotion/exact_gate.py 的 allocation 和 lower_gate 已给出整数/Fraction 规则。本切片让同一研究 campaign 的尝试编号 j、确认样本占用、评分未知状态在独立进程之间持续存在。RULE_PASS 只表示固定批次通过该算术门；没有 selection、activation、publication、部署许可或 RSI 结论。

本目录是 research 隔离实现，不修改原 exact_gate、既有证据、Python CellOwner 或生产默认配置。qualification 中的 scorer 是预先固定的整数功能夹具，不能作为真实任务收益数据。

## 2. 复用真实 owner 的审计结论

实际复用 scripts/hepta_cells/lifecycle.py 的 CellOwner、component_types.py 的严格值/身份/预算类型、owner_creation.py 的同事务创建接口。DEPENDENCY_INPUTS.json 固定原始字节，SOURCE_FREEZE 再覆盖实际使用的全部来源。原 exact_gate SHA256 为 4e34e706963340bd522d4084078597b4ed4ebb56bba4ef72d80881c7beb80749；原 lifecycle SHA256 为 6ccb2030ebcb76095ee2a70f32db28d4abdeb7d08e65f69e420958d0cb3e5247。

原 owner 已有 WAL、synchronous=FULL、BEGIN IMMEDIATE、持久 pending intent、固定请求身份、committed receipt、effectful checkpoint 防倒退和实际成本记录。step 在调用组件前提交 intent；未知请求再次调用会拒绝。reconcile 对已 committed 的原 intent 直接读回原 receipt，不调用 readback。可退款的是预留 work，不能拿它当统计额度。

原 owner 没有跨候选的全局 j、alpha 或确认样本唯一性表，因此新增 promotion_* 表。它们与实际 owner 共用一个 SQLite 连接/事务；每个尝试有一个原 owner partition。reserve 将 PROTOCOL_FROZEN 事件、j/alpha、完整协议、真实 owner partition 和 next_j 前沿一次提交。任何步骤失败则该次事务整体不成立；已提交的 j 没有删除、退款、归零或复用 API。

仓库的 Rust run-start/temporal journals 具有各自固定语义，不能把一个研究评分尝试伪装成它们的训练或发布记录。这里复用的是已有实验 Python owner，不声称进入 Agentd 生产授权链。

## 3. 冻结协议

在任何可准入确认批次前必须 reserve。协议固定：

- 候选、基线、scorer 实现、分布和量化语义的身份；
- sampler ID、固定 n、每个指标的整数上下界、差值界 B、改进阈值与权重；
- 已知准备成本，未知准备成本保留 null；
- campaign 总 delta、容量和逐 arm work/时间预算。

n 为 1..512，指标为 1..8，campaign 最多 128 个 retained attempts。每个指标的 paired score 为 candidate - baseline；两 arm 各自位于预声明 [min_q,max_q]，因此差值位于 [-B,B]，且 B=max_q-min_q。所有分数和计数是严格整数。权重是规范约分后的正 Fraction，和不大于 1。

原 allocation 按 alpha[j,g] = delta*w[j,g]/(j*(j+1)) 分配。j、权重和规则身份持久保存；Fraction 的分子/分母以十进制字符串保存，避免 owner 有限 JSON 数值接口溢出或浮点舍入。计算仍直接调用原 exact_gate，没有重写 log 或另创近似判定。

同 key、同完整协议返回原 reservation；任何字段变化拒绝。换候选只能消耗新的 j。容量满时拒绝，不驱逐旧行。

“先于确认”在这里指同库的提交顺序与 reservation 绑定，不证明宿主此前没有看过数据。候选 digest 与真实模型的对应由受信任 scorer 宿主负责；SHA 是内容一致性检查，不是来源授权或抽样认证。

## 4. 完整批次与不可返还样本占用

submit 接受唯一一次有界 JSON submission。先保存整个批次及批次 receipt，再允许评分。批次和每个 sample 必须绑定本次 reservation；样本必须一次提供恰好 n 行，不能先评分前缀再补齐、改 n、换阈值或停止后继续扩批次。

同 campaign 内 batch receipt ID、sample receipt ID、unit ID 分别全局唯一。sampler 字段只是来源元数据，不属于唯一键；改变 sampler 别名不能重用已知 ID。两 arm 对同一行组成一次配对，多个指标也不创造额外统计样本。

对于可解析、有界的拒绝批次，仍消耗可识别的合法 receipt/unit ID，包括 partial、错误 reservation、重复行和字段错误；原批次、全部冲突、拒绝原因永久保留。拒绝后不能补交。超出 512 行时只检查/记录接口容量内的行，超出可准入 JSON/容量或完全不可识别的 ID 没有“已认证占用”保证；这种输入不会进入 scorer。无法进入有界 JSON 接口的 submission 会显式终止当前尝试的采用资格并保留 ABANDONED_SPENT 原因，不能在同一 j 下换一份有效数据继续。诚实采样来源必须提供稳定、全局唯一的单位身份。把同一物理样本改名、抄袭内容但伪造新 ID、跨另一数据库重开 campaign，均不在当前实际保证内。

恢复时按 BATCH_RETAINED 事件顺序重建所有已知消耗，并与 promotion_seen 全表比较；缺失历史拒绝。原协议事件也必须存在且早于批次事件。该一致性检查可以发现缺行/局部不一致，不能识别一个整体回滚后仍自洽的旧库。

## 5. 调用和恢复状态机

RESERVED → READY → CLAIMED → FINAL 是成功提交路径；错误 submission 直接到 REJECTED。显式放弃到 ABANDONED，统计额度和 ID 都保留。

CLAIMED 在进入真实 CellOwner.step 前提交。owner 先提交自己的 pending intent，再进入 ScoringComponent。组件针对每行依次调用 candidate、baseline。每个 arm 在实际回调前提交 ARM_STARTED；返回后先保存原始返回、耗时和已知 work，再检查指标是否合法。非法返回/异常/中途死亡不删除已发生的调用事实；不能把缺失 work 或 elapsed 写成 0。

进程可能在下列任一窗口死亡：

1. j/协议已提交而回复未到：同 key 读回原 j。
2. CLAIMED 已提交，owner 尚未进入或仍 pending：execute 和 reconcile_committed 都拒绝；不猜“应该没跑”，不重调 scorer。
3. owner 已 committed，外层 final 尚未写入：显式 reconcile_committed 从原 owner receipt 恢复；没有 scorer 参数，也不调用 readback。
4. 某些 arm 已返回，其余未知：保留原 intent、原调用和未知成本；可显式 ABANDONED_SPENT，然后为另一个候选申请下一个 j。旧未知请求仍不执行。

无自动重试 API。正常最终 receipt 和拒绝 receipt 的同 key 重放发生在接触新 scorer 之前。资格用 Bomb 验证连 scorer.identity 都不能被访问。

显式放弃不会取消已经在外部运行的回调：若有并发在途调用，它仍可能返回，原观察必须保留。此时 ABANDONED 是决策不再采用的终态，不是“所有外部 work 已停止”的承诺。固定夹具的未知进程已实际退出，故其 pending 无在途执行。

原 owner 可能根据真实 elapsed/work 标记 budget_exceeded；这种结果不能变成 RULE_PASS。即使确有数值结果，也保留原预算拒绝和成本。截止时间是原 owner 的返回后核验，不是硬实时抢占。

## 6. 统计条件：账本不替代采样证明

条件于每次分配前的可见历史，若该次完整 n 行的差值独立同分布、各自有已声明界、候选/基线/阈值/权重/n 在本次确认数据揭示前固定，则可使用原 exact_gate 文档的条件错误率推导。不同尝试、不同指标不要求彼此独立，仍需每次条件保证。

对每次 j 的所有指标，条件误通过额度最多为 sum_g alpha[j,g]；再对尝试求和，sum_j 1/(j(j+1))≤1，得到总体 delta 上界。拒绝、崩溃或无结论尝试仍占用 j，只会让实际使用额度更少，不允许把省下的编号另发一次。

账本只落实可观察的顺序、固定 batch、算术及已知 ID 消耗。它没有证明 conditional iid、标签无泄漏、scorer 不偷看剩余样本、真实任务分布稳定或外部来源真实性。此资格的确定性表只检验功能状态机，不产生经验泛化/显著性结论。

## 7. 耐久和安全边界

本次检验针对一个正常工作的 POSIX/SQLite 宿主上的进程死亡、重开和同 key 并发。SQLite 锁和 FULL 同步由原库提供。没有实测断电、磁盘损坏、网络文件系统、恶意宿主或硬件故障。

没有外部单调 witness；复制旧数据库、连同 LEDGER.json 和所有事件整体回滚、重建另一个库、直接修改进程代码都可绕开该本地记录。这些是明确未闭合项。SHA 不能解决整库回滚。以后接生产全局 alpha，需要可信 campaign 唯一命名、外部不可回退前沿及真实采样 receipt 责任方；不能通过本研究模块自行签发这种权力。

身份 digest、原库 import 校验和 source freeze 用于功能一致性。当前没有新密码方案，没有以模拟签名/假 ridge receipt 冒充真实学习或发布来源。

## 8. 固定资格的证据解释

9 个独立子进程，8 次分配。3 个预声明硬退出：分配后退出 71、原 owner commit 后外层结算前退出 72、第 5 次 arm 进入后返回前退出 79。期望 197 个 scorer entry、196 个 return、1 个未知 return。完整评分只发生在 j=1、2、8；j=2 是更差候选并 HOLD。j=7 的 32 行完整输入全部先占用，但只观测 5 次进入/4 次返回，随后显式放弃。

拒绝路径覆盖完整协议字段变化、partial 后补齐、跨 sampler 别名重复样本、错误 reservation、批次内重复、effectful 旧 checkpoint 倒退、容量满、原目录重建、campaign 变化及一个独立副本中的消费历史缺行。原 owner 当前 checkpoint 恢复后，全局 j 不变；已 committed 请求仍只读回原 receipt。

两子进程在父进程屏障后请求同一新 key，只产生一个 j=8；它们的独立 PID、原 reservation 和 SQLite 前沿都保存。该有限竞争不能替代任意并发调度证明。

只读 checker 不导入 Ledger/ScoringComponent，使用 immutable SQLite 视图，对原输入、事件、调用 marker、owner receipt、分配额和保存分数重算 6 个 exact 规则。它没有重新评分。原始库和所有日志都进入 manifest 归档；父驱动不掩盖预声明非零退出，遇到非预期失败不重跑。

已知 work 不能相互重复相加：三个已结算 owner receipt 合计 195（每次 64 arm + 1 wrapper）；未知尝试另有 4 个已返回 arm 的 work，下限合计 199，仍有未返回调用成本未知。196 个返回 arm 的总 work 与 195 的 owner 合计有重叠。CPU/wall 由父进程实测另列；并发子进程 CPU 只报合计，不拆成虚假的各自成本。
