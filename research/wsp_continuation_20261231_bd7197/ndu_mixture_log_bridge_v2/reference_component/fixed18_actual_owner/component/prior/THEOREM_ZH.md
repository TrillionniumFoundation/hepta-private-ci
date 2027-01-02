# 混合律的全局 NDU 最坏点与有费对数收益：精确桥接 R2

状态：新数学推导，待独立复核。没有新候选、模型前向、训练、原生调用或收益试验。

## 来源与固定对象

当前仓库来源为 hepta-private-ci 提交 387b242aa86ea8a43f9c0dc779db48c00d7fb461，文件 research/cell_system_review_20261231/value_bridge_r0/PRED_TO_VALUE_LOG_WEALTH_BRIDGE_R0_ZH.md（blob 4077d36602587d7c1045602448afd30149b1b873）、VALUE_DIAGNOSTIC_R0_ZH.md（blob dbfe2f73ca4d4a0908fc432133eda12a7919e894）、LOG_INTERVAL_PROOF_R0_ZH.md（blob 747731bb3950304dc74d2f85b8aac9a260e7dca7）。原无费财富恒等式及有费期望的端点论证保持不变。

有限完整轨迹集合为 S。A、B 为归一化概率律，p_theta=(1-theta)A+theta B，theta 属于冻结闭区间 I=[l,u]，0<=l<=u<=1。固定策略在轨迹 s 上的完整收益 G_s 已包含指定费用、reset、终值和执行规则，且不依赖真实 theta；不能换成在各 theta 下重新拟合的策略。定义 beta>=0、Delta>0：

J_p(G)=E_p G+beta Delta-beta Delta sqrt(1+Var_p(G)/Delta)。

beta、Delta、收益单位及统计风险域在评价前固定。条件 NDU、完整路径 NDU、NDU 增益是不同对象。

## 一、期望的端点规则不能直接升级为全局 NDU

记 m(theta)=m0+d theta，q(theta)=q0+e theta，其中 m0=E_A G，d=E_B G-E_A G，q0=E_A G^2，e=E_B G^2-E_A G^2。于是

v(theta)=q(theta)-m(theta)^2=v0+v1 theta-d^2 theta^2，
v0=q0-m0^2，v1=e-2m0 d。

真实混合律保证 v(theta)>=0。令 s(theta)=1+v(theta)/Delta，则

J'(theta)=d-beta v'(theta)/(2 sqrt(s(theta)))，

J''(theta)=beta d^2/sqrt(s(theta))
          +beta v'(theta)^2/[4 Delta s(theta)^(3/2)] >=0。

固定收益的 NDU 对混合律参数是凸函数，最大值在端点取得，最小值可能在内部。原期望对数收益在 theta 上仿射、最坏值在端点的结论仍正确；换成 NDU 后只看端点则不成立。

### 精确反例：两个端点均正，内部为负

两条轨迹，p_theta=(1-theta,theta)，I=[1/4,3/4]，候选 G=(4/5,14/5)，基线 H=(0,0)，beta=4，Delta=1。两个概率在整个区间严格为正。基线 J(H)=0，候选为

J(theta)=4/5+2theta+4-4 sqrt(1+4theta(1-theta))。

左端 J(1/4)=53/10-2sqrt(7)>0，因为 (53/10)^2>28。
右端 J(3/4)=63/10-2sqrt(7)>0。
内部 theta_star=(1-sqrt(2/17))/2 属于 (1/4,1/2)，且
J(theta_star)=29/5-sqrt(34)<0，因为 (29/5)^2<34。

因此两端正 NDU 增益不能推出全风险域正增益。该例也说明这个风险泛函并非在任意收益范围上逐路径单调；必须绑定 beta 和收益尺度。

## 二、固定收益向量的整个混合区间可解析求解

beta=0 时最小化仿射均值。beta>0 且 d=0 时均值不变，NDU 随方差增大而降低；v 是仿射函数，取方差最大的端点，v1=0 时全区间同值。

对 beta>0、d!=0，使用 m=m0+d theta，设

a=e/(2d)，R2=q0-e m0/d+a^2，K=Delta+R2。

由 v=R2-(m-a)^2 及非空可行区间可知 R2>=0、K>0。在合法均值区间 [m_lo,m_hi] 上，

J(m)=m+beta Delta-beta sqrt(Delta) sqrt(K-(m-a)^2)。

它严格凸，无约束驻点为 m_star=a-sqrt(K/(1+beta^2 Delta))。
将 m_star 截到 [m_lo,m_hi] 得全域最小点，再以 theta=(m-m0)/d 恢复。内部最小值为

J_min=a+beta Delta-sqrt(K(1+beta^2 Delta))。

