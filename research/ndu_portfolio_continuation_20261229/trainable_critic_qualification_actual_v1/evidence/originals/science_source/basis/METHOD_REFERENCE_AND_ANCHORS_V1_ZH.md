# 可训练二次 critic 的独立五次多项式参考

状态：SOURCE_ONLY。原候选 core.py 未读取；候选、参考、fixture、AST、FD、模型、native、runner 和 Git 请求均未执行。
本包只实现独立参考、保留原32个fixture及纸面账本。所有实际资格仍须ROOT最终门与Runtime唯一执行。

## 1. 输入合同和独立对象

完整读取候选 contract.py、原 qualification_reference/fixtures.py 与 TRAINABLE_QUADRATIC_CRITIC_AND_GRADIENT_STABILITY_V2_ZH.md。
固定 N,Y≤4。所有输入是规范64位Fraction；b和联合K在t=0与t=τ的两端均规范化非负，0<τ≤1。
每个critic系数 C_y,ij 与 C_y,ij+τdC_y,ij 均在[-4,0]；不要求C或dC对称。
参考只用于已经候选准入且完整封存的十个固定正例。它不是新外部输入的通用validator，不承担候选的类型/端点准入。
q、m、critics均由同一个有界仿射路径生成，不接受caller提供的梯度作为critic正确性的依据。

定义
\[
m_{y,j}(t)=\sum_x(b_x+t\,db_x)(K_{x,j,y}+t\,dK_{x,j,y})
          =m_{0,j}+t m_{1,j}+t^2m_{2,j},
\]
\[
q_y(t)=\sum_jm_{y,j}(t)=q_0+tq_1+t^2q_2,
\qquad
A_y(t)=m_y(t)^T(C_y+t\,dC_y)m_y(t)=\sum_{k=0}^{5}A_k t^k.
\]
只使用原输入卷积构造这些系数，不调用候选质量聚合、belief梯度、mass adjoint或Work。
对于q(t)>0，两矩分支贡献恰为
\[
qv=A/q,\qquad qv^2=A^2/q^3.
\]
这两个恒等式是独立商式参考的依据。

## 2. 正质量和两种支持边界

若q0>0，直接对上面的有理函数求导：
\[
F_1=A_0/q_0,\quad F_2=A_0^2/q_0^3,
\]
\[
F'_1=(A_1q_0-A_0q_1)/q_0^2,
\quad
F'_2=(2A_0A_1q_0-3A_0^2q_1)/q_0^4.
\]
A1包含显式dC项，不能沿用仅固定C的A1。

若q0=0、q1>0，可行性给m0=0，故A0=A1=0。约去真实支持阶：
\[
F_1(t)=t\frac{A_2+tA_3+t^2A_4+t^3A_5}{q_1+tq_2},
\quad
F'_1(0)=A_2/q_1,\quad F'_2(0)=A_2^2/q_1^3.
\]
dC首次出现在A3，因此首阶新生方向中没有额外dC项。

若q0=q1=0，可行性给m0=m1=0，A0..A3都为0。
允许q2>0以及A4、A5非零，但F1、F2均以t²起步，两个一阶方向为0。
若q2也为0，整条合法分支质量为0；当前固定case没有把它当另一新增调用。
这些边界不通过q=0的普通后验除法处理，也不把二阶新生误写成没有高阶信息。

## 3. 源码与旧守卫的关系

旧joint-mass V2参考完整原件保留在 source_history/joint_mass_v2/。
从标准库imports起到 polynomial_reference 前，ReferenceFailure、ReferenceDeadline、
ReferenceArithmetic、MAX_STEPS=8192、MAX_BITS=524288、5秒期限和_convolution逐字符继承。
未改异常、位宽或时钟语义；精确diff另存。

