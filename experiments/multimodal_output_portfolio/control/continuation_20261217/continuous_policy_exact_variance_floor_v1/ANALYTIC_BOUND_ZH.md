# 同一原始可行域上的方差扣减：无需新增 LP 的严格上界

状态：推导及固定菜单准备。没有运行这 1920 个方差案例，没有调用 LP、R、模型或 inverse。已有事实为已正常完成的 K16 切线证书上界约 0.6442542103922975、原 v3 下界约 0.6269311477944751，二者的已证差距上限约 0.017323062597822386。以下扣减尚待 ROOT 对新的精确菜单正常执行及验收，不能预报数值。

## 1. 固定同一个 P，而不是换成更小的类

P 是原 coupled matrix 的 360 个非负 occupancy 变量、232 条 E、2112 条 F 所定义的可行域。原 32 个质量门、ratio21、alias、feature alias、shared root Lipschitz 全部保持。本文不加入训练用 δ、γ、P15，也不改变 public groups、叶收益、context 权重或三个 profile。

每个 context 有根节点和八个物理 child。根动作 occupancy u_{c,a} 满足 sum_a u_{c,a}=1、u_{c,a}>=1/16。物理 child n 的 reach 为 r_{c,n}=u_{c,floor((n-1)/2)}/2，因此 r_{c,n}>=1/32。五个 child 动作 occupancy 的和是 r_{c,n}；原 minmass 和 ratio21 允许归一为

q_{c,n,a}=u_{c,n,a}/r_{c,n},
p_{c,n,a}=(16q_{c,n,a}-1)/11,
sum_a p_{c,n,a}=1, p_i<=21p_j.

这使用的是整个 P 上已经存在的必要条件，不以真实共享头子集代替 P。原真实共享策略 q=(1+11softmax(1.5tanh(pre)))/16 的 latent p 满足 p_i/p_j<exp(3)<21，故原 exact-real box4 共享类被 P 覆盖。Hamilton16 执行类不自动被覆盖。

## 2. 恰好 1920 个有理案例

对 R=21、五动作多面体 P21，每一个非空真子集 H 都给出一个顶点：

p^H_a = (21 if a in H else 1)/(5+20|H|).

共有 2^5-2=30 个。此前独立证明：ratio 都严格时是相对内点；有活跃 ratio 时只连接最大与最小坐标；若存在中间坐标，活跃面仍有自由度；没有中间坐标时上述两级分组和归一化唯一确定该点。故没有漏掉其他顶点。

每个物理 child 固定九叶：STOP 一叶，四 refine 动作各两叶，各自 chance 为 1/2。其 payoff φ 使用原 Q32 有理值，不重新运行 encoder 或模型。设 A_{n,a}=E[φ|n,a]，B_{n,a}=E[φ²|n,a]。条件方差

V_n(q)=sum_a q_a B_{n,a}-(sum_a q_a A_{n,a})²

对 q 是凹函数。因 q 对 p 仿射，凹函数在紧多面体上的最小值可由至少一个顶点取得。因此

ν_n=min_{H=1,...,30} V_n((1+11p^H)/16)

是依据原局部 minmass/ratio21 所能给出的准确方差下界。程序菜单固定为 8 contexts × 8 physical children × 30 masks = 1920。所有比较是有理比较，保存全部 30 个值和所有并列 argmin，不使用 float 选择。

每个案例同时以二阶矩减均值平方与九叶中心平方和计算，并要求逐字有理相等。因为所有顶点下九叶概率都正，ν_n>0 当且仅当该节点九叶的 φ 不全相同；常数节点允许 ν_n=0，不擅自人为截断成正数。

## 3. 同一个 P 上逐点比较两个连续目标

本节仅使用原 implicit profile：α=1/4，a=9/8，b=1/64，h(y)=ay+by³，g=h^{-1}。g 在非负轴递增；在输入 [0,1] 上，输出也在 [0,1]，且

g'(m)=1/(a+3b g(m)²)>=1/(a+3b)=64/75=:d.

对每个原 public group G，设
W_G=sum_{n in G} r_n，
S_G 为其 payoff 的未归一总一阶矩，
L_G=sum_{n in G} r_n ν_n。

全方差公式给出 W_G Var_G(φ)>=L_G。因为 φ∈[0,1]，还有 0<=L_G<=W_G Var_G(φ)<=S_G<=W_G。故 m_G^0=S_G/W_G 与 m_G^ν=(S_G-αL_G)/W_G 均在 [0,1]。定义

y_G^0=g(m_G^0), y_G^ν=g(m_G^ν),
V_c^0(u)=g(u_STOP φ_STOP+sum_G W_G y_G^0),
V_c^ν(u)=g(u_STOP φ_STOP+sum_G W_G y_G^ν),
V^0(u)=(1/8)sum_c V_c^0(u), V^ν(u)=(1/8)sum_c V_c^ν(u).

