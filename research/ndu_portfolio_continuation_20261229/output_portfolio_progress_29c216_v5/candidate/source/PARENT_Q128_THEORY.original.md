# Q4 独立 Q128 区间 oracle 与三阶 jet 误差界

状态：SOURCE_ONLY_AWAITING_INDEPENDENT_CODE_REVIEW。没有导入或执行任何候选/数学函数，没有生成区间结果。本文给新源码的数学含义和有限合同，不把作者静审当第三方准入。

## 1. 绑定目标与独立性

唯一目标是 d09c90fadf878ebe46fe1bc393bd2fce89837bb1 的固定Q4 own值，直接父契约 c76f2cf94c78097c98bd444b81e77aac9eee6761 与全盒正支持115b006ff244a1fc960443049a5fc3444a7d87e8完整原字保留。输入原件与先前physical包完全相同：14,846 B、SHA256 5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901。

源不导入 physical_model、q4_control、q4_directions，也不调用图反向、模型或primitive生成器。它直接使用两坐标闭式状态、两个B及一个根A/请求。每请求三行，共六行；固定mu=(1/2,1/2)取外部期望，Flow前置P在gamma外、随机post fee在risk内、Reset即时费用不另折扣。没有替换为初始G+。

它与完整图实现共享数学定义和输入，并非独立数据源。另写的saved verifier不导入oracle或interval_core，使用Fraction重核每个保存区间操作、整数平方与所需完整公式图；没有isqrt和新的根求解。它是不同算术验证方法，不是第二次运行producer。

## 2. 每个基础操作都是明确的外向包围

令S=2^128，区间记录为两个有符号整数L,U，表示[L/S,U/S]。所有大整数均用规范十进制字符串，JSON整数只用于有限序号/计数。

加减对dyadic端点精确；乘、除、square先用整数或Fraction得到原精确有理端点，再floor下端/ceil上端到Q128格。每个下端向下误差、上端向上误差都严格小于1/S（恰在格上时为0）。square用原区间的真正平方范围；若区间跨0，平方下界为0是正确区间像，而不是对负方差做裁剪。

每个操作保存序号、类型、全部前驱身份、完整输出端点；原操作数可由前驱完整记录唯一恢复。独立checker先核每个operand是已有序号、严格类型、字段集、位长与运算，再核完整d09符号操作图，拒绝增加、删掉或接错任何操作。

对于sqrt的输入[L/S,U/S]，先要求L>=S。producer分别计算
a=isqrt(L*S)，b=isqrt(U*S)。
输出下端a/S；上端为b/S（若b²=U*S），否则(b+1)/S。每个端点保存原scaled operand、scaled radicand、floor、floor²、(floor+1)²和严格bool exact。saved verifier仅核
a²<=L*S<(a+1)²、
b²<=U*S<(b+1)²，
以及是否精确平方，不调用isqrt。这给唯一规范Q128外包，包含真实正根。

## 3. Taylor jet 的含义与递推

每个jet为4个系数(a0,a1,a2,a3)，含义是f(t+zeta)的三阶Taylor系数，即a_j=f^(j)(t)/j!。不是把高阶导数直接存在a2/a3。

乘法使用截断卷积c_k=sum_{i=0}^k a_i b_(k-i)。平方使用同一恒等式的对称展开；每项都采用上节向外区间运算。

正平方根的jet由b*b=a得到：
b0=sqrt(a0)；
b1=a1/(2b0)；
b2=(a2-b1²)/(2b0)；
b3=(a3-2b1*b2)/(2b0)。
这里a0的整个区间下端>=1，所以b0下端>=1，所有分母2b0严格>=2，不添加epsilon，不截掉不利分支。

在点输入处，theta的零阶系数是固定Fraction，选中方向一阶系数为1，其余方向/高阶系数为0。得到该点真实J及三个一阶导数的外包，同时保留二三阶系数。

在segment输入处，仅选中theta_j的零阶系数为[-epsilon,epsilon]，一阶系数为1，其余theta为0。区间递推对每个可能中心t同时包含相应Taylor系数。因此最后第三系数区间包住整段上J'''_j(t)/6，而非只包住端点或某一采样值。自然区间的依赖放大只使界宽，不损坏包含性。

## 4. Moment、闭式与pairwise三条关系

每行保存四个名义p和四个净continuation、完整mean/second moment、moment variance。又独立构造
Var_p(w)=sum_{i<j} p_i*p_j*(w_i-w_j)^2。
p=(r,1/2-r,1/2-r,r)在每个真实参数点严格归一；saved符号图核这个构造，不仅检查区间和包含1。

B行另外保存d09式(1)的化简mean和variance。三种表达式对同一真实函数逐点相等，故其各阶jet系数区间可逐项取交；空交即失败。root A使用moment与pairwise两种表达式的交。

pairwise零阶variance由非负p与真正平方区间构成，给非负下端；交集下端因此非负，radicand=1+4Var的下端>=1。此处没有将负的数值variance改成0：非负性来自另一个完整、保存且独立核验的等价公式。高阶variance系数不要求非负。

p/净continuation之间的相关依赖没有被假设独立。所有运算区间允许依赖放大，始终含真实共同参数取值；两个合法包围相交仍含全部真实系数。

## 5. 中心差分的严格截断界

令f(t)=J_Q4(t e_j)，固定其余theta=0。全盒正支持与固定历史策略保证本段上f为C^3，且本源所有根实参>=1。

若segment第三系数区间给M3>=sup_{|t|<=epsilon}|f'''(t)|/6，Taylor积分余项或对f'的对称积分给
|[f(epsilon)-f(-epsilon)]/(2epsilon)-f'(0)| <= epsilon²*M3。

