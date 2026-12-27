# E6 FOSD 七臂实验独立审计
日期：2026-12-26（America/New_York）

## 结果与范围

独立复核已通过14,336个完整联合PMF、2,048个自身分布根FOSD检查、203组局部证书、1,002个局部CDF阈值、15,458次完整预测来源、30,916个保守下界字。FD接受77次终止，FA接受39次；无局部证书不可用回退，所有非接受均使用完整父预测。

新512个IID/OOD配对、1,024世界、7臂、2law没有重抽、没有新权重更新。自身分布的结构保证成立，两个law的pooled四指标均经验改善；42个预先声明的总体统计门全失败。不能据此否定已证明的own-law结构，也不能把经验改善升级为独立law总体优势或生产资格。

FD/FA是新增条件计算图后的Direct/Adam，不是纯147权重编辑。原Direct/Adam、tick=4的GD/GA权重及图均冻结不改。FOSD两臂不限tick，只在父continuation、子terminal且完整条件收益分布FOSD、均值严格提高时接受。

## 冻结与证据

主结果SHA：0850c2aee3b792f0003978b2348e5bfa30f16308ab70991ad0057727fda51603。
guard v3 SHA：8407021b6d309f10382894a167be1946144c96687e1632203a68c49619302e07。
runner v2 SHA：d4f46d7a92046914b75450297499fff0b0358e089d489959cbcadc2c67e5ac2a。

21,210同时坐标，42组比较，512个配对独立单位，原报告alpha1/40、log15。eta预先用第一轮E6 learned baseline校准，同cohort所有臂/law共用。旧数据使用如实保留，不能以新执行阶段old_reads=0声称全研究未读旧留出。

资格v2因selection_law seal字段缺失失败，新熵/世界/旧世界执行均0，边界native调用7，CPU不可得。修正只涉及资格seal。随后8个旧世界112PMF资格通过；因这批没有实际终止提案，再以已见动作方向选4旧世界56PMF，覆盖5次真实接受。它们不是新增质量样本，不用于选权重或超参数。

机器证明绑定真实Core/object/ELF；独立重算309项原生观察，34次选择child；原生产者还报告265个有理编码和3个float拒绝资格，本审查未伪称重跑这268项。模型有167解码指令、2机器终端路径、173符号步骤。证明只覆盖指定Safe Core机器模型和显式caller/loader/checker/solver假设，不认证外部PMF和law。

原始私有证据复核读取4,098文件，身份清单SHA为26b496740932ebe4282e4e51cff6e5806cf39fdd77bec4eeb04ecf167dd1c6fb；CPU3.133952332秒，无新模型/原生调用/世界。主代理另重算21,210坐标、168汇总下界；本代理重算336项区间算术，42个J恒等式、差分和门。

## 实际质量及完整取舍

表中全部为候选减父；mean/J正为改善，CVaR/任务数负为改善。CVaR是完整世界混合风险，不是逐世界风险平均。

|law / 比较|Δmean|ΔCVaR|Δtask N|ΔJ|
|---|---:|---:|---:|---:|
|learned FD−E6|+.002145731939|−.006246433803|−.078087010498|+.004488210494|
|learned FA−E6|+.000827392082|−.002202692977|−.034605052369|+.001724115850|
|independent FD−E6|+.002124746934|−.006221609458|−.078133998620|+.004461489285|
|independent FA−E6|+.000827669131|−.002297158618|−.034634995675|+.001748308742|
|learned FD−FA|+.001318339857|−.004043740825|−.043481958129|+.002764094644|
|independent FD−FA|+.001297077803|−.003924450840|−.043499002945|+.002713180543|
|learned FD−Direct|+.002037214059|+.010242367555|+.116799097590|−.001691368806|
|learned FA−Adam|+.001394000080|+.005218500751|+.056583507762|−.000476460186|
|independent FD−Direct|+.002221743695|+.010087333939|+.116824636329|−.001468336153|
|independent FA−Adam|+.001514124489|+.005049514278|+.056617296355|−.000314427044|

相对E6的IID/OOD/pooled、两law四项经验门均通过。全部比较26/42经验门通过，0/42总体门通过。相对未守卫子权重，守卫恢复均值，却牺牲更激进终止的风险、任务数和J收益，不能省略这项取舍。

相对tick图，pooled FD−GD的ΔJ为learned+.004202998067、independent+.004167941458；FA−GA分别+.001433591538、+.001416470223。

## 解析保证与跨law边界

首次接受节点在父策略树中互不为祖先，共同到达概率加权和过去费用平移保持FOSD，因此同own-law根均值不降、CVaR不升、任务决策数不增。严格改善需要正概率接受。未来PMF只用完整原父策略，不递归守卫自证；F64概率转换有理数并精确归一，费用是实际F64状态差。完整语义、证明范围和数据流审查见随包专题文件。

另做4,096个根分布只读事后诊断：learned下FD/FA均1,024/1,024 FOSD；independent下FD为1,023/1,024，FA为1,024/1,024。FD在OOD index249有约−1.5015964313e−15的精确CDF差异，该世界mean仍改善+.02031376409。不能夸大这极小差异为经济损失，但它明确了own-law精确证明不可直接迁移。两臂本批所有世界的mean、逐世界CVaR、任务数、J均未恶化；FD有74个世界严格mean改善，FA38个，其余收益分布恒等。

非实验数学反例另保留：own-law终止ΔJ=+27/200，替换law后ΔJ=−173/200。它不是checkpoint实测。

三个研究原固定log14/15/15可由25项正指数级数分别验证支持1/60解释，三组总预算≤1/20，条件为有效新抽样及浓缩假设。原alpha/数值下界不重写，不宣称项目所有历史及未来试验共同受控。

