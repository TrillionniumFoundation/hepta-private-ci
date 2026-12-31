# 固定 continuation 下的有限 gate 顶点归约

状态：DRAFT_SOURCE_ONLY，待独立复核。原源：4b0b8e23593b0e251dbfad56daf0d99ca08a5ebd中joint/composite_training.py、joint/composite_costs.py；原NDU核e24be0aae02ec02382e52550e06acbc50ba30943。相邻alpha_allocation_control_r383已完成有限代数资格，本推导不修改原Torch任务。

## 1. 固定对象

固定状态、完整continuation向量W、每个mask同事件费用、clock/profile与参考setup。费用付一次后的mask值为y_j，比较使用同一有限mask并集；零概率事件保留，直接STOP另列。资源控制为(x,1-x)，x∈[0,1]。

五个独立gate分布参数g=(w,a1,b1,a2,b2)：latent权重(w,1-w)，每个latent成功率(a_h*x,b_h*(1-x))。g取非空紧盒G，所有坐标区间在[0,1]内。预算条件法则p_j=q_j/Z。原budget1的Z>=3/4，budget2的Z=1，因此整个G×[0,1]正归一。

delta>0、beta>=0与共同严格递增H固定：
mu_p=Σp_j*y_j，v_p=Σp_j*(y_j-mu_p)^2；
F_delta(p;y)=mu_p-beta*delta*(sqrt(1+v_p/delta)-1)；
Q(g,x)=H^{-1}(F_delta(p(g,x);y)+delta*r)。
r固定，亦可为同一事件索引上的线性rate Σp_j*r_j；所有RHS须在H的共同逆域。原H(u)=(1+delta*rho)u+delta*lambda*logcosh(u)，rho>lambda>=0保证H'>0。

## 2. 固定payoff下的法则凸性

p=theta*p0+(1-theta)*p1给均值线性及
v_p=theta*v0+(1-theta)*v1+theta*(1-theta)*(mu0-mu1)^2。
sqrt递增和凹性依次给
sqrt(delta+v_p)>=sqrt(theta*(delta+v0)+(1-theta)*(delta+v1))
>=theta*sqrt(delta+v0)+(1-theta)*sqrt(delta+v1)。
将F写成mu+beta*delta-beta*sqrt(delta)*sqrt(delta+v)，得
F_delta(p;y)<=theta*F_delta(p0;y)+(1-theta)*F_delta(p1;y)。
加线性delta*r(p)仍凸。H^{-1}严格递增，故
Q(p)<=max(Q(p0),Q(p1))。
这里是混合值不超过端点最大值的性质；无需、也不宣称Q本身凸。资源份额x影响Bernoulli乘积，下面先固定x。

## 3. 正归一化的线段像

只改变g的一维z，其余参数与x固定。raw q对z仿射。若区间[l,u]非退化，t=(z-l)/(u-l)，则
q(z)=(1-t)q(l)+t*q(u)，Z(z)=(1-t)Z(l)+t*Z(u)>0；
p(z)=(1-alpha)p(l)+alpha*p(u)，alpha=t*Z(u)/Z(z)∈[0,1]。
分母随z变化，已由alpha精确计入。退化维无选择。固定x时，raw对w、a1、b1、a2、b2分别仿射，固定budget支持过滤为线性选择，所以逐维Q(z)<=max(Q(l),Q(u))。

## 4. 状态级32顶点定理

在上述前件下，对任意固定x和g∈G，依次把五个坐标换成两端点中value较高者，得到v∈Vert(G)且Q(v,x)>=Q(g,x)。退化维只保留一个端点。因此
sup_{g∈G}Q(g,x)=max_{v∈Vert(G)}Q(v,x)，|Vert(G)|<=32。
若Q对x连续，则紧性进一步给
max_{g∈G,x∈[0,1]}Q(g,x)=max_{v∈Vert(G)}max_{x∈[0,1]}Q(v,x)。
从一个点逐维改进每维需要两个精确value比较；全局gate搜索保留全部32个顶点。有限精度下须用严格带，近似排序本身不能证明逐维改进。

## 5. 原六logit的实数对应

前两个实数logit分别在[-4,4]，w=sigmoid(logit0-logit1)恰好遍历[sigmoid(-8),sigmoid(8)]。给定w，令d=log(w/(1-w))，选择logit0=d/2、logit1=-d/2实现它。四个独立rate的sigmoid各把[-4,4]映到[sigmoid(-4),sigmoid(4)]。若一个状态的六个logit可以独立控制，完整实数gate族就是五维盒，最优在最多32个边界gate中取得。

实际324→6线性网络跨状态共享权重。不同features的logit不能任意独立设置，encoder/dynamics更新还会改变W与features。因此，状态级oracle可给固定生成器上的控制上界、策略目标或蒸馏目标；共享参数可实现性及真实策略重评仍须单独解决。

## 6. 接入连续allocation cover

每个gate顶点v固定后，由A_v=Σw_h*a_h、B_v=Σw_h*b_h、C_v=Σw_h*a_h*b_h生成四个二次raw多项式。每个v使用自己的全域Lipschitz常数、严格anchor带及完整[0,1]叶覆盖。令U_v为cover upper，ell_v为已获资格见证的lower，则
sup_{v,x}Q_v(x)<=max_v U_v；
有合法见证时lower=max_v ell_v，gap=max_v U_v-lower。
无合法见证保留lower/gap未知。直接STOP的严格带单独并入上下界。全部32个顶点及所有叶的记录完整保留；可停止细分已被当前lower压住的upper叶，不可漏掉未知候选。

sigmoid端点是实数常数。Fraction模块可接显式精确有理盒作为另一个目标，或接严格端点包围及跨目标误差桥；不能将实际浮点word直接当成实数sigmoid族的无误差替代。

## 7. 数值域与完整费用

原log(p)门、backup_softmax、signed-density、H bracket/Trace、table COMPLETE、fence和最终setup保持原样。一般D_num(s,W,setup,profile)会裁掉盒的一部分。若完整数值域不是整盒且顶点未全部获资格，实数盒顶点定理不能推出合法机器最优也在这些顶点。此时顶点归约可给整个实数盒upper，lower必须来自实际完整通过的策略。一个顶点失效不能推成整个连续盒失效。

固定状态、固定x支持与固定W时，原事件费用共同，所以固定y前件成立。完整策略的planning gate/backup次数和setup可能随支持及访问状态变化。只有这些费用已进入Markov状态、共同参考合同或完整策略评估时，才能把状态级比较接成最终root净NDU改进。原目标中的端点支持删除及其setup影响必须通过原完整调用重新评估。

非线性gate奖励或费用可能破坏端点性质。例如beta=0、H为恒等，另加rate=-(w-1/2)^2，在常数payoff时内点严格更好；固定或线性rate前件不可省略。

## 8. 实现接口

下一步是纯Fraction gate-box顶点生成与完整多cover汇总。保存全部角点ID及相同context/state/W/cost/profile绑定、处理失败前缀；不由helper启动模型。必要有限资格覆盖正归一化线段权重、内部law严格不等式、退化维去重、缺顶点拒绝、无lower、STOP tie和失败角点仍保留数学upper。原风险/H与机器operator资格继续独立接合。

两类控制应在训练接口中明确：gate分布参数g的状态级优化归约为有限顶点；资源份额x仍需要连续优化。策略网络可预测候选顶点与x，严格控制层保留其上下界并决定是否继续分配计算。顶点oracle用于固定生成器的控制比较，不能据此宣称已经求得encoder、生成器及所有共享权重的全局最优。
