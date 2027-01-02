# 多点上界束：最小接缝与有限费用设计 V1

状态：设计与纸面上界，未实现新函数；没有执行器、资格runner、oracle或实际调用。
本设计只针对原 rectangular_tv_two_pass_v1.Result；不能假称旧M20 PointBound已经有本接口。
当前不存在阻断数学连接的字段缺口，新增工作是一个小的精确多cut消费层和同源点构造薄层。

## 1. 直接使用的真实字段

| 用途 | 现有字段 |
|---|---|
| 完整原输入 | r.original_source（TV104 Problem），r.expected_scope |
| 固定不确定集合 | r.uncertainty_spec；同时保留原source中每个TVChance.law及全部固定Chance |
| 完整当前P_i | r.model、r.row_selections[*].prepared_law、r.point.source is r.model |
| 完整模型当前区间 | r.point.value、r.point.gradient，均原P256类型 |
| 稳健下界 | r.lower_nodes[-1]；r.gap.source.value_lower=Fraction(该整数,2^256) |
| 同模型U_i | r.gap.source.model_value_upper=Fraction(r.point.value.hi,2^256) |
| 真实有号梯度 | r.gap.source.gradient_lower/upper，对应r.point.gradient的paid indices |
| 面和原轴映射 | r.face.full_model_ids/paid_mask/indices/model_ids/full_weights/weights/epsilon |
| 截断单纯形 | r.gap.radius=1-k*epsilon；r.gap.vertices[j].vertex |
| 顶点方向上界 | r.gap.vertices[j].cumulative[-1]；不丢原directions/products |
| 已证单点上界 | r.gap.value_upper；保留inner_error_upper和gap_upper |
| 原成本/局部工作 | r.planned/completed、r.work_before/work_snapshot、r.gap_accounting |
| 晚失败原件 | 原two_pass Progress的point、gap_result、provisional、primary/traceback |

实际contract3d404e31931ebae42b8f0484eb55c2fa4f90cb0c与Gap contract3e6e3618a7cbe0779220357cd5c7ea41aead442c支持这些字段。
原Result/Problem没有统一.record()接口；本设计不发明该方法，也不转换为真假难分的手写“兼容字典”。
Result也没有包generation认证字段：完整源pin须由原封存Runtime/调用方绑定另存，不能把method_version当源hash验真或偷偷新增未计费全源码hash。

## 2. 固定绑定与允许变化

会话只固定一份base Problem、一份expected TV104 Scope、同一epsilon及原caller Work。
DagScope中version/score_version/task/law/objective/fee/report/epoch/model/modality/label axes/coordinates全部固定；只有point_id随点变化。
TV104 Scope的version/joint_model_id/joint_axis_id/全部RowBinding不变。
图节点顺序、全部children（含零质量边）、固定Chance概率、TV counts/N/A/B与原nominal law均固定。
每个ScoreLeaf的scenario/context/outcomes/predictions、gamma/eta、paid mask与每节点fees全部固定；不是只比较几个名字。

在未来薄层内按已冻结base构造新点：仅替换Problem.weights、DagScope.point_id，以及每个ScoreLeaf.source的weights与其Scope.point_id。
原叶predictions/outcomes/axes与行对象按不可变引用复用；不重新复制或哈希整张概率表来假造廉价绑定。
原two_pass.evaluate仍为每点执行完整admission，任何leaf scope漏同步都必须按原COMMON_SCOPE拒绝。
不接受调用方在第2点偷偷传一份重新校准/另有fees或另一个报告表的Problem。
每点P_i的prepared numerators允许变化，因为它们是在同一个固定C内挑的完整模型；完整模型内容必须保留，不能仅靠共同joint_model_id标识它们相同。

paid mask内当前权重为0的模型仍在坐标轴中且费用不减；epsilon>0时该点若含paid zero，原面门仍拒绝。
未付费轴保持0，映回全模型轴必须使用同一indices；不能暗删付费坐标或把另一个面称同一个全局目标。
原模型/law/epoch身份都是声明与执行数据绑定，不是身份认证、全局防回滚或物理校准证明。

## 3. 最小函数边界建议

设计名可用 paid_face_vertex_bundle_v1；原42/75/94/123不改。
第一层 owned point collection：调用者给出最多8个原格式Fraction权重点与printable point_id，薄层以同一base和同一Work调用原two_pass.evaluate。
每次用fresh原Progress，公共attempt在真正调用前记；最多8次公共attempt，包括失败，不自动补点或重试。返回的Result和原Progress先留存，再做外层检查，最后才成为committed point。
第二层 exact envelope：只消费该会话自己的committed points，生成cut表并做有限基枚举；不调用NDU根、原Gap第二次、leaf或模型。
这只是源码函数边界建议，不是新的调度器、执行权限、缓存认证机制或持久化协议。

