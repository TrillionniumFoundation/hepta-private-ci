# 递归 NDU 的模态质量下限：可观察承诺状态、停止边界与条件全局界

状态：仅数学推导、固定源码阅读和原报告的 JSON 字段复核；没有新增模型运行、求解器运行、训练或实验。
本附录不改变当前 A+B 的 B 门、四臂、轮次、预算、旧 hold 或 ungated 对照。本页的固定下限是未来独立方法，不是本轮门槛修订。
新内容是期望约束的有限历史动态规划、Brownian 域内的等价承诺过程、严格对偶缺口，以及质量估计误差的保守可行性与 regret 组合。
已有一般 NDU、encoder 充分性、compute-rate 与全局残差推导按 [R2–R5] 继承；不把这些条件结论写成真实大模型已全局求解。

## 1. 当前原件、两个不同的质量测度

当前固定依据是 ROOT 笔记 [R1]、A+B 源码/合同 [R6–R9] 与实际 verification [R10]。
[R10] 的 16 轮记录均为 CE 门 true、content 门 false、文本固定 μ 增量 0、全部规范路径结构完成；
其中三 gated 臂共 12 次 hold，ungated 臂 4 次 commit。这是对既有字段的读取，不是重算实际输出。
新 margin 候选、本文的新质量下限及新动态规划均不从这些结果获得成功身份。
[R9] 写于执行准备期的“实际待定”是历史状态；本页仅以 [R10] 陈述该次已完成事实。

固定 checkpoint \(\theta\)、可用公开历史滤过 \(\mathcal F^o\)、非预见策略 \(\pi\)、终止时刻 \(\tau\le T\)。
质量向量 \(Q_\tau=(Q_{\tau,m})_{m=1}^4\in[0,1]^4\) 来自实际输出和固定外部评价；\(\Phi_\tau\) 是同一目标的终端净支付。
一般递归目标写为 \(J_g(\theta,\pi)\)。它不是四个质量均值的任意线性代换，也不由各模态边际分布单独决定。
费用单位及在 driver、事件或终端中的位置先冻结，每项只结算一次；已发生但未知的费用不填零。

未来部署约束可定义为
\[
 V_\kappa=\sup_{\pi\in\Pi:\ C_m(\theta,\pi)\ge\kappa_m\ \forall m}J_g(\theta,\pi),
 \qquad C_m(\theta,\pi)=E^{P^{\theta,\pi}}[Q_{\tau,m}],\quad \kappa\in[0,1]^4. \tag{1}
\]
\(\Pi\) 同时保留预算、完成、时限、合法信息和执行权限约束；\(\kappa\) 由外部任务事前确定。
若 checkpoint 也要训练，外层是对可实现 \((\theta,\pi_\theta)\) 优化；下面对给定生成系统的策略定理不自动覆盖该外层。
初始不满足 \(\kappa\) 时，可以另定可行性阶段，但须单独冻结目标、预算和失败条件，不能追溯改判本轮 B 门。

当前代码实际使用另一量：
\[
 C_m^\mu(\theta)=\frac1{8\cdot73}\sum_{\text{固定 train context、规范路径}}q_m(\theta,\text{path}).
\]
μ 在全部规范路径上定义，即使某路径 policy 概率为零也不剔除，不随 STOP 或 policy counts 变化。B 要求四个 \(C_m^\mu(\theta_{\rm new})-C_m^\mu(\theta_{\rm old})>0\)，再与严格 CE 门相交。
它是逐模态严格改进的附加更新类；不是 (1) 的固定下限，也不是一般 NDU 的定义。
[R1] 已给两种反例：B 可拒绝真正的联合 NDU 改进；四个均值提高也可因共同坏尾部而降低风险效用。本页不重分类任何旧结果。

若把 \(C^\mu\) 放进未来训练合同，应明确它是生成器的覆盖约束。冻结实际 path 输出后，仅改动作频率并不改变它。
只有 \(\mu\ll P^{\theta,\pi}\) 且保留精确全历史密度时，才有 \(E_\mu Q=E_{P^{\theta,\pi}}[(d\mu/dP^{\theta,\pi})Q]\)；
零概率路径可能使此式不可用，密度也依赖策略且可能很大。不能把 μ 换成当前 policy law 后仍声称同一门。
每个 context 分别达标、context 混合后达标、部署总体达标是三种约束；8 个训练 context 不提供自然总体保证。

## 2. 状态、可观察性与终止必须先固定

候选决策状态至少保留影响后续 law、菜单或支付的量：
\[
 S_t=(\text{input/profile},\ \text{实际 prefix/decoder mode},\
 \text{latent/generator state},\ \text{clock/budget},\
 \text{requested/complete masks},\ \text{committed/pending owner state},\ \text{必要 belief}).
\]
这是一份语义要求，不是声称当前 16 维或 20 维向量已完整表示以上各项。
隐藏 target、未观察 innovation、未来质量和 eval 标签不能以承诺值或索引的形式进入 actor。
排队后真实时钟会变化；准备时的 remaining budget 不等于永久可行，实际 admission 和截止边界仍须重新核对。
digest 只绑定原件身份，不能代替策略确实消费了其数值，也不能证明 encoder 对所有合法 continuation 充分。

