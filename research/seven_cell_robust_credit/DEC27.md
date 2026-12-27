# 七类 Cell 的系统边界、跨期实验和 HIA 开发顺序

2026 年 12 月 27 日　[研究目录](README.md) · [主干增量](main_dec27_index.json) · [已有源码和联合测试](DEC26_JOINT.md) · [12 篇近期文献的研究假设](DECISION.md)

## 架构判断

**Hepta 可以用一个有状态的决策单元组织仿生 Agent。现有资料不足以证明递归自我改进，更不支持全面超越已有系统。** 普通任务入口、训练、独立进程评价、采用与保持、下一任务使用和恢复可以在受控实例中连接起来。在新时段检验改进器时，五次底层重新选择只产生三种行动规则，更新规则本身一次也没改变。对一个已有策略能以最小成本取得满分的任务，任何新系统至多持平。把超越目标写成指定任务分布和资源约束下相对强基线的净收益，可以实际验收。

**共同干细胞采用 DecisionCell 契约。** 让每次决策带上不可混用的版本、主体、时间、读集和值域。输入包括当前可见事件、上一状态、资源余量和过期条件。输出是可拒绝的行动、下一状态提案、付费信息请求及置信度。由独立宿主写入实际用量、外部效果、回执和恢复点。最小状态可以是一条时间记录、一个精确索引或一个小型读出头。共享编码器要有单独的同成本对照。不同损失和时间尺度的实例不强求共享权重。

**先保留一个契约和七种职责。** 现有 [CellRoleV1](../../codex-rs/hepta-types/src/cell_role.rs) 有 11 个语义角色，Communication 横跨职责。七是当前可逐项消融的工程划分。表中角色、学习账本里的七个阶段和进程数量分别计数。增加实例前要求同信息同预算下在后续新来源降低净损失，并通过旧任务保留、延迟和恢复检查。换位置就失效、只有观察未来才会分配的专家，继续留在研究分支。

**保留 V8。** [CellKernelV1](../../codex-rs/hepta-neuron/src/cell_kernel.rs) 和 [CellSplitPlanV1](../../codex-rs/hepta-runtime/src/cell_split.rs) 适合承接数值内核和可逆分化。先在已有 Agentd 里补阶段所有者接线、明确结果何时可见、把记忆版本绑定到每次实际消费，最后才评估是否需要换调度器。执行授权、预算、持久提交、独立核验和恢复留在宿主，HIA 只接收已获准的输入。新代码要先证明旧轨迹可重放，再比较更新后的效果。

## 七项职责如何继续

