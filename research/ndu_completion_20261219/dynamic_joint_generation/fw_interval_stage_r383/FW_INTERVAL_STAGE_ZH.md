# 严格区间接入真实同事件 portfolio 的有限 FW gap

状态：SOURCE_ONLY；没有模型、risk、H、provider或新样例执行。
本稿接 Root 已审的阶段凹优化命题，新增完整区间梯度、有限停止条件
和递归误差接口；不重新把旧六例当作新实验，不填未知joint输入。

## F0 问题必须先固定

同一个有限事件 i=1,...,n，固定p_i>=0、sum p=1。
零名义质量可删去。本实现要求正支撑，不能在执行中把零项改为小正数。
X_ij是同事件下第j项输出的质量/收益，c_i是同事件随机费用。
alpha属于固定d-simplex，真正同时持有组合：
Y_i(alpha)=sum_j X_ij alpha_j-c_i。
这里alpha不重新抽取一个模态，也不改变p、X、c或next-state kernel。
随机费用若对alpha仿射，可以先按真实同事件系数吸收到X中。

另有确定共同费用C(alpha)，假设凸且可微，梯度L_C-Lipschitz。
它可以写在原F外，因为原F现金平移等变；
不能据此把随机c只减一个均值。
固定beta>=0、delta>0和共同rate r：
f(alpha)=mu(alpha)-beta*delta*(sqrt(1+Var(Y(alpha))/delta)-1)-C(alpha)。

采用固定递增H；所有alpha（含最优值）的f(alpha)+r均在同一逆域，
H'>=m>0在连接它们的全部根区间有效，
V(alpha)=H^{-1}(f(alpha)+r)。
H和r不随alpha变化。这正是本稿阶段控制的量词。
decoder/law/encoder参数变化、状态转换随alpha变化、移动约束均另论。

## F1 凹性和可计算光滑上界

在L2(p)中记中心化矩阵Z的列为X_j-E X_j，
e=c-E c，w=Z alpha-e，psi=sqrt(1+||w||_p^2/delta)。
则
g_j=E X_j-beta*<w,Z_j>_p/psi-partial_j C，
即用cov(Y,X_j)，随机费用的相关项完整保留。

风险部分的负Hessian为
beta Z^T_p [I/psi-(w tensor_p w)/(delta*psi^3)] Z。
中括号沿w方向特征值1/psi^3、正交方向1/psi，
因此半正定且不超过I。于是f凹，
若C是C2，||Hessian f||_op<=L=beta*||Z||_op^2+L_C
                <=beta*sum_j Var_p(X_j)+L_C。
一般C1,1费用不声称经典Hessian处处存在；直接相加梯度Lipschitz界得到同一L。
只要C满足所述全simplex光滑条件，该有理数上界不需要求特征值。
它保留原delta参数化；不是把risk误写成sqrt(delta^2+v)。

beta=0仍凹，风险项梯度/曲率为0。若C的曲率也为0，
f仿射；无需除零的二次步长公式。
若C强凸，则f强凹并有唯一alpha最优；
没有强凸时可能多解，本文只给值gap。

## F2 H不用凹也可传全局阶段gap

固定H递增，argmax V=argmax f。
对当前可行alpha，凹性给
f* - f(alpha)<=G(alpha)
 =max_{s in simplex} g·(s-alpha)
 =max_j g_j-sum_j alpha_j g_j。
H^{-1}在相关域上1/m-Lipschitz，故
V* - V(alpha)<=G(alpha)/m。

不能把这一步解释成H^{-1} o f仍然凹。
本算法优化f，最终使用H的排序和斜率传递严格误差。
同样，若把整个episode真实目标换了，该传递不再自动成立。

## F3 不依赖相同事件独立性的严格矩/梯度区间

假设已取得同一个真X、c的逐项闭区间，不要求各项误差独立。
alpha非负，使每个Y的线性区间直接包围真值。
区间乘法保留最小/最大四个端点积；平方包含0时下界为0。

先包围mu=E Y、s2=E Y^2、v=s2-mu^2，
再与[0,span(full Y box)^2/4]相交。
此处完整box含全部事件与所有输入端点。
分别包围a_j=E X_j、b_j=E[Y X_j]-mu*a_j。
由于目标是同一个X/c，区间依赖可能使带变宽，却不会漏掉真值。

