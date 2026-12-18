# 冻结head的全域FINISH诊断

这是旧8实际拟合后的解析诊断，不是新数据实验。固定POLICY文件SHA为fabca726ff6ebeec06a38b5260e038e107d0e8d9c3640bf27f1f8bc74c7ac274，系数SHA为a0516ad2de34fcabdab133597c8c6a733cdf32db017075b8feeb4c44ceb6bc16。没有读内容向量、调用policy、改变参数或重新拟合。脚本只对已冻结binary64系数作Fraction精确代数。

## 1. 理想分数的充分条件

冻结特征为[1,z_x,z_move,z_c]与[1,t,2t²−1]的外积，其中z在[0,1]、t=eta−1在[-1,1]。因此phi_0=1且其余11项绝对值≤1。对一个continue列k和FINISH列0，令Delta_j=W_{j0}−W_{jk}，则整个注册特征域均有

score_FINISH−score_continue ≥ Delta_0−sum_{j=1}^{11}|Delta_j| = m_k。

这是将实际相关特征放宽为独立单位盒后的保守下界，不依赖内容分布。系数转成真实binary64位值对应的精确有理数；m_k的符号由整数算术决定，不由打印的小数决定。

若三个比较（root short、root full、child continue）的m_k均正，则理想线性分数在所有可行观测与eta∈[0,2]上都严格偏向FINISH。各列使用相同单调投影P_eta，故投影后FINISH不小于continue。即使投影压成并列，冻结策略只在continue严格更大时继续，因此仍选FINISH。预算mask只能删除continue，不能改变此结论；k7原本强制FINISH。

## 2. 浮点执行的条件

实际float特征仍有phi_0=1、|phi_j|≤1：对边界可表示的[-1,1]和[0,1]作round-to-nearest的乘法与2t²−1不会越界。理想分数界可作用于这些已舍入特征，不要求实数与浮点特征逐字节相同。

dot包含乘法与math.fsum误差。此诊断显式采用binary64 round-to-nearest、渐进下溢、无overflow，以及fsum对已舍入乘积精确总和的误差不超过两ulp的数值假设。设u=2^-53、C=sum|W_j|，12个乘积误差及两ulp末次求和误差可保守包在8u(1+C)中；脚本使用更宽的2^-40(1+C)。两列总容差为2^-40(2+C_FINISH+C_continue)。

Fraction结果是无舍入的理想分数证明；浮点推论有上述fsum/硬件假设，不是对所有Python实现的机器级形式化验证。m_k超过两列包络时，实际浮点分数顺序不翻转，后续共同单调投影与tie-FINISH逻辑同上。

## 3. 策略与真实最优动作必须区分

正margin说明冻结head没有在注册域内实现随内容、预算或风险变化的继续选择，在决策函数层面等同于常量FINISH。它比仅观察旧144项停0更强，但不证明真实新内容回报也以FINISH0最优，不证明特征充分或线性近似等于全局NDU最优。

新8仍使用原参数进行封存选择与独立评分。后续任何改变时钟、费用偏好、特征或训练内容都属于新的方法阶段，须保留本轮事实与数据边界，不能事后修改本轮政策来消除常量策略结果。
