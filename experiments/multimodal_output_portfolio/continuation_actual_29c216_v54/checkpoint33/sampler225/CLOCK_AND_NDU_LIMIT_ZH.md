# 从有限联合输出控制到连续 NDU：时钟、噪声与生成元

## 1. 当前模型提供的具体起点

f4cb89 的有限联合模型有三种不同量：每次物理 rollout 为16个 `q.step`，每步 DT=0.0125；每次风险递推使用 h=1/4；ActiveStep 的 DURATION=1。因而当前一个 flow 的物理时长为1/5，风险时长为1/4，actuator 时长为1。它们可以构成明确的有限决策合同，但不能仅因变量都称“时间”便互换。

完整来源是该冻结源的 `source/jw_contract.py`、`jw_transition.py`，以及其精确继承的 `dependencies/integration/origins/SAME_POINT/dependencies/hard_gc/dependencies/gc/dependencies/active/dependencies/joint/dependencies/paired/dependencies/base/vendor/qvi_batch.py.txt`。后者固定 `CELLS=8, ACTIVE=40, AGE=8, DT=.0125, TAU=.1`；当前状态的400个数包含 boundary、active概率质量、FIFO age质量及escape。

下面给出新连续族的建立条件和局部一致性证明。当前 f4 的实际运行及其全部有限结论保持原合同。本文不通过修改 h、DT、AGE、DURATION 或费用去重命名已经冻结的实验。

## 2. 必须先选对随机状态

原 `qvi_batch` 的 SIGMA=0.25 已进入 active 位置网格的 diffusion/right/left/kill 率；这是真实保留的微观扩散算子。与此同时，存储的 active 数组是概率质量。给定初态、参数和held drive，这个400维分布状态的更新是确定的；它与一条被采样的微观神经元轨迹不是同一随机对象。

因此“已有微观扩散”与“宏观输出过程还有共同随机扰动”应分别建模。可以选择：在微观路径及其联合事件上定义价值；在完整条件分布状态上定义价值并另外说明共同噪声；或维持当前明确的有限事件递推。把分布向量的条件均值直接当作具有同一扩散系数的单条轨迹，会得到错误的二阶生成元。

## 3. 有界held-drive重抽样的一阶极限

**命题1（有界随机漂移不会自行变成Brownian输出噪声）。** 设新建的步长族在同一完整状态空间上满足，均匀于允许状态x、控制a和有限事件i，

\[
\Phi_\delta(x,a,i)=x+\delta b_i(x,a)+O(\delta^2),\qquad
\sup_i\|b_i\|<\infty.
\]

事件概率可以依赖当前x和a。若测试函数V具有一致有界的一、二阶导数，则

\[
E[V(\Phi_\delta)]=V(x)+\delta\bar b\cdot\nabla V+O(\delta^2),\qquad
\operatorname{Var}[V(\Phi_\delta)]=O(\delta^2),
\]

其中 \(\bar b=\sum_i p_i b_i\)。

**证明。** 每项Taylor展开给出 `V(Φ_i)=V+δ∇V·b_i+O(δ²)`。求均值得到第一式；减去均值后每项均为O(δ)，平方求和得到第二式。全部概率和为1，所以即使概率随状态改变，此固定当前状态的一步结论仍成立。

取风险时钟 \(h_\delta=c\delta\)，c>0，保持β有界且非负。对当前同形风险映射

\[
G_{p}^{h}(v)=\mu+h\beta\left(1-\sqrt{1+\operatorname{Var}_p(v)/h}\right),
\]

利用 \(\sqrt{1+s}-1=s/(\sqrt{1+s}+1)\le s/2\)，其风险修正满足

\[
|G-\mu|\le\frac{\beta}{2}\operatorname{Var}_p(v)=O(\delta^2).
\]

除以δ后风险项趋零。故这个细化族的一阶输出生成元由平均漂移决定，不能据此得到非退化的Merton型二阶风险项。此命题的假设必须覆盖完整状态；只缩小物理DT、却保持一个O(1)的ActiveStep输出更新，不满足假设，连有限漂移极限也未建立。

原神经算子中 boundary 的 velocity 被 `RELAXATION*(target-boundary)` 限制，target又位于固定区间。单纯在sigmoid之前把输入乘δ^−1/2，不能由此证明状态增量获得sqrt(δ)量级；有界化后仍可能只有O(δ)位移。需要明确的随机状态更新或完整微观采样模型。

## 4. 与当前四原子联合law兼容的非退化共同噪声

