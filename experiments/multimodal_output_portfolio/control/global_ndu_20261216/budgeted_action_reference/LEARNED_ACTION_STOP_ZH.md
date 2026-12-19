# 四通道预算控制与可学习 STOP：共同历史、梯度与工程协议

## 1. 目标与验证范围

本稿定义一个可以接入现有 initial-gap Hepta reset kernel 的有限期参考模型：四个命名为 T、A、I、V 的机制通道，由同一输入 encoder 初始化；策略选择 refine 某个通道或 STOP；整数预算与固定费用在完整轨迹上记账。四个终端 quality heads 组成预先声明的标量联合效用 G。这些名称尚不代表真实文字、声音、图像、视频生成，工程图的通过也不等于真实模态训练成功。

本稿是实现前的数学与验收协议。没有执行新 oracle、训练或科学 trial；具体参数、固定轨迹观察值和源文件哈希必须在首次工程运行前另行冻结。数学继承 [gap 结构与 Fisher 推导](../gap_structure/README.md) 和 [轨迹 CE 展平](../trajectory_ce_flattening/README.md)。root partition 接口另见 [工程协议](../trajectory_partition/ENGINEERING_PROTOCOL.md)。

采用固定 root input、固定风险参数和固定效用定义。对跨 prompt 共享参数训练，平均 conditional CE 与平均 root partition surrogate 的差别仍然存在，不能由这个参考图消除。

## 2. 预算与奖励的唯一记账顺序

### 2.1 固定的资源量与效用费用

资源量 c 取整数；效用费用 f 取非负实数。两组数值分别冻结，不假设一个 work unit 等于一个效用单位，也不把 work unit 称为实测 FLOPs、MAC、wall time 或内存峰值。

| 字段 | 合同 |
|---|---|
| B | 总整数预算，B >= c_init + c_dec |
| c_init、c_dec | 初始化与一次终端解码的逻辑资源量，非负整数 |
| c_policy | 一次真实策略评估的逻辑资源量，严格正整数 |
| c_j | 通道 j 一次 refine 的逻辑资源量，严格正整数 |
| f_init、f_dec、f_policy、f_j | 对应的固定非负效用费用 |
| H | 最大 reset 访问次数，非负整数 |
| beta | 固定 refine-index 折扣，0 < beta <= 1；gamma_k = beta^k |

初始化恰执行一次；先扣 c_init，并预留 c_dec，得到可支配余额
\[
R_0=B-c_{\rm init}-c_{\rm dec}.
\]
预留不是第二次解码。终端解码恰执行一次，消耗该预留。若初始化前就不满足预算条件，应报告输入不可行，不能伪装成已完成的免费输出。

在已经执行 k 次 refine 的活跃节点，顺序严格为：

1. 若 k=H，或不存在 j 满足 c_policy+c_j <= R_k，则直接强制终止。此处不调用 policy，不扣 c_policy，不收 f_policy，也没有 STOP 的 log probability。
2. 否则调用一次 policy，先扣 c_policy。以剩余金额构造合法 refine 集；STOP 始终合法。合法集合仅由固定整数预算、费用、H 和已经发生的动作标签决定。
3. 若采样 STOP，此次 policy 费用已经发生；立即终止，终止时刻 tau=k，不推进 refine-index。
4. 若采样 refine j，再扣 c_j，执行恰一次该通道 reset，随后 k 增加 1。
5. 在任何终止原因下，运行一次终端四头联合效用与解码，消费预留一次。

以 D 表示真实 policy 调用次数，以 tau 表示 refine 次数。则
\[
D=\tau+\mathbf1_{\{\text{显式采样 STOP}\}},\qquad D\le H,
\]
并且逐路径满足
\[
c_{\rm init}+c_{\rm dec}+D c_{\rm policy}
+\sum_{k<\tau}c_{a_k}\le B. \tag{1}
\]
预算或 H 强制终止的标签是算法的确定结果，不是一次额外 categorical draw。

### 2.2 唯一的轨迹回报

