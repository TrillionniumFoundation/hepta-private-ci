# 冻结 R377 联合核的一阶段全 simplex 顶点定理

状态：SOURCE_ONLY。没有执行新的风险、isqrt、H inverse、native、模型、训练或优化菜单。原17件科学源、实际原件与全部旧结论保持不改。

## A0. 精确模型及来源

只讨论原 finite_fixture.py 的同一模型：四模态、每模态进展0/1、budget≤2、remaining≤2；两个每步 fresh latent h=0,1，权重(1/3,2/3)。a∈Δ4 同时改变所有未完成模态的条件 Bernoulli 成功率，不是随机只选一个模态。给定 h，各 bits 条件独立，成功率为 base_hi+rate_hi a_i；不能省略 base，也不能改成无条件独立。

原 profile 为 β=1/4、δ=1、γ=1、reward=−1/64，
H(u)=2u+(1/4)logcosh u。共同 continuation 盒为[−1,0]，费用最大27/256，故净 payoff span D≤283/256；βD=283/1024<1，原 F0 与单调扩展 barF 在全盒相等。本稿没有更改目标。

本轮完整只读的源码：
- finite_joint_kernel.py：8457 B／SHA256 408331a9832a32a9c5a64d8e95ce845cf8b0aec89554208aa2624f808f4a268e，blob b72904409c2f45249db4cbadf29488a1955721ce；
- finite_fixture.py：3033 B／7d8aa68f87e4783ec1b1295b49dfe6ed0798152da39f84d97ce69c3a5f6c456b，blob a7e1a1250fc3f94fc8024d0d0e18a3cff7a8d54d；
- finite_backup.py：11670 B／cf361d0c307f092fc5a9d9d3e3d5167c1e69faefd77340c1c628bdca567e5633。

atom 的 next state、物理 charge=1、同情景费用及完成 bit 恒0均来自上述原文；费用在风险内，reward 在风险后、H 逆前。H 只使用严格递增来传递动作排序。

## A1. 一次继续后必 STOP 的完整 payoff

这类状态包括 remaining=1，或当前冻结状态中的 budget=1、remaining>0。下一层必直接 STOP，不把 STOP 再送进 H。

设 I 为未完成模态集合，m=|I|，编号 i=0,1,2,3。定义

\[
 g_i=(31-i)/128,\qquad f_{hi}=(1+(i+h)\bmod3)/256 .
\]

原终端直接值为 −missing/4。对共同事件 (h,B)，精确净 payoff 是

\[
 Y_{h,B}(a)=-m/4-(1+h)/128-f_h\cdot a+\sum_{i\in I}g_iB_i. \tag{A1}
\]

完成 bit 恒0；未完成 bit 的成功率为 b_hi+r_hi a_i。完整原表给

\[
 r_{hi}\ge1/6,\quad |r_{0i}-r_{1i}|\le1/12,\quad
 7/32\le g_i<1/4,\quad |f_{0i}-f_{1i}|\le1/128. \tag{A2}
\]

各未完成 bit 在整个 simplex 上严格处于(0,1)，因此有效支撑固定。原条件独立性与 affine fee 都是下面方差公式的必要前件。

## A2. 风险的一阶完整变分

令 μ=E_pY，v=Var_pY，ψ=sqrt(1+v)。对固定 law 的 payoff 导数为 q_i=p_i w(Y_i)，其中

\[
 w(y)=1-\beta(y-\mu)/\psi,\quad E_pw=1,\quad
 w(y)\ge1-\beta D=741/1024>1/2. \tag{A3}
\]

这条界覆盖整个共同 payoff box，也覆盖同一对原子之间的线段；不是只检查两个端点。

对名义概率的归一化切向 dp（Σdp=0），可取

\[
 b(y)=y-\frac{\beta}{2\psi}(y-\mu)^2,\qquad b'(y)=w(y),
\]
\[
 dF_0=\sum_i p_iw(Y_i)\,dY_i+\sum_i b(Y_i)\,dp_i. \tag{A4}
\]

μ、ψ 在这个切向代表中固定于当前点。费用的 action derivative 和生成 law 的 derivative 两项都保留，不把 critic AD 充作 law credit。

## A3. 完成坐标的严格剔除

j 已完成、i 未完成时，考虑合法线段 a+t(e_i−e_j)，0≤t≤a_j。完成 j 不影响 law；i 的成功率以 r_hi 增加。固定 h 和其他 bits，成功／失败 payoff 相差 g_i。由 A3，

\[
 b(Y_1)-b(Y_0)=\int_{Y_0}^{Y_0+g_i}w(y)\,dy\ge g_i/2 .
\]

law credit 至少 Σ_h w_h r_hi g_i/2≥7/384。费用变化为 −(f_hi−f_hj)，其 q 加权影响至少 −max_h(f_hi−f_hj)≥−1/128。因此

