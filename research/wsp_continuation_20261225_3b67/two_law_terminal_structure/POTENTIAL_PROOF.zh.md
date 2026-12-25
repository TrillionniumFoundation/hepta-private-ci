# 两种固定 law 的状态边势与共同占用测度：待验充分条件

## 范围与输入

只处理已曝光第一 development world 的有限 state+exact-fee DAG：396 个节点、437 条原始 continuation event、六个动作及六步期限。输入是旧研究的 `SUPPORT_INPUT.private.zip`；冻结协议记录原 ZIP、原成员清单及本源码的 SHA256。P0 从原四个精确 Fraction 闭包读取，833 个标量分别对应 396 个条件正类概率和 437 个边概率；不能用存档中的 learned 浮点数代替。P1 严格复用旧评估器：将 archived independent 的 binary64 概率转换成精确 Fraction，再除以该动作行的精确和。子节点和 exact fee 的映射也逐项核对原评估器。不是新 law、候选或分布拟合。

原 LP 的转移系数是同一 `(parent,action,child)` 下所有 event 概率之和。本诊断先聚合，再验下述等式，同时保存全部 437 个原 event 的四种零/正支持分类。逐 event 等式比聚合条件更强，不能用它的失败否定原 LP 的聚合条件。原 emission 编号只作来源索引，不是控制器额外输入。

合法控制器使用共同的当前可观测状态、已知 exact fee、tick 与 legal mask，不能读取 law 标签或 evaluator 的 raw posterior。源码另检查不同节点是否具有相同的完整 public-state+fee 身份；若存在别名，无约束的一份节点 occupancy LP 仍可能允许非法区分这些别名，必须另加策略相等约束，不能仅凭边势放行。这个 source-graph Markov 类本来就可能比原 159 权重与其压缩特征更大；本诊断不证明权重可实现性。

## 命题与零概率情况

设 P_i(v|u,a) 为 law i 的已聚合转移概率，两种 law 同根、同控制图和合法动作。若存在有限非负数 rho(v)，满足 rho(root)=1，且所有聚合边均精确满足

`rho(v) P0(v|u,a) = rho(u) P1(v|u,a)`，

则对每一个共同 Markov 策略 pi(a|u)，到达概率与 state-action 占用满足

`d1(v)=rho(v)d0(v)`，`x1(v,a)=rho(v)x0(v,a)`。

证明按 DAG 拓扑序归纳。根处到达概率均为 1。对非根 v，

`d1(v) = sum_{u,a} rho(u)d0(u)pi(a|u)P1(v|u,a)`

`        = rho(v) sum_{u,a} d0(u)pi(a|u)P0(v|u,a) = rho(v)d0(v)`。

证明只使用同一策略与精确边等式，不需要把两种 law 的占用独立优化后拼接。

不除以零概率边：P0=0、P1>0 时必须有 rho(u)=0；P0>0、P1=0 时必须有 rho(v)=0；双零边无约束。若 rho(u)=0，该节点在 law1 下无占用，P1 的后续正概率仍与零占用相乘。若 d0(v)=0，则 d1(v)=0；从 occupancy 重建 pi 时可在这类节点使用同一个预先指定的合法动作。rho(v)=0 但 d0(v)>0 时按 P0 占用重建 pi，law1 不访问该节点。

本次固定源已有 primary 全正支持声明，但诊断仍逐边分类，并逐节点检查从根的可达性。若实际源与声明矛盾，或有 primary 不可达节点，则保留 PRECHECK 并拒绝把结论外推到该情形；没有偷偷给不可达节点指定一个任意 rho。零占用是某个策略的零占用，和该节点在全动作控制图上不可达是两件事。

## 精确构造与失败见证

每个 primary 可达节点选择字典序最小的 primary 正概率根路径。只乘沿途的 chance transition，得到 M0、M1，并令 rho=M1/M0。动作选择概率不属于这两个乘积；对任何使用共同策略且使该路径概率非零的控制器，动作因子在 law 比值中抵消。

若存在上述势，则沿路径的等式逐步给出唯一的 rho，所以该构造不会错过符合条件的势。随后每条聚合边仅计算一次精确 residual；Fraction 是否等于零是唯一判据，Q64 只是向外显示界，绝不作为容差。

若失败，选子节点 tick 最小的失败边。用该子节点的 canonical 路径，以及该边父节点的 canonical 路径加该边，分别重新乘出两种 law 的路径概率，保留全部边索引、动作、状态、fee、tick、概率身份与非零交叉积。所有较小 tick 的边等式已验证，且每条边 tick 恰加 1，因此这是本控制图中最短深度的 history-ratio 冲突见证。遇到 primary-null/secondary-positive 路径时报告支持不支配，不构造除零比值。本固定源预计 primary 全正，但源码不以浮点数掩盖任何零边。

