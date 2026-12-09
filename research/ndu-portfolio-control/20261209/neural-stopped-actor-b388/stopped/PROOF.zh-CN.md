# 随机停止的递归 NDU：整树 actor 梯度、吸收语义与输出律权重

## 1. 本次新增的范围

已有 `ndu-harmonic-law-grid-b388` 已给出完整历史下的 harmonic 控制、STOP 吸收坐标、动作揭示时点和有限全局规划。已有 `ndu-recursive-tree-training-b388` 已证明固定形状树的整树 likelihood 梯度与 Gaussian 修正。本次不重复声称这些结论是新发现。

新增的可执行内容是随机 STOP 产生不同深度、不同叶数的条件树。纯有理数程序完整枚举其概率、所有真正执行的 actor 因素、递归逆值、服务账本和终端 law；独立的概率双数导数与 score 导数逐项核对。它还补上一个动态树特有的接线要求：不同根分枝的叶数不同，全部叶直接平均通常不再估计原完整输出律，不能把固定形状树的均权读取原封不动搬来。

本组件没有神经调用、随机抽样或优化器更新。它不改变已封存的 401e actor 研究、固定三次 shared 的 NDU 树资格、原模型或数据；后两者分别仍是 proper-risk actor 学习与固定政策 finite-tree NDU 导数资格，不能合称已经训练了动态 NDU 控制器。

## 2. 停止时到底停止什么

固定完整可观察历史 h、生成核、actor 信息接口、合法动作支持、资源账本及偏好。对活动历史，定义

