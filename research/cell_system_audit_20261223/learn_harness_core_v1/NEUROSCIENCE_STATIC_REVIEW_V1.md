# HAR 基础四源：独立窄静态审查 V1

结论：在声明的输入与调用者来源合同下，未发现阻断数学、随机流或预注册选择语义的错误，可以继续冻结人工资格。此结论不是执行 GO，不代表人工资格、真实 Reader、R1 采用或 HAR 学习已经通过。

## 身份与范围

完整阅读以下四源及 DRAFT_MANIFEST_V1.json；没有执行模块、NumPy RNG、人工资格或数据/模型程序。

- exact_metrics.py：8094 B；SHA256 9fc9329c5ea93da762056f4449731c2516bfb1ec041bd40a7715bdc099354441
- exact_learning.py：5915 B；SHA256 f0d43b5f8f5b0da7859a6cfdb1bb1b704f3c549b1661b34e5807f3f5c7376011
- fixed_schedule.py：2386 B；SHA256 077641050f2b1ac69f8d686302b2f62aa2544cbd30445699f8560db77087c2e0
- CORE_CONTRACT_V1_ZH.md：5558 B；SHA256 0854d55bda3ecaf3f3565d4acbc559ee178ec62d6e7ee82a961c522bf7b1f2f8
- DRAFT_MANIFEST_V1.json：895 B；SHA256 d4c05b7a8cd5f3ad11fbf7dbeb45ca48be3057c7d2aef251756aec1b79431816

对照此前已读原 DESIGN_FREEZE_V2（54cfc72d3147ff3532396f8dbdaba47f00dc0e34684e3490c967fcf7032d20bd）、PROTOCOL（8859070a3894b0fd78a80fe44a82280f35550120a46fbc2cad06a2c2eeea868b）及数据层。当前选择在零任务数据、零训练与零任务效用观察时固定，未见下述补充与旧合同的实质冲突。

## 精确指标

measure 的期望集合来自外部冻结列表，实际预测不能缩小分母。ID、独立标签、预测三方完整连接；重复、缺失、额外、奇数原行、错误 split、subject/class 缺失均拒绝。V 固定三名、E 固定九名受试者，并逐组执行 16..32 或 16..64 窗数边界。

每 subject/class 组 Brier 为整数平方和除以 n Q²；分类使用 score≥Q/2，恰好半值判 upstairs。两个指标均以 1/(2S) 加权组均值。BA 是受试者与类别双宏平均，不能另称为先池化所有窗口的类别 recall。代码与补充文字一致。

选择门是 Brier 改善严格 >1/512 且 BA 变化 ≥−1/50，下降边界等号被接纳。E 不能传入选择器。Metric/相同评价集合 digest 提供数值合同，不提供来源认证；调用者仍须验证 R1/CURRENT、实际 Reader/Cell、时钟、成本与 next-use。文档已明确这一边界。

八 seed 必须全部作为 key 出现。任何 seed 的 E 链为 None 时，完整八 seed 的两个均值均为 null，其余逐 seed 原数据仍保留。三个 E slots 的身份以及跨 seed 的 E 集合身份必须一致。该函数不证明三个 slots 分别实际执行；此项仍需新 harness 核原始调用记录，不能靠三个相同 Metric 替代。

## 信用、舍入与投影

exact_phi_from_retained_weights 用固定整数 W 构造连续有理数 μ/Q，再对16个 token 取1/32总和；local 为ΣX/(32Q)，bias 为1。这是固定 Q/K、W 后对25个 plastic 参数的连续仿射特征，不是 phi_hat/Q，也没有计算 query/key 梯度。

last_row 先对ΣWX/ΣW做 nearest-even，得到整数μ，再对μ/2做第二次 nearest-even；local 对 X_last/2 做 nearest-even。不能合并这两个舍入，也不能称它是 Reader mixed 的 toward-zero 算术。每坐标 |X|≤349525、W>0，故 |μ|≤349525；349525/2=174762.5按偶数舍入为174762，因此前24个坐标的±174762界成立。

checked_geometry 只查形状与数值域，不能证明 W 来自该 X/Q/K。完整输入和原生 W 返回的 sidecar 绑定必须在外层落实。last_row 仍是宿主适配，不是原 A1 kernel 已直接返回这种消融信用。

shuffled_credit 保持样本i的score/target，信用取(i+1) mod16，保留两个来源ID；bias固定Q。没有按label选择排列。

half_squared_objective 数据项分母32Q²是batch16半平方均值；正则项分母2048Q²恰为λ/2，λ=1/1024。外层必须传本代固定 adopted parent，不能替换为上一minibatch参数。c=1/128、η=1/8时η/(2c)=8，因此更新theta−8(loss_plus−loss_minus)z正确。两侧分别投影，box边缘不对称，未声称无偏梯度。

project_float64 把实际有限 Python float 的精确二进制值变成Fraction，再RNE到Q24并clip；避免额外浮点乘Q改变tie。负数floor divmod与偶数规则正确；NaN/Inf拒绝，没有替零。

## 随机流

八seed固定20261223101..20261223108。SeedSequence四元组为seed、role、generation、epoch。role0/1固定generation=epoch=0；各一次24个int64 Bernoulli按前后12切分 query/key 或 value/local。初始Q/K=±Q/2，value/local=±Q/64，bias=Q/2，跨两代固定原Q/K。

role2按实际generation1/2、epoch0..3生成permutation(256)。每次建立独立Generator，不受别臂修改全局RNG影响；同seed/代/epoch可共享同排列。role3每代仅epoch0/1，每次16×25个方向，符合两侧法32更新与1024训练Reader forward上限。

NumPy2.3.5版本检查不能替代完整包文件身份锁；外层仍需固定完整依赖。本次没有运行RNG，未验证任何实际随机数组。

## 未由本片完成的条件

box_lsq额外训练Reader=0、三个E槽各自真实消费、双宏平均BA、Bernoulli端点与明确draw顺序均作为执行前补充保留，原件不改。后续仍需实际证明 W/X/Q/K 来源、真实head语义digest、固定parent、8seed/7arm完整成本与失败分母、独立E槽消费、V/E访问规则及运行时currentness。

本次：人工资格0；RNG0；HAR读取0；训练0；Reader0；HIA f0=0；源码修改0。
