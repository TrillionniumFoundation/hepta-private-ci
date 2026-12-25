# 固定外部三对：保存 moment 的对称 reward/law 分解核

状态：SOURCE ONLY；本核没有运行。实际调用端仍须绑定完整闭合的外部物理原件和后验 CE 原件。
固定 (seed,k)=(7103,4),(8207,6),(9301,4)，各512个原ID；eta=5，epsilon=1/512。
原物理CE空值、原八门失败及新域Armijo未评估均保留。本次不改变参数、数据、候选或选择。

## 1. 精确对象与恒等式

D=2^208。对同一输入、同一320叶位置，n0,n1是已保存且重绑定的整数概率分子；
r0,r1是保存binary64 reward的精确有理数，E(r)=exp(-5r)。
对每个精确reward key r先在整数中累计
cR(r)=sum[(n0+n1)(1[r1=r]-1[r0=r])]，
cL(r)=sum[(n1-n0)(1[r0=r]+1[r1=r])]，
cDelta(r)=2sum[n1 1[r1=r]-n0 1[r0=r]]。
逐key严格检查 cR+cL=cDelta。
R=sum cR E/(2D)，L=sum cL E/(2D)，DeltaM=sum cDelta E/(2D)，因此 DeltaM=R+L。
这里不是要求三个独立外包区间端点相加相等。恒等式的证据是逐key整数系数。
R、L均可有正负；它们是对称代数归因，不识别唯一参数、AD、曲率或因果机制。

原 from_saved_tables 的位置确为：
STOP 0..9，T 10..109，TI 110..209，I 210..219，IT 220..319。
复用原四组相同上游count门，并额外逐行检查前210个n完全相同；
对每i检查 n[210+i]+sum_j n[220+10i+j] 两端相同。
因此law项只可能在110个I/IT叶子出现，各11叶组的变化质量严格和为0。
不以路径标签断言不同reward、I与IT reward或不同输入reward同值。

## 2. 原exp顺序和依赖消去

每pair新建空cache；先baseline320个精确reward，再candidate320个。
恰在首次遇到key时调用原 im.exp(im.Interval.fraction(key).times(-5))；
原 interval_math.py 全字节不改。原log/CE函数不调用，_LOG2始终None。
新计费43008 exp，每key恰217个原im tick，共9332736 tick。
这是新工作；旧6150 log/CE不重复计为新调用，也不重算其数值。

同pair的key数、每端新增key数、原payload SHA和两端160格moment必须与闭合CE_ROWS/NEW_MOMENTS完全相等。
根moment还按原先逐行160格后求均值的顺序复核 NEW_CE_SUMMARY。
另用未先逐行投影的原整数系数生成更紧分解；不把更紧外包冒充原moment区间逐字相等。

根累计全部512行的同reward系数，再做一次signed interval contraction。
不同pair仍实际重算exp；若同key重现，其认证区间必须逐字相同，才可共用根表达式。
顶点i系数为 511*全行系数和+512*第i行系数，分母再乘2^18。
实现从511倍根贡献中精确移除该key旧贡献，再加入新系数贡献；仅遍历该行key。
这种整数替换不会把一个区间相减时的两端当成独立随机量。
逐行、均值、每顶点都输出R/L/DeltaM三项同权重外包；各分量极值只作描述，禁止分别取最坏再相加。
最大DeltaM不等于最大moment ratio；不把它改名为worst CE。

## 3. 输出和位界

每个key证据行是
[index,ordinal,reward_numerator_hex,reward_denominator_power,Elo_hex,Ehi_hex,n0sum_hex,n1sum_hex,cR_hex,cL_hex]。
reward分子最多53位、分母幂至1074；E端点正且小于2^170。
单行cR/cL绝对值最多2D，n端总和最多D。key行可在384字节内完整表示。
每行原始R/L/Delta区间公共分母2^369；均值为2^378；顶点为2^387。
同时给160位外向投影与严格/弱/未决符号。任意符号结论必须取相应外包端点。
全部1536行、1536顶点、43008个key均保存；无截断或只存有利项。
旧同key区间误差在系数为0时精确消失；区间宽度仍不是0时保留，不伪称精确数值归因。

全局coefficient的L1界与非负顶点权重给新增收缩中间整数少于400位；
输入binary64精确分母最多1075位。保留显式4096位门。
这没有把此前32768位大Fraction消元预算扩张或重用到本任务。
唯一新Fraction构造是983040个保存reward的精确from_float，后续系数/根/顶点只用整数；
Fraction内部hash/gcd、codec及解释器开销计在过程CPU，不伪称每个底层整数指令均被登记。

## 4. 有限成本与失败

新数值标量整数操作保守上界小于10000000，显式cap20000000；
整数检查cap64000000；输入/返回位门4096。
逐pair先按闭合CE_ROWS.expected_keys预约217*keys个tick，再做任何exp。
每个exp尝试/返回、F64有理转换尝试/返回、每pair前后COUNTS、标量尝试/返回均保留。
正常全图必须正好43008 exp、983040转换、1536完整pair、0log/CE。
先前或当前普通need、IO、deadline异常由薄入口保存首错；本预算的first_failure不代替该首错。
尚未完成、错误key/moment、不利归因、输出超帽等不改成成功或0。

9个额外有限手算oracle为7正常返回和2指定拒绝，均不调用exp。
它们用明示合成basis区间检查整数恒等式、负系数区间、共同key消去及同mu顶点；
不声称合成区间来自真实模型或认证指数调用，也不替代真实输入准入。
oracle独立250000标量/1000000检查帽；手算期望常量表达式另给128个简单整数表达式的保守上界。
原32/40或其他资格不被重标成这9项已运行。

## 5. 尚待薄入口

后继只复用闭合CE31的77个物理输入、18选定NPY/48卷及原bounded reader；
再读固定CE的MF/RESULT/两runtime/三组ROWS、MOMENTS、SUMMARY共13件。
这些文件必须有完整SHA及自然metadata首末检查；工具控制侧件不打开。
实际H、完整输出、耗费与任何R/L主导结论当前都是null；Root是唯一执行者。
