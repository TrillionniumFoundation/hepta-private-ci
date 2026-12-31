# Trainable critic 32例精确比较规则

状态SOURCE_ONLY。候选、fixture、参考和本资格入口均未执行。
degree5参考先独立封存并经ROOT独审，本资格编写时才读取候选core；没有回改参考原字节。

## 1. 保存与名义类型

候选每例先保存ENTERED、输入有界wire与身份；登记invocation_attempted后仅调用一次。
返回必须是原同名义SensitivityResult，每branch必须是同名义BranchResult；
WorkSnapshot也必须来自同一已钉包。b/K/C/dC输入调用前后指纹完全一致。
所有六总矩、四分支矩/方向、四个方向分解和适用的r/g/psi/p均验证类型与原分支顺序。
未知physical_calibration/full_host_cost保持null，scope固定，执行权限DENY_ALL。

错误必须同时匹配原SensitivityError/SensitivityDeadline名义类型、原code及args。
不接受任意ValueError代替预定首拒，也不接受携带partial/branches/result的异常。
R21为2100预算，必须attempt2101、完成恰1branch；R22为deadline0、attempt1、完成0、expired=true。
其余20拒绝必须在准入完成前拒绝，completed_branches=0，保存真实attempt而非填0。

## 2. 候选封存后才能进入参考

32个候选调用必须先结束并保存32个OBSERVED及32个递增PARTIAL。
连同32个ENTERED和SOURCE_BEFORE共97件；CASE_SEAL为第98件。
源码和模块身份再次核对，然后逐件回读97件及CASE_SEAL，才允许导入独立reference。
本包没有提前通过参考帮助挑选案例或补候选结果，也不回跑旧fixed-C core。

参考只调用原10正例一次。每例完整保存所有三项m/q和六项full/fixed A。
比较是规范Fraction精确等式，无float、Decimal、FD、误差容差或二次运行。

## 3. 两矩与分支支持

逐branch比对kind、m0、m1、q0、q1、first、second、first_direction、second_direction。
六总量分别mean、second_moment、variance、mean_direction、
second_moment_direction、variance_direction全部相等。
参考步骤逐例要求(4297,94,292,567,562,183,4297,292,292,94)，合10970。
它不与候选Work强制同数；两个计数覆盖不同算法与primitive。

## 4. 正质量的全部附加字段

从参考多项式和原输入重新构造，而不是用候选字段自证：
\[
p=m_0/q,\quad v=A_0/q^2,\quad
g=(C+C^\top)p,\quad
\psi_1=g-v\mathbf1,\quad
\psi_2=2vg-3v^2\mathbf1.
\]
最后两式来自二次Euler恒等式p·g=2v，未调用候选居中函数。
v还与原C的直接二次型比较。
令A^0为固定critic快照，D_1=A_1-A^0_1，则
\[
r=D_1/q^2=p^\top dC p,\qquad
F'_{1,C}=D_1/q,\quad F'_{2,C}=2vD_1/q,
\]
\[
F'_{1,m}=(A^0_1q-A^0_0dq)/q^2,\quad
F'_{2,m}=(2A^0_0A^0_1q-3(A^0_0)^2dq)/q^4.
\]
逐字段检查posterior、critic_value、belief_gradient、两mass-adjoint、
critic_explicit_direction、四方向分解及质量/critic部分相加等于全方向。
检查r的两种表达和v的两种表达不产生新的candidate/reference调用；
这些额外算术属于宿主校验工作，primitive总数为null，wall/CPU另记。

## 5. 零支持

首阶新生用p_birth=m1/q1、v_birth=A^0_2/q1²，并与原C二次型相等；
full A2必须等于fixed A2。普通posterior/v/g/psi/r都须null。
first/second=0，质量方向与独立商式方向相等，critic方向严格为0。
零一阶质量分支的birth字段也为null，各首阶方向均0；仍保留非零A4/A5。

## 6. 手算锚与兼容边界

P01所有full A=fixed A且A5=0，r及两个显式critic方向为0，
总方向等于质量方向。这验证固定C退化身份，不增加旧core/reference的调用。
P01/P07两满形状候选要求2934 attempts；各自独立参考要求4297。
P02仅critic变化；P03非对称gradient；P04新生方向/全局手算值；
P05 A4=-1、A5=1/2；P06 q=2^-63仍走正支持；P08六项真正五次A；
P09反对称dC消去；P10最大64位dC与合法微小radius均原样检查。
具体有理值固定在q_anchors.py及basis/HAND_ANCHORS_V1.json。

## 7. 保留和接受

每条检查先append结果后assert，名字/数量有界；失败仍保存已写结果、partial与首错。
候选数字与参考原输出先入内存记录并经wire保存；拒绝、期限、序列化或I/O失败不得被后继cleanup覆盖。
全32+10完成也只得有限代数资格。实际接受还需原进程exit0、240秒终门、完整134文件、
外层监督/ECHILD、冻结源/模块未变及资源/容量回读。
不得将预测critic改善当成物理P或真实输出改善。
