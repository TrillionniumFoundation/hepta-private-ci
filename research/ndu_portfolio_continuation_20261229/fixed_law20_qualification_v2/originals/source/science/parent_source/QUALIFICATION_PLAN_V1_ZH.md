# 固定资格方案：20 个候选调用、完成点参考与 5 个解析锚（V1）

状态：SOURCE_ONLY；未调用 fixture、候选、参考、AST 或模型。方案须 ROOT 审查后，由 Runtime 复用已有不可变捕获/封存框架绑定一次具体 RUN。本包提供实际 solver、固定 fixtures 和独立参考函数，不新建通用运输层。

## 1. 固定程序和计数

候选入口共 20 次：17 次 optimize、3 次 evaluate_at（P10/R08/R09）。10 正常案例含 2 个有意预算停止；10 个拒绝按预声明首路径记录。没有训练、媒体、NN、native 或外部数据调用。tolerance 固定 1/2^40，除 P08 外每调用 reservation_limit=80000000；P08 为4096。全任务最大300秒deadline接口不变。

| ID | 固定区别 | 必须核查 |
|---|---|---|
| P01_interior | 两相反报告，真实law均匀，face3，最多1点 | uniform为严格内部最优；值/梯度同点；GAP_REACHED |
| P02_boundary | 同报告，law=(1,0)，最多8点 | 零质量叶保留；最优w=(1,0)，当前完整界包含解析最优 |
| P03_degenerate_tie | 两报告都均匀，最多1点 | 所有权重等价；稳定选择；GAP_REACHED |
| P04_paid_support | 同均匀报告，S=1/2/3，费1/128、1/64、1/32，最多3点 | 选已收费最便宜face1，全部face上界；GAP_REACHED |
| P05_unvisited_upper | S=1/2/3、费0，最多1点 | 仅face1已访问；face2/3的0上界不得消失；EVALUATION_LIMIT |
| P06_no_evaluation | 同P05，最多0点 | selected/lower/gap均null，三个上界仍0；EVALUATION_LIMIT |
| P07_shared_zero_history | 共享子DAG，内部law=(1/3,2/3)，根有零质量边，最多2点 | 完整节点、两个收费backup、共享w、风险梯度 |
| P08_reservation_stop | 普通base，reservation4096 | 首个inverse预留被拒；0旧inverse/0完成点，RESERVATION_LIMIT |
| P09_context_and_risk | 3模型/2历史/3结果叶的既定DAG，最多3点 | 同模型/标签轴、非零风险、完整三维梯度 |
| P10_boundary_point | face3的w=(1,0)，费1/32，evaluate_at | 零权重模型仍属于已付费face，不按非零权重退款 |

P09 的标签轴仍为二分类，DAG 有三个结果叶情景（两个来自context0，一个来自context1）；不能把三个叶误报成三个标签或独立样本。

| 拒绝 ID | 首路径 | 类型 |
|---|---|---|
| R01_unnormalized_prediction | 已合法范围概率行和不为1 | ValueError |
| R02_below_floor | 预测概率0低于1/16 | ValueError |
| R03_unnormalized_law | 条件law行和为2 | ValueError |
| R04_unknown_fee | fees=None，缺完整元组 | TypeError |
| R05_self_child | 子节点等于父索引 | ValueError |
| R06_float_prediction | 严格Fraction门拒绝float | TypeError |
| R07_unobserved_online | information_scope不是固定离线矩阵 | ValueError |
| R08_bad_weight_sum | evaluate_at权重和为3/4 | ValueError |
| R09_absent_support | mask1不在face3目录 | ValueError |
| R10_preexpired | deadline_ns=0，准入前检查 | OptimizationDeadline |

R10只覆盖预先过期，不声称覆盖helper中途、late partial、信号递送或flush失败。所有拒绝都应无log/旧inverse调用；R08允许已进入evaluation_attempt但不能开始叶求值。按真实首拒命名，不把早门拒绝计作后续数学路径覆盖。

## 2. 先封存再参考

