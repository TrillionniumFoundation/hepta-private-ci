# PSD像素后继的最小数据与验算接口

## 1. 不新增外围执行框架

本包只给方法及字段合同。后继仍复用已审 word formation、双 bias owner、512行 endpoint、父端独立重折叠与九门；不创建运行器、不执行解析/模型/AD/LP。原 raw 输入、上游来源与失败原件均只读。新的 coefficient 构造、数值提案与真实端点必须分别有实际成本与新结果路径。

## 2. 系数输入

|字段|准确语义|当前是否可由已保存原件提供|
|---|---|---|
|model_identity|原STEP600完整21角色，另19固定；W/V与两个bias的字节身份|已有原owner来源，后继须实际重读核pin|
|parameter_order|输出bias64，然后hidden bias32|原E96/word/owner相同|
|W|parameter::theta.image_refiner__2__weight，shape64×32，原F64精确值|原checkpoint存在；本稿没有新增解码|
|target_x|原f32目标64字精确升值，Ω>0|原数据存在；须同512ID|
|counts_x|p0/actor0/pt/actor1完整节点计数，Q0=2^52；合法零和总质量|原baseline保存；不能仅取已归约mean|
|M_x|Σκ_I+Σκ_TI≤1，依原320完整语义核对|从counts精确算，非拟合参数|
|b_xj|M_x(1+3target_xj)/Ω_x|后继精算，不从DIAGNOSTIC反推|
|a_hat_x|原gradients[x,2,:]96字，原全部2048行仍绑定|已有E96原件|
|g_hat|原uniform-root目标，保持其原尺度|已有原完整来源，不能用mean conditional代换|
|delta_x|理想指定a与a_hat差的已证1范数上界|尚未得到完整认证，null|
|B_x(s)|实际pixel增量减指定连续Φ增量的全段单侧界|尚未得到完整认证，null|
|Jhat/r-bound|可选110图像的Jacobian/全段输出余项证据|当前未闭合，不从10个I hidden填100个TI|

系数包应包含每个字段的来源 pin/epoch、输入顺序、构造与返回工作、失败 primary、全系数网格和 source/input首末身份。T字段不是实际九门结果。

## 3. 无 hidden 的系数构造

逐seed预先计算 S_j=1+Σ|W_jk|、C_jk=|W_jk|((5/8)S_j+1)。逐输入计算 M_x、Ω_x、b_xj，再输出64个 (5/8)b_xjS_j 和32个 Σ_j b_xj C_jk。总每seed 512×96 个非负数；全三seed147456个系数。Σ_j 的64项在同一输入Ω和dyadic W下计算，不能先把512个不同Ω合成一个未界巨大分母。

在单输入完成后，上取整 Tdiag 到2^-160共同网格。每一项增大均保持PSD和上包关系；对任意实际 s，额外宽度最多Σ_j round_up_error_j s_j²。再按 (511/512)mean+row/512 聚合512个顶点，也向上取整。负的输入系数、错误顺序、W不匹配、非完整计数或超过预声明位帽均拒绝，不能截断或改小位数来凑范围。 粗梯度范围与2M全域机器差可零AD构造，但通常太松；若采用它们，须原样写实际数值及拒绝结果，不能在求解时悄悄降成零。

最坏输出是3×512×96个共同网格整数；不需要保存 dense 96×96 矩阵，不做新的AD。后继预算须根据真实F64字/目标范围证明整数位界和全调用计数，并在执行前冻结；本方法文稿没有把未知读/算术预算伪称已批准。禁止无界Fraction跨512不同分母累加。

## 4. Proposal和exact verifier分开

proposal的数学目标为最大化原 g_hat·z，||z||∞≤1，原quality/MAC/root行全部保留，像素使用新的凸主化。若 δ/B 不完整，proposal必须写 nominal，所有certified字段为null。数值容差不准入。

保守模式需 δ/B 的来源、域、单侧性质及上包凸性证明。可以固定一个半径为新proposal构造半径，仍在原r=1/16内；原物理尝试的8个r·2^-k网格不变。没有额外修改eta/epsilon、holdout、目标或费用。若同时要求8个名义槽都满足证书，应明确是8组有限交集，可能更保守；不能静默改成8个独立方向并称原一方向回溯。

exact verifier独立回读proposal原字和source/pin。每个slot必须重新核最终RN/inward后的actual_steps、∞盒、全部2048行、原p/p4、新Tdiag·s²和δ/B。对于160-grid系数和dyadic实际s，点积采用固定共同二进制分母或有证整数位帽，不能再次使用浮点近似接受。证书未决时可以把该点送往事先授权的实测验证，但不得把它标为保守证书已通过。

## 5. 最终实际九门与历史分离

像素证书若有效，只界定对应pixel gate。其余quality、MAC、root moment、保存root增益和p/4仍用原真实计算或各自独立证书。候选一旦物理执行，依旧原先完整cheap→CE流程、fresh pair cache、同512行、完整q+320叶、两bias和21角色、父端独立重算与first-feasible，不把单独PSD程序的状态当端点接受。

历史旧2/3/2分解只证明观测的L/Q/Rscore/X。后续4/6/4属于另一完整实验；本包不冒称独立复核它们，也不据其成功填未知导数界。未来某个系数/图像近似包可重用于多个候选的条件，是相同模型/输入/teacher/观测历史/成本/上游律/执行epoch，以及证书域确实覆盖每个实际字格位移。

## 6. 边界处理

s=0是一个真实no-update选项，actual差为零但没有严格root改善。若B有正的常数底，使保守子问题排除s=0，应记录“当前上界不足或保守子问题不可行”，而不是声称真实基线违反预算。

若某个固定root支持S>0，根抽签(1−α)baseline+αcandidate在同物理信息/完整策略下的hard支持仍为αS，α>0不能修复；本PSD方法不借混合绕过该事实。不同三seed模型/权重也不是同epoch完整策略列。

连续可行点、数值最优、字格可行、实际九门、外层任务完成是不同事实。每层都保存成功、拒绝、unknown或未运行，不把未测常数写零，也不许诺有限八槽一定成功。
