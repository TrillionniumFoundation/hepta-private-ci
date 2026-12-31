# R381 allocation 实数延拓与机器准入域：独立复核

状态：SOURCE_ONLY / 0 新风险、H、模型、provider 或候选执行。本文审的是理论与已冻结源码，不把符号核对写成实际数值资格。

## 1. 全文来源

原完整推导：
- Git blob ea526618333edd4c8e3344aa1d8f55907cf02cd2
- 10898 bytes
- SHA256 ea1e1fa0cb7b8cff4acf30ec836b4fa70b8bd3aa60fae5c8d96de6fca3ef42cb

本轮全文读过并对照的实际原源码位于完整 PUBLIC blob 4b0b8e23593b0e251dbfad56daf0d99ca08a5ebd：

| 成员 | bytes | SHA256 |
|---|---:|---|
| joint/composite_training.py | 10670 | 136e7790623644ff0c12000c5f61e4b007172d13096d882ad9c29c51b37027b9 |
| joint/composite_refinement.py | 10348 | f85071d42807b532c251b788cc22be0bac098c1a858c2ce69c3ce6fdac7760b7 |

没有重新导入两文件、调用Torch、生成数据或执行已有菜单。

## 2. 确认成立的数学部分

### 2.1 固定状态与条件law

在同一状态、固定gate输出、固定精确归一latent weights及rates下，allocation不进入gate_features或gate线性层；它在得到rates后逐模态相乘。因此以x和1-x为唯一控制，四mask权重是次数至多2的实数多项式，原稿的四式正确。

state.child的预算、prefix、tick规则必须保持。active为false的模态不得生成对应child；它的rate置零后还须在固定合法索引集排除非法mask。budget=1去掉11，精确Z=1-q11>=3/4；budget=2时Z=1；单active与零active的Z=1。budget=0或ticks_left=0确实由CompositeState.forced_stop直接STOP。00会消耗一个tick，是continue，不能改称STOP。

固定w_h可为零，固定rates可位于[0,1]；数学连续延拓保留联合合法索引上的零质量，不要求对零质量取log。

### 2.2 条件TV的分母确为max，不是min

设u=P(A)>=v=Q(A)>0。有限支持中，

sum_A |P_i/u-Q_i/v|
<= [sum_A |P_i-Q_i|+(u-v)]/u。

A外的L1至少u-v，故右侧不超过2TV(P,Q)/u。除2得到原(A2)。这要求同一个合法集合A；若分别按两个不同阈值/策略删掉不同集合，证明不能直接使用。

给定latent后使用同一对Uniform，两个Bernoulli的不同事件概率至多(a_h+b_h)|dx|；混合共享同一latent得到L0=sum w(a+b)。因此(A1)–(A3)成立。这个论证没有从边际唯一恢复joint；其joint本来就是固定shared-latent条件独立模型定义的。

### 2.3 原F参数化、TV常数与H

beta>=0、delta>0必须显式。均值TV误差<=D TV。Var=min_c E(Y-c)^2，均值极小点在同一payoff盒中，平方函数振幅<=D^2；因此Var差<=D^2 TV。原F对Var的导数绝对值beta/[2sqrt(1+Var/delta)]<=beta/2。原(A4)和(A5)中没有缺delta。

H逆的1/m必须覆盖全部相关RHS及连接根域，不是只在已取样点成立。beta D<=1仅用于后续保序与child替换，并不替代逆域前件。原稿已把这两者分开。

### 2.4 完整实数区间的cover

(A6)对同一实数函数Q、完整[0,1]覆盖和有效点区间成立；最大lower的点确给可行点值下界。非均匀cover亦成立，但每叶必须保留覆盖范围与upper依据。预算退出给当时的有效gap，不是假称收敛。

STOP的直接区间独立加入是正确的；不能因continue都有共同H便再为STOP加一次H。共同setup仍按原独立层处理。

### 2.5 驻点次数与退化完备性

Z,M,N2最多二次。A=M'Z-MZ'中三次项抵消，deg A<=2。S最多四次；C=S'Z-2SZ'中五次项抵消，deg C<=4。由Z>0、S>0，

