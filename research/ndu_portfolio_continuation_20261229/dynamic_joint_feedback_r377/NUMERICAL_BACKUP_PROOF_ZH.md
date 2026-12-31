# 有理 H 包围与有限 Bellman 区间递推证明

状态：SOURCE_ONLY。以下是新 interval_h.py / finite_backup.py 的实现证明，不是运行回执。主证明中的概率/控制定理仍以 DYNAMIC_JOINT_FEEDBACK_ZH.md 为准。

## N1. 严格 logcosh 包围

对 |x|<=8，令 x2=x^2。cosh 正项级数在已累加到 t_n=x^(2n)/(2n)! 时，下一项为
t_(n+1)=t_n*x2/((2n+1)(2n+2))。
其后的比率均不超过 r=x2/((2n+3)(2n+4))。只在 r<1 时使用
0<=cosh(x)−sum_(j<=n)t_j<=t_(n+1)/(1−r)。
源 _cosh 正是先检查该完整尾界，再决定是否加入下一项；不能把首个漏项单独当成整个尾部。

对 1<=y<=2，t=(y−1)/(y+1)∈[0,1/3]，
log y=2 sum_(j>=0) t^(2j+1)/(2j+1)。
累加到 j=n 后，余项不超过
2*t^(2n+3)/((2n+3)(1−t^2))。
_log_unit 的所有量均为 Fraction；0 项和 y=1 精确处理。对一般 y>=1，先做有限次除 2 得 y=2^k*z、1<=z<2，再分别包围 log z 和 k log 2；把目标误差按 k+1 分配，保证总宽度不超过所请求容差。

logcosh_interval 对 cosh 两端分别施加 log 的单调性。cosh>=1，log 在该域的斜率不超过 1；cosh 区间宽和两端 log 误差各取至多请求容差的 1/4，总宽不超过 3/4 容差。再与 0<=logcosh x<=|x| 相交，仍包围真值。这里没有 libm 或浮点 sqrt 近似。

MAX_SERIES、MAX_RANGE_HALVINGS、MAX_BITS 是独立失败门。数学式并不声称任意极端合法参数都能在这些预算内完成；任何耗尽均抛错，保留当前计数，不交付一个伪收敛值。

## N2. H 与非正逆区间

设 a=1+delta*rho，b=delta*lambda>=0，m=a−b>0。则全实轴 H'(u)=a+b*tanh u>=m。对 u<=0，
a*u<=H(u)<=m*u。
给非正 RHS 区间 [l,h]，全部 H^{-1}(r) 都落在
[l/m,h/a]。
初始端点若超出实现域 |u|<=8，源拒绝，而不外推未资格的 logcosh 计算。

在 mid 得严格 H(mid)∈[L,U]。若 U<l，所有根严格在 mid 右侧；若 L>h，所有根在左侧。否则利用斜率下界得到新的安全交集：

\[
lo_{\rm new}=\max\{lo,\;mid-\max(0,U-l)/m\},
\quad
hi_{\rm new}=\min\{hi,\;mid+\max(0,h-L)/m\}.
\]

这个式子使用真实点值的包围，不能用浮点 H(mid) 冒充真值。重叠分支的新宽至多 (h−l+U−L)/m。源令点值宽<=m*tol/4，因此一次重叠收缩已达到总目标宽 (h−l)/m+tol。非重叠分支至少二分。每次检查交集非空；固定 MAX_INVERSE_STEPS 耗尽仍是失败。

lambda=0 时 H 是严格线性，直接除以 a，零次级数和逆迭代。H(0)=0 精确处理。计数区分 inverse_started/completed，不把失败中发生的工作抹掉。

## N3. 外向 dyadic 舍入与风险包围

对区间 [lo,hi]，dyadic_outer 使用
floor(2^b lo)/2^b 和 ceil(2^b hi)/2^b；
有符号整数整除实现负数方向，不向内截断。每个端点都仍为严格包围，损失宽度至多 2/2^b。

