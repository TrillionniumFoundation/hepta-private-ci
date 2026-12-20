# 独立 upper→v3 联接与一次 cubic 上界加强

状态：PREPARED_NOT_EXECUTED。本目录是新的标准库核验程序，作者未运行本程序、科学计算、AST、compile、求解器或模型。ROOT 是唯一科学 launcher 和 Git ref writer。原v2、v3、upper全部输入与结果保持原字。

## 本次实际要核什么

三个旧任务各有ROOT正常终态、完整manifest和逐件SHA。本程序重新核这些真实输入身份，直接读原16成员ZIP，独立重建584个物理叶、原32κ、原Q32净终值与费用、7组公开filtration、原Hamilton整数参考law。

采用标准库的独立质量和递归函数；这些定义静态摘取自已独立审过的v2 checker，源码身份17fd3ac4a025f0eb3d705ae658041197e6fc88a512c5ca9fc906f01a262e3540。catalogue的返回值扩展为同时返回mapping，其余上述数学定义保持原字。运行时不导入该checker、producer、原R、Torch、NumPy或SciPy。原源文件仍作为字节证据读取和校验。

核验分为四组：

1. 从原物理path直接展开两条射线的112个原/guard二次式，独立核P15 uniform修复、每一个保存二分决策、最终可行lo与不可行hi、2⁻⁶⁴参数包围和全部56个最终整段最小值。未把producer保存的ABC当作公式来源。
2. 从原mapping重新推导两个LP的精确目标，核完整数值预条件矩阵、两组浮点marginals的准确有理表示、回原E/F的符号与尺度、232个y、2112个z、每组修复前后360列和2Σε增量。仅核已有证书，不新求LP。
3. 对v3的4个policy、3个profile、8个context，独立计算全部128条质量行和768个递归节点，用整数格点80步二分和中心方差公式，与保存区间逐项相等。3个连续共享law还核全部232 E/2112 F及实际leaf mapping。Hamilton16只作固定参考，不作全局连续类下界。
4. 将同一个已核上界与v3三个连续类候选的已证下界联接，并仅新增一次80步upper inverse，计算下面的加强界。新LP、SLSQP、模型、BP与采样调用均为零。

旧v2的两个已选择候选值不在本程序重新计算；其完整区间与正常原件固定作为跨版本比较参考，本程序重算全部v3新值及所有跨版本差值算术。旧v2另有独立核验任务；这里不把读取参考等同于再次证明旧数值。

## v3前缀方法的静态审阅结论

对56个连续二次式，谓词P(λ)表示每一式在整个[0,λ]上非负。P按前缀包含关系单调，虽然各二次式未必单调。固定64次有理二分始终保持lo可行、hi不可行，且hi−lo=2⁻⁶⁴；全端点已经可行时，直接保留λ=1。

根/子两阶段P15在q坐标中为线性条件，因此两个已核P15端点之间的线段保留P15。原κ、δ64和γ=τ_index3/16没有变化。最大可行前缀不是沿射线的NDU最优证明，2⁻⁶⁴也是参数误差而不是效用误差；效用必须使用新的独立区间。

## 原上界必须约束线性L，而不仅是约束J

对每个context，令U_c为原根递归值，令

\[
h(y)=ay+by^3,\quad a=1+\beta\Delta t,\quad b=c\Delta t,
\]

并定义原upper实际优化的线性表达式

\[
L_c=\mu_{c0}\phi_{c0}/a+\sum_{i>0}\mu_{ci}\phi_{ci}/a^2.
\]

所有非根叶包括子STOP在原公开递归图中都经过两层；不能按物理叶depth改变幂次。已保存LP的有理对偶和独立解析context最大值，都是对\(\bar L=(1/8)\sum_cL_c\)的上界。两界取小后的B仍满足\(\bar L\le B\)。这比仅知道J≤B提供了更多信息；下面的加强不能对任意一个只约束J的数直接套用。

本核验器直接重建\(c_a\)，核原360个列系数和1/8全局权重，所以加强使用的B确实来自该L。upper使用232 E、2112 F及u≥0，其中原32κ完整保留；不使用A、tau、δ64、γ或P15附加收缩行。

## Jensen加强的完整证明

