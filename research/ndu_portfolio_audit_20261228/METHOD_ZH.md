# 从输入初值到全局递归效用：方法、训练和实现边界

日期：2026-12-28。审计基线为 dcf21de7635ae7f295f87748bee040bc49f62bd5；本轮新增原型单独记账。

**结论：这个构想可以构成严肃的受控生成框架。** 应把多模态生成器视作共享资源下的联合随机系统，以外部固定任务效用评价策略；Merton 提供动态控制的组织方式。是否优于现有模型，要由真实生成、等成本比较和统计校准决定。当前有限联合模型、HCSN 初值桥接与稳健统计分别解决了局部问题，不能拼成“全模态基础模型已经完成”的结论。

## 1. 输入编码成初值，同时保留条件

对文字、声音、图片、视频及观测模态 mask，设

\[
c=E_\phi(x,\mathrm{observed\ mask}),\qquad
S_0=I_\theta(c,\xi,B_0,\mathrm{required\ mask},J).
\]

xi 是生成随机性，B0 是资源预算，J 是冻结任务目标。c 可以作为不可变条件坐标或 cross-attention memory 贯穿过程。仅保留一个压缩初值，需要验证它对生成和控制足够充分；确定初值配确定动力学不会自行产生条件多样性。encoder 提供条件与初态，decoder 才负责把最终状态映射成实际媒体，两者之间的计算分配由反馈策略决定。

联合状态至少包含各模态 latent、文字前缀或已提交片段、neuron/cell 记忆、完成进度、缓存、剩余物理预算、必需交付 mask、偏好状态、模型身份及输入条件。跨模态相关性必须保留。偏好状态 P 与生成状态 X 不同；已有仓内 NDU 的前向 P 不能直接改名为输出生成过程。

若真实状态不可见，应维护 belief b_t=Law(hidden state|已获观测历史)，配套观察模型与滤波。压缩 belief 是否充分是额外问题，不能把未来真实标签或 oracle 动作值放进在线状态。生成进度、机器运行时间、参数训练迭代是三个不同时间坐标；预算须计入编码、控制器、decoder、失败重试和状态维护。

## 2. Merton 类比中的三种权重不能混用

记 a 为一次控制、pi 为反馈策略。所谓 portfolio 权重至少有三种语义。

- 同时混合兼容的随机收益时，噪声为 Sigma a dW，风险确有关于 a 的协方差二次型。
- 分配计算时间 d tau_m=a_m dt 时，独立模态噪声按 sqrt(a_m) 缩放，相应生成元通常对份额线性。
- 随机选一个模态或 cell 时，a 是 categorical action，其概率构成混合 law，不能直接代入同时持有资产的公式。

实际实现也可以离散地选择 refinement、生成顺序、采样参数或合法 STOP。必须先确定控制的物理含义再写动力学。只有额外的凹性、状态结构和约束成立，局部 Hamiltonian 才可能化成 QP；经典逆协方差配比不是通用生成最优解。文字、音频、图像和视频没有天然共同的线性加法空间，也没有金融财富式自融资约束。输出义务应作为可行域，不应允许优化器靠缺交必需模态提高分数。

**命题：随机选路本身不产生 Merton 式分散收益。** 在固定正 eta>0、固定生成 kernel 与 continuation 下，
设有限合法动作 a 的指数矩为 `M_a=E[exp(-eta X_a)]`，且 `0<M_a<infinity`。
若先按概率 w 随机选择一个动作，再获得该动作的结果，则

\[
C_\eta(w)=-\eta^{-1}\log\sum_a w_aM_a
\le \max_a[-\eta^{-1}\log M_a].
\]

