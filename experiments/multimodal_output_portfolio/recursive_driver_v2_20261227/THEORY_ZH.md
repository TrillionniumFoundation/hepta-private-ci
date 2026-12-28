# 递归 NDU：单调隐式时间聚合、有限控制与完整导数

## 1. 从原始目标到本轮闭合的数学对象

现有 R2/R3/R4 优化完整生成轨迹的指数矩，属于固定风险参数、加性净收益的 entropic 特例。仓库 `hepta-ndu/src/recursive.rs` 的另一条实现是有界 Q32 零噪声递归。两者之间仍缺少一个明确支持**非线性时间效用聚合**、保留随机联合输出律、可以独立验证的控制求解层。

本轮给出这样的有限模型。encoder 产生初始状态或其条件分布；状态必须包含生成内容、剩余资源、已交付内容与必要的信念信息。每个状态的可行动作有完整的联合 `(reward, successor)` 律，终端值由固定任务合同给出。阶段反向递归同时包含条件风险聚合与非线性时间 driver。推导证明有限模型最优性、全状态策略改进、扰动稳定性及完整导数；代码实现这一声明模型，数值是普通 F64。

自然模态生成器、未知世界模型识别和一般高维 BSDE 仍是另外的研究对象。本轮没有把固定有限表重新称为已经训练完成的全模态大模型。

## 2. 定义与单步隐式方程

固定 `eta > 0`、有限时域与完整可行动作集。给定阶段 t、状态 s、动作 a，其联合原子为 `(p_j, r_j, s'_j)`，其中 p_j>0、总和为1。令