令 D(path) 为发生真实 policy 评估的 refine-index 集。每个 index 最多评估一次；显式 STOP 的 index 包含在该集合中。注册目标为
\[
T=-f_{\rm init}
+\sum_{k\in D(path)}\gamma_k
 \left[-f_{\rm policy}
 -\mathbf1_{\{a_k\ne{\rm STOP}\}}f_{a_k}\right]
+\gamma_\tau\left[G(s_\tau)-f_{\rm dec}\right]. \tag{2}
\]

显式 STOP 在 k 时，其 policy 费用与终端效用都按 gamma_k 计。完成 H 次 refine 后的强制终端按 gamma_H 计。固定费用在固定观察历史下的直接参数导数为零，但其发生概率随策略变化；这部分梯度由完整轨迹 score 承担。

beta 的时钟是已执行 refine 的次数。kernel 的物理 duration t_j 可以学习，但没有被解释为这个折扣的时钟或实测资源时间。若以后改为连续时间折扣或参数相关 beta，风险日程及直接参数导数都必须重新声明。

若 G 始终位于固定 [G_min,G_max]，则一个足够的共同回报域为
\[
\begin{split}
T_{\min}&=-f_{\rm init}
-H(f_{\rm policy}+\max_j f_j)
+\min(0,G_{\min}-f_{\rm dec}),\\
T_{\max}&=-f_{\rm init}+\max(0,G_{\max}-f_{\rm dec}).
\end{split} \tag{3}
\]
这是保守界，适用于 0<beta<=1；它不依赖当前批次样本 extrema。更紧的预算界可以另行证明，但不能直接从整数资源 c 推断效用费用 f 的界。

## 3. 四通道状态与共同观察坐标

encoder 对固定输入 x 产生四组初始量：
\[
b_j=b_j(\theta,x)\in[b_{\min},b_{\max}],\qquad
g_{j,0}=s_g\,{\rm softplus}(h_j(\theta,x))>0,
\]
其中 s_g>0 固定。每个 b_j 在全部重访中是同一个参数函数、同一个缓存量；不能仅要求它们在当前参数点数值相等。

候选通道状态存储当前 gap、最近一次观察 count，以及该共享 barrier；是否访问过可从完整动作历史确定。这里的 count 是 last count，不是累计 reset count。物理 voltage 始终通过
\[
v_j=b_j-g_j
\]
重构。首次访问前，g_j=g_j,0 保留 encoder 梯度。访问后的 g_j 是该通道最近一次观察到的 U，在共同观察坐标下固定；物理 v_j=b_j-U 保留 b_j 的直接导数。

选中 j 时，采用可预测的物理参数 mu、sigma、t，从原 initial-gap law 采样一个联合 (N,U)，然后仅更新该通道：
\[
g_j\leftarrow U,\qquad N_j^{\rm last}\leftarrow N.
\]
其余通道保持原状态，不发生隐含的 idle Brownian 演化。这个“每次仅一个通道活跃”的假设是模型定义的一部分。

mu、sigma、t 与策略 logits 可以依赖完整已观察历史和当前参数，只要在固定历史下可微、无未来信息，且物理参数满足原 law 的合法域与需要的矩条件。它们不要求只依赖被选通道。selected log probability 的导数必须通过完整 encoder 与状态路径传播，例如通过 b_j-U；只对 policy head 最后一层求导会漏项。

共同随机坐标是完整动作标签、每次被选 reset 的联合 (N,U)，以及任何另行声明的随机 encoder/decoder 坐标。N 与 U 不是两个独立 law 因子；四个 quality heads 也不是四份独立轨迹。若 encoder 和 decoder 确定，则它们只有直接路径导数。

## 4. 固定历史上的支持、score 与二阶矩

### 4.1 支持与归一化