\[
W(h)=F_h\!\left(E[W(H')\mid h]\right),\qquad
F_h(z)=\frac{z}{i_hz+\beta_h},\quad i_h\ge0,\;\beta_h>0.
\]

当前节点的 i_h、β_h 在动作抽样之前已知；条件均值共同包含 actor 动作及其环境后继。STOP 是一项真实动作，它的后继包含真实终端 emission 和正 terminal inverse payoff。终端节点不再抽 actor、core 或 emission，不再累积正收入，也不再产生新输出。若为了形式上固定最大深度而添加吸收坐标，其变换必须为 identity，即 i=0、β=1；复制同一 terminal 值不产生独立创新或新媒体。

这里活动节点的 i_h 在该节点应用一次，因此即刻 STOP 也经过当前预先声明的 F_h。这是明确的偏好时序，并非所有 optimal-stopping 目标唯一应有的选择。若需求是“STOP 立即兑现，只有继续才取得本步收入”，应先插入 i=0、β=1 的动作揭示节点，再为已经揭示的各 action 声明自己的偏好节点。不能把随机的 i(h,A) 无说明地移到原条件均值之外。

本组件有两个活动决策深度。root 的正收入为 1/16；第一次 ADVANCE 的可见随机结果 low/high 分别进入收入为 1/8、1/32 的节点，β 均为 1。三个 actor 参数是 root、low、high 各自 ADVANCE 的概率。每个 STOP 都真实交付；第二层 ADVANCE 也交付并结束。两种终端 inverse 分别为 1 与 1/2。所有规定动作概率严格位于 (0,1)，因此支持不随局部参数改变。

服务单位是独立的抽象组件单位：每次 ADVANCE 花 1，每次真实交付花 1，每条完整路径预算 3。这些单位不冒充真实 Hepta 的 190-credit 账本。它们用于检查前缀共享后的实际树计算成本与每输出路径可行性确实是两种不同量。

## 3. 不同形状条件树的有限目标

对每个活动节点 h，预先固定 n_h 个相互独立 child。每个 child 独立执行一次合法 actor 抽样及其条件后继。继续时从所得真实完整状态递归；停止时只保留一个 terminal。写

\[
\widehat W(h)=F_h\!\left(\frac1{n_h}\sum_{j=1}^{n_h}\widehat W(H'_j)\right),
\qquad \widehat W(\text{terminal})=w(Y).
\]

有限目标为 \(J_n(\psi)=E_\psi\widehat W(h_0)\)。其树形和实际叶数随机，但最大 horizon、各活动节点分枝数都预先有界。可把全部潜在地址配上独立基础创新；STOP 后的地址不消费创新，不进入观测结果或 likelihood。完整的潜在地址空间是一个构造证明，不意味着实际执行未访问的 padding 分枝。

### 3.1 actor 冻结之外的分布必须保持不变

本节只改变 actor 参数 ψ，生成器、偏好函数和 terminal law 固定。给定实际离散动作与环境创新，条件状态与叶 payoff 对 ψ 没有额外显式导数。活动节点的概率行必须消费它自己的合法可观察历史，支持集由固定动作历史及预算决定。参数相关的硬阈值、错误地读取未来 emission，或通过未声明的跨粒子共享随机量改变 law，都不包含在结论内。

记 \(\mathcal E(\omega)\) 是实际抽样的 actor 决策集合，包括随机 STOP，不包括概率恒为 1 的强制 STOP。一个共享 prefix 的 actor 因素只出现一次：

\[
S(\omega)=\sum_{e\in\mathcal E(\omega)}
\nabla_\psi\log\pi_\psi(A_e\mid\mathcal F_e),\qquad
\nabla_\psi J_n=E[\widehat W S]. \tag{1}
\]

有限组件中可直接对所有不同形状世界的概率乘积求导，得到 (1)。一般连续核还需要总定义、可积性和微分与积分交换。节点是否存在由其之前的祖先历史决定；对当前 actor 创新条件化时，这个存在事件已经可测。随机 STOP 的 likelihood 自动处理树拓扑变化，不需要虚构停止后的概率或导数。

若同时训练 generator，则必须恢复完整 transport 图与所有唯一 core-H、actor、terminal text/media 因素，并加入显式 pathwise 导数。以前已证明的 Gaussian 修正必须作用于同一个完整非线性树函数；proper-risk 的四粒子系数不能直接充当 (1) 的 NDU 系数。本组件不声称已完成那项神经接线。

### 3.2 合法的整个受影响子树 baseline

对一次 actor 决策 e，把它所产生的整个 child 子树替换为固定常数 v_e，再重新计算根逆值，得到 b_e。v_e 可依赖抽样前历史，但不得依赖该动作、它的随机 successor、该 successor 的偏好参数或其任何后代。外部 sibling 子树在给定祖先历史后与当前创新独立，因此

\[
E[b_e\nabla\log\pi(A_e\mid\mathcal F_e)]=0,
\qquad
\nabla J_n=E\sum_e(\widehat W-b_e)\nabla\log\pi(A_e\mid\mathcal F_e). \tag{2}
\]

替换的是整个 child：若当前动作决定后继的收入 profile，这个 profile 也必须排除。只替换 terminal payoff，却保留本动作揭示的后继收入、动作标签或 descendant 统计量，不满足上述信息条件。实现用固定常数 3/4 替换整个地址子树，所有 baseline 只作为停止梯度的系数。

## 4. 随机叶数不能用扁平平均

对一个完整活动树，terminal 叶 ℓ 的正确经验 law 权重是

\[
\omega_\ell=\prod_{h\text{ 为}\ell\text{的活动祖先}}\frac1{n_h},\qquad
\widehat\mu=\sum_\ell\omega_\ell\phi(Y_\ell). \tag{3}
\]

每个活动节点平均各 child 的已归一化测度；terminal 是一个单位质量 atom。归纳得每棵实际树的 \(\sum_\ell\omega_\ell=1\)，再用条件塔得 \(E\widehat\mu=\mu_{P^\pi}\)。停止较早的叶有较大权重，因为它代表一个完整未再细分的 Monte Carlo child。

例如根有两个 child，左 child 立即 STOP，右 child 再分为两个 terminal。正确三个权重为 1/2、1/4、1/4。把三叶改为各 1/3，会将右 child 的质量由 1/2 增至 2/3。随机是否继续一般与状态和输出质量有关，因此这会改变被估计的 law；不是单纯标准误计算方式不同。

取根的 n≥2 个独立 child。对每个 child 单独按 (3) 归一化其后代，得到 \(\widehat\mu_i\)。这些 cluster 在冻结根状态、模型和策略后相互独立，且每个都满足 \(E\widehat\mu_i=\mu_P\)。所以

\[
\widehat R=\frac1{n(n-1)}\sum_{i\ne j}
 \langle\widehat\mu_i,\widehat\mu_j\rangle
 -\frac2n\sum_i\langle\widehat\mu_i,\mu_Q\rangle+\|\mu_Q\|^2 \tag{4}
\]

是原输出律 proper risk 的无偏估计。每个 cluster 内可以存在共享随机前缀，不能把它们展开后直接使用所有 terminal 对的 IID U-statistic。独立单位仍是根 child 数 n，而非随机总叶数。本组件使用两 atom 上的 identity kernel，逐有理数验证 (4)，同时验证扁平叶均值和扁平非对角 PP 两种错误。

这使一个明确的新训练目标成为可能：\(J_n(\psi)+\lambda R(P^\pi,Q)\)，其中第一项是已声明的有限 NDU 树目标，第二项用 (4) 保持原 proper 风险含义。但有限样本联合更新不是全局最优性证书，risk cap 仍须单独的合法资格步骤。

## 5. 吸收值也必须进入 Jensen 包络

固定每个节点抽样前的 profile。F_h 递增且凹，且

\[
L_h=\frac{\beta_h}{(i_hm+\beta_h)^2},\qquad
A_h=\frac{i_h\beta_h}{(i_hm+\beta_h)^3}
\]

分别界住一阶导数与负二阶导数的一半。m、M 必须覆盖该节点所有 child 的估计值，包括立即 STOP 的未再变换 terminal 值。若后继节点的 uniform 向下偏差至多 B_next，则

\[
0\le W(h)-E\widehat W(h)
\le L_h B_{next}+A_h\frac{(M-m)^2}{4n_h}. \tag{5}
\]

证明先利用子值向下偏及单调性传播其误差，再对条件独立 child 的样本均值应用方差界及凹函数 Taylor 余项。STOP child 的后续偏差为零。完整节点的 observed-state profile 可以各不相同；使用对全部合法历史都成立的统一范围、L、A 和 B 上界即可。

只用“继续到下一活动层”计算的包络可能不包含立即停止的 terminal 逆值；本组件显式把二者取并包后计算 (5)。小值偏差不等于小梯度偏差。组件三个点均显示有限树梯度与 population NDU 梯度不同；没有借已有数值资格宣称二者相等。

## 6. 精确组件与实际下一接线

`components.py` 对预定三个 policy 点各枚举 1,156 个完整树世界，共 3,468 个。包括全部 STOP/ADVANCE 选择、可见 low/high 分支和真实 terminal emission。概率质量、三维概率导数、raw 与合法 baseline 梯度逐 Fraction 一致；各参数都有非零真实作用。每点检出六项错误：漏 STOP score、按后代数重复 prefix score、均权 terminal law、扁平叶 PP、停止后继续正收入、把 finite-tree 梯度当 population 梯度。所有路径预算、实际树服务及加权完整路径期望成本也逐有理核对。

真实神经接线还必须独立登记并运行，不能由本组件代替。最小路径 adapter 应从原 `policy_path.py` 的拥有 RNG 的一步控制抽出完整状态与 ServiceBudget：每个活动 child 克隆所有状态，抽合法 actor，再执行原 content/verify/STOP；STOP 直接发出唯一真实 terminal，未访问地址不抽样。原 actor score 和 core score 按唯一实际 edge 保存。horizon 最后的强制 STOP 与 emission 可和最后动作形成显式 terminal bundle；该处不再计算新的 actor 概率。

为满足原 full-target 数据 guard，根分枝至少 4，每个首分枝固定取其第一条实际完成路径作为四条独立 guard；所有真实 terminal 先交付，再读取目标用于 payoff。一个候选形状 (4,2,2) 在三次非 STOP 决策上限下最多 16 输出、28 活动决策，立即 STOP 时只有 4 输出。其确切服务、随机坐标、真实全梯度人口、费用控制及失败语义必须单独冻结。该建议不是已有神经实验的执行授权，也未把实际消费 4 到 16 个输出改写为恒定 16。
