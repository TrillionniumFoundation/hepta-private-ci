# 近似内层 NDU gap 的有理数核：正确性、位宽与工作界

状态：SOURCE_ONLY。仅编写与人工推导；尚无 AST、导入、候选、参考或资格执行。旧理论、源码与实际记录不变。

## 1. 数学接口及其前提

依据原99行方法 ad849889d6ccf4b30141063b6334831131387f3e 和独审 9edd7dee380697ca2139f08868ad8f2cbbdd354d。
固定同一非空C、同一凸可行集上的凹目标f(w)=inf_P V_P(w)、任务、费用、偏好、时钟和可见信息结构。
P0必须是C中可行的完整模型，不能只是一组分别可行但违背共同参数约束的行。
当前输入必须满足L<=f(w)<=V_P0(w)<=U0，以及存在同一V_P0、同一点w的有效完整超梯度g落在坐标盒中。
这些是调用方的数学/物理前提；本核只检验数值域与计算公式，CallerScope字符串不证明来源或可行性。
校准覆盖、物理费用、物理模型可行性均输出None；execution_permission永远DENY_ALL。
不能把更换C/偏好/费用后的结果当同一目标比较，也不能把任何未校准或未知误差填0。

输入K为1..4，epsilon和全部数值为严格Fraction，分子绝对值和正分母各不超过512bit。
每个Fraction先核类型/位宽，再核正分母与gcd=1；不接收float、bool、int替代或Fraction子类。
0<=epsilon<=1/K，w_i>=epsilon，sum w=1。M>0，-M<=L<=U0<=0，各g_low_i<=g_high_i。
M是已声明盒范围；本核不重算NDU、不检查未提供的beta/rho，也不证明消费者根确在该盒。
scope固定五个可打印ASCII标识（各1..64字符）及一个非bool u64 epoch。
不同点或模型的梯度坐标不得拼接；本核无法从标签鉴别这种错误。

## 2. 完整计算与有符号上界

令R=1-K epsilon，顶点v^j=epsilon*1+R e_j。
逐顶点逐坐标记录d_i^j=v_i^j-w_i：
d_i^j>=0选g_high_i，d_i^j<0选g_low_i，乘积与每个累计和均保存。
S_j=sum_i max_{g_i in [low_i,high_i]} g_i d_i^j，S_G=max_j S_j。
S_j可能为负，不能将各项或各顶点剪为0；最大值首次并列保留最小顶点索引。
包络是梯度矩形的支持函数，在v上凸，故全单纯形上界由顶点最大值覆盖。
w自身可行且包络为0，所以S_G>=0；实现若算得负值直接拒绝INCONSISTENT_SUPPORT。

保留完整未截断的U_raw=U0+S_G，再计算U=min(0,U_raw)、E=U0-L、Delta=U-L。
任意v有f(v)<=V_P0(v)<=V_P0(w)+g·(v-w)<=U0+S_G，故f*<=U。
因此0<=f*-f(w)<=Delta；因L>=-M且U<=0，也有Delta<=M。
实现对反序L>U0首拒VALUE_ORDER；计算后的负Delta或超过M也拒绝，不使用max(Delta,0)修饰。
K1或epsilon=1/K的W为单点，S_G严格为0，但给定L/U0的间隙仍可使返回Delta>0。
这种保守数值结果不表示单点域有正真实优化regret。

## 3. 位宽：8192bit是包含临时整数的硬门

以下bit均指非负整数的bit_length，负分子取绝对值，零为0bit。
输入上界b=512，且分母<2^b。常量K和1/K最多3bit。
所有算术保留Fraction精确值，禁止截断、浮点替代或为了通过门重归一化坏权重。

(1) 合法epsilon、R及corner=epsilon+R都在[0,1]，其约分后分母整除den(epsilon)，分子分母各<=512bit。
(2) d=v-w：两个[0,1]数相减，未约分分母<2^1024，分子绝对值不大于该分母；因此方向<=1024bit。
(3) 单坐标乘积为一个<=512bit梯度端与一个<=1024bit方向，分子分母各<=1536bit。
(4) 一个顶点四项直接相加的粗界：分母<=6144bit、分子<=6146bit；加U0再减L的粗界<=7172bit。
这个粗界已覆盖普通相加，但不能直接拿两个6146bit分子/6144bit分母交叉相乘比较；那可能超过8192bit。