对每个固定动作历史，R_k、k 和合法动作集与 theta 无关。可选动作采用
\[
\ell_a=A\tanh(F_{\theta,a}(history)),\qquad
\pi_\theta(a\mid history)=
\frac{e^{\ell_a}}{\sum_{b\in{\cal A}(history)}e^{\ell_b}},
\]
其中 A>0 固定，非法动作的概率为零，合法动作全部正概率。最多五个动作时，合法概率至少为 e^{-2A}/5。实际 F64 实现仍须冻结适中的 A 并验证数值域，不能从实数公式推出任意 A 都安全。

完整轨迹的参考测度是在合法动作前缀、终止原因上的离散并，乘以各 reset 的计数测度与 U>0 上的 Lebesgue 测度。合法前缀集合独立于 theta。原 gap kernel 的归一化、固定坐标可微性、可交换微分与积分及二阶矩条件在本稿中继续作为明确前提；不以“自动微分能运行”代替这些前提。

若 tau<H 且最后真实采样 STOP，
\[
p_\theta(path)=
 \prod_{k<\tau}\!
  \left[\pi_\theta(a_k\mid h_k)
        q_\theta(N_k,U_k\mid h_k,a_k)\right]\,
 \pi_\theta({\rm STOP}\mid h_\tau). \tag{4}
\]
若由预算或 H 强制终止，最后这个 STOP 因子不存在。对固定合法观察历史，全部动作因素和 reset 因素各出现一次。

因此
\[
S_\theta=\nabla_\theta\log p_\theta(path)
=\sum_{\text{真实 policy 调用}}\nabla_\theta\log\pi_\theta(a_k\mid h_k)
+\sum_{\text{refine}}\nabla_\theta\log q_\theta(N_k,U_k\mid h_k,a_k). \tag{5}
\]
随机第一次访问某个通道的时刻、终止时刻 tau 和随机调用次数 D 不需要额外手工 score；它们的概率已经由 (4) 表达。

### 4.2 条件均值为零与完整 Jacobian

在固定合法 history 上，
\[
\mathbb E[S^{policy}_k\mid h_k]=0,\qquad
\mathbb E[S^{reset}_k\mid h_k,a_k]=0.
\]
故同一步 policy/reset 的交叉二阶项为零。把 STOP 后历史扩展为 theta 无关的吸收态，其后 score 均为零；不同时间的增量也构成 martingale differences。在有限二阶矩条件下，
\[
\mathbb E S_\theta=0,\qquad
\mathbb E\|S_\theta\|^2
=\sum_k\mathbb E\|S^{policy}_k\|^2
 +\sum_k\mathbb E\|S^{reset}_k\|^2. \tag{6}
\]
这里所有 Jacobian 都针对完整参数与固定观察历史，包含跨模块共享参数。

设 J_a=nabla_theta ell_a，J_bar=sum_a pi_a J_a，则
\[
\mathbb E[\|S^{policy}\|^2\mid h]
=\sum_a\pi_a\|J_a-J_{\rm bar}\|^2
\le\sum_a\pi_a\|J_a\|^2. \tag{7}
\]
有界 logits 控制输出数值和动作概率，并不自动控制完整 J_a。参考实现可以使用有界状态特征、平滑网络与局部紧参数域提供充分条件；任意光滑历史函数仍可能有不可积的 Jacobian。

### 4.3 首次 gap 与重访 gap 的区别

原 reset score 的 g->0 奇异项沿 gap 方向。为了直接引用旧包络，此处定义物理坐标 y=(v,mu,sigma,b,t)、J_theta=partial y/partial theta、v=b-g，并令 R 是旧物理坐标的非奇异 score 部分。其参数拉回可分解为
\[
S^{reset}_\theta
=J_\theta^\top R
+\mathbf1_{\{N=0\}}\frac{f}{g}\nabla_\theta g,
\qquad 0<f\le1. \tag{8}
\]
这里旧奇异方向 a=(-1,0,0,1,0)，故 J_theta^T a=nabla_theta g。R 的非奇异矩包络及 P(N=0)=O(g) 的常数见 gap 结构证明。工程核使用 z=(g,mu,sigma,b,t)；若改以新坐标的 regular score 记账，须先用 R_new=(partial y/partial z)^T R 转换，不能原样复制旧坐标包络常数。

