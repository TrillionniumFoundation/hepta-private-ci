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

## 4. root 效用与完整训练梯度

输入在控制前揭示时，可以逐 context 决策；输入揭示前的目标应为

\[
U_{\rm root}=-\eta^{-1}\log E_c[\exp(-\eta V(c))].
\]

E_c[V(c)] 是另一个目标。参数共享、跨输入资源耦合或随机训练选择时，两者会给出不同数值和梯度。

本轮初值桥接原型限定最多两次四模态 refinement，加 STOP 后共有 1+4+16=21 条停止路径。
给定固定输入 law mu、路径概率 q_theta(tau|c)、总成本 C_theta(c,tau)，完整的负 root CE 为

\[
L_\eta=\eta^{-1}\log\sum_{c,\tau}\mu(c)q_\theta(\tau|c)e^{\eta C_\theta(c,\tau)}.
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
它没有解决长序列指数路径空间。硬采样、停止和真正边界事件仍需相应 score/pathwise/event 梯度。
eta=0 是另立的期望 profile，不能把上述除 eta 的式子直接代入零。

当前输出为冻结媒体 encoder 空间的特征，训练的是投影、初值、局部 rates、特征 readout 和 actor；
尚不等于自然音频、图片、视频解码器的联合训练。训练 q 的随机策略与部署 argmax 策略也应分别评价，不能混用其 root CE。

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

## 7. 一手文献支持的范围

[Merton，Journal of Economic Theory，1971](https://www.sfu.ca/~kkasa/Merton_71.pdf)
提供连续时间消费与投资控制的经典结构；[Duffie–Epstein，Econometrica，1992](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)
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