模块切分建议：scope/point绑定约100–150行；整数cut与基枚举约180–220行；trace/返回约60–100行。
无需通用LP库、float、autograd或新参考运行器。源码编写后须按实际行数及逐调用费用独审，不提前称已实现。

## 4. 输入与整数合同

完整权重仍原严格Fraction、128bit分子分母及共同LCM128bit；不得误写成旧M20的32bit，也不全局放宽旧门。
epsilon沿原bridge _epsilon：规范Fraction、非负、分子分母≤512bit；再核epsilon<=1/k。
P256上下端的真整数/域先检查，U/L为[-9,0]、有号gradient在[-1,1]。
保留所有原Gap vertices/cumulative，将a_ij=U_i+c_ij转到T_i=2^256*D_i*den(epsilon)；须精确整除，不舍入。
系数<900bit、cofactor<3605bit、D<3607bit、最宽比较<7216bit；新算术硬门8192bit。
每次gcd/乘加在输入宽度门之后；这是新消费层范围，原Gap与P256核完全不变。

LP可返回分母很宽的最优w证人，即使精确可行，也未必过原128bit/common128输入门。
本设计不把它自动送回oracle、不引入未经证明的投影或私自增大门。
下一查询点由调用方给出并仍经原完整admission；因此LP解只用于上界证明，不等于已实际采用的权重。
所选实际点由最大L_i给出；bundle的H不能冒充该点完整P_i的U0再与其梯度拼装GapInput。

## 5. 纸面工作计划

同一个caller Work承担原点oracle和新合并层；严禁调用旧optimize/evaluate_at从内部新建主Work。
两遍原调用仍各自保留完整计划/实际计数、100000 point inverse、200000 full inverse与原Gap局部128 reservation及5秒上限。
总100M和原绝对deadline不变；多点不获得额外预算或clock重置。最大图单点上界78814264，不能保证8个最大图在一个Work内成功。

以下为待实现新namespace的固定逻辑reserve承诺，不是不存在的代码的实测或已接受实际计量：
- 会话冻结/有界头检查一次：65536。只做对象/字段绑定，不做原概率表全量再求值。
- 每个点的原输入派生、返回关系/完整evidence引用绑定：65536，最多8次；原oracle费用另外完整收费。
- LP准备：16384；包括≤8行、≤32系数、共同分母/原字段检查及固定s<=4排列符号表。
- 每个候选基：1024，最多494次。
- 最终选择、反序检查、exact Fraction与可选P256 ceil：2048。
所以LP部分<=16384+494*1024+2048=524288；全部新薄层<=65536*(1+m)+524288<=1114112。

一个基的纸面预算可逐项兑现：活动矩阵20项、minors引用80项、5*24*(4乘+1加)=600个带宽度门的整数算术；
cofactor符号≤5、D求和4、统一符号≤6、零/可行/归一门≤16、8行完整代入≤88、最优比较≤3、证据字段≤32，总954<1024。
排列parity一次预备，不能在每个minor内又做未计费的大循环；基中每个minor/末检查沿原Work.check。
每点绑定的设计上界为128+128N+64(K_full+modalities)+8E<=37632<65536，N<=257/E<=512。
这一界依赖按构造共享原不可变表/行，不覆盖深拷贝、全源码重新hash、JSON序列化或物理CPU；若实现选择这些动作必须单列收费。
实施时必须将这些stage逐一落实并保留实际计数；不能仅用本设计数值宣称未写代码已满足上界。

## 6. 部分结果与采用规则

保留每次point原Progress/Result、source/model/face、cut系数和其来源，不拼不同模型的U/gradient。
基记录保留S/I、完整cofactors/D、可行性状态或首个违反约束；正在计算的minor和累积计数保留到caller progress。
失效的基是已检查的数学候选，不等同失败的完整原模型；奇异基只作singular记录，不能除以0或靠容差判定。
所有494或对应较小总数完成后，才把max feasible t当LP最优；否则completed_lp_upper=None。
未完成LP的fallback为已完成点的min scalar upper与max lower，它已是旧算法有的安全界，不假称新LP改善。

原始异常对象/traceback为primary，后检查/保留错误另列secondary；不要因清理或记录覆盖首错。
局部LP最终结果先留provisional，再做同一Work最后checkpoint；失败仍不标returned成功。
没有完成点时lower/gap为None；共同闭盒可给upper=0，但不能伪造已完成点。
新输出继续保留global_policy_gap/cross_paid_set_gap/coupled_target_gap/physical_cost/calibration/representation_error未知。
本设计不含writer、artifact名单、provider、RUN、ordinary新增或实际采用动作。

## 7. ROOT可独审的决定点

数学增量是顶点插值cut的共同LP，而非重复原FW或epsilon-supergradient收敛稿。
实现前还需ROOT接受：以上新小LP范围、只按构造收集原成功点、P256/epsilon真实宽度、预算截断不冒称上界，以及新源码逐调用兑现的费用。
若开始实现，已有真实接口足够；无需改原求根、放宽输入、重训或重跑任何旧实验。