严格外部sqrt带[lpsi,upsi]须满足
1<=lpsi<=upsi，
lpsi^2<=1+v_lower/delta，
upsi^2>=1+v_upper/delta。
这两个有理平方关系可独立核验，无须相信float sqrt。
得到1/psi属于[1/upsi,1/lpsi]，从而
g_j属于a_j-beta*b_j*[1/upsi,1/lpsi]-C'_j的区间。

本附源码只验证并消费该sqrt带，不执行新sqrt或H。
原严格H/风险模块可提供端点包围，或者使用已保存并核过的平方关系。
所有输入必须来自同一条件、同一参数/状态、同一alpha和同一费用合同；
不能把不同点的covariance、梯度或scalar带拼成一个可用记录。

## F4 梯度盒下更紧的FW上界

若g_j属于[l_j,u_j]，因为e_j-alpha的第j坐标非负，
其余坐标非正，得到
U_j=(1-alpha_j)u_j-sum_{k!=j}alpha_k l_k，
L_j=(1-alpha_j)l_j-sum_{k!=j}alpha_k u_k。
于是
0<=G(alpha)<=Gamma=max_j U_j。
这个界比常见max u_j-alpha·l不更大；
它没有把同一个g_j既取上界又取下界，尤其在simplex顶点更准确。

停止条件Gamma<=m*epsilon直接给真阶段V-regret<=epsilon。
若sqrt/输入区间太宽导致Gamma未达标，应报告未决并按预定预算细化，
不能把真实梯度的midpoint gap代替Gamma。

## F5 有限可行改进与近似LMO

取j为l_j最大的固定顺序索引，则
max_k g_k-g_j<=eta=max_k u_k-l_j。
这是线性oracle误差界，不是整个目标gap。

令d=e_j-alpha。若L_j>0且L>0，
gamma=min(1,L_j/(L*||d||^2))给
f(alpha+gamma d)-f(alpha)
 >=gamma L_j-(L/2)gamma^2||d||^2>0。
L=0且L_j>0时gamma=1。
若L_j<=0但Gamma仍大，不等于当前已最优：区间可能过宽；
返回REFINE_OR_KEEP，不伪造一个正方向。
若d=0而报告L_j>0则拒绝不一致输入。

一般实际写入差Delta只要两个端点都在同一simplex，
区间梯度给
gain_lower=sum_j min(l_j Delta_j,u_j Delta_j)
           -(L/2)||Delta||^2。
源码提供此一般形式，避免把精确提议步长偷换成binary64实际差。
实际float/grid写入必须重新核simplex和该Delta；
还可另用新f下界减旧f上界作更强或独立的严格接受门。
未执行任何参数编辑时不得填写“accepted update”。

## F5a 额外约束不能被simplex提议删除

若实际可行域K是simplex的固定非空紧凸子集，所有额外费用/质量/资源约束保留。
Gamma_simplex仍上包围G_K，因此在当前alpha确实属于K时，停止界仍保守有效；
但e_j或新simplex提议可能不在K，不得据此提交。
本源码propose_or_stop只负责simplex，显式未检查额外约束。

真正的一般FW要使用s in K的合法线性oracle，并核完整K可行性。
取梯度中点ghat与半宽e，若有严格线性上界
ell_U>=max_{s in K} ghat·s，以及
E>=max_{s in K}sum_j e_j|s_j-alpha_j|，
则G_K<=ell_U-ghat·alpha+E。
可用几何域给E或取保守simplex界，不必错误地把凸的绝对值目标当成线性目标。
F5的一般实际差下界仍适用，只要整个线段属于同一K且L在其上有效。
移动/参数依赖约束不是这个固定K合同。

## F6 真正有限迭代界及它不涵盖什么

设整个过程中是同一f，L为全域上界，simplex直径D<=sqrt(2)，
每步LMO误差<=固定eta，严格按gamma_t=2/(t+2)更新，
则Delta_t=f*-f(alpha_t)满足
Delta_{t+1}<=(1-gamma_t)Delta_t+
             (L D^2/2)gamma_t^2+gamma_t eta。
