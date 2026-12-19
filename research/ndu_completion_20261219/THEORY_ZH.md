# NDU 多模态输出控制：联合完成条件、跳跃风险与可检验的策略改进

日期：2026-12-19。用途：hepta-private-ci 的研究与实现契约补充。

## 1. 结论与本轮增量

可以把多模态生成建立为一个受控的联合 forward process：输入 encoder 产生充分的初始信息状态，各类生成算子推进该状态，NDU 对整条输出、执行与资源轨迹递归估值，控制器决定生成内容、模态分配、继续、修订和终止。Merton 的动态规划方法为这一路线提供了成熟的数学组织方式；实际生成技术、联合任务质量、不可逆输出、预算边界和随机事件需要在 Hepta 中独立定义。

本轮在已有共同噪声时钟研究上补充四项可独立检查的结果：

1. 包含联合完成条件、离散事件与停止的标量递归效用控制方程及条件性验证证明。
2. 一个联合输出存在互补性时，当前质量增量停止规则失败的精确反例。
3. 一个均值与方差均正确、仍因遗漏跳跃尾部而选错通道的精确反例。
4. 有限事件递归算子误差如何传递为值函数误差和执行策略损失的明确界。

这些结果用于决定下一轮实现和实验的检查项。一般高维生成系统的全局最优性仍取决于状态闭合、真实转移 law、NDU 适定性和完整优化误差；下面每个结论都列出适用条件。

### 1.1 与已存在工作的关系

实读固定源码：`hepta-private-ci@450722deee992bad518b357eb00d172372e5f2d7` 的 `docs/learning/NDU_FBSDE_SPEC.md`。该文件已经定义任务/记忆/偏好/预算联合状态、候选参数更新、独立学习时间、`Z Sigma = B_cross`、实际执行时长、停止与外部终端观察；其 `closed` 标记限定于所列 specification 条件，不能据此推出运行效果。稳定来源：

<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/450722deee992bad518b357eb00d172372e5f2d7/docs/learning/NDU_FBSDE_SPEC.md>

此前 `ndu_theory_draft.md` 已证明异步共享 Brownian 的过滤反例、同时增益与时间切换的协方差差值，并给出固定风险熵效用下的局部凹 QP。本文直接继承这些区分，不把它们重新计为本轮成果。这里的新增指对已实读材料的补充，不主张外部文献首创。

## 2. Encoder 初值、信息状态与实际控制量

用 `I` 表示文字、声音、图像、视频的初始观测，`J` 表示固定任务及输出要求。运行状态可写为

\[
S_t=(Z_t^{\rm text},Z_t^{\rm audio},Z_t^{\rm image},Z_t^{\rm video},
      H_t,P_t,B_t,C_t,\beta_t).
\]

`Z` 为可继续生成的联合潜状态，`H` 为记忆/缓存，`P` 为允许变化的偏好状态，`B` 为剩余资源，`C` 记录已提交输出及不可逆承诺，`beta` 为有需要时的隐状态 belief。状态必须足以确定合法动作、终止、未来转移和效用；任意低维 embedding 的存在并不自动满足这个条件。精确 belief 一般可能是分布值状态，有限维近似需独立检验。

初值由

\[
S_0=E_\phi(I,J,\varepsilon),\qquad \varepsilon\sim p_0
\]

产生。若 encoder 只产生确定条件向量，可以把初始生成噪声另列为状态。任务条件与生成初始随机性都要保留。控制

\[
a_t=(u_t,d_t,r_t,\vartheta_t)
\]

可包含模态/算力份额 `u`、生成/路由选择 `d`、可行的修订操作 `r`、收费且有界的偏好形成控制 `vartheta`。终止时间另记为 `tau`。这些量与离线 encoder/生成器/actor/critic 权重 `phi,omega,eta,psi` 分开。

### 2.1 输入与训练 target 的信息边界

运行信息为

\[
\mathcal F_t^{\rm run}=\sigma(I,J,\text{截至 }t\text{ 的可见执行结果、合法反馈、已选版本及内部随机数}).
\]

未向系统提供的参考输出 `Y*`、测试标签和未来独立质量评估不属于初始运行信息。训练可以用它们监督 terminal critic、encoder 和生成器；运行时 encoder、动作、allocation 与 STOP 判据必须只依赖 `F_run`。若使用完整答案的特征初始化 forward process，这个实验测量的是答案已知的重建/变换问题，需要独立命名。

