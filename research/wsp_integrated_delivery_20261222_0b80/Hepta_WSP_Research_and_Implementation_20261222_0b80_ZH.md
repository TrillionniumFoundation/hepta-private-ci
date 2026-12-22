# Hepta Weight-Space Programming：真实权重、端到端诊断与原生实现

日期：2026-12-22。版本：B49实际权重实现、匹配梯度对照与连续最小改动界更新；每项事实绑定其独立事件与观察时间，未闭合目标见第十节。

## 一、结论与范围

**已将一个具有端到端收益与全阈值风险保证的Hepta Neuron控制器实现为49个真实Belief权重修改：原球和147个保护参数保持，1,977条原约束及1,236个实际支持动作全部通过。这个结果成立于固定177个已曝光own-law世界；Pocket4的真实交易收益和整个系统的纯HIA实现仍有独立缺口。**

本轮已查清Pocket4实际checkpoint与共享低秩参数族的限制，并完成当前checkpoint六次重复资格，以及真父/当前子各72次完整CPU前向；后者两类top1均未改善，保存输出的后续诊断只见小幅概率评分改善。Neuron研究从首次有害分叉、全局风险门推进到安全教师、共享权重实现、实际F64生产者验收和最小改动界。两条匹配的一阶梯度对照各完成8,192步，均留下11个教师动作不符，精确修复为0；梯度对照总CPU约2.54秒，精确修复约3.05秒，本例的优势是满足全部行为约束。HIA原生字级编辑、过滤、区间求解与正式Runtime事务已有实际执行；旧失败和泛化不足保持各自原记录。

| 目标 | 已有证据 | 仍未成立 |
|---|---|---|
| GPT理解/编辑权重 | 官方SCAN真实重放、toolkit原语、因果首分叉与保护子空间 | 任意裸checkpoint都能被唯一理解并修好 |
| 减少无效训练 | 原W3精确上界；近最优Q回归仍有坏根；成功B49的原连续目标差距小于9.780894×10⁻¹⁴ | 所有BP无效或所有直接编辑更快 |
| Neuron端到端改进 | B49真实权重在固定177世界完整实现安全教师，继承均值改善与逐世界全阈值风险不增 | 全部控制器都已权重化，或未来世界保证 |
| 严格训练对照 | B49两条8,192步同问题梯度；同147参数1024确认；SCAN同257坐标语法BP达2,526/2,568且旧996/1,000 | 等信息、等算力下直接编辑普遍更优 |
| 原生实现 | 实际F32/F64编辑、保护与完整恢复；两笔B49事务从保存的实际Q派生接受/拒绝 | 规划、风险求解、存储、质量协调及所有后端全为HIA |
| 当前模型与训练 | Pocket4现场观察RUNNING=0；真父/当前子144次完整前向、216项共同上游全字一致，旧72行top1零变化 | 正在连续训练、生产数值等价或真实PnL改善 |
| 云算力 | Colab密钥环锁定；Kaggle认证HTTP_ERROR | 已分配GPU或已运行新的完整模型 |

## 二、Pocket4实际模型

### 2.1 对象、权重与允许编辑域

基础模型321,908,995个参数，另有3个温度buffer；adapter为2,379个F32因子参数，有效矩阵修改覆盖3,968坐标。基础文件643,835,514B，完整SHA256为9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204；adapter 9,988B，SHA为94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0。

它与Neuron的85→48→4 tanh模型不是同一权重空间。后者共4,324个学习参数，W2/b2的196字分为147个Continuation坐标与49个Belief坐标。不能把Neuron的49字patch直接移植到Pocket4；PRICE/ACT也不等于Neuron的SUBMIT/WAIT/READ/REPAIR。

| Pocket4层 | 实际因子 | 有效坐标 | 已核相对变化 |
|---|---|---:|---:|
| scorer.1 | A 2×768、B 4×2 | 3,072 | .000308449516 |
| scorer.3 | A 1×768、B 1×1 | 768 | .004688384198 |
| act_head.2 | A 1×64、B 2×1 | 128 | .001662791511 |

scorer.3是各类别特征共享的一个向量，不是七个独立类别行；已使用约93.8%的原单层.005预算。三层完整矩阵直和的全局相对变化约.000331335，低于.0025上限，其分母不是321M全模型。实际前向为base(x)+B(Ax)，有效矩阵物化的F32界不能替代两次线性计算的完整前向资格。

[checkpoint审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/953db1f940126553a76dd13c92ee6f793d12d406/research/wsp_pocket4_checkpoint_audit_20261221_0b80)；[有效矩阵几何](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/11ce5c38852a9186db80ffa31c2b8f8c23655600/research/wsp_pocket4_effective_geometry_20261221_0b80)。

### 2.2 观察时间与运行状态

最近一次完整checkpoint与训练状态只读观察为2026-12-22 10:40:05.685 EST（15:40:05.685 UTC）：ADMITTED=0、RUNNING=0、COMPLETED=114、FAILED=2，状态HOLD_NEW_TRAINING_FORWARD_WINDOW。控制记录列出HOST_FULL_MEMORY_PSI_PRESSURE和TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT；这是保存的守卫状态，本次没有重新读取/proc测量压力。同次采集记录为RUNNING，但已有249次CAPTURE_UNAVAILABLE、0新quote、连续失败249次。后续仅采集链路的观察见2.6节，不能用其时间更新checkpoint或训练状态的观察时间。

automatic_trading=false、orders=0。114个完成job分别重置optimizer、从配置父模型起步，不能算累积114代改进。当前登记候选的NO_FORWARD_TRIAL/future0只属于该条目，不否定另行完成的WATCH226及本轮CPU研究。candidate、base-manifest和adapter完整SHA均与此前相同；基础643,835,514B文件本次仅核O_PATH/fstat属性、内容读取0字节，其完整SHA来自先前检查。

唯一原事件H1a29e68e7be-d253-b4dd durable succeeded/exit0，stdout6,673B完整、stderr0；五个小文件实际读取249,778B，内部最终RESULT前CPU .004128873秒、wall .004952392秒，0模型、服务或生产写入。各文件为顺序稳定读取，不是跨文件原子快照。13个公开文件101,130B均已按固定提交完整读回。[最新状态、源和原始回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/644d0176846a8f37a813fc72034e92a18f07f867/research/wsp_pocket4_delivery_currentness_20261222_0b80/README.zh.md)。

更早的独立资源观察曾记录MemAvailable=8,046,116,864B、full PSI avg10=1.26/avg60=.46，分别未过原8GiB和1.0/.1门槛；它不是15:40的新测量。[原资源观察](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8fc7670e96b8f5ec2227a5969d8f5afa35782377)。

候选元数据声明的训练窗口截止2026-11-04 22:15:00.959 UTC，验证窗口为其后一毫秒至11月5日同一时刻，登记检查为11月5日11:52:00.349 UTC。这些历史窗口不能包装成12月新行情验证，也不说明整个系统此后没有独立任务。

### 2.3 实际输出与参数族上界

原552行父/子尾部重放含32训练、40保护、480已曝光历史行，父子各552次PRICE+ACT，复用原encoder中间值。PRICE首选全部相同：训练1/32、保护20/40、历史28/480；交叉熵略降，没有动作改善。原事件仍为FAILED：264/552个ACT内部值未过预定NOOP门，最大差.00140380859375，且CPU边界断言失败；没有放宽容差或把尾部当完整encoder。

精确核验表明，在该32行固定隐藏表示、原W3预算和理想合并线性层内，31个原错误都有严格上界排除，top1最多1/32。它排除继续只调这个小幅W3族的收益预期，不覆盖W1、encoder或其他算序。

WATCH226的独立固定历史评价中，16个限定修改均只有10/226 PRICE正确；ridge交叉熵/Brier略好，但205条ACT变化，打乱标签控制也得到相同结果。随机、逆向、零修改和无保护控制均保留。ACT准确率减Brier不能当交易PnL；CLS实际token与配置值不同也尚未构成可直接修复的bug结论。

当前已完成9.1节六次独立CPU重复资格及下面的144次真父/子比较；原生产环境、新时间数据、参数可实现性与实际交易质量仍有独立要求。原小幅W3族的限制已经明确。[552原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8d9346d46b53ea37ce378628b5a525f4b07b6a3c/research/hepta-wsp-pocket552-parent-current-tail-20261221-0b80-r1)；[原W3上界](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d02476ce7671783849a7e57464abe9c14af0da1c/research/hepta-wsp-pocket-original-w3-upper-bounds-verified-20261221-0b80-r1)。

### 2.4 新增真父/当前子完整模型对照：144次全部完成

原唯一事件H1a29df5416b-d253-aa5e已durable succeeded/exit0，stdout2,604B完整、stderr0，未timeout/cancel。父候选76d6b1bf…使用9,572B非零四因子adapter52adec4b…及TradingDecisionCell；子候选8fe51f35…使用9,988B六因子adapter94a8a227…及ResidentDecisionCell。两臂分别从共同冻结基础模型重新加载，父模型对象的弱引用全部失效后再加载子，均执行原五输入张量，不重新分词。

| 原封存评价 | 真父 | 当前子 | 首选动作变化 |
|---|---:|---:|---:|
| PRICE原32开发输入 | 1/32 | 1/32 | 全72行PRICE为0 |
| ACT原40保护输入 | 20/40 | 20/40 | 全72行ACT为0 |

每臂完整encoder、scorer与ACT各72次，额外raw softmax各72次；共同上游3通道×72=216项全部原字相同。1,296个F32原输出共13,430,016B先完整封存并由controller逐字读回，才开放独立标签文件，最终另有一次标签完整性后核。40条保护标签维持原历史父正确20/错误20的人工选择，不按新父输出重定义；历史manifest和原receipt早已曝光，因此不是新的盲测。

科学事件CPU342.301082107秒、wall182.450742980秒，峰值RSS2,435,016KiB；实际cgroup CPU342.422934秒，memory.events的max/oom/oom_kill计数增量均0。两臂adapter原字与冻结基座均保持；0新编辑、训练、warmup或失败重试。Event RESULT1,830B/SHA5dc9592de50019d01b14be868cfee6d3bc0e96242c08b78d93d397d21ee68f4e，质量原件52,896B/SHA8cce4fd247f67ea5922bac352a035cf7ad2edbd3cf92e78da81d6b818a3f990e。

这关闭了该72输入在同一CPU数值环境中完整父子比较的缺口，同时保留“没有raw top1改善”的真实结果。它不覆盖原ROCm的数值等价、V3校准与runtime门、未来数据或交易/NDU收益；W1/W3与ACT同时变化也不能作ACT单因素归因。原552尾部FAILED和旧环境准入失败不被追认成功。

