# 原目标的证据状态与下一步

状态快照：**2026-12-06 09:36 America/New_York（14:36 UTC）**。这是持续工作中的检查点，不是完成声明。首个 Agent 为 **Hepta**，**x230 主机、Mac fallback**。入口、运行环境与接入问题由工作进程继续解决，不再等待用户提供启动命令。没有创建每小时续研任务。

本文件只把有明确来源的有限结论标为通过。源码库存扫描、静态审阅、原生测试、真实 provider 调用、统计证明和生产能力分别记录，不能相互替代。“全部 blocker 闭合”“已持续20小时运行”或“新 foundation model 已形成”均没有在此快照中得到证明。

## 1. 正在贯通的真实路径

| 层次 | 已有证据 | 仍需完成 |
| --- | --- | --- |
| x230 / Mac 原生构建 | 两主机都已从精确 `22e1d3d` 源码生成并校验 Hepta、Agentd、worker；Mac基线三二进制已独立保全 | 构建包含新接入组件的共同运行版本 |
| 实际外部 Hepta CLI | Mac 首次真实请求成功，完整事件与 final action 原样保留，30.105秒；仅作描述性捕获 | 该旧CLI记录不能被倒签成新的 native Memory/ModelUpdate 来源 |
| 原生 final answer | [#8060](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8060) 的同连接、thread、turn、item与明确final阶段绑定已通过10项原生测试 | 由真实当前 Agentd 的一次新调用产生并消费 |
| 关键事件解码 | [#8062](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8062) 已验证已知关键事件解码失败终止、未知可选事件兼容；5个client测试及真实driver场景通过 | 保持在共同运行版本中 |
| ChatGPT凭据借用 | 6个唯一边界测试组、2个真实 Fleet/Supervisor/Agentd/driver场景已通过；两个driver场景使用mock provider | 原job的fix/fmt及范围恢复收尾、发布组件、实际Mac启动；不复制凭据、不改变用户会话目录 |
| 真实操作二进制 | [#8063](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8063) 的库和真实进程合成provider训练路径通过；stage02二进制候选已形成 | stage02的两个原生二进制场景、冻结8任务的纯解码预检、实际teacher批次 |
| Memory冷恢复 | [#8064](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8064) 已用真实registry、时钟、SQLite和外部CurrentCut完成8个边界测试；最终可见性收紧版本另编译并过1个相关用例 | 实际operator组合与部署；Pending的认证协调恢复仍未实现 |
| 模型更新 | 真实Memory授权、action-only更新、strict journal及同次冷读回在合成场景中已连通；value/uncertainty冻结、候选DENY_ALL | 真实teacher形成的新样本是否产生更新及能否通过retention，必须原样观察，不按结果改任务 |
| 用户采用与长期在线 | 存在版本、权限、恢复和证据组件 | 真实使用流中的连续采集、独立收益评估、用户采用、跨用户迁移与持续容量仍未完成 |

stage02准备中已修复三个具体入口问题：FIFO配置可能阻塞、整批Issued授权记录可能超过既有16KiB帧上限、Q24相同输入过晚才发现。它们在本快照中仍属于**待原生资格验证的修复**。原生驱动合法的 `Some([])` 环境字段与凭据守卫不兼容的问题，已进入上述真实driver测试覆盖。

Memory原测试后fix命令成功，但范围检查正确令原整体job以exit1停止；旧文件的自动修改已精确恢复，失败日志完整保留。最终1例编译验证不被写成重跑了全部8例。类似的原生失败、未知任务状态及后续恢复都保持各自原身份。

## 2. 当前训练到底能学什么

目前已接入的是一个冻结语义的14维结构化决策编码与两个动作的Cell head。任务自然语言会进入teacher提示，但并不自动进入这个14维学生表示。仅让它从结构化分数、风险和置信度学习选择，不能据此宣称学生理解任意代码上下文或拥有语言模型能力。

八项真实接入任务已经在 [research commit b44c280](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b44c2807a0f3686d378530981730b5ef720aef3a/qualification/decentralized_learning_20261206/operator_live_tasks) 冻结为5项训练、3项retention。两个候选都是只读审计判定；不会执行题目中的危险提议。效用分数来自显式operator先验，不是已测外部效用；题库也不是独立评估者。真实teacher的分歧、拒绝、失败和NoUpdate都会保留。

要扩展到用户任意Agent轨迹，还缺有版本语义的内容表示、学生自身状态分布下的纠正、环境真值或可信反馈、可验证的跨来源迁移，以及持续更新中的遗忘与收益评估。已有固定表示闭式解能降低其中一部分更新成本，不能消除这些缺口。

## 3. Neural Circuit 的已证结论与正在执行的诊断

已有事件通信fresh比较完整保存在 [b44c280](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b44c2807a0f3686d378530981730b5ef720aef3a/qualification/decentralized_learning_20261206/event_message_quality_results)。程序父体在两种精度和两种分布上获得有限相对改善，但所有密集等价门槛及绝对MSE门槛均未通过。不能仅报告较好的均值来删除失败分支。

新增静态推导核对了12个既有父体没有直接source-value旁路，并严格区分实际收包T、标量驱动U、终态H、投影Z和读出类。若源值从未在截止前到达，任何接收端编辑或更强读出都不能恢复它。periodic8在wide、late上的条件总体MSE下界分别为 \(\sigma_w^2/9\) 与 \(\sigma_l^2/2\)。这些是带明确独立性、时序和遮罩前提的定理，不是从一次拟合失败估计出的下界。

下一项诊断已在 [35d9496](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/35d9496f8ac5bf6a92db458d7eed7f0263a19159/qualification/decentralized_learning_20261206/information_readout_receiver) 封存，尚未报告任何运行成功：

- 6模板、2父体、3既有通信策略、2匹配任务律，共72物理情况。
- 首先执行receiver-only逐bit回放守卫；只接收实际载荷、收包时刻/端口、局部query，不加入源值、marker、onset或event-kind。
- 守卫通过并封存后，比较Z/H/U/T的affine与固定64维Fourier扩展，三项预声明ridge值。1024训练样本按query各512个，仍报告实际数值秩。
- 所有候选与选择先发布，再另进程生成fresh；总共12,288个唯一fresh任务，跨父体/策略共享，不能按forward次数夸大独立样本量。

HIA可以承担类型、顺序、codec、版本、预算和deadline合同；已有整数/布尔/缓冲区ABI及解析测试并不等于浮点训练后端或跨网络精化证明。新增消息元数据、时钟、重传和认证成本仍须实际计入，不能把原12字节逻辑payload当总网络成本。

## 4. 有用性与链安全

[连续有用性证书](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0219717c5557e8cefd17ec34e4ce3f7cb4563849/qualification/decentralized_learning_20261206/sequential_usefulness) 给出了固定候选、明确任务分布与有界损失下的条件统计证明。精确有理数实验用10行有限概率律核对实现；4个原假设行均低于5%误报界。相反，20个独立候选分别重置同一预算可产生56.7530%的至少一次误报；本次结果出来后选择有利证据可产生99.4091%的误报。

这层结果尚未接成原生独立评估服务。来源真实性、任务新鲜性、评估真值、无遗漏、不可回滚预算和唯一消费仍需各自完成。它不证明物理训练成本，也不能授权链共识权重。

Trillionnium-Chain的 [#1070](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1070) 在 `f8b0bdc` 保持 **HOLD_NO_GO**、`production_activation=false`、实际风险为null。以下13项仍明确开放：

| 类别 | 未闭合项 |
| --- | --- |
| 资源与credit | adversarial-credit-tail；all-legal-resource-cost；mixed-resource-calibration；time-target-credit |
| 诚实进展与网络 | honest-progress-tail；complete-delivery；dynamic-participation；joint-initial-state |
| 共识组合 | chain-growth；chain-quality；common-prefix；lifetime-composition；native-to-model |

已有条件尾界、成本包络、pacer映射及风险账本推导必须与实际原生前提相接。测试通过、求解很快、重放轨迹或签名有效，都不能把这些空参数变成已证明值。按“如果用了BP本来会花的FLOPs”记chainwork尤其不成立：被直接编辑省掉的成本没有实际支付。

## 5. 持续推进顺序

当前原生队列为：凭据组件收尾 → 操作二进制资格与8任务纯预检 → launcher资格 → 精确共同源码组合 → Mac构建并启动 → 新真实teacher批次 → Memory/ModelUpdate/journal与冷读回核验。源码传送、临时目录和原生任务出现未知状态时，先查询原任务身份；不以新身份重新执行潜在重复调用。

研究队列同步进行receiver回放、固定候选拟合、封存和fresh比较。有限负结果用于定位下一步，不修改既有门槛来制造通过。

截至14:30 UTC的远端CI只读结果：#8063、#8064各6项queued；Chain #1070为2项success、43项queued。排队不是通过，也没有据此猜测排队原因。原生执行回执与GitHub CI各自保留范围。

持久frontier仍有16MiB历史上限和完整历史验证成本。长期高频训练、压缩、故障协调恢复、独立主机迁移与真实20小时容量均没有由当前短批次验证。后续必须用实际工作负载和实际时间证明，不能用空转时长代替。
