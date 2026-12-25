# Robust first-feasible 四核独立静审

结论：本次限定读取的四核及十个直接依赖未发现确定代码或数学阻断；不是完整入口、外部 baseline 资格、实际有限案例或科学实验通过。本次 0 import、AST、模型、AD、LP、H、exp/log、fixture 执行与 Git 写入。所有已冻结源保持不变。

## 范围与来源

候选根为 /home/qian-qi/.cache/ndu-e96-robust-first-feasible-source-282018167c22-v1/core_review_v1。完整读取 SOURCE_MANIFEST、四 Python、CORE_SCOPE、DEPENDENCIES；按该清单完整读十个直接依赖及旧 SOURCE_FREEZE，共18件105243 B。首末全文、SHA、版本逐项相同，清单见 READ_IDENTITIES.json。候选4Py共230实际行；未扩展为全部导入闭包的重新审计。

## 同一行与原求值顺序

robust_staged_root.add 先调用原 add，原512行顺序、唯一ID、两角色 payload/整数law/cheap Fraction检查均实际在该父接口内；随后用相同 means 记录 baseline quality−candidate quality、candidate pixel−baseline pixel、candidate MAC−baseline MAC。三向量长度与父 rows 每步一致，末次必须512。

_ce_row 先完整调用父函数；父函数仍每pair建立 fresh cache，baseline 后 candidate、原 interval_score/actual_moment及CE_TRACE保存顺序保持。新增函数只把同一返回 moment.record 解析为原160网格，不生成另一moment、不改归约或新增exp/log。若父调用失败，不产生新的 robust row；若解析/预算失败，异常传播，不能转成数学拒绝。

finish 先由原 mean cheap 决定是否执行原CE，再消费全部512 signed值；enabled时paired moment必须512，否则必须0。原 SUMMARY 字段（含其原三门 accepted_for_retained_training_domain）不被重解释为九门通过；新增 robust_fixed_epsilon 和独立算术快照另列。

## 固定污染与九门判定

未改 saved_error_math.robust 使用 epsilon=[1,512]、eta5、完整512顶点。hard支持等于(511 sum+512 max)/512²；root上下端每个顶点对candidate/base采用同一污染权重，再取最大比率。基线和候选160-grid下端必须正，TV球替换显式false；root certified_strict / certified_not_strict / unresolved_enclosure 三态保持。

combine 先用原 validate_decision验证完整五门及原cheap/CE状态。root not_evaluated只允许原cheap_rejected且root为None。hard三项必须bool；root状态与strict True/False/None一致，all_four_conditions按有false优先、全true、否则None核验。只有原accepted true且四门全true才accepted；原五门true但四门未决为robust_unresolved，其余为rejected。原p/4不扩为逐context或鲁棒Armijo。

这里“原cheap false且CE未知”是已知九门拒绝，不把未知CE写为false；“原五门true且鲁棒root跨零、hard全true”必须未决，不被当作成功。原五门记录仍完整保留在 original_five_decision。

## 24槽顺序与最多14次新模型试验

Search继承原candidate schema、2048行重核标记、24槽k-major/seed次序。retained输入须恰10项、键在原order内、candidate逐字段相等，且旧trial complete/restored/evidence_closed；全部旧九门必须已经确定拒绝。核心不认证这些布尔的外部来源，未来来源caller必须与原H、Search、字值、诊断完整join，不能仅信调用方标志。

next在旧槽原位置消费原决定，不重新launch；未qualified和首过后槽保持原word/not_run状态。新launch前最多14 physical_attempts，launched明确禁止旧键。新complete须已running且恢复/证据闭合，结合九门后才选择。report完整态还核恰10旧键已消费、新completed≤14及全部最终状态；旧fail首错锁存/后续not_run_due_failure继承。

对当前实际旧前缀3/4/3，后续新槽在同seed所有旧槽之后。若未来错误caller提供非此前缀的retained映射，核心不据此提前证明可复用；完整态的未消费旧项门可能拒绝，实际caller仍必须核准确十项来源。缺失来源或清理失败是incomplete，不是鲁棒不可行证据。

## 实际工作与新算术

robust_work.reserve要求reuse=True、少于14预约，直接用原PhysicalWork.reserve，再明确设置endpoint hit的半额物理cap；没有先伪造一个新origin。原staged_work的observe/finish/check仍核完整512 hit、141 cached nodes/hit、candidate实际forward、原witness、原proof/CE及动态exp范围。check要求origin_seeds空，因此历史origin不计成本轮forward。累计旧9216 reverse仍按原e96_work.report标记上游，而非新reverse。

新增算术单个完整trial的源码手推返回上界（不含父物理/原CE/未来来源解析/父端重折叠）如下：

| 路径 | Fraction operations | integer operations | input integer checks |
| --- | ---: | ---: | ---: |
| add的512×3差值 |1536|0|0|
| enabled后两角色grid解析 |0|0|2048|
| robust无CE |1551|0|6|
| robust有CE |2581|8192|10248|
| 完整有CE trial合计 |4117|8192|12296|
| 14个有CE trial上界 |57638|114688|172144|

这是有限源代码计数推导，未执行案例。原Work上限8m/32m/64m、16384返回位不提高；检查整数/分数超界会拒绝。该新增核不把 Python比较/解析/gcd内部伪列为注册Fraction操作；这些仍属于过程CPU/内存。后继parent再次折叠必须另计，不能用表中child一次成本充当整个科学工作。

## 后继闭包仍需保留的边界

外部三个历史k0 origin需要同一模型/输入/teacher/奖励/完整512行与实际确定性状态的来源证明。旧SOURCE_FREEZE/RNG key不能改写成新key并宣称相同；跳过baseline不得改变candidate行为。该外部桥尚未交付，不在本次通过范围。

原 mean cheap→CE求值图已由继承保持，但未来实际入口必须调用这些新类，同时保留被继承的原模块，避免替换同名模块形成自导入；父端须从完整保存行独立重折叠新四门，并只消费新Search/九门决定进行新协议选择。原SUMMARY三门布尔不可替代新决定。

可证伪有限边界应覆盖：旧十项原位置消费且禁止launch；第15新预约拒绝；原cheap拒绝+CE None；原五门通过但root区间未决；鲁棒任一hard false；九门首过后只not_run；失败锁存；全hit工作且无历史forward混入。它们是后继来源/状态接线的范围，不声称本次已执行新资格，也不要求另建owner。

所有成功选择仍以父端完整收尾和Root实际H终态为准。没有生产采用、holdout结论或全动态NDU最优性结论。