\[
 \boxed{\frac{dF_0}{dt}\ge7/384-1/128=1/96>0.} \tag{A5}
\]

所有点都在合法 simplex 和同一个全 payoff 盒内；边界使用单侧导数或线段积分。将完成资源依次移向一个未完成坐标严格提高 continue 的 risk RHS，固定 reward 不改变排序，H 严格递增也不改变排序。

## A4. 未完成 face 上的严格交换凸性

将完成坐标全部置0。给定 h，conditional mean 对 a 仿射，conditional variance 为 Σ_{i∈I}g_i²u_hi(1−u_hi)。设

\[
 k_{hi}=g_ir_{hi}-f_{hi},\qquad D_i=\sum_hw_hg_i^2r_{hi}^2 .
\]

对两个未完成坐标的方向 d=e_i−e_j，全方差公式给

\[
 \mu''=0,\qquad
 v''=-2(D_i+D_j)+2\operatorname{Var}_h(k_{hi}-k_{hj}). \tag{A6}
\]

后项是 shared latent 带来的均值方差，不能忽略。由 A2，

\[
 D_i,D_j\ge(7/32)^2(1/6)^2=49/36864,\qquad
 |k_{0i}-k_{1i}|\le1/48+1/128=11/384<1/32.
\]

二元 latent 的权重积为2/9，故

\[
 \operatorname{Var}_h(k_{hi}-k_{hj})
 =\tfrac29\{(k_{0i}-k_{1i})-(k_{0j}-k_{1j})\}^2
 \le\tfrac29(1/16)^2=1/1152,
\]
\[
 \boxed{v''\le-4(49/36864)+2/1152=-11/3072<0.} \tag{A7}
\]

这个界覆盖整条交换段和全部未完成 face。于是

\[
 F_0''=\mu''-\frac{\beta v''}{2\psi}
           +\frac{\beta(v')^2}{4\psi^3}>0. \tag{A8}
\]

## A5. 有限 pipage 与全局结论

固定其他坐标，将一对正的未完成坐标沿交换段推到某一端点；交换凸性保证至少一个端点值不低于原值。端点至少消去一个正坐标。反复至只剩一个未完成正坐标，便得到一个 simplex 顶点。A3 已排除了完成坐标上的最优资源。

因此这些一阶段状态的全连续 simplex 最优 continue 必在未完成顶点；再与直接 STOP 比较即可。这里没有声称全四维 Hessian 半正定，也没有把凹的 H 逆当作保留凸组合的依据；只使用其严格递增。

I为空时直接 STOP=0，而费用非负、reward严格负使 continue<0，所以 STOP 全局最优。remaining=0 或 budget=0 的强制 STOP 直接成立。

结论：原 N=1 四顶点 GRID 在 remaining=1 或 budget=1 的全部冻结状态上，实际已经覆盖连续动作最优；原 grid_value 区间可以提升为真正 V1 的严格区间，无需新增 risk／H 求值。区间严格性承接原已审风险／H实现及保存资格，不是由一个字符串本身推出。

## A6. 仍未被本定理覆盖的第二层

budget=2、remaining=2 的15个非完成状态，其 continuation 是已闭合的 V1(progress+B)，通常不再对 bits 加性。不能把 A6 的 μ''=0 或 A7 直接移用到这些状态，也不能用静态强凹 portfolio 求解器替代受控 law。

后继将把原 V1 保存区间当作未知真值常数的严格范围，构造完整 μ(a)、v(a) 多项式，在整个 simplex／对应 face 核一阶交换与二阶交换条件；禁止把区间中点当真值。若后继未通过，保留 UNRESOLVED，不冒称内部改进或角点最优。

## A7. 原实际输入与范围

只读原 ZIP 3,195,335 B／SHA256 31dd75122aa7452fab40ad2434846f158f960f71d6c17e2bbb1d8efd7a70f3b0；ROWS 为2,558,691 B／3ac30e98f6cf29b20a8b1c6e7f9cadb3b8ad73feb42d4e4e6f17482fb8cfd22d；RESULT 为16,879 B／3e7564322c5ceffdd854ef4d3123d81da2c24381e0c85f856eea4e88424f495f。解析原 STATE 是保存数据读取，不是新模型／风险计算。

原初始 b=2,n=2 的 interval 为 [−877443123/4294967296,−54840195/268435456]。若后继完整闭合该节点的顶点全局性，旧策略的 global gap 才可转为3/4294967296；目前仍为条件结论。原 upper=0 和宽 gap 原记录保持原字。

独立窄纸面意见：conditional_owner_r376 核同1/96与−11/3072算术及 pipage 逻辑，并要求显式条件独立、affine fee、整段值盒／可行性；已在 A0–A4 写明。该窄审没有读取源码或执行计算，不等于完整后继数值资格。

本定理不包含真实 encoder／decoder 的人口误差、硬件成本、全 NN 最优或 flat episode 风险等价；新增科学执行计数0。