固定 law 下，\bar F 的单调性、常数保持给
min Y<=\bar F(Y)<=max Y。
故可把已审 simplex_reference.py 的 radical 区间与 [min Y,max Y] 相交。若 continuation 逐事件 Vlo<=Vtrue<=Vhi，则先对完整同一 P 分别计算 Fbar(gamma*Vlo−C) 与 Fbar(gamma*Vhi−C)，给真实阶段值上下界。这两次风险求值都必须保存，不能用一次中点加未经证明的误差。

风险后再加固定 delta*reward。源码在 H 前向外 dyadic 舍入，并可与 [−mB,0] 相交，因为
Y>=−gamma B−Cmax，
Fbar(Y)>=min Y，
且 (m−gamma)B>=Cmax−delta*reward。
所以真实 RHS>=−gamma B−Cmax+delta*reward>=−mB。
此 lower clipping 用的是已验证的完整费用与不变盒不等式，不是仅凭 H^{-1}(RHS)∈[−B,0] 猜出 RHS>=−mB。

H 逆区间再向外舍入，并与已证明的真实值域 [−B,0] 相交。所有交集为空都触发失败。

## N4. 网格最优与已选策略必须分开

按 remaining 从 0 到 H 排序，任何原子都严格转移到 remaining−1，因此两个值表均非循环。

归纳假设后继 grid_bounds 包围同一冻结网格的精确最优值。每动作完整风险/H 包围及直接 STOP 分别成立，取所有动作下界最大值、上界最大值便仍包围该网格的精确 Bellman max。

实现按最大动作下界选择一条确定反馈策略，但该动作当时使用的是最优后继包围，不能直接当成该策略后继价值。代码因此另从 policy_bounds 对选定动作做一次完整 backup。对 STOP 取 g；对继续，归纳保持包围这条真实选定策略的递归值。两套 raw 输入与风险输出分开记录。

在所有动作/全部 W 盒上，由主证明的 TV 与费用界得统一 L_Q，再对 simplex 完整网格使用覆盖半径。有限时钟误差递推 E_0=0，E_n=a_cover+(gamma/m)E_(n−1)。因此
V_continuous^*(s)<=min(0,U_grid(s)+E_n)，
V_pi(s)>=L_pi(s)。
二者相减即代码输出的完整模型内部 policy-gap 上界。这里不使用静态六例的凹性、参数 Hessian 或只在当前选中动作上成立的误差。

## N5. 固定菜单的手工前件

两组 latent 权重为 (1/3,2/3)。概率 base 与 base+rate 全部在 [0,1]。条件 Bernoulli 的共享-uniform coupling 给
TV(P_a,P_b)<=max_m sum_h w_h|rate_hm|*||a−b||_1。
四列的常数分别是 5/18、11/36、8/45、17/90，所以 L_P=11/36。

fee 的最大事件基础项为 12/128，最大动作系数为 3/256；同一 h=1、四个成功位皆 1 及相应 simplex 顶点同时实现最大值，因此 Cmax=27/256，L_C=3/256。所有基础费用及动作系数非负。物理 charge 恒为整数 1；可继续仅在 budget>=1 且 remaining>0，下一状态不越界。

m=7/4、gamma=1、B=1；Cmax−delta*reward=27/256+1/64=31/256，而 (m−gamma)B=3/4，公共盒条件成立。STOP=−未完成模态数/4 位于 [−1,0]。全盒 beta*D=283/1024<1 另保证本菜单全部阶段与原 F_0 相等，见实现合同 I6。

上述是源定义上的精确代数推导，不是已发生的模型或求根实验。特别是所有真实 encoder、真实 joint decoder、reset、硬件费用项仍保留未闭合状态。

## N6. 独立纸面审阅的范围

repository_audit_v3 对 N2 的初始区间和 max/min 交集更新、以及目标同一性附注的嵌套反例作过独立纸面窄核，确认所列方向和代数，并要求 tol>0、每次区间非空和预算耗尽失败。该同行没有读取本轮完整源码或执行 H/风险，不能把这条意见扩大为程序资格。Root 已全文审阅的仍是此前主证明 F0–F10；本新实现须再由 Root 完整复核。
