# Merton／原递归 NDU 连续桥独立数学窄审

审阅对象全文：7e0470c861bdb5a8f23eb93e352435713ceab48c，
16504 B / SHA256 afc01a0efbf9294d7f11f853c58cd1f5f17349c69739a7fecacd94157d0207af，312行。
已逐段阅读全文，原稿不改。0模型、0风险/H、0provider、0普通ref。
g002实际由Root提供，本次未重新核验其全部轨迹或文献原件。

## 1. 结论和两个精确化

未发现需要否定命题1、命题2、共轭(8)或固定场景界(12)的代数错误。
必须保留状态/动力学已定义、余项一致、适定性/可积性、比较和选择器等前提。
局部一致性不是离散收敛，验证定理不证明光滑V存在或神经网络能表示V。
现有delta=1的binary64源系数目标也不自动成为任意delta求解器。

建议后继版明确：
1. §6有限强度跳扩散采用未补偿Poisson事件约定。
   若改用补偿计数过程，必须同步改漂移/生成元，不能照搬“新增∫Delta_e V nu”。
2. §5“沿Sigma^{-1}mu方向”应指有号比例。V_W<0时反向，mu=0时唯一解0。
   这不影响原式(10)。

## 2. delta族和局部一致性

原 F_delta=mu-beta*delta*(sqrt(1+v/delta)-1)。
v_delta=delta*q+o(delta)使风险项/delta趋于beta*(sqrt(1+q)-1)，没有额外delta或1/2。
确定性delta*c只移均值；O(1)随机跳费用要保留在同事件增量中。

rho>=lambda>=0给H_delta′>=1、全轴满射。
比较H_delta(phi)与右端phi+delta*k+o(delta)后，
逆的1-Lipschitz先给u_delta-phi=O(delta)，再代回定义得到(3)。
该逆函数步骤正确；sup_a进入极限仍要在实际动作集合上一致的余项。
STOP式(5)符号正确：V>=G_stop、continue<=0、至少一个取等。
直接STOP不经过H，不能用无实际耗时的额外selector制造继续变换。

## 3. Lipschitz BSDE与Itô验证

|tanh|<=1、||grad sqrt(1+||z||²)||<=1，所以driver常数(rho+lambda,beta)正确。
标准适定性还使用通常完备的Brownian生成滤过、数据适应/渐进可测和L2条件。
若所谓Brownian滤过仅表示一个更大滤过包含Brownian运动，
还存在独立鞅，则式(7)可能需要附加正交鞅项；按通常含义，原稿成立。

任意控制a下，eta=-(V_t+L^aV+f^a(t,s,V,sigma_a^TgradV))>=0。
Itô得到driver f^a+eta，而不是f^a-eta；比较给V>=Y^a。
达到sup的可实施反馈令eta=0，唯一性给相等。
保留原文可积性/比较条件，不能仅有形式C1,2解就省掉它们。
实际预算/reset边界的比较和光滑性没有由此自动闭合。

## 4. 根式共轭与测度符号

Phi(z)=beta*(sqrt(1+||z||²)-1)的共轭在||theta||<=beta上为
beta-sqrt(beta²-||theta||²)，球边界值beta来自极限，球外为+infinity。
负号给inf表示，theta*=-beta*z/sqrt(1+||z||²)，系数无遗漏；beta0退化另列正确。

dQ/dP=exp(∫theta dW-1/2∫||theta||²dt)给W^Q=W-∫theta dt。
代入dW=dW^Q+theta dt，BSDE driver中的+theta·Z恰与漂移抵消，符号正确。
有界theta、有限T满足Novikov。这保留递归y-driver，不能进一步省略rho/lambda
改成普通期望，也不授权任意修改真实数据名义概率。

## 5. Merton形式与固定联合场景优化

Sigma正定、V_WW<0使二次项负定且coercive；
sqrt(1+V_W² alpha^T Sigma alpha)是凸函数，所以(9)强凹、唯一极大，(10)梯度正确。
准确有号比例为
alpha*=V_W/[ -V_WW+beta*V_W²/sqrt(1+V_W² alpha*^T Sigma alpha*) ]
        *Sigma^{-1}mu。
分母正，系数符号由V_W决定，并非自动为正。

固定同事件law、固定X、确定性凸C时，
Var(Xalpha-C)=alpha^T Sigma alpha，(11)保留了原delta缩放。
负平方根为负范数型凸函数，整体凹。C可微、集合紧凸时，
支撑超平面给(12)，即实际可行点的FW阶段gap。
共同H/r时再除H′正下界，得到该节点值差界。
改变p、X、next-state或先混波形再非线性评价时，不得转移这一凹性。
原文已保留这些区别。

## 6. 跳项与完整单调盒

有限强度、未补偿事件下，Y_jump-phi=V(R)-V-K，
二阶矩率增量为∫(Delta_e V)²nu。
均值平方是O(delta²)，方差一阶项不再额外扣(∫Delta_e V nu)²，所以(13)正确。
可预测触边不能只用Poisson强度代替边界条件；原文明确保留缺口。

theta_e=-beta*Delta_e V/sqrt(1+Gamma V)的形式正确。
包含0且直径D的完整共同增量盒使|Delta_e V|<=D；
betaD<=1保证1+theta_e>=0，可作非负强度充分条件。
须保留“完整共同”：单个保存点或两个端点不足以作全比较前提。
等号可能令新强度为0，不应额外声称等价测度或严格比较。
原稿仅作非负强度条件解释，与这一边界相容。

## 7. 可执行范围

先完成固定saved-word law/terminal/cost的DAG严格递推，
再单列未舍入decoder/波形与该目标的误差，是可接当前源的顺序。
seeded-H新后继只减少同一delta1/source-coefficient实目标求逆的工作上界，
不启动连续delta族，不改变费用，也不将Merton闭式称作真实decoder已实现。
本审阅没有用单节点实际代替连续时间、全joint或全NN资格。
