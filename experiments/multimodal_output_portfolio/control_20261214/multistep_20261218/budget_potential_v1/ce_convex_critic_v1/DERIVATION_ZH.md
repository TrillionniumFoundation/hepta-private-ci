# 稳定 CE proper loss 的有限线性头求解与误差界

本页只讨论 entropic NDU 子类、固定特征、冻结后继值和固定条件 law。
四个预定拟合使用完整已知终端 law；没有图像、音频、视频、新内容或 backbone forward。
这是可执行的 critic 参数求解，不是大模型全部权重的闭式解。

## 1. 正确目标与权重条件

令 X=r+D V_child(s',B',eta D)，其中 (r,D,C,s',B') 保持联合 law，
全部物理可行性已先检查，D=0 也不撤销已付成本或交付义务。
固定当前 (s,B,eta,a) 和 child 后，定义
M=E exp(-eta X)，CE_eta(X)=-log(M)/eta；eta=0 时为 E X。
这里训练的两个 law 是该结构的终端特例，不重测多步风险时钟。

对 eta>0 取
ell_eta(v,x)=[exp(eta(v-x))-1-eta(v-x)]/eta^2，
ell_0(v,x)=(v-x)^2/2。
条件期望的一阶、二阶导数分别为
[exp(eta v) M-1]/eta 和 exp(eta v) M。
唯一无约束最小点是 v*=CE_eta(X)；该点曲率恰为 1。
写 d=v-v*，population excess 等于
[exp(eta d)-1-eta d]/eta^2。
因此 |d|<=E 时，excess 在 exp(-eta E)d^2/2 与 exp(eta E)d^2/2 之间。

保持这个条件 CE 目标时，额外权重 w 必须只依赖当前可见 (s,B,eta,a)，
并在声称训练的条件域上为正；正确且明确的 importance-weighting 合同也可以。
任意与 X 相关的 w(C,D) 一般把最优点改成
-log(E[w exp(-eta X)]/Ew)/eta，eta=0 则为加权均值。
“预先给定”或“不读取未来质量”本身不够排除这种目标变化。

本实验 weights 是完整 law 概率乘以预定风险点与动作的设计分布，
不是另加的 outcome-dependent 权重。
safe: X=1/2，费用 1；risky: X=-1 或 5/2，各概率 1/2，费用 2。
两个动作设计质量各 1/2；全部 Fraction 权重精确和为 1。

## 2. 固定特征的强凸问题

v_theta=phi^T theta，L(theta)=sum_i w_i ell_{eta_i}(v_theta,X_i)
+lambda ||theta||_2^2/2，lambda>0。
令 d_i=phi_i^T theta-X_i，z_i=eta_i d_i，exprel(z)=expm1(z)/z，exprel(0)=1：
grad L=sum_i w_i phi_i d_i exprel(z_i)+lambda theta；
H=sum_i w_i exp(z_i) phi_i phi_i^T+lambda I >= lambda I。
故实数目标强凸、coercive、具有唯一全局最小点 theta*。
||theta-theta*||_2 <= ||grad L(theta)||_2/lambda；
L(theta)-L(theta*) <= ||grad L(theta)||_2^2/(2lambda)。
若 ||phi||<=F，预测相对经验最优头的误差至多 F||grad L||/lambda。
这些结论不包含特征逼近误差、未知 law 统计误差或新内容泛化。

固定 offset P 下，v_tilde=P+phi^T theta，X_tilde=P+X。
逐样本差值仍为 phi^T theta-X；loss、gradient、Hessian、同一 ridge 和最优头都相同。
数值实现直接使用未平移差值，避免先加巨大 P 再相减而丢失低位。
这不意味着任意加权 U 均方误差也不变；两种训练损失不同。

真 CE 处曲率为 1 也不消除统计噪声：
单样本梯度方差为 [E exp(-2eta X)/M^2-1]/eta^2，
eta=0 连续延拓为 Var(X)。
尾部随机性和条件 law 估计仍需另外控制，本实验没有采样训练。

## 3. 稳定标量实现

令 h(z)=(exp(z)-1-z)/z^2，h(0)=1/2。
实际 loss=d^2 h(eta d)，gradient=d exprel(eta d)，curvature=exp(eta d)。
|z|<=1/2 时用 sum_{n=0}^{18} z^n/(n+2)!；
其精确实数余项绝对值 <= exp(1/2) 2^-19/21! < 2^-18/21!。
其余 z 用 [expm1(z)-z]/z^2。
实际浮点求和和 libm 的误差另由冻结有限点比较检查，不能把余项式说成完整浮点包围。

数值入口限制 eta 在 [0,2]，v,x 在 [-32,32]，z 在 [-64,64]，且均有限。
超界拒绝；不截断 loss、reward、系数或梯度。
eta=0 使用连续公式，没有 0/0。
候选域限制是计算准入，不是把强凸无约束解改成受限 KKT 解；
不能在边界用“梯度不为零但已最优”替代登记停止条件。

## 4. 一次 LS 与有限 Newton 合同

neutral 只有 eta=0，两个动作 one-hot 特征，参数维数 2。
一次 augmented np.linalg.lstsq 解加权平方损失加 ridge；不调用 Newton 兜底。
entropic 风险点为 (2j+1)/32，j=0..31，每动作固定四项 [1,x,x^2,x^3]，
x=eta/2，使用互不重叠的两个参数块，维数 8。
lambda 预定为 1/64 与 1/256；四个 profile 全报，不按结果挑一个。