同一组证据分别回答“能运行”和“有收益”。以下下一项均是待验假设。具体解剖学与行为研究、摘要范围和题录见[研究对应表](DECISION.md)，可执行入口与历史限制见[七项源码](README.md#stem-roles)。

| 职责 | 目前最有区分力的证据 | 下一项 HIA 实验与拒绝条件 |
|---|---|---|
| PERC 感知 | [同值处理](ROUTING.md)表明缓存差值为零归哪边会改变已知十一个时期的可行性。固定新五期后切换仍失败 | 同时保存绝对量、相对差、时标与缺失位。对共同平移、饱和、缺失和同值做精确差分。把差值误当作绝对价格或把缺失当零即拒绝 |
| MEM 记忆 | [原信用所有者](../../codex-rs/hepta-neuron/src/cell_mem_credit_owner.rs)能定位读写版本。新五期缓存相对 M8 共省 2,309 点，其中一个站日贡献 2,642 点 | 保留精确检索，旁路比较本地短记忆、跨站结构摘要和冻结状态。用同一次消费核对来源、付费和延迟反馈。分别报告删站与删日敏感性，禁止结算后删掉不利样本 |
| PRED 预测 | [预测读集](../../codex-rs/hepta-agentd/src/intelligence_forecast_owner.rs)已有具体路径。固定九方案内，放宽为期望门槛后仍对三四月的提升树有硬依赖 | 在 HIA 生成候选差值和置信区间，先同输入比较线性、趋势、提升树和精确记忆，再比较等总预算。若只有均方误差改善，行动收费后未获益，保持父规则 |
| CTRL 控制 | [纽约一月](JANUARY_RESULTS.md)预定双规则对 M8 少省 8 点。新五期 HIA 只赢 M8 18/38，赢 GEPA 24/38 | 对照固定规则、按期、按站期、按日四种粒度。固定可见信息、读数和额外计算上限。单独估计同时过关概率、最差站点与尾险。任何一次结算后决定的例外只作上界 |
| ACT 行动 | [跨机计量](METER_RESULTS.md)有 2,592 个输出、5,184 条记录、591 份收据和 192 次恢复。两槽即使扣掉全部交换仍超时 | HIA 只产生有界动作和期望作用域。宿主按原时限执行、核账、冷恢复。拆测 A 的本机开销、任务退出和后台子进程，保留同步与读回，另测原 16 路并发 |
| VERIFY 核验 | [逐期结算](SEASON_RESULTS.md)在两台主机逐次复核。即使按期随机化能让所有平均要求同时满足，[实际一次联合成功率仍为零](SEASON_MARGINAL.md) | 数值端分别返回均值、严格胜计数、费用与拒绝理由。独立宿主逐个完整实现判定，未知与超时进入分母。比较重复付款、错位收据和替换 C 对当期 B 的影响 |
| LEARN 学习 | [五期规则继承](season_summary.json)五次 guard，零次内生更换。先前[两条继承链](MENU.md)中确有更换但随后落后固定二阶 | 先把可变对象限制为选择器或有界局部学习规则。固定父模型换改进器，再固定改进器换父模型。每代独立 B 与新的 C，加同预算展开搜索、固定更新、随机变动与不更新对照。两代都要在后续任务显示增益 |

## 正结果、反例和不能跳过的验收

1. [有限控制实验](EIGHTH_RESULTS.md)在 262,144 对生成环境上通过 18 项方向检验。换成同一 Q46 网络做[弃权消融](ONE_ABLATION.md)，六组平均回报均下降。第一项支持组合，不能单独归功于弃权。[整局混合律的证明](EPISODE_LAWS.md)得到约 0.10125 的最坏相对改善，限定在两个固定开发上下文与规定的整局混合。
2. [纽约整数证书](JANUARY_BOUND.md)逐项核对 3,058,874 个不等式。已知两城十期加纽约一月不可能用单一公共混合过门。[可见条件切换](ROUTING.md)在这批已揭示资料上以两个状态构造出解。HeptaRuntime 的 Colab T4 复核了前七种切换的 14 张矩阵，最终的同值条件由两台 CPU 各自枚举并核对原生 HIA。Kaggle 请求失败，未计作执行。
3. [西雅图时间外推](SEASON_RESULTS.md)五期都先提交方案再取数，GEPA 接受集合即使逐站期看过答案仍比两城固定规则多损失 876 点。单一高影响站期能消除这段差距，若此站期只能用原接受规则，其他地方至少需要八处例外。放开候选并不会自动解决事前可选性。
4. [普通任务](METER_RESULTS.md)96 槽齐全，94 槽达到四秒。严格正确采用 9 次、正确保持 5 次，57 次候选与父代动作相同。两机共用操作者、旧数据及受控响应，模型为实际训练的表格头。需要进一步证明普通守护进程中的实际所有者、独立任务分配和新任务净收益。原 16 路并发服务门仍缺同条件证据。
5. GEPA 在真实实现中使用有限候选和相同轨迹。**读数相同只控制信息预算。** 对完整公开 Agent 还要配平模型、工具、墙钟、设备占用、搜索、失败、审查与重放。按普通 Agent、普通加 NDU、Hepta、Hepta 加 NDU 四组，另对父代与改进器做两乘二交叉。把版本作用、单代能力差和改进器效应分开报告。

## 主干范围和近期变化

接续[上一批清单](main_episode_index.json)的 21,199 路径与 344,950,077 字节。本次基于 GitHub 逐提交区间差异，按文件名核对新旧对象、字节数和增删，并在[增量清单](main_dec27_index.json)保留新对象身份。下表是 main 的连续快照。研究分支的变更单独追踪。

| 主干提交 | 区间变动路径 | 总路径 | 按路径计字节 |
|---|---:|---:|---:|
| [26069b90](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/26069b90269ef3b66584c8d26677295daeb7a0b2) | 36 | 21,235 | 347,923,850 |
| [198f5d3c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/198f5d3ca2b9990d30324ad6f08abc34cf37ce7d) | 57 | 21,291 | 348,654,375 |
| [bf0c17ba](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bf0c17bac93e3cabe991dc5b399316f579554117) | 38 | 21,322 | 349,403,602 |
| [2f810e42](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2f810e42325f3f62a1a154f1bf48e18c3c60be58) | 17 | 21,339 | 349,634,121 |
| [be02ff2c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/be02ff2c7531e4d6d78022974bfcceecf5b89b91) | 13 | 21,352 | 349,859,344 |

[历史分支清单](DEC26_AUDIT.md)冻结时有 5,907 个头，见[文本覆盖](DEC26_TEXT.md)和[联合源码](DEC26_JOINT.md)。另在研究提交 [bafe5669](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bafe56691be3f08472cc172754eac6c3944c8c96) 从逐文件检查过的本地副本重建完整 codex-rs 子树，10,583 条路径、111,309,725 字节，Git 树为 `e970d583f4996f1b8a08af4137708332a1a921be`。路径与对象审计没有逐分支执行所有程序。以下仅为对主干记录的交叉审阅，不计作本分支新实验。

- [主干原生控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c1024d731ec166ea1ba421d9ef15415785da47c6/research/wsp_continuation_20261226_29b5/ELEVENTH_BATCH_FINDINGS.zh.md)有 127,458 次规则资格和 80 个旧输入的完整组合调用。实际收到过模型隐藏状态的范围仍需逐模型绑定。
- [HCSN 同任务导数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be02ff2c7531e4d6d78022974bfcceecf5b89b91/tools/hcsn/forward_reverse_cost_20261227/README.md)比较六个共享参数和 64 步，前向与反向数值吻合，完整中位时间 50.269 对 45.555 毫秒。前向不具有本例速度优势。
- [总误差方案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be02ff2c7531e4d6d78022974bfcceecf5b89b91/tools/hcsn/feasible_target_control_20261227/RESULT.md)总平方误差下降 92.55%，风险通道误差反升 76.48%。[共同下降](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be02ff2c7531e4d6d78022974bfcceecf5b89b91/tools/hcsn/pareto_shared_control_20261227/RESULT.md)保护两路后总降幅仅 0.17%。[共同曲率方案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/be02ff2c7531e4d6d78022974bfcceecf5b89b91/tools/hcsn/curvature_pareto_control_20261227/RESULT.md)两路分别下降 11.61% 与 25.37%，八次都选风险端点。Hepta 的学习器应把保留约束、风险与性能逐项核验。共同改善本身也不能证明学会了动态混合。