B'=[2A sqrt(S)-beta sqrt(delta) C]/[2 Z^2 sqrt(S)]。

beta>0时，P=4A^2S-beta^2delta C^2=0和AC>=0合起来恰是原导数方程；A=0亦强制C=0，没有平方引入的相反号伪根。次数<=8，Z=1时<=6。beta=0单列A=0正确。

P恒零且A不恒零时，每个不含A零点的连通开段上，beta sqrt(delta) C/(2A sqrt(S))连续且只能为+1或-1，故符号在该段恒定。B'因此恒为0，或为2A/Z^2；后者符号固定。段内函数常数或严格单调，闭段最大值由端点取得。A最多二次，保留端点与A根足够。A恒零则C恒零，B常数。这个结论属于完整紧区间，不自动属于另一个不闭集合。

## 3. 实质缺口：原机器入口并非整个[0,1]

原composite_training.py不只验证Fraction simplex：

1. joint_probabilities把Fraction转float后建立tensor；
2. 依据allocation的精确零判断、active与预算改变structural support；
3. 实际归一后，所有保留概率必须finite且严格正；
4. fixed_policy_value取torch.log(p)，若任一绝对值>32直接拒绝；
5. 原backup实际读取softmax(log_p)，它还涉及机器舍入。

在声明实数law里，双active且正rates时，正的p10在x趋0+时趋0，p01在x趋1-时趋0。整个实数区间不能由现有这些机器准入门自动得到；恰好端点删掉零原子，与邻近正原子被拒绝也不矛盾。

上述是源级准入范围发现，不是新执行观测。本文不把exp(-32)的理想阈值当成实际Torch float/log逐位判断，不宣称给出了全部合法机器集合。

因此原稿若把(A6)或“端点+驻点”的完整区间候选直接升级为现有未改入口的可执行全局最优，范围过大。只是加“整个输入域合同成立”尚不够清楚：这里已有一个具体原始门会阻止自动成立，必须点名它。

## 4. 最小修订与正确的两条路线

随包提供完整修订提案，保留原稿并仅作10处可逐字检查的替换；所有(A1)–(A9)代数与profile不变。

第一条路线定义固定系数的声明实数延拓Q_real:[0,1]→R。原cover和多项式全局候选定理对它成立。若需要真实资格，另实现全域严格evaluator，并独立给出机器部署准入与误差桥。不能通过放宽原|log_p|、正概率或表示门实现“兼容”。

第二条路线保留现有全部机器门，明确真实可行集合D_machine。cover需覆盖该集合；每个部署见证必须合法。失败的数值调用不证明所在cover叶没有合法动作。完整[0,1]的真实有效upper可以作为更小集合的保守upper，但不能称其最优已由合法动作达到。

若D_machine可能非闭或碎裂，使用sup与边界极限；仅过滤整个区间的有限驻点列表可能遗漏受限域边界最优。例如B(x)=x在(0,1/2)并(3/4,7/8)上sup为7/8但不达到。这是紧致性量词的通用反例，不声称当前实际准入集合恰是该形状。

若未来将可执行控制固定为有限binary64字集合，最大值存在性可以由有限性单独证明；但完整字集合的覆盖、机器目标与实数目标关系依然不能由八次多项式候选代替。

## 5. 动态接合的剩余前件

每态control集合须事先声明，并保留全部state、context、参数代、同事件费用、rate、H、setup身份。upper围住同一控制类的最优或sup child；lower使用同一可拼接子策略。所有lower见证均须实际合法。以真实target终值作table oracle仍是回顾评价，不是部署时无标签可得的critic。

固定r=-1/64与common setup的本轮数学不变。若按支持数/实际访问节点数重新计setup，可能出现离散跳变，不能继续只使用(A5)。单一共享神经参数能否同时实现逐state选择的x也未由本稿证明。

另有独立同行只做了纸面窄核，确认条件TV分母max、导数及P恒零分段公式；该意见没有读取完整源或执行计算，不能替代本轮源级准入审查。

本次复核没有新增风险、H、模型、菜单或provider执行，没有修改已冻结source、参数或普通Git引用。
