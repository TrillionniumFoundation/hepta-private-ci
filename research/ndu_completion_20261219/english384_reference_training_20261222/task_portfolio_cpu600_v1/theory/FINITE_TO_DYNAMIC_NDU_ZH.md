# 从有限 FIT64 零风险证据到动态多输出组合控制

## 结论、对象与证据边界

有限 FIT64 证明可以成为一个动态多输出控制实验的严格起点，但它目前证明的是：**在冻结的有限联合根 law、公开信息、注册程序菜单、任务头、费用和 common-clock 递归算子下，一个合法共享公开表可以实现零风险，并且其值可由上下区间夹住。** 它没有证明 encoder 对任意任务充分，没有识别真实失败或延迟 law，也没有证明一个有限参数 critic 能表达该表。把这三项补成明确假设和独立证据后，有限 DPP 与数值误差证明可以继续使用；不能把它们从一次有限实验中自动推出。

本文只使用已完整缓存的源代码。核心文件自述为“新的 objective/profile”，不替代 atomic Phi；因此本文不把下面的标量有限流冒称为未在本窗口重新取得全文的论文定义，也不宣称已实现一般连续、扩散或跳 BSDE 模型。[C1] 数学结论均附明示条件。没有运行 Python、模型、拟合、oracle、图重建或 H，没有新增 Git 查询。

Root 已报告单次 transport-only pack H0、272 原件前后相同，两输入物理长度合计 2,894,470 B，生成 driver 65,207 B。这些是 Root 报告的运输事实；本稿未独立重新取得实际包，也不把 pack 成功记为科学重建成功。当前新科学实际结果在本文仍为待接合。

## 1. 先固定真实任务，而不是只固定 critic 的目标列

### 1.1 本轮缓存中的实际有限问题

当前公开协议的初始信息 I0 是带左右标记的两个 prefix 文本。case ID、标签、未返回 packet、full/continuation 潜在文本属于 executor 的离线材料，不能进入在线选择。两个 prefix 编码操作进入完整的 11 单位时钟和终端费用；post-prefix deadline 为 9。actor 输入是当前 384+384+32 个整数，而有限 oracle 使用完整公开事件历史，可以比这一 actor 表示更细。[C2,C3]

当前动作不是任意多输出调度器。注册菜单是 root 的 charged compiled LR、RefineLeft、RefineRight、Abstain，及 child 的 EmitPair、尚未精化的一侧、Abstain。EmitPair 进入真实的两次付费 head 服务；已有 paid/completed 掩码禁止把已付费或已终止状态恢复成未付费 Ready。当前资源是五维 English profile，不是 PEN 的另一套计数。[C1,C2]

对一个终态，当前任务为
\[
G=-e_L-e_R-C,\qquad
C=\frac{N_{\rm encoder}}{32}
 +\frac{N_{\rm head}}{1024}
 +\frac{N_{\rm router}+N_{\rm critic}+N_{\rm preference}}{4096}.
\]
未完成输出按错误 1 计；标签只进入离线终端 assessment。费用已经进入 G，不能在递归 backup 中再扣一次。[C1]

当前 P 是此递归 profile 的偏好状态，源中它是公开 history 的固定函数；它不是四格概率 q，也不是策略混合权重。未来若允许 preference controls，必须先固定其外部意义、允许 family 和费用，不能把评价标尺本身自由增大来制造收益。

一段服务持有同一个 P，完成后才揭示下一公开分支。其 backup 为
\[
B_{s,a}(v)=F_{E_{s,a}}\!\left(\sum_o p_{s,a}(o)v(s_o)\right),\qquad
F_E(y)=\frac{4Ey}{4+(1-E)y},\quad y\in[-4,0],
\]
其中 \(E=\exp(4a\,d)\)，
\(a=(4Q32-P_1-P_2)/(256Q32)\in[1/128,3/128]\)。
这就是先同一 law 的条件均值、后持有 P 的 flow。公开 choice 本身再在合法动作之间取最大。两次 prefix 使用原顺序和费用，完整 episode 最后才按实际 I0 根 law 聚合。[C1,C3]

代码把 nominal_failure_law 显式设为 null。状态机虽有已结算 failure 与 failed_unsettled 分支，本次构图只展开注册的成功服务，不能据此声称端到端零失败风险。[C1,C2]

### 1.2 当前零风险引理为什么成立

当前源逐项检查：每个 I0 cell 有两个等权世界；之后每个节点的 support 是该 cell 的非空子集；每个 choice 都有一个在剩余 deadline 内完成的 full-refine 零风险后继；全部历史费用在内的终端费不超过 \(525/4096\)。完整路径的 flow 指数不超过 \(31/32\)，故总放大严格小于 3。[C4]

对 \(E\ge1\) 和 \(y\in[-4,0]\)，
\[
Ey\le F_E(y)\le y.
\]
因此上述零风险后继的值严格大于 \(-1575/4096\)。在一个等权 support 至多为 2 的 cell 上，只要立即 Emit 在至少一个世界出错，条件错误和至少为 \(1/2\)。非负费用及 \(F_E(y)\le y\) 给其值至多 \(-1/2\)。两者有严格间隔
\[
\frac12-\frac{1575}{4096}=\frac{473}{4096}.
\]
这一间隔远大于声明的区间误差；从深层 choice 向根归纳，max-lower 可以选到零风险 continuation。这里允许一个没有继续 refine、但已在整个当前 cell 上正确的 Emit；结论并不要求所有路径都 full-refine。

