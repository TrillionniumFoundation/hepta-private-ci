# joint_bounded_score_v1：精确联合二次叶层

状态：SOURCE_ONLY_REVIEW_REQUIRED。新增代码、普通测试、fixture均未导入或执行；没有新runner、NDU求根、优化或模型调用。
依据为ROOT数学稿7cb2a800de3b789402b1c5af3ba2337e834d7c61及独审7fc803b97530ab0e7f3bfc600146db502043102b；本稿是实现说明，不是作者自称独立通过。
原M20、log概率下限、32位公开准入、旧费用和历史结果逐字不改。本层只计算一个已声明配对观测上的新目标。

## 1. 有限API与数据合同

evaluate(value: Input, *, expected_scope: Scope, work, progress: Progress) -> Result。
K为1..4，模态d为1..4，每模态完整标签轴L_m为1..256；模型轴是每个模态都共有的完整bundle轴。
Scope完整保存固定score版本、task/law/objective/fee_catalog/point/scenario/report版本声明、u64 epoch、模型/模态/上下文/标签轴。
version必须精确为JOINT_BOUNDED_SCORE_V1；所有标识为1..64可打印ASCII字符，模型、模态、各标签轴内名字互异。上下文可以在不同模态使用同一名字。
Input.predictions为d×K×L_m嵌套tuple，outcomes为同一scenario的d个严格整数索引。缺一个模态、少一个标签、bool索引或旧版本都拒绝。
每一概率行完整非负且原本归一，不删零项、不补模态、不做uniform混合、clip或重新归一。gamma=0/eta=0或权重0也不跳过完整准入。
weights是完整非负归一的K维tuple。paid_mask为严格整数非空支持面，面外权重必须为0；已经付费的面内模型可有0权重，不能据此免除调用费用。
gamma、eta_m非负，总t=gamma+sum eta<=1。参数与预测矩阵在本次计算固定，未把它们作为可优化免损失开关。
所有标识仅是调用方声明。expected_scope与输入scope逐字段/轴次序比较，不认证真实paired数据、checkpoint来源、epoch新鲜性或实际已收费。
跨点使用时，调用方还必须逐值绑定固定预测矩阵、gamma/eta、完整模型/费用/条件律和目标。标签相同本身不能证明这些数值未变。
成功Result.source保留整个输入，包括本次weights和观测tuple。冻结dataclass、tuple、规范Fraction构成可读不可变数学数据；这不是对任意恶意Python内存修改的认证。

## 2. 明确较窄的Fraction准入

不宣称接纳任意512bit输入。全部概率、权重、gamma和eta须为exact Fraction（拒绝int/bool/float/子类），分子分母各最多128bit。
先核内部n/d为严格整数和位宽，再核0<=n<=d、d>0和gcd(n,d)=1。非规范手造Fraction也拒绝。
逐项把分母纳入共同D=lcm(所有已准入分母)，并要求D.bit_length()<=128；否则COMMON_DENOMINATOR_BITS拒绝。
这个门只限制本API可精确处理的输入点，不声称连续单纯形上的每个点都可被本版本求值。
这个门明确限制了同时使用的分母族：每个分母各自合格并不保证整张表合格。不允许通过近似、自动量化或忽略零权重行绕过它。
LCM候选在检查前最多是两个128bit正整数之积，故最多256bit；失败候选保存在Progress.denominator_candidate，旧已准入D不回写。
任意1/2^127概率可进入此域，不需要正概率floor。1/2^128因分母129bit而拒绝。
既有统一dyadic概率表在共同分母符合此门时可用；未经证明的自然F64报告、理想概率误差和跨行校准仍未接通。

## 3. 精确分解和P256外包围

对每模态m，保存a^m_j=q_jm(y_m)，G^m_ij=sum_l q_im(l)q_jm(l)。
构造a^cross_j=product_m a^m_j、G^cross_ij=product_m G^m_ij；这是显式乘积报告族R_j(y)=product_m q_jm(y_m)的精确联合Gram。
真实情景律P不被改为乘积；本层没有接收或计算P。固定完整配对outcomes是叶上的观察，不是对随机模态分别抽签。
a=gamma a^cross+sum_m eta_m a^m，G=gamma G^cross+sum_m eta_m G^m。
按完整同一点w计算gw=G w、score=a·w-(w·gw)/2-t/2、gradient=a-gw。
每个中间Fraction精确保留；返回joint/marginal分解及combined a/G、score和signed gradient。没有浮点、log、sqrt或NDU逆。
数学稿给出G半正定、-t<=score<=0、gradient坐标在[-t,t]；源码在转换前显式核score/gradient的范围。
combined a/G、score和gradient各调用原interval_fixed.rational：总K²+2K+1次，最大25次。
返回真正旧库Interval；每项另核向外包含与宽度<=1个2^-256单位，负score/gradient同样采用向下/向上除法，不截成非负。
Result同时保存精确Fraction和对应区间，不能把两者混为同一精度。原库的M9常量仅因原模块初始化而存在，本层不调用M9备份。
原库导入的固定常量初始化成本不包含在公开叶的上述转换次数；未来执行者需单独计入启动与保存成本。

## 4. 未约分整数的完整界

