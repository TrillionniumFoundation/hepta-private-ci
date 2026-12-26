# 真实 Gram 头训练候选：独立源码审阅

## 1. 结论与状态

已全文读审全部新增科学模块、协议/说明、实际执行器及相关原物理/目标/QP 接口，完成完整 packet、科学/执行清单及两套 vendor 清单的字节核验。**未发现已审范围内的数学方向、378 参数布局、原 CE 门或训练/选择费用的确定性阻断。发现一处首次执行前应修的失败诊断接线窗口 GT-LOG-1；不对当前候选作无条件全部通过声明。**

对象：immutable Git packet \`cbada8492f288db1aedaee27ffe6d46257e997fd\`，585400 字节，SHA256 \`0eb2965a5c2fbddcec24324761b3b7e56287758fe38bdacea9c30e56ab4e3e78\`。科学 manifest \`9413296fc902cc37c774ee00783114554f4a348ecb22989f0190e1815244070d\`；executor manifest \`88e4ca9949af7a1dc263b092a02b34729e4f5945876d3ac773f8370d2581bafc\`。

本次只有 Git 文本读取、JSON 解析、字节长度/SHA 计算与人工源码/公式审查。**0 模型调用、0 QP、0 NumPy 导入、0 AST/compile、0 资格、0 ROG、0 原始输入 ZIP 解码、0 tree/commit/ref 修改。** 计数均为源码计划/静态推导。

## 2. GT-LOG-1：候选字转换失去 Work 拒绝日志作用域

确定源码链：

1. \`gt_bridge.solve_and_consume\` 第66–67行 finally 调用 \`log.end()\`。
2. \`gt_qp_log.QPLog.end\` 第44行令 current=None，再关闭 request journal。
3. 返回后训练依次物化三个真实候选，\`gt_bridge.actual_head\` 第77行对每个候选378个参数字执行同一 \`work.tick("float_parses")\`。
4. 若此时期限到达，原 \`Work.tick\` 第59–62行先 emit \`work_refused/cooperative_deadline\`，才抛 Limited。
5. emit 绑定到 \`QPLog.emit\`，第31–32行因 current=None 先抛出 \`RuntimeError("No durable QP request is open")\`。

这是静态可确定的故障窗口，**不是实际运行过的失败**。原期限原因/事件会被覆盖，但整体仍 fail-closed；runner 仍非零，已递增全局 counts 可进 FAILURE/QP_FINAL_COUNTERS。它不是数学或成功门绕行。

最小修订：让真实字转换期间同一 Work 仍有持久日志目标，或提供明确角色级后备 journal。不得重置 Work、增加预算、删转换计数，或改变32/96/1344矩阵、目标/接受门。修后只需绑定 delta；本审阅不改作者源。

## 3. 参数、可见信息和 anchor

每个训练头为 W[8,42]+bias[42]，共378个 binary64字；两个头相互独立，均从原 anchor 头开始。Bare baseline 不能更新或投影。原847字模型、normalizer、prior/channel 由 snapshot/seal 绑定。

\`gt_bridge.request\` 从同一已核验 Evaluation→Generation→Cache→Anchor 取 X/参数/梯度。static X 为2×9；query为4×9，event先、context后；最后一列为字面1。参数和梯度均为9×42、bias最后；要求有限float64并保存canonical float.hex。bindings含全部owner/seal/行映射；生产/消费后请求再次比较。这只认证该实际评估接线，不是一般外部梯度来源认证。

旧head完整 ZIP、源/资格/科学清单、连续1915行 journal、唯一未封存五候选菜单都有固定身份。这里只调用 restore，不调用 derive_once；原exit1及scope TypeError保留。程序会读取整个旧ZIP作字节校验，不能说“完全不读旧训练字节”，也不意味着重演旧科学。

模型特征/prior/event/posterior/full400 cache固定。隐藏target及image support只进入离线目标和梯度，不是推理输入。只有原两个已暴露开发context；无517、泛化或新自然数据收益声明。

## 4. 真实梯度与 Gram 度量

调用原完整 \`hq_reverse.pullback(..., omission="complete")\`：CE不可行用 pooled external CE 梯度，可行用原implicit NDU梯度。query NDU保留隐式根pullback；external CE保留真实context/event tilted credit；token/image完整terminal reverse，再累加各event feature.T@bar与bias。body/encoder/prior/channel不属本片训练变量，固定它们不等于漏掉头梯度所需链。

均匀R只定义局部度量 \(H=X^\top RX+I/64\)，不替换真实观测概率或后验。每列求
\[
\max_d g^\top d-\tfrac12d^\top Hd,\quad
\theta+d\in\text{原盒},\quad |Xd|\le\tfrac12.
\]
0可行，H严格正定，KKT给 \(g-Hd-A^\top\lambda=0\)，且 \(g^\top d\ge d^\top Hd>0\) 对非零解成立。这不保证三档步长改善真实目标，不保证CE达B，更不证明NDU全局最优。X固定时Xd是同一头的logit变化；未来若头反馈改变X，不能照搬。

## 5. 生产、消费及数值边界

重新阅读原head桥/Work/active-set/线性代数/Problem/KKT/store。生产42个独立9D问题；消费在同一Work从独立HeadRequest重建规范Geometry与42 Problem，核真实direction/multipliers完整KKT，不信任claimed fields或producer计数。原消费者与weight-sum漏洞修订未被新桥绕过。

一个角色只有一个Work，贯穿两臂的生产、消费与候选字解析；head/column scope不重置role计数。16384bit、单列2M、head16M、role20M、128active-set上限保留。重建和消费均付费。

非零精确方向下溢为0明确失败。三个alpha保持1/2、1/4、1/8；W/b原盒±1/±2不变。候选保存字重新验box和原X精确trust，物化时再次逐字一致。box内trust不合法的候选仍付费forward/评分但不接受；参数字塌缩仍评分，不认作驻点。GT-LOG-1只涉及该物化阶段的异常日志。

## 6. 原接受规则、候选与费用

复用原phase/choose：不可行时在eligible候选最大化CE；可行时只在CE≥B的候选最大化NDU；gain严格超过1e−12，按原index破并列。eligible过滤后choose仍返回原record.index，正确用于完整三候选列表，不存在局部下标错配。

每臂16个计划步骤、每步三候选全评分；query16后static16，共32梯度、1344生产列、1344消费列、96候选。源码调用数与静态推导一致：

|角色|encoder/prior/initial各|QVI step批次|head/terminal各|implicit|terminal reverse|head reverse|implicit reverse|
|---|---:|---:|---:|---:|---:|---:|---:|
|assembly|2|64|3|2|3|2|2|
|train|2|64|148|98|48|32|2×query NDU步数|

step是两context批次，训练前缀128tick-example。query49次生成各含2head；static49次加bare1次，总148head。99是baseline加两臂各initial+48候选的generation/evaluation数，不是99单head。assembly另付84生产列+84消费列，不能当免费。

最终保留旧五候选，再加两个Gram终态构成七项，按原CE资格/NDU/index选；旧强静态保留，没有逐样本隐藏target免费门控。cache减少训练重复物理前向，不降低部署static19/query37及price .0005。实际CPU/wall、QP wrapper、缓存物理费用、旧研究费用应分开报告；计划不能变成已测时间或质量收益。

## 7. 入场、执行与保全

outer在新child前核完整manifest、源/输入SHA及实际Git发布回执，再执行snapshot。child记录/核验实际limits、环境/可执行字/线程、单CPU、source/commit和同源assembly。源无ref操作或资源申请。

outer等待有固定期限，超时杀进程组并保留stdout/stderr。成功要求实际child exit0、未超时、RESULT/PROCESS/manifest/resources/counts均合法、无FAILURE、完整prefix archive通过校验/cap。早期元数据失败不压掉独立归档尝试；新增helper处理短写。最终receipt、stdout、归档失败均令outer非零，不能只看RESULT.passed。

内部qualified消费assembly科学目录，不独自证明实际outer exit0。REPRODUCE/PLAN要求actual exit0，发布/调度方必须直接核原outer receipt和进程终态后才能进入train；不能把内部JSON检查说成全部外层准入。

CPU/AS与512MiB archive门属于新ROG profile，不修改旧cloud合同。合作deadline在QP tick处检查，不是所有Python/IO的硬实时保证；实际outer/CPU终态仍须观察。archive门是完整归档后的检查，超限不得删文件追求成功。静审不保证1344列一定在20M/CPU/bit门内完成；失败应保存原前缀并停止。

## 8. 覆盖范围

科学101成员、executor4成员全SHA/长度核对；head vendor68成员+manifest和Gram vendor16成员+manifest分别匹配原身份。所有新增15科学成员及manifest、4executor成员及manifest全文读审。

重新完整阅读17个相关vendor接口：

- head：hq_anchor_io、hq_contracts、hq_dependencies、hq_identity、hq_objective、hq_physics、hq_reverse、hq_training、hq_qualification_semantics；
- 原observation：observation_ledger、observation_store；
- Gram：head_qp_bridge、qp_arithmetic、qp_problem、qp_active_set、qp_linear、qp_store。

其余未改vendor只以完整字节身份及既有审阅/资格为依据，本轮没有重读全部旧qualification、QVI底层、Bayes/terminal源码。未重跑49例或旧head资格，未打开旧ZIP重算结果，未证明NumPy全IEEE误差、全局最优或真实训练收益。

当前结论：核心数学/接口静审未见新增阻断；GT-LOG-1应先作最小保全修补。修订、根审与发布后的首次assembly/训练仍必须按实际原件独立判断，不能用本报告代替数值资格。