一个条件 ODE 生成器 `dZ=v_omega(Z,t,I)dt` 在给定初值与条件后没有连续 Brownian 扩散。初始噪声产生样本多样性，不能因此向每一步另加一个未经建模的 `sigma dW`。离散 token、随机解码、外部反馈和真正扩散生成器可以通过不同事件/噪声模型接入联合过程。Flow Matching 的已发表形式以固定条件概率路径的向量场回归训练连续流；它说明 forward 动力学的可训练构造方式，未给出任务 NDU 的最优控制。[R5]

## 3. 联合输出完成条件先进入控制问题

令 `M_req(J)` 为任务要求的模态集合。定义运行时可验证的结构谓词

\[
\chi_J(S)=1
\]

表示要求的输出已存在、可解码、结构与格式满足任务约束。文本非空、音频可播放、图像有有效尺寸、视频包含实际帧是结构检查的例子。它们只提供对应的结构事实；内容正确、语义完整、时间同步与跨模态一致性由独立任务评价给出。

合法动作应区别 `STOP_SUCCESS` 与 `ABSTAIN/FAIL`：前者仅在 `chi_J=1` 时可用；后者记录真实的未完成状态。运行到截止时间或资源耗尽仍未完成时，终端必须进入明确失败/弃权状态，保留其质量、成本及失败原因。不能将失败输出从评测分母剔除，也不能仅因其成本更小就称为多模态改进。

若任务要求几乎必然完成，则其严格数学约束是

\[
\mathbb P(\chi_J(S_\tau)=1)=1.
\]

在给定预算和随机生成器下，该可行策略集可能为空；这时需要报告不可行，或显式改为批准的成功概率/弃权问题。语义正确性的标签若在运行时不可见，不能作为在线 STOP 的预知条件；可采用可观察的结构条件和经校准的不确定性规则，同时在外部评测中检验语义成功率。

**命题 1（有限软罚分的适用边界）。** 对任意固定有限罚分 `kappa>0`，若合法输出的成本没有已知共同上界，则 `quality-cost-kappa*1_invalid` 不能一般保证合法输出优先。

**证明。** 取两个确定候选：合法候选质量为 0、成本 `C>kappa`；非法候选质量为 0、成本 0。两者目标分别为 `-C` 与 `-kappa`，后者更高。证毕。

在已知有限候选、奖励/成本有界且有已知分离量时，可以推导足够大的罚分；这些额外条件必须成立。对几乎必然完成的要求，允许任意小失败概率的随机策略又带来另一层差别：任何有限平均罚分都可能被更高收益、但仍有正失败概率的策略抵消。实际实现宜先定义可验证的硬合法集合，再在其内部权衡质量、资源和风险。弃权作为独立结果保留。

## 4. 有限跳跃模型下的一般 NDU 方程

以下选择已经固定的标量效用尺度。若系统保留向量效用且没有批准的标量化，必须使用其 Pareto/约束问题，不能直接使用一个标量 `max`。

考虑受控有限活动跳跃过程

\[
dS_t=b(t,S_{t-},a_t)dt+\sigma(t,S_{t-},a_t)dW_t
      +\sum_{j=1}^m\gamma_j(t,S_{t-},a_t)dN_t^{a,j},
\tag{1}
\]

其中 `N^{a,j}` 的可预测强度为 `lambda_j(t,S_{t-},a_t)`，不同跳型无同时跳跃。这里 `b` 是跳跃之间的漂移，跳项使用未补偿计数过程；因此 generator 为

\[
\mathcal L^a v=b^a\cdot Dv+\tfrac12\operatorname{tr}(A^aD^2v)
  +\sum_j\lambda_j^a[v(t,s+\gamma_j^a)-v(t,s)],\quad A^a=\sigma^a\sigma^{a\top}.
\tag{2}
\]

若使用补偿形式的 forward SDE，应同步修改漂移与 generator，不能两次计入跳跃均值。受控强度可在一个支配 Poisson 随机测度上通过 thinning 构造；所有控制仍须符合相同可用信息及可预测性。

给定 admissible `(a,tau)`，递归效用由

\[
-dY_t=g_J(t,S_{t-},a_t,Y_t,Z_t,K_t)dt
      -Z_t^\top dW_t-\sum_jK_{t,j}\,d\widetilde N_t^{a,j},
\qquad Y_\tau=G_J(\tau,S_\tau)
\tag{3}
\]