正风险从全零开始，使用解析 H 解 H p=-g；
每次 p 必须有限且 g^T p<0。
最多 40 次更新，每次最多 41 个 alpha=2^-j，j=0..40。
接受条件为
L(theta+alpha p) <= L(theta)+(1/4) alpha g^T p
+64*eps64*(1+|L(theta)|+|L(theta+alpha p)|)。
最后一项是预定数值 allowance，允许很小的非单调；
它不是已证明的完整舍入界，也不是全局浮点收敛定理。
域拒绝、方向失败、耗尽步长或更新上限均保留为失败，不重新初始化。

生产停止为 ||g||<=2e-12。
独立 70 位直接目标的梯度门槛是 2.1e-12；不能只用生产梯度自证。
参考端从全零独立求根，不用生产参数作初始值。
eta=0 参考为 Fraction 正规方程的精确 one-hot 解。
eta>0 的参考只对独立 mp.diff 目标求根，不复用生产解析梯度/Hessian。
参数距离用 (||g(theta)||+||g(theta_ref)||)/lambda；
目标差绝对值用两处梯度平方和/(2lambda)。
预定再加 1e-35 数值 allowance；70 位参考是独立数值核验，非形式化区间证明。

## 5. 已知 law 的整风险曲线误差

对支持区间长度 w 的固定 law，令 K(t)=log E exp(-tX)。
CE_eta'=-eta^-2 integral_0^eta t K''(t) dt，K'' 为 tilted variance。
由 variance<=w^2/4 得 |CE_eta'|<=w^2/8，含 eta=0 连续点。
risky 的 w=7/2，故上界 49/32；safe 的 CE 恒为 1/2，导数为 0。

浮点系数定义的实数多项式 p(eta)=sum_{k=0}^3 c_k(eta/2)^k，
Lipschitz 常数至多 sum_{k=1}^3 (k/2)|c_k|。
验证风险 j/16，j=0..32，含端点，距最近点至多 1/32。
若每点真 CE 已有包围区间 [l_j,u_j]，令
E_grid=max_j max(|p(eta_j)-l_j|,|p(eta_j)-u_j|)，则
sup_[0,2] |p-CE| <= E_grid+(Lip(p)+Lip(CE))/32。
neutral 仅声明 eta=0 的误差，不把其常数头用于正风险。

risky 的 M=(exp(eta)+exp(-5eta/2))/2。
对 z in [-5,2]，40 阶 Taylor 的绝对余项 <=243*5^41/41!，因为 exp(5)<243。
将所得 M 区间与理论支持 [1/2,5] 相交，不能用观测 min/max 取代此支持。
log(M)=2 sum_{k>=0} y^(2k+1)/(2k+1)，y=(M-1)/(M+1)；
上述 M 范围给 |y|<=2/3<3/4。
取 80 项，尾界为 2(3/4)^161/[161(1-(3/4)^2)]。
各项以 Fraction 精确计算后向下量化至 2^-112，
上端加入每项一个量化单位及解析尾界；exp 区间端点也向外量化。
所以这里是实数函数的显式有理误差界，不靠 mpmath 点值充当区间。
独立 mpmath 仅再核对预定 32 个非零风险区间。

## 6. 从实数多项式到实际 binary64 选择

实现接受的风险是有限 binary64 eta in [0,2]，每个系数 |c|<=10^6。
对已表示的 eta，eta/2 在正常范围内精确，可能的次正规绝对误差被下列常数覆盖。
逐乘构造到三次幂、再逐项系数乘法、最后 math.fsum。
假设 IEEE binary64 round-to-nearest、gradual underflow、
fsum 具有至多一个 ulp 的最终误差，没有溢出或 FTZ。
用每个幂绝对误差<=8u、每项乘积误差<=9u|c| 加下溢项，
再加 fsum 的 2u 量级误差，粗略总界可放入 32u(1+sum|c|)，u=2^-53。
登记采用更宽的 2^-40(1+sum|c|)。
这是一条带浮点模型假设的全域界；33 个 dyadic 点本身不能证明非 dyadic 输入。

若两个可行动作的实际分数误差各 <=E，则实际 argmax 的真 CE regret<=2E。
费用 mask 先执行：B=1 只有 safe，regret 为 0；B=2 才能比较二者。
同分按原浮点严格比较保留较小动作编号，不用参考最优动作替换实际选择。
所有验证风险、预算、ridge 的实际真 regret 都保存，正 regret 不是删除样本的理由。
这里的费用 1/2 是已知控制 law 的终端费用单位，不是实际 decoder NFE。
实验真实模型调用为 0，不宣称真实生成成本节省。

## 7. 范围与后续连接

该协议关闭的是有限固定特征 critic 的稳定求解、独立残差和已知风险曲线误差边界。
32 个风险点不是 32 个独立内容任务；完整 law 的 quadrature 不是 sampled learning。
不同 degree/特征/目标的旧 U 头没有在此形成公平性能比较。
接到多步未知 law 时，仍需每个风险状态 eta D 下的条件数据、
统一特征误差、统计误差及物理 owner 合同，再使用已推导 Bellman/greedy 误差传播。
不修改冻结旧 8/new 8 策略、原质量偏好、预算或全部 FINISH 的观察结论。
