# 原目标的证据状态与下一步

状态快照：**2026-12-06 11:02 America/New_York（16:02 UTC）**。这是持续工作中的检查点，不是完成声明。首个 Agent 为 **Hepta**，**x230 主机、Mac fallback**。入口、运行环境与接入问题由工作进程继续解决，不再等待用户提供启动命令。没有创建每小时续研任务。

本文件只把有明确来源的有限结论标为通过。源码库存扫描、静态审阅、原生测试、真实 provider 调用、统计证明和生产能力分别记录，不能相互替代。“全部 blocker 闭合”“已持续20小时运行”或“新 foundation model 已形成”均没有在此快照中得到证明。

## 1. 正在贯通的真实路径

| 层次 | 已有证据 | 仍需完成 |
| --- | --- | --- |
| x230 / Mac 原生构建 | 两主机基线已校验；Mac 已从精确 Auth `49d2746` 成功构建新 Agentd，原 cargo 147.213秒、exit0，独立二进制哈希保留 | [#8067](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8067) 共同版本的精确对象导入、完整构建与限定资格 |
| 实际外部 Hepta CLI | Mac 首次真实请求成功，完整事件与 final action 原样保留，30.105秒；仅作描述性捕获 | 该旧CLI记录不能被倒签成新的 native Memory/ModelUpdate 来源 |
| 原生 final answer | [#8060](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8060) 的同连接、thread、turn、item与明确final阶段绑定已通过10项原生测试 | 由真实当前 Agentd 的一次新调用产生并消费 |
| 关键事件解码 | [#8062](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8062) 已验证已知关键事件解码失败终止、未知可选事件兼容；5个client测试及真实driver场景通过 | 保持在共同运行版本中 |
| ChatGPT凭据借用 | 6个边界测试组及2个实际 Fleet/Supervisor/Agentd/driver mock 场景通过；fix/fmt/范围恢复和完整证据已发布至 [#8066](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8066)、[#8065](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8065) | 在共同版本的真实启动中消费显式借用能力；OAuth刷新未资格验证 |
| 真实操作二进制 | [#8063](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8063) 的库/实际进程合成路径通过；Stage02正常子场景曾完成捕获→ModelUpdate→严格读回；冻结8任务纯输入预检已单独exit0 | Stage02原三轮整体均失败；须在Mac共同版本完成两个限定用例及真实teacher批次，不能用子场景替代整体通过 |
| Memory冷恢复 | [#8064](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8064) 已用真实registry、时钟、SQLite和外部CurrentCut完成8个边界测试；最终可见性收紧版本另编译并过1个相关用例 | 实际operator组合与部署；Pending的认证协调恢复仍未实现 |
| 模型更新 | 真实Memory授权、action-only更新、strict journal及同次冷读回在合成场景中已连通；value/uncertainty冻结、候选DENY_ALL | 真实teacher形成的新样本是否产生更新及能否通过retention，必须原样观察，不按结果改任务 |
| 用户采用与长期在线 | 存在版本、权限、恢复和证据组件 | 真实使用流中的连续采集、独立收益评估、用户采用、跨用户迁移与持续容量仍未完成 |

Stage02已实现FIFO非阻塞拒绝、整批16KiB发行帧容量预检和Q24重复输入前置拒绝；其共同源码在 #8067 封存，不能仅因编译成功就称所有边界已通过。真实8输入纯预检在明确不存在的socket上完成，8项/8个不同Q24，未启动owner、未连接endpoint、provider调用为0。原生驱动合法的 `Some([])` 环境字段与凭据守卫不兼容问题已进入Auth真实driver测试覆盖。

三轮desktop Stage02原任务均完整保留：第一轮为编译/共享旧构件问题，0个测试、0个provider调用；第二轮运行2个测试均失败，正常二进制子场景完成后，错误endpoint子场景先在Memory初始化遭遇尚未解释的authority unavailable，另一个测试缺少父目录，实际产生12个合成provider调用；第三轮重新编译后，2例均在等待Agentd AppServer socket时超时，本轮provider为0。实际观察到第三轮宿主磁盘IO阻塞，不能据此宣称第二轮authority错误的根因已经证明。没有放松时钟期限或将提前失败算成endpoint拒绝成功。

共同候选 #8067 的 `780177fcc42ea65f4410d14116d9c342ab3dc871` 显式组合Operator、CurrentCut、Auth和launcher v4，89个实际改动路径逐SHA核实，ColdRoute四源保留。Launcher只完成真实Mac格式处理，六项测试待执行。其实际Git对象包已由index-pack和verify-pack验证，Mac导入仍在进行；未因此声称服务已启动。

Memory原测试后fix命令成功，但范围检查正确令原整体job以exit1停止；旧文件的自动修改已精确恢复，失败日志完整保留。最终1例编译验证不被写成重跑了全部8例。类似的原生失败、未知任务状态及后续恢复都保持各自原身份。

## 2. 当前训练到底能学什么

目前已接入的是一个冻结语义的14维结构化决策编码与两个动作的Cell head。任务自然语言会进入teacher提示，但并不自动进入这个14维学生表示。仅让它从结构化分数、风险和置信度学习选择，不能据此宣称学生理解任意代码上下文或拥有语言模型能力。

八项真实接入任务已经在 [research commit b44c280](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b44c2807a0f3686d378530981730b5ef720aef3a/qualification/decentralized_learning_20261206/operator_live_tasks) 冻结为5项训练、3项retention。两个候选都是只读审计判定；不会执行题目中的危险提议。效用分数来自显式operator先验，不是已测外部效用；题库也不是独立评估者。真实teacher的分歧、拒绝、失败和NoUpdate都会保留。

要扩展到用户任意Agent轨迹，还缺有版本语义的内容表示、学生自身状态分布下的纠正、环境真值或可信反馈、可验证的跨来源迁移，以及持续更新中的遗忘与收益评估。已有固定表示闭式解能降低其中一部分更新成本，不能消除这些缺口。

## 3. Neural Circuit 的已证结论与正在执行的诊断

已有事件通信fresh比较完整保存在 [b44c280](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b44c2807a0f3686d378530981730b5ef720aef3a/qualification/decentralized_learning_20261206/event_message_quality_results)。程序父体在两种精度和两种分布上获得有限相对改善，但所有密集等价门槛及绝对MSE门槛均未通过。不能仅报告较好的均值来删除失败分支。

新增静态推导核对了12个既有父体没有直接source-value旁路，并严格区分实际收包T、标量驱动U、终态H、投影Z和读出类。若源值从未在截止前到达，任何接收端编辑或更强读出都不能恢复它。periodic8在wide、late上的条件总体MSE下界分别为 \(\sigma_w^2/9\) 与 \(\sigma_l^2/2\)。这些是带明确独立性、时序和遮罩前提的定理，不是从一次拟合失败估计出的下界。

接收端诊断源码在 [35d9496](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/35d9496f8ac5bf6a92db458d7eed7f0263a19159/qualification/decentralized_learning_20261206/information_readout_receiver) 冻结后已推进至以下实际状态：

- 72个物理情况的receiver-only资格已经完成：792项逐bit检查和3项边界拒绝均通过，原18.4527秒结果与完整证据已发布至 [53941f8](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/53941f8814ba8ffc7279a2d01b2ddfc8940f5f0d)。
- 固定候选拟合已经完成，原297.474秒：576个固定基底网格、1,152次SVD、1,728组双分支候选；无fresh。随后只读审计核对3,456个预测、1,152个标准化表检查和576个first-min选择，未重拟合。
- 全部1,044个成员加closure已经在原宿主封存，seal为 `8b403bf9d62bf8dc7186c587a47ee0727970c9fb0cd1b5ce52221b31ac787f1e`。13份无损分片中9份已实际保存为Git blob，余4份传输中。完整发布前仍不释放fresh。
- fresh审计源码已另行冻结并独立审阅，只复核封存数据、固定头预测和原replay guards；AST检查完成，fresh尚未生成。未来12,288个唯一fresh任务跨父体/策略复用，不能按forward次数累计独立样本。
- 原parent训练继承的102次BP及其他成本仍在账本内。闭式读出阶段的0 BP不能改写成全系统0 BP。

逐消息T读出的条件推导已发表于 [d242664](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d2426642836a32cb010709bc9ed99ad4f5f651e6/qualification/decentralized_learning_20261206/information_readout_receiver_review)。新的具体NumPy实现、协议与独立静态审阅位于本目录的 `streaming_readout/`：只比较封存的144个T-head开发读出，保持FP32标准化、真实time/port/receipt、t30本地query因果，用FP64累加减少稀疏消息的重复计算。原参考必须匹配封存预测；数值重排误差、编译成本、模型表、实际消息更新、单条/批量计时均记录。源码4文件43,646B已按原哈希恢复并封存，**本项实验尚未执行**，未承诺提速。

HIA固定版本 `0de5657` 支持整数、布尔、带边界检查的buffer以及CFG控制，尚无本研究所需FP32/FP64、tensor或cos原语。完整资源静态预算对CFG cycle拒绝，另一个call-depth证明不等于CPU/tick/native stack有界。消息codec、版本与receipt合同可继续实现，浮点内核、精化证明与实际网络开销不能由现有ABI自动推出。

### 权重编辑已经解决和没有解决的部分

新增[在线编辑代数](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c88b03c278894b5ff6498948bc60c61c27460198/qualification/decentralized_learning_20261206/online_edit_algebra_results)以精确有理数执行24种来源顺序、384个插入前缀和128个删除步骤。固定prior/基底/目标下，递推与批量解的权重和逆矩阵相等；逐批把新parent作为prior的24种结果全部不同。局部权重平均、重复prior、事件重新命名与错误标准化惩罚均有实际反例。结果并未实现新的原生递推求解器，也没有给出真实训练速度优势。

新增[顺序稳定性证明与反例](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d2426642836a32cb010709bc9ed99ad4f5f651e6/qualification/decentralized_learning_20261206/online_edit_stability_results)区分总体二阶矩、实际样本Gram矩阵与条件激励。精确枚举65,536条长度16的独立路径，某条路径使更新范数2超过总体矩所声称的32/17常数界；共享隐藏状态的相关路径更不能直接套独立界。修正版给出无激励的有限时域界、经验Gram条件界及明确条件独立/激励下的累计概率预算。它没有为真实Hepta数据假设一个未测的激励下界，也没有把权重范数稳定当作任务质量或闭环Circuit稳定。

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

当前原生队列为：共同源码精确导入Mac → 构建共同codex/Agentd/operator/launcher → 两个operator和六个launcher限定测试 → 实际launcher ready回执 → 使用真实UUID/generation/socket的新teacher批次 → Memory/ModelUpdate/journal及冷读回核验。实例目录、测试provider和原用户会话分别保持明确身份；真实批次的分歧/失败/NoUpdate不按结果重采样。

研究队列同步封存receiver候选原始证据，再释放独立fresh；逐消息读出计算资格使用已封存开发数据，另立原命令与结果目录，不修改原研究门槛。临时目录消失、SSH读取失败和原API401均保留原身份；已经完成的实验不会因此重新运行。

截至16:00 UTC，#8067的6项GitHub检查均queued。排队不是通过，也没有猜测排队原因；原生执行回执与远端CI各自保留范围。最新两项精确数学实验和所有失败结论已经发布；没有以空转或定时任务替代推导、实现与验证。

持久frontier仍有16MiB历史上限和完整历史验证成本。长期高频训练、压缩、故障协调恢复、独立主机迁移与真实20小时容量均没有由当前短批次验证。后续必须用实际工作负载和实际时间证明，不能用空转时长代替。