定义。流成本、偏好形成收费、终端失败和预算边界各按固定单位登记，实际工作量计费一次。正交残差鞅若不能被选定 Brownian/跳跃驱动表示，需扩充模型或保留残差，不能仅改变 `Z` 数值掩盖信息缺失。

对光滑候选 `V`，定义

\[
z_V^a=\sigma^{a\top}DV,\qquad k_{V,j}^a=V(t,s+\gamma_j^a)-V(t,s).
\]

继续区的 Hamiltonian 为

\[
\mathcal H^a[V]=\mathcal L^aV+g_J(t,s,a,V,z_V^a,k_V^a).
\tag{4}
\]

令 `D_J(s)` 为当前允许的终止类型；成功终止受 `chi_J` 约束，允许的弃权/失败有各自明确的终端状态与收益。记 `G_stop_J(t,s)=sup_{d in D_J(s)} G_J(t,Gamma_d(s))`，其中终端状态记录所选类型。没有合法终止类型时省略该障碍项。其障碍方程为

\[
\max\{G_J^{\rm stop}(t,s)-V(t,s),\;\partial_tV+\sup_{a\in\mathcal A_J(s)}\mathcal H^a[V]\}=0,
\quad V(T,s)=H_{J,T}(s).
\tag{5}
\]

`H_{J,T}` 是事前固定的到期结算。如果到期仍可选择合法终止类型，则
`H_{J,T}(s)=G_J^stop(T,s)`；若到期强制进入 deadline 状态，则
`H_{J,T}(s)=G_J(T,Gamma_deadline(s))`。只有 `G_J` 已经包括这些结算时，
才能直接把到期边界写成 `G_J(T,s)`。验证结论的末时刻上界/等号条件也
使用同一个 `H_{J,T}`，避免在证明中改变到期任务。

不允许成功停止的状态不能通过其他终止类型被记录为成功。严格要求几乎必然完成的控制问题应排除失败终止，并检查其可行性；工程上保留的失败退出属于单独声明的终端规则。不可达预算区不进入合法动作集合。瞬时修订如需 impulse operator，修订后的状态必须包含其资源消耗、提交状态和效用结算；一般 NDU 不能无条件用 `V-k` 代替该结算。固定最小间隔、有限次数或有效正成本等条件用于排除无限次瞬时修订。

### 4.1 条件性验证结论及证明

假设 (1) 对所考虑控制适定，(3) 有唯一可积解并满足标量比较性质；控制类允许所需拼接，存在可用的动态规划；候选 `v` 具有 Ito 公式所需正则性、终端/预算边界及局部化后的可积性。跳跃 BSDE 的比较性质须有相应 jump-monotonicity 条件，不能仅凭普通 Lipschitz 常数推出。[R2,R3,R4]

**命题 2。** 若 `v>=G_stop_J` 在允许停止的区域成立，且对每个可行动作有 `v_t+H^a[v]<=0`，则任意可行 `(a,tau)` 的效用不超过 `v`。若一项可行策略在继续时取得等号，并在 `v=G_stop_J` 时按取得该终止收益的类型停止，则其效用等于 `v`，故在所声明策略类中最优。

**证明。** 对 `v(t,S_t)` 使用带跳跃 Ito 公式，Brownian 与补偿跳跃系数正好为 `z_v,k_v`。漂移不等式使该过程成为 (3) 的 supersolution，终止时其值不小于 `G_J`。比较性质给出 `v(t,s)>=Y_t^{a,tau}`。等号策略的漂移与终端都与 (3) 一致，由解的唯一性得到 `v=Y`。证毕。

该命题说明如何验证一个候选解，不把神经网络近似、有限状态实验或局部最优自动提升为该候选解。障碍、跳跃、state closure 和积分条件都是需要实际核对的部分。

## 5. 协方差、innovation 与 Merton 局部子问题

对无跳跃的当前状态，把 `V,p=DV,M=D²V` 固定，一阶动作条件是

\[
\partial_a\mathcal H=(\partial_ab)^\top p
 +\tfrac12\operatorname{tr}((\partial_aA)M)
 +g_a+g_z^\top(\partial_a\sigma)^\top p.
\tag{6}
\]

此处偏导 `g_a` 保留 generator 对动作、成本与偏好形成的显式依赖。局部选择把 `V` 固定，故没有 `g_y*partial_a V`；对参数更新作完整轨迹变分时，则必须恢复 `g_y delta Y`、`g_z delta Z` 和 forward 变化项。