这两个函数在整个同一个 P 上都有定义。两者根输入也在 [0,1]，因为 STOP 与各 group 权重非负且总和一、φ_STOP 与 y 都在 [0,1]。

由微积分中值积分形式，逐 group 有 W_G(y_G^0-y_G^ν)>=d α L_G。再应用一次根 g 的导数下界，逐点有

V^0(u)-V^ν(u)>=(αd²/8)sum_{c,n} r_{c,n}ν_{c,n}
              >=(αd²/256)sum_{c,n}ν_{c,n}
              =(4/5625)sum_{64 n}ν_n=:D.

这不是在单一局部候选上作比较，也没有比较不同可行域。D 是全 P 上统一有效的常数。于是

sup_{u∈P} V^ν(u) <= sup_{u∈P} V^0(u)-D.

不要求两个 supremum 的最优 u 相同；逐点差的统一下界正是交换到 supremum 时所需的条件。

## 4. 原递归 NDU 被 V^ν 覆盖

原内层递归有 h(Y_G)=E_Gφ-α Var_Gφ。L_G/W_G<=Var_Gφ，且 g 递增，故 Y_G<=y_G^ν。原根递归再扣除其非负方差；去掉根方差并把每个 child 值替换为更大的 y_G^ν 只会增大根值。因此对每个可实现原策略，

J_original <= V^ν(u).

此处没有把 aux z 当成真实 continuation，也没有以单一候选值为全类 root 方差下界。原根方差和超出 ν 的内层方差仍未被完整利用。

## 5. 从已证 B0 直接扣 D，不添加网格误差

已正常完成的 K16 证书不是只覆盖原 NDU。对任意 u∈P，取 z_G=W_G g(S_G/W_G)、U_c=V_c^0(u)：凹 inverse 的每条切线都在函数图像上方，故这些 z、U 满足所有 inner/root cuts。原 flow 给 0<=u<=1，而 0<=z_G<=W_G<=1、0<=U_c<=1，故全部 424 条单位上界也满足。原 E/F 没有改变，LP 目标恰为 V^0(u)。因此整个同一 P 上的 V^0 都被该 LP 覆盖，其精确修复后的原始 dual 上界 B0 满足 sup_P V^0<=B0。必须读取实际 CERT 的原始 B0，并核对其正常链和独立 checker；不能随意把任何只覆盖原 NDU 的历史界称为 B0。

因此可得新的严格上界

J_original^* <= B0-D.

这里不需要新增 LP、不需要求 g、不需要新增 R，也不需要在 B0-D 上加 17/221184。B0 本来已覆盖切线松弛及其求解器/对偶修复余量；原切线网格误差不在此推导中额外出现。

本次实际 B0 小于旧 Jensen 界，因此既有 selected implicit 上界恰为 B0。新程序仍须精确核对此点，且保存全部历史上界。若 D>0，则严格改善 B0；若 D=0，则如实报告零改善。不能把这个解析扣减称为新的 LP 成功。

## 6. 同一菜单同时准备内层 cut，暂不求解

对 t=j/16，j=0,...,16，D_t=a+3bt²，C_t=2bt³。严格有效的新内层 cut 为

D_t z_G <= S_G-αL_G+C_t W_G.

新菜单准备并保存 56×17=952 条加强 inner cut，与既有 1088 条切线中的准确行号一一对应。其减项只能是按物理节点 reach 汇总的 αL_G；136 条根 cut 不动，424 列、232E、2112 原 F、424 单位上界行不动。以后若执行新的 LP，必须另给冻结合同与一次求解预算。

程序在本次没有求解 LP，也不承诺新数值 solver 一定比解析 B0-D 更强。17/221184 仍只表示固定 K16 对相应 variance-aware 理想外松弛的网格误差，不能用它充当原问题剩余 gap。

## 7. 验收与已知局限

本次只新增 1920 个 finite exact variance 案例、64 个 floor、56 个 group 线性 floor、952 条静态 cut 和一次有理 B0-D 联接。原三个 profile、三个真实共享 lower 选择和全部九个 gap 条目都保留；mean/MV 的既有上界不由 implicit 证书替代。下界区间来自已正常核验的原件，本次不重新求 R。

对每个候选，optimality gap 仍只写 [0, U-lo]；U-[lo,hi] 是上界与该候选真实值之差的包围，不是严格正的最优差距下界。

没有证明原 box4 共享类的 global optimum，没有证明模型部署闭合，没有覆盖 Hamilton16 执行类。固定 1920 菜单不消除节点局部下界的松弛、public between-node variance 的遗漏、根 variance 的遗漏以及 occupancy 对共享表示的外松弛。