## 真实成本与NDU缺口

完整子进程CPU37.454148秒（user36.534621、system.919527），wall53.077114961秒，RSS133,444KiB。含import，不含外部HIA编译；内部CPU37.123272645、wall52.710098664，口径不同。

真实完整Actor共63,400次：五个原/权重/clock臂38,340；FOSD父/子24,972；clock参考84；FOSD参考4。两条FOSD仅15,458个策略决策，不能把一个native调用当总推理成本。

|项目|FD|FA|
|---|---:|---:|
|策略决策/native调用|7,692|7,766|
|online parent前向|7,374|7,625|
|online candidate前向|4,653|4,681|
|额外conditional baseline前向|445|194|
|根复核新增Actor|0（缓存）|0（缓存）|
|parent全前向CPU|.432920439s|.435453659s|
|candidate全前向CPU|.229186446s|.226142237s|
|online守卫总CPU|2.050943107s|1.963330785s|
|其中local PMF|.156677354s|.071902756s|
|其中CDF|.007986582s|.003541437s|
|其中native|.016534548s|.012797203s|
|另计根证明复核|1.056656453s|1.064757245s|
|learned完整PMF评价|3.266806252s|3.189888146s|
|independent完整PMF评价|.177098389s|.176014033s|

role/purpose是同一批前向的两个维度，不能相加。local PMF/CDF/native是online总计时子项；根复核另计。每law共享缓存并固定执行顺序，不用于隔离速度比。也不把本轮总成本除以旧solver内部时间声称编辑加速。

旧世界成功资格v3/v4总子进程CPU分别.333173/.438822秒，内部.288623077/.375374902秒。早先失败资格CPU未知。309原生资格内部CPU.002820306秒。编译/证明及原Direct/Adam优化另计。

原J的N是任务决策（含终止），没有给辅助Actor、PMF、CDF、加载或证明计价。因此任务N减少不是全局算力减少，本轮没有证明完整HeptaRuntime NDU净收益提高。

## 对原目标的含义

可执行的路径是：候选权重编辑→完整checkpoint验证→解析条件价值证书→HIA选择允许的完整预测→失败返回父模型。原Direct/Adam同支持同数据对照不变；TRAIN动作相同不意味着泛化相同；FD−FA经验优势也尚无总体资格。

Continuation Q/终止价值已有方向修正及自身分布保护。shared147全部目标不相容证明仍在；增加计算图不等于纯权重解决不可表达目标。Belief未校准，own-law可信度仍限制保证。First-Passage/Reset及Call/Put沿用原语义，未证明各自权重缺陷已全面修复。完整NDU需要计入守卫实际成本。没有生产模型写入、真实交易或部署。

有限条件PMF目前受固定状态上限约束。长horizon及更丰富Belief/Reset会扩大支持，不可把秒级小模型外推成大规模免费修复。

## 已完成的有限CVaR理论审查

FINITE_CVAR_OCCUPANCY_REVIEW_ZH.md核验了：完整有限可观测状态（必要时历史/时刻/费用扩张）、已知law、所有合法策略终止原子齐备时，枚举有限eta，每个eta解线性占用约束，覆盖静态根CVaR可行策略并达到该有限策略类全局最优值。

受约束最优策略可能随机化；固定原子下CVaR对概率向量为凹，不能把阈值可行集并集写成单一凸LP。跨世界pooled风险使用共同eta，不能平均逐世界CVaR。此项不是新通用optimizer、不是147权重类最优证明、没有新增模型调用。

主来源：

- Rockafellar–Uryasev 2000：[Optimization of Conditional Value-at-Risk](https://sites.math.washington.edu/~rtr/papers/rtr179-CVaR1.pdf)。
- Rockafellar–Uryasev 2002：[Conditional Value-at-Risk for General Loss Distributions](https://sites.math.washington.edu/~rtr/papers/rtr187-CVaR2.pdf)，尤其一般/离散分布阈值最小化。
- Carpin–Chow–Pavone 2016：[Risk Aversion in Finite Markov Decision Processes using Total Cost Criteria and Average Value at Risk](https://arxiv.org/abs/1602.05130)，费用/时间扩张与占用测度。
- Křetínský–Meggendorfer 2018：[Conditional Value-at-Risk for Reachability and Mean Payoff in Markov Decision Processes](https://arxiv.org/html/1805.02946v1)，有限阈值与随机策略。

## 工件与复现

INDEPENDENT_FOSD_AUDIT.public.json保存冻结绑定、336算术检查、42组差分、成本；RAW_EVIDENCE_REVIEW.public.json保存保留PMF/局部证书/完整预测审查；LAW_TRANSFER_DESCRIPTIVE_REVIEW.public.json保存事后跨law诊断。三个review脚本为实际审查代码。

FINAL_SOURCE_FIREWALL_AUDIT_V2.public.json、FOSD_GUARD_PROOF_SCOPE_ZH.md、ORIGINAL_PMF_SEMANTICS_AUDIT_ZH.md和LAW_MISMATCH_COUNTEREXAMPLE.public.json分别保存实际源隔离、证明范围、原F64语义和数学反例。FINITE_CVAR_PRIMARY_SOURCES.json补充论文精确出处。

公共包只保留源代码、合成native资格、Core/模型化证明、聚合结果、身份及成本。父/子参数、熵内容、逐状态私有记录留在ROG。完整私有原始证据位于math_work/fresh_fosd_holdout_v1，原始RAW_INPUT_MANIFEST.private.json留在comparison_work/fosd_guard_audit。

前三轮既有失败结果完整保留，当前不宣布所有blocker闭合。