\[
Q_{t,s,a}(v)=-\frac1\eta\log\sum_jp_j
\exp\{-\eta[r_j+v(s'_j)]\}.
\]

联合原子中的回报与后继状态保持相关，不能分别平均后再组合。r_j 是本阶段合同定义的增量净效用；连续时间解释下，常规流收益应随步长缩放，跳跃交付收益则可保留为跳跃量。

固定时间 driver f_{t,s,a}(y)，定义

\[
T_{t,s,a}(v)=y,\qquad y-hf_{t,s,a}(y)=Q_{t,s,a}(v),\quad h\ge0.
\]

实现采用可解释的非线性族

\[
f(y)=c-\rho y-\gamma\tanh y,
\qquad \rho,\gamma\ge0.
\]

效用采用固定的无量纲单位，`tanh` 的尺度为该合同中的1单位；改变尺度需重新指定合同，不能在训练中自由重标度来改善分数。c、rho、gamma 都是外部固定偏好/期间收益参数。动作可以通过合同规定的真实结果改变 driver；控制器不能自行修改评价口径。

这里先形成条件随机未来价值，再求时间聚合的不动点。非线性 gamma>0 时，重复此递归通常不能化成一次终端指数矩。代码明确保留它与原 R3 root-moment 目标的区别。

## 3. 单步存在唯一性与单调性

更一般地，假设 f 连续，且对任意 y_2>y_1 有

\[
f(y_2)-f(y_1)\le-\rho(y_2-y_1),\quad\rho\ge0.
\]

记 H(y)=y-hf(y)。则

\[
H(y_2)-H(y_1)\ge(1+h\rho)(y_2-y_1).
\]

因此 H 严格递增。由这一不等式分别将 y 推向正、负无穷，H 也趋向正、负无穷，故对每个有限 q，方程 H(y)=q 存在唯一解。逆函数单调，且

\[
|H^{-1}(q)-H^{-1}(\widetilde q)|
\le\frac{|q-\widetilde q|}{1+h\rho}.
\]

对 tanh driver，有 `H'(y)=1+h*rho+h*gamma*sech(y)^2`。令 A=1+h*rho、B=h*gamma、D=q+h*c，由 |tanh y|<=1，唯一实根位于

\[
\frac{D-B}{A}\le y\le\frac{D+B}{A}.
\]

原 v1 用这一区间和保留区间的 Newton 更新求根；需要回退时二分。v2 仍采用带二分保护的 Newton，但加入归一化、正根的对数半径、稳定 tanh 尾项和步长终止，详见第10节。F64 的区间端点和残差没有定向舍入，故它们是计算诊断，不能自动充当真值包络。

## 4. 有限时域全局最优与策略改进

终端值为 G。对全部已声明可行动作作反向递归：

\[
V_T=G,\qquad V_t(s)=\max_{a\in A_t(s)}T_{t,s,a}(V_{t+1}).
\]

条件 entropic 聚合对每个后继值单调。H^{-1} 也单调，故 T 对后继值单调。有限集合使每次最大值取得；选择每个状态达到最大值的动作组成确定性 Markov 策略。

证明其最优只需反向归纳。终端处所有策略相同。若任意策略的下一层值不超过 V_{t+1}，则当前策略的动作值不超过在 V_{t+1} 上评价该动作的值，后者不超过当前最大值 V_t。选中的策略逐层取得等号。因此，**该有限声明模型、给定效用合同与可行动作集内**的全部确定性 Markov 策略有可取得的全局最优。它不涉及神经网络参数空间的全局最优化。

若把立即可观察的随机动作抽签放在动作之前，并用同一个单调 certainty equivalent 聚合动作条件价值，随机动作的值不超过最高的确定性动作值，因此随机化不会提高这个无额外均值约束的最优值。带期望计算约束的随机组合是另外的可行域，应使用 R5 的组合分析，不能把这里的纯策略结论直接套过去。

固定旧策略 pi，先求完整 V^pi。只要新策略在**全部可能相关的可行状态**满足

\[
T_{t,s,\pi'(s)}(V^\pi_{t+1})\ge V^\pi_t(s),
\]

同样反向归纳得到 `V^{pi'}_t(s) >= V^pi_t(s)`。只检查旧轨迹访问过的状态不够，因为新策略可能进入新的后继状态。固定 driver、联合转移和 reward 是此比较的前提；更新生成器后须重新评价这些量。

若 encoder 的初始状态已观察，使用 V_0(s_0)。若初始状态有固定条件分布，任何对 V_0 单调的固定根聚合（例如外层 entropic CE）也保持全状态策略改进。不能借此假定 encoder latent 自动是充分 Markov 状态。

## 5. 模型误差、数值残差与价值扰动

同一个概率律下，entropic CE 对 payoff 的 sup norm 是1-Lipschitz。因为 v<=v_tilde+epsilon，单调性与平移等变性给出 Q(v)<=Q(v_tilde)+epsilon，交换两者得绝对值界。因此

\[
\|T_a(v)-T_a(\widetilde v)\|_\infty
\le\frac{\|v-\widetilde v\|_\infty}{1+h\rho_a}.
\]

对动作取最大仍满足最坏动作的该 Lipschitz 界。每层令 `kappa_t=max_{s,a} 1/(1+h*rho_{t,s,a})`，仅扰动终端 epsilon 时，根误差不超过 `epsilon * product_t kappa_t`。这说明稳定性来自单调 driver 的结构，并不需要将步长强行缩小到显式 Euler 的稳定区间。

若单步 continuation CE 的真误差界为 e_q，driver 在有关区间的真误差界为 e_f，求解残差的真绝对值界为 e_r，那么用真实 H 的强单调性可得

\[
|\widehat y-y|\le\frac{e_q+h e_f+e_r}{1+h\rho}.
\]

其中 e_q 可继续分解为下一层误差与联合律/回报误差；既有 TV-payoff 模量可以用于有合法覆盖依据的 entropic 部分。逐层误差按上式反向传播。普通 F64 重新代入得到的残差不是自动成立的 e_r，有限样本范围也不是总体 e_q 的上界。

可验证区间还可以用于保守动作更新：只有新动作值的下界超过旧动作值的上界时才更新。这与已实现的 HIA 整数区间 selector 有结构对应，但浮点 driver、指数和真区间到 u64 的变换还需要自己的覆盖与溢出处理，不能仅凭整数核通过验证就跳过。

## 6. 完整梯度：概率律、回报、续期与隐式 driver

令 `v_j=r_j+V_next(s'_j)`，定义指数倾斜概率

\[
\tau_j=\frac{p_j e^{-\eta v_j}}{\sum_i p_i e^{-\eta v_i}}.
\]

固定 eta 时，完整方向导数为

\[
dq=\sum_j\tau_j\,dv_j-\frac1\eta\sum_j\tau_j\,d\log p_j.
\]

如果 p=softmax(l)，则 `dq/dl_j=(p_j-tau_j)/eta`，而 `dq/dv_j=tau_j`。实现对存储 count 的 logit 扰动采用先扰动 `log(count)` 再归一化的含义；整数观测 count 自身不是可微参数。省略概率律项通常会改变梯度方向。

对 `y-h f(y;theta)=q(theta)` 隐式求导，在 h 固定时

\[
dy=\frac{dq+h\,\partial_\theta f(y;\theta)\,d\theta}{1-hf_y(y;\theta)}.
\]

对本 driver，记 `D=1+h*rho+h*gamma*sech(y)^2`，则

\[
\frac{\partial y}{\partial q}=D^{-1},\quad
\frac{\partial y}{\partial c}=hD^{-1},\quad
\frac{\partial y}{\partial\rho}=-hyD^{-1},\quad
\frac{\partial y}{\partial\gamma}=-h\tanh(y)D^{-1}.
\]

后继状态依赖模型参数时，dv_j 还包括状态路径与续期网络的总导数；离散状态/动作则需要匹配其随机律的处理。argmax 并列点与可行集合变化不应无条件当作光滑层。这里的偏好参数导数用于灵敏度与经外部数据标定的偏好模型，不能允许 actor 任意修改它们以自我奖励。

## 7. 显式步骤的反例与连续时间联系

若错误地使用 `y=q+h*f(q)`，对 q 的导数为 `1+h*f'(q)`。例如 f(y)=-2y、h=1，q 从0增加到1时，显式值从0降到-1，直接颠倒价值次序；隐式值为 q/3，保持次序。对 tanh driver，`h*(rho+gamma)<=1` 是显式单步保持非负导数的充分条件；隐式比较结果不需要这个条件。

连续时间的联系要求明确生成过程及极限。对平滑 V、有限活动跳跃、未补偿的状态跳跃约定、固定动作 a，在小步长条件下将

\[
V_t(s)=H_{t,s,a}^{-1}\left(\operatorname{CE}_\eta[
R_{t,t+h}+V_{t+h}(S_{t+h})\mid S_t=s]\right)
\]

作局部展开，得到对应形式的风险敏感 HJB：

\[
0=\partial_tV+\sup_a\Big\{
b_a\cdot\nabla V+\tfrac12\operatorname{tr}(\sigma_a\sigma_a^T\nabla^2V)
-\tfrac\eta2\|\sigma_a^T\nabla V\|^2+\ell_a+f_a(V)
+\int\frac{1-e^{-\eta[k_a(z)+V(s+\kappa_a(z))-V(s)]}}{\eta}\nu_a(dz)
\Big\}.
\]

跳跃奖励 k 与状态跳变保持联合。若改用补偿跳跃约定，drift 与 driver 需要同时调整。局部一致性展开不等于一般 HJB/BSDE 的收敛证明；还需要正则性或黏性解比较、近似紧性、状态离散误差与边界处理。

一个可独立核对的连续特例是：`dS=sigma dW`、终端 `A*S+B`、`f(y)=c-rho*y`、rho>0。以剩余时间 tau 记值 `a(tau)*s+b(tau)`，有

\[
a(\tau)=Ae^{-\rho\tau},\qquad
b(\tau)=Be^{-\rho\tau}+\frac c\rho(1-e^{-\rho\tau})
-\frac{\eta\sigma^2A^2}{2\rho}(e^{-\rho\tau}-e^{-2\rho\tau}).
\]

离散实现每步对高斯 continuation 的 CE 使用解析值，再用隐式 driver 更新。预定步数8、16、32、64、128、256、512的误差与上述解比较。这只验证该可解特例，并与非线性 gamma>0 的有限模型资格分开报告。

## 8. 验证范围与 Hepta 接入位置

资格脚本冻结随机源2026122708，使用独立80位二分求根与递归枚举，而不是复制生产求解流程：120个 driver 根和四类导数；32个非均匀联合律及概率 logit 梯度；8个含不同动作数的三阶段有限模型，每个穷举24个完整确定性策略；全状态策略改进、终端误差传播、显式反例、非线性递归与单次终端 CE 的差别，以及输入拒绝。

自然 Hepta 接入应由 NDU owner 固定 driver 与效用单位，由 Bellman owner 消费联合转移模型与完整可行动作，由 neuron/encoder 提供足够状态，由实际 runtime 执行生成动作并计费。原有 entropic 动态规划继续服务加性特例；本轮研究原型给出了非线性时间聚合的可复核算法和接口条件。采用真实模型前仍需真实转移估计、全成本预算和独立新输入验证，当前实现不会自行激活生产策略。

## 9. 原 v1 资格结果与文献位置（原件保留）

`original_v1/QUALIFICATION.json` 保存原 v1 全部 120 个根及其四类导数、32 个联合律梯度实例，以及 8 个模型各 24 个完整策略的独立高精度结果。该原始完整资格运行耗时 18.203312957 秒。相对独立 80 位参考，根的最大绝对误差为 3.003462625424124e-15，driver 导数为 6.433073474806458e-15，联合律 logit 梯度为 5.281699723847489e-14，有限模型最优根值为 6.120476317329336e-15。数字只覆盖所存原资格实例；它们不是 v2 新数值实现的运行结果。

第一次资格运行在最后一组“缺失后继”负面输入的测试夹具中出现索引层级错误；原始失败记录保存在 `QUALIFICATION_ATTEMPT_1.json`。修正的是夹具访问的两个列表层级，未将 TypeError 当作预期拒绝，也未放宽比较阈值，随后重新执行完整资格。极端浮点域和接口输入审阅另行开展，不能把普通 F64 容差解释为所有输入的舍入包络。

金融控制的背景是 Merton, R. C. (1971), *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*, Journal of Economic Theory 3, 373–413，原文可见 <https://www.sfu.ca/~kkasa/Merton_71.pdf>。递归效用的背景是 Duffie, D. and Epstein, L. G. (1992), *Stochastic Differential Utility*, Econometrica 60(2), 353–394，原文可见 <https://people.bu.edu/lepstein/files-research/SDU1992.pdf>。本文的有限 count-law、tanh driver 实现、资格实例和资源接口是这里明确给出的构造，不将这两篇文献的金融结论直接改称多模态神经网络定理。

## 10. v2：数值反例、稳定重写与适用范围

独立复核发现 v1 的实数公式与 F64 计算域存在缺口。对 payoff=(0,1)、相等概率，eta=1e-16 时直接计算 `(p-tau)/eta` 给出约 `(0,0.5551)`，正确值约 `(-0.25,0.25)`；最小正 F64 eta 时，CE 也下溢为0，导致单阶段 `{0,1}` 与确定收益0.25之间错选后者。对 h=1e308、rho=0.5、gamma=c=0、q=1e308，真实 rho 导数约为-4，而先乘 h*y 会返回负无穷。h=1、rho=gamma=1e308、q=0 的分母相加溢出又会把可表示的导数5e-309算成0。

还有两类补充反例。首先，当 A=1、B=D=1e16时，v1 按 B 缩放的相对方程残差允许返回35.527136788，而唯一根约17.340725431。其次，大 payoff 跨度并不保证指数矩远离1：count=(2^62,1)、payoff=(0,1)、eta=1 时，真实 CE 约1.3706929663e-19，旧直接矩比会四舍五入为1而失去这个 CE 及占主导原子的 law 导数。所有原始源码、完整资格和原始反例被保留；这些失败不抹去此前适中数值域上的真实通过记录。

### 10.1 小 eta 与稀有原子的稳定计算

令 m=min(v)，d_j=v_j-m，`exprel(x)=expm1(x)/x`，`log1prel(x)=log1p(x)/x`，两者在0处定义为1。取

\[
h_j=-d_j\operatorname{exprel}(-\eta d_j),\quad
H=\sum_jp_jh_j.
\]

于是 `Z=1+eta*H`，且实数恒等式为

\[
q=m-H\operatorname{log1prel}(\eta H),\qquad
\partial_{l_j}q=\frac{p_j(H-h_j)}{1+\eta H}.
\]

这些公式不需要先形成两个接近的概率再除以极小 eta。代码在 `eta*max(d)<=0.5` 使用它们的稳定形式；`exprel-1` 与 `log1prel-1` 直接用收敛级数求和，避免先求接近1的数再减1。

为避免巨大负偏移与正均值相消，再令 k=-H、mu=E[v]。同一 CE 等价于

\[
q=\mu+\sum_jp_jd_j\{\operatorname{exprel}(-\eta d_j)-1\}
+k\{\operatorname{log1prel}(-\eta k)-1\}.
\]

这保存了最小正 eta、payoff 为正负1e307时仍然可表示的风险修正，约负2.4703282292e290。若跨度较大但归一化矩不小于0.5，仍用 `expm1` 累加其与1的偏差，再用 `log1p`；law 导数继续使用归一化前的稳定 h_j 差。矩小于0.5时继续使用移位 log-sum-exp 及原倾斜概率表达式。完全相同的 payoff 直接返回该常数及零 law 梯度。

### 10.2 隐式根与导数缩放

令 S=max(A,B,1)，alpha=A/S，beta=B/S，delta=|D|/S。求正根后恢复 D 的符号。对 y<=1，使用 `alpha*y+beta*tanh(y)-delta`；对 y>1，改写为

\[
\alpha y-\frac{|D|-B}{S}
-\beta\frac{2e^{-2y}}{1+e^{-2y}}.
\]

这样不把已经舍入为1的 tanh 直接用于两个巨大数的相减。sech²也用 `4*exp(-2y)/(1+exp(-2y))^2` 计算，避免 `1-tanh(y)^2` 丢失尾部。

真实正根在 `[0,|D|/A]` 内。若 B>0，令 m0=max(0,(|D|-B)/A)，可再用半径

\[
R=\max\{1,\,1+\tfrac12\log(2B/A)\}
\]

将上端缩至 `min(|D|/A,m0+R)`。证明：写 y=m0+u，若u>=0，则 `A*u <= 2B*exp(-2u)`；所取R满足 `A*R >= 2B*exp(-2R)`，故u<=R。代码通过分别取log避免先算2B溢出。实际端点均为 F64 点计算，仍不构成定向舍入包络。

Newton 方向使用缩放后的导数。若下一点过于接近区间边缘，则二分，从而避免大 B 时大量近乎固定的半单位 Newton 步。停止依据修正步/区间宽度与当前 F64 ulp，而不是允许 B 很大时放大绝对根误差的旧残差阈值。最多256步，失败显式抛出。

令 `Dn=alpha+beta*sech²(y)`，则 `dq=(1/S)/Dn`、`dc=(h/S)/Dn`、`drho=-y*dc`、`dgamma=-tanh(y)*dc`，避免先形成不可表示的 A+B 或 h*y 中间量。真正不可表示的请求导数、RHS、系数与 payoff 跨度会显式拒绝；不会返回无穷导数后宣称成功。旧 `equation_residual_f64` 保留未归一化残差含义，新增归一化残差和 scale 两字段。两个残差和旧 slope 字段都是普通 F64 数值，不是严格真误差界。

### 10.3 资格与声明范围

v2 完整重跑原120根、32个law梯度、8×24完整策略、全状态改进、终端扰动传播和高斯网格；没有减少原覆盖或放宽旧阈值。新增15个极端law和14个极端driver点，使用独立800位计算、从线性下界倍增形成根区间再二分；新增5种不可表示域的明确拒绝，以及最小正eta的错误策略回归。law值/梯度使用128 ulp点比较，根值使用64 ulp点比较，driver导数用8e-12相对误差加32个最小正F64的绝对余量。这些阈值用于已保存的有限点资格，不是对所有输入的数学误差保证。

开发中一次更大gamma的内部检查发现256步未经进度保护的Newton还不够；该次显式失败保存在 `DEVELOPMENT_ATTEMPT_1.json`。原型随后增加区间内部进度保护。稀有count反例保存在 `DEVELOPMENT_ATTEMPT_2_RARE_COUNTS.json`。原v1、v2首次通过资格及其源码快照也分别保留，最终当前源码与 `QUALIFICATION.json` 用 SHA 绑定。

实数递归的存在唯一性、单调性和有限模型最优性与这些点资格分开成立。任何有限F64输入都不自动意味着高相对精度：近乎完全抵消的输出、动作差接近舍入尺度、未知转移律与连续时间离散仍需单独分析。本轮没有声称全F64域均有可验证误差包络，也没有执行 HIA 浮点 backend 或改变真实生成模型。
