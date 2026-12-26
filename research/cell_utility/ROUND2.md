# 第二轮进展与采用条件

2026-12-24 · [两仓基线和边界](AUDIT.md) · [第一轮报告](README.md) · [本地接入示例](host/README.md)

**目前可以给明确授权的宿主提供本地影子学习。** 接入方获得离线训练用的可见动作与反馈，预测下一步，保留旧版本，撤回来源并重算。对话正文、凭据与交易参数不进入这条训练管线。用真实公开模拟轨迹验证了回调和复算。没有接入真实用户、发布模型、动用资金或改变共识。以下实验不能证明一个通用基础模型会自发产生。

### 新增实测入口

| 要核实的问题 | 已有证据与限制 |
| --- | --- |
| 用户能否边用边学 | [前台与后台](host/INBOX.md)和[按任务批量接收](host/BATCH.md)把观察、采纳和建议分开。可见事件必须由获准宿主提供。 |
| 对自然语言真的有用吗 | [27 类校准](language/GATE.md)和[独立确认后的零售续接](language/CHAIN.md)中，配平模型能完成 91/94 次应改写操作，但误提 6 次取消。三路一致没有误提取消，却只完成 53 次。 |
| 何时值得连成回路 | [原生路由](transfer_domain/dispatch/README.md)、[反馈缓存](transfer_domain/dispatch/feedback/README.md)和[跨重启撤回](transfer_domain/dispatch/feedback/lifecycle/README.md)各解决不同问题。跨版本复用会影响正确性，端到端时延还含重放。 |
| 能否把多模型固化为单个学生 | [历史蒸馏](transfer_domain/distill/README.md)能近似复现六路判断，却落后于只用近期 16 个任务的配平单头。[事后可表示性](transfer_domain/distill/diagnostic/README.md)不保证新任务泛化。 |
| 神经元的额外作用是什么 | [贯通实验](neuro_joint/README.md)在两种教师上复算从 Sparse 到 HIA 再到 CellHead 的全路径。[阈值与抑制](neuro_joint/adaptive/README.md)给出方向不同的迁移结果，尚无统一胜出的机制。 |
| 直接编辑与 BP 的距离 | 看下文第四节。已在固定读出直接生成非对角权重。隐藏层、跨词表迁移和模型主体仍需独立证据。 |
| 可否按在线动作直接结算 | [109 个来源的真实删除重训](attribution/README.md)中，双头模型有 74 次域内准确率发生变化，而整体最小余量不变。单项净贡献还缺独立受益人、成本与授权。 |

## 一、只接助手端，会看到什么

最影响结论的差别是宿主到底能看见哪些事件。研究里的事件总线能看到模拟用户自己使用工具。若只接收面向助手的返回，多个结论改变。下表优先采用较窄视角。档案生成时的完整服务代码尚未验证，过滤实验有条件地模拟这种接入。

| 问题 | 观察 | 决定 |
| --- | --- | --- |
| 外域能否直接继承角色分工 | o4-mini 电信二分类中，双头相对单头从总线视角 −0.67 个百分点变成助手视角约 −0.27，后者的区间覆盖零 | 先保留共享读出，不能凭角色数量增加容量 |
| 旧权重是否提供额外信息 | 同样 16 个本地任务，先验作中心相对从零拟合，o4-mini 约 +3.01 个百分点，GPT 约 −3.85 | 分行为来源比较，保留无迁移基线 |
| 多专家切换有用吗 | 主顺序下六头固定分享 67.26%，最佳固定头 67.53%。切换在完整总线中曾有正收益 | 不给切换器固定奖励，计入历史复算成本 |
| 自动分裂与剪枝有用吗 | 滚动单头 86.902%，自动树 86.898%，固定角色双头 87.017%。平衡权重单头能将少数类命中从 26.825% 提至 75.589%，总命中降到 77.511% | 把错误类型与动作代价纳入约束，避免只追平均命中 |
| 记忆分区能恢复技能吗 | 按过去多数动作分队，旧流程再次出现时部分指标改善。乱序下 o4-mini 从单队列 82.51% 降到 59.74% | 序列相关性不能代替场景识别 |

每条流重复 98 个任务的不同流程，按任务和流程组合计分。数字是历史动作模仿，不能解释为任务完成率。助手侧详见[消息过滤与开场提示](transfer_domain/VISIBILITY.md)、[同一回路复算](transfer_domain/VISIBLE_STREAM.md)。只记住开场动作类型就能获得 85.01% 与 87.19% 总命中率，少数类却仅为 0% 与 2.25%。评估协议同时改变了模拟器与教师实现，不能把差异全部归入学习。