首次访问时 g=s_g softplus(h)，所以
\[
\frac{\|\nabla g\|^2}{g}\le s_g\|\nabla h\|^2,\qquad
\|\nabla g\|^2\le s_g^2\|\nabla h\|^2. \tag{9}
\]
首次访问时刻随机不改变这个逐固定历史结论。每条轨迹至多有四次“某通道首次访问”。

在同一通道重访时，共享同一个 barrier 且中途无被动演化给出
\[
v_j=b_j-U_{\rm last},\quad
g_j=b_j-v_j=U_{\rm last},\quad
\nabla_\theta g_j=0. \tag{10}
\]
这只消去 gap 奇异方向；mu、sigma、t、b 及终端 voltage 的其余导数仍需保留。非奇异矩包络、负 voltage 矩以及完整神经 Jacobian 的加权矩条件仍要满足。有限 H 不等于任意神经参数下都有统一矩界。

本设计依靠 (9)--(10) 的结构，不依靠“存在 STOP”这一事实。这里的有界 softmax 一般不会令 continuation 概率在 g->0 时趋于零，因而不能用它替代另一个按 gap 衰减的随机 gate 定理。

## 5. 随机终止下的 CE 展平与梯度

令早停后的奖励为零。在 k<H 的活跃节点，阶段奖励定义为：

- 强制终止：G(s_k)-f_dec；
- 显式 STOP：-f_policy+G(s_k)-f_dec；
- refine j：-f_policy-f_j。

前两种情况转入吸收态。H 时只有尚未终止的轨迹获得终端 G(s_H)-f_dec。另加一次根处常数 -f_init，恰好得到 (2)。

因此在已经声明的加性条件 entropic 子类中，令 eta_k=eta_0 gamma_k，使用
\[
V_k={\rm CE}_{\eta_k}(R_k+\beta V_{k+1}\mid{\cal F}_k)
\]
及对应的吸收扩展，则固定策略递归值精确等于根处 CE_eta0(T)。STOP 与 forced termination 都不破坏 tower；关键是阶段奖励与风险日程匹配。一般非线性 NDU aggregator、任意风险日程以及参数相关折扣不由此覆盖。

令 c 为预先固定的 root center，eta>0 固定，
\[
u_\eta(T-c)=-\frac{\operatorname{expm1}[-\eta(T-c)]}{\eta},
\quad
J_\eta=\mathbb E[u_\eta(T-c)],\quad h=e^{-\eta(T-c)}.
\]
在共同坐标、积分微分可交换、所需矩有限的条件下，D_theta=nabla_theta T 给出
\[
\nabla_\theta J_\eta
=\mathbb E\left[hD_\theta
-\frac{h-1}{\eta}S_\theta\right]. \tag{11}
\]
eta=0 则单列 J_0=E[T-c]，梯度为 E[D_theta+(T-c)S_theta]。

T 的路径导数、完整 policy score 和被选 reset score各计算一次。不能同时使用 reparameterized 观察 U 的总导数和固定 U 的 law score。任意随机 decoder 若以后引入，必须增加其 joint law 因子；本确定性四头协议不含该因子。

对于同一个固定 root，J_eta 与 CE_eta(T) 有相同总体排序，且
\[
\nabla J_\eta=Z_c\nabla {\rm CE}_\eta,\qquad
Z_c=\mathbb E e^{-\eta(T-c)}>0.
\]
这不证明非凸训练得到全局解。当前策略类还包含明确的调用合同：只要进入可决策节点，真实执行一次 policy NN 并收取其费用。若另设不调用 NN 的 cheap static STOP baseline，应按它的实际调用路径省去 c_policy 和 f_policy，另行比较；不能假扣它未执行的模块费用，再宣称当前实现优于所有控制算法。有限样本、数值误差、critic、模型误差和控制求解误差仍须分别入账。M 份完整轨迹在同一固定 prompt/参数下条件 IID；轨迹内部允许历史依赖。四个命名通道不能充当 M=4 的独立样本。