新变化仅为模块说明、增加 critic_direction 参数、六个A系数、显式遍历critic_degree=0/1，
以及返回 critic_mass_polynomial 与 fixed_critic_mass_polynomial。
先累积C的全部项，再累积dC的移位项；中间复制固定C六项tuple不执行额外有理运算。
返回固定C快照是方便检查贡献来源，不是另一次参考调用或候选重跑。
旧名字 quadratic_polynomial 不再用作新接口字段；新runner须显式使用新字段，不猜旧schema兼容。

每个(i,j,left_degree,right_degree,critic_degree)都重新做两次乘法和一次加法。
即使值为零也不跳过。没有符号自动微分、浮点、FD、根、指数函数或NDU求解。
正质量与两种支持边界的商式代码保持旧原文；只有A的生成包含dC。

## 4. 两个必要高阶手算锚点

### P08_genuine_degree_five

该例
\[
m_0(t)=\tfrac12+\tfrac14t-\tfrac18t^2,\quad
m_1(t)=\tfrac12-\tfrac14t+\tfrac18t^2,\quad q(t)=1.
\]
C全为-1，只有dC00=1/2。因此
\[
A(t)=-1+\frac t2\left(\tfrac12+\tfrac14t-\tfrac18t^2\right)^2
=-1+\tfrac18t+\tfrac18t^2-\tfrac1{32}t^3-\tfrac1{32}t^4+\tfrac1{128}t^5.
\]
完整六系数必须恰为
\[
(-1,\ 1/8,\ 1/8,\ -1/32,\ -1/32,\ 1/128).
\]
固定C快照为(-1,0,0,0,0,0)。
该唯一分支的first=-1、second=1、first_direction=1/8、second_direction=-1/4，
variance与variance_direction均0。候选的质量部分方向为0；显式critic部分分别1/8、-1/4。

### P05_second_order_birth_with_moving_critic 的 y=1

\[
m(t)=(0,t^2),\quad q(t)=t^2,\quad C(t)=(-1+t/2)\mathbf1\mathbf1^T.
\]
故
\[
A(t)=-t^4+\tfrac12t^5.
\]
A4=-1、A5=1/2必须保留；A0..A3=0。
first、second及两一阶方向都为0；这不准删除A4/A5，也不准构造普通q0后验。
固定C快照只有A4=-1。非零dC仍不进入该边界的一阶方向。

## 5. 其余固定锚点

- P01：dC全零；所有分支full A恰等于固定C快照，六阶表的A5=0。只核数学兼容，不新增旧reference或旧candidate调用。
- P02：q=1，A=-2+t/2；first=-2、second=4、方向1/2与-2，variance和方向均0。
- P04的y=1：m=(t/8,3t/8)、q=t/2；A=-t²/64-t³/8。首阶方向为-1/32、1/512；dC对该首阶贡献0。
  整个P04的mean=-1/2、second=1/4、mean_direction=15/32、second_direction=-191/512、variance_direction=49/512。
- P06：首分支q0=2^-63严格为正，不能改走新生分支；必须原样计算正质量商式。
- P09：dC反对称且后验固定，pᵀdCp=0；A=(-2,0,0,0,0,0)，两方向0。不能要求dC对称而拒绝这个合法例。
- P10：L=2^64-1，τ=1/L；C=-2+tL的端点为-1。A=(-2,L,0,0,0,0)，方向L和-4L。输入方向是合法64位整数，结果允许超过64位。

这些是纸面值，不是已观察结果。完整10P/22R原fixture没有修改、扩展或调参。

## 6. 精确参考操作账本

一次_convolution((b,db),(K,dK))执行4乘4加，再累加3个系数，总11步；每分支共11N²。
q的三个系数各求N项和，共3N步。
A的双critic系数×3×3质量系数×N²，每项2乘1加，共54N²。
所以生成多项式共65N²+3N步。正质量商式17步；首阶新生5步；零一阶质量0步。
最终四个全分支求和与variance两式为4Y+5步。
因此若p个正质量、f个首阶新生、z个零一阶质量，p+f+z=Y，
\[
W=Y(65N^2+3N)+17p+5f+4Y+5.
\]