这是因为混合指数矩不小于最小 M_a。等号当且仅当所有得到正权重的动作都达到最小 M_a；
多个动作并列时，在它们之间混合也最优，但没有严格的混合增益。
对有限时域、充分可观测状态、可测固定 kernel，以及有界可测的逐步和终端效用，
若每个状态的合法动作集合非空、从固定有限动作字母表中可测选取，且策略类包含全部可测反馈选择、
没有额外的跨路径约束，则可在 Bellman 递推中逐层按固定编号打破并列，构造可测确定反馈。
参数共享的受限神经 actor 未必能够表达这个映射；直接对已训练 actor 取 argmax 仍需单独评价其实际效用。
因此，在这个固定 eta 的未正则化 profile 中，单纯放松为 categorical simplex 不会自动获得优于最佳动作的内点 portfolio。
该结论允许不同输入和不同后继状态采取不同动作，也允许一条轨迹先后完善多个必需输出；
它没有把全部请求都压成同一种输出。风险分散的金融直觉适用于同时组合兼容收益，不能直接搬到随机选一个模态。
若需要内点资源份额，应明确引入真实的同时执行动力学、份额的边际收益/成本、熵或多样性目标，
或跨请求配额等额外约束，并重新求解相应目标。训练探索用的随机 actor 与部署最优动作也应分开评价。

一个精确的语义例子能说明差别：两个独立、同单位的 Gaussian 收益 `Y_1,Y_2~N(1,1)`，eta=1。
单独选择任何一个的 CE 都是 .5；先独立抛硬币随机选择一个，其 law 仍为 N(1,1)，CE 还是 .5。
若实际得到两个收益并线性组合 `(Y_1+Y_2)/2`，均值为 1、方差为 .5，CE 才是 .75。
另一方面，独立 Brownian 的共享计算时钟模型
`dY=sum_m a_m dt+sum_m sqrt(a_m)dW_m`，固定 `a_m>=0,sum a_m=1`，
在一单位时间的均值、方差均为 1，CE 也是 .5。
两套完整生成再线性组合与共享一单位时钟并不具有相同的物理消费；
这个解析例子只区分控制语义，组合的评分含义和完整资源成本仍要明确。

## 3. 一般 NDU：先给适定条件，再谈 HJB

在充分 Markov 状态、标量递归效用和合格 Brownian/跳跃表示下，候选模型为

\[
dU_t=-f_\eta(t,S_t,a_t,U_t,Z_t,K_t)\,dt
+Z_t^\top dW_t+\int K_t(z)\,\widetilde N(dt,dz),\qquad
U_T=G_J(\mathrm{joint\ outputs}).
\]

控制的是 sup_pi U0。portfolio choice 是待优化变量，不能先把“已最优的 portfolio”当作约束再优化效用。若跳跃按有限强度 lambda 和重置 kernel Q 发生，且 b 表示两次跳跃之间的漂移，则

\[
\mathcal L^aV=b\cdot\nabla V+\tfrac12\operatorname{tr}(\sigma\sigma^\top D^2V)
+\lambda\int[V(R(s,z))-V(s)]Q(dz).
\]

对应的光滑候选方程为

\[
\partial_tV+\sup_{a\in A(t,s)}
\{\mathcal L^aV+f_\eta(t,s,a,V,\sigma^\top\nabla V,K_V)\}=0,
\quad K_V(z)=V(R(s,z))-V(s).
\]

这是未补偿前向跳跃的漂移约定；改用补偿前向跳跃必须同步改漂移和生成元。first-passage 的确定边界重置要单列边界匹配，不能冒充随机强度事件。STOP 需要自己的合法收益、obstacle 和终端条件。

解的存在唯一性、积分性、比较原理、可测选择、预算可行性与动态规划正则性均不可省略。非光滑情形需适当 viscosity 框架；向量偏好或一般 martingale 不自动继承上述标量结论。仓内两个 martingale 的联合表示必须明确；若表示不完备，需要正交项。Z 是噪声敏感度，回归应解 Z Sigma=B，只有 Sigma=dt I 才能除以 dt，Z 本身不是模型参数梯度。原规范见 [NDU_FBSDE_SPEC.md](../../docs/learning/NDU_FBSDE_SPEC.md)。

本轮可实际检验的是更窄的固定 eta>0 entropic profile：