如果策略被限定为有限幅度 logits 的随机策略，最优性首先只能相对于该类讨论。单节点有 n 个合法动作、一个最优确定回报 r_star，其余均低 Delta>0 时，最优动作概率至多
\[
\frac{e^{2A}}{e^{2A}+n-1}.
\]
令 alpha=(n-1)/(e^{2A}+n-1)，该类相对于确定性最优动作的 CE regret 至少
\[
\eta^{-1}\log\!\left[1+\alpha\operatorname{expm1}(\eta\Delta)\right],
\]
eta=0 极限为 alpha Delta。若改用 greedy 部署，应单列策略类改变及部署误差，不能把上述限制隐去。

## 6. 最小工程验收协议

### 6.1 冻结动作与预算分支

主 profile 为 B=14、H=4、c_init=c_dec=2、c_policy=1、(c_T,c_A,c_I,c_V)=(2,3,3,4)，beta=9/10。R_0=10；这个预算最多允许三次 refine，不能验证单独由 H 触发的终止。

下表冻结六个动作骨架。它们是 replay 工程 fixture，并非从生产策略 IID 抽出的样本；N/U、参数、效用 fees、root 输入与数值差分步长仍须在候选源码首次运行前登记到 manifest。

| Profile | 固定动作前缀 | 预期终止与关键余额 |
|---|---|---|
| B14/H4 | STOP | 显式 STOP；tau=0、D=1、R=9 |
| B14/H4 | T, STOP | 显式 STOP；tau=1、D=2、R=6 |
| B14/H4 | T, T, T | 余额 1，无法付 policy+refine；tau=D=3 |
| B14/H4 | A, I | 余额 2，无法付 policy+refine；tau=D=2 |
| B14/H4 | V, STOP | 显式 STOP；tau=1、D=2、R=4 |
| B20/H4 | T, T, T, T | tau=D=4；余额 4 仍可 refine，由 H 单独阻止 |

B20/H4 的初始化预留后余额为 16，四次 T 总支出 12，因而真正区分 H guard 与预算 guard。B16/H4 全 T 时两个 guard 同时绑定，不能替代这条隔离 H 的 fixture。

### 6.2 梯度与状态验收

至少检查以下性质，并在同一个冻结 cohort 上保留全部结果：

1. 逐步资源账与 (1) 一致；初始化、decoder 各一次；强制终止没有 policy 调用、费用或 log factor。
2. 每个合法节点的 categorical 概率和为 1，非法动作概率为零；固定观察历史上的 sum_a pi_a nabla log pi_a 为零。
3. 显式 STOP 后没有 reset 调用；未选通道的 gap/count 不变；选择 refine 才更新所选通道。
4. 首次 gap 的梯度存在；重访 gap 在固定 U 坐标下为零；未访问通道的 v=b-g0 与访问通道的 v=b-U 各保留正确路径导数。
5. 完整 log density 与 (4)--(5) 的逐因子重组相同，包含显式 STOP。共享噪声或共享状态不得被重复记成四份独立 score。
6. eta=0 和一个预声明非零 eta 下，完整 encoder、policy、被选物理参数与四头图的梯度，与独立手工 score/path 合成及下述 likelihood-ratio 有限差分一致。
7. G 与 T 的共同域由代码结构验证；不以当前样本最大最小值代替总体范围。
8. 结构应为零的梯度必须保持零；不同 fixture 的可达参数组完成覆盖。不能要求每条短路径上所有参数都非零，尤其未被选 refine 专属的 drift/sigma/time 参数。