因此父建议的系数epsilon²成立，没有再乘6，也不能把jet3误当f'''后照用该因子。两侧值自身也有Q128外包：先用这两个完整值区间作有理中心商，再左右扩epsilon²*M3，即得到f'(0)的严格外包。它与基点一阶jet的独立直接外包相交，非空交仍是有效导数包围；仅“区间相交”本身不是证明，证明依赖完整外向操作链与上述C^3余项。

源只使用原epsilon=1/64、1/128；没有新增θ采样或自动减小步长。truncation_bound采用精确Fraction，不将其悄悄向下舍入。

## 6. 有限评估、根与操作数

13个原登记theta各做三个基方向jet：39次。再做3方向×2epsilon的整段jet：6次。合45次完整闭式评估；每次4个B行+2个根A行=6行，合270个risk平方根、540个端点isqrt。该计数指源码登记的成功路径，不是本次已观察的实际调用。

Jet基础操作成本的纸面上界：
add/sub/meet各4个ledger操作；scale最多5（含首次literal）；乘法16；square11；sqrt10；常数最多1、参数1。按源码逐构造计：
每个B<=882，4个B<=3528；
每请求其余root/初态部分<=886，合1772；
共同初始化<=29，最终mu平均<=9；
每次<=5338个ledger记录，小于硬帽8192。该界不以执行计数作依据。45次上界240210记录，注册硬帽368640。Fraction内部gcd/比较和Python函数调用不是这些“ledger操作”的同义词，没有藏成零成本。

## 7. 位长、幅度与JSON帽

每个已提交区间端点强制绝对值<=2^128，因此scaled numerator<=2^256。输入literal/参数的有理分子分母各<=32bits；输入文件本身固定全SHA。

在这个固定Q4与13点/6segment上可用宽松的逐系数包络审查该幅度门：primitive状态及一阶种子有明确1/32因子，B net jet可包在(4,1/4,1/128,1/16384)，B law jet可包在(1,1/32,1/4096,0)。Moment卷积和sqrt递推给B value的保守上界(2^7,2^8,2^18,2^29)；根net可包在(2^8,2^9,2^19,2^30)，根law高于一阶系数为0。一轮moment和根递推随后给所有系数及中间量绝对值<2^96，远低于2^128门。所有边界留有严格余量，以容纳每个基础操作<2^-128的外向舍入；若未来源码改式/新增输入，不能沿用该包络。

不依赖这个充分性说明，硬门仍逐操作生效：超幅度、超记录、空交、分母含0或radicand下端<1均失败，保留已构成的算术prefix，不裁值。producer两段相乘原整数<=513bits；其除法原分子与端点比较交叉积<=约642bits；平方根scaled整数及下一平方<=385bits。1024bits是本固定producer公式的保守中间整数上界，不是Python全局大整数配置。独立checker仅解析<=512bits的保存整数，并先核端点幅度与操作arity；合法注册运算的Fraction比较也仍有限。对畸形root见证，floor最多512bits，(floor+1)^2可能达到1025bits，故reader另用2048bits作为所有已过结构门输入的保守中间整数包络，而不错误沿用producer的1024。更宽的临时交叉积不序列化。

普通ledger记录按完整canonical字节强制<=320B，sqrt记录<=2048B；最多8192记录、其中6根，故ledger块<2,631,808B。完整spec/六行引用/jet/源身份等再预留64KiB，仍<3MiB单case帽。大整数均为字符串，不让JS重序列化损坏高位。

成功数学输出固定47件：完整原INPUT、45case、RESULT。每case3MiB帽，RESULT3MiB帽，原INPUT14,846B。数学回调的非退款总帽为144MiB。

失败保全另按互斥阶段给出同一144MiB内的原始字节包络：算术中断时最多已有44个case，当前算术prefix预留3MiB；单case写失败时最多44个完整case、当前partial最多3MiB、pending完整原件最多3MiB、完成摘要prefix预留256KiB；RESULT写失败时45个case、partial RESULT最多3MiB、pending完整RESULT最多3MiB、摘要prefix预留256KiB。最坏一项为141MiB+256KiB+14,846B，仍小于144MiB。这里pending副本必须单独登记，不能冒称partial就是完整文件。每个完成摘要仅包含固定spec、pin、4个区间与有限计数，45份在256KiB内；包含算术ledger的3MiB prefix不与45case/RESULT失败同时出现。若外层另写更多诊断或重复副本，须另行加帽，不能挤进这个推导。

结果与H/source/archive完整载体仍须另预算，若同时保存同体量ZIP必须至少再计144MiB，不能把本raw帽称为全流程峰值。

## 8. 来源、失败和执行限制

producer用put(name,complete_bytes)回调交接原件；总字节在调用put前非退款记账，put失败不退预算。OracleEvaluationError暴露已提交算术ledger、完成case摘要及pending完整字节供外层保全。该prefix不声称记录不可捕获中断前的最后一条CPU指令；也不提供任何自动重放。

本数学包没有H入口、owner、硬wall关闭或durable文件写入器。回调是否O_EXCL、fsync、原字读回、完整失败归档，以及source/input/H normal-start-status-logs的资格由后续受审载体承担。所有future runtime字段保持null；source/MF冻结不等于actual批准。

saved verifier要求完整47文件名集合，逐原件全字节pin、全部操作、完整公式图和六组FD误差关系；它不证明外层H生命周期、已归档durability或真实物理图actual。原d09明确的Reset raw覆盖、退款/n变化不影响固定policy时的盲区继续保留，须由完整physical图核验。

