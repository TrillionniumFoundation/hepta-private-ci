# NDU 联合输出控制：时间尺度、HJB 与条件配置解

## 本次结果与边界

encoder 初值、共享生成动力学、全局递归 NDU 和动态资源配置可以形成一致的受控生成模型。关键是让四维配置真正进入同一次联合 forward、联合协方差和成本，并明确每一步效用聚合对应的时间尺度。本包给出离散稳定性、条件连续方程和误差界、指数变换、二次配置 KKT，以及已经完成的解析基准实验。

数值执行前固定的协议为97f70ab4c7b2bcd3251b05b951b55d7209b3bf34，计算源为dff272bb11991cb4fb494de256078081b831eda3；首次完整结果为b6824f604372530dbd4cfeabce4b389732829497，41,263字节。全部接纳比较使用BigInt有理数、正项级数余项和96位逆函数包围；显示小数不参与判断。本次没有模型forward、encoder训练、梯度、原生计算或媒体生成，没有修改J1/J2/J3。

连续配置和递归效用的背景分别见[Merton原文](https://r.jordan.im/download/investing/merton1969.pdf)与[Duffie–Epstein原文](https://web.stanford.edu/~duffie/jstorlinks/de1.pdf)。下述具体结论由明示模型和推导成立，没有把金融自融资、CRRA或可交易资产当作神经模型事实。

## 1. 状态、配置与全局目标

条件输入C含各可用模态；初值与状态可写为

\[
S_0=E_\theta(C,\mathrm{mask}),\qquad
S=(z,\mathrm{input\ memory},\mathrm{output\ state},b,\mathrm{clock}).
\]

有限encoder向量不自动保证Markov充分性。同一表示下若不同历史的未来核不同，就须扩展状态或引入belief。输入只读记忆、缺失模态、既有输出、预算与各模态时钟不应在证明中无依据地省略。

区分动作概率q、实际四路份额w和总强度a：

\[
q\in\Delta(\mathcal A),\quad w\in\Delta_4,\quad a\ge0,
\qquad
(S',O'_1,\ldots,O'_4,R)=F_\theta(S,w,a,\xi).
\]

四路份额使用同一个联合创新xi，进入真实动力学和输出提交。R记录四路工作、共享主干开销和预算变化；实际费用未必是四份额的线性和。固定theta求反馈控制是推理；训练还要让同一theta服务所有根、历史与时段：

\[
J(\theta,\psi)=E_C[V_{\theta,\pi_\psi}(0,E_\theta(C))].
\]

这是条件递归效用的输入平均。如果全局目标还要惩罚不同输入之间的风险，应另加明确注册的外层聚合；不能把该平均和pooled mean–variance混为一谈。

## 2. 离散NDU的单调性、不变域和稳定性

以下固定风险系数kappa>=0。对于概率p与子值v∈I=[ell,u]，定义

\[
C_p(v)=\mu-\kappa\operatorname{Var}_p(v),\qquad \mu=\sum_i p_i v_i.
\]

**命题1。** 当2kappa(u-ell)<=1时，C坐标单调、对sup范数为1-Lipschitz；当kappa(u-ell)<=1时，C把I映回I。

证明：直接微分，

\[
\partial_{v_i}C=p_i[1-2\kappa(v_i-\mu)]\ge0,\qquad
\sum_i\partial_{v_i}C=1.
\]

沿I内连接两组值的线段积分，得到1-Lipschitz。逐项(v_i-ell)(u-v_i)>=0取期望给出Var(v)<=(mu-ell)(u-mu)，从而

\[
C-\ell\ge(\mu-\ell)[1-\kappa(u-\mu)]\ge0,\quad C\le\mu\le u.
\]

现有[0,1]、kappa=1/4满足条件，偏导还>=p_i/2。这是固定条件核下的子值比较，不是随意改变共享参数或合并历史的改进定理。

引入时间尺度

\[
h_\Delta(x)=x+\Delta\rho(x),\qquad \rho'(x)\ge\lambda\ge0.
\]

在RHS属于h_Delta(I)时，逆函数单调且Lipschitz常数不大于L_Delta=(1+lambda Delta)^-1。对同一合法控制集合W(s)，定义

\[
B_\Delta f(s)=\sup_{w\in W(s)}
h_\Delta^{-1}\{\Delta r(s,w)+C_{P_\Delta^{s,w}}(f)\}.
\]

若P是真实非负概率核，则B单调且为L_Delta-Lipschitz；与固定STOP payoff Phi(s)取max不扩大这个常数。这里必须保持相同可行集合和核。一个使I=[0,1]不变的充分条件是rho(0)<=r<=rho(1)、Phi∈I。若费用进入累计成本状态，则应另证终值域。不能通过夹断不合域的值来冒充该证明。

## 3. 固定h细化时间会退化

现有h(x)=9x/8+x^3/64。考虑常状态、无噪声、无费用与running reward，并且不允许提前STOP，终值g>0。分成N步但每步保持同一个h时，

\[
U_0=h^{-N}(g),\qquad 0\le U_0\le(8/9)^N g\to0.
\]

这由h(x)>=9x/8立即得到，完全不需要错误的模型或优化器。要构造一致的另一个时间模型，应显式规定

\[
\rho(x)=x/8+x^3/64,\qquad h_\Delta(x)=x+\Delta\rho(x).
\]

仅Delta=1时等于原h。这个新时间合同不改变任何已完成的J1/J2/J3解释。

## 4. 连续方程与条件误差界

另行定义受控扩散

\[
dS=b_\theta(t,S,w)\,dt+\sigma_\theta(t,S,w)\,dW.
\]

假设控制集紧，系数和测试函数足够光滑，近似核对全部合法w一致满足

\[
E f(t+\Delta,S')=f+\Delta(f_t+\mathcal L^w f)+o(\Delta),
\]
\[
\operatorname{Var}(f(t+\Delta,S'))
=\Delta\|\sigma_\theta^\top\nabla f\|^2+o(\Delta),
\quad
\mathcal L^w f=b^\top\nabla f+\tfrac12\operatorname{tr}(\sigma\sigma^\top D^2f).
\]

统一余项允许取sup。将h_Delta逆展开，继续区域的一致性方程为

\[
V_t+\sup_w\{\mathcal L^wV+r-\kappa\|\sigma^\top\nabla V\|^2-\rho(V)\}=0.
\]

风险项来自真实联合增量；只有各模态边缘分布不足以给出sigma sigma^T。文字token跳变、first-passage/reset与跳跃过程须用相应生成元、边界或重置核，不能未经证明替成光滑扩散。若允许即时STOP，符号约定为

\[
\max\{\Phi-V,\ V_t+\sup_w[\mathcal L^wV+r-\kappa\|\sigma^\top\nabla V\|^2-\rho(V)]\}=0,
\]

并在终端或预算耗尽处V=Phi。

**命题2。** 假设连续候选解V存在，并在整个可达域满足统一单步Bellman残差
||V(t_n)-B_Delta V(t_{n+1})||_infty<=C Delta^2。若实际离散求解每步另有误差eta_n，终端误差epsilon_T，则

\[
e_n\le L_\Delta^{N-n}\epsilon_T+
\sum_{j=n}^{N-1}L_\Delta^{j-n}(C\Delta^2+\eta_j).
\]

证明就是命题1给出的e_n<=C Delta^2+eta_n+L_Delta e_{n+1}后向展开。eta=0、lambda>0时，截断误差为

\[
\frac{C(1+\lambda\Delta)}{\lambda}
\Delta(1-L_\Delta^{N-n});
\]

lambda=0时为C(T-t_n)Delta。这是可用于精度预算的条件界，并不证明一般非光滑HJB存在、比较原理或任意神经近似的统一残差。一阶o(Delta)一致性也不能直接升级为O(Delta^2)局部残差；STOP边界缺少光滑性时，必须单独核实残差或调用另有证明的理论。

## 5. 解析基准及已执行的时间尺度实验

常状态例的连续方程为V_t=alpha V+beta V^3，V(T)=g，alpha=1/8、beta=1/64。对g>0令Z=V^-2，则Z_t=-2alpha Z-2beta，故

\[
V(t)=\left[e^{2\alpha(T-t)}(g^{-2}+\beta/\alpha)-\beta/\alpha\right]^{-1/2}.
\]

g=0时恒为0。这是确定性子问题的解析解，不是完整多模态HJB的解析解。

本次冻结g=3/4、T=1。对exp(1/4)取40阶正项Taylor下界，并以首遗漏项除以1-1/(4·42)上界余项；随后用有理不等式包围逆平方根。连续值约0.6567848728222232。两种递归都实际执行了N=1,2,...,1024的11个预注册网格：

| N | 缩放h的值 | 对解析值误差 | 已证误差上界 | 未缩放h的值 |
|---:|---:|---:|---:|---:|
| 1 | 0.6626258182 | 0.0058409454 | 0.0067504247 | 0.6626258182 |
| 4 | 0.6583487217 | 0.0015638489 | 0.0017590197 | 0.4600928365 |
| 16 | 0.6571829993 | 0.0003981265 | 0.0004445445 | 0.1108021715 |
| 64 | 0.6568848643 | 0.0000999915 | 0.0001114410 | 0.0003881044 |
| 128 | 0.6568349071 | 0.0000500343 | 0.0000557460 | 0.0000002066 |
| 1024 | 0.6567911313 | 0.0000062585 | 0.0000069710 | 正值，小于显示精度 |

源结果的display按18位小数截断，极小正数可显示0；精确有理包围与(8/9)^N g上界一直保留，不把显示零当成精确零。

误差界不是拟合所得。在[0,g]上，0<=V''=rho'(V)rho(V)<=rho'(g)rho(g)。令

\[
C_h=\tfrac12\rho'(g)\rho(g)=63705/8388608.
\]

一步h方程残差至多C_h Delta^2，经过逆函数再乘L_Delta，因此

\[
0\le U_0-V(0)\le
(C_h\Delta/\alpha)(1-L_\Delta^N).
\]

左侧由正凸流的切线下界及逆函数单调性成立。完整有理计算对全部11个N验证了该界。数值约呈一阶收敛，理论依据是残差与稳定性，而不是误差比外推。

## 6. 指数变换：消去梯度平方项的条件

设kappa>0，W=exp(-2kappa V)。直接微分得到

\[
\mathcal L^wV-\kappa\|\sigma^\top\nabla V\|^2
=-\frac{\mathcal L^wW}{2\kappa W},
\qquad V_t=-\frac{W_t}{2\kappa W}.
\]

乘以负数翻转优化方向，继续方程等价于

\[
W_t+\inf_w\left\{\mathcal L^wW-2\kappa rW+
2\kappa W\rho\left(-\frac{\log W}{2\kappa}\right)\right\}=0.
\]

rho=0时，给定合法策略和适当存在、可积条件，固定策略线性方程的条件期望表示为

\[
W^\pi(t,s)=E^\pi_{t,s}
\exp[-2\kappa(\Phi(S_T)+\int_t^T r\,du)].
\]

最大化V等价于最小化指数成本。这个表示属于rho=0的扩散极限；有限一步mean–variance CE一般不等于指数确定性等价。对本项目rho(x)=x/8+x^3/64、kappa=1/4，变换后仍保留

\[
-\tfrac18W\log W-\tfrac1{16}W(\log W)^3.
\]

所以消去梯度平方项并未线性化全部方程。若有STOP，令G=exp(-2kappa Phi)，则W<=G，对应min{G-W, transformed_continuation_operator}=0。该变换不提供真实神经生成器的已求解闭式。

## 7. Merton型配置公式成立的具体条件

固定t,s、p=grad V、H=D^2V。假设真正局部结构为

\[
b=b_0+Bw,\quad r=r_0+r_1^\top w,\quad
\sigma(w)=\sum_i w_iG_i,\quad w\ge0,\quad\mathbf1^\top w=1.
\]

Gi使用同一个联合Brownian坐标系，包含真实相关结构。设

\[
d=B^\top p+r_1,\quad
(A_H)_{ij}=\operatorname{tr}(G_iG_j^\top H),\quad
(A_p)_{ij}=(G_i^\top p)^\top(G_j^\top p),\quad
Q=2\kappa A_p-A_H.
\]

去掉与w无关的项，Hamiltonian为d^T w-w^T Qw/2。Q在simplex切空间1^perp上正定时，目标严格凹、最优份额唯一；半正定时KKT充分但可能不唯一。值函数曲率项-A_H不能被省略，风险惩罚不自动保证凹性。

完整KKT条件是

\[
Qw+\nu\mathbf1-\lambda=d,\quad
\mathbf1^\top w=1,\quad w\ge0,\quad\lambda\ge0,\quad\lambda_iw_i=0.
\]

全内点、Q可逆且下式分母非零时，

\[
w=Q^{-1}(d-\nu\mathbf1),\qquad
\nu=\frac{\mathbf1^\top Q^{-1}d-1}{\mathbf1^\top Q^{-1}\mathbf1}.
\]

只知切空间正定时，直接解带等式约束的块线性系统更一般；Q全空间奇异不等于没有唯一解。负份额必须通过正确活跃面求解，不能截负再任意归一化后称最优。

本次实际精确计算采用一个状态维、四个独立噪声通道Gi=e_i、p=1、H=-1/2、kappa=1/4，因此Q=I：

- d=(2/5,3/10,1/5,1/10)：最优w=d，Hamiltonian=3/20。
- d=(2/5,3/10,1/5,-1/10)：最优w=(13/30,1/3,7/30,0)，nu=-1/30，第四乘子=1/15，Hamiltonian=43/300。
- 把H改为2、d改为0：Q=-3I/2，均匀配置仅给3/16，而任一顶点给3/4；凹二次捷径失效。

全部可行性、驻点、互补条件和所列对照差以有理数核验。这些是条件性的局部数学例，未从真实Hepta模型估计得到。非线性主干、离散token、状态依赖预算和协方差需要对实际Hamiltonian重新求解。

## 8. 接入训练、推理及强基线

推理固定theta，根据状态和剩余预算选w、总强度a与STOP，执行联合forward、观察实际四路提交并更新状态。例如db=-a c(w)dt会引入-a c(w)V_b，预算价格由价值函数内生决定。

训练应让同一个根NDU穿过状态、共享主干、四头与encoder。对于固定h、固定kappa及递归U=h^-1(C_p(v))的可微有限世界，

\[
dU=\frac{\sum_i p_i[1-2\kappa(v_i-\mu)]\,dv_i+
\sum_i[v_i-\kappa(v_i-\mu)^2]\,dp_i}{h'(U)},
\qquad\sum_i dp_i=0.
\]

若采用第2节含running reward的算子，分子还须加入Delta dr。若h本身训练，还须在分子加入-d_theta h(U)；当前注册h固定。机会概率的参数导数不能丢弃，也不能把四个独立头loss相加当作全局递归效用。硬codec、离散选择和STOP边界的代理梯度须单独检验，不能称为真实目标的无偏梯度。

固定theta，若近似continuation value相对真值有统一误差epsilon，求解动作距其近似最大值至多eta，则真值单步贪心损失至多2L_Delta epsilon+eta；再次用稳定性可逐步累积性能差。训练样本上的critic误差不等于全状态统一误差。

若质量约束写成C_i>=0，可采用Lagrangian J+sum mu_i C_i，theta上升、mu投影下降：mu<-max(0,mu-step*C)。这只是机制，非凸网络下不保证全局最优、对偶无间隙或自动可行。候选仍须通过原始全局NDU、所有质量、资源和状态域门。

比较应同时保留固定同theta与同预算共同训练两层：固定配置、自适应单顶点和真正同时配置均使用相同encoder、随机性、codec、费用与质量门；训练候选锁定后才使用未暴露评估样本。实际四路媒体与独立解码属于验收。

J3强对照说明共同训练层不可省略：固定eta=3/4，同时配置相对自适应顶点有约1.903e-6严格优势；双方都在同三候选eta中选择后，最优表达式精确相同。J2数值保留加文本更新虽然可行，也不意味着数值生成已经学会。原结果应持续约束下一轮设计。

## 9. HIA用途及剩余目标

HIA可区分动作概率、实际allocation、状态、联合创新、预算和输出提交的类型，维护共同参数身份与资源守恒，实现有界NDU逆及可核验controller。它不能由类型系统推出语义效用、联合分布、充分状态或训练最优性。

精度应按目标间隔分配。J3强基线增益约1.9e-6，小于Q16的1/65536网格；J1接纳阈值2^-32更小。此前HIA Q16标量执行通过不自动支持这些比较；需要与误差预算相配的更高精度或区间，以及另行验证的完整tensor、encoder、梯度与后端链路。

本包闭合时间尺度定义、条件连续方程和离散误差推导、局部二次配置的适用条件，以及有解析基准的精确实验。真实联合生成动力学、整个共享参数域的可行性、端到端训练、未见数据收益、真实成本和HIA原生全链路仍需各自的实际证据。