每次候选前写入 entered、完整typed输入、实际deadline/预算及输入身份；无论返回或异常，原返回/异常/工作/已完成历史增量保留。坏输入使用外层通用typed捕获，不能调用Problem.record假装所有无效结构可序列化。R06的float原字另保存。预期拒绝只匹配固定真实异常类型，不把全任务TimeoutError当预期R10。

20次候选与其结果全部持久封存、逐件SHA/目录索引一致后，才导入 reference/independent_decimal.py。任何意外失败保留当时原件并终止，没有重试或更换case。reference不被候选import；reference不调用P256、候选inverse、优化器或梯度公式。

最多20个完成点，候选完成点中最多22个内部backup：P07最多4个，其他完成点各1个。P08尚未获得inverse预留，所以不算调用。完成点数可能因提前闭合减少，必须记录observed而不把上界写成实际次数。

每个真实完成点恰做一次独立参考，共最多20次evaluate。另做固定5次analytic_optimum（P01/P02/P03/P04/P05），总参考调用最多25。参考280步二分，全部最多27个root、7560次h。无有限差分、无新增候选点、无重新优化或调参。

## 3. 独立参考和关系核对

Decimal精度110，FloatOperation trap打开；rho/lambda/beta从独立硬编码原字转成精确Fraction。叶ln、exp和280步二分与候选的atanh/isqrt/区间Newton路线不同。参考梯度从dmu、dm2、dVar=dm2-2mu*dmu独立展开，再除同一参考根的h'，不用候选alpha表达式。

逐点核：输入/face/weights完整联结、所有节点值包含关系、全部根梯度坐标包含关系、值盒/梯度盒、规范Fraction和同point记录。用1e-65诊断容差比较Decimal值与P256外包端点；该容差及Decimal精度不构成向外证明。

从原返回数据独立重算每个顶点signed线性上界、每face max lower/min upper、未访问0上界、全局max和所选点，验证与返回记录一致。不能把参考点最优值替代实际候选值，也不把reference计数写成candidate计数。

解析锚：P01 uniform使两叶同为log(1/2)，期望log-score严格凹且风险非负，故J*=h^-1(log(1/2))；P02只有结果0有质量，J*=h^-1(log(3/4))；P03报告恒定，任意w同值；P04最小费用1/128给J*=h^-1(log(1/2)-1/128)；P05完整目录的最优仍为P01。五锚各用独立二分，不求额外模型或参考最优化。

P02当前下界应小于解析最优，所有已证上界仍覆盖它；P05必须诚实保留未闭合gap。P10单点上界只覆盖它的声明face，不得升格成整个未声明目录。P07/P09只用同点参考和已证明的凹上界，不伪称另算过精确全局最优。

## 4. 资源、容量与停止

拟定独立资格资源为1个CPU亲和核、AS512MiB；科学阶段240秒、监督270秒、树外300秒。所有候选和参考共享阶段deadline；候选可用其剩余时间，不把20次各300秒串起来。具体解释器、环境原件、外层资源与唯一请求由Runtime另绑定；当前没有RUN或启动授权。

每点compact JSON纸面上界24KiB，完整solver返回<2MiB。本20案总完成点<=20，因此所有候选原件与参考/输入/异常及索引按8MiB总帽、4MiB单件帽预留足够；外层仍须实际逐件计容和拒超帽，不能用上界替代实际读回。完整目录与所有失败/partial输出由既有捕获框架列入明确白名单。

跨候选共享库计数不清零，只取各次真实差量；Work计数是每public调用内部跨face累计。类型拒绝不运行数值；P08仍真实计入已做的log/直接sqrt，不能因为完成点为0就声称总算术为0。无法确定的外部host费、模型调用收费真实性和自然校准为null。

最终passing须20候选结果符合预声明、参考关联完整、五锚/关系核正确、所有原件来源前后一致、deadline和实际容量通过，以及外层exit0。任何未满足保持失败或未闭合事实；不自动扩大case、精度、预算、源版本或科学次数。