若 `A` 与动作无关，(6) 的显式协方差变化项为零；全局值函数仍由实际动力学和边界决定。一般 `g(z)` 还依赖 innovation 坐标：把 `sigma` 改为 `sigma O` 时，`z` 变为 `O^T z`，应同时用 `g'(z')=g(Oz')` 保持同一偏好语义。只有相应旋转不变的特例才能只看 `A`。

熵效用特例 `g=r-rho||z||²/2` 合并扩散与风险后得到

\[
\mathcal H=b^\top p+r+\tfrac12\operatorname{tr}\{A(M-\rho pp^\top)\}.
\tag{7}
\]

已存在的同时增益模型可在明确的曲率条件下产生严格凹 QP。实际资源时间切换则应平均各通道 generator，私有资源时钟的扩散幅度一般是 `sqrt(u)`。必须以具体 forward 技术识别哪个 law 成立。跨输出状态与 belief/预算状态的协方差会进入 `D²V` 的交叉块；把联合状态压成一个当前平均质量分数，会丢失这种 continuation 效应。

Merton 原问题的可交易资产持仓与财富积累使某些凹效用、规定回报过程下的组合规则可解析求解。[R1] 生成中的预算通常随计算消耗，已交付内容不能任意撤回，音画一致性也不等于资产收益求和。因此，当前可落实的是明确定义后的 Hamiltonian/QP 特例和一般递归控制接口。

### 5.1 全局效用与严格逐模态改善的区别

当前自然数据实验额外要求每个模态的固定 mu 重建质量都严格增加。
这是一项更强的保守研究约束，不是一般 NDU 最优性的必要条件。
直接取当前源码的 `U(q)=sum(q)/8+min(q)/2`，成本相同，事前任务下界
为每个模态至少 0.5。候选 `A=(0.9,0.5,0.8,0.8)` 的效用为 0.625，
候选 `B=(0.8,0.8,0.8,0.8)` 的效用为 0.8。B 满足全部任务下界且
全局效用提高 `7/40`，但第一模态下降，所以严格逐模态门拒绝 B。
确定收益的 entropic CE 等于该收益，因此这个例子也适用该 profile。

一般实现应先规定结构合法性、各模态任务质量下界及其概率含义，再在
相应可行集合内最大化全局 NDU。当前已冻结的 S32 实验保持原门不变；
任何采用其他约束的实验应另行预先定义，不能依据结果事后改门。

## 6. 跨模态互补性与停止：精确反例

考虑两个输出进度 `x,y`，初值均为 0，最多运行 1 个时间单位：

\[
\dot x=u,\qquad\dot y=1-u,\qquad0\le u\le1,
\qquad G(x,y)=xy,\qquad c=0.1.
\]

允许停止，目标为 `xy-c*tau`。对于任意固定运行时长 `tau`，记 `a=integral_0^tau u dt`，则 `x=a,y=tau-a`，故

\[
\max_{0\le a\le\tau}a(\tau-a)=\tau^2/4,
\]

在两通道总投入相等时取得。含停止的全问题因此为

\[
\max_{0\le\tau\le1}(\tau^2/4-0.1\tau)=0.15,
\tag{8}
\]

目标关于 `tau` 为凸二次式，最大值在区间端点取得；比较两端即知最优在 `tau=1`，立即停止的值为 0。该推导也覆盖全部可测 `u`，因为目标仅取决于累计投入。

但在初值 `DG=(0,0)`，任何当前瞬时质量改善减成本都等于 `-0.1`。只按这个即时量与停止的 0 比较，会立即停止。联合 continuation value 能识别先投入两个模态后产生的收益。此例说明为什么要学习任务完成的 continuation，而不能直接把当前 modality score 当作完整值函数。

这里 `G` 的 Hessian 为 `[[0,1],[1,0]]`，具有正负两个特征值。跨模态互补性因而也提醒我们：此前局部 QP 使用的负半定曲率条件须逐模型核对。更一般终端质量可包含同步、相同实体、共同事件顺序和内容一致性；仅拟合各模态边缘分布不能确定这些联合关系。例如两个公平二元输出，完全相等与相互独立具有相同边缘分布，其一致概率分别为 1 与 1/2。

## 7. 跳跃风险：两个条件矩仍不足以决定 NDU

固定 `rho>0` 的 monetary entropic profile，在有限跳跃模型中的 driver 为