对固定完整 replay 路径 omega_i 和参数 theta_0，正确的局部 score-VJP 差分参考为
\[
L_{\rm ref}(\theta)=\frac1M\sum_i
 \exp\{\log p_\theta(\omega_i)-\log p_{\theta_0}(\omega_i)\}
 u_\eta(T_\theta(\omega_i)-c). \tag{12}
\]
固定分母，重新计算 theta 邻域内的完整 log probabilities 与直接 payoff，则
\[
\nabla L_{\rm ref}(\theta_0)
=\frac1M\sum_i[h_iD_i+u_\eta(T_i-c)S_i],
\]
与 (11) 的实现逐样本相同。这个等式适用于 scripted fixtures，用来核工程梯度；只有另外满足 IID 完整轨迹采样合同时，才能再称它为总体梯度估计。

普通 empirical-forward 的固定样本有限差分会漏掉 law 部分；重新抽 categorical、重新 floor 或重新采 U 的差分也不是 (12)。冻结 N/U 后的分支邻域、独立密度计算以及合法 score 坐标必须明确，不能把 crossing branch 的差分失败用放宽容差掩盖。

### 6.3 数值与证据边界

F64 实现出现非法 gap、underflow、overflow、不可用 log density 或域外回报时，保留原输入并将该工程验收记为失败。不能静默丢弃轨迹、补抽直到通过，再称为原 law 的无偏样本。若启用 near-neutral 近似，必须引用已批准的显式误差预算 profile，不能自动把 tiny eta 改成零。

当 M 条训练用轨迹复用一次 encoder 缓存时，实际 reference 调用次数与每条假想部署轨迹的逻辑账本应分别报告；共享计算不改变 (2) 中已注册的每轨迹目标。

实际报告至少记录源文件哈希、完整固定输入、动作与 N/U、逐步预算、停止原因、所有 density 因子、回报重组、误差及合法零梯度。mechanism_channels=4、natural_modalities_executed=0、scientific_trials=0 应清楚区分。新 graph 的实际 Torch 执行回执必须来自本次冻结源码，不能沿用旧固定继续图的通过记录。

## 7. 保留的解析反例

以下是推导中的小型解析见证，本稿没有把它们作为已运行 oracle 计数。

**漏掉 STOP score。** 一个合法两动作节点，pi(STOP)=theta、STOP 回报为 1、refine 回报为 0。取 eta=log 2、c=0，则 J_eta=theta/(2 log 2)，导数为 1/(2 log 2)。若漏掉 STOP 的 log probability，剩余 refine 的 transformed payoff 为零，错误梯度为零。

**参数相关 hard mask。** 令 X~Uniform(0,1) 是已观察坐标，仅在 X<theta 时允许 refine；可用时 STOP/refine 概率各 1/2，refine 奖励 1、STOP 奖励 0。期望奖励为 theta/2，但逐固定 X 对 hard mask 求导几乎处处为零。忽略支持移动会漏掉 1/2 的导数。固定整数预算 guard 避开的是这一类问题，不是任意 learned eligibility 的通用修复。

**首次 gap 被 detach。** 零 drift 下，首次不触发 reset 的概率为 2 Phi(g/(sigma sqrt(t)))-1，其 g 导数严格正。以该事件为奖励时，首次 softplus gap 若被 detach，会错失这一项；重访观察 gap 为固定 U 则是不同的坐标事实。

**barrier 只在一点数值相等。** 旧 b(theta)=b0，新 b(theta)=b0+theta，在 theta=0 数值相等，但重访 gap=U+theta，导数为 1。只有同一个共享 barrier 参数函数才允许使用 (10)。

**STOP 时点。** beta=1/2、费用为零、G恒等于1。现在 STOP 的回报是1，完成一次 refine 再终止的回报是1/2。把二者都按固定 H 支付会改变目标。把终端 G 整体减去2也会反转这两个方案的排序；固定 root center 与改变终端奖励零点不是同一操作。

**decoder 收费重复。** beta=1/2、f_dec=1，其余效用费用为零；现在终止时 G0=3/2，一次 refine 后 G1=9/5。正确净回报为1/2和2/5，选择现在终止。若在终端错误扣两次 f_dec，则得到-1/2和-1/10，选择继续。资源预留与终端一次效用收费必须分开记账。