这依赖的是**每个可达 choice 的合法零风险 tail**，不是只在起点存在某个零风险程序。更一般的充分分离条件是：每个非零错误动作至少产生条件错误质量 \(\eta_s>0\)，零风险可行 tail 的总费至多 \(C_s\)，剩余正运输放大至多 \(L_s\)，并有
\[
\eta_s>L_s C_s+\hbox{比较所需的数值裕量}.
\]
有限等权两世界给出了特别强的 \(\eta_s\ge1/2\)。更大的 support、非均匀 law 或真实连续任务通常没有这样的统一正下界。

**反例。** 若某个 cheap Emit 只以 \(1/1000\) 的概率出错，而一个零风险 refine 的额外终端费为 \(1/10\)，在零时长恒等 backup 的合法子问题中，效用最优者会选有风险的 Emit。存在零风险 continuation 并不足以保证效用最优策略零风险。类似地，已不可撤销的错误输出、余额不足或有正概率的不可恢复服务失败，都可能使某个后继根本不存在零风险完成路径。

## 2. Encoder 初值充分性的准确条件

令 \(H_n\) 为第 n 个决策边界的完整合法公开历史：初始公开输入、过去动作、真正返回的结果、时钟、资源、付费/完成状态及已经公开的合法随机种子。令 \(S_n=\Psi_n(H_n)\) 是拟使用的状态，初始可以包括 encoder 输出 \(Z_0=E(I0)\)。

### 命题 1：受控充分状态的充分条件