[完整父子源码、冻结协议、原执行与完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33c3ecb7e15218757621ca84924dbea52f436c3f/research/wsp_pocket72_true_parent_child_full_forward_20261222_0b80/README.zh.md)。41文件535,910B已按最终固定提交全量原字与Git blob回读。完整私包7,395,081B/SHA829046f72c34ae74970bccd4d8c6ed0a0516bde253b46a89603a232d650412d3已create-only保存到ROG，29唯一块与一次commit后独立file_info全SHA、size、version一致；一次Broken pipe沿同上传ID/偏移/原字恢复，未重跑科学事件。[完整私包位置与索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33c3ecb7e15218757621ca84924dbea52f436c3f/research/wsp_pocket72_true_parent_child_full_forward_20261222_0b80/PRIVATE_ARCHIVE_INDEX.json)。

### 2.5 保存输出的事后概率诊断：有小幅改善，仍未跨越决策边界

在144次原前向完成并封存后，另冻结一次只读诊断，用原标签与208个原字小输出核NLL/Brier；T固定1，NLL用稳定logsumexp，PRICE Brier为七类平方和，ACT Brier为(p₁−y)²。以下是已曝光数据上的后续诊断，保持原主要top1结论，不视为新盲测或接纳门。

| 原组与评分 | 真父均值 | 当前子均值 | child−parent配对均差 |
|---|---:|---:|---:|
| PRICE32 NLL | 2.3527062023282825 | 2.3504296745790914 | −.002276527749191036 |
| PRICE32 Brier | .983678709139634 | .9829788403296568 | −.0006998688099771853 |
| ACT40 NLL | 1319.2165069580078 | 1317.7990234375 | −1.4174835205078125 |
| ACT40 binary Brier | .5 | .5 | 0 |

PRICE的NLL为26行改善/6行退化，Brier为29改善/3退化，稳定概率父子差全组L2=.005529316818466292。ACT的NLL为20行下降/20行数值相等；logit差L2=12.655675784966192，但binary64稳定softmax差与Brier差均为0。后者来自极端饱和与指数下溢口径，不能称真实概率严格相同，也不能把约1,318的平均NLL说成良好校准。在实数计算中，任何正温度缩放都保持同一logits的argmax，因此温度调整本身不能关闭这里的决策缺口。

原唯一exec052ef8 exit0，213次白名单读取821,097B，208文件/72行/144评分全完成；0新模型、拟合或调温。fsync后stdout前CPU .039424397秒、wall .136765413秒；原外工具wall .266481567秒。私有逐行RESULT46,334B/SHA461fb591dc0084cb020d4117d69f99061415325d175765f00f2d1d1be0941a44完整保留；公开只给预定分组汇总与来源、代码、协议和执行回执。

[一次诊断的完整源码、冻结协议、四项汇总与原始执行回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1eda7df95a632c228112990c8e8f61b524f3de0e/research/wsp_pocket72_posthoc_proper_scores_20261222_0b80/README_ZH.md)。17公开文件213,674B已按固定提交完整UTF8与Git blob回读；首次CSV换行运输差异保留，后续只恢复原字节，没有重算科学结果。

### 2.6 现场输入阻断已定位到执行恢复与网关链路

较晚的采集观察为2026-12-22 12:04:39.511 EST（17:04:39.511 UTC）：当前片段184次失败、0有效quote，仍为CAPTURE_UNAVAILABLE、orders=0。11:42 EST的278次失败属于另一个片段，不能相减推断恢复。三条实际保存记录均为native退出4、SOCKET_CONNECT_FAILED，stderr诊断来源、长度22、stdout长度0；没有重新请求报价。

当前feed服务已绑定实际cfd9bff5…发布目录，其shadow_source为14,741B/SHA d129a9520bbd9779e51d1174668e9dc949aa4ee4f48cd2e724c926596c3621c6，与服务配置及实际quotes文件头的collector声明一致。当前CLI wrapper/helper也与manifest一致；不同训练配置引用的08082…版本没有冒充当前采集源。

实际Execution日志反复报IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID、退出6，并进入既有startup hold。Gateway等待执行事件通道约240秒后报TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT:connect failed、退出7，再按已有规则重启。这与采集端连接失败一致，支持“执行恢复检查阻断下游网关及新输入”的解释；因未逐次取得errno或重演失败调用，该因果连接仍是有日志支持的推断，具体不合法cash记录或字段尚未定位。

此故障发生在模型输入之前，修改模型参数不能修复它。五个只读H事件均已独立核完整durable exit0及stdout/stderr；没有修改历史执行数据、恢复守卫、服务或订单。恢复新时间验证须先核对真实执行恢复证据，再确认网关就绪与有效quote；不能用启动旧WATCH网关或放宽恢复检查替代。14个文件118,064B已全文与Git blob核验。[现场源码绑定、原日志和完整诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fe87b542cce1759d11a3aeefbfb14a9abe974f39/research/wsp_pocket_capture_live_diagnosis_20261222_0b80/README.zh.md)。

## 三、最新论文与实际复现层次

本轮检索持续到12月22日，核对论文、作者代码与公开工件。作者自报、源码静读、子步骤重现、真实checkpoint执行分别记录，没有把下载或读摘要称为复现。