\[
g=r-\tfrac\rho2\|z\|^2
 -\frac1\rho\sum_j\lambda_j\bigl(e^{-\rho k_j}-1+\rho k_j\bigr).
\tag{9}
\]

对于 `lambda_j>0`，(9) 满足 `1+(partial g/partial k_j)/lambda_j=exp(-rho k_j)>0`。这直接核对了每个跳跃 successor 方向的局部单调性；在有界 `k` 区间还能得到严格正的共同下界。一般可训练 jump driver 应检查对应条件，而非只限制输出幅度。

把 (9) 与 (2) 合并，跳跃部分正好为

\[
\frac1\rho\sum_j\lambda_j\left(1-e^{-\rho\Delta_jV}\right),
\quad\Delta_jV=V(t,s+\gamma_j)-V(t,s).
\tag{10}
\]

**推导。** 对 `exp(-rho Y_t)` 使用跳跃 Ito 公式。Brownian 修正为 `rho²||Z||²/2`；跳跃补偿为 `sum lambda(exp(-rho K)-1+rho K)`。代入 (9) 后，乘上 `exp(-rho integral r dt)` 的过程成为局部鞅，在相应可积性下得到条件指数效用表示。再与 generator 中的 `sum lambda K` 相消，即得 (10)。

小幅跳跃时，(10) 可展开为 `sum lambda[Delta V-rho(Delta V)²/2+O((Delta V)³)]`。大幅负跳跃的指数项不能用二阶近似保证正确排序。

**命题 3（精确错选例）。** 在时长 1、`rho=1` 时，安全通道输出 0；另一通道输出

\[
R=0.5-5N,\qquad N\sim\operatorname{Poisson}(0.01).
\]

它的均值为 `0.45`，方差为 `0.25`，故均值减半方差为 `0.325>0`。而真实熵效用为

\[
-\log\mathbb E[e^{-R}]
=0.5+0.01(1-e^5)\approx-0.974131591<0.
\tag{11}
\]

**证明。** Poisson 的概率母函数给出 `E exp(5N)=exp(0.01(exp(5)-1))`，代入定义即得。证毕。

本轮用 60 位十进制计算及独立的 Poisson 指数矩级数（0 至 80）交叉核对 (11)，两种计算的 CE 差为 `4e-60`；这是解析数值核对，没有采样训练。

因此即使协方差估计准确，Gaussian CE 也会选错这个已知 law。实际任务中的空输出、关键片段丢失、生成失败与不可逆错误若表现为离散事件，需要明确的事件概率/严重度或完整条件分布估计。此例是解析模型检验，不是自然媒体性能结果。

## 8. 有限事件递归算子的误差与策略损失

部署首先可使用有限事件模型。事件转移记录完整的 `(next state, duration, consumed cost, emitted output, termination)` 联合 law。对于一般 NDU，一步算子应使用实际时段的 BSDE/递归聚合规则；只把平均 duration 代入固定 discount 或仅用一次 `E[next]+g*dt`，需要额外离散化论证。

令 `T_n^a` 是真实的一步递归算子，`T_hat_n^a` 是模型/数值近似，二者使用相同合法状态和动作。假设相关有界函数类在递归下封闭，并且

\[
\|T_n^a f-T_n^a h\|_\infty\le L_n\|f-h\|_\infty,
\qquad\|T_n^a f-\widehat T_n^a f\|_\infty\le\epsilon_n
\tag{12}
\]

对所声明范围内全部状态、动作与 continuation 成立。终端误差为 `epsilon_N`。定义

\[
D_n=\sum_{k=n}^{N-1}\Bigl(\prod_{j=n}^{k-1}L_j\Bigr)\epsilon_k
     +\Bigl(\prod_{j=n}^{N-1}L_j\Bigr)\epsilon_N.
\tag{13}
\]

空积取 1。停止动作可视为通向吸收状态的动作，并纳入同一误差条件。

**命题 4。** 任意同一可行策略在真/近似模型中的值差不超过 `D_n`，最优值差也不超过 `D_n`。若 `pi_hat` 在近似问题中的初始次优性至多 `eta`，则

\[
0\le V_0^*-V_0^{\widehat\pi}\le2D_0+\eta.
\tag{14}
\]