UTF8 完成要由实际 byte 状态决定：合法前缀、待续字节、可用槽、EOS、实际 decode 与 requested mask。
当前 codec 禁首 EOS，payload 为 1..63 字节，在最终槽保留 EOS；合法 Unicode 构造只保证结构，不保证含义或任务质量 [R6]。
STOP 只能在已声明的可停状态使用。预算耗尽、墙钟截止、不可恢复失败应进入各自固定的强制终止边界，不能删除这些分支再归一化。
若预留完成所需预算，必须给真实保守 reserve 和其计费含义；不能以事后成功路径的平均成本代替逐次准入。
当前 A+B 的 horizon 未完成分支保留正概率，净 reward 固定为 \(-1\)，另报 fee 而不再从 \(-1\) 扣一次 [R7]。
本文不擅自把这种分支的四个质量分数全改为零；未来 \(\Phi_{\rm fail},Q_{\rm fail}\) 必须明确冻结。
\(P(\text{完成})=1\) 只约束该 law 的正概率路径；当前 B 要求所有 73 个规范路径完成，范围更强，不能互换。

## 3. 有限历史的精确质量承诺动态规划

**假设 F。** 时间 \(n=0,\ldots,H\)、公开历史、有效一步选择集合均有限。
一个选择 \(c\) 可以是合法的随机动作分配；它固定“实际动作、innovation、输出、费用、下一公开历史”的联合条件 law。
例如分母 16 的合法 count 向量是一种有限选择；随机动作在递归算子内部评价，不先平均已算出的 CE。
公开子历史的概率记为 \(p_n(h'|h,c)\)。不可区分的隐藏分支必须合并后使用同一 continuation 和同一承诺。
每个 \(c\) 有单调、有限且忽略零概率分支的算子 \(\mathcal T_n^{h,c}\)，同一策略的效用由这些算子逐层嵌套定义。
菜单、支付和算子已经对公开历史闭合；这是前提，不是由“有一个 embedding”推出的事实。
策略类允许在不同可观察子历史拼接；固定共享参数带来的跨节点限制若不允许拼接，不在本定理的完整最优类内。

先取终端质量 \(Q_H(h)\) 与终端支付 \(\Phi_H(h)\) 在终结信息中可测。
若评分还含隐藏随机量，可在不可逆 STOP 后追加无任何动作的最终评分分支并使用其联合 law；不得让此前的决策读取该分支。
STOP 后视为吸收终端。所有资源和完成约束已经进入可行动作及终止状态。
对 \(k\in[0,1]^4\)，定义 \(\Pi_n(h,k)=\{\pi:E^\pi[Q_H\mid h]\ge k\}\)，并只在其非空时定义有限值 \(V_n(h,k)\)。

**命题 1。** 在假设 F 下，期望质量约束与下述可观察承诺递归等价，且其最优值就是原受约束历史策略值：
\[
\begin{split}
 V_H(h,k)&=\Phi_H(h)\quad\text{仅当 }Q_H(h)\ge k,\\
 V_n(h,k)&=\max_{c,\ k'(\cdot)}
 \mathcal T_n^{h,c}\big(h'\mapsto V_{n+1}(h',k'(h'))\big),\\
 &\sum_{h'}p_n(h'|h,c)k'_m(h')\ge k_m\quad(m=1,\ldots,4). \tag{2}
\end{split}
\]
每个正概率子历史都必须有 \(k'(h')\in[0,1]^4\) 且 \(\Pi_{n+1}(h',k'(h'))\ne\varnothing\)。
\(k'\) 只对该时刻实际可观察的信息可测；尚有决策时，不得借 context ID、隐藏噪声或 target 区分公开上相同的历史。
STOP 后无动作的最终评分只用于终结结算，不给此前 actor 增加信息。
无可行 continuation 时返回“不可行”；不把 \(-\infty\) 塞入一个只为有限输入定义的数值算子。

**证明。** 任取可行 \(\pi\)。取它的一步选择 \(c\)，对子历史定义
\(k'_m(h')=E^\pi[Q_{H,m}\mid h']\)。全期望公式给 (2) 的质量约束。
子策略在对应承诺下可行，归纳有其效用不大于 \(V_{n+1}(h',k'(h'))\)；单调性给 \(\pi\) 的值不大于右端。
反之，取任一右端可行 \(c,k'\)，在各正概率公开子历史选达到其最优值的可行子策略并拼接。
全期望给根承诺，效用递归给右端值。有限历史和有限一步选择意味着可用策略表有限，子最优可达；
连续写出的 \(k'\) 只筛选这些有限策略表，不凭空增加新的物理输出。两向比较和反向归纳完成证明。□

若改成连续动作或连续随机化域，有限性论证须换成适当的紧致性、可测选择及上确界近似条件；本页没有省略这些条件来声称极值必达。
可在初始混合的实际可观察信息分组上分配承诺，实现总体期望下限；不可观察的 context ID 不得用作子索引。
根部效用仍用同一初始风险算子，不把各组 CE 平均；总体约束也不等于每个 context 独立达标。

**不能每步重置承诺。** 根部两分支各概率 \(1/2\)，之后只能取得质量 0 和 1，根下限 \(1/2\) 可行。
正确子承诺是 0 与 1；在第一个分支重新要求 \(1/2\) 会把原可行策略错误拒绝。
承诺的改变是按事前约束分摊条件期望，不是降低外部 \(\kappa\)，更不授予额外预算或执行权限。

## 4. Encoder、belief 与共享参数的精确边界

把 \(h\) 压成 \(s=\phi(h)\) 后，要继承 (2)，同一 \(s\) 必须保留：
同一合法菜单和终止规则；质量承诺的可行转移；对所有相关 continuation 的递归算子；终端支付/质量的条件联合 law。
仅拟合当前 critic 的一个数、四个均值、有限 bank 无碰撞或重构 MSE 小，均不能代替这些条件 [R3]。
特别是不同隐藏分支映射到同一公开 \(s'\) 时，不能通过不同 \(k'(h')\) 暗中恢复 actor 原本看不见的信息。
严格共同状态可以保留全公开历史；压缩有效性和所损失的最优值必须另有证明或同时覆盖的误差界。

普通 posterior 在受控 hidden-Markov、已知 observation law 且目标确实可分离的模型中可以构成信息态。
一般 \(g_y,g_z\) 的递归效用没有“只要保存 posterior 就充分”的通用结论。
例如未观察累计费用进入 entropic 总收益时，需要相应风险权重与 hidden state 的联合条件信息，而不只是 hidden state 的边际 posterior [R3]。
一般 \(g_z\) 还依赖创新坐标及其与终值的配对；同输出边际不足。正交重命名创新时必须同步变换 driver [R2,R4]。
纯线性期望约束可用 \(E[Q_\tau\mid\mathcal F^o_\tau]\) 替代隐藏的 \(Q_\tau\)；一般递归终值不能直接替成普通条件均值。
未证明这种分离时，只能在完整已定义的公开历史模型中工作，不能把真实 hidden-state HJB 当可部署策略。

**共享参数反例。** 两个已观察子历史 L/R 各概率 \(1/2\)；L 的正确动作为 0，R 的正确动作为 1，正确得 1、错误得 0。
若参数类只能在两历史输出同一动作，最大期望值为 \(1/2\)；可拼接历史策略的值为 1。
因此节点逐个 Bellman 最优可以是共享网络类的严格放松，即使终端质量和预算均已精确。
共享网络、共享生成 head、encoder 和反馈之间的耦合必须作为实现类误差保留；不能把每个子节点换一套权重。
非凸 argmax、F32 量化、integer counts 和实际 bytes 不妨碍有限枚举定义 (2)，但会使权重目标不光滑且可能局部常值。
小的 value error 不推出小的梯度或 Hessian；已有 margin 编辑也只给固定锚点的实际合法间隔，不是全树可微最优证明。

## 5. 连续模型：期望下限等价于可行的鞅承诺

本节限定完全观察或已证明分离的 Brownian 模型，滤过具有相对所用 \(W\) 的鞅表示性质。
允许独立初始信息；额外创新若不由 \(W\) 表示，必须增加相应鞅/跳跃项，不把它默认为零。
固定策略使 forward 适定，\(\tau\le T\) 为有界 stopping time，\(Q_\tau\in[0,1]^4\) 可测。
先给与具体 \(g\) 无关的可行性命题；质量承诺的 martingale 不是 BSDE 的效用 \(Y\)。

**命题 2。** 对固定 \(\pi\)，\(E_t^\pi[Q_\tau]\ge k\in[0,1]^4\) 当且仅当存在有界真鞅
\[
 K_s=k+\int_t^{s\wedge\tau}\zeta_r\,dW_r,\qquad
 K_s\in[0,1]^4,\qquad K_\tau\le Q_\tau,\qquad \zeta\in H^2. \tag{3}
\]
其中 \(k\) 可为 \(\mathcal F_t\)-可测；\(\zeta\) 必须对同一合法信息适应。
这是条件期望约束；若根部只要求总体下限，应在可观察初始信息上选 \(k_0\) 且 \(E k_0\ge\kappa\)，不能无声明地对每个初始状态强加同一 \(\kappa\)。

**证明。** 由 (3) 和可选停止，\(k=E_tK_\tau\le E_tQ_\tau\)。
反向令 \(u_m=E_tQ_{\tau,m}\)。若 \(u_m>0\)，设
\(K_{s,m}=(k_m/u_m)E_sQ_{\tau,m}\)；若 \(u_m=0\)，可行性给 \(k_m=0\)，取 \(K_{s,m}=0\)。
每个比例在 \([0,1]\) 且为 \(\mathcal F_t\)-可测，所以 \(K\) 是有界真鞅、初值正确、终值不超过 \(Q_\tau\)。
鞅表示给 \(\zeta\)，有界性给平方可积。□

(3) 是存在性等价，不是通过数据已估出所有条件均值或得到可执行 \(\zeta\)。
辅助 \(\zeta\) 一般没有事前统一点态上界；强行截断会改变可行类，产生另一个误差项。
其 state constraint 在 \(K_m=0,1\) 和终止边界处很重要。原始文献 [P3] 正是通过增广状态/控制处理期望损失，并指出无界辅助控制与边界的困难；
以下自证只使用 (3)，不借该文替本多模态模型宣称已获一般 PDE 唯一性。

### 5.1 同一递归目标的条件 HJB / STOP 形式

令 \(S\in\mathbb R^d,\ W\in\mathbb R^r,\ \sigma\in\mathbb R^{d\times r},\ \zeta\in\mathbb R^{4\times r}\)：
\[
 dS_s=b(s,S_s,a_s)\,ds+\sigma(s,S_s,a_s)\,dW_s,\qquad
 dY_s=-g(s,S_s,Y_s,Z_s,a_s)\,ds+Z_s^\top dW_s,\quad Y_\tau=\Phi_\tau. \tag{4}
\]
给定策略的充分条件沿 [R2]：forward Lipschitz/增长条件；scalar \(g\) 对 \(y,z\) 全局 Lipschitz；
终值、\(g(\cdot,0,0)\) 及解具有所需可积性。这给 prescribed-policy 的唯一 BSDE，不自动给控制最优值的光滑性。
二次 entropic driver 属另一条件类；本页不用其代数形式冒充全局 \(g_z\)-Lipschitz。
若费用按时间累计，可把真实剩余预算 \(B\) 的 \(dB=-c(s,S,a)ds\) 与 clock 一起并入 \(S\)；未知成本不能当 \(c=0\)。

在同一可行域上定义 \(v(t,s,k)=\sup Y_t\)，控制为 \((a,\zeta)\)，满足 (3) 与原全部约束。
若已经具备 DPP、合适的 \(C^{1,2}\) 解、可测最优选择、viability 和验证所需可积性，则继续域内的方程为
\[
\begin{split}
0=v_t+\sup_{(a,\zeta)\ {\rm viable}}\{&
 b\!\cdot D_sv+\tfrac12\operatorname{Tr}(\sigma\sigma^\top D_{ss}^2v)
 +\operatorname{Tr}(\sigma\zeta^\top D_{ks}^2v)
 +\tfrac12\operatorname{Tr}(\zeta\zeta^\top D_{kk}^2v)\\
 &+g(t,s,v,\sigma^\top D_sv+\zeta^\top D_kv,a)\}. \tag{5}
\end{split}
\]
交叉项的维度为 \((d\times4)(4\times d)\)；\(Z=\sigma^\top D_sv+\zeta^\top D_kv\)，不能漏掉承诺噪声项。
辅助承诺不改变物理 forward、费用或评价偏好；它记录根期望约束如何由公开历史履行。

在 STOP 支付与质量已由当前充分状态确定、且 completion 合法、\(k\le Q_{\rm stop}(s)\) 时，障碍为
\(\max\{\Phi_{\rm stop}(s)-v,\ v_t+\sup\mathcal H\}=0\)。
不可 STOP 的点不放该障碍；若终止评分仍有随机性，应使用其正确终止算子及条件质量，而非套此确定边界。
强制 deadline/预算边界按既定 complete/fail 支付结算，并保留其质量约束不可行的可能。
不把未完成轨迹删去，也不为数学不可行状态补造执行权。

**条件验证。** 对任一可行 \((a,\zeta)\)，(5) 给 \(v_t+\mathcal H^{a,\zeta}\le0\)。
Itô 公式把沿轨迹的 \(v\) 写成 driver \(g+D\) 的 BSDE，其中 \(D=-(v_t+\mathcal H^{a,\zeta})\ge0\)。
配合每个合法终止边界 \(v\ge\Phi\) 和 scalar comparison，得到 \(v\ge Y^{a,\zeta}\)。
若选择器达到 Hamiltonian 上确界且在对应 STOP/强制边界取等号，则 \(D=0\)、终值一致，给 \(v=Y\)。
这里的解、边界条件和可积性是明确的前提；没有证明带无界 \(\zeta\) 的状态约束 PDE 总有这种解。
viscosity 唯一性还需相应 comparison，边界极限也可能需单独处理；不能只写 (5) 就宣布全局训练收敛。

真实 byte/UTF8/owner 事件带离散跳转，必须接已冻结的单调事件算子或含跳跃的模型。
(5) 仅描述固定连续模式，不是已证明的真实 decoder 连续极限。
Duffie–Epstein 的递归效用与 Bellman 条件 [P1] 支持这种研究方向，但不替代这里的公共信息、质量承诺和跳转适定性义务。

## 6. 拉格朗日上界、严格对偶缺口与 driver 的正确改变

对 (1) 及固定 \(\lambda\ge0\)，令
\[
 D_\kappa=\inf_{\lambda\ge0}\sup_{\pi\in\Pi}
 \{J_g(\pi)+\lambda^\top(C(\pi)-\kappa)\}.
\]
**命题 3。** \(V_\kappa\le D_\kappa\)；任何已证明可行策略的真实 \(J_g\) 都是 \(V_\kappa\) 的下界。
证明：可行策略使乘子项非负，逐个 \(\lambda\) 取上确界，再取下确界即可。□
没有凸性、闭性及相应约束资格，不能把该上界宣称为等值，也不能因找到乘子就宣称全局最优。

**严格缺口的解析反例。** 一阶段在 A/B 间抽签，选 B 的概率 \(p\in[0,1]\)。
A 的终端支付为 1、质量为 0；B 的支付为 0、质量为 1；目标为 entropic CE，质量下限 \(\kappa=1/2\)。
\[
 J(p)=-\eta^{-1}\log((1-p)e^{-\eta}+p),\quad
 V_{1/2}=J(1/2)<1/2,\qquad \eta>0. \tag{6}
\]
\(J\) 严格下降且凸，故受约束最优 \(p=1/2\)。
对每个 \(\lambda\)，\(J(p)+\lambda(p-1/2)\) 凸，区间最大值在端点：
\(\max\{1-\lambda/2,\lambda/2\}\)。其下确界在 \(\lambda=1\) 为 \(1/2\)，严格大于 (6)。
即使允许全部初始随机化，原真实风险评价也不等于先把 A/B 的已算效用线性混合。
这是手工构造的单阶段模型，不声称真实网络已能实现它。

将根辅助目标 \(J_g+\lambda^\top E Q\) 改成“原 driver 不变、终端换成 \(\Phi+\lambda^\top Q\)”一般也不等价。
对固定策略，在 (4) 的同一滤过下令 \(M_s=E_sQ_\tau,\ dM_s=H_s\,dW_s\)，并设
\[
 \widetilde Y=Y+\lambda^\top M,\quad
 \widetilde Z=Z+H^\top\lambda,\quad
 \widetilde g(s,y,z)=g(s,S_s,y-\lambda^\top M_s,z-H_s^\top\lambda,a_s). \tag{7}
\]
直接代入得到 \(\widetilde Y_\tau=\Phi_\tau+\lambda^\top Q_\tau\)，且
\(\widetilde Y_t-\lambda^\top\kappa=Y_t+\lambda^\top(E_tQ_\tau-\kappa)\)。
因此一般 driver 必须同时保留质量鞅及其创新项；\(M,H\) 又来自同一策略，不是任意独立可调的 critic。
式 (7) 是代数恒等式，不是已经识别了这些过程，也不允许删掉 \(g_y/g_z\) 的影响后作未经证明的乘子训练。
对一般递归目标，日后若直接改 g 来奖励质量，应明确那是重新定义偏好或另有等价证明。

## 7. 时间一致性：两种不能被状态字段名称掩盖的失败

**非矩形歧义。** 不确定参数 \(\vartheta\in\{0,1\}\) 在开始固定，两期成本为 \((\vartheta,1-\vartheta)\)。
原耦合类的总成本恒为 1，故最坏总成本也是 1。
若逐期重新选择最坏 \(\vartheta\)，可第一期取 1、第二期取 0，得到成本 2；这条拼接 law 不在原类中。
需要保留共同潜变量/后验耦合，或明确采用对条件拼接封闭的 rectangular 不确定类；后者改变模型，不能冒充原类的精确 Bellman。
[P4] 的多先验递归研究给出矩形性与动态一致性的联系，本反例由本页直接计算。
效用 law 的歧义与质量约束的 law 也须同域；若要求每个 prior 都达标，单个 nominal 期望承诺不足。
未结算 pending 事件可能同时影响未来成本、菜单与共同噪声，不能在节点处丢弃后重取独立最坏或最好值。

**普通均值—方差。** 根部 A/B 各概率 \(1/2\)，B 的终值固定 0，A 可选确定终值 0 或 1。
根目标 \(E[R]-4\operatorname{Var}(R)\) 对 A 选 0 为 0，对 A 选 1 为 \(1/2-4(1/4)=-1/2\)，所以预承诺选择 0。
到达 A 后条件方差为零，重新最大化同形条件目标却会选择 1。
完整观察并未消除时间不一致；原因是根部跨分支二阶项不能按该条件目标原样分解。
预承诺矩状态、时间一致的嵌套风险算子、动态均衡是不同问题。必须独立定义，不能统称为已由同一 BSDE/DPP 精确解决。
当前固定 \(\eta\) 的有限 entropic 递归没有被此反例否定；反例针对未经改造的条件均值—方差重优化。

## 8. 质量误差、保守停机与受约束 regret 的组合

现有 [R2,R4,R5] 讨论同目标下 forward、driver、encoder、边界及求解误差如何影响价值。
加入质量下限后，还需要独立控制“可行集被收紧”的损失；只有一个价值误差界不够。
固定同一真实合法策略类 \(\Pi\)，假设对所有 \(\pi,m\) 同时成立
\[
 |\widehat J(\pi)-J(\pi)|\le e_J,\qquad
 |\widehat C_m(\pi)-C_m(\pi)|\le e_m,\qquad e_J,e_m\ge0. \tag{8}
\]
这些是确定性统一界，或在一个明确的同时覆盖事件上的界；单例误差、训练均方 loss 或逐次未联合覆盖的区间不满足 (8)。
定义保守类 \(\widehat\Pi_\kappa=\{\pi:\widehat C_m(\pi)\ge\kappa_m+e_m\ \forall m\}\)。

**命题 4。** 若 \(\widehat\Pi_\kappa\) 非空，所选 \(\widehat\pi\) 在其中达到 \(\delta\)-最优 surrogate 值，
且真实收紧类 \(\Pi_{\kappa+2e}\) 非空，\(e_J,e_m,\delta\) 均为有限非负实数、\(V_\kappa\) 有限，则
\[
 C(\widehat\pi)\ge\kappa,\qquad
 0\le V_\kappa-J(\widehat\pi)
 \le \underbrace{V_\kappa-V_{\kappa+2e}}_{\text{收紧质量下限的损失}}
       +2e_J+\delta. \tag{9}
\]
这里 \(2e\) 是四维逐分量量，不把阈值大于 1 的空类截回 1。

**证明。** \(\widehat C\ge\kappa+e\) 和 (8) 给 \(C\ge\kappa\)。
每个 \(C\ge\kappa+2e\) 的策略都满足 \(\widehat C\ge\kappa+e\)，因此
\[
 J(\widehat\pi)\ge\widehat J(\widehat\pi)-e_J
 \ge\sup_{\pi\in\Pi_{\kappa+2e}}\widehat J(\pi)-\delta-e_J
 \ge V_{\kappa+2e}-\delta-2e_J.
\]
相减得到 (9)，不需要将一次局部梯度步误称为已达到全类 \(\delta\)-最优。□

收紧损失一般不能省略。在只有两个可用策略的有限类中，
策略 A 的质量为 \(\kappa_0<1\)、支付为 1，策略 B 的质量为 1、支付为 0。
阈值恰为 \(\kappa_0\) 时最优值 1；任意正的收紧使 A 不可行，最优值降到 0。
这是有限受限策略类的反例；加入其他随机化策略会改变该类，不能反向否定其适用性。
若另有可行性余量、约束敏感度或有界最优乘子定理，可再给该损失的界；当前实测网络没有这些数据。

实际区间比较可以只做：
\(C^{\rm lower}_m(\pi_{\rm new})\ge\kappa_m\) 且
\(J^{\rm lower}(\pi_{\rm new})>J^{\rm upper}(\pi_{\rm old})\)，前提是所有界覆盖同一目标、law、时刻及合法信息。
这证明所比较候选的可行改进，不证明 (9) 所需的全类最优性。
未知费用、未知总体质量、未覆盖历史、未证明 encoder 误差均保留 unknown；
没有可信上界时不能自动构造有限 \(e_J\)，也不能因区间重叠而声称负改进已获证明。
κ 的有理网格若向上取整可以保守保证可行性，但可能丢掉最优策略；其影响归入收紧损失，而不是默认零。

## 9. 对现有实现的逐项映射与最小后继接口

| 已有原件或数学对象 | 已经有的内容 | 本附录不代填的缺口 |
|---|---|---|
| model 91620 [R8] | typed16、实际 head/flow/policy、固定 checkpoint | 对任务充分的 belief/状态；任意节点最优策略的共享参数实现 |
| codec 1e6ede [R6] | 目标无关 UTF8 合法前缀/EOS 和实际 decode | 语义质量保证、跨模态任务一致性 |
| tree a7a224 [R7] | 实际 bytes 反馈、73 路径、合法 counts、完整失败概率 | κ 承诺维度及其可观察更新；一般连续 g 的已识别模型 |
| tree.oracle [R7] | 固定生成器、公开历史、合法 dyadic 策略放松的区间界 | 共享 NN/外层生成器全局最优；本页受约束 oracle |
| content_summary / content_improvement [R7] | 精确 μ 均值、四个严格增量、全部规范路径完成 | 部署 law 的质量下限；自然总体覆盖界 |
| worker 006082 [R8] | 四臂四轮；三 gated 臂 CE∧B，ungated 对照保原门记录 | κ 合同、全类优化误差和全部条件 law 的验证 |
| 原 actual verification [R10] | 16 次具体决策及其精确源/报告身份 | 新算法成功、所有 counterfactual payload 的外部独立重评分 |
| 真实 owner / admission / Group 接口 | 独立执行、成本和当前性边界必须继续遵守 | 数学下界不授予提交、重派、丢弃 pending 或改写既存 commit 的权限 |

[R7] 的 \(T_{16,A}=(\sum_{a\in A}Q_a+(16-|A|)\min_{a\in A}Q_a)/16\) 优化的是 partition。
加质量承诺后，不同动作的质量向量会限制可行 counts 和子承诺；把余量全放最小 partition 的公式不再自动可行。
最小后继可先限于同一固定完整有限树：枚举原合法 count 菜单，连同子质量承诺保留非支配的“质量向量—效用区间”集合，再做 (2)。
必须按真实公开历史合并信息等价分支；不能按隐藏 innovation 赋不同策略。复杂度/保留上界、截断误差和共享策略类另行冻结。
这是一项可实现的接口选择，不是本文已经编写或运行的新 solver；不得给当前 tree.oracle 换名就声称完成。

### 9.1 最小版本化输入/输出合同（拟议，未实现）

以下字段须提供可读回原字及实际数值，不能只送一个自称正确的 digest：

- objective：固定 g/终端/费用单位、FAIL/STOP 支付及版本；quality：四评分定义、\(\kappa\) 精确有理数、比较方向与阈值来源。
- measure：deployment law 或固定 μ，context 聚合方式、完整 joint innovation 坐标、未知费用/隐藏状态耦合规则。
- state：公开历史绑定、当前 clock/budget/required/complete、实际 decoder prefix、owner 已提交/未结算状态；信息压缩的已证明适用域。
- class：冻结生成器/共享 checkpoint、允许的 count 菜单、可实现策略限制；不能按节点擅自换 head。
- promise：固定初始状态取 \(k=\kappa\)；总体混合模式按实际可观察初始信息给 \(k_0\)，满足 \(E k_0\ge\kappa\)，不按隐藏 ID 拆分；另存按下一公开历史索引的 \(k'\)、分支概率、全期望比较与终止结算。
- bounds：相同 query/checkpoint/law 下的真实 \(J\) 与 \(C_m\) 区间、同时覆盖范围、unknown 字段、收紧损失及 class gap。
- output：feasible / infeasible / unknown；建议 continuation 及其适用时间；没有任何 owner authorization 或自动重试字段。

用于后续实现的最小入口可暂名 constrained_public_tree_value，输入固定完整 tree 与以上 profile，输出受约束区间和保留的策略表；
它不得读 eval 来选 κ、候选或乘子，也不得把没有证明的跨历史界填为零。
若任一实际 budget/owner 事实不支持当前比较，返回 unknown/hold，保留原成本与失败；不是将不确定分支删掉。
真实 terminal grade 可以由外部评价器最后结算，不准穿过该接口成为此前 actor 的 side channel。

建议拟议记录初始保持：
schema="hepta.ndu.modality-floor-method-draft.v1"；
threshold_profile=null、joint_kernel_bound=null、encoder_sufficiency_bound=null、
common_query_quality_intervals=null、tightening_value_loss_bound=null、
shared_parameter_class_gap=null、execution_receipt=null、implementation_ready=false。
本页不会因为符号可定义就把这些值预填为成功。

### 9.2 必需的语义验收设计（尚未执行）

1. 两公开子分支质量 0/1、根 κ=1/2：接受承诺 0/1；拒绝把隐藏分支分别赋承诺的同公开历史错接；STOP 必须结算。
2. 单阶段 A/B 抽签使用 (6) 的真实联合 risk law：保留严格对偶缺口，禁止用效用均值伪称同值。
3. 预算耗尽的正概率 FAIL 保留原 mass 与冻结支付；将其删除后重归一必须被拒绝。
4. 同一 checkpoint 仅改 policy counts：μ 质量不变，部署质量可变；两个 measure ID 混用必须拒绝。
5. 比较时刻/owner 前缀或质量区间覆盖不相容时 hold；原已提交 Cell 和未知实际成本不得被建议回写。
6. κ 收紧反例和界 (9)：空收紧类保持不可行/unknown，不截阈值、不报有限全局 regret。
这些是解析正反例及接口验收要求，不是额外轮次、资源授权或已跑测试。

## 10. Merton 类比的适用域与当前真正阻断

Merton 1971 [P2] 的闭式组合规则依赖其连续资产价格、自融资预算、效用形式和 admissibility。
它不是“任意四模态 NN 配几个权重就有闭式全局解”的结论。
[R4] 的独立 compute 时间变换另有 \(\sigma_q=[\sqrt{q_i}B_i]\)、\(A_q=\sum q_iB_iB_i^\top\)；
物理投资暴露可线性进入 loading，两种模型不能混用。
本页额外承诺 \(K\)、约束边界和完整 driver 的 \(Z\) 会改变 Hamiltonian；不能把旧 Merton 内层解原样贴到新问题。
任何可解内层都仅对给定真实价值导数/模型/状态域成立，不解出共享神经参数的外层全局最优。

当前可以由本附录严格闭合的是：有限可拼接历史域中的 (2)、固定策略的承诺等价 (3)、弱对偶及反例、同域统一误差下的 (9)。
要得到真实可部署的全局 NDU 近优结论，仍有以下具体阻断：

- 尚未冻结未来 κ 的任务语义、deployment/μ 测度、context 聚合、失败质量与完成要求；本轮 B 继续有效。
- 尚无覆盖所有相关公开历史的联合动态、一般 g 校准或 encoder/belief 充分性界；真实有限 bank 和单次收益不补这些量。
- 当前训练/生产表示及真实状态消费须同 profile；controller 不能只拿摘要替代实际预算、prefix 和数值质量。
- 当前 oracle 没有质量承诺状态；共享 θ 的可实现策略类与可拼接最优类仍不同。
- 质量、费用与价值界必须覆盖同一次比较时刻和共同历史；unknown 成本/未确认执行不能推断“没有工作”。
- (5) 的存在性、viability、边界 comparison，及 (9) 的统一界/收紧损失尚未由实际模型证明。
这些阻断应分别留下待值和失败原件；没有一个可用“全局优化”命名、平滑 surrogate 或新乘子取代。

## 11. 固定来源与阅读范围

仓库：TrillionniumFoundation/hepta-private-ci。下列为不可变原件；表中的历史方法状态不自动代表当前执行状态。
单一附录中的命题、证明和反例由本页给出；文献引用用于明确数学来源和适用范围，不把其一般结论直接授予当前工程系统。

| 编号 | 固定 Git blob / 内容 |
|---|---|
| R1 | 98bd14884a4c270b1c4abc453ef9bea80c9dee38；ROOT 全局 NDU 与逐模态严格改进笔记，全文复读 |
| R2 | 36379dc312b6d3b3e73d632354f23522c8493995；一般递归 NDU/受控 σ/PRP/STOP；本次复读 1–135、191–309，沿既有完整审阅 |
| R3 | c6d8b4f9d456f376c14b4dfc2e0024ad5586b5a1；encoder 信息态与风险分布，169 行全文复读 |
| R4 | d9519c3b023d27402ee43ae5afffc7a4d69fae99；独立 compute 时钟与内层分配，沿既有完整审阅，本次复读 1–55 |
| R5 | 72ff1b2d2f92cf35dabba316bebf6d54072f4739；model error / portfolio regret，沿既有完整审阅，本次复读 151–233 |
| R6 | 1e6ede5207f0a41ab642e5d551460e025e1b5f97；UTF8 完成 codec，沿此前完整源码审阅及本次固定身份核对 |
| R7 | a7a224d1490d709f61f760cd1213bbcb05403793；359 行 tree/oracle/μ 门，本次全文复读 |
| R8 | 91620b4daa31f7d36a7846b03a01f93424516f66；原 model；0060823f7dfd25f9e9af89a942f0e983f0ba6d45；A+B worker；沿此前完整审阅，本次复核 worker 实际门/提交位置 |
| R9 | e52b94b529adc54d12bb1786e21e0be55c67a593；A+B 50 行合同，本次全文复读；准备期状态保留 |
| R10 | a4bd652b738bf9d422a9ab3c5211ad55246b3dc2；实际 verification 原字及 16 轮选择字段，本次独立身份/JSON 读取；未重算 decoder 或评分 |

原始文献（本次正常网页读取；只使用 primary source）：

[P1] Darrell Duffie and Larry G. Epstein, “Stochastic Differential Utility”, Econometrica 60(2), 353–394 (1992), DOI 10.2307/2951600。
作者保存的原文：https://people.bu.edu/lepstein/files-research/SDU1992.pdf 。
读取摘要/引言及第 6 节 Bellman 条件；本页没有将其结论扩展成未知神经生成模型的光滑解证明。

[P2] Robert C. Merton, “Optimum Consumption and Portfolio Rules in a Continuous-Time Model”, Journal of Economic Theory 3, 373–413 (1971), DOI 10.1016/0022-0531(71)90038-X。
原文大学保存版：https://www.sfu.ca/~kkasa/Merton_71.pdf 。
读取连续市场/财富方程及特定效用闭式解的相关段落；只据此限定类比范围。

[P3] Bruno Bouchard, Romuald Elie and Nizar Touzi, “Stochastic Target Problems with Controlled Loss”, SIAM Journal on Control and Optimization 48(5), 3123–3150 (2009), DOI 10.1137/08073593X。
作者预印本：https://www.ceremade.dauphine.fr/~bouchard/pdf/BET08.pdf ；出版页：https://epubs.siam.org/doi/10.1137/08073593X 。
读取摘要、引言、§2 至边界讨论及出版摘要；其问题和本页效用最大化不同，命题 2 的具体等价在此自行证明。
不宣称已重读该文全部证明，或已移植其无界控制 PDE 理论。

[P4] Larry G. Epstein and Martin Schneider, “Recursive Multiple-Priors”, Journal of Economic Theory 113(1), 1–31 (2003), DOI 10.1016/S0022-0531(03)00097-8。
出版原文页面：https://www.sciencedirect.com/science/article/pii/S0022053103000978 。
本次读取出版检索返回的摘要/引言与递归、矩形性段落；不将提取失败的作者 PDF 冒称全文阅读。

全部实际结果引用限定于 R10；本页没有新增科学数值、H 执行、模型 import、候选 AST、编译/测试或 ref 修改。