设最终共同D<2^128；全准入之后，每个原数分母整除D。以下degree只记录分母整除D的幂，不把指数当实际CPU计数。
模态a为degree1；模态Gram为degree2；最多4模态的joint a为degree4、joint Gram为degree8。
combined a分母整除D^5，combined G整除D^9；G w和gradient整除D^10；a·w整除D^6，w^T G w整除D^11。
因乘HALF以及t/2，最终score分母整除2D^11。其规范分母小于2^1409，因此最多1409bit。
Gram阶段所有非负点积及其前缀<=1；joint乘积<=1；combined前缀受t<=1控制；G w、线性和二次项<=1；gradient与score绝对值<=1。
在输入准入的归一检查中，尚未拒绝的概率前缀和可能到256、weights到4、utility到5；这些阶段分母仍整除当时<=128bit的D。
统一保守取全部计算量绝对值<=256，则所有规范分子最多1417bit；这故意比成功输出的实际<=1409bit更宽。
对x=n1/d1和y=n2/d2：
- 乘法未约分分子n1*n2最多2834bit，分母d1*d2最多2818bit。
- 加/减法未约分分子n1*d2 ± n2*d1最多2827bit，分母最多2818bit。
- Fraction的gcd消约分只缩小这些正分母及整数；本界没有仅用最终约分后的位宽替代中间乘法界。
源码每个add/sub/mul在运算前用实际操作数位长计算上述最坏上界，超过4096即拒绝；返回后再次核4096。正常完整输入不需要放宽门。
合法最终a/G、score/gradient绝对值<=1、分母<=1409bit，所以原P256的numerator*2^256最多1665bit。
转换后的端点绝对值<=2^256（257bit）；额外包含检查的endpoint*denominator最多1666bit。原固定库4096bit输入/Interval门不变。
这个证明是上述有限有理算法的整数界；不声称所有输入必在某墙钟时间内完成，也不把Python大整数/gcd的内部CPU成本等同于一个reservation单位。
运行时stdlib及冻结依赖身份仍须由实际执行包绑定。本源没有运行任何Fraction候选或位宽参考来替代证明。

## 5. 共享Work、首错和部分结果

叶函数不创建、清零或替换work；它接受调用方持有的take/check协议，可直接使用原consumer control.Work。
为使这个小包自包含，inherited_work.py是原control.py的逐字副本，仅文件路径放入新namespace。不是冒称原模块路径或新做了一套计费器；实际旧Work对象仍可直接传入。
四件runtime依赖（P256 init/fixed/elementary和Work）均保留原字节。elementary只因原Work导入闭包存在，本层不调用其超越函数或根。
每一准入、Fraction运算、结构步骤及P256转换均先检查、向同一Work预扣，再执行，完成结果先留在Progress后检查。
Progress同时保存当前attempt位置与last_completed_location，原输入、共同分母/失败LCM候选、最后操作数和值、完整已完成分解及所有已返回区间。
尚未计算的矩阵/gradient单元用None；joint产品和gw明确是从1/0开始的运行中累积量，只有成功返回才代表完整结果。
如果一个运算完成后post-check失败，最新精确值仍在last_value/last_completed_location，即使调用点的目标数组赋值尚未发生。
原始异常对象与traceback保存在Progress.primary/primary_traceback并bare raise；本层无文件清理，因此不制造覆盖首错的cleanup异常。
最终Result先置于provisional，再执行末checkpoint；末检查失败returned=False，没有成功返回。新Progress必须全字段处于默认状态。
这些对象不是执行许可；Result.execution_permission始终DENY_ALL，physical_cost和calibration_coverage始终None。
普通测试使用原Work和声明的60秒合作期限；这不是实际执行的资源授权或硬进程超时。真实外层监督由Runtime另行绑定。

## 6. 有限工作公式

令S=sum_m L_m，K<=4、d<=4、S<=1024。两个scope完整准入每个分别有15+K+4d+S步。
成功公开叶的总step数：
T=45+13K+12d+2S+5dK+2KS+3dK²+4K²+2K²S。
最大K4/d4/S1024给43489步；每步两次本模块check，最大86978次。work.take内部check另算，不混入此观察计数。
其中输入Fraction准入为K+1+d+KS，最大4105；add/sub/mul为7K+d+KS+2K²S+3dK+3dK²+3K²+4，最大37188。
每个普通step预留1单位，每次P256转换预留10单位；转换R=K²+2K+1，故总units=T+9R，最大43714。
这些是有界逻辑reservation，不是机器指令数或已实测物理费用。每一步都交同一调用方Work，跨叶调用不会自动得到新预算。
输入失败保留真实已尝试/已完成前缀；预算拒绝可使attempted_units超过已支付units，不能补成完整成功账。
本实现保留至多4个marginal Gram以及joint/combined等固定小矩阵；d固定<=4，无联合标签乘积表。普通测试中的4格手算不改变生产算法。
新生产341行、普通tests150行，共491行；原316行runtime依赖单独列为未改继承源，未伪装成新代码或零行。

## 7. 尚未完成的NDU和Gap22接线

Result.source明确带同一w、gamma/eta、预测表、配对观测和完整scope；同一点的value_interval/gradient_intervals是新signed叶入口所需数据。
未来NDU消费者要新增具名leaf分支、把各层gradient域改为已证明的signed范围、逐节点保持同一条件律/费用/时钟、继续用共同闭盒和共享Work。
旧M20的非负GRADIENT_BOX、JointLogLeaf及32bit准入没有改；不把本Result塞进旧类型或绕过旧公开admit。
叶值界不是完整NDU根值界，叶gradient界也不是根gradient界；完整同点区间伴随尚需新消费者实现。
Gap22需要真正的根L/U0和同点完整P0 gradient盒。本叶的精确Fraction可超过其512bit入口；P256端点转Fraction(endpoint,2^256)则至多257bit，但这只解决表示宽度。
调用方仍必须提供稳健L、完整可行P0、共同校准事件和真实费用；本层不能据score_id或paid_mask推断这些前提。
新目标不自动改善NLL或自然decoder质量，不是全网络参数全局优化，也没有增加训练/数据评估候选。