固定外部任务、模型/数值版本和一个联合根 law。若对任意两个 \(\Psi(h)=\Psi(h')=s\) 的历史都有：

1. 相同终止语义与相同可执行菜单，包括预算、deadline、paid/held、权限及中断前件；
2. 对每个合法动作，相同的**联合**后继 kernel：下一公开结果、耗时、失败/结算状态、资源变化、输出变化与下一状态；
3. 相同的终端 assessment 条件 law，以及在整个声明 continuation 值域上相同的递归服务算子；
4. 可由 \((s,a,o)\) 更新下一充分状态，且允许的策略类对这些公开后继的合法 continuation 拼接闭合；

则在有限 DAG 上，完整公开历史控制可由这个状态上的动态规划表示。若合法菜单有限，确定性最优选择存在于该允许类中。

证明在第 3 节给出。上述条件是充分条件，不是声称每个 encoder 都必须显式保存全部隐藏变量。等价的预测状态、有限历史编码或已证明的受控商空间也可以满足条件。

**“初值充分”需要沿过程保持。** 只证明 \(E(I0)\) 能预测一个最终标签，不证明它能预测 action-dependent 的延迟、joint 输出、下一次可见信息或合法菜单。只在 \(S_0\) 满足条件、但后续更新丢失 paid、历史或剩余风险资本，同样不够。

当前有限图中，完整 800+mask key 的唯一性可以使一个有限表在这些已枚举 choice 上不冲突；它不是 encoder 在新任务上的受控充分性定理。原图明确承认 oracle 的完整历史可以比 actor 表示更细。[C2,C3]

### 2.1 部分可观测时，belief 的作用与限制

设隐藏状态 X、动作 a 和公开返回 o 的联合转移 kernel 已知。若隐藏过程是受控 Markov，当前状态中的公开部分已保存时钟、资源、输出和程序约束，则标准后验
\[
b_n(x)=\Pr(X_n=x\mid H_n)
\]
可按
\[
b_{n+1}(x')
 =\frac{\sum_x b_n(x)K(x',o\mid x,a)}
        {\sum_{x,z}b_n(x)K(z,o\mid x,a)}
\]
更新。连同公开执行状态，它是一个自然的充分候选。

这里“需要 belief”意为：状态必须保留足以决定未来条件 law 的信息；不要求每个实现都显式保存整张后验表。对于两个需要不同最优动作的后验，若压缩把它们合并且不能重建相关预测，则充分性已经失败。

**最小反例。** 两个历史给标签 1 的后验分别为 \(9/10\) 和 \(1/10\)，但 encoder/状态完全相同。最后一次预测只有 0、1 两个动作，损失为错误率。两个历史的最优动作相反；任何同状态确定动作至少在一个历史上非最优。这里既没有数值误差，也不能靠更精确地拟合同一个错误状态弥补。

多输出需要联合后验。两侧标签各自边缘都是均匀分布，并不区分“标签总相同”与“标签总相反”。观察左侧后，对右侧的正确决策完全不同。只保存两个边缘或一个 joint terminal moment，通常不足以估计继续观察/计算的价值。

这一 belief 结论也有边界：若递归 driver 依赖未观察的 P、累计隐变量或风险敏感状态，普通物理状态的后验未必闭合；必须扩大隐藏状态/过滤状态，或直接证明整个条件算子只依赖所给 belief。本文不把一般非线性部分观测问题自动约化为一个普通概率向量。

### 2.2 信息与计算预算是两件不同的事

已公开文本的确定性 encoder 输出在信息论上是该文本的函数；支付计算费用不自动增加 Bayesian 标签信息。它可以使有限计算程序获得此前尚未计算的可用表示。相反，本协议的 Refine 真的揭示此前 executor 私有的 continuation，这会改变公开过滤。

因此一个实际模型需要同时写明：
- 什么信息本来已经公开；
- 什么结果必须通过合法付费服务才可供程序读取；
- 什么私有信息会在服务返回时首次揭示。

不能把离线 teacher 已有的未来 packet 放进在线初值，再说 encoder 已经充分；也不能因为结果是确定函数，就把查询/解码/访问成本删掉。在线 belief 更新、selector 和条件风险界检查若实际执行，同样需要其真实费用/时间合同；离线 DPP 不是一个免费在线 oracle。


## 3. 含预算、终止和中断的有限 DPP

### 3.1 完整执行状态与单个服务算子

对 m 个输出，一个可审状态至少需要足以恢复下列内容：
\[
S=(\hbox{public history/belief},\,t,\,u,h,r,\,
    \hbox{paid/completed masks},\,\hbox{committed outputs},\,
    \hbox{pending service},\,\hbox{program/compatibility state}).
\]
这里 \(u+h+r=\ell\) 逐坐标成立；h 是已保留但尚未结算的资源。不是要求实现机械照抄这个 tuple，而是不能丢失这些内容对合法性或 law 的影响。

| 省略内容 | 可能造成的具体错误 |
|---|---|
| paid/completed 与已提交输出 | 允许再次免费 Emit，或把不可撤销输出改成未输出 |
| held、pending 与结算状态 | 将未知取消效果当作余额退回，或把未完成服务当作成功 |
| 时间、deadline 与真实 duration | 选择实际上来不及完成的 tail |
| 公开历史/belief | 对不可区分世界分别选择动作，偷用未来信息 |
| 累计费用或其充分统计 | 对非平移不变的递归效用错误地抵消费用 |
| 跨分支公共 key 兼容约束 | 得到无法由一个冻结表/参数实现的局部策略组合 |

新的 Refine_j、Emit_j、取消或恢复操作必须来自真实可执行 API。当前源只提供已登记的两输出程序、服务结束时失败与明确结算；它不授权一般异步调度、任意抢占或 session restore。[C1,C2]

若一段服务的 duration、held P 和信息揭示时序在父节点已经确定，当前 \(F_E(\sum p v)\) 可以直接使用。若耗时随机、P 在途中变化或可以中断，则必须把这些事件展开为合法 kernel/停止段算子；不能把 duration 换成其均值，也不能擅自把 flow 移到均值里面。

从两输出扩到 m 个输出时，外部全局 assessment 也必须重述。若直接把 m 个错误相加，其范围可能离开当前 [-4,0]。复用当前 flow 需要证明新的 G 仍在该不变盒；否则应另立外部效用归一化/算子版本并重新证明，不能在看到结果后静默除以 m。一般联合任务项可以进入一个事先固定的 bounded G，但不允许用彼此独立的局部 CE 替代它。

### 定理 2：有限、可拼接控制类的 DPP

设图有限无环，或有一个覆盖所有可执行转移的严格递减剩余步数。这里的策略按公开历史确定动作；合法随机种子若存在，已经以明示的获取/公开/费用及其算子放进图，而不是在 max 外新增免费混合。每个决策有非空有限合法菜单；每个服务使用同一充分状态上的条件 kernel 与单调算子 \(B_{s,a}\)。终止值为原任务 \(g(s)\)，所有 admissible policy 满足 exact 资源/信息约束，且 continuation 类对公开后继可拼接。

定义
\[
V^*(s)=g(s)\quad(s\ {\rm terminal}),\qquad
V^*(s)=\max_{a\in A(s)}B_{s,a}\big(V^*(s_\cdot)\big)
\]
并将无选择的服务看作单动作菜单。则 V* 是该类的最优值；选取达到最大值的动作及其合法后继，得到一个实现它的策略。

**证明。** 在 terminal 上成立。假定所有严格后继已经成立。任一可行策略首动作为 a，其各 continuation 的值逐支不超过 V*；B 的单调性给该策略值不超过 \(B_{s,a}(V^*)\)，再不超过右侧最大值。反向，对一个达到最大值的 a，将各公开后继的最优合法 continuation 拼接。假设保证这一拼接仍属于原允许类，因此达到右侧值。按 DAG 的实际拓扑归纳完成。□

这里不用未经说明的 \(n+1\) 层递推：跳级边直接引用它真实的 child。若允许零时长无限循环、无限重试或不爆炸条件未知，这个有限归纳不适用。若改为连续状态/连续动作，最大值的存在、可测选择和停止时刻 DPP 都需要额外正则性；不能从有限实现直接继承。

### 3.2 共享公开 key 使“可拼接”成为实质条件

设部署类要求一个固定映射 \(a=\pi(k)\)。不同公开历史可以有同一个 k。如果它们的条件 kernel、菜单或任务值不同，逐节点取最大只是一个更大类的放松。

**反例。** 初始公开分支 x 为 0 或 1，各半；正确动作是 x，但 actor key 永远是同一个 k。每个分支单独优化可得零错误，一个固定 k→action 表只能选一个动作，错误率为 \(1/2\)。若 x 本来未公开而直接按两个隐藏世界分别选动作，则还额外违反非预见性。

只把单条已实现路径上遇到的 bindings 加进状态，仍不能修复静态表类的任意 pasting：两个互斥 sibling 都可能首次遇到同一个 key，并各自选了不同动作。必须采用以下有明确范围的办法之一：
- 先固定整个 key→action 表，再评价；
- 在跨 sibling 的组合中保存完整相关接口 bindings，并验证交集一致；
- 证明 key 本身满足命题 1 的充分性，从而合法地在 key 商图上做 DPP。

若运行时动作还依赖“此前遇到过哪些 bindings”，通常已经扩大原仅依赖 key 的部署类。对一个共享参数矩阵类，问题同样存在：它一般不对逐节点策略拼接闭合。有限表最优上界与一个参数可实现的下界必须分开。

当前新源逐个要求 240 个 choice 的完整 800+mask key 不重复，并对选定全表再次评价；该事实解决的是这一固定图上的冲突，不是所有未来输入上的冲突。[C3]

### 3.3 失败、取消与终止不得凭空给出成功价值

已知失败且结算完成可以进入明示失败终态；缺失输出按原任务规则计错。结算未知必须保留 unresolved/failed_unsettled 状态，不能给它已退款、可重试或已完成的假状态。若外部任务为 deadline 后失效另有固定 penalty，须在任务定义中事先声明，再作为真实终止边界使用。

硬预算是逐结构路径条件。观察中零次出现的分支不等于不可能分支；不得仅因经验频率为零，就省去其 reservation、失败或终止检查。概率误差小也不能修复一个正概率的硬预算违规。

程序入口也属于该问题。事先固定 cheap 或 queried 程序，可以比较两个完整合法程序；看到 I0 后再挑选、购买 critic 或访问额外信息，则需要一个真实入口动作和它自己的时间/费用。不能把分别计算的最优值免费逐输入取大，并称原程序已部署了这个 selector。

## 4. 每输出风险与共同根 law

### 4.1 一个固定 law 下的风险预算分解与条件风险界

对第 j 个输出，以原最终错误 \(e_j\in[0,1]\) 为风险，要求
\[
\mathbb E_\rho e_j\le\beta_j.
\]
这不是“每个节点局部预测风险都不超过同一个 \(\beta_j\)”。分支之间可以合法分配不同条件风险，但必须由同一个根 law 的条件概率接合。

设 c_j(h) 是公开历史可测的风险资本；其逐分支分配称为风险预算分解，所提供的上界称为条件风险界。终态要求
\[
c_j(h)\ge \mathbb E_\rho[e_j\mid H_\tau=h].
\]
每个已选服务在所有可见 child 上分配 \(c_j(h,o)\)，满足
\[
\sum_o p_\rho(o\mid h,a)c_j(h,o)\le c_j(h).
\]
根上要求 \(\mathbb E_\rho c_j(H_0)\le\beta_j\)。若 H0 在抽样前平凡，就是 \(c_j(0)\le\beta_j\)；若 I0 已公开，初始资本可以随 I0 变化，但其真实根平均仍须受约束。

**命题 3。** 在有限模型、同一 law、同一可执行 policy 与完整可见历史下，以上条件足以保证根风险；对任意已满足根风险的固定 policy，也存在这种资本过程。

**证明。** 充分性由 terminal domination 与逐步条件期望不增，沿有限树使用 tower 得到 \(\mathbb E e_j\le \mathbb E c_j(H_0)\)。必要性取 \(c_j(H_n)=\mathbb E_\rho[e_j\mid H_n]\)，并在不可达但结构要求保留的历史上另提供合法 continuation；所有正质量服务上有等号。资本对公开信息不可区分的世界不能不同。□

由此可以在 \((s,c)\) 上做约束 DPP：动作除了 a，还包含合法 child 资本分配；只优化有可执行 tail 的项。终态 infeasible 是排除条件，不能把 \(-\infty\) 喂给仅定义在 \([-4,0]\) 的 flow。对于有限确定策略集合，所需实际风险向量有限，存在性不依赖一个未实现的连续资本优化器。有限网格或近似 critic 则只覆盖其实际接受的子类。

费用余额和风险资本必须分开：前者是 exact 路径资源，后者是同 law 条件期望约束。资本首先是证明变量；只有真实部署接口已经允许并计费的状态才能作为 actor 输入。不能把 c(h) 偷渡成额外历史通道，绕过原 shared-key 或参数类约束。critic 给一个数不会自动产生可信资本或风险上界。

### 4.2 非矩形的共同 μ 不能在各节点独立改写

若外部约束对一个预先固定的 law 集 \(\mathcal M\) 都成立，μ 是一整条程序的共同根 law。对固定参考 \(\rho\) 且所有 μ 被其支配，令 \(W_\mu=d\mu/d\rho\)。风险可以用
\[
c_{j,\mu}(h)\ \ge\ \mathbb E_\rho[W_\mu e_j\mid H=h]
\]
及同一 \(p_\rho\) 的 child 分配运输，根上施加每个 \((j,\mu)\) 的帽。隐藏 W 不因此成为 actor 可读输入。

效用则不能一般只在根重加权一次：μ 改变各条件 kernel，非线性 flow 的值也随之改变。必须按同一个 μ 构造整条递归，再比较同 μ 的旧新程序。

**非矩形反例。** 两个公开分支 L、R 各半；\(\mu_1\) 的后续值为 \((0,-1)\)，\(\mu_2\) 为 \((-1,0)\)。每个完整 μ 的平均都是 \(-1/2\)。分别在 L、R 取最坏条件值，会拼成 \((-1,-1)\)，得到 -1，而这个拼接 law 不在原集合里。加入一个共同单调 prefix flow 也不会消除差异。节点级 worst 可以构成更保守的放松，但不能冒称原共同 μ 问题的精确值或最优性。

同样，\(\min_\mu V_{\rm new}(\mu)-\min_\mu V_{\rm old}(\mu)\) 不是逐 μ 改善的下界。例如旧值为 \((-3,-1)\)、新值为 \((-2,-2)\)，两个独立 minimum 的差为 +1，但第二个 μ 上退化 1。严格共同-law 改善需要
\[
\inf_{\mu\in\mathcal M}
 \left[L_{\rm new}(\mu)-U_{\rm old}(\mu)\right]>0
\]
并同时满足原风险和费用门。每个输出各自做全根 μ 的 worst 以核一个“对所有 μ”的约束是合法的；问题在于把不同节点的条件 μ 任意拼接成一个新 law。


## 5. 非线性 flow 的单调性、费用运输和 max-lower 误差

### 5.1 可以直接核验的流恒等式

令 \(D_E(y)=4+(1-E)y\)。对 \(E\ge1,\ y\in[-4,0]\)，有
\(4\le D_E(y)\le4E\)，从而
\[
F'_E(y)=\frac{16E}{D_E(y)^2}\in[1/E,E].
\]
对任意 x、y 在该盒内，
\[
F_E(x)-F_E(y)
 =\frac{16E}{D_E(x)D_E(y)}(x-y).
\]
这是严格正的同段 secant；代码实际逐分数验证这个恒等式。[C1]
又有
\[
\left|\partial_E F_E(y)\right|
 =\frac{4(-y)(4+y)}{D_E(y)^2}\le1.
\]
因此同一个合法条件均值后的数值误差可以按 E 放大，而指数区间误差可以直接按其宽度加入。

这些性质不授权改变算序。取 E=2、两 child 值为 -4 和 0、各半：
\[
F_2(\mathbb E Y)=F_2(-2)=-8/3,\qquad
\mathbb E F_2(Y)=-2.
\]
把 flow 移进条件均值改变任务；只匹配末端边缘分布而不匹配信息揭示时序也不够。

费用同样不能自由提出。取 E=2、y=-1、c=1：
\[
F_2(y-c)=-8/3\ne-13/5=F_2(y)-c.
\]
当前终端费必须先进入原 G，再经过同一递归运输。若仅增加已明示的终端费且状态、动作、law、时间和公开信息都相同，可以用上述导数界给损失上界；新增查询延迟或改变分支不在这个“只改终端费”的推论内。

### 定理 4：合法 max-lower 表的整体区间保证

设每个 terminal 有真实值区间，每个服务 lower/upper operator 对整个声明盒有效且单调。对 choice 计算
\[
L(s)=\max_a L(s,a),\qquad U(s)=\max_a U(s,a),
\]
并用精确下端点选择一个达到最大值的动作，保留固定 tie 规则。假设这些选择组成一个原类允许的完整策略 \(\hat\pi\)，且对该策略用同一真实图重新评价。则
\[
L(s)\le V^{\hat\pi}(s)\le V^*(s)\le U(s).
\]

**证明。** terminal 显然。服务上由 child 下界及 operator 单调性，策略真实值不低于其 lower backup；由 child 最优上界得到最优值上界。choice 的被选动作达到 L，后继又使用同一套合法 max-lower continuation，故其 lower backup 就是 L。任意动作最优值不超过对应 U，再取最大。有限拓扑归纳完成。□

因此可直接报告
\[
0\le V^*-V^{\hat\pi}\le U_{\rm root}-L_{\rm root}.
\]
若部署策略并非这个表，而是经过 affine 表示、RNE、clip 和 tie 处理的 actor，应使用**该实际策略独立评价的**下界 \(L_{\rm actor}\)，只能报告 \(U_{\rm root}-L_{\rm actor}\)。不能把表的下界给一个尚未验证动作一致的参数模型。

### 5.2 误差沿实际 DAG 的运输

设 terminal 区间宽为 w。对一个服务，真实 E 的认证上界为 \(\bar E\)，该段数值封闭宽缺陷为 \(\delta_{s,a}\)。则可用
\[
w(s,a)\le \delta_{s,a}
 +\bar E_{s,a}\sum_o p(o\mid s,a)w(s_o),\qquad
w(s)\le\max_a w(s,a).
\]
这里引用真实 child，不要求边只跨一个人工编号层。零时长的精确 choice 不增加 flow 误差。局部误差来自何处必须分别记录：terminal assessment、概率/系数、算术区间和边界绑定不能重复扣算或默认为零。

当前原核的 48 项 Taylor 尾界小于 \(2^{-192}\)，outward Q96 的单端舍入小于 \(2^{-96}\)。以真实 flow 作比较，每段单端缺陷小于 \(2\cdot2^{-96}\)。完整路径至多 11 个服务，真实指数总和至多 \(31/32\)，故乘法放大严格小于 3，单端误差保守界为
\[
11\cdot3\cdot2\cdot2^{-96}=66\cdot2^{-96}.
\]
两端总宽严格小于 \(132\cdot2^{-96}\)。这解释了源中相同表的 lower 等于 scalar lower、policy upper 不高于 scalar upper，以及最终 gap 的声明。[C1,C3] 它不适用于改变 flow、时钟或中断模型后仍直接沿用的 11 层数字。

一般有 \(K\) 个服务、\(\sum 4a\,d\le A\)、单端局部误差至多 \(\varepsilon\) 的路径，安全简化为 \(e^A K\varepsilon\)。更精确的界使用上面的条件概率递推。若局部缺陷按真实时长界为 \(\varepsilon_s d_s\)，才可进一步沿同一运输按总时长估计；不能把两个分别取 worst 的项相加后冒成一个共同的时间积分。

### 5.3 固定策略比较的有符号恒等式

取一个在共同状态/动作域上定义的 reference potential u，terminal 与原 assessment 相同。对 candidate \(\sigma\)，定义真实局部 defect
\[
d_\sigma(s)=B_{s,\sigma(s)}(u_{\rm child})-u(s).
\]
令 \(\Delta(s)=V^\sigma(s)-u(s)\)。在当前单流服务上，
\[
\Delta(s)=d_\sigma(s)+\gamma_s
 \sum_o p_\sigma(o\mid s)\Delta(s_o),\qquad
\gamma_s=\frac{16E_s}
 {D_{E_s}(\mathbb E_\sigma V^\sigma_{\rm child})
  D_{E_s}(\mathbb E_\sigma u_{\rm child})}>0.
\]
逐层展开，根相对 u 的差是同一 candidate law 下、沿实际路径的正 secant 乘积对这些局部 defect 的加权和。选择节点可作为零时长确定转移纳入。只有 u 在根等于真实 baseline 值，这才直接是 baseline 改善；若其根误差至多 ε，还须从改善下界另减 ε。

这个公式不假装“candidate 前缀加 incumbent 后缀”总是一个静态共享-key 可部署程序。u 可以是固定图上明示的 counterfactual potential；若 u 真是一个兼容 continuation 的值，相应 Bellman residual 才能为零。如果把已绑定 key 放入状态后收紧了菜单，旧策略动作可能不再合法；此时必须重新定义兼容 potential，或保留它实际非零的 residual。terminal 不等原 assessment 时还要加 terminal residual。

对有符号 child 下界 g，若只知道 \(m\le\gamma\le M\)，正确运输是
\[
m\,g_+ + M\,g_-,\qquad
g_+=\max(g,0),\quad g_-=\min(g,0).
\]
把负改善乘下界会不安全；把正改善乘上界也不能当下界。

### 5.4 Critic 误差何时能变成 regret 界

若真正最优 continuation 的 action 值为 \(Q^*(s,a)\)，并有整个合法菜单上的统一界
\[
|\widehat Q(s,a)-Q^*(s,a)|\le\epsilon_s,
\]
而实际 selector 的 score 最大化缺陷为
\(\alpha_s=\max_a\widehat Q(s,a)-\widehat Q(s,\sigma(s))\ge0\)，则
\[
V^*(s)-Q^*(s,\sigma(s))\le2\epsilon_s+\alpha_s.
\]
将这个局部损失按上一节的实际正运输递推，得到根 regret 上界。

这是关于 Q* 的估值界，不是 normal-equation residual，也不是一个相对于任意 teacher 的 training MSE。原 native selector 在合法分数平局时可回到 slot 3，即使 3 本身不在最高分集合；所以未经 margin/真实 tie 验证，不能直接把 \(\alpha_s\) 写成 0。[C1] 本轮精确 Fraction max-lower 表使用不同的明示选择规则，其保证不能偷偷转交该 selector。

运输中的可达权重随 policy 改变，secant 也依赖被比较的 continuation。旧策略从未进入的状态在旧 occupancy 下权重为零，新策略却可能进入它；只降低旧 occupancy 加权 MSE 不保证改进。

可以冻结的有效权重必须有覆盖理由。例如固定 \(\nu(s)>0\) 覆盖全允许可达 decision 集，且对所有候选 \(m_\sigma(s)\le C\nu(s)\)，其中 \(m_\sigma\) 是访问次数的期望、总和至多 K，和前面的局部 defect \(d_\sigma\) 不是同一量。令沿路径的累计 secant 因子为 \(\Gamma_n\le e^A\)，则由 Cauchy–Schwarz，
\[
\mathbb E_\sigma\!\sum_{\text{decision visits }n}
 \Gamma_n\epsilon_{S_n}
 \le e^A\sum_s m_\sigma(s)\epsilon_s
 \le e^A\sqrt{KC\sum_s\nu(s)\epsilon_s^2}.
\]
再乘局部 \(2\epsilon_s\) 的系数并加入 selector 缺陷，才得到相应 regret 界。没有覆盖常数 C、Q* 误差证明和实际 selector 接合，就不能把“加权 MSE 更小”当作 NDU 更高。

## 6. 联合 law 或 encoder 有误差时还能证明什么

在同一个合法菜单、同一终止/边界含义和同一值盒上，若服务 joint kernel 的 TV 缺陷至多 \(\eta_{s,a}\)，则对任意盒内 v，
\[
|\mathbb E_p v-\mathbb E_{\widehat p}v|
 \le {\rm span}(v)\,{\rm TV}(p,\widehat p)
 \le4\eta_{s,a}.
\]
若另有指数误差 \(\xi_{s,a}\)、已证明的 encoder/状态 lift 算子缺陷 \(\delta^{\rm rep}_{s,a}\) 与数值缺陷 \(\delta^{\rm num}_{s,a}\)，则一个安全整盒 operator 误差为
\[
\delta_{s,a}\le
 4\bar E_{s,a}\eta_{s,a}
 +\xi_{s,a}
 +\delta^{\rm rep}_{s,a}
 +\delta^{\rm num}_{s,a}.
\]
再按第 5 节真实 child 递推，得到值界。

“Joint”在此包括下一可见状态、任务结果、延迟、费用、失败和公开信息时序的联合关系。仅 terminal 边缘或独立的每输出风险拟合，不识别它。若状态集合不同，必须先给保合法性的共同 lift；不能把两个无对应的状态直接代进 TV。

风险需要自己的界。对二元 e，单步期望误差至多 TV；对条件资本则是 \({\rm span}(c)\,TV\)，并保留其自己的 representation 缺陷。效用 residual 不推出风险上界。硬预算还必须逐结构分支精确成立，不能用 TV 小来赦免一个真实可达的违规分支。

若未来采用有限条件采样，必须事前固定每个 history/action 行的完整 atom 语义、样本数与抽样条件。对一行 k 个原子、固定 n 个条件 iid 样本，
\[
\Pr({\rm TV}(\widehat p,p)>\eta)
 \le(2^k-2)e^{-2n\eta^2}.
\]
证明是把 TV 写为有限子集上的单侧概率差最大值，再对非空、非全集的子集逐一用单侧 Hoeffding 并 union。跨行 union 不需要各行独立；行内抽样假设仍不可省。非预定停止或 off-policy 日志不能自动套这个式子。

同一整盒 TV 事件对事前固定域中的所有 bounded continuation 统一，因此可用于该域内后续数据选择的 critic/策略；但不扩到未覆盖动作、未定义失败分支或后来修改的任务。这里仅给可用的条件推论，没有给当前 FIT64 一个新的统计置信声明。


## 7. 最小接口增量：哪些可以复用，哪些需要新证据

可以直接复用的是原 flow/interval 内核、构造者所有的执行状态转移、paid/held ledger、完整公开事件图、相同表的独立风险/值评价，以及原始输出保存规则。需要新增的是**明确的数据和可执行状态覆盖**，而不是一个没有对应服务的万能 oracle。

| 接口 | 最小内容 | 当前证据边界 |
|---|---|---|
| TaskEpoch | 外部 assessment、费用单位、递归算子、root law、输出/失败规则、数值版本 | 本次有限 English profile 已明示；不等于通用模型任务 |
| ObservableState | 当前公开历史或已证明充分状态、belief 所需信息、exact clock/ledger/paid/completed | 当前图完整历史可用；800 actor 的域外充分性未证 |
| LegalAction | 真实 API 与前件、完整 reservation、可能返回/失败、确定或随机 duration | 仅已注册动作可执行；一般抢占/恢复未实现 |
| JointTransition | 下一可见状态、输出、成本、时间、失败的同一条件 law | 当前是冻结有限 nominal-success law；真实 failure law 为空 |
| PolicyCompatibility | 同一个 shared key 的全局动作一致、或参数 artifact 与真实 selector | 当前有限表可核；参数可实现性须另证 |
| RiskCapital | 每输出同 root law 的 child allocation 与 terminal domination | 不是独立 clip 的风险预测分数 |
| NumericalWitness | 原 flow 区间、完整上下界、实际策略下界、所有缺陷与资源余量 | 当前 Q96 区间有明确证明；换算子须重新检查 |
| ActualReceipt | 真正服务调用/返回、paid 资源、失败前缀、实际字节和外层终态 | 源级数学不能替代实际执行回执 |

当前冻结输出已经为接合提供了具体位置：
- COMMON_CLOCK_GRAPH.json 保存实际定义的节点、public events、support、菜单和资源状态；
- GRAPH_ISOMORPHISM.json 检查新旧图结构对应，不能单靠新的 gid 等同旧节点；
- ZERO_RISK_CONTINUATIONS.json 保存各 choice 的合法 tail、费用和 support 检查；
- COMMON_CLOCK_TEACHER.json 给 scalar 上界；
- SHARED_PUBLIC_POLICY.json 给固定公共表；
- COMMON_CLOCK_SELECTED_POLICY.json 对该表重新评价；
- VALUE_COMPARISON.json 比较同一 law/费用下的固定程序及明确程序并集。[C3–C5]

这些字段能回答有限对象的数值、风险和兼容问题；不能仅凭输出名把它们升级为新的真实转移 kernel 或 native 部署资格。下次科学实际到达后，应按原门接合，不因这里的理论增加一轮重跑。

## 8. 哪些最小新增实验能够支持或证伪推广

### 8.1 充分状态的反例搜索与条件转移检验

先固定任务、可见信息和小型动作目录。对同一个候选状态表示，寻找不同公开历史落入同一表示、但合法菜单或后继条件 law 不同的情形。菜单/paid/预算差异可由代码直接反证；未来结果差异需要同 history/action 的联合记录。一个真反例就足以否定该表示在该域内的充分性。

没有发现碰撞不证明连续输入域上的充分性。要得到可用近似结论，需要一个事前声明域上的 uniform representation/operator 缺陷，或只对一个有限完整可达集合作出结论。不能用训练标签预测准确率替代这一检查。

### 8.2 真实动态控制与其合法对照

最小实证仍可保留两个输出。让原 API 真正执行若干已注册的 Refine/paid Emit/查询路径，并记录两次或多次决策所见的完整状态。动态收益必须相对一个范围清楚的合法 comparator：
- 事先固定的完整低费程序；
- 在已付查询之后的 charged compiled successor；
- 相同风险/费用约束下可执行的固定公共表或参数 actor。

若 comparator 在 I0 后也能选择程序，必须给它同样明确的入口费用和信息；若它只能在 I0 之前预承诺，结论只相对于这个较小类。零风险本身不证明“动态”有价值：一个总是 full-refine 的固定程序也可能零风险。动态价值要由相同原始起点下的严格值差、真实不同的中间决策和完整费用共同证明。

将有限表接到参数模型后，逐 reachable key 核真实 RNE、clip、tie 和动作，不仅看连续分数接近。若只有表的上界而模型未匹配动作，报告仍是上界和未闭合表示差距。

### 8.3 失败、延迟与中断是另一项必要实验

当前 nominal graph 没有识别硬件/服务失败 law。下一协议若要求失败包含的风险，必须预先定义未完成输出、deadline、取消及未知结算的终端处理，并保留所有失败行，不按结果删行。

真实 duration、实际 consumed/held、输出是否已提交和错误码要与同一次服务结果联结。不能拿独立的平均延迟表与独立的标签表拼成一个 joint kernel。也不能假设旧 post-Emit 状态可恢复：互斥动作的数据可以来自各自新建的合法 session/episode；不需要、也不允许伪造同一已消耗会话的多个实际未来。

一个有正概率且无法补救的失败分支，若缺失输出计错，就直接否定严格端到端零风险。它不否定 nominal success 子问题的已证结果，只改变要解决的完整任务。

### 8.4 新数据与训练/校准/测试隔离

现有 FIT64 是开发过的有限对象，当前新任务头、表与数值证明也以其为范围。已有旧 CAL/UJI/test 暴露不能换名为独立新验证。下一泛化协议需要在候选及其有限比较目录冻结后，获得真正未参与该选择的新评价数据；当前缓存没有授权把任何已有暴露域当作这个新集合。

训练可以使用被允许的旧训练材料。开发内部再分割可帮助避免同一 suffix/root target 的选择偏差，但不是自然泛化证据。独立 calibration 只用于预定的有限接受规则；最终 test 在训练、算法、阈值、预算和数值 profile 全冻结后读取。失败保留，不能根据该 test 再挑动作目录或费用。

若只有 logged partial data，必须有已知行为 propensity、完整条件支持和适用的估计界；没有记录的 counterfactual 输出仍是未知。仅完整策略终端回报，也不必然识别每个 history/action 的递归 operator。对于有限图，可以通过事先固定的一组新合法 action trials 识别所需的条件 kernel，无须观测所有互斥动作之间不存在实际联合含义的“全潜在世界”。

即使独立 n 个二元测试都没有错误，没有额外结构假设也只得到置信上界，例如置信度 \(1-\delta\) 下的 \(p\le1-\delta^{1/n}\)，不是严格 \(p=0\)。严格零风险需要完整支持与任务语义上的证明，或把主张明确限定到已枚举有限 law。

## 9. 可以作出的结论与仍须保留的开放项

本稿给出的可检查结果是：

1. 明示的受控充分状态和可拼接条件下，有限多输出 DPP 成立；
2. 部分观测需要保留未来条件 law 的充分信息，联合 belief 是一个有条件适用的实现方式；
3. 共享 key/参数约束、风险资本和程序入口可能破坏未经约束的逐节点 pasting；
4. 当前 flow 的正 secant、数值区间和同 law 比较给出严格的有限 max-lower regret 界；
5. 只有在完整合法菜单和共同 lift 上，joint-law/encoder 缺陷才能按同一递归运输；
6. FIT64 的零风险 separation 是强有限支持与可完成 tail 的结论，不能代替新域、真实失败或参数部署的证明。

一个真正动态组合控制的下一步，应先选择一个足够小、能完整记录合法 action/observation/paid 状态的目录，把“全表可行下界—scalar/受约束上界—真实参数策略”三者接合。若它在同一外部任务、同一根 law、完整费用和逐输出风险上出现严格正下界，再扩大数据或动作范围。扩展的每一项都要保留原 counterexample 和负结果，不能用更宽的问题名称掩盖更换的任务或允许类。

### 来源与本轮活动

全部 C 编号来自已授权全文取得并保存的 bundle：

- Git blob: 583d99e72c08bab8ea47365b88aedaf023670b34
- bytes: 2,070,854
- SHA256: 96fad9ca992adbf3dea9f621f344ddec4fa72563a11ee23777de4f64b45062d4

| 编号 | 包内原文件 | bytes | SHA256 |
|---|---|---:|---|
| C1 | cloud_source/common_clock_reference.py | 18,142 | 7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed |
| C2 | cloud_source/common_clock_graph.py | 15,474 | 6f46367f0fbd8bf16b400dd514e427b93f53e1b9d88ecf3794c07f88518ed8df |
| C3 | cloud_source/task_rebuild_values.py | 18,509 | d8d11459ee33d7e4db4487be67513173081b5326c494114d5e2c5e88135ac4af |
| C4 | cloud_source/task_rebuild_structure.py | 13,762 | 5f686007a4abb2f7b87be4e361301e3743b8a1fed1fddf7d8cb410c053a11aa7 |
| C5 | cloud_source/task_rebuild_run.py | 9,452 | 227430848b0cd3b2111a9e63bfcd20d37832ecfb94d29f90833c5df84e88d1f2 |
| C6 | cloud_source/task_rebuild_inputs.py | 15,357 | 9571efb12b4a9b9923b0bfb9427d395093c3c9d8bd40ed157a19a11545b21d6f |

本窗口重新核对了 C1–C3 的完整函数及 C4 的相关结构断言；其余引用沿既有全文审阅缓存。ep11_peer 对静态 shared-key 的 sibling 兼容界限作了独立纯符号补充；不把此沟通冒作全部文稿的另一份独审。数学例子是解析反例，没有执行新的数值候选。

本稿新增 Git/H/模型/拟合/oracle/科学重跑次数均为 0。稿件在会话缓存，未发布新普通 ref；Root 仍是唯一实际执行和接受者。
