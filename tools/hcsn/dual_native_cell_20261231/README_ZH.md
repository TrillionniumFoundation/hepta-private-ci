# 双 HIA 核研究 Cell 桥

本目录实现有限的 host 桥：共享不可变完整基因目录；在父 Cell 的已提交前沿原样分裂两个独立子状态；对子 Cell 显式改变表达与目标；父、子分别消费事件；在新进程中使用外部最新前沿恢复。

它不是正式生产 Cell owner、外部任务结果来源或设备控制器。FIFO 的一般整数语义不要求、也不证明 OU 假设。Memory 原生核只负责离散事件记忆更新；插值、扩容和生产 owner 没有从原 Memory159 资格继承。

## 完整基因与表达

Memory 基因为原资格包的 `s2-c1.gene.json` 完整字节：2 槽、1 通道、显式 F/G 权重，事件网格 `declared-event-grid-v1`、时钟步长 1/64。此时钟单位与观察成本是两个不同字段。

停止头分别来自原 v3 包的 `HEAD-1-64.json` 与 `HEAD-1-37.json`。两份完整文件都有自己的 SHA；原 1/64 文件不改写、不重标。1/37 满足固定已接纳域：

- 下界：2564 ≥ 27×37 = 999；
- 上界：332 < 9×37 = 333。

两头共有固定隐藏二态、正确率 3/4、hazard 0 的状态与转移定义；观察成本与价值权重不同。共享 genome 包含两份不可变头；expression 显式选择其中一份。分化改变 expression / effective composition 与 objective identity，另留父 objective。不同成本不计为同目标提升；本次没有新知识学习或梯度训练。

## 固定生命周期与新增调用

父 P 在 tick0 消费 +1，然后在准确已提交分裂点产生 A、B。三个数值状态完全相同，root identity 各自独立。之后：

| 阶段 | 操作 | Memory 调用 | stopping 调用 |
|---|---|---:|---:|
| main | P 的首个 +1 | 1 | 1 |
| main | 同一事务分裂 A、B | 0 | 0 |
| main | P 消费 −1；A 消费 +1 | 2 | 2 |
| main | B 选择完整 1/37 头并查询原状态 | 0 | 1 |
| main | B 消费 −1 | 1 | 1 |
| cold | A 消费 +1；B 消费 +1；P 消费 −1 | 3 | 3 |
| 总计 | 7 个固定观察事件，1 次分化查询 | 7 | 8 |

仅计划 15 个新 owned HIA 调用，main 9、cold 6；0 新 build-native、0 新 Core VM。源服务完整 closed checkpoint 被复制到新的隔离服务目录，两份原件保持不变；新 owner/session/request 名称明确。原 Memory159 与 stopping115 调用保留在复制服务的历史中，按新 owner 和差量记账，绝不重播原资格面板。

七个符号是预先规定的机械 fixture，不是独立自然样本。主、冷进程都禁止旧 `Memory.ingest` 和停止头 `reference` 调用。host 对返回字节做编码、留存关系和完整既定权重的检查，不重新执行旧 CPU 数学参考。

## 持久化与失败边界

新桥借鉴仓库 leased / persistent / finite_episode owner 的共享 SQLite 事务、明确分裂前沿和外部锚合同，但不导入不适用的旧数值 codec。正式生产 Ledger 的签名角色、真实 outcome、设备动作和 CreditAllocator 接点不在这里。

- 一个事务同时提交父 division 事件及两个独立子 root；子 origin 绑定准确父序号、commit 和 request。以后父状态前进不改变子起点。
- 数值调用之前，原 request 的 pending intent 独立持久提交。所有数值结果、事件、状态和约定费用随后在一个 SQL 事务中提交。
- 若第一个纯数值核成功、第二个核或 SQL 提交失败，实际调用可能已经发生；该桥保留 pending 并拒绝自动重试。不能声称数值调用或真实外部执行 exactly-once。
- 外部 anchor 同时绑定 runtime、genome、Cell root、sequence、frontier、完整状态 SHA 与 expression。冷恢复要求严格一致。把数据库整体换成旧版本时，独立保留的最新锚可检出差异；同时替换数据库和外部锚不在这个可信本地边界内。
- 事件与回执哈希是内容和因果绑定。真实执行还需保留 HIA service 的原 owner/lease/call 日志；hash 本身不证明历史发生。
- 观察费用是头内约定的模型费用；分裂继承的祖先状态不再次收费。分化查询逻辑费用为0，但实际 HIA 调用仍单独计数。无真实货币、能耗或设备费用声明。

机械测试明确使用数值字节 test double；其结果不当作 HIA 资格。真实运行只有在完整源、基因、父 service checkpoint、调用列表与运行环境冻结后才开始。任何失败或未知立即停在原身份，不创建替代调用。