令 B_T、B_A为原四原子law对应的0/1变量，边缘为u、v，协方差为c0=κu(1−u)v(1−v)，κ=−1/2。定义

\[
\xi_T=\frac{B_T-u}{\sqrt{u(1-u)}},\qquad
\xi_A=\frac{B_A-v}{\sqrt{v(1-v)}}.
\]

则Eξ=0，协方差

\[
R=\begin{pmatrix}1&r\\r&1\end{pmatrix},\qquad
r=\kappa\sqrt{u(1-u)v(1-v)}\in[-1/8,0).
\]

每个分量的绝对值不超过sqrt(15)，R的最小特征值至少7/8。该构造给出统一有限矩和明确的正定共同噪声law；概率仍由真实当前kernel词决定。构造中的平方根及标准化需单独数值实现，225位整数抽样器只负责原四原子的准确选择。

建立新一步族

\[
X'=x+\delta b(x,a)+\sqrt\delta\,S(x,a)\xi.
\]

这是一条新宏观共同噪声接口；它不会把当前有界held-drive原方程自动改成该形式。若状态含概率质量或边界约束，S及实际更新必须保持可行域，或在合法坐标上建模后加入正确的坐标变换项。不得先越界再靠未经分析的裁剪冒充同一生成元。

**命题2（共同噪声族的局部NDU生成元）。** 假设上述一步留在合法测试域，b、S、ξ三阶矩有统一界，V∈C³且导数有界。令A=SRSᵀ，

\[
\mathcal L^aV=b\cdot\nabla V+\tfrac12\operatorname{tr}(A D^2V),\qquad
\Gamma^a(V)=\nabla V^T A\nabla V.
\]

则

