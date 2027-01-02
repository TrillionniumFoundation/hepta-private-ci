# 原 F379 内 30 条 TRAIN 决策可行性：冻结源级方案

状态：SOURCE_ONLY / NOT_EXECUTED。不加载模型、不计算 C.score、不生成样本、物理字段、订单或线上采用。输入仅原 Stage A 748086 B ZIP；没有64 exposed输入。此方案已看过 selected704 结果，因此是诊断，不是新盲测。

## 1. 要区分的结论

原384 TRAIN中，354条动作保护固定332正确、22错误。只要候选在实际消费者上遵守这些动作，同样本分类数至多332+30=362；selected348最多尚可修14。这不是362可达到证明，更不是NDU界。old48物理词固定、current动作保护、zero-posterior parent预算4是三项不同条件。

同一12维向量 a 对所有行共享。原域P的379行完整保留：12非负、1父预算、354保护、12有限F32半词凸包。新行只是在诊断中要求原30未保护TRAIN同时正确，不移除或更换任何旧保护。即使30条是15个镜像对，本次仍检查30行，不假定精确镜像。

原已保存 feature/label用于诊断；没有重新计算encoder、filter、posterior或外推新来源。新纯有理LP点不是可存储F32字段。连续可行性、F32可行性、实际F64读出、分类质量和完整轨迹NDU逐层区分。

## 2. 三个固定 max–min LP

原读出理想值 f_i(a)=b_i+d_i^T a。canonical四词为[-a/2,+a/2;+a/2,-a/2]，old48逐字固定。新adapter复用六个原模块并独立展开四物理词验证b/d/幅值。q(h,+)+q(h,-)=mass_h，不强加每对和1。

仅在标准F64舍入/完整算术路径等前提成立时，沿原Γ99=99/(2^53−99)、T=196·2^-1074使用
e_i(a)=Γ99(Aold_i+Σ_h(q_h+ + q_h-)a_h)+T。
这是复用的条件性统一误差模型，当前没有升级actual backend资格。FTZ/DAZ、不同精度或不符点积路径不能默认为满足。

依次固定 I:yf；S:yf−e；N:yf+e。各自求maxδ，约束原P以及30个g_i(a)−δ≥0。当前a0在P，δ0=min_i g_i(a0)−1提供可行起点。P由正成本预算和非负/有限上界有界；所有margin有界，δ最优有限且可达到。

I正可行点只证明连续严格分类可达；I最优≤0只排除所有理想strict margins同时为正。
S正可行点仅给条件性连续充分余量，仍须F32物化与原379/实际消费复核；S无正解绝不是实际不可达。
N的精确对偶上界<0才排除actual正确的必要闭包，且仍以真实error前提为条件。上界=0保留UNKNOWN：原C.score以>0判+1，≤0判−1，不能抹掉零点非对称。
所有输出actual_correctness_exclusion固定null；不通过调用者布尔值赋予backend资格。

## 3. 有界精确 proposer 与独立检查

把x=(a,δ)记为13维，409行c+Mx≥0，目标e^T x=δ。从空working set开始，每轮在独立active行W的零空间投影e：
p=e−W^T(WW^T)^−1We。
p与W正交且e^Tp=||p||²。p非零时，对全部负slope行取最小精确slack/(-slope)，平局取最小原行index。新blocker在W之外且线性独立，因为其p内积非零；沿步长后所有409行重新检验。零长步如实计账。

p=0时，ν_W=−(WW^T)^−1We满足e+W^Tν=0。若有负乘子，删除其中原行index最小者，继续原循环；否则仅提出KKT答案。上限128轮、重复(point,working)或资源上限均INCOMPLETE，不宣称域不可行，也不承诺在该限制内有限收敛。未完成时保留已完成的精确可行点；是否可作为下界由独立checker另验。

独立checker不导入proposer或高斯消元；补齐409个乘子（未列者严格0），拒bool/重复/越界index，检查全部slack、ν≥0、所有互补项、13维e+M^Tν=0、30新行乘子和1，以及δ=c^Tν。故所有可行点δ≤c^Tν，等号处才称精确最优。非零dual支持附原name/row_id/role，不能称最小冲突或最大可纠正子集。

若c^Tν<μ，把该组合与δ−μ≥0相加得常数c^Tν−μ<0，构成原行的Farkas冲突。主方案不额外跑删一行试验或最大子集搜索。若需后续，另冻节点/调用上限；不从一个冲突推断全空间最多只能修复某个数量。

手算方向校验（未执行fixture）：a∈[0,1]且两margin为a−1/4、3/4−a时，a=1/2、δ=1/4、两truth dual各1/2；把它们改成a−3/4、1/4−a，最优δ=−1/4，dual不变。两margin a和−a在a=0给δ=0，必须保留实际zero-score标签边界，不能把闭包结论直接升级实际动作。

## 4. 实现和资源边界

四个新增模块是definition-only：decision_problem、exact_lp、independent_lp_check、run_science。六原数学/数据模块原字复用，原字段/label/354角色来源严格按9数据SHA和30成员ZIP绑定；所有384标签会被原混合JSON词法解析，且本诊断实际使用354的固定保护正确数与30新truth。latent字段被原JSON解析但不参与新目标。没有“承载标签文件未读”声明。

3次LP各128轮，最多384轮/384个≤13阶Gram解；独立全检查最多3次。构造一次原379并独立复核一次，额外30 truth独立四词展开。proposer/checker的算术计数只覆盖其已包装操作，不能冒充原构造模块全部Fraction辅助操作的穷尽计数。保存原模块计数、阶段entered/returned、iteration/drop/zero-step以及失败前缀。

建议总work50秒、每LP12秒、每check3秒、setup5秒，共用全局deadline；持久化和阶段切换也耗该总预算，所以不承诺3组全部完成。建议1CPU、CPU40/42秒、AS512MiB、单文件4MiB/总16MiB、外层成功退出门60秒。源只有源码，尚无owner/runtime/metadata准入；Root须选择正常支持该封套的资源路线或另审同等外层。不得改profile、换原UNKNOWN身份或隐性重试。来源与失败后保管必须由独立owner补齐，actual/science许可仍false。

input rational上限32768 bits，派生工作上限2^20 bits；任何边界拒绝表示NOT_CHECKED。保存格式必须用有界精确整数文本，不通过float输出近似。对偶/候选证据大于资源门时保留真实前缀，不以缺记录充成功。

## 5. 与下一价值路线的关系

若N给严格负上界，在误差前提可资格后定位表示/保护不可达；不能只更换平方loss期待全30纠正。若I或S连续正可行，下一步才固定有限F32实现与原消费者单次验证；若其确有分类收益，说明原平方代理未取到该分类方向，仍不是经济价值证据。

完整轨迹NDU需要真实ACT/ESCALATE/RESET、continuation、belief信息状态、费用和终止law。新704在原joint两个family都与current同动作；IID两个Gaussian次级设计的+2来自同一镜像seedpair。它们不为本诊断另选目标或误差常数，也不构成独立两次确认。更多同TRAIN二次优化的极小gap不能替代完整支付桥。