原始资料包括[零样本](transfer_domain/README.md)、[先验与遗忘](transfer_domain/ADAPT.md)、[切换界](transfer_domain/SWITCH.md)、[频率对照](transfer_domain/BASE.md)、[滚动生长](transfer_domain/PLASTIC.md)和[分区记忆](transfer_domain/RECALL.md)。这些原始研究采用完整事件序列。

## 二、从回调到终态

1. [本机宿主](host/README.md)将学习与建议分开授权，检查用途、到期与版本。公开模拟 872 条轨迹，经 24,637 次训练回调，成功 631 条、7,725 步。影子回放 5,500 个回调中，2,530 个有对照的决策均复现原生结果。接口只给动作名，不生成参数或调用工具。
2. [独立决策的零售学生](student/RESULTS_A.md)在隔离数据库里操作，身份绑定、订单参数、确认、越权保护和终态检查由外部代码负责。两教师加 33 次首错纠正，成功从 752 提到 1,112，分母为 2,156。执行器拦截 736 次错误写入提议。只看未授权落库为零会高估学生本身的可靠性。
3. [表达迁移](student/RESULTS_B.md)用另一批 154 个模拟账户。熟悉表达下，19 个状态查询的准确性可由查表复制。未知词或冲突否定下覆盖头完全弃权，完整任务成功率为零。主动和被动同为 19 个标签不意味着同样的采集成本。
4. [撤回后的纠正依赖](federation/README.md)说明删掉一个教师的统计量仍然不够。学生访问的状态随父版本而变。撤回后只保留 GPT 并重采纠正是 1,204 个成功任务，保留原纠正会显示 1,410 个。真实用户未必能重现旧反馈，不可复算的后代要停用。

[独立客服语料](language/README.md)检验了 5,796 条请求的主题识别。每类 64 个标签时，SVD 的四类宏召回比原关键词高，但 5,235 条其他主题中有 756 条被误送，未过联合判据。

## 三、并发、隐私与所有者

- [多进程撤回](withdrawal/README.md)的强校验模式以断联期间无法服务为代价，52 次均未返回旧版本。允许 100 毫秒和 300 毫秒租期时，分别出现 10 和 30 次旧读。不能远程保证已导出的副本被销毁。
- [最小分片](federation/minimal/README.md)用 24 个一次性 Rust 进程，按来源拆分，每个工作进程只得到数值行。1,386 行中仍有 746 行仅凭特征可在公开字典中唯一对应某项模拟任务。去除身份字段不提供匿名保证。
- [汇总发布](federation/release/README.md)对重复发布、批次与撤回做联合计量。差分会泄露单项贡献。72 项设置均未通过原有任务门槛。[维度与规模](federation/release/scaling/README.md)中，60 个公开档案任务的 32 项比较全部失败。合成放大规模不代表新增真实独立参与者。低维压缩只能在部分发布预算下改善效用。

## 四、直接编辑与 HIA

[非零父版本检验](transfer_domain/EXACT.md)用 HIA 对 12 个读出各 130 个残差独立复算。错误父版本只要同步重算残差也能通过算术检查。另用整数消元、有理回代验证 24 个头共 3,120 个舍入系数。HIA 适合固定数值契约，权重所有权、观察权限与真实泛化需要分别核验。

[无梯度研究](gradient_free/README.md)及其[单列交换](gradient_free/G4.md)、[标签间隔](gradient_free/G5.md)、[组内投影](gradient_free/G6.md)显示，低质量门槛可能有时间收益，98% 目标上未稳定替代 BP。[30 个未见意图](gradient_free/CLINC.md)中，直接岭回归 64.51%，全 BP 63.87%，隐藏层直接编辑 59.81%，最后一种未达预设门槛。前两者差距不足以断言优越。

[60 类扩到 120 类](gradient_free/CLASS_STREAM.md)时，批量累计用时 15.58 毫秒，逐行递推 589.60 毫秒，共享特征准备另需约 2.15 秒。旧类 79.28%，新类只有 18.22%。[保留推导](gradient_free/RETENTION.md)显示旧类排序变化和新类竞争均会导致忘记，保留充分统计量不等于保留全部正确预测。

[同维表示对照](gradient_free/REPRESENTATION.md)发现用固定字符哈希替换早期冻结的词表与投影，新类达到 72.25%，旧类降到 72.42%。同一表示上，直接解与同一目标的梯度法得到相同的准确率。主要改进来自表示。

### 原生 HIA 已经直接生成权重

[独热更新](hia_online/README.md)复现了零售 B 的 19 状态学生。[带交叉项二元解](hia_online/PAIR.md)的 128 组系数中，35 组舍入后仍可改进。[精确网格修正](hia_online/GRID.md)完成了这 35 处修正，但两组面板没有预测改变。把 64 个局部模型相加仍会退化为总是调用工具。

