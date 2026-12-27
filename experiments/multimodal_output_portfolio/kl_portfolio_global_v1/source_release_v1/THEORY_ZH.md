# 有限动作 CE−KL 的严格全局优化

## 1. 新目标及精确一维化

独立新目标 J(p;Q)=−log(sum p_i exp(−eta Q_i))/eta−tau KL(p||p0)。固定全正归一 prior、eta>0、tau>0、有限动作支持；0 log0=0。本实现仅接受1–5动作、精确Fraction、|Q|≤1、osc Q≤1/2、eta∈[1,4]、tau∈[1/8,1]、prior_i≥1/8。eta=0及tau=0明确拒绝。旧B2、费用、NDU和来源原件均不改。

CE对p凸，CE−tau KL一般非凹。不能用局部驻点冒充全局解。

令q=min Q、a_i=exp(−eta(Q_i−q))、m=min a。对S>0，−log S=sup_(t>0)(1+log t−tS)，唯一最大点t=1/S；由导数1/t−S和严格凹性证明。a·p∈[m,1]，故t∈[1,1/m]足够。交换两个sup，无需minimax定理，得到

\[
M(Q)=\max_pJ(p;Q)=\max_{t\in[1,1/m]}G(t),\quad
G(t)=q+(1+\log t)/\eta+\tau\log Z(t),
\]
\[
Z(t)=\sum_i p_{0i}e^{-t a_i/(\eta\tau)},\qquad
p_i(t)=p_{0i}e^{-t a_i/(\eta\tau)}/Z(t).
\]

固定t的熵变分等于 tau log Z−tau KL(p||p(t))，所以其唯一最优者为p(t)。任何t>0的G(t)均≤M。采用严格下界0<m_L≤m并扩大到有理[1,1/m_L]，包含真最大点且新增点也不能超M，故全局最大值不变。非恒定a时原区间左端导数正、右端负；恒定a时区间退化。本算法不以这些端点事实或某个驻点取代完整覆盖。

## 2. 全局上界与实际返回的目标差

固定a、prior、eta、tau，G'=(1/t−E a)/eta；G''=−1/(eta*t²)+Var(a)/(eta²*tau)。在叶[l,r]内，由a∈[m_L,1]和方差界，

`K=−1/(eta*r²)+(1−m_L)²/(4*eta²*tau) ≥ G''`。

中心c、半径h，严格点区间G(c)∈[fL,fU]、G'(c)∈[gL,gU]，d=max(|gL|,|gU|)。Taylor积分余项在两个方向均给叶上界 `fU+max_(0≤u≤h)(d*u+K*u²/2)`。K≥0取u=h；K<0取u=min(h,d/(−K))，包括d=0时u=0。不能漏掉负曲率内部最大点。又J≤max Q，可与该全局范围取min；若与点下界矛盾则真实失败。

所有叶持续覆盖完整区间。确定性分裂最大上界叶，只有两个子点完整返回都持久读回后才替换父叶。全局U为全部叶上界的最大值；L可取任意G点下界或显式可行primal下界。内部停止U−L≤tolerance/4。

最后从最佳点正权区间中点构造**精确有理**p，独立按原primal公式算J(p)区间，再与prior可行解比较。只有0≤U−J_lower(p_returned)≤tolerance才成功。p不冒称超越Gibbs的精确值；中点构造或包围不够精确时失败，不扩大容差。此证书是全局目标差，不是参数距离、唯一解或梯度误差。

## 3. 严格 exp/log 和依赖

科学值均用Fraction，无F64 exp/log。S=2^192，64项。exp正参数先缩为y≤1/2。令tL=tU=S，逐项tL=floor(tL*y/k)、tU=ceil(tU*y/k)，归纳保持tL/S≤y^k/k!≤tU/S。第65项上界由tU求，后续比值≤y/66，几何尾严格包围。每次正区间平方向外取整，负参数以[1/U,1/L]反转。所有实际参数均核|x|≤64，准备阶段还核整个t域 t/(eta*tau)≤64。

log用精确x=2^k*y，1≤y<2，z=(y−1)/(y+1)∈[0,1/3]。log y的前64项为2 sum_(j=0..63) z^(2j+1)/(2j+1)，正余项≤2z^129/[129(1−z²)]。幂与每项同样在S网格定向取整；log2用同式，k的符号由区间乘法正确处理。所有四则运算有向，分母含0拒绝。依赖可能使区间变宽，但不作独立性假设，也不把a中点替代真实a。

新定点递推仅继承既有严格级数的数学思路，**不是旧源码原字或旧资格的继承**，仍待本次实际运行。运行时墙钟/资源浮点与科学Fraction不混同。

## 4. 可证明的范围交与比较

CE与[min Q,max Q]取交；KL与[0,−log min prior]取交，后者来自sum p log p≤0。两项范围独立证明，空交失败，不为测试放宽门。heuristic返回真正softmax(eta Q)表达式的区间，不是中点替身；CE还与 `[LSE(eta(Q−q))−log n]/eta+q` 的恒等式取交。确定性顶点保留真实惩罚 Q_i−tau log(1/prior_i)，与无KL的max Q单列；它们不是私有B2 Direct臂。

固定矩阵5个正常优化，其中C05为非恒定5动作；其余四个3动作。另现金平移、保留首点后的限额失败、6输入拒绝，共8语义组。C01有解析最优prior和值1/4。C02/C04各15个显式有理单纯形网格点只提供独立有限可行比较，不能承担全局证明。全局证明仍是全部叶覆盖。

顶层54请求=矩阵1+优化5+heuristic5+顶点集合5+网格30+平移1+限额失败1+输入拒绝6；应47完整返回、7预期异常。后端exp/log、准备、point、primal及检查条数均实际另计，不把54说成全部成本。严格域边界由证明与拒绝实现控制，不声称固定矩阵枚举了全部域。

## 5. 最优值的稳定性及有限时组合

固定prior、eta、tau和支持时，每个固定p的CE对Q逐坐标单调、现金平移、sup-norm 1-Lipschitz；KL对Q固定，取sup后M继承三性质。无需J对p凹或最优p唯一。若prior、eta、tau或可行动作依赖Q，必须显式计入其链；本结论不能直接套用。

与双方共同域上的C0收缩lambda_t组合，若局部算子误差epsilon_t已有独立证据、优化目标差为delta_t，则值误差递推e_t≤epsilon_t+delta_t+lambda_t e_(t+1)，有限时展开为每个局部误差乘之前lambda的积。没有C0的路径不凭空加折扣，两次观测不能证明全共同域。

critic语义须区别：Qhat上优化并报告J(p_hat,Qhat)，相对M(Q)的值误差≤||Q−Qhat||∞+delta。若执行p_hat却按真实Q评价机会损失，M(Q)−J(p_hat,Q)≤2||Q−Qhat||∞+delta；这个2不能省。前述epsilon须按值估计或策略执行的实际语义包含正确项。

相同Q/prior下增大tau使最优值非增。两个delta近似解满足 `(tau2−tau1)*(KL(p1)−KL(p2))≥−delta1−delta2`。资格检查保存区间的相容性，并单列是否认证观察到的KL单调性，不把近似解称为精确KKT解。

eta→0的另一理论问题是E_p Q−tau KL，其最优值为tau log sum prior_i exp(Q_i/tau)。当前接口明确拒绝eta=0，不把含1/eta的式子直接用于0。本片不是Merton解、hard codec梯度、完整IEEE图包围或私有B2实测。
