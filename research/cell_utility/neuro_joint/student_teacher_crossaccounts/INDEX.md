# 三端教师迁移、额外信息计价和逐户收益索引

**结论到逐户验算为止。** 同伴通信在某些任务上能改进本地预测。已有结果不能证明多教师必然胜过同预算单教师，更不能证明系统已自主生成通用回路。在六份已见档案上，要求没有一个诊断账户提高提醒费用时，现有 80 项部署方案的任意混合都不能给出严格正的平均节省。判定针对已列的信息、计价和统计单位。未发出真实业务指令，未接入真实账户或支付任何报酬。

## 先分清证据

* **新增模拟样本**在抽样前固定生成器、策略和评分，再独立取种，先封动作。训练示范仍来自以前的模拟档案。设备、图书和电信的新任务均为生成器任务，不代表新的人类会话。换词或重标同一个潜变量的条件只测映射偏移，不算独立领域。
* **公开律推导**使用已知生成规则做穷举、递推、界和反例。已知分布、最优门表、可买信息目录和允许重置都是各自结论的假设。重复积分不会增加独立样本数。
* **已见档案回放**只用[六个冻结来源](../../inputs.json)。GPT-4.1、Claude 3.7 Sonnet 和 o4-mini 在 τ² 模拟环境产生了实际模型消息。航空 6 个诊断户有 436 个合格步骤，零售 23 个有 2,643 个。训练户与诊断户分离，但研究人员此前已看过档案结果。配对、排列、家庭平均、动作摘要和独立实现复核都不能恢复盲测独立性。

## 一、同预算的跨任务与通信

以下生成任务均以完整目标集合命中衡量，读取定价和包大小按各自计划。不同训练来源数量、不同候选路径数量、不同反馈预算和不同运行进程数必须分开看。

| 问题 | 预案与证据 | 结论或限制 |
| --- | --- | --- |
| 三端跨服务是否普遍胜出 | [原计划](../student_teacher_crosscell/PLAN.md) · [新样本](../student_teacher_crosscell/README.md) · [完整律计划](../student_teacher_crosslaw/PLAN.md) · [积分](../student_teacher_crosslaw/README.md) | 设备与图书各 8,192 个合成户，十项同时下界均未过。换词后有明确反例 |
| 单源是否也能搜索门表 | [排列计划](../student_teacher_crossmix/PLAN.md) · [27 配置](../student_teacher_crossmix/README.md) · [同额搜索计划](../student_teacher_crossmenus/PLAN.md) · [同额结果](../student_teacher_crossmenus/README.md) | 72 条匹配示范下两个双源配置只胜指定的单源路径。允许对手同等搜索，四条件共同优势消失 |
| 共享在线回执是否值得 | [原计划](../student_teacher_crossonline/PLAN.md) · [新面板](../student_teacher_crossonline/README.md) · [上界补充](../student_teacher_crossonline/BOUND.md) · [时序计划](../student_teacher_crossquota/PLAN.md) · [时序上界](../student_teacher_crossquota/README.md) | 三个进程共享回执胜过仅本机更新，却输给不读回执的旧表。公开时间表和真实时序未知须分开 |
| 能否安全回退，门表成本是否相同 | [保守计划](../student_teacher_crossguard/PLAN.md) · [保守门表](../student_teacher_crossguard/README.md) · [等字节计划](../student_teacher_crosscap/PLAN.md) · [等字节结果](../student_teacher_crosscap/README.md) | 34 B 例外表在已知四条件上可改进属性规则，同额固定头和门表下不能推出三个教师更优 |
| 现有输入是否足够 | [字段计划](../student_teacher_crossfield/PLAN.md) · [字段上界](../student_teacher_crossfield/README.md) · [词典计划](../student_teacher_crosslex/PLAN.md) · [词典开销](../student_teacher_crosslex/README.md) · [方向计划](../student_teacher_crossorient/PLAN.md) · [无标签观察](../student_teacher_crossorient/README.md) | 旧投影丢掉了换词含义。提供四词含义后属性规则从 34.71% 提至 45.10%。从详情推断方向则依赖两两平衡 |
| 跨教师回路能否超过单教师 | [原计划](../student_teacher_crossblind/PLAN.md) · [新电信样本](../student_teacher_crossblind/README.md) · [积分计划](../student_teacher_crossprior/PLAN.md) · [方向反例](../student_teacher_crossprior/README.md) | 4,096 个新组内，共享三教师 60.12%，优于同教师只用本地和同样共享的无教师。Claude、o4 单教师各 60.43%。反转后教师票反而有害 |

## 二、已有观察是否值得另外付费

这一线按公开生成律计算，每次完整前缀读取价格为 0.08 模拟分。各笔命中率、累计净收益和每条购买的边际价值量纲不同。

| 可见信息或支付协议 | 预案与证据 | 关键边界 |
| --- | --- | --- |
| 在组间共享 | [计划](../student_teacher_crosspool/PLAN.md) · [来源集中度](../student_teacher_crosspool/README.md) | 同额 12 条独立旧观察，知道正负各二的规则优于教师票。教师符号重排后价值不变 |
| 初始化购买量 | [原计划](../student_teacher_crossvalue/PLAN.md) · [精化](../student_teacher_crossvalue/REFINE.md) · [长期界](../student_teacher_crossvalue/README.md) | 稳定分布且对照也积累证据时，独立组各取一条以五笔为最优固定量。只取自一组则是两笔 |
| 旧证据可能失效 | [计划](../student_teacher_crossshift/PLAN.md) · [漂移](../student_teacher_crossshift/README.md) | 公告重置与不公告的反转是不同假设，不能沿用稳态回本结论 |
| 可停止与可点名查询 | [计划](../student_teacher_crossbuy/PLAN.md) · [价格界](../student_teacher_crossbuy/README.md) | 最难反转条件下，必买第一笔且随机来源不能回本。能指定词号时出现正收益空间 |
| 要能搜索多少个来源 | [原计划](../student_teacher_crosscatalog/PLAN.md) · [二次精化](../student_teacher_crosscatalog/SECOND.md) · [设备与目录](../student_teacher_crosscatalog/README.md) | 最多买十二笔、一次整体反转概率一半，至少五个独立候选可保证期望正值。目录维护和检查费容易耗尽余量 |

