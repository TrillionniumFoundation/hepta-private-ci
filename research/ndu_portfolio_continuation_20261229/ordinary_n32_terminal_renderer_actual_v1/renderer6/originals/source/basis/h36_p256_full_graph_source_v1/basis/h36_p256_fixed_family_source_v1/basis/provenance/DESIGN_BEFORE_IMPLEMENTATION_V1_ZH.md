# H36 I/S 离线固定续行 → P256：最小实施方案 V1

状态：SOURCE_ONLY；本稿是接线方案，候选、测试、模型、native、provider和ref修改均0。
已得到ROOT继续实现授权；旧I/S58、four-modal selection v2、owner/decoder及数值库保持原件。

## 1. 查重结论

已有真正通用终值入口，故不新增ScoreLeaf假对象或另写NDU根算法：
causal_information_tree_v1.tree_contract e6fb6fab4cfea378d5284288e78b75dea019d343；
tree_solver ddcd7f372c5e8a67538e31d65bfdde720f3dc1f1。
完整读117行contract和98行solver。Node.terminal接受原finite_census_interval_v2.Interval。
原域M=4、S=2^256、Delta=1及rho/lambda/beta的精确F64字，与原H36模型一致。
旧MAX_HORIZON=4、MAX_NODES=127、MAX_ACTIONS=64、每节点最多4动作均不修改。
solver不reset WORK、参数或设置内置deadline；其全局WORK是累计诊断，非共享预算。

底层原件：
tree init 5e23d9c7a8a8347515b5ae6cafc6da73393dae15；
finite init 6066cee75de58a6e009ba93a5ef8c28e082e53e5；
interval_fixed 9342a2ba7e4b160cb9df1cb1219db237bdb73b94；
elementary 669b9c31dada89ce116612136a48e3f40387e729。
历史tree源码接受2de4379f419538fae51cf841089b51cdb4f337e6仍是source范围；
不把该历史接受当作本producer实际通过。

另复用已实际fixed-law20来源的87行control.py，全文不改，独立放入inherited_work：
fa57917afabf1a8ff86353129f1279dd2fda0268，SHA b1b641faff30c1bffce61c7c27c7c9b8764544dd347fb17b639170e068ab96da。
这样避免导入旧optimizer包__init__触发其无关完整求解器闭包。
仅caller可创建这同一Work；producer不new/reset预算或clock，I/S controller.work必须就是它。
该原Work的fixed/elementary观察正对应上述M4模块；tree自身4计数另完整读前后。

## 2. 原图与一条完整策略的区别

原全局进度图2478状态、7844服务边、2415 TAIL保持。
本次不是把该全图塞进≤257节点signed-DAG，也不优化全部H36策略。
对同一READY pre-state的每个合法首动作a，固定一条完整、条件确定性后续：
先执行a，再按该次已提交完整native plan的choice字段选择；进入TAIL后仅WAIT至槽36。
只读取choice作为固定策略定义，绝不读取ACTION/optimal/policy数值充当P256区间。
整个家族最多5条；每条仅保留其在声明确定性模型中全部可达的≤36步路径。
策略字节逐槽记原时钟、前后progress、action、tail、报价、精确fee以及截止终值。
首动作之外若临时replan，已保存的该条策略下界不再自动适用。

已处于TAIL时，sum(progress)可能小于当前slot：
必须从真实当前slot计算剩余WAIT，不能读旧progress节点的较早时钟值。
原cleanup/close不变为额外随机NDU步；其原费用在终值ticks中一次计入。

## 3. 精确费用与终值

使用原four_contract 2a81319695a53f1fccffd69c459e0a35b0b17ed3：
每槽费用c_t=slot_fee(progress_t, action_t)/10^10；
终值G=−terminal_debit_ticks(final_progress, QualityEvidence)/10^10，
其中I/S常量质量由原58件纯精确F32评分/舍入规则确定，T/V仍是原completion项。
holding、dispatch、资源price、未完成stop和close均保留原时点，不能重复扣净utility。
终值已含cleanup总项，不在反向链另造cleanup风险步骤。

一个具体兼容性原因：p=(1,0,0,0)后WAIT的原费为10153819/10^10，
约分分母仍10^10（34位），旧signed-DAG的32位fee入口不可普遍直用。
通用tree允许真正向外fee Interval；不需要放宽旧32位合同。

原READY状态中setup及已花历史费用已经发生，保留其原receipt/ticks和当前owner余额，
不再次插入未来NDU链。本包报告conditional continuation value，不冒称setup前全流程净值。
新分析、SQL/参数检查、来源读取、序列化及存储的host费用仍非原四轴tariff，
在真实测量/定价未给出前full_online_net_value与full_host_cost均未知。