**证明。** 固定策略，分解一步误差为 continuation 误差与算子误差，得到 `d_n<=L_n d_(n+1)+epsilon_n`，从终端向前展开即 (13)。对策略取上确界保持同一误差界。最后插入近似最优值与近似策略值：`V*−V(pi_hat)<=(V*−V_hat*)+(V_hat*−V_hat(pi_hat))+(V_hat(pi_hat)−V(pi_hat))<=2D+eta`。证毕。

在 monetary entropic profile 中，一步条件 CE 单调且平移等变，因此 `L_n=1`：若 `||f-h||<=d`，则 `h-d<=f<=h+d`，单调性与平移等变给出值差不超过 `d`。所以 (14) 为 `2 sum epsilon+eta`。一般 NDU 对 continuation 的敏感性可能放大误差；须使用它的实际 `L_n`，不能直接套用熵效用常数。

(12) 是明确的条件，不会由一组平均预测误差自动推出。实际可以在有限模型上穷举检查；自然媒体需把已覆盖状态、未覆盖状态、统计置信度和外推范围分开。模型误差、critic 误差、数值误差与动作求解误差分别记录，才能知道哪一项真正限制策略改进。

同一可行策略还要求两模型使用相同初态、可用信息、停止规则和可执行
动作；由近似模型误判为合法的动作不能直接套用此界。`eta` 必须实际
控制近似问题中的初始策略次优性；训练集门通过或求得一个局部 QP
不能自动给出 `eta=0`。本轮自然实验没有测得这些全局一致界。

### 8.1 熵效用的一步分布误差界

若两项条件转移 law `P,Q` 互相绝对连续，且逐点满足 `exp(-kappa)<=dP/dQ<=exp(kappa)`，则对任何指数矩有限的同一终端量 `R`，

\[
|\operatorname{CE}_P(R)-\operatorname{CE}_Q(R)|\le\kappa/\rho.
\tag{15}
\]

**证明。** 将密度比界乘上正函数 `exp(-rho R)` 后积分、取对数，再除以 `rho` 即得。若 terminal/收益近似另有一致误差 `delta`，单调性与平移等变再增加 `delta`。证毕。

该条件比只验证前两个矩强得多。它适合解释所需分布控制程度，不等于自然生成器已经满足密度比界。尤其丢失稀有失败的模型可能没有所需支持，必须保留失败事件的观测和未覆盖状态。

## 9. 训练与推理的可实现分工

训练先建立条件联合生成能力和可校准的 transition/terminal estimators，再训练整条任务的 continuation critic 与 actor。初期可冻结基础 encoder/decoder，只学习小型状态融合、allocation、停止和修订头；这些模块的结果需要在同预算、独立输入上比较。跨模态一致性与成功完成应直接进入终端评价，不能用单个模态的内部评分代替。

一个已发表的实现参照是 Transfusion：它在统一 Transformer 中组合文本 next-token objective 和图像 diffusion objective，说明离散与连续输出可以共享模型，并保留模态对应的训练机制。[R6] 扩展到音频、视频及 NDU 控制还需对应的数据、动作和评测；这篇论文不提供 Hepta 全模态系统的结果。

对固定熵效用目标 `J(w)=-(1/rho)log E_{p_w}[exp(-rho R_w)]`，在允许交换微分与积分的条件下，密度形式的梯度为

\[
\nabla_wJ=\mathbb E_{\widetilde p_w}
 [\nabla_wR_w-\rho^{-1}\nabla_w\log p_w],\qquad
\widetilde p_w\propto p_w\exp(-\rho R_w).
\tag{16}
\]

固定基噪声的 pathwise 参数化则通过真实重参数化路径微分；两种表示的路径变化不能重复计算。一般 NDU 的参数梯度还需它自身的线性化/adjoint 方程，`Z` 是 innovation 敏感度而非网络权重梯度。解析 ridge/线性头编辑只解对应的局部回归问题；除非证明目标等价，不能称为全网络 NDU 优化的解析替代。

推理时冻结已选模型及评价语义，encoder 生成初态，控制器反复读取当前状态、生成可行动作、估计联合 continuation、执行选定操作并更新预算/输出状态。小型 actor 可以蒸馏较慢求解器，使每次生成无需完整求解高维 HJB。蒸馏误差与实际 rollout 结果要回到 (12) 的范围检查及独立任务指标。

## 10. HIA 的实现位置与闭合条件