各continuation组的值V_G满足\(h(V_G)=m_G-\alpha v_G\le m_G\)，且h(y)≥ay，故V_G≤m_G/a。根层因此满足

\[
\begin{aligned}
h(U_c)&=m_{root,c}-\alpha v_{root,c}\\
&\le\mu_{c0}\phi_{c0}+\sum_G W_GV_G\\
&\le\mu_{c0}\phi_{c0}+\sum_{i>0}\mu_{ci}\phi_{ci}/a
=aL_c.
\end{aligned}
\]

原全局目标为J=(1/8)ΣU_c。由于a≥1、b≥0，h在[0,1]上严格递增且凸，Jensen给

\[
h(J)\le(1/8)\sum_ch(U_c)\le a\bar L\le aB.
\]

于是

\[
J\le h^{-1}(aB).
\]

三个原profile的适用条件均满足。mean和recursive_mean_variance的a=1、b=0，加强恰退化为B，无需额外inverse。implicit的a=9/8、b=1/64；只对此profile新增一次inverse。数学上B>0时h⁻¹(aB)<B；实现中的严格收紧仍按有理区间上端是否小于B判定。

## 原80bit规范与输入域

原解析备选界为每个context的最大折扣叶值再平均。因0≤φ≤1、a≥1，它≤1/a。程序核B是原LP对偶界与该解析界的较小值，并核0≤B≤1/a，因此0≤aB≤1，满足原R.inverse_interval的rhs域。

独立整数格点搜索以[0,2⁸⁰]为整数端点，固定80步，分支严格使用h(mid)<rhs，与原R的80bit规范一致。最终保存l、u并核

\[
h(l)\le aB\le h(u),\qquad u-l=2^{-80}.
\]

采用B_new=min(B,u)，保留原B、aB、整个inverse包围、实际有理收紧量及每个profile的新旧gap。该inverse区间只是\(h^{-1}(aB)\)的包围，不是模型价值或全局最优值的下界。

## gap与策略类

每个profile分别在index3、v3 mean边界、v3 implicit边界三个连续共享候选中选择最大的已证效用区间下端L，完整保留三者。若所选策略值位于[l_i,u_i]，报告

\[
0\le J^*-J_i\le B_{new}-l_i.
\]

不把B_new−u_i当成实际最优性gap的正下界；它只属于上界数减策略值的区间，并与非负域相交。只有B_new=L时，才在这个固定类内闭合最优值。非零gap真实保留。

类严格限定为原固定生成核和公开filtration下，原115参数box4的精确实数连续共享头。两阶段P15由既有构造实现：每阶段log p减其最大/最小的中点后，经atanh得到R、C；W16=R−C、W17=−(R−C)、b=C，其余W零。P15的严格范围保证参数留在box4。此引理不将Hamilton16整个执行类或未知F32/fine64实际law自动纳入。新核验不闭合Torch、部署、编码器联合训练或一般全模态全局最优问题。

## 固定资源、调用数和失败保留

仅Linux CPython3.12.16，-I -S -B -u，无第三方依赖。工作CPU25s/wall40s、封口CPU28s/wall43s、RLIMIT_CPU30/31、AS512MiB、FSIZE1MiB、NOFILE64、CORE0、alarm45s、单核affinity、nice≥15；无cgroup或外部watchdog。START在stdlib imports后。没有覆盖、放宽或重置任何旧程序计数或时钟，因为旧程序不被导入。

最多136次prefix predicate、7616个二次式最小值、128次已保存前缀二分决策；当前固定v3结果记录的是71/3976/64，执行时必须逐项重现。独立新评估固定12个cohort、768个递归节点、1536次局部inverse（包括mean/MV直接有理返回），其中implicit执行40960个二分步；加一次新upper inverse后总1537次inverse、41040个二分步。两份旧对偶分别核修复前后360列，共1440列。计数不是独立样本量，也不是全部Fraction/native操作计数。

40个固定输入共2,678,426 B，另加本源。stdin≤32KiB、单输入≤2MiB、联合≤6MiB。8输出单件≤1MiB、联合≤4MiB；exclusive/no-follow写、fsync、全文读回，最终核输入postimage和namespace，manifest不含自身。只有ROOT真实正常exit0与8件完整才是核验完成。资源/实现错误保留已得前缀，不自动重跑LP、换候选、加预算或修改旧结果。