第一次gamma_0=1给Delta_1<=L D^2/2+eta，
归纳得到t>=1时
Delta_t<=2 L D^2/(t+2)+eta。
这是有限预算内可预先安排的值误差界；若要V误差epsilon，
须eta<m epsilon，可以取t>=max(1,ceil(2 L D^2/(m epsilon-eta))-2)。
它不证明最后一次Gamma已同样小；Gamma本身仍需直接区间检查。

如果采用F5的不同步长、近似投影、只接受严格端点提升、
或中间因区间不够窄而KEEP，不能直接继承本段固定gamma的迭代次数。
要么证明对应的新收敛界，要么以当前Gamma为停止依据并明确预算耗尽未决。
没有扩大到非凸神经参数训练的全局优化。

## F7 接入完整DAG，不把alpha·V当作真实状态

仅当某风险节点的实际控制语义确实是同一事件下的线性组合，
且该层未来X/c在当前优化中固定，F1--F6才适用。
若真实next-state由alpha驱动，必须把完整kernel和continuation重建，
不能拿静态alpha·V作为它的替身。

在适用的有限horizon节点，整层原F共同payoff盒满足beta*span<=1。
先明确区间所含的同一个真continuation：可取下层实际执行策略V_pi，
并以它计算stage gap<=epsilon_t；或者取真正最优continuation V*，
并以它验证该已选动作的stage gap。两条合同都须事先写清。
H斜率下界m_t、真实折扣gamma_t>=0，下层策略regret<=e_{t+1}时有
e_t<=epsilon_t+(gamma_t/m_t)e_{t+1}。
例如前一合同由T V*-T_pi V_pi=(T V*-T V_pi)+(T V_pi-T_pi V_pi)推出。
若实际仅围住一个任意近似W，不能删掉两端误差；此时只能用
(gamma_t/m_t)(||V*-W||+||W-V_pi||)+epsilon_t，除非另有更紧接合。
所有epsilon_t/e_t与gamma_t/m_t须统一覆盖同层合法state/action，
仅核当前访问状态不能推全域策略regret。
外部模型/law/encoder/费用或H求解额外误差必须先进入同节点完整backup误差，
再按已证明的端到端定理加入；不能因为本稿有一个FW gap便将其置零。
STOP按原独立终值比较；共同setup另传播一次。

对于R383保存DAG，可以把已严格包围的同事件未来标量用于X/c区间，
但原R381控制本身是mask-law选择，尚未具有这个线性alpha控制接口。
本稿不把R383的deterministic oracle悄悄改成FW组合器。
与Root现有静态六例的关系是严格区间/停止接口补充，不重播六例。

## F8 必要反例：同一alpha若在改变law，FW凹gap失效

取两个payoff为0和-1，p(alpha)=(alpha,1-alpha)，
beta=1/4、delta=1、无费用，alpha属于[0,1]。
f(alpha)=alpha-1-(1/4)(sqrt(1+alpha(1-alpha))-1)。
这是按概率选一个输出，不是同时持有两个同事件输出。

在alpha=1/2处p两项严格正、共同payoff盒beta*span=1/4<=1，
f'=1，错误套凹函数FW公式得gap=1/2。
但f(1)-f(1/2)=1/2+(1/4)(sqrt(5/4)-1)>1/2。
H=2u时同样把真实value-gap低估。
所以原F在payoff上的单调性并不能修复“law随alpha变”的凹性缺口。

真实同时组合独立输出时已有严格内点a=1/2反例，
因此也不能反向把此law选择反例说成portfolio都应硬路由。

## F9 本包实现范围

fw_interval_stage.py是有限stdlib Fraction接口：
区间矩、消费外部sqrt带、严格gradient盒、Gamma、可行提议和实际差下界。
它不执行sqrt/H、不训练、不调用provider、不提供当前不存在的joint数据。
外部输入<=2048bit，所存算术结果<=8192bit，维度有限；超过门为明确失败。
分式运算的瞬时交叉积可能更大，不宣称所有机器临时整数都<=8192bit。
C的全域凸性/光滑性、共同模型身份、外部sqrt来源仍为调用合同，
不能靠一个字符串标签证明这些数学前件。