| 工作 | 对Hepta有用的内容 | 本轮处理与边界 |
|---|---|---|
| [Sparks，11月2日](https://rikiyat.github.io/blog/weight-space-programming/) | Agent读取并编写权重程序，修复局部行为障碍 | 区分解除循环/终止病态与获得新能力，未重做全部LLM发现 |
| [WeightCode，11月19日](https://arxiv.org/abs/2611.25476) | 用语法、语义和原网络运算安装程序 | 实际重放官方SCAN，旧能力、曝光、成本单列 |
| [Diagnosis to Repair，12月9日](https://arxiv.org/abs/2612.14947) | 故障类型、允许编辑域与Agent信息 | 小分类器诊断不能外推成任意大模型可修复 |
| [WSP标准库，12月14日](https://arxiv.org/abs/2612.22773) | MCP/CLI代数编辑及检查原语 | 7原语、9CLI、9MCP等局部执行，不是222次全套重跑 |
| [WSP与GRPO，12月16日](https://arxiv.org/abs/2612.25872) | 解析、格式、预算与训练对照 | 重算公开聚合、FCS、Holm；未获得缺失checkpoint |
| [可复用HAR表示，12月17日](https://arxiv.org/abs/2612.28354) | 领域知识写encoder，再评估表示 | encoder写入与下游训练分开，非全流程零训练 |
| [从零HAR权重，12月17日](https://arxiv.org/abs/2612.29121) | CNN解析公式与反馈编辑 | 固定代码/成本表复核；监督训练四数据集均更好，原权重/日志缺失 |
| [ASPIRE，12月18日](https://arxiv.org/abs/2612.29914) | 子空间消元、保护与解析修改 | 推导严格秩限制；固定官方快照不足完整复现，整体仍含梯度/蒸馏 |
| [WISP，12月17日](https://arxiv.org/abs/2612.29333) | 控制中的权重程序和真实rollout | 反馈与额外评价有成本，零BP不是零交互 |
| [REA固定主分支](https://github.com/morluto/rea/tree/109cf43c42eaeac8b0001d46fa15977253c31b40) | 模型文件声明、文件身份、保留证据与Agent接口 | 官方模型接口只检查结构，不解释、运行或修改权重 |

Sparks原文自身也给出失败边界：Qwen小模型的提升主要随循环减少而出现；不循环的Gemma上没有建立相同改善。因而“GPT可以直接改权重”是可验证的能力实例，不是每个欠拟合网络都藏着一个可关闭的坏方向。

### 3.1 官方SCAN：真实零BP成功

固定执行器297c24db和公开父模型，重放centroid_meanrow_floor程序：只改257/803,975参数，历史新组合0/2,568→2,563/2,568，旧任务996/1,000保持。程序利用jump与walk/look/run的语义关系，重构输入embedding与输出行，再校准bias。

这是实际checkpoint的有效直接编辑；本轮没有重新执行最初LLM程序发现。它使用13,203条无jump命令校准，按源码重建20次forward、22,396行求值；编辑wall238.197秒、完整wall313.527秒、累计CPU942.239秒。零BP不等于零前向或零算力。[重放证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0779382175f1eb4c7e5ffe5652c5a3e90b9b4b36/research/hepta-wsp-weightcode-scan-20261221-0b80-r1)。

### 3.2 强BP与信息量对照

| 对照 | 信息与更新 | 历史新正确 | 历史旧正确 |
|---|---|---:|---:|
| 父模型 | 无新编辑 | 0/2,568 | 996/1,000 |
| 五类强BP最终选择 | 原65标签；10轨迹各300更新，总40开发查询 | 0/2,568 | 996/1,000 |
| 语法监督全参数BP | 原65+2,000语法标签；两轨迹各300更新、8查询 | 2,556/2,568 | 952/1,000 |
| 语法监督同257坐标BP | 同2,065标签；两轨迹各300更新，另8查询 | 2,526/2,568 | 996/1,000 |
| 固定WSP程序 | 语义/语法先验及模型查询；257坐标 | 2,563/2,568 | 996/1,000 |

原65行CE已约5.23e−9，五类强BP均因无正开发改善选回父；实际更新及退化候选完整保留。补语法监督后BP恢复大量组合能力，但改757,862参数、损坏44条原正确旧任务。拟合与历史新测试有684条相同；其余1,884条正确1,872，仍不是新盲测。

最后一项定位消融已经完成：同2,065标签、两学习率各300步，仅允许同一257坐标；跨八次开发查询选择.01/step300，实际历史新2,526/2,568、旧996/1,000。另一学习率为2,429/2,568。全部八条开发结果和失败候选保留；最佳BP与固定WSP只差37条，即1.44081个百分点。支持位置来自WSP，但新参数由实际Adam学习，没有复制WSP值。这个结果说明正确监督和支持域足以使BP恢复大部分能力且保留这批旧能力，不能再把“只有WSP能做到小范围保留性修复”当结论。

这些组的每步样本量、初次发现成本、语义先验与查询曝光不同，不能得出等算力普遍优越。WSP曾接触1,000旧和299新测试输入，虽无对应标签也必须记录。新增同257消融在见到原48开发查询后增加8次，总56次；它是后续定位，不回填原计划。所选BP的684个fit重合输入正确676，另1,884个正确1,850；整个历史测试已曝光，后者也不称新盲测。

3,000更新子CPU1,192.842秒、wall622.691秒；语法600更新子CPU5,875.299秒、wall2,948.061秒。本轮只读核对这批最新上游完成事件，没有再训练。[10文件全文核对与比较](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/781e41f8f1dcfaf425004649ea9c114b1a8fdeca/research/wsp_scan_strong_bp_readback_20261222_0b80)。

同257的新600更新子CPU4,836.217588秒、wall2,430.629310秒；ROOT完整读两份实际result、原终态与固定源码后，另一次保存结果重算CPU .138477秒、0模型/梯度。19文件全文推送回读，包括八条选择记录、原字结果和精确差37/2568。[同257完成核对](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/94b14588bfde4a0a56fb064dc9faa14c00eaefbc/research/wsp_scan_grammar257_readback_20261222_0b80)。

### 3.3 原语与成本复核

严格保护需要真零空间。保留低协方差特征值方向仅对应小平均漂移；本轮全秩构造中低35%方向仍有保护漂移。SwiGLU修改依赖输入门值，固定.72近似的相对误差在复核中为.400–.837；min_pos_gates也未实际约束所报告的活跃门。[工具包固定复核](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c2a2801fdd875516e5b6d28e2a1dcfe1006e0a81)。

GRPO公开聚合复核保留严格/宽松评分差别：严格得分变化=宽松正确率变化+未解析率净变化；不能把未解析数下降当成同一批题都变正确。180个聚合数、FCS边界与Holm处理已经重算；但公开仓库缺少完整checkpoint/逐题预测，因此没有声称整项大模型实验复现。[原始复核](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dbb882da7fbdccd96674c8361212b0017c335361)。

### 3.4 新增独立公开对照与跨模型迁移

OpenWSP固定公开摘要中，GPT重新编辑的MATH-500为258/2,000（12.9%），重放已发布编辑的校准为253/500（50.6%）。两者每题采样分别4次与1次，并非配对实验。前者1,685次达到长度上限；不能只报告正常结束子集251/315。成功重放一个程序、新Agent重新发现程序、程序对未见输入有效，是三个不同的验收对象。

Weight Space Lab的保护性写入对Qwen3.5-4B和SmolLM2-360M，两臂candidate拟合偏差仅1.65%和2.99%，换到reserved输入却为152.62%和334.41%；两者都失败于预定四门。这是已曝光身份和层输出的公开标量，不是生成答案准确率或新盲测。我们完整重算两模型全部12臂和精确平方比例门，CPU .0869秒，零模型/矩阵/权重执行，完整原输入与结果已保留。

12月9日的旋转迁移工作提供了有用机制：配对表示映射、逐层回归、实际dtype写入、重新测量实现差量；其next-token diff路线仍含训练。自行推导表明，当输出语义相同、所有待验输入满足h_t=Rh_s且RᵀR=I时，ΔW_t=RΔW_s精确保留线性读出差量；有中心偏置时还必须写入相应读出bias补偿。Pocket4与Neuron尚未具有这两个前提，不能将小patch直接旋转移植。

严格保护CΔW=0也不足以辨认所有新输入。令Z为ker(C)的基、ΔW=ZB；若v∈ker(AZ)且新输入x*满足x*ᵀZv≠0，那么B与B+vqᵀ在拟合和保护行上相同，在新输入上却不同。硬预算会限制扰动；可行解有正余量时足够小的扰动仍成立。最小范数仅选择一个解，不能补出真实语义标签。[新增三项公开对照、完整算术与推导](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/be8b806b40307c8bc1a6ed473d7b0532bf0b96d5/research/wsp_latest_public_controls_20261222_0b80)。

### 3.5 FWSP v4：可利用的解析结构与可执行工件缺口

最新官方版本为[FWSP v4，2026-12-07](https://arxiv.org/abs/2611.34612v4)，清单35模型；195次agent episodes由Kimi四臂×15、DeepSeek三臂×15、Kimi三个指定臂×15×两额外种子构成。额外两种子的温度为.6，Run0为0；不能给全部七臂套相同重复统计。论文明确指向synsis/weight_space_programming，但本次仓库、commits、contents三项API均404，尚不能取得固定作者源码/原小输入并复现整套实验。该观察不解释仓库不可达的原因。

独立审阅其O1裁剪、O2投影/加法、O3矩适配和O4加权岭回归后，适合Hepta的是“带明确保护与动作约束的候选生成”。若编辑E满足EQ=0，严格保护只涵盖span(Q)；top-k尾部仍可变化。普通SVD截断不自动最小化加权岭目标，Hepta现有共享球和增广偏置正则也不能省掉。O3可在实数下折入线性层，但均值/方差不能修复逐样本归约舍入差。

对Pocket共享1×768评分行，纯输出侧投影连同公共均值补偿只产生s′j=(1−α)sj+αμ。0≤α<1时实数排名保持，α=1全平局；这个特定原语不能修正raw PRICE错误top1。输入侧加法、改上游层或不同参数族另论，仍要检查实际F32生产者。对Neuron固定48维hidden，平方拟合的张成空间限制也不能推出根收益不可改善：正确动作约束比完全拟合teacher Q更直接。公式审阅没有执行新模型或作者195个episodes。

[FWSP v4独立公式审阅与Hepta映射](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/53c0f23d4679b193b43aa2aa6c9f276353d0be8d/research/wsp_fwsp_v4_math_review_20261222_0b80)已逐字回读。[官方工件可用性、195计数与三份404原响应](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f9b951388ee11f14bbf80b1f460adbe3dc7ae057/research/wsp_fwsp_v4_artifact_audit_20261222_0b80)也已发布并完成全文回读。

### 3.6 独立复现：可编译结构与裸权重阅读的界限

[Alan Turing Institute工作论文](https://www.turing.ac.uk/sites/default/files/2026-11/paper.pdf)复现了小网络权重生成：三个Breakout网络分数514、550、307，且对修改游戏仍有效；两份反编译程序在49,189个测试状态与网络动作相同。其陌生游戏试验则显示，读权重更容易恢复输入空间布局，未可靠恢复游戏机制。对Hepta的推论是应显式提供解析算子、状态/动作合同和可重放因果干预，而不能仅按裸坐标给神经元命名。这部分为原始文献阅读，0本轮新模型。

[MatinKhajavi独立复现固定快照](https://github.com/MatinKhajavi/Weight-Space-Programming/tree/3005fa6f65541869830522d87d1f538757e571db)的Qwen实验报告10/25/50次反馈预算下MATH-500为56.2/33.3/54.4，原模型8.8，显示更多编辑反馈并非单调改善。其protocol明确区分重建环境、缺失原harness、输出截断续接与未计入成功预算的请求失败；源码HEAD也有运行后修订，实际已提交runs使用较早7b20225。上述值是复现作者报告，不是本轮重跑，跨预算也不是同一逐步学习曲线。原实验8评价仍需B200推理、采样与标签，不能从零BP推导零前向成本；本轮正式CPU对照继续使用真实Pocket父/子，未转而消耗资源重做公开大模型排行榜。

### 3.7 截至12月22日的新协议审阅：Nicole与R³

[Nicole的12月16日文章](https://www.oreilly.com/radar/weight-space-programming-can-ai-agents-improve-without-training/)及作者仓库仍是此前已核的085ba354提交。本次增加源码控制流与来源审查，未重复旧13个JSON重算。early_run1允许backward attribution、禁止训练，故不能统称严格不计算梯度；其最终提交是original，文章的stack由作者事后选择并组合。MATH编辑与预算选择共暴露300/500题，未编辑engineered loop没有完整500题对照；数学重试不使用参考答案，IFEval反馈则使用benchmark检查器。权重效果、重试harness、token预算与作者选择应分别对照。

[R³ v1](https://arxiv.org/abs/2612.35479v1)正式提交于12月21日18:50:39 UTC，以solver/editor/improver三角色递归编辑，并按修复分数晋升。作者报告选择集+56.8%、同题换种子+8.3%，前两代换种子低于父；这些不是本轮复现结果。已检查的官方入口未给出可固定的运行器、patch或原始运行记录。其比例型修复得分也不等于部署净收益：失败组修复r/F、成功组损失l/S，实际混合权重w下增益是w·r/F−(1−w)·l/S，不能由便利汇总分数为正推出NDU为正。

对Hepta的落实是：父候选保留只保证当前开发分数单调；编辑者能力、被编辑模型能力、实际字级执行和新数据质量分别验收。需联合实现的参数修改可作为一个有明确上限的原子候选整体校验和回滚，但不得在失败后无界扩大支持或改变质量门。[完整原始协议审阅、八个小源文件与零新模型执行边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd2a7dd9c7cc4a19ebd780b141f1b9638a817221/research/wsp_radar_r3_primary_protocol_audit_20261222_0b80/PRIMARY_PROTOCOL_AUDIT_ZH.md)。

## 四、六个模块的诊断

| 模块 | 已核事实 | 应修复的对象 |
|---|---|---|
| 状态表示 | X85含public43、mass33、bank9；物理表不全在学习权重内；费用特征的48个W1系数为0 | 区分沉没费用与影响风险尾部的路径前缀，0系数本身不是bug |
| First-Passage/Reset | 当前预测终点sign(X6)；物理reset、GRU reset、图首次到达不同 | 固定事件与存活质量后再改边界，不能套另一个事件公式 |
| Call/Put | 当前二元终点提交收益1−2p、2p−1互补正确 | 首次触界要保留survival；金融Call/Put尚未绑定 |
| Belief | 第四输出sigmoid与解析bank概率来源不同；本次49字修复已完整实现固定安全教师 | Q147路线保护49字；B49路线修改49、保护147。学习头、解析误差与停止规则分开验收，不用评价truth替换信息 |
| Continuation Q | 三个后续动作与终末提交合法argmax | 找从根真正可达的首次坏分叉，不只改无占用局部误差 |
| 全局NDU | 均值、总体尾部、完成、查询/门成本共同验收 | 先明确目标与硬约束，再解参数；缺价格时保持Unpriced |

241世界、105,400状态的表示复核中，92,582个独特X85，11,934重复组未发现最优动作集合冲突。少数隐藏表示近重合的Q差约2^-54至2^-56，不能解释约.74根损失。没有足够证据把收益不足全部归为表示冲突。

原196编辑在development174的一条正概率路径发生首次有害分叉；即使调用数相同，后续价值也显著变差。精确回归与长PGD接近同一二次最优点，继续降低这个局部目标无法保证修复策略目标。[模块合同](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e2998ee822fe858a4d3e14d75234f667a66941d9/research/wsp_root_aware_three_arm_20261221_0b80/module_audit)；[196参数七臂结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ee71992b317f7af6de27b6fd554d91e5303804c3)。

### 4.1 为什么需要先辨认“权重缺陷”属于哪一层

在固定终点二元事件中，若p代表正事件概率，两个提交动作的收益为2p−1与1−2p，互补结构成立。首次触界则至少有上触、下触、未触三种互斥情况，满足p上+p下+s=1；将未触质量s遗漏，再强制两通道相加为1，会改变事件本身。Reset之后若仍有后续决策，边界还包含重置状态的延续价值。正确的处理顺序是绑定事件、终止条件和Reset语义，再判断哪个学习映射近似错误。解析算子正确只证明其给定事件和输入下的计算，不能自动证明策略给它的p、边界和价值目标正确。

费用特征也须按目标解释。若仅最大化期望净回报，已经支付且与未来动作无关的费用不会改变当前最优动作；将其W1系数置零未必有害。若约束整条轨迹的尾部损失，累计费用会改变相对共同阈值的距离，即使物理状态相同也可能需要不同动作。这时应把费用前缀或等价的风险充分统计量纳入价值状态，不能只放大原W1零系数就宣称完成修复。

对固定父策略π、候选π′，有限终止过程的性能差可写成候选自身占用下的优势和：Vπ′(s0)−Vπ(s0)=Eπ′[Σt Aπ(st,at)]，其中Aπ=Qπ−Vπ，终末收益与每步费用按同一合同计算。该式解释了两项现象：不可达状态上的大幅Q修正可能完全不影响根收益；高占用状态上的小动作排序变化可能造成大损失。本轮的首次坏分叉诊断和后续安全过滤都以这个接口为依据。

因此Agent需要维护“事件语义—表示—动作排序—路径占用—全局目标”的可核对连接。每次修改应同时回答：改哪个实际tensor；为何该改动会改变目标动作；影响哪些保护动作；由哪些可观测量产生输入；沿哪些候选路径验证。当前固定实验世界中的完整状态/转移和安全mask还必须与部署时允许获得的信息对齐；只有实验中可见的truth或世界编号不能成为线上控制器的隐含输入。

## 五、端到端实验与泛化

### 5.1 局部改善、根收益与旧64验证

旧87字WAIT门最初只改变4个状态，但这些点从根均不可达，根收益严格为0。扩到177开发世界后，两law各有12个负根、1个正根。后来按根占用和双law优势构造新门，固定22,545条有害状态保护，在同87字族内比较LP与两个梯度方案。

| 固定候选 | 世界 | 平均根增益 independent / learned | 负根数 |
|---|---:|---:|---:|
| 新LP门 | 177开发 | +.00598880 / +.00621027 | 0 / 0 |
| 两BP方案 | 177开发 | +.00261520 / +.00267396 | 0 / 0 |
| 冻结LP门 | 64验证 | −.01358674 / −.01352339 | 2 / 2 |
| 冻结BP | 64验证 | 0 / 0 | 0 / 0 |

两个BP最后策略相同，不能当独立复制。LP验证退化必须拒绝；BP未改变动作，没有严格提升。开发与验证采用同一数值环境的241世界重放，210,800 Actor调用及2,410精确DP，所有可比数值和动作一致，不能用环境差异解释泛化失败。这批世界已曝光，不再用作新确认。

### 5.2 最新1024确认：直接编辑未建立质量优势

最新固定确认比较同147个可改Continuation参数、相同目标池，开发阶段24个直接候选、24个Adam候选；Adam四条轨迹合计20,000步、512万梯度行。选定主候选与三消融后，才评估512 IID+512 OOD，随后本轮只读结果。

| 主候选相对对象 | own-law均值差及近似配对区间 | independent均值差及区间 |
|---|---|---|
| 父E6 | +.001909 [−.002840,.006867] | +.001964 [−.002766,.006899] |
| 同147 Adam | −.003217 [−.007960,.001031] | −.003601 [−.008296,.000684] |

相对Adam的风险差约−.00230，区间跨0；调用数约减少.034，近似区间排除0。但八项严格有界区间都跨0，因此不能据此宣布统一质量/风险优势。相对父E6的总体风险反而增加约.00284/.00296。own-law逐世界均值49正、41负、934相同；部分世界仍有大幅退化。

这里不能从次要候选中再挑均值更高者当事前主候选，也不能以未定价的额外容量控制器C替代同参数对照。这1024个世界已经用于确认并曝光，不能继续选参后再称其独立。[固定确认及根审记录](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/de6aaa730997530aee9a9204d7a6da29d3100a23)；[确认范围读回](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/66a2afb58fbe3b846b7bc8c273bb8a1feb25e10d)。

## 六、新方法：先验证动作，再实现权重

### 6.1 总体风险与候选自身可达支持

损失L=−R、尾部质量β=.05。在指定且保持相同的世界混合权重下，使用父混合分布的一个CVaR最优阈值η₀，并在所有世界和整个episode上固定：
CVaR(L)=min_η{η+E[(L−η)+]/β}。
对固定父价值定义回报优势A_R和终末hinge优势A_H，保留正确费用前缀。若候选自身每个正概率可达状态都满足A_R≥0、A_H≤0，路径望远镜恒等式给出每世界均值不降、混合后的总体CVaR不增。

这是共同最优阈值和相同混合权重下的总体保证，不是逐世界CVaR保证。任意η只给出一个父风险上界；更换世界权重或逐步任意切换控制器，不能直接继承上述结论。只检查父支持、根状态或平均局部Q误差也不够。当前177世界共有76,984状态、289,166合法动作，106,996个通过共同均值/风险门，其中30,012个不同于父动作。[固定门及推导](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2d5328c3e5824190075757f8c2363b5021745d6e)。

### 6.2 七个实际过滤控制器

规则固定为：旧候选动作通过共同安全集合就保留，否则使用父动作。七臂全部动作表在求分布之前封存，随后只执行一次177×15=2,655个根分布，包括父、七旧臂、七过滤臂。

父均值.204138300136，总体损失CVaR1.21771121855。下表全部是同一177个已曝光own-law世界：

| 原候选 | 原均值增量 | 过滤后均值增量 | 过滤后总体CVaR变化 |
|---|---:|---:|---:|
| 直接Q147 | −.057427359 | +.017068358 | −.006919330 |
| 直接Belief49 | +.003202401 | +.010916200 | −.001937969 |
| 联合196 | −.051585005 | +.018558109 | −.007602317 |
| PGD20 | −.060605420 | +.023033491 | −.013289697 |
| PGD100 | −.057701411 | +.018347347 | −.007551981 |
| PGD500 | −.051585005 | +.018558109 | −.007602317 |
| PGD2000 | −.051585005 | +.018558109 | −.007602317 |

七臂每世界均值均无下降。Q147为39正、138相同；PGD20为52正、125相同。总体风险虽都下降，Q147仍有17个世界CVaR升高，PGD20有16个；Belief49本批没有逐世界风险升高。

该原过滤事件子CPU12.403462秒、wall14.071652秒，零新网络前向、拟合、LP、梯度或权重修改，其自身证明显式状态控制器的改进。后来独立的6.9节事件已将其中B49教师实现为实际共享权重；其余控制器不能据此一并称为权重实现。上线配置未替换。[完整七臂原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2ffcf44091713cbf6e426c88d7a48e8f487b9fb6/research/wsp_old196_joint_filter_177_20261221_0b80)。

已保存的[七臂收益与风险对比图](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2ffcf44091713cbf6e426c88d7a48e8f487b9fb6/research/wsp_old196_joint_filter_177_20261221_0b80/result_delivery/Seven_Arm_Saved_Result_Comparison.svg)同时保留原退化和过滤后的结果。

### 6.3 固定射线：完整负结果

先沿原编辑方向求所有状态安全区间，再改为候选自身正概率可达支持的精确区间联合，仍得到同一全局集合：[0,92847074608998600671232/2930762443773142516211888355378317]。最大α约3.168×10^-11。

新可达分析没有遗漏远处第二段可行分支；单个old33_08_train_07已经将其限制到同一范围。最终1568B候选与旧小幅度候选逐字相同，147字变、49保护。已有实际生产者检查完成153,968个头部计算，76,984个动作全部与父相同，因而任务质量没有提升；没有为同一候选再做重复前向或PMF。

新的可达分析CPU10.311161秒、wall10.641368秒，读取35,844,196B，372,644次区间运算。完整296,248B归档已逐块下载、SHA/CRC/所有成员核对。它排除的是这条固定方向，不是所有高维编辑。[负结果和完整交付](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d67172e0d5f07db69b80de682f44d91c49b154e0/research/wsp_actual_reachable_safe_ray_20261222_0b80)。

### 6.4 Q147共享权重实现：原方向盒的精确排除

对固定φ=(H48,1)，Continuation的147个绝对参数共同决定所有状态，不能逐状态独立选择分数。原研究冻结教师、合法动作及first-index平局规则；STOP为0，终末分数取保存父Q，只允许父/参考参数定义的逐坐标方向盒。没有把该盒扩展成整个147维空间。

原系统含4,569行、147列、202,321非零项，源于1,377个教师正支持状态和1,200条边。浮点primal先出现bad_alloc，单线程有界续接得到status2；均保留，浮点状态本身不构成无解证明。后续一次独立dual提案复用原CSR，经相邻浮点区间与精确有理数完整核验；23个乘子严格正，4,546个零，没有剪裁、重新归一化或重建教师。

\[
\Lambda=\frac{576460752303423407}{576460752303423488},\qquad
\delta=\frac{43478736066058343875835813614455340185}{1361129467683753853853498429727072845824}>0.
\]

正行缩放sᵢ≥1，去除原充分裕量m=2^-40最多使间隙降低mΛ。保存原字精确重建得到

\[
\delta_0=\delta-m\Lambda=
\frac{43478736064820403836550433513502391449}{1361129467683753853853498429727072845824}>0.
\]

因此**同一教师、原方向盒、精确仿射模型内，连允许目标与竞争动作平局的零裕量弱系统也不可行**。这支持停止反复求解该固定问题；不排除其他方向、隐藏表示、教师或仅部分收益。原H1a29de0f4b6-d253-a803 durable exit0，1,519个支持非零项、15,454次有界精确操作，CPU .502551047秒；保存结果的独立去裕量核验CPU .025190038秒、9,142次有界Fraction操作。没有生成候选、调用模型或重跑DP。[完整证明、源码、失败与原始回执](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/619f18217a7d5963dc6ca67e554464843a3f3516/research/wsp_q147_interval_farkas_20261222_0b80)。

23条正乘子行位于21个世界、23个状态，涉及Q1=WAIT共21次、Q3=REPAIR共10次（8行重叠），Q2未出现。这是该见证的支持定位，不是最小冲突集、权重重要性或全部无解原因。[原字与动作语义定位](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9c0c2612dd6e95c86ae234c8c192de6b6c3dc1cd/research/wsp_q147_farkas_support_join_20261222_0b80)。

实际F64推广还需独立误差桥：若每正行目标/竞争动作误差界为E_t、E_c，且δ₀>Σᵢλᵢ(E_t+E_c)/sᵢ，则同盒实际分数也无法实现教师；共同界E时，δ>(m+2E)Λ充分。序列化点仍在原闭盒内时已经是合法绝对参数点，不重复叠加序列化误差。在最近偶数binary64、49项点积至多100次舍入、|参数|≤16、|H|≤1、溢出/下溢受控等明确假设下，Continuation条件界E_C≤784γ₁₀₀+2^-1000<2^-36。

原NumPy @会重算受保护终末行并经过sigmoid；参数字不变不能自动保证输出逐字不变。实际BLAS算序、行独立性、终末误差与完整Actor同H48仍须核验，故没有把精确仿射排除冒充已闭合的实际F64族排除。[条件桥与源级边界](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/44752a2e7906014fc6ce63751362d64d1017a9bf/research/wsp_q147_f64_error_bridge_20261222_0b80)。

### 6.5 新增全阈值风险结果：Belief49控制器的保证更强

令h_X(η)=E[(X−η)+]，父损失有限支点为z₁<…<z_m。只要每个父支点都满足h_candidate(z_k)≤h_parent(z_k)，便可推出所有实数η的同一不等式：内部区间用候选hinge的凸性和父hinge的线性；左侧用1-Lipschitz界；右侧必须检查最大父支点的零hinge条件。由CVaR的阈值表达可得所有尾部质量β∈(0,1]风险不增，并得到均值损失不增。

已经对177份完整精确PMF执行这项检查，固定全部七臂，不更换教师。4,128个被解析原子、504个世界内父支点、3,528次候选—父阈值比较，全部完成且UNKNOWN=0：

| 过滤控制器 | 全阈值通过世界 | 违规世界 | 与父完整分布精确相同 |
|---|---:|---:|---:|
| Belief49 | 177 | 0 | 154 |
| Q147 | 154 | 23 | 138 |
| 联合196 | 154 | 23 | 132 |
| PGD20 | 152 | 25 | 125 |
| PGD100 | 154 | 23 | 133 |
| PGD500、PGD2000，各自 | 154 | 23 | 132 |

因此Belief49过滤控制器在这177个own-law世界各自成立全阈值止损顺序，对这些世界任意相同混合权重和全部β的CVaR都不增。23个不同分布世界对应此前23个均值正改善。其他臂保存了精确正差见证，首个旧世界甚至在父最大损失阈值仍有正hinge；总体β=.05的改善不能替代这一更强约束。

原事件H1a29db2d36d-d253-a2f3 durable exit0，CPU .200516秒、wall .438266352秒；12项独立小夹具通过，54,674次有界有理数运算。0新模型、DP、PMF生成或拟合，只读先前封存的分布。该原事件本身没有生成权重；6.9节后来以全部教师正支持动作匹配建立B49真实权重的继承条件。该继承仍限同一177世界与完整初态、law、mask、费用和终止合同，不覆盖新law、未见场景、任意逐步切换或实际交易收益。

[全阈值推导、固定源、原始结果与完整档案索引](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/97c48b96c4c7e7f1475b106fcae248497fce3c96/research/wsp_filtered177_stoploss_order_20261222_0b80)。41个公开文件220,841B已全文Git回读；私有完整档案1,377,125B/SHA013f9d3a3104a58c89a6873d429b21491f898fc93059bb28a4bc9237a18418e3的377个CRC、376个成员SHA另由ROOT核验，原PMF未公开。

上述全阈值顺序还给出一个直接终末效用推论：对相同初始标量w、相关区间上取有限实值的任意非递减凹U，有E[U(w−L_new)]≥E[U(w−L_parent)]。证明将φ(l)=−U(w−l)在两分布的合并有限支点上写为常数、非负均值项与非负hinge之和。它省去对每种终末风险偏好重跑模型的需要；新增资源价格、时延流和递归动态NDU需要另核目标。[完整推论与条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d87820671f127ef6df1f5e9562f621597f63f26e/research/wsp_integrated_delivery_20261222_0b80/NDU_TERMINAL_UTILITY_COROLLARY_ZH.md)。

### 6.6 B49逐状态兼容性：原必要条件预检

固定filtered_direct_belief49教师，对原177世界/76,984状态图重新做一次教师正支持BFS，得到1,236个状态、1,059条正概率边。只比较该教师可到达的状态；没有把父支持或全图一律当成候选必须满足的集合。

每状态冻结Q0…Q3、合法mask和教师动作，两个提交分数为(−g,g)、g∈[−1,1]。按first-index平局规则求精确可行区间，1,236个区间全部非空。以(H48原384字节、固定Q原32字节、mask)为完整键的1,236组全部单例，组内区间交为空的数量0。预检本身不说明H48单独全异，也不证明49个共享参数同时实现；后续共享参数构造与实际验收见6.8—6.11节。

原H1a29e500b3e-d253-b2d2 durable exit0；CPU .731819625秒、wall1.024636363秒，读取29,978,528B、gzip累计展开118,837,943B，0新模型/LP/DP/PMF。支持状态分组为7旧、143train、101val、782IID、203OOD，均为此前已曝光数据，不能改称新盲测。[预检源码、数学、原始事件与结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68a86e3e58be485edf18259b8d38aa19df7a41fb/research/wsp_b49_filtered_teacher_realization_20261222_0b80/README.zh.md)。

### 6.7 部分实现的误差预算：按第一次动作分叉计量

若共享权重不能完整复制安全教师，可先给部分复制建立损失界。在相同初态、转移law、合法动作、费用、终止和有限时域下，令q为沿教师轨迹在终止前第一次进入“候选与教师动作不同”历史的概率。共享随机性耦合在首次分叉前完全相同，因此对有界路径函数f，|E_candidate f−E_teacher f|≤q·osc(f)，轨迹分布总变差≤q。q不是所有分歧状态占用概率的简单和，也不是父策略占用率。

若两策略全部可达路径的损失都在已验证[ℓ,u]内，R=u−ℓ，则平均损失增加≤qR。令h(η)=E[(L−η)+]，可用q[(u−η)+−(ℓ−η)+]控制每阈值误差，尾部质量α的CVaR误差≤qR/α，并同时不超过R。必须用教师相对父模型的真实改善裕量抵扣这份误差；154个父/教师分布完全相同的世界没有正裕量，不能凭该粗界接受q>0。这是充分条件，不通过不等于候选实际必坏。

对非递减凹终末U，效用下降≤q[U(w−ℓ)−U(w−u)]。对J=Ereward−κCVaR−c_D ED−c_F EF，q缩放的D/F成本须是两策略共同的路径函数；即使动作相同也新增的前向、存储或门计算成本应另减c_Dε_D+c_Fε_F。混合世界的CVaR必须先构造共同混合分布，再用q=Σwᵢqᵢ，不能平均各世界CVaR。可进一步按互斥首次分叉事件求和细化界，并保留之前已产生的费用。

这是标准耦合界在本项目的明确应用，尚未计算实际q、候选PMF或新质量结果。完整证明已独立审阅并修正实现成本条件。[首次分叉误差界与审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/87cd498314ee649c5f29b88f6414aecad939e541/research/wsp_partial_teacher_first_disagreement_20261222_0b80/FIRST_DISAGREEMENT_BOUNDS_ZH.md)。

### 6.8 原一次B49 QP：候选确实失败，失败原因已分离

在原1,977行、49参数和原球下，唯一浮点QP运行完成，但实际存储点有10条精确原约束违规。父头1,236行复现通过，候选头有1个教师动作不符；Q0…Q3保持原字、147保护字和原球均通过。违规发生在旧33组的一个验证世界：应选Q2却选Q5，两分数仅相差27个该处ULP。浮点求解器的容差停止不能替代first-index动作合同，也不能由一次失败推断整个49维族不可行。

原H1a29e8e91f9-d253-b7bd durable exit0，完整事件CPU1.747821756秒、wall1.823519024秒。候选正文1,568B/SHA 7a4919bc25811c1a33f0a2ed8921c2c67c968a83177937a0ed5aba3cf8da8e82保持拒绝；原10条违规均位于原23活动行中。零等式数0、modular rank字段0，独立满秩见证程序没有运行，不把预备源写成已执行实验。[原失败、固定源与私包身份](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8455623b8101e9f020da609f739656f8edd58899/research/wsp_b49_shared_head_feasibility_20261222_0b80/README.zh.md)。

### 6.9 一次精确修复：49个实际权重完整实现安全教师

后续另冻一个事件，仅复用原23活动行及原顺序，从真实父β₀解一次有理数LDL系统：C=A_I、CCᵀλ=b_I+g1−Cβ₀、β*=β₀+Cᵀλ。g由原球和一次最近偶数序列化界事前推导，约1.2551729190×10⁻¹⁴；它只加强候选生成，不改变最终原b、原严格动作余量或原球。没有重新求QP、选活动集、径向缩放、ULP搜索或候选网格。

先以有界精确算术核β*的全部1,977个强化行与原球，再将49坐标各RN一次，以实际存储字核全部原行、原球和147保护字，最后运行原cached Q/sigmoid生产者。父头1,236行完整Q原字复现；候选1,236个教师正支持状态全部动作相同，固定Q0…Q3零差异，相对父有24个动作改变。候选正文1,568B，SHA 471acc6fb29e3d36f0093cf8c4bdd5bb20f3a8ee271730df63918283448f9f33。

在相同初态、own-law、合法mask、费用、终止和payoff下，完整教师正支持匹配可按轨迹归纳继承教师分布。因此该真实权重在固定177世界继承均值增量约+0.010916200、均匀混合的5%尾部CVaR损失变化约−0.001937969，并继承逐世界、全部阈值的stop-loss不增；后者也适用于这些世界任意共同混合与全部CVaR尾部比例。154个世界完整分布相同，23个世界均值改善。这些是原分布结果的合法继承，本次没有重算PMF或用新的数据估计质量。

原H1a29ebdb782-d253-bbe7 durable exit0、完整435B stdout与空stderr；40输出文件848,210B已完整回收并由ROOT核全SHA、phase seal及保存动作/Q字。实际CPU3.049369610秒、wall3.099630482秒，不含前次QP、教师构造及预检。真实事件前独立127断言极小资格通过。完整私包1,282,930B/SHA 95eb5804e0b9a287db48bb4e545f8ea02cdb14e63d3a38108c371b9d153b5bc1，ROOT核211成员CRC、210对象SHA及303逻辑映射；五件原compact输入保持外部路径和SHA绑定。[87个已全文回读的源、协议、原事件与结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1d7520b22314bc30bb41ec9d44f07cba8c68517b/research/wsp_b49_exact_active_repair_20261222_0b80/README.zh.md)。

该事件证明一个固定共享权重实现的存在与实际可执行性。它不证明所有76,984状态都匹配教师，也不覆盖新世界、独立law、生产物理成本、递归NDU或Pocket4大模型；参数存储误差界没有替代实际BLAS/exp/sigmoid验收。

### 6.10 同49参数的一阶梯度对照：固定两臂均完成

对同一min ½‖β−β₀‖²、Aβ≥b问题，另冻两条非负对偶投影FISTA轨迹，分别用原b与同一事前g强化的b+g1。两臂各从λ=0开始，固定8,192步和1/96,873以下的保守步长；不读取原活动行、乘子或修复参数，不热启动、改步长、早停或事后挑中间点。只验各自终点，完整轨迹保留。它是一阶凸梯度基线，非全网络反向传播，且不宣称等CPU或等先验信息。

| 验收 | 一次精确修复 | 原b梯度8,192步 | 强化b梯度8,192步 |
|---|---:|---:|---:|
| 原球与147保护字 | 通过 | 通过 | 通过 |
| 原1,977行违规 | 0 | 11 | 11 |
| 实际教师动作不符/1,236 | 0 | 11 | 11 |
| 固定Q0…Q3差异 | 0 | 0 | 0 |
| 相对父动作改变 | 24 | 25 | 25 |
| 可继承固定教师PMF | 是 | 否 | 否 |

两臂合计16,384次梯度、32,391,168行梯度访问；一次公共父头1,236调用及两候选各1,236调用。每臂原行与强化行均有11条违规；原始问题的primal−dual为负来自原始点不可行，不能称为有效的负最优性gap。11个动作不符只说明不满足教师实现合同，本身不证明收益或风险一定更差。

原H1a29ec33d7b-d253-bc74 durable exit0、完整423B stdout与空stderr；全部105输出8,210,736B及5阶段封存结果均回收，ROOT复核两臂全部保存动作行和固定Q字。总CPU2.538782631秒、wall2.736257469秒，低于精确修复事件3.049秒；本对照支持固定预算下的完整约束实现优势，不支持速度倍数或梯度普遍失败。完整私包2,422,073B/SHA 94a69c1b6a4133ff138c699c5ec266abc5080c08f17c2f67df697495ab5c842f，138CRC/137成员SHA全通过。[79文件413,798B已全文回读的源码、协议与原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bb9adfdd65d97c8c4e76a7de6005b9761c35eaa/research/wsp_b49_matched_dual_gradient_20261222_0b80/README.zh.md)。

### 6.11 成功修复的连续最小改动界

原保存23个活动乘子全部严格正。结合精确构造的驻点、活动等式、全强化行可行性，KKT充分条件给出β*是强化连续最小改动问题的唯一最优点；其位于原球内，加入原球不改变该结论。将λ在其他行扩为零，对原b的有效对偶下界为D₀=P(β*)−gΣλ，P(β)=½‖β−β₀‖²。对已通过原行与原球的存储点β̂，有0≤P(β̂)−P(βopt)≤Δ=P(β̂)−D₀，且‖β̂−βopt‖²≤2Δ。

一次保存量分析得到Δ≈9.7808935554239065×10⁻¹⁴，严格小于9.780894×10⁻¹⁴；距离向上界为4.42288×10⁻⁷。原b仍含原严格动作余量，仅去掉额外存储guard；βopt是原连续约束加原球的唯一最小改动解。此界不宣称F64离散格点或全局NDU最优。它给同一约束下停止重复训练提供定量依据。

唯一exec5e92ba读取385,049B保存输入，0新矩阵、求解器、梯度、模型或DP/PMF；fsync后CPU .045080616秒、wall .055210508秒，外exec wall .126145027秒。精确分数、整数平方根向上界、完整证明和两份独立静态审阅已9文件40,656B全文回读。[连续最小改动附录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/901b063f9c3815a78151baf36d6d64c3f614af7b/research/wsp_b49_saved_optimality_bound_20261222_0b80/README.zh.md)。

## 七、NDU：任务收益、全局约束与真实成本

### 7.1 四约束的最新上游进展

只提高均值减风险罚项可能选到STOP。最新源码同时要求均值≥父、完成率≥父、调用数≤父、总体CVaR≤父，利用终末损失阈值的有限并集求解。固定η后，约束向量g=(μ,Q,−C,−Hη)，Hη=E[(−R−η)+]/β；浮点LP提出列与乘子，精确Fraction恢复和完整DAG定价给出上下界。

原两个开发世界、两law各自优化，κ∈{0,1/4,1}、c∈{0,.01}共12设置都闭合到1e−9。κ=c=0时，learned均值.162340338211→.223679826009，independent .175481470889→.235187422051；调用约5.5→1.5，完成率1、总体CVaR1.05保持。κ=1时一次终末Call/Put的均值增量.04375，风险1，调用1。

它们是策略列/轨迹混合，不是平均神经权重。18,366次完整DP、151,390精确基本方程、3,548排除阈值，最大间隙约1.97e−17；子CPU188.604秒。本轮全文读九文件并核Git blob，未重跑求解。两law分别最优不证明共享147权重可实现，只能为同约束共享策略提供上界。

[固定上游](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7af15e1d37e5b211f741bd715654f20a5d4eed64/research/wsp_four_constraint_ndu_20261222_a467)；[根审与参数域落差](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/326c3296e9e77ead4b75a3ec6f214370e65bc1df/research/wsp_four_constraint_weight_domain_review_20261222_0b80)。原子损失的阈值表示采用[Rockafellar–Uryasev一般分布结果](https://sites.math.washington.edu/~rtr/papers/rtr187-CVaR2.pdf)，不把早期连续性假设直接套入原子模型。

### 7.2 七臂的严格条件成本前沿

D为预期决策数，F为回退时可能额外查父模型的次数。编辑查询、父查询、门操作价格为c_e、c_p、g，风险系数κ，均非负且同类价格跨候选相同：
J_i=μ_i−κr_i−(c_e+g)D_i−c_pF_i。
路径任务费用已在μ内，不能重复扣。价格尚未测成真实货币或时延；F也不是本次离线表查找真正执行的查询数。这是原状态过滤器的实现成本模型：B49压缩为直接权重后，固定任务轨迹可以继承，实际是否仍有gate、父回退、共享encoder或存储成本须按新实现重新计量，不能机械照搬原F和g。

保存Q128区间的精确计算证明，P=filtered_PGD20、B=filtered_Belief49的分数3J_P/4+J_B/4，在均值、风险、D、F四项最不利端点均严格支配其余五臂。因此共同非负价格下，七臂最优者只可能是P或B。这里只比较实数分数，没有执行混合策略或假设CVaR线性。

J_P−J_B约为.012117290841+.011351727926κ−.085720119183(c_e+g)−.880010749892c_p。若父子查询同价c，边界约c*=.012547275052+.011754546001κ−.088761912794g；临界附近用精确区间判断。它不比较所有策略，也不更换固定Q147压缩教师。

第一分析读四个保存文件385,737B，CPU.084秒；一般价格扩展另读三文件100,717B，CPU.101秒。两次零新模型、PMF、DP或优化器，独立静态审阅无数学阻断。共享encoder、门构建/存储、完成率及候选相关费用仍须另计。[两次结果与原始回执](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/326c3296e9e77ead4b75a3ec6f214370e65bc1df/research/wsp_filtered_ndu_cost_frontier_20261222_0b80)。

若新增硬要求“这177世界逐世界、全部尾部比例风险不增”，前述七臂中只有B通过6.5节检验，P不再属于这个可行集合。价格排序必须在真正的硬约束可行集内进行，不能用更高平均收益抵消被禁止的尾部退化。这没有更改已经固定的Q147实现实验，也不是所有可能策略的最优性结论。

### 7.3 从显式过滤器到参数实现：部署成本的条件账本

在6.9节已核的同一固定世界与law下，参数策略与教师具有相同的路径分布，故任务回报、风险、完成与决策数相同。实现方式的查询数则可以不同：显式过滤器每步执行候选与门，并可能查询父；直接权重路径无需在运行时读取该教师表或另查父。动作分布一致不等于两套程序物理成本一致。

令d为共同预期决策数、f为原过滤器的预期父回退次数；原候选单次成本cθ、门成本g、父查询成本cp，参数实现单次成本cπ。将新增存储/验证的每episode预期成本记为s，相对于已有过滤器的非负新增离线成本记为Cedit，并以正整数N个同分布episode摊销。逐次成本须为常数，或以对应路径加权期望替换乘积；所有成本先换算到同一NDU计价单位。相同任务与风险项相消后，直接记账给出

\[
J_{\rm patch}-J_{\rm filter}
=d(c_\theta-c_\pi+g)+c_pf-s-C_{\rm edit}/N.
\]

若B=d(cθ−cπ+g)+cpf−s>0，N≥Cedit/B才足以得到计入摊销后的非负收益差。若单次网络成本实测相同，可简化为B=gd+cpf−s；架构和参数数目相同本身不能代替这项实测。完整发现账本仍须保留原失败QP、教师构造、资格、修复与验收，不能把3.049秒写成全链成本。此公式以已经建成的过滤器为基准；比较两臂完整生命周期时，共同教师建设成本应相消，Cedit改用两臂离线成本差。若单边使用整个非负发现成本Ctotal≥Cedit，右侧变为实际收益差的保守下界，N≥Ctotal/B仍是充分条件。尚无真实价格、N或生产NDU数值；新世界上还须先确认任务/风险分布，才能使用相消条件。

## 八、HeptaRuntime原生WSP实际进度

### 8.1 F32与F64正式事务

F32事件使用真实Pocket4 adapter格式，HIA原生输出接入正式Rust MCP；generation0→1，质量拒绝后恢复到generation2，完整adapter原字恢复。这验证编辑/恢复，不证明模型收益。[F32正式闭环](https://github.com/TrillionniumFoundation/hepta-runtime/commit/c1a3ddcc87db61ec6a67047acc00f68d20db55df)。

F64事件完成196字头部工件：49字改动、147字保护，完整文件2,248B。HIA forward输出是两个tensor replacement的唯一来源，inverse从正式MCP候选生成。weight_artifact_restore使用Rust独立保存的逆manifest恢复b2与W2；两条路径均等于完整父文件。16个有回应RPC含初始化、列工具和14工具调用，无未知mutation。

实际使用rea_inspect_model、rea_read_model、session快照、weight_artifact_patch、weight_artifact_restore。质量决定绑定父/候选、epoch、generation和HEAD，保持quality_qualified=false、eligible_for_adoption=false，理由包括learned_mean_utility_not_improved与production_NDU_unqualified。没有写入生产模型。该事务内没有模型前向；质量决定由客户端提供并绑定候选，模型/NDU评估器本身尚未在HIA中实现。

F64事务CPU约1.428923秒、wall1.501303秒；前置独立Runtime构建CPU334.453秒、wall341.316秒另计。原生调用26,861/25,045ns只是单次观察，不能当基准。119成员归档535,610B已重建核SHA，42文本全字Git回读。[F64完成证据](https://github.com/TrillionniumFoundation/hepta-runtime/tree/0f869f1bcc5103cd7c19354d99666addb5e6a5e7/experiments/weight/read49_f64_x230_hia_bridge_20261221_0b80/completion_v1)。

### 8.2 原生动作过滤

新HIA过滤内核已实际编译为26,016B的x86-64共享对象，并在研究v9 borrowed-buffer接口执行。先验证完整输入，再统一写输出；旧动作在安全集合内就保留，否则返回父动作。整轮一次编译、一次加载、40次原生调用，12次成功、28次按预期拒绝，80个内存映射全部关闭。

八个真实轴是七个候选和父对照，每轴76,984状态，共615,872动作。其余32个案例覆盖全部六种动作、最大131,072记录、长度与头部错误、非法动作/集合、末行错误以及拒绝优先级。所有返回值的高32位为0；每次输入整页未变；拒绝时输出整页未变；成功输出与执行前封存的预期字节相同。这里的40次调用没有重新求40个模型或收益分布。

实际回退动作数分别为Q147 7,471、Belief49 2,377、联合196 7,805、PGD20 7,393、PGD100 7,890、PGD500/2000各7,805；父对照为0。独立按177世界切片，再与1,239段原过滤gold、177段父对照以及原旧动作/父输入逐项核SHA一致。该步骤把已验证的状态控制规则落实到原生执行，未修改模型权重。

原事件自身CPU .262275秒、已回收子进程CPU .026595秒，合计 .288870秒；脚本wall .981340456秒，不含调度和跨主机运输。前置输入准备另计CPU1.965724秒、wall2.346134秒，归档导出另计CPU .302105秒、wall .422727秒。完整462成员归档1,757,515B，SHA256为80809bea4b554e28adb051a4f23aa0e75e3c67cb6e454bd5ce23a49df93ff8aa；已跨主机取回并独立核验CRC、所有成员、143个冻结源/输入pin以及40组完整前后内存页。ROOT首次页面检查器误把真实+32字节窗口当成0偏移，定位并修正检查器后完成核验；原生执行没有重跑，原失败回执保留。

该内核消耗外部已经生成的安全mask，尚不在HIA内构造风险门；实际宿主检查非重叠映射并将输入页设为只读，不能据此声称任意别名参数或所有后端都已形式化证明。live v8导出、生产采纳和端到端模型质量仍不在本次资格范围。[原生源码、完整归档与两份ROOT审阅](https://github.com/TrillionniumFoundation/hepta-runtime/tree/b4c1fe33e72a7de54f74fb77f37e6cc0cb0ec651/experiments/weight/hia_joint_safe_filter_20261221_0b80)。42文件已逐blob全文回读，并从Git分片重建归档核SHA/CRC。

### 8.3 B49精确标量区间：新增37次原生调用全部通过

新增586行scalar_interval.hia已编译成34,216B的x86-64原生库。给定有限F64原字Q0…Q3、合法mask与教师动作，求(Q0,Q1,Q2,Q3,−g,g)、g∈[−1,1]中使教师按first-index规则获胜的精确实数区间。整数字序、符号位与零规范化保留严格/非严格边界，不使用浮点减法、nextafter或sigmoid近似。先验证完整输入再写输出；无效输入与数学空集分别处理。

唯一原生事件实际编译/加载各一次，37调用含36合成案例及原177世界的1,236行真实支持轴；19有效返回、18预期拒绝。全部输入整页不变，拒绝整输出页不变，成功整输出与冻结参考逐字相等；74个mmap全部关闭。真实1,236区间全部非空，记录39,552B，SHA bcd4bfe5b286b49f3e715b9f3e186629375e36102a7db3e3141d6111a818c788。此处非空仍是逐行必要条件；共享49权重与实际sigmoid验收由6.9节的独立事件完成，不归入这37次原生调用。

原H1a29e8642de-d253-b708 durable exit0，stdout752B、stderr0均完整；工件fsync后自身与回收子进程合计CPU .289392秒、wall .575223774秒，输入准备另计 .053869/.147817秒。完整私包563,612B，SHA dae5d7aeed4e6aa6f65ef795b6514f253693bb9340af4f9bf9f569378eb05ff3，ROOT独立核418成员、417全SHA、138冻结pin及148整页，0科学重跑。没有新模型、风险分布、BFS、LP或梯度；live v8、全后端精化和生产采用仍未成立。[55个已逐字Git回读文件、原生结果与完整私包身份](https://github.com/TrillionniumFoundation/hepta-runtime/blob/e9c64186e7a486d45338fbb333d22cde595490e7/experiments/weight/hia_b49_scalar_interval_20261222_0b80/README.zh.md)。

### 8.4 整体接口及尚未HIA化的部分

工件读取与语义绑定→Agent诊断/固定提案→原生编辑→实际生产者与NDU验收→代际提交或原字恢复，各步绑定同一parent、允许支持、保护区、decoder/law、预算和版本。失败不能静默换输入或容差。

```mermaid
flowchart TD
  A["父权重与语义绑定"] --> B["诊断与固定提案"]
  B --> C["HIA生成候选"]
  C --> D["实际模型与NDU验收"]
  D --> E{"质量及代际通过"}
  E -->|是| F["CAS提交"]
  E -->|否| G["逆编辑与原字恢复"]
  F --> H["保存独立结果"]
  G --> H
```

CAS生产采纳路径仍是系统设计；8.5节的两个研究候选已分别完成实际证据派生的质量拒绝与研究接受，二者均按事前合同恢复父工件。原生字/字节内核确为HIA；MCP存储仍含Rust，协调及风险/LP研究含Python，质量/代际合同由客户端落实。研究v9 borrowed-buffer资格不等于live v8同样导出或全部后端形式精化。

REA适合借鉴可检查工件和受控工具接口。Agent“理解电路”必须落实为干预、对照、可重复预测和真实权重实现。固定tanh层的带符号隐藏置换能保留实数函数而改变坐标含义，说明patch必须绑定父模型与结构。

本轮再次固定核对REA主分支109cf43c42eaeac8b0001d46fa15977253c31b40的[模型文档](https://github.com/morluto/rea/blob/109cf43c42eaeac8b0001d46fa15977253c31b40/docs/model-artifacts.md)、[完整工具合同](https://github.com/morluto/rea/blob/109cf43c42eaeac8b0001d46fa15977253c31b40/src/contracts/model/modelToolContracts.ts)和ModelArtifactService。MODEL_TOOL_CONTRACTS只列inspect_model_artifact：支持GGUF、safetensors和特定PyTorch/pickle声明，输出名称、形状、类型、偏移等结构事实。默认header摘要不能绑定全部权重，full模式会读完整文件以确定身份，但仍不解释tensor payload，不推理、不写参数，也不作质量判断。HeptaRuntime中的rea_inspect_model/rea_read_model及weight_artifact_patch/restore属于本项目的接口与扩展，不能冒充上游REA已经具有这些WSP能力。

### 8.5 实际保存质量接入正式事务：一拒绝、一研究接受，均完整恢复

新增两笔固定事务把6.8节的失败QP和6.9节的成功精确修复，接到同一个既有HIA字级内核与正式Rust MCP。父body仍为196个F64字、1,568B；固定464B header构成2,032B safetensors，和8.1节旧2,248B工件分别记账。HIA输出是48个W2字与1个b2字正式replacement的唯一来源，147个保护字及整个父snapshot保持。

质量门先连接原科学H、冻结协议、phase seal、producer源、真实body及保存输出；正式MCP候选全读回后，才重新从1,236行合法mask、父/候选完整Q、教师动作和49字实际几何派生判定。每案检查14,832个Q字、2,472次first-legal选择、147个保护字和原球。旧summary只在派生结果后作一致性核对，没有手工输入接受布尔。本次没有运行新forward、BLAS、sigmoid、DP或PMF，范围是原177个已曝光own-law世界的固定教师实现。

| 实际研究事务 | 教师动作不符 | 相对父支持动作改变 | 派生决定 | 最终状态 |
|---|---:|---:|---|---|
| 原失败QP，body 7a4919bc… | 1/1,236 | 25 | 自动质量拒绝 | 完整父恢复至generation 2 |
| 精确修复，body 471acc6f… | 0/1,236 | 24 | 固定教师实现通过 | 按研究收尾合同恢复完整父至generation 2 |

两案各实际执行2次HIA native、14次正式工具调用、16次有响应RPC。正式逆manifest恢复、HIA逆输出与完整父view三者一致；最终父view SHA9104d948e1e2f114934f07125841863e81b4efc27ce6d23f2c5a4d061df24df8。原H分别为1a29ef523ec-d253-c063与1a29ef5d6ae-d253-c07d，ROOT直接读到durable exit0、599/589B完整stdout和空stderr；terminal completed/resource_pass均为真。写盘后CPU分别1.405039/1.338104秒，wall1.478025504/1.409445703秒；资格与旧Runtime构建另计。

接线前的静审发现并修复了实际回滚窗口：HEAD已rename而内存generation尚旧时，恢复曾可能误看旧父。现在finally及终末检查均以磁盘HEAD和它指定的实际工件为准。唯一微型故障资格在rename后抛错、再强制旧内存generation 0，仍由磁盘generation 1恢复全父至2；该资格0模型/native/MCP，CPU .052707316秒、wall .020100602秒。未知或部分恢复工件保持未解决，不标成功。

研究接受明确限定固定教师实现；production_NDU、eligible_for_adoption和production_adoption始终为false。自动质量与代际协调由可信host落实，Runtime服务与HIA内核没有证明整笔事务。回滚资格覆盖单写者和可捕获异常，尚不覆盖任意断电、SIGKILL或并发篡改。完整公开源、原事件、私有输出封存与读回身份随本节交付，不能把缓存输出判定改写成一次新的模型质量实验。

## 九、算力、原始事件与失败保留

### 9.1 云端与完整前向

Colab正式plan为NO_READY_ACCOUNT/AUTH_KEYRING_LOCKED；Kaggle独立正式plan为NO_READY_ACCOUNT、qiqian authenticated=false、ready=false、HTTP_ERROR。两者故障原因不同，均未分配GPU、上传私有数据、启动kernel或运行模型。Kaggle的35项工程资格、独立安装、源身份与计划拒绝已出版，77文件全字回读。[Kaggle实际记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/742126b00649e92b631fc098c0577c237d334f9e/research/wsp_pocket72_kaggle_private_gpu_20261221_0b80)。

原Pocket完整前向先后在文件mode和资源准入处停止，模型调用为0。新的最小完整前向合同始终为原三个输入0/15/31各重复两次，当前模型六次完整encoder+PRICE+ACT；不是父子各一次，也不是新质量实验。CPU替代路线作为独立平台事件，旧ROCm原字只作差异诊断；不能把CPU重复一致当作原Pocket环境通过。

独立CPU事件已完成：原H1a29db4e084-d253-a332 durable exit0；实际冻结基础模型和当前adapter执行完整6次encoder/scorer/ACT及6次额外softmax观测，3组重复各9通道均原字相同。完整基础权重及adapter的6个tensor字保持不变。新得到encoder CLS/marker和layernorm前特征；没有实验性编辑、优化、warmup或网络访问。

CPU为Torch2.15.0+cpu/NumPy2.3.5、F32、2个算子线程/1个interop线程，显式无autocast。CPU21.316359秒、wall16.589437秒，maxRSS2,322,564KiB；cgroup max/oom/oom_kill计数增量全0。它不是原ROCm或T4生产者的数值等价证明：历史七通道存在差异，保留为诊断；原552 NOOP失败与Pocket资源门没有因此被改判。

科学报告57,627B/SHA92569438f36d90fec157893d2a53f5c2ac1c07413750325df4a33b1d9d0d20f8，事件结果1,536B/SHAfd30845edae92fb8cf83e05c0c9bcfbc8d4eab3c765aa85c5ede30db56ea3b5a。原字段historical_bitmatch_diagnostic_only保存的是历史全部原字检查结果false；诊断用途由协议、event结果和真实重复检查独立定义，不将这个命名歧义改写成历史资格通过。

公共依赖下载原180秒失败、后续12件完成、两次部分安装失败及第三次成功均保留。最终32wheel共36,450,525B、6,739文件/134,679,231B完成原RECORD/CRC/SHA核验，34个实际包元数据和43个适用依赖核验通过；科学前后各复核完整声明文件。额外stage只换单流压缩格式以维持原尺寸帽，输入和科学协议未变。该六次重复资格单独关闭“当前checkpoint在独立CPU上完整可重复前向”的缺口。其后独立144次真父/子事件及原质量结果见2.4节；两个事件不合并改写为一次实验。

[完整CPU六前向公开源码、固定协议与结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fb6378f4c37001173d77e9d4da7796b51ad2d697/research/wsp_pocket72_cpu_sixff_20261221_0b80)。126公开文件718,813B全文回读；完整私有归档4,471,680B/SHA3983339124230ab36ef38acada0c6d6888a2a135e06c0432790796f4439b9f3a另由ROOT验证317成员CRC、316去重对象SHA、346逻辑文件映射，0科学重跑。基座及32wheel以外部固定输入引用，不在该小归档内。

### 9.2 主要成本均有实际口径

| 事件 | 实际CPU / wall | 发生的工作 |
|---|---|---|
| 官方SCAN程序重放 | 942.239 / 313.527秒 | 编辑校准与完整原任务评价；无新LLM发现 |
| 552尾部原失败 | 9.260 / 11.230秒 | 实际1104尾部，NOOP/边界失败保留 |
| 241世界统一环境 | 48.193 / 48.237秒 | 210,800 Actor、2,410精确DP |
| 196七臂实际头部 | 35.779 / 39.912秒 | 新旧缓存结合的实际头部/动作检验 |
| 177共同风险门 | 40.416 / 40.993秒 | 原父PMF、优势和费用前缀 |
| 七臂固定过滤 | 12.403 / 14.072秒 | 2,655根分布，零新模型 |
| 七臂全父阈值风险检查 | .201 / .438秒 | 1,239分布比较、3,528阈值比较，零新模型 |
| 147方向盒精确区间见证 | .503 / .520秒 | 一次独立dual、15454精确操作，零模型/权重 |
| 去除裕量的精确保存结果推论 | .025 / .034秒 | 原λ与间隙精确判读，零新CSR/LP/模型 |
| 最大安全小射线实际生产者 | 3.882 / 4.873秒 | 153,968头部、候选动作均不变 |
| 候选可达射线 | 10.311 / 10.641秒 | 精确支持/区间分析，零新前向 |
| F64 Runtime构建 | 334.453 / 341.316秒 | 独立保留二进制，未替换已有安装 |
| F64正式编辑/回滚 | 1.429 / 1.501秒 | 两原生调用、14正式工具调用 |
| HIA安全过滤输入准备 | 1.966 / 2.346秒 | 87输入工件、40固定参考输出，零模型/DP |
| HIA安全过滤原生资格 | .289 / .981秒 | 一次编译、一次加载、40调用，完整前后页 |
| Pocket当前checkpoint完整CPU资格 | 21.316 / 16.589秒 | 六次完整前向，3组×9通道重复一致 |
| Pocket真父/当前子完整模型对照 | 342.301 / 182.451秒 | 144完整前向、216共同上游位检、原72行首选动作零变化 |
| 保存144前向的概率诊断 | .039 / .137秒 | 原72行NLL/Brier，零新模型；外工具wall .266秒 |
| B49原一次QP及实际头验收 | 1.748 / 1.824秒 | 10条原行违规、1个实际动作不符，拒绝保留 |
| B49精确活动面修复及实际验收 | 3.049 / 3.100秒 | 一次精确解、一次49字RN；全部1977行和1236动作通过 |
| B49两条固定一阶梯度对照 | 2.539 / 2.736秒 | 各8192步、合计32391168梯度行；各11实际动作不符 |
| B49保存量最小改动界 | .045 / .055秒 | 385049B保存输入、精确对偶与距离上界，零新模型或求解 |
| HIA精确标量区间原生资格 | .289 / .575秒 | 37调用、1236行真实轴、74映射关闭 |
| B49保存实际质量接入HIA/正式MCP，两案 | 1.405 / 1.478秒；1.338 / 1.409秒 | 每案2native、14tools；分别1/0动作不符，均完整恢复父；零新模型 |
| HEAD rename后故障恢复资格 | .053 / .020秒 | 单微型夹具，磁盘1/旧内存0恢复全父至2；零native/MCP/模型 |
| 最新上游3,000步BP | 1,192.842 / 622.691秒 | 本轮只读其完成证据 |
| 最新上游语法600步BP | 5,875.299 / 2,948.061秒 | 本轮只读其完成证据 |
| 最新上游同257语法600步BP | 4,836.218子CPU / 2,430.629秒 | 本轮只读完成事件并单独重算选择 |
| 最新上游四约束求解 | 188.604子CPU / 95.533秒 | 本轮源码/结果审阅，未重跑 |

CPU可因并发高于wall；某些报告CPU包含初始化、wall从main开始，不能相除制造速度倍数。准备、编译、数据取得、失败、归档与科学主体分别记录，不把零BP当零成本。未将这些重叠/不同起点事件相加冒充本轮持续时长。

旧147投影、部分云预检和转运的UNKNOWN历史保持UNKNOWN；后续正常工具恢复可拿回已存在原件，但不将不存在job目录解释成“肯定没执行”，不重派原科学预算。同一固定候选字节/同一原生产者已有完整结果时复用其身份，不反复运行来凑时间。

## 十、交付与剩余阻断

### 10.1 已推送且逐字核验的重点

| 交付 | 固定提交 |
|---|---|
| Pocket4最新现场、实际checkpoint绑定 | 644d0176846a8f37a813fc72034e92a18f07f867 |
| Pocket4较晚采集状态、实际服务源与执行恢复诊断 | fe87b542cce1759d11a3aeefbfb14a9abe974f39 |
| 真父/当前子144完整前向与全部原始输出 | 33c3ecb7e15218757621ca84924dbea52f436c3f |
| 保存输出NLL/Brier后续诊断 | 1eda7df95a632c228112990c8e8f61b524f3de0e |
| SCAN同257坐标强BP完成核对 | 94b14588bfde4a0a56fb064dc9faa14c00eaefbc |
| Nicole/R³最新原始协议与复现工件边界 | dd2a7dd9c7cc4a19ebd780b141f1b9638a817221 |
| Neuron同147参数1024确认 | de6aaa730997530aee9a9204d7a6da29d3100a23 |
| 七臂177过滤实际结果 | 2ffcf44091713cbf6e426c88d7a48e8f487b9fb6 |
| 七臂全阈值风险与Belief安全结果 | 97c48b96c4c7e7f1475b106fcae248497fce3c96 |
| Q147固定方向盒与零裕量精确排除 | 619f18217a7d5963dc6ca67e554464843a3f3516 |
| 精确仿射到实际F64的条件误差桥 | 44752a2e7906014fc6ce63751362d64d1017a9bf |
| B49教师逐状态兼容性预检 | 68a86e3e58be485edf18259b8d38aa19df7a41fb |
| B49原QP失败、精确违规与实际动作记录 | 8455623b8101e9f020da609f739656f8edd58899 |
| B49精确修复、49真实权重与全部支持动作匹配 | 1d7520b22314bc30bb41ec9d44f07cba8c68517b |
| B49两条8192步匹配一阶梯度对照 | 8bb9adfdd65d97c8c4e76a7de6005b9761c35eaa |
| B49连续最小改动证明与保存量界 | 901b063f9c3815a78151baf36d6d64c3f614af7b |
| 部分权重实现的首次分叉误差界 | 87cd498314ee649c5f29b88f6414aecad939e541 |
| 条件成本前沿及四约束参数域审阅 | 326c3296e9e77ead4b75a3ec6f214370e65bc1df |
| Runtime F64原生事务完整证据 | 0f869f1bcc5103cd7c19354d99666addb5e6a5e7 |
| Runtime HIA安全过滤与完整归档 | b4c1fe33e72a7de54f74fb77f37e6cc0cb0ec651 |
| Runtime HIA标量区间37调用与整页核验 | e9c64186e7a486d45338fbb333d22cde595490e7 |

私有大载荷的保存位置、完整SHA、归档清单与是否已跨主机读回逐项记录。尤其不能仅凭远端ZIP存在就说本地/Library已交付。Library既有大文件配额失败没有触发删除用户其他资料；本轮源码和小报告按授权持续推Git，最终小报告的Library保存结果与私包远端位置记录在独立交付回执。

### 10.2 原目标尚缺什么

| 尚缺目标 | 本轮实际状态 | 闭合所需的具体结果 |
|---|---|---|
| Pocket4实测质量与交易收益 | 已完成真父/子144完整前向，旧72行两类top1未改善；Execution恢复拒绝、Gateway就绪超时与CAPTURE_UNAVAILABLE并存；历史ACT NOOP仍失败 | 以真实记录定位恢复拒绝，在不放宽守卫的条件下恢复可重放新输入，再于新时间分割检验任务质量、费用与收益 |
| 其他教师与部署范围的权重实现 | B49固定教师已由49个真实参数完整实现；Q147原方向盒仍精确不可行，零裕量结论保留 | 对其他教师或参数族另建合同；B49的新世界与实际部署信息须独立验收，不能将一个已闭合教师推广为全部族已完成 |
| 未见世界的稳定改进 | 旧64验证退化；最新1024对同147 Adam未建立优势 | 冻结方法与选择预算后，在未曝光世界独立比较；不能再用已见1024选参并称盲测 |
| 部署信息与解析状态对齐 | 177世界完整转移、价值与mask可审计；其中部分信息未证明线上可得 | 风险/价值门只能使用部署时允许的信息，并验证Reset、费用前缀和law的一致性 |
| 全部WSP组件HIA原生 | 字级编辑、逆编辑、动作过滤、精确标量区间与正式Runtime往返已执行 | HIA风险门生成、共享参数规划求解、存储/质量服务和live后端合同逐项实现与验收 |
| Colab/Kaggle优先算力 | 两正式plan因密钥环/认证未就绪拒绝；CPU替代已完成 | 现有账户恢复可用认证后，由正式plan分配资源；不重用未知原事件 |
| 全流程成本最优 | 七臂在共同非负价格下的条件前沿已证明；物理价格尚未测定 | 计量共享encoder、父查询、门生成/存储、延迟与质量成本，再求可行策略的实际NDU |
| 所有最新论文完整重现 | 官方SCAN等可执行部分已重放；多项仅有聚合、缺权重/逐题输出 | 获得缺失的官方工件后复现相应完整实验；当前读回与子步骤结果保留原范围 |

实际工程故障与数学负结果分别处理：输入/认证需要恢复真实可用状态；参数族或目标不适配需要改变明确定义的问题；未见数据上的质量优势需要新的证据。上述各项不能靠把阈值放宽、把控制器结果改称权重结果或补跑同一已曝光实验关闭。


“无需梯度”可意味着解析回归、LP/QP或固定语义程序，也可能仍使用标签、教师、模型查询和计算预算。因此下一步应先证明目标与参数族兼容，保留保护条件；对已固定的问题进行一次求解，以真实执行和独立数据验收；失败时依据具体数学、数值或资源原因回滚，并保留原始结果。