为闭合比较，源码先取denominator gcd，仅乘互素剩余因子。
设D_w=den(epsilon)*product_i den(w_i)，则每个方向分母整除D_w。
同一顶点的部分累计分母整除D_w再乘已用梯度端分母的积。
K<=4给该分母<=512*(1+K+K)=4608bit。
合法单纯形方向的l1和<=2，梯度绝对值<2^512，故任意部分累计的绝对值<2^513；
因此累计分子<=5121bit。

比较两个顶点时，两个分母的最小公倍数整除
D_all=D_w*product_i den(g_low_i)*den(g_high_i)，它<=512*(1+3K)=6656bit。
gcd消去后交叉乘积等于各累计值乘该公分母，故其绝对值<2^(6656+513)，最大7169bit；
源码的位长和预检查可保守多1bit，仍<=7170<8192。
这里没有假定相同上下端分母互素；整除关系足以给上界。

U0+S_G和再减L即使采用第(4)项更粗的7172bit上界也合法。
与0比较不增大，最终gap与M的gcd交叉比较可用粗界7172+512=7684bit。
准入权重前缀四项最多2050bit；输入对比最多1024bit。所有宽度门均在对应乘法/加法之前。
Fraction规范化和gcd内部余数不超过已准入的操作数；临时整数、规范结果也不超过8192bit。
这些界覆盖所有通过完整输入域门的路径；超帽一律INTERMEDIATE_BITS，不放宽门、不静默舍入。

Python大整数/gcd的逻辑步计数不是CPU指令数；本实现没有证明所有512bit输入必在5秒返回。
合作式截止时间和外层实际监督是不同层次；阻塞回调不能由本核抢占。

## 4. 工作与部分结果

GapWork由调用方持有并且只供一次compute_gap使用；不在函数内创建或归零，公共attempt与成功return分开。
WORK_REUSED拒绝第二次调用，保留第一次状态/记录。它不是跨进程持久化防回滚或执行权。
每个计量步骤先增加attempt/pending，再检查预算与前checkpoint；运算完成后先留trace/增加completed，再做后checkpoint。
后checkpoint失败仍保留已完成的精确值；运算前预算失败保留pending且不伪造result。
首个异常对象由work.primary及原traceback保留并bare raise。回调后读钟失败作为secondary，不覆盖回调主错。
公开最终结果先保存provisional_result，再执行final checkpoint；final失败时public_returns=0、status=FAILED。

成功步数按K：
admit=1；input=4+3K；mul=K²+2；sub=K²+3；add=K²+K+2；compare=K²+3K+10。
合计N(K)=4K²+7K+22，K=1/2/3/4分别33/52/79/114，最大128步硬帽。
每次成功运算有前后checkpoint，另entry/final，共2N+2，最大230次；不含调用方保存/序列化的开销。
预算允许1..128，deadline为min(调用方绝对期限,构造时monotonic+5秒)，前后读取且expired持久。
逻辑工作、真实CPU、回调与保存费用不等同；physical_cost仍None。

## 5. 可读原件容量

record_bytes仅为有界观察器，输出完整trace、已准入输入、provisional_result、计数和异常类型/固定code。
Fraction用带符号十六进制分子/正分母，不转float。原异常对象及traceback仍在GapWork，由实际资格封装另保留；
此JSON不会调用任意异常的str，也不声称它含原异常消息或完整traceback。
未完整准入的输入由调用方先保留独立typed原件；本核不会复制任意巨大非法对象。

成功K4 trace中Fraction出现269次，输入16次，含source的结果102次，共387次，低于512次观察硬门。
每个<=8192bit Fraction的两段hex加键/符号<=4128字节。
递归观察至多4096节点、深度12、每list/tuple最多128、每dict最多64；ASCII字符串最多128字符。
用512*4128 + 4096*272作保守字节上界，低于4MiB；record_bytes最终仍核4MiB。
序列化在科学返回/失败之后单独进行，不计作成功科学返回的前提；保存失败必须由外层保持原主错。
checkpoint只允许可信取消/留存钩子，不得修改输入或work；本库不声称在任意恶意Python对象修改下认证这些记录。

## 6. 范围与后续

本首版是已提供可靠L/U0/同点梯度盒时的精确代数消费端，不生成这些界。
不调用旧NDU根、量化器、模型、HIA或数值参考；不更改已有任何profile或实际记录。
固定有限资格另用独立整数公共分母和全部梯度角点枚举，不重复候选的按符号选择循环。
未知物理P0、共同校准事件、费用、梯度误差和自然任务效果保持未闭合。
