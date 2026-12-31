# V2 有界对象、整数与累计工作

状态：作者纸面上界；0候选/fixture/参考执行、0 AST。数字是由冻结源码的有限维度与循环推导，不是实测峰值。

## 1. 固定维度与对象

K<=4，模态数<=4，每模态上下文<=4、标签<=256；共有至多16,384个预测概率、4个η。
DAG<=257节点、512边，单chance节点<=256孩子；每个joint leaf恰有全部模态的索引，最多1,028个叶项；边数在读取该节点probability行之前增量拒绝，不先处理一张超512边的图。
合法paid支持<=15，完整费表至多15×257=3,855个Fraction。全部数值输入为约分后分子绝对值、分母分别<=32bit的原生Fraction。
所有容器须是内置tuple，节点和Problem须是本namespace的确切名义类型。caller创建对象的成本不属于函数内部Work；首版没有JSON到对象的通用构造器。
拒绝输入时不得调用Problem.record假设其已合法。完整输入/异常保留由未来独立资格捕获入口承担。

## 2. 整数位宽

一行最多256个32bit分母。精确归一化之和的分母可到8,192bit；未约分交叉乘法及分子carry统一用16,384bit保守上界。
这些Fraction归一化中间量属于输入检查，不冒充P256的4,096bit端点合同；每次求和前都有normalization_add预算/时钟入口。
η的至多4项求和和权重求和较小；负值/超域在继续求和前拒绝。

数值叶的Q为至多4个“32bit权重×32bit概率”的和。完成有理数分母最多256bit，原始混合算术以512bit保守界；不会把8,192bit归一化和送给P256。
Frank–Wolfe初值分母<=4，最多8次更新，更新分母<=10；粗界4×10^8<2^29，继续满足32bit权重门。
新η乘加只作用于固定格区间：η∈[0,1]、log项∈[-9,0]、真梯度项非负且总和<=4096。新中间端点乘积/有理缩放以1,024bit保守界足够；原P256所有端点仍核4,096bit。
有符号cut中的至多4个权重分母与2^256格共同分母最多384bit；允许未经共享因子约分的内部乘法，取1,024bit保守界。
cosh、log-cosh、sqrt和inverse的旧M9边界完整继承；本扩展没有改变其迭代数、输出width或域。

## 3. 预留工作逐项推导

闭合Work种类共25种：admission、normalization_add、utility_sum、leaf_term_admission；
evaluation_attempt、joint_leaf_term、exact_leaf_product、point_bound_reserved、frank_wolfe_update；
add/sub/neg/mul/div/scale/divide_integer/point/rational/square/sqrt_bounds/intersect；
interval、range_reduction、cosh_reserved、inverse_reserved。
by_kind累计的是scalar API预留单位；library_observed另列继承库实际计数，不能强行相等，也不能称CPU指令或真实收费。模块导入、caller构造对象、JSON序列化和持久化不在此计数中，其实际host费用仍未知。

一个_log_reduced最多390单位：z的3次，z²的1次，127轮各3次，首尾项1次，几何尾3次，最后区间1次。
一个log_probability最多406单位；第一次需要的log2额外391单位在同一Arithmetic对象中仅一次。
每个正η联合叶项：
joint_leaf_term 1，K个exact_leaf_product，η exact 1，log<=406，value乘加2，Q exact 1，K个梯度各4次。
总计<=411+5K<=431；η=0只保留joint_leaf_term计量，完整输入检查不省略。
每叶最后K+1个交域<=5。即使保守地同时取257叶，全部叶数值工作<=431×1028+5×257+391=444,744。

有m孩子的内部节点：
两端phi为14m+22；
fee/RHS/intersect加3和inverse预留200,000；
另一组moments为6m+5，sqrt准备2；
两端tanh/斜率至多1,043；
系数8m；K梯度各2m+1。
合计<=200,000+36m+1,079。
用内部节点<=256、全边<=512，内部总计<=51,494,656单位。
此处采用的inverse预留200,000与cosh预留512均是旧M9原值；没有按本轮结果调门。

输入准入最大38,945单位：预测32,768；chance概率1,024；η8；modality4；Problem1；node257；叶索引1,028；费用3,855。
权重准入至多4，evaluation_attempt1，point_bound_reserved128，更新/终门等仍有余量。
保守53,000,000覆盖一个完整点及完整准入；此上界把不可能同时达到的“256内部+257叶”都计入，故更宽而非更紧。
每个public调用仍默认80,000,000、硬最大100,000,000、max_evaluations<=8。不能保证最大输入完成8点，任何reservation不足必须开放上界停止。
K=4时合法目录可含15面而只允许8点；未访问面的0上界必须保留，不能把8点写成所有面都求值。
所有面/所有点使用同一个Work；库计数不重置。时钟仍合作式、最长未来300秒；有界算术不是所有平台都必定按时完成的保证。

## 4. 可审计序列化上界

以下只对通过准入的对象，以及compact、ensure_ascii=True的JSON；原始非法输入的捕获需要未来独立有界reader，不能套此上界。
单个32bit有理数以两个十进制字符串保存，含分隔符取32字节。16,384概率<=524,288B；3,855费用<=123,360B；512law概率<=16,384B。
ASCII标签/上下文/model/modality名<=64字符，按每字符最多6字节转义、含字段/分隔取400B；scenario/task/law/fee/utility名<=96字符取600B。
所有标签<=409,600B，16个上下文<=6,400B，model/modality共<=3,200B；257个scenario ID<=154,200B。
其余节点索引/结构、有限keys/支持/行括号及固定ID预留128KiB；完整declared_input严格小于2MiB。

每个已完成点至多257节点值、1028节点梯度、根value+4gradient，共1290个重复输出区间。
值端点≤9×2^256，梯度≤4096×2^256；含符号十进制字段及width以每区间384B保守记，低于496KiB。
点权重、η、标识、cut/center/error及ratio元数据留余量后，单完整point record<1MiB。
8个completed_points、重复selected、2MiB输入和小型支持/work表，结果compact JSON<16MiB。
未来资格必须实际测量每件及全量容量；本包不新设执行FSIZE或运输额度，不把原M4的8MiB总帽自动沿用。
失败附件只会在合法Problem已通过且states存在时调用Problem.record；非法输入由外层捕获。底层异常字符串或不受控外部对象不在上述成功对象界内。

## 5. 源码逻辑组

contract+init 234行；evaluation+interval_math 不到250行；optimizer+control 不到300行；
继承P256三个文件不到300行；固定fixture 120行。每一逻辑组<500，原完整父包另留history而不隐去其代码。
本次只做文本差分与身份封存，不用行数、哈希或作者上界代替独立源码审阅和实际有限资格。