| 正例 | N | Y | p/f/z | 参考步数 |
|---|---:|---:|---:|---:|
| P01 |4|4|4/0/0|4297|
| P02 |1|1|1/0/0|94|
| P03 |2|1|1/0/0|292|
| P04 |2|2|1/1/0|567|
| P05 |2|2|1/0/1|562|
| P06 |1|2|2/0/0|183|
| P07 |4|4|4/0/0|4297|
| P08 |2|1|1/0/0|292|
| P09 |2|1|1/0/0|292|
| P10 |1|1|1/0/0|94|

合计10次参考10970步；19个分支，17正质量、1首阶新生、1零一阶质量。
按运算种类独立展开可得：
add=25N²Y+3NY+4Y；mul=40N²Y+11p+3f+3；div=4p+2f；sub=2p+2。
全10例共add4226、mul6620、div70、sub54。满形状add1664、mul2607、div16、sub10，共4297<8192。
整数索引、比较分支、容器、常量Fraction构造和宿主保存不被伪称为这些有理算术步，但全wall仍应计入最终RUN。

候选满形状准入1575步可从已读contract独立数出：
最初shape/id/cube/radius99，belief/db20，K/dK320，C/dC320，
belief两个归一条件12，kernel两类行和144，belief endpoint20，kernel endpoint320，critic endpoint320。
分支330和末段39来自ROOT声明的candidate源码推导，本作者未读core复核它们；总2934是纸面预期，非实测。
R21的2100预算预期在第二分支拒绝：attempt2101、仅第1分支完成，仍待实际原件确认。

## 7. 有界精确表示

参考继承每个算术原语前后524288位规范Fraction帽和8192步帽，不改变候选的4096步/524288位/5秒合同。
给出保守完整表示界以说明五次扩展没有依赖无限位数：
参考共至多2N+4N²Y≤264个输入标量。令H为这些输入分母的乘积，H<2^16896。
每个m/q系数分母整除H，每个A系数分母整除H³，A的乘积相应最多H⁶。
正质量商式的最坏分母整除H⁷乘q0规范分子的四次方；首阶新生由q1规范分子替代，取同一保守形式即可。

每个被除的正q0或q1至少1/H。用输入方向绝对值<2^64，可取所有q系数绝对值<2^133。
各被除q的规范分子t_y<2^17029。跨至多4分支的共同分母
\[
D_*=H^7\prod_{\text{正质量或首阶新生 }y}t_y^4<2^{390736}
\]
覆盖所有参考中间结果和总值。mean的分母只需H³Πt_y，mean_direction只需H⁴Πt_y²，
所以variance及其方向的乘积也分别被H⁶Πt_y³和H⁷Πt_y⁴覆盖，不把整套D_*再平方。

m系数绝对值可取<2^130，A系数<2^333；商式分子、最多四次逆q和全局汇总可统一保守限制在2^69000以内。
因此所有保存的规范分子/分母不超过459736位，低于524288位。
这是宽松的数学表示界，不是实际最大位数、RSS或CPU时间。
原语内部交叉乘积/gcd和宿主输出仍需外层资源；参考的5秒轮询不能抢占单个大整数原语。
实际固定十例的输出编码与文件帽由最终runner单独绑定；不得直接照搬uniformization的18432位wire或joint26的4096位wire。

## 8. 实际语义边界

本模块不计算NDU根，不接受或更新critic，不运行HCSN，不改变物理law，不提供校准或真实效用改善声明。
它只验证给定合法b/K/C仿射路径的有限联合质量两矩和一阶方向。
提高预测critic分数不是改进真实输出；未知估计误差和全费用仍为null，execution_authority保持DENY_ALL。
32候选原件必须先封存，之后只做十个既定正例参考，不对22拒绝执行参考。
错误、预算与deadline信息全部保留；参考失败不能触发换case、提高帽或新增调用。