\[
E[V(X')]=V+\delta\mathcal L^a V+O(\delta^{3/2}),\qquad
\operatorname{Var}[V(X')]=\delta\Gamma^a(V)+O(\delta^{3/2}).
\]

**证明。** 二阶Taylor的线性噪声项均值为零，二阶项的噪声贡献为δtr(AD²V)/2；有界三阶余项为O(δ^{3/2})。中心化后的主项为sqrt(δ)∇VᵀSξ；与二阶余项的交叉项为O(δ^{3/2})，得到方差式。

取每步真实运行成本 \(\ell_\delta=\delta\ell\)，风险时钟h=cδ，discount=1+ρh。定义

\[
T^a_\delta V(x)=
\frac{G^{c\delta}_{p(x,a)}(V(X'))-\delta\ell(x,a)}{1+\rho c\delta}.
\]

由于square root参数至少为1，代入两式后得到

\[
\boxed{\frac{T^a_\delta V-V}{\delta}
=\mathcal L^aV-\ell-c\rho V+
c\beta\left(1-\sqrt{1+\Gamma^a(V)/c}\right)+O(\sqrt\delta).}
\]

于是时间比c同时改变有效discount和风险项，不能只把h的标签改成物理时间。当前两个数值时钟之比为(1/4)/(1/5)=5/4；若将来选用该比值，新连续族应显式使用c=5/4，其它更新与成本也须属于同一族。

若经典可微价值解、紧控制域和所需统一性成立，候选HJB为

\[
0=\sup_a\left\{\mathcal L^aV-\ell-c\rho V+
c\beta\left(1-\sqrt{1+\Gamma^a(V)/c}\right)\right\}.
\]

其BSDE driver可写为

\[
f(x,y,z,a)=-\ell(x,a)-c\rho y+
c\beta\left(1-\sqrt{1+\|z\|^2/c}\right),\qquad z=\sigma^T\nabla V,
\]

其中σσᵀ=A。此式由一步模型的均值、方差和时钟推导而来；全局解的比较、边界条件及神经近似误差仍取决于具体状态和系数。

## 5. 组合份额如何进入真实协方差

例如两个输出方向d_T、d_A共享上述联合事件，取

\[
S_a=[a d_T,(1-a)d_A],\qquad 0\le a\le1.
\]

则

\[
A_a=a^2d_Td_T^T+(1-a)^2d_Ad_A^T+
ra(1-a)(d_Td_A^T+d_Ad_T^T),
\]

\[
\Gamma^a(V)=a^2(\nabla V\cdot d_T)^2+
(1-a)^2(\nabla V\cdot d_A)^2+
2ra(1-a)(\nabla V\cdot d_T)(\nabla V\cdot d_A).
\]

这才是可以与Merton组合方差结构对应的控制量：两个方向及其交叉项进入同一真实状态过程。随机选择一个完整输出再对动作概率做优化，是另一种控制方式。现有限模型已有共同物理drive与负相关四原子law；要优化连续a仍需真实a接口及其值/导数/最优性验证，当前固定a=1/2不能代替该步骤。

## 6. 一阶弱精度不能由四原子数目自动推出

一般u、v下，标准化Bernoulli变量的三阶矩不为零。因此命题2诚实给出O(sqrt(δ))的生成元误差。若进一步要求所有三阶张量矩为零并有有界四阶导数，Taylor余项可提升到O(δ²)，相应生成元误差为O(δ)。

一个明确的新方案是增加独立对称符号ε∈{−1,+1}，使用εξ；八个原子概率为p_i/2。协方差保持R，所有三阶矩为零。这会改变分支数、完整生成图和资源合同，不能无记录替换当前四原子实验。蒙特卡洛或critic可缓和枚举增长，但须另有统计/近似误差分析。

若discount前的风险/控制映射在一个固定有界值盒上为1-Lipschitz，discount给出sup范数收缩γδ=1/(1+cρδ)。假设Tδ保持该固定闭值盒，c、ρ>0，Vδ为盒内固定点；候选经典解V与Vδ均属于该同一闭值盒及同一函数域，且V满足 `||TδV−V||∞≤C δ^(1+α)`，则三角不等式直接给出

\[
\|V_\delta-V\|_\infty\le
\frac{C\delta^{1+\alpha}}{1-\gamma_\delta}
=\frac{C(1+c\rho\delta)}{c\rho}\delta^\alpha.
\]

当前方差型G0在β·osc(K)<1的盒内具有q_i≥0及Σq_i=1，沿盒内两值向量的线段积分即得1-Lipschitz；再取同一控制域的上确界仍保持此界。该证明无需把值向量加常数移到盒外。Tδ整体对合法常数平移的系数是γδ。使用其它全局延拓则需核其自身条件。一般偏斜四原子对应上述α=1/2；满足额外矩匹配与光滑性时可用α=1。该论证不自动覆盖硬codec造成的非光滑终值或当前fixed-horizon=2实验。

## 7. FIFO、停止和计算费用的共同细化

当前FIFO的真实延迟是AGE×DT=8×.0125=.1，且WAITING、DELTA及注入/释放规则都使用这一物理时钟。只令DT减小而保持AGE=8，会改变实际延迟；保持TAU=.1却仍用8槽队列也会令队列与解析相位参数失配。保持确定延迟的族需要相应增加年龄分辨率，或明确的连续年龄/历史状态；这会改变原400维ABI。

固定8阶段、调整阶段转换率可以构造另一种延迟近似，但其延迟分布不是原确定FIFO，必须另命名。原微观空间扩散的CFL/正性条件也必须随新网格实际核验。

当前每次decision收取固定P=1/2000，现金上限B=1/16。若把N=T/δ次decision硬当作固定T连续细化，decision费用约PT/δ，固定现金无法承载。正确选择是保留这一有限计算事件模型，或者建立有依据的成本率缩放；真实CPU操作的成本不会因把数学δ写小就自动按δ下降。固定entry/reset费用可作为有次数界或正成本约束的脉冲成本，和持续运行成本分开建模。

有限flow horizon=2本身也不是固定正T下δ→0的网格族。要讨论连续极限，应声明随δ变化的时间域、可行控制、所有现金费用和终值规则。保持当前有限问题完全有效，同时将连续模型作为明确的新研究对象推进，更容易复核每一条推导。

## 8. 实施次序与可检验结果

第一步是准确实现当前四原子生成law，225位整数参考及相应HIA固定宽度规格已另文给出。第二步是在固定外部任务分布下完成真实W→初态→联合过程的值和反向，保留hard端点接受门。第三步为无target actor提供足够状态及全部合法动作的价值上界，分离策略误差与law误差。

连续模型随后应显式选择微观路径、条件分布或共同噪声状态，确定三个时间比例、FIFO细化和真实成本单位，再据其一步矩推导HJB/BSDE。HIA在这里可承载质量守恒、CFL检查、固定宽度联合law、完整状态与history所有权及高频控制核；其性能收益仍需实际同语义编译和测量。

本文的局部展开在实数模型中成立。固定binary64精度下，δ过小时状态位移会落入舍入间隔；不能用无限缩小机器浮点DT代替实数极限证明。实际离散精度应与δ的误差预算或固定生产步长共同规定。