## 4. 逐槽复用原求解器

对一条固定路径，先用原f.rational将G向外转换为原名义Interval。
从最后一槽向前，对每个真实槽只构造原Problem(horizon=1)：
节点0为唯一Action，概率Branch(child=1,numerator=1,denominator=1)；
节点1是前一次完整返回的真正terminal Interval；Action.fee由原整数tick向外转换。
调用原tree_solver.solve一次，并保留原Problem/Solution。不存在第二个可选action。
因此该次“树最优”就是同一唯一策略，两个端点都包围该完整后续。

不替换原_point_risk为手写g(v−c)：即使真条件方差为0，原矩算术仍产生向外舍入。
单步单调复合归纳保持每个真实后续值在所传Interval内；
每一实际槽恰好调用一次Delta=1备份，没有新增风险/时间步。
原terminal/fee validate有交盒行为，所以producer先验证真实tick域G∈[-4,0]、
c∈[0,RATE]，以及向外区间整体在原盒内；不能用裁剪掩盖不合法输入。
原inverse的完整rhs图像门仍实际执行，不能以纸面闭盒取代。

## 5. 同Work、前缀和计量

最多5(36−slot)≤180次原solve；180是硬上限，不预填实际。
逐槽至少保留原200000 inverse reservation，拟定完整单步预留200064，
包含两次单分支风险算术、两节点准入/记录的有界复合余量。
最多数值预留36011520单位；来源、路径、capture与序列化另逐次实际记入同Work。
既有Work上限100000000、最长300秒不变；没有为了成功追加第二份预算。

每次先保存待算Problem/终值/费用及位置，预留成功后才计solve attempt。
回调一旦返回，立即保留原Solution并计local return，再做库后读与外层末check。
原Work.atomic保留fixed/elementary差分；tree计数before/after另保存，不reset任何库。
错误保存原primary/traceback、已返局部结果、真实累计计数及secondary，
最后检查失败时只留下provisional，不标最终成功。
旧inverse内部没有合作checkpoint：一次有界原solve是不可细分的调用量子，
外围deadline不声称能在该原函数中途抢占；实际硬截止仍由既有ordinary监督负责。

## 6. I/S明确版本边界

旧four_modal_selection_increment_v2 只接受确切FourModalNduJoint/旧profile；
I/S58的OfflineContentController及新quality profile会被它正确拒绝。
新namespace h36_p256_fixed_family_v1以旧选择/观察原文作窄版本差分：
明确新schema、严格I/S确切类和profile、同Work、M4端点域；不伪装旧source_profile。
保留全部五成员绑定、READY/余额/operation/retained/quote门及前后真实owner观察。
source_generation独立绑定新producer与逐字继承数值库，I/S旧58 generation不改。
输出仍为同字段P256 ActionValue及完整固定策略字节；不授权任何dispatch。
新select入口仅解释该冻结家族，不能覆盖旧control_state历史或旧choose语义。

## 7. 原件容量与普通测试

原来源包括完整graph输入TSV、已提交plan TSV、setup receipt、quality原字节、
objective、同一snapshot以及每个原solve的Problem/Solution和库计数。
这些原件随caller持有结果/失败trace保留；不得只给它们的摘要便称完整交付。
紧凑选择记录仍使用≤5行、每policy≤32768B、producer record≤65536B、Decision≤524288B。
完整数值原件与已有native表可独立保留；不承诺把全部证据放入一个原4MiB owner snapshot。
实现须给各字段静态上界和完整逻辑保留总界；未知Python RSS不伪装成字节帽。

只加一套有限ordinary测试源：原terminal与fee严格门、剩余TAIL槽数、
小固定链与原horizon=2表示的一致性、真实重用同Work、
预算在原solve前拒绝、局部已返后的末检查、组合末检查保留。
不另造科学runner、oracle或模型调用，不复跑旧6/12测试。
测试中的声明式小输入不等于真实capture或I/S模型已运行。

## 8. 保留范围

仅OFFLINE_REPLAY_SUPERVISION_ONLY、同冻结请求/参数/记录I/S输出且执行成功的条件模型。
不把四独立请求称共同语义，不以historical quality提供免费的在线信息。
同一family的max-upper−selected-lower只给有限已声明策略家族gap；
global_policy_gap、自然条件覆盖、完整physical/host净收益仍未知，authority=DENY_ALL。
