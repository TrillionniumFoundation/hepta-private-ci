# 全局 NDU 在仿射完整收益权重中的直接规划

状态：数学稿 R2，按独立审阅明确保护域表示和有理算法输入前提；有限病例尚未执行。尚未证明当前 Pocket4 模型满足本文的完整收益前提，也未执行新求解器、模型或参数写入。

## 1. 固定完整收益 law

固定信息结构、外生情景概率、费用、期限、First-Passage/Reset和动作约束。仅编辑已识别参数块w，其他编码器、Belief及状态路径冻结。必须逐情景证明
G_s(w)=c_s+a_s^T w，
其中p_s>0、sum p_s=1不随w改变。完整费用已进入c_s、a_s；原parent锚定保护域P为凸集。

这种结构可出现在固定外生特征的线性持仓头。不能仅凭最后一层线性就推断完整收益仿射：动作反馈、财富乘数、内生Reset、未固定的费用符号、市场冲击和策略依赖概率均可能破坏它。当前raw PRICE的负Brier不是这种完整收益。

取beta>0、Delta>0，
J(w)=E G(w)-beta Delta(sqrt(1+Var(G(w))/Delta)-1)。
beta单位为收益倒数，Delta为收益平方；不在评价后重选目标参数。

## 2. 直接的全局凸规划

令mu(w)=sum p_s G_s(w)、d_s(w)=G_s(w)-mu(w)。有
J(w)=mu(w)+beta Delta-beta sqrt(Delta)
 *norm((sqrt(Delta),sqrt(p_1)d_1(w),...,sqrt(p_M)d_M(w)),2)。

向量对w仿射，范数凸，因此J凹。最大化J、w∈凸P是凸优化。若P非空紧，最优值取得；非紧时需另查存在性。

若 P 本身具有有限二阶锥表示（特别地，P 为有限线性不等式定义的多面体），整个问题等价于二阶锥规划。仅假设 P 凸时，以下风险上图为 SOC，但不能据此把任意凸 P 的完整问题称为有限 SOCP：
maximize mu(w)-beta sqrt(Delta)t+beta Delta，
subject to norm((sqrt(Delta),sqrt(p_s)d_s(w)),2)<=t，w∈P。
beta>0保证最优t等于该范数。

有理输入在求解器中使用根号系数仍需向外误差。核验给定有理w、s时可直接检查
s>=0，Delta*s^2>=Delta+sum p_s*d_s(w)^2。
等价有理系数箭头LMI是
[[s,1,d(w)^T],[1,s,0],[d(w),0,s*Delta*diag(1/p_s)]]>=0。
s>0时Schur补给s²>=1+Var/Delta；s=0由含常量1的主子矩阵排除。这是等价式，不是大规模SDP性能建议。

已审NDU双标量式对固定lambda,b有F(w,lambda,b)<=J(w)。只固定一组外参数再优化w，一般只给全局最优值的下界；不能当上界。上述锥形式直接保留J。非仿射模型仍须完整外层覆盖/Bellman误差分析。

## 3. 无约束闭式解与无界边界

记mu=E A、Sigma=Cov(A)、b=Cov(A,C)、v_c=Var(C)。假设Sigma正定，设
v_res=v_c-b^T Sigma^-1 b>=0，
q=mu^T Sigma^-1 mu。
将w平移为w_shift=w+Sigma^-1 b，方差变成v_res+w_shift^T Sigma w_shift。

若q<beta²Delta，则唯一最优为
w_star=-Sigma^-1 b
 +sqrt((Delta+v_res)/(beta²Delta-q))*Sigma^-1 mu，
J_star=E C-mu^T Sigma^-1 b+beta Delta
 -sqrt((Delta+v_res)*(beta²Delta-q))。

证明：固定风险半径时，Cauchy-Schwarz给mu^T w_shift<=sqrt(q)*sqrt(w_shift^T Sigma w_shift)，等号沿Sigma^-1 mu；再优化非负半径，严格凹性给公式。q=0取最小方差对冲点。

q>beta²Delta时目标沿该方向无界；q=beta²Delta>0时上确界是E C-mu^T Sigma^-1 b+beta Delta，但有限参数不取得。保护约束可消除无界，不能使无约束解自动成为受约束解。

Sigma半正定时，mu若在其零空间有非零分量，则有无风险均值方向；若mu属于像空间，可在像空间用伪逆并单独处理零空间。未经声明加入协方差正则后不能仍称原问题精确最优。

## 4. 单一F32参数的全局离散最优

