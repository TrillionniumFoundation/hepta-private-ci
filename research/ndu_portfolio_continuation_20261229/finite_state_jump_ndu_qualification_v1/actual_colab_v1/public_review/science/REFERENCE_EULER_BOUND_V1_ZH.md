# 独立生成元参考的误差界与资格范围

本附录为 SOURCE_ONLY 推导，服务固定八模型资格。数学符号沿有限状态 V2；原理论及原实现不改。以下所有不等式首先是实数精确算术命题，不能自动等同于 Decimal 执行误差界。

## 1. 显式参考映射及 CFL

令 H 是原有限状态受控生成元，kappa=rho-lambda>0，K=[-M,0]^n。在 K 上，原证明给出场界 ||H(v)||inf<=B、Lipschitz 常数 L，以及各固定动作分支的非对角导数非负、Jacobian 行和 <=-kappa。其行绝对和 <=L，因而对角导数 >=-L。

独立参考映射 E_h(v)=v+h H(v)。冻结条件 hL<=1，故每个动作分支 I+h J 的所有条目非负、行和 <=1-kappa h。沿盒内线段积分，每个分支坐标单调，sup 范数 Lipschitz 常数不超过 gamma=1-kappa h∈[0,1)。逐状态最大值保持这两个性质；有限动作无需假定最优动作随 v 连续。

在常量下端 l=-M1：
E_h(l)_i=-M+h[max_a r_i^a+rho M-lambda logcosh M]>=-M。
上端 u=0 给 E_h(u)_i=h max_a r_i^a<=0。
结合 l<=v<=u 和单调性，E_h(v)∈K。不能只靠步长“很小”声称盒闭合；本资格实际检查 hL<=1 及每一步所在盒。

本资格采用 R<=(rho-lambda)M，因此 rho M-lambda logcosh M>=R；这只是一项易审的充分子域。原理论的完整精确范围未被改成这个更严格条件。

## 2. 连续参考与累积截断界

记精确 ODE 流 S_t。因盒不变与 ||H||<=B，
||S_s(v)-v||inf<=Bs。
于是单步显式参考的局部误差为
||S_h(v)-E_h(v)||inf
<= integral_0^h L||S_s(v)-v||inf ds
<= LB h^2/2。

令 z_{k+1}=E_h(z_k),z_0=g，u_k=S_{kh}(g)。收缩给
e_{k+1}<=gamma e_k+LBh^2/2。
归纳得到
e_N <= (LBh^2/2) sum_{k=0}^{N-1}gamma^k
     = (LB/2) h (1-gamma^N)/kappa。
这正是 reference_flow.reference 写入的 exact_arithmetic_truncation_bound。h=T/4096，六个模型共 24576 个实际 Euler 步；每一步评价一次整个 H 向量。

目标 moment 映射的误差由原有限状态 V2 另给：
||T_delta^N g-S_T g||inf <= C delta^2 sum alpha^k。
对独立显式参考 z_ref，用三角不等式相加两个截断界。因两种计算都在有限精度中，实际比较另有固定 1e-55 容差，但本附录没有证明该容差包住全部舍入。报告必须写 roundoff_bound=null，并保留原 Decimal 残差，不把 observed pass 宣称为完整实数证明。

## 3. 两个闭式参考

单状态、q=beta=lambda=R=0 时 H(v)=-rho v，所以 u(T)=exp(-rho T)g。

双状态单动作、lambda=beta=0、共同常量 r 时，
Q=[[-a,a],[b,-b]]，a+b>0。
令 mu=(b g_0+a g_1)/(a+b)，则
u_i(T)=exp(-rho T)[mu+exp(-(a+b)T)(g_i-mu)]
       + r[1-exp(-rho T)]/rho。
该式来自常量特征空间与零均值衰减分解，不读取目标 DP 的中间量或策略。代码核 q 对角零、每状态一个动作、共同 r 等前提。当前参数全固定，不将此闭式用于非线性或多动作模型。

这两类参考没有时间离散截断，因此其 truncation_bound=0；Decimal exp、除法和求和仍存在未量化的算术误差，roundoff_bound 同样为 null。

## 4. 计数、随机化与负例的含义

离散部分先封存，之后才导入本参考模块；参考未参与动作选择、样例选择或阈值调整。包内 16 种策略枚举是剩余层×状态的确定 Markov 策略。私有动作抽签的每个条件分支可被最佳纯动作支配；把抽签标记隐藏后形成的无条件后继 law 有额外混合方差，必须重新做一次 moment 备份。代码保存这两种语义的不同数值，不把它们交换。

beta M>1、R 域外与过大 delta 三个见证分别说明：根唯一不推出次序、过大负运行奖励能破盒、Euler 符号行不是概率。它们不通过正式模型门，也不被标记成合法部署输入。implicit clock 的 1/18 反例说明重新拆分事件时钟会改变离散目标；本资格不重释既有 8+1 备份。

固定 eta=c delta 的非零偏差极限由已封存理论的精确递推证明；有限 6 网格只是实现核验。每步 eta=O(delta^2) 的附加几何和界与原定理一致。零/弱误差、未表现某个数值阶或任何失败都原样保存，不允许补试或更换模型。