证明：一阶导数为 1+beta sqrt(Delta)(m-a)/sqrt(K-(m-a)^2)，零点必须 m-a<0。平方并保留该符号给上述根，严格凸性给唯一性。d<0 的次序由 m_lo/m_hi 正确处理。这是解析求解，不是反向传播训练。

当概率、收益和参数为有限有理数，分支判别只需有理数、平方根及符号检查。对数收益必须使用其有向区间及误差传播，不能把浮点中点当真值；平方引入的额外根也必须排除。

## 三、候选减基线须另行全局优化

D(theta)=J_theta(G)-J_theta(H) 一般不凸。G 的最小点不必是 D 的最小点；J(G-H) 也不等于 J(G)-J(H)。

总是合法但可能保守的下界为

inf_I D >= min_I J(G)-max{J_l(H),J_u(H)}。

第二项使用固定 H 的凸性。更紧的直接方法可在原区间做有向细分。令
L_G=|d_G|+(beta/2) max{|v'_G(l)|,|v'_G(u)|}，
L_H 同理，L=L_G+L_H。

由 s>=1 得 |J'|<=L_G，D 为 L-Lipschitz。对子区间中心 c、半径 r，若 D(c) 有可靠包络 [L_c,U_c]，则 L_c-Lr 是该整个子区间下界。所有子区间下界的最小值给全域下界；任一已评价点的 U_c 给全域最小值上界。

节点数、位宽、时间、输入包络宽度和目标 gap 必须预先冻结。达到预算但 gap 未闭合时，保留上下界及未闭合状态，不把最好中心点当全域最优。此处只有数值实施设计，没有执行新的区间搜索。

## 四、完整对数财富何时允许凸权重规划

固定 p_s>0、和为1。P_p=diag(p)-pp^T 半正定，因此

J(g)=p^Tg+beta Delta-beta sqrt(Delta) sqrt(Delta+g^T P_p g)

是收益向量 g 的凹函数。这本身不保证复合 J(G(w)) 凹。

逐坐标导数为
partial J/partial g_s =
p_s [1-beta(g_s-E_p g)/sqrt(1+Var_p(g)/Delta)]。

若整个权重域内全部完整收益落在冻结盒 [a,b]^S，且 beta(b-a)<=1，则导数在整个盒内非负，J 逐坐标不减。若每个 G_s(w) 在同一凸域上凹，J(G(w)) 随之凹：先对 G 使用凹性，再用 J 的坐标单调性，最后用 J 的凹性。

这是可核验的充分条件，不是必要条件。不得为通过而事后改 beta、缩小已声明收益域或删除轨迹。更紧的导数条件须另证全域覆盖。

### 有费逐期结算的结构

固定费用系数 kappa>=0。若冻结外生轨迹及因果前缀上的下注 z_{s,t}(w) 对 w 仿射，且全域有
f_{s,t}(w)=1+Y_{s,t}z_{s,t}(w)-kappa|z_{s,t}(w)|>0，
则 f 凹、log f 凹。在 C_s(w) 凸时，完整收益
G_s(w)=sum_t log f_{s,t}(w)-C_s(w)
也凹。共享前缀须共享决策，不能用未来观测。真实连续持仓再平衡、融资、reset、强平、参数改变轨迹律等并不自动满足此式。

若原保护域和 C_s 的上图还具有有限锥表示，可用指数锥表示 h_{s,t}<=log f_{s,t}，g_s<=sum_t h_{s,t}-C_s，再用二阶锥表示 t>=sqrt(Delta+g^T P_p g)，最大化 p^Tg+beta Delta-beta sqrt(Delta)t。同时保留 a<=g_s<=b、原硬保护及真实预算。绝对值以 u>=z、u>=-z，exp(h)<=1+Yz-kappa u 表示。

在上述单调条件下，故意下压 g 不能提高目标，锥提升与完整收益优化同值。若没有单调性，g<=G(w) 可能通过压低高收益路径、减少方差而虚增 NDU；此时不能声称等价，也不能据该松弛采用权重。

## 五、当前接口落地条件

- 分别绑定模型律、实际完整收益、统计风险域 theta、beta/Delta、费用及成本单位。期望类型的端点结论不能无标签转成 NDU 类型。
- 对固定 G 可用第二节全局极小值；候选/基线增益使用第三节并保留全域 gap。
- 实际完整收益仿射于权重时适用已审 affine-payoff NDU R2；有费 log 路径先检查本节条件；其他情形保留一般完整收益控制和误差包络。
- F32 权重须由量化后的完整消费者评价。解析最优、有限组件通过和实际收益分开记录。
- 原统计拒绝、负收益、实际 beta/Delta 未绑定、成熟数据缺失、生产采用0均保持。没有实际未来复用次数时，不摊薄固定计算成本。

源码实现、位宽闭包、HIA 原生执行及实际收益尚需分别验证。