固定其他参数，仅一个非负有限F32半字的精确值z变化，且证明完整收益G(z)=C+A*z。记m0=E C、m1=E A、v0=Var C、c=Cov(C,A)、v1=Var A，满足v0,v1>=0、c²<=v0*v1。于是
mu(z)=m0+m1*z，v(z)=v0+2c*z+v1*z²，
J(z)=m0+m1*z-beta Delta(sqrt(1+v(z)/Delta)-1)。

全部线性保护条件与预算先给闭区间，向内取F32词得到有序整数区间[lo,hi]；空集返回不可行。v1=0时c=0，J线性，按m1符号取端点；m1=0全部同值。v1>0时
J''(z)=-beta*(v1+(v1*v0-c²)/Delta)/(1+v(z)/Delta)^(3/2)<0，
故导数严格递减。

以下精确算法额外要求 p_s、c_s、a_s、beta、Delta 与保护条件系数均为可有限、精确给出的有理数；实数凹性定理本身不要求此限制。不能把未知实数或未控制误差的估计量当作 Fraction。

设h=c+v1*z、s=1+v(z)/Delta>=1。导数符号为sign(m1*sqrt(s)-beta*h)，可完全用有理比较：
- m1=0时为-sign(h)；h=0时为sign(m1)。
- m1>0、h<0时为正；m1<0、h>0时为负。
- 两者同正时，比较m1²*s-beta²*h²；两者同负时取该比较的反号。

只有先确定符号才平方，不引入错误根。该方法使用解析比较，不执行数值微分、BP或梯度训练。

若J'(lo)<=0，lo最优；若J'(hi)>=0，hi最优。其余情况二分寻找首个导数非正的F32词r。全局离散最优仅可能是r-1或r：函数在连续峰左递增、峰右递减。非负有限F32词数小于2^31，因此二分最多31次符号比较，另有端点检查。词间距不均匀不影响该论证；subnormal、+0与最大有限值必须精确解码。

相邻候选也可无浮点平方根比较。其NDU差除以beta*Delta后写成
D+sqrt(s1)-sqrt(s2)，D=(mu2-mu1)/(beta*Delta)。
D<0时交换s1/s2并取整体反号；D=0时比较s1与s2；D>0时设K=D²+s1-s2：
- K>=0时差严格为正；
- K<0时差符号为sign(4D²*s1-K²)。

证明：D+sqrt(s1)>0，先平方比较得到K+2D sqrt(s1)；仅K<0才需要再平方。等号按预声明tie规则处理。根式比较符号分支须独立有限核验。

结论限于固定仿射完整收益、固定概率与给定F32词区间；不是全部网络参数最优。实际两个F64 dot及后续动作若不等于精确收益表达式，仍须另给payoff-law误差。

## 5. First-Passage/Reset的分片前提

有限外生路径上，只有当相关财富/状态读数对w仿射时，固定“此前不命中、此时首次命中、之后Reset”的完整事件模式才可给线性约束与该单元中的仿射收益。比例费用的符号也须固定。全部之前的非命中条件、当前严格/tie条件和Reset后费用都要纳入；不能只检查触发时刻一行。

逐单元连续上界与实际F32候选下界，可组合为完整已覆盖单元族的间隙。未覆盖单元保持未知。严格边界的闭包松弛可给上界，但不保证边界候选可执行。若状态反馈非线性，该单元不属于本稿范围。

## 6. 原生Weight-Space Programming接口范围

仿射law的IR应显式绑定参数槽、完整收益/单位、情景概率、常数/系数、事件单元、原保护域及实际舍入/动作语义。静态检查只接受加法、与冻结常量相乘及已证明的固定分支；不把不透明网络函数标成“近似仿射”后调用精确求解。

连续锥解是实际F32族的松弛，其上界可与已核候选NDU下界接入现有planner gap。单参数可直接采用31次有理符号二分与根式比较，避免连续解一次舍入后冒称离散最优。

现有native u512资格不能直接继承给任意长有理求和或协方差；仍需固定输入位数、分母增长、溢出/拒绝语义和有限实际运行。当前Pocket负Brier、成功参数写入、校准改善均不能补齐本文的完整收益前提。

## 来源与验证状态

二阶锥、范数上图和Schur补的标准背景：[Boyd与Vandenberghe，Convex Optimization，作者官方页面](https://web.stanford.edu/~boyd/cvxbook/)。NDU特定公式、边界分类及F32算法在本文给出推导，原始 R1 的独立审阅要求补充有限 SOC 域及有理输入前提，本 R2 已逐项补充；R2 身份复核和预声明边界病例尚待完成。本文未执行任何新数值程序，也不替代WSP作者完整会话复现。