\[
C_\eta(r+v;s,a)=-\eta^{-1}\log
\sum_i p_i\exp[-\eta(r_i+v(s'_i))].
\]

它保留 reward 与 successor 的联合配对；两个边际或 mean reward 不足以恢复风险效用。没有额外声明的折扣或成本不能暗中加进此算子。

### 3.1 连续资源控制何时真有 Merton 式二次项

对单独声明的连续 diffusion profile，令
`dS=b(t,S,a)dt+sigma(t,S,a)dW`，累计 reward 为 `integral r dt+G(S_T)`，
目标为固定 eta 的负指数 CE。若存在适用的光滑值函数，其候选方程是

\[
\partial_tV+\sup_{a\in A(t,s)}
\left\{r+b\cdot\nabla V+
\tfrac12\operatorname{tr}(\sigma\sigma^\top D^2V)
-\tfrac\eta2\lVert\sigma^\top\nabla V\rVert^2\right\}=0,
\qquad V(T,s)=G(s).
\]

预算、输出义务和保留条件须进入充分 Markov 状态，定义对应的合法动作和边界。
设 `M=D^2V-eta*grad V*grad V^T`。若控制代表同一兼容状态、同一 Brownian 因子上的同时线性组合，
`sigma(a)=sum_m a_m sigma_m`，则 diffusion 与风险合起来产生

\[
\tfrac12\sum_{m,n}a_ma_n
\operatorname{tr}(\sigma_m\sigma_n^\top M).
\]

不能仅保留负的风险协方差项而删除值函数 Hessian。漂移和即时 reward 对 a 仿射时，
这个二次型在可行方向上的曲率决定局部凹性；`M` 负半定是一个充分条件，额外成本曲率也要计入。
目标保持二次、约束具有相应 QP 形式且上述凹性得到验证时，才能把局部控制写成凹二次优化；
新增非二次成本或非线性约束后，应求解它们实际定义的控制问题。

若 a 表示独立模态的计算时钟，扩散矩阵是块拼接 `[sqrt(a_1)sigma_1,...,sqrt(a_M)sigma_M]`，
协方差变成 `sum_m a_m sigma_m sigma_m^T`，上述项对 a 线性。
此时漂移与 reward 也仿射、可行集为紧多面体时，至少有一个极点最优；
平局可以形成整个最优面，但不存在自动的严格内点分散收益。
Brownian 因子相关时须重新保留交叉项，不能沿用独立时钟结论。

**条件性验证。** 需 SDE 适定、可行的状态边界与 terminal、`V in C^(1,2)`、可测 Hamiltonian 最大化反馈，
并使相应指数过程满足所需可积性/一致可积性条件。
对任何可行策略，以 Ito 公式作用于
`Y_t=exp(-eta*(V(t,S_t)+integral_0^t r ds))`，
其漂移等于 `-eta*Y_t` 乘该动作的 HJB 残差；残差不大于零，所以 Y 是合格的 submartingale。
由 terminal 得该策略的 CE 不超过 V；最大化反馈使残差为零，在 martingale 条件下取等号。
这给出验证逻辑，不自动证明当前神经模型有光滑解、可测可行最优控制或机器误差保证。
本段只处理连续 diffusion；跳跃、真正 first-passage reset 与 STOP obstacle 仍按前文的独立条件处理。

## 4. root 效用与完整训练梯度

输入在控制前揭示时，可以逐 context 决策；输入揭示前的目标应为

\[
U_{\rm root}(\theta)=-\eta^{-1}\log E_{x\sim\mu}[\exp(-\eta V_\theta(x))].
\]

`E_(x~mu)[V_theta(x)]` 是另一个目标。参数共享、跨输入资源耦合或随机训练选择时，两者会给出不同数值和梯度。
这里 mu 固定在原始输入 x 上。全 encoder 训练时，`c_theta=E_theta(x)` 属于可微路径，
不能把随 theta 改变的编码后分布另当成固定 mu，也不能丢掉 encoder 引入的路径及策略 law 导数。

本轮初值桥接原型限定最多两次四模态 refinement，加 STOP 后共有 1+4+16=21 条停止路径。
给定固定原始输入 law mu、路径概率 q_theta(tau|x)、总成本 C_theta(x,tau)，完整的负 root CE 为

\[
L_\eta=\eta^{-1}\log\sum_{x,\tau}\mu(x)q_\theta(\tau|x)e^{\eta C_\theta(x,\tau)}.
\]

在固定有限支持、正概率、eta>0 和可微条件下，令 tilted 权重正比于 mu q exp(eta C)，则

\[
\nabla_\theta L_\eta=
E_{\rm tilted}\!\left[
\nabla_\theta C_\theta+\eta^{-1}\nabla_\theta\log q_\theta
\right].
\]

第一项包含初值、状态动力学、readout 的路径导数；第二项处理策略改变路径 law。
遗漏第二项不能称为全模型训练。全部路径枚举让这个小问题可精确聚合与独立差分核验；
该精确枚举本身不能解决长序列指数路径空间。硬采样、停止和真正边界事件仍需相应 score/pathwise/event 梯度。
eta=0 是另立的期望 profile，不能把上述除 eta 的式子直接代入零。

当前输出为冻结媒体 encoder 空间的特征，训练的是投影、初值、局部 rates、特征 readout 和 actor；
尚不等于自然音频、图片、视频解码器的联合训练。训练 q 的随机策略与部署 argmax 策略也应分别评价，不能混用其 root CE。

### 4.1 从精确枚举扩展到实际路径采样

后续 R3 推导固定有限 H 下的新鲜 on-policy 采样。每一批次内部固定参数、原始输入 law、
外部目标和正风险参数；对参数邻域要求共同路径支持、正概率和合法的微分交换条件。
在 R3 有界 profile 中声明固定成本下界 l 与上界 u，`C in [l,u]`，
令 `W=exp(eta*(C-l))`、`D=grad C`、`S=grad log q`，则

\[
Z=E W,\qquad \nabla Z=E[W(\eta D+S)],\qquad
\nabla L_\eta=\frac{E[W(D+S/\eta)]}{E W}.
\]

有限样本的分子、分母分别可以无偏，二者之比通常有偏。直接对采样后的成本做
`logmeanexp` 自动微分还会遗漏动作 law 的 score 项。固定 eta、l、目标、输入 law 和同一可行参数集时，
Z 与 L 的全局/局部极小点及内点驻点相同；可用无偏的 `grad Z/eta` 样本均值训练，
并把同一 root 风险成本的评价估计单独记录；可用 oracle 时另报真值。两者的优化动态和步长尺度不同，
分别添加相同的参数正则或 weight decay 一般不保持这一等价。

score baseline 必须符合其条件零均值要求。例如固定 b=1 将分子写成
`E[W*D+(W-1)*S/eta]`，期望不变，并使小 eta 极限成为 `E[D+(C-l)*S]`。
它降低该项的范围界，但不自动消除归一化比值的有限批次偏差。
若确需 root 梯度本身无偏，可以在有界正权重条件下使用独立的随机 reciprocal series；
该方案具有随机且无上界的工作量，硬截断会引入可计算偏差。
完整条件、有限批次误差/偏差界、二阶矩及保留反例见
[SAMPLE_TRAINING_ZH.md](../../experiments/multimodal_output_portfolio/sampled_root_training_20261228/SAMPLE_TRAINING_ZH.md)。

实际 HCSN 接线使用独立的
[sampling 原型](../../experiments/multimodal_output_portfolio/initial_state_hcsn_sampling_20261228/model.py)：
一次真实路径执行按被选模态更新状态，累积所选动作和合法 STOP 的 log probability，
到达固定 H 时直接终止；反传保留 encoder adapter、初值、反馈 rates、readout 和 actor 的全部连续依赖。
采样工作随批量和实际轨迹长度增长，省去 `sum(4^k)` 路径枚举；activation 内存、梯度方差、
大模型收敛和自然 decoder 质量仍需单独测量。该原型与通用统计层各自的实际资格结果按对应目录记账。

## 5. HCSN 的具体落点与保持条件

本轮调用已存在的 frozen-rate Erlang affine map，逐元素原式为

\[
b'=d_b b+g a+r_b,\qquad a'=d_a a+r_a.
\]

其中 kappa=.75，lambda=.5+hit，e=.5/lambda，
d_b=exp(-kappa Delta)、d_a=exp(-lambda Delta)，并有

\[
g=\frac{\kappa\,hit}{4}
\frac{e^{-\kappa\Delta}-e^{-\lambda\Delta}}{\lambda-\kappa},
\quad r_a=(1-d_a)e,\quad
r_b=(1-d_b)u_\infty-ge,
\quad
u_\infty=(3call+9put+4e\,hit)/16.
\]

lambda=kappa 时取连续极限 g=kappa hit Delta exp(-kappa Delta)/4。
此处 a 是 readiness 状态，不是上文控制变量。
每次选择一个模态时，先按当时联合状态计算 rates，再在该次 action 内保持不变，更新后重新观察。
这使单步 affine map 与 sample-and-hold 解释一致；未来系数依赖更新后的状态，不能继续宣称整个控制序列具有上游 input-only 系数的并行 scan 性质。
反向传播也必须经过 rates 对状态的依赖。

**命题：反馈选择仍保持局部状态盒。** 对任意固定的
call、put、hit in [0,1]，上述实数 affine map 是三角 ODE

\[
\dot a=\tfrac12-(\tfrac12+hit)a,\qquad
\dot b=\tfrac34\left[(3call+9put)/16+(hit/4)a-b\right]
\]

的非负时间流，保持 `(b,a) in [0,1]^2`。证明只需检查四个边界：
a=0 时导数为 1/2；a=1 时为 -hit；b=0 时非负；
b=1 时至多 `(3/4)(12/16+1/4-1)=0`。
线性 ODE 的唯一流不会穿过向内边界。因此，即使下一次 rates 和模态选择依赖全部历史与联合状态，
只要每次 action 内保持 rates 不变、持续时间非负且有限，任何有限次合法更新仍由归纳保持所有被更新
`(b,a)` 隐状态通道的乘积盒；未选模态保持原值。
初值 sigmoid 落在此盒内，任意合法 STOP 也保留该性质。
这给出了这些隐状态通道有界的实数保证，独立于 actor 是否已训练到最优；
encoder 条件、readout 和其他 cell 记忆不在此盒保证内，额外 reset 或噪声操作需各自满足保持条件。
不过，冻结 rates 的负特征值不能证明反馈映射收缩：其 Jacobian 还包含 rates 对状态的导数。
该命题也不自动覆盖实现中的指数近似和浮点舍入；本轮矩阵指数对照是数值核验。

架构上可把 neuron 放在局部时序状态和通道动力学层，把 cell 放在有类型端口、局部记忆与预算约束层，把 controller 放在跨 cell/模态选择与全局 continuation 层。
不需要给每个 neuron 都嵌入一套完整全局 FBSDE。这个层次对应是实现设计；当前特征原型没有证明所有原生 cell、owner 和自然 decoder 已接通。
参见 [本轮原型](../../experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py)。

## 6. 可先落地的训练与推理闭环

先冻结 generator、目标、状态定义和合法动作，收集完整联合轨迹，在该 epoch 内训练路由 actor 与 continuation。
C2 的完整有限 law 同时覆盖所有 continuation，所以同数据选择候选仍可用 root 下界与 baseline 上界比较：
L_new>U_old+确定效用成本+声明改进余量，是条件性高概率准入保证。
encoder、dynamics 或 decoder 更新若改变条件 kernel，必须新 epoch 或另证参数族统一覆盖；版本标签本身不证明 stationarity。
但初态变化不必然改变条件 kernel：若仅在已完整覆盖、语义不变的固定有限状态中重选可执行初态 e(i)，且输入 law mu 已知、条件 kernel 和目标均不变，可重算 root 初始聚合并复用相同行数据。当前连续可训练初始化没有这个自动保证；新增未覆盖状态或改写状态语义仍须另建相应覆盖条件。
推导和适用范围见 [TRAINING_AND_ADMISSION_ZH.md](../../experiments/multimodal_output_portfolio/robust_joint_20261228/TRAINING_AND_ADMISSION_ZH.md)。

推理时应执行一个真实可行动作、读取真实后继再控制，先用滚动有限时域规划，逐步扩大模型与动作集。
HIA 适合经过测量的预算/掩码检查、状态搬运和合格数值控制内核。
已有整数与受检查缓冲能力不自动提供浮点 tensor、GPU、autodiff 或训练 runtime；
定点 entropic/affine 内核需要误差和动作排序界。应先用明确数学与可复现实验确定热点，再迁移 HIA。

一个可以实际验收的 HIA 数值合同是：固定正 eta、同一完整联合支持、已知 payoff 范围 `[l,u]`，
同时给出归一化概率 law 的误差 `TV(p,q)=(1/2)||p-q||_1<=delta` 与 payoff 误差 `max|x-y|<=epsilon_x`。
这里 x 是实际备份的 `r+v(s')`；对一族 continuation 给统一算子界时，范围须覆盖该族的所有 x，
不能仅用即时 reward 的范围。
entropic 算子的单调性和常数平移性质先给出 payoff 方向的 1-Lipschitz 界；
指数矩的范围为 `[exp(-eta*u),exp(-eta*l)]`，概率误差至多是 delta 乘以该区间长度。
取两个正矩中的较小值作分母，可得

\[
|C_\eta(p,x)-C_\eta(q,y)|
\le\epsilon_x+\eta^{-1}\log\{1+\delta[\exp(\eta(u-l))-1]\}.
\]

这里 `[l,u]` 约束 x；先在同一 x 上比较两个 law，再使用 x、y 的一致误差即可。
若正指数矩的实际数值实现满足 `|M_hat-M|<=rho*M`、`0<=rho<1`，它额外贡献至多 `-log(1-rho)/eta`，
还需累加对数实现本身的绝对误差除以 eta。上述公式按精确 eta 和最终算术写出；
实际乘除、格式转换与 eta 表示误差也必须计入完整局部误差预算。不得把 F64 残差自动当作这些上界。
在固定动作集合、固定联合状态语义和固定 law 下，单步 Bellman 算子也是 sup 范数非扩张的；
局部误差 epsilon_t 若对声明的状态、全部合法动作及 continuation 范围统一成立，则有限 H 步递推满足

\[
E_t\le\epsilon_t+E_{t+1},\qquad
E_0\le\|\widehat G-G\|_\infty+\sum_{t=0}^{H-1}\epsilon_t.
\]

动作值区间还须包括后续误差，可取 `E_t^Q<=epsilon_t+E_(t+1)`。
若某个动作的估值下界严格超过其余动作的估值上界，排序才有保证；
等宽动作值误差 `E_t^Q` 时，估计领先间隔大于 `2 E_t^Q` 是一个充分条件。
逐状态严格排序是保持相同动作的充分条件；即使动作会改变，也能在下面更完整的合同下界定策略效用损失。
这把 HIA 移植的验收对象落到“预算状态机不变、数值误差有界、关键动作排序保持”，
而不是仅凭单个算子更快就声称全局效用提高。当前 Python/F64 原型尚未产出上述全部机器误差界。

### 6.1 近似内核到反馈策略的效用损失

固定有限时域 H、eta、联合状态语义、目标及非空合法 mask。
令真实 action 算子为 `T_t^a v=CE_eta(r+v(S'))`；近似算子对声明可达状态、全部合法动作
和递推实际使用的 continuation 统一满足 `|hatT_t^a v-T_t^a v|<=epsilon_t`。
终端满足 `||hatG-G||_infinity<=epsilon_T`。
以 `hatV_H=hatG`、`hatV_t=max_a hatT_t^a hatV_(t+1)` 递推，
部署策略从同一估计 action table 按固定 tie rule 选最大者。

**命题。** 写 `E_t=epsilon_T+sum_(s=t)^(H-1) epsilon_s`，则

\[
\lVert\widehat V_t-V_t^*\rVert_\infty\le E_t,\qquad
\lVert\widehat V_t-V_t^{\widehat\pi}\rVert_\infty\le E_t,
\qquad
0\le V_0^*-V_0^{\widehat\pi}\le2E_0.
\]

**证明。** 每个真实 action CE 单调、常数平移不变且 sup 范数非扩张。
真实 Bellman max 也非扩张，所以第一界由每层误差 epsilon_t 和终端误差归纳。
由于所选 action 的近似值恰为 hatV_t，同样的归纳适用于固定策略 pi_hat 的真实 CE 评价，得到第二界。
两个界相加，且最优值不小于该可行策略值，即得最后一式。
这没有把每步后续误差重复相加，故是对局部内核误差的线性时域界。

如果仅允许 rho_t 近优的 action，即
`0<=max_a hatQ_t^a-hatQ_t^(pi_hat)<=rho_t`，并保持同一规划/执行语义，则

\[
0\le V_0^*-V_0^{\widehat\pi}\le
2\left(\epsilon_T+\sum_t\epsilon_t\right)+\sum_t\rho_t.
\]

可令估计递推直接使用所选 action 值：其策略评价误差仍不超过 E_t，
相对最优值的低估界另累积 rho_t，而高估界只累积 epsilon_t；这给出一次 rho 累积。
若递推仍取精确估计 max、仅部署选 rho 近优 action，也得到同一最终界。
独立的数值 max 误差应计入 epsilon，不能自动充当一致选择的 rho。
若 action 随机化，需要支持内各动作满足上述 rho 条件，或直接证明混合风险算子的 rho 界；
平均 action value 接近最大值不足以保证 entropic 混合值同样接近。

该界是随机路径下的递归 CE 价值差，不是每条实现路径都具有相同收益差。
固定输入 law 下的外层 root CE 由单调与常数平移保留同一界。
换 kernel、目标、状态含义或规划时域后，旧界不能自动沿用；
若另证同语义上新旧真实 action 算子的统一差至多 kappa_t，可将 epsilon_t 换成 epsilon_t+kappa_t 重新计算，
终端变化单独计入。滚动重规划须符合这套一致递推或另行建立相应误差合同。

## 7. 一手文献支持的范围

[Merton，Journal of Economic Theory，1971](https://www.sfu.ca/~kkasa/Merton_71.pdf)
提供连续时间消费与投资控制的经典结构；[Duffie–Epstein，Econometrica，1992](https://people.bu.edu/lepstein/files-research/SDU1992.pdf) <!-- codespell:ignore bu -->
给出随机微分递归效用的理论基础。本文的生成状态、输出义务和计算资源需要按本任务另行定义。

[Adjoint Matching，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/852f50969a9e523ec41d26f2f68bd456-Abstract-Conference.html)
将 flow/diffusion 的 reward fine-tuning 写成随机最优控制，并强调特定 memoryless noise schedule 的必要条件。
[MPC-Flow，ICML 2026](https://proceedings.mlr.press/v306/webber26a.html)
把 flow 逆问题推理分解为滚动控制子问题，提供某些不需整段轨迹反传的指导方法。
二者支持训练控制与推理控制的可行路线；它们没有证明本仓一般 NDU、HCSN reset 或全模态输出组合已经最优。

## 8. 从特征原型走向自然生成的验证路线

扩展时可让文字前缀对应离散 token 跳跃，让图像或音频 latent 使用其合格的连续流、扩散或离散更新，
让视频状态同时携带帧间一致性与时间进度。这里是待实现的设计，不要求四种输出服从相同噪声或相同时间尺度。
连接它们的是共享条件、联合状态、预算与最终任务效用；混合动力学的局部误差和各 decoder 的交付条件必须分别检查。
如果离散量被连续化，训练便利与真实执行之间的偏差需要测量，不能只展示连续代理的最优轨迹。

训练可按三层推进：先验证条件表示和初值对任务信息的保留，再训练可微的 neuron/cell 状态更新与 decoder，
最后在冻结一轮生成世界后学习资源 actor 并做效用准入。辅助的重建、匹配或一致性损失可以帮助优化，
但它们与固定外部目标的关系要公开，不能在结果不利时重新定义成功。
需要端到端更新时，应保留完整计算图与 law 梯度，并在更新后的模型重新收集对应数据；
控制器训练与世界模型训练不能共用一个过期的条件分布保证。

可证伪实验应预先固定任务、输入拆分、风险参数、失败成本和预算网格，
同时保留直接模型、最强固定 schedule、均匀或随机资源策略、反馈策略。
消融需要分别删除可训练初值、持久条件、联合状态反馈和路径概率梯度，才知道收益来自哪里。
比较应记录真实运行延迟、全部模型与控制器计算、峰值内存、交付完整率和跨模态一致性，
并同时报告 root 效用、平均任务误差以及坏尾部；一个指标提高不能替代另一个指标的保证。

特征误差下降只支持特征域中的结论。自然质量需要真实解码与独立评价，泛化需要未参与选择的数据。
当稳健控制长期拒绝继续，应检查代价来自真实风险阈值、可辨识信息不足还是置信集合过保守，
而不是人为删除不利样本。C2b 已给出相应二原子例子：效用切换坏概率约 .00015003，
固定时点零坏样本确定放行的必要观察数约两万，当前 mixture 的首次放行为 60472；
这些是特定风险模型中的信息量结果，不是全模态模型所需训练规模的估计。