失败仅否定本次“同节点 history likelihood ratio 可压成一个 rho”的聚合边证书；不证明所有共同 Markov 策略不可能、不证明 robust gain 必为零，也不证明所有可能的 LP 压缩均失败。不能因此自动给控制器增加完整历史记忆。

## 终端随机性不能从边势推得

同节点两种 law 的 terminal posterior 分别读取、分别保存。控制状态的 RN 关系不能自动提升为终端 reward/loss 的 RN 关系。旧合同中的 STOP=0 收益为 -fee；SUBMIT_0=4 与 SUBMIT_1=5 的收益为 1-fee 或 -1-fee，成功概率分别是 `1-p_i` 与 `p_i`。两种 law 必须保留自己的这些条件系数。根 K=0 返回的是 SUBMIT_0=4，而不是 STOP=0。

设终端条件均值为 r_i(s,a)，条件 hinge 为

`h_i(s,a;eta_i)=E_i[max(loss-eta_i,0)|s,a]`。

continuation 列的 r_i 与 h_i 为零。设 w0(s)=1、w1(s)=rho(s)，则在边势成立时

`mu_i=sum_{s,a} w_i(s)x0(s,a)r_i(s,a)`，

`N_i=sum_{s,a} w_i(s)x0(s,a)`，

`F_i(eta_i)=eta_i+20 sum_{terminal s,a}w_i(s)x0(s,a)h_i(s,a;eta_i)`。

这里 alpha=.95；每个已访问 state-action 消耗一单位旧逻辑 call，路径在 tick t 终止的调用总数为 t+1。源码对 terminal tick+1 单独留记录，并不把两种 law 的 terminal posterior 当作相同。没有额外计入尚未实现的新 RNG、native gate 或 host 编码的物理成本。

CVaR_i 是 eta_i 上 F_i 的最小值。于是固定一个 `(eta0,eta1)` 时，使用 P0 的流量守恒、x0>=0、两种 law 各自的旧 mean/CVaR/call 三预算，以及

`mu_i - F_i(eta_i)/4 - N_i/100 - B_i >= t`，

可以写成一份共同 occupancy LP；B_i 是该 law 自己的既定根终端基线 J。这里 t 比较的是相对各自基线的共同增益，而不是把 primary 的基线套到 secondary 上。固定 eta 使用的 F_i>=CVaR_i，因此其精确可行策略是安全的下界候选；单个 eta 对的最优值不能冒充全局最大值。

若 terminal 支持与原源相同，旧研究的全部 276 个 loss breakpoints 是可用的 eta 超集。全局精确表述原则上要取至多 276^2=76176 个 eta 对多面体的并集，或用经过验证的上界排除其中部分。每个策略可为两种 law 分别选择自己的 CVaR 最小 eta，不能从某个既有候选共用 eta=1 推断全部策略也共用 eta。本次不建立或求解任何一个新 LP，更不遍历这些 eta 对。

## 信息合同与后续上下界

原 DAG 有汇合节点，当前状态可能忘记过去动作时序；例如 source node26 可由父10的 WAIT 与父11的 READ 到达。把这些历史拆开，通常给控制器增加了记忆。即使完整 history 上的共同 realization plan 可对固定 eta 形成线性问题，也只能先作为扩大策略类的上界，不能直接宣称它属于原 current-state Markov/159 类。

边势失败时，直接保留 `x_i(s,a)=d_i(s)pi(a|s)` 通常是双线性共策略约束；分别优化两套 occupancy 后拼接会泄露 law。有效的上界可以放松这个共同策略条件，或使用经证明包含原可行集的 McCormick/完整历史松弛；需要精确可复核的对偶或区间界，不能把浮点求解器显示的 gap 当证明。有效下界仍包括既有 q=0 的零增益；任何未来新共同 rational policy 必须对两种 law 的原三个预算和各自基线分别精确验收。

旧 primary 单 law 的全 eta 全局上界减去 primary 自己的基线，是任何共同策略 minimax 增益的一个上界，不依赖本势成功；不需要为了拿这个已有上界重跑 primary。对新共同问题，也不能未经证明复用单 law “至多三个随机自由度”的旧恢复结论：两套预算与 minimax 约束改变了多面体结构。

唯一获准的新执行是本冻结概率诊断：读取固定档案、验证 833 个精确数与 437 个 event、聚合并检验所有边残差、必要时输出最短冲突见证。0 新模型调用、0 PMF/LP/DP、0 候选、0 native、0 权重修改。正或负诊断都按原冻结协议记录，失败保留且不自动重跑。