## 三、旧档案中的同额跨域、整体和逐户检验

只在一个工具批的所有结果已经到达时，预测下一条助手消息的首动作。门槛实验将业务操作和转交并为正例，逐户等权，漏报记 4、误报记 1。下文的节省是每步相对永不提醒的假定损失差，不能等同于解决率或真实成交收益。收集器只投影空用户帧、首工具类别和批结构。没有输入请求文案、参数或工具值。

| 检验层次 | 原计划与证据 | 判定 |
| --- | --- | --- |
| 24 条监督，三端各八条 | [计划](../student_teacher_crossturn/PLAN.md) · [初步回放](../student_teacher_crossturn/README.md) · [进一步配对](../student_teacher_crossturn/MATCH.md) | 原预测的业务操作与转交首选命中 0/169。560 种零售三户组合中 13 种达到批号与户配额匹配，组间重叠 |
| 全部配对和类别调整 | [计划](../student_teacher_crossalerts/PLAN.md) · [对照](../student_teacher_crossalerts/README.md) | 阈值 1/5 下，按先验修正令航空费用 0.35262→0.45085、零售 0.17825→0.54139，召回提高不足抵误报 |
| 分段中点与可见历史 | [计划](../student_teacher_crossmemory/PLAN.md) · [批号澄清](../student_teacher_crossmemory/ORDINAL.md) · [结果](../student_teacher_crossmemory/README.md) | H 看当前及最近工具角色和历史标记。异域三教师改为中点 H 时航空费用 0.30018、零售 0.19627。完整前缀在异域训练端无匹配 |
| 同域、跨域、分端替换 | [计划](../student_teacher_crossreplace/PLAN.md) · [三进程实测](../student_teacher_crossreplace/README.md) | 同域三教师航空费用 0.23542，低于所有同域单教师。替换一端退至 0.27310。零售 0.20882 仍高于沉默，不能抵消航空退化。936 个模型均核对集中求和 |
| 扫描所有阈值和随机化 | [计划](../student_teacher_crossfrontier/PLAN.md) · [证书](../student_teacher_crossfrontier/README.md) | 两种部分替换在零售的可达最高上尾精确率为 18.21% 与 15.98%，低于 20%。单调校准和随机化均不能严格省钱 |
| 允许任意分数映射 | [计划](../student_teacher_crossinformation/PLAN.md) · [信息上界](../student_teacher_crossinformation/README.md) | 使用三个概率并联合粗头仍不能严格超过同预算基准。给出完整 H 键，全体方案的事后最优值相同 |
| 要求本域正例、相同桶无反例 | [原计划](../student_teacher_crossgatehistory/PLAN.md) · [冻结与上限同表](../student_teacher_crossgatehistory/README.md) | 仅保留接收时可见的两位来源信息，每模型多 3–5 B。航空节省 0.08681，一户更差。零售亏损 0.00438，20 户更差 |
| 逐户都不退化 | [原计划](PLAN.md) · [精确上界](README.md) · [独立验收](verify.json) | 80 个方案任意混合在两域和联合问题的最高安全节省均为零。任意 H 映射上界为航空 3/70、零售 3/3128。账户比例改变可推翻平均收益 |
| 更长可见历史与训练支持 | [后续预案](../student_teacher_crosssuffix/PLAN.md) | 用同额度分别限制命中过历史、命中过正例、不同户重复和本域正例。此索引不预判后续结果 |

## 更正和未解决项

* [原目录计算](../student_teacher_crosscatalog/results.json)对四个候选的区间跨零。[精化](../student_teacher_crosscatalog/second.json)前首次查找端点时错用了未排序的键而停止。只修正键顺序并加入终点测试，四个候选的净值区间转为全负。不得把十二笔上限外推到无限购买。
* [中点取样](../student_teacher_crossmemory/ORDINAL.md)在首次训练前明确跳号时保留原有批号。后缀和中点按槽内排序分配，未把首个严格配对结果当成全部配对的均值。
* [独立阈值核验](../student_teacher_crossfrontier/README.md)首次在空频次转入浮点零后，质量摘要不符。只修改核验器的分数构造，保留原模型、主程序和输出。[修正复核](../student_teacher_crossfrontier/verify.json)含 192 组成本界。
* GitHub 限额期间，已见档案部分按本地内容清单先后封存，由协调端排队补推。远端可复算的内容与独立新抽样的证据应分别评价。
* 尚缺真实、明确授权的跨代理在线使用与撤回证据，逐用户可验证的任务增益，与同等预算单教师和集中模型相比的可靠新样本优势，以及通信、目录与计算消耗后的真实回本证明。模拟户不能验证真实身份唯一性。共同部署更不能单凭分数决定支付。小型计数头或固定特征上直接合并同标签的等价性，也无法证明无须反向传播即可训练通用基础模型。