[联合消元](hia_online/JOINT.md)保留全部 65 个坐标，七种来源组合的 110,985 次历史比较均复现联合浮点参考决策。HIA 内核约 15 至 23 毫秒，NumPy 浮点求解约 48 至 70 微秒。两者数值契约不同。[同目标计时](hia_online/SPEED.md)将 7,725 行分 16 批，向量化累计统计再直接求解约 4.3 至 4.5 毫秒，累计统计加共轭梯度约 20 至 21 毫秒，逐次回读全部历史行约 324 至 510 毫秒。所有批次量化权重相同。现有优势来自同一冻结表示上的合并和求解算法，不能推论 HIA 本身加速了深模型学习。

### 多类别和精确撤回

[完整编辑研究索引](gradient_free/INDEX.md)收录高维稀疏表示、来源统计与迭代求解的数值对照。[12,000 行对偶分解](gradient_free/CHOLESKY.md)在两种表示中相对限步迭代分别只改 1 和 0 个判断，却揭示了不可忽略的求解残差。[固定表征的删除实验](gradient_free/removal/README.md)中，仅删除 10 类中的部分正例会改变另外 140 类全部读出列。只替换有正例的列会留下 14 个不同判断。若后续还要继续训练，应比较[可重复使用的三角因子与重解](gradient_free/removal/factor/README.md)。删除 100 行时，扣除预存统计再重解比连续秩一更新更快。

## 五、研究用的有用功判定

以下链接固定到 [Chain 研究提交](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/ae5a4850fcf393e88cc6f8a3ca208ac7dabbae1f)。没有使用已暴露的 55 个组重新申请额度。其后新做的所有公开任务也已暴露，独立挑战方须自行排除。新增的可选配置在下方列出。老入口仍不自动排除新面板，所有入口都依赖真实、完整的外部登记。

- [条件均值检验](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ae5a4850fcf393e88cc6f8a3ca208ac7dabbae1f/qualification/trajectory-useful-learning/CAPACITY_V3.md)在相同增益下对方差非常敏感，且漂移可造成时间目标错位。先确定要评价整个时期还是每次条件收益。
- [有限总体检验](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ae5a4850fcf393e88cc6f8a3ca208ac7dabbae1f/qualification/trajectory-useful-learning/capacity_v3_finite.md)给出任意顺序下的最坏尾部界。只有独立保证均匀无放回时才能使用额外统计提前量。程序不能从位置记录证明抽样无偏。
- [原生持久化](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ae5a4850fcf393e88cc6f8a3ca208ac7dabbae1f/qualification/trajectory-useful-learning/capacity_v3_owner.md)实测跨进程冲突、对象缺失和重复提交。提交与检查点导出之间的故障会留下未知状态。
- [预登记恢复](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ae5a4850fcf393e88cc6f8a3ca208ac7dabbae1f/qualification/trajectory-useful-learning/capacity_v3_intent.md)在提交前固定请求和唯一后继，独立进程核对后能恢复该类未知提交。共同回滚仍会丢失证据。同一机器的独立进程不足以证明跨故障域的托管。

### 新配置与原有入口的差别

- [已用材料](recheck/exposure.json)含 25 份输入版本与 114 个电信任务。Chain 的[来源表](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/991df3e4f2a59d3898769c1b6b41ed98490c0b12/qualification/trajectory-useful-learning/PUBLIC_INPUTS.md)同步保存相同字节。新配置在冷重放和写入前检查来源，不能识别伪造的新登记。
- [恢复实验](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/991df3e4f2a59d3898769c1b6b41ed98490c0b12/qualification/trajectory-useful-learning/PUBLIC_INPUTS_INTENT.md)在只换掉未决后继锚时先用副本预演，原先会先写入 1,461 字节再拒绝确认的路径现为零写入。这依赖未同时回滚的前序证据。
- [固定总体复核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/991df3e4f2a59d3898769c1b6b41ed98490c0b12/qualification/trajectory-useful-learning/public_census.md)允许任意顺序，保留最差剩余损失。故意偏排第 14 组发生统计越界，保守算法仍待定，最终真实余量为零。不同正对照第 17 组可确认。
- [未知删除边际](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/991df3e4f2a59d3898769c1b6b41ed98490c0b12/qualification/trajectory-useful-learning/public_attribution.md)显示同一整体收益并不唯一决定个人价值。上面的 109 个删除实验只报告模拟训练任务的可观测变化，尚不含可计费成本。

**采用仍须满足的条件**包括真实用户和数据来源授权、长期混合负载下的闭环成功、与最强低成本基线的比较、端侧隐私预算、独立消费者首次使用、外部持久化与未暴露挑战。任何单项实验的通过都不会启动结算。