HIA 可承担确定语义的状态更新、单位转换、约束过滤、线性求解、受约束 QP、稳定 log-sum-exp、条件矩累积和小型控制头。完整执行应将状态布局、权重版本、输入可见时点、duration、failure mask 与数值误差绑定。其编译器/运行时是否已支持需要的浮点、张量、GPU/NPU 调度和持久状态，由独立工程审计确认。

性能比较至少区分 encoder/decoder 计算、控制器、数据搬运和调度。控制内核更快能降低相应开销；大模型质量、统计识别和全局优化条件仍由模型与实验决定。

| 阻塞项 | 本轮可复核的推进 | 最终闭合所需证据 |
|---|---|---|
| 联合任务语义与 STOP | 明确 `STOP_SUCCESS`、结构有效性、语义完成与弃权的不同记录 | 真实输出逐样本完整性、独立语义指标、所有失败计入分母 |
| 互补性和 continuation | (8) 的完整解析最优与即时规则失败 | 已实现控制器通过该例，真实任务在同预算下表现出 joint gain |
| forward 噪声/跳跃 law | (9)–(11) 的精确跳跃风险与错选例 | 固定条件重复观测、状态/动作相关事件率、失败严重度与支持核对 |
| 递归求解和误差 | (12)–(15) 的误差传递及策略损失界 | 在声明状态/模型类上给出可支持的误差范围，报告未覆盖部分 |
| encoder 信息与状态闭合 | 可用 filtration、target 隔离、必要联合状态 | 无 target 泄漏，额外历史不再显著改善声明预测/控制任务 |
| 全模态训练与部署 | 生成器、critic、actor、执行及 HIA 的明确接口 | 四模态有效任务、外部分布评测、质量/成本/延迟联合优势 |

本轮解析结果可以直接转为小型确定性/已知 law 的回归用例。自然数据上的收益必须另行测量；若质量未改善或存在空输出，应保留这些结果并修复完成约束与评价接线，再进行有明确新版本的后续实验。

## 参考文献与核验范围

- **R1.** R. C. Merton (1971), “Optimum Consumption and Portfolio Rules in a Continuous-Time Model,” *Journal of Economic Theory* 3, 373–413. DOI: <https://doi.org/10.1016/0022-0531(71)90038-X>. 已核验正式文章，重点为其财富动态和动态规划结构：<https://www.sfu.ca/~kkasa/Merton_71.pdf>。
- **R2.** D. Duffie and L. G. Epstein (1992), “Stochastic Differential Utility,” *Econometrica* 60(2), 353–394. DOI: <https://doi.org/10.2307/2951600>. 已核验作者公开的正式文章：<https://people.bu.edu/lepstein/files-research/SDU1992.pdf>。本文仅引用递归效用与 smooth Markov HJB 的基础关系；本文的跳跃模型另列其条件。
- **R3.** M. Royer (2006), “Backward Stochastic Differential Equations with Jumps and Related Non-Linear Expectations,” *Stochastic Processes and their Applications* 116(10), 1358–1376. DOI: <https://doi.org/10.1016/j.spa.2006.02.009>. 核验出版社元数据与摘要，作为 Brownian/Poisson nonlinear expectation 的来源，不将未逐项核验的完整定理条件代入 Hepta。
- **R4.** N. El Karoui, C. Kapoudjian, E. Pardoux, S. Peng and M. C. Quenez (1997), “Reflected Solutions of Backward SDE's, and Related Obstacle Problems for PDE's,” *Annals of Probability* 25(2), 702–737. DOI: <https://doi.org/10.1214/aop/1024404416>. 核验正式文章的作者公开正文，作为反射 BSDE、停止与 obstacle 问题的基础来源。
- **R5.** Y. Lipman et al. (2023), “Flow Matching for Generative Modeling,” *ICLR 2023*. <https://openreview.net/pdf?id=PqvMRDCJT9t>. 已核验官方已发表 PDF 的索引内容；全文直接打开触发 OpenReview browser check。本轮引用仅涉及 conditional vector-field regression 的公开摘要/引言范围。
- **R6.** C. Zhou et al. (2025), “Transfusion: Predict the Next Token and Diffuse Images with One Multi-Modal Model,” *ICLR 2025*. 正式 proceedings：<https://proceedings.iclr.cc/paper_files/paper/2025/hash/12678c3948153f4bc391f51e2082bd6e-Abstract-Conference.html>。核验官方 proceedings 及正式 PDF 索引。本文只使用其统一离散/连续训练方式，不转用其性能数字为 Hepta 证据。
