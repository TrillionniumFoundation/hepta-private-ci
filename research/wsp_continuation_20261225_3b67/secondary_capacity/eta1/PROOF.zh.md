# Secondary 单 law、固定 η=1 的容量资格

状态：新设计；科学执行为零。本文与 SOURCE.py、PROTOCOL.json 一同冻结后，仍须 root 静审授权方可执行。旧 276-LP、共同 U11/L11、两区间与 Farkas 结果一律不改写。

## 1. 本轮唯一问题与明确不回答的命题

在同一个 396-node / 437-edge 源图上，改为单独优化原 archived_independent law。E6 只提供该 law 原有的三项预算：

- 期望 reward 不低于原 E6 mean；
- CVaR_0.95(loss) 不高于原 E6 CVaR；
- inclusive logical calls 不高于原 E6 calls=7。

增益参照是该 law 的 root SUBMIT_0（action4），不是 E6，也不是 STOP（action0）。目标仍是 J=mean−CVaR/4−calls/100。未改变收费、reward、目标权重、控制图、原始观测合同或终端 label 核。

本轮只有一个数值 LP，固定 η=1。最大化的是固定 hinge 的 J_1，它是实际 J 的下界。一个通过精确全 PMF 和原三预算的实际 J 严格正增益策略，足以证明此 law 的原目标容量为正。一个 η=1 的零最优值、数值 infeasible 或未取得正候选，都不能证明所有 η 的真实容量为零。删除 primary 后，旧 primary 276 项筛选不能作为 secondary-only 的全 η 筛选。

## 2. 输入和 law 的身份

原概率源码 SOURCE.py（45232 bytes，3cfd20f6…）仅以其原字节导入函数；不调用它的 main、旧 sweep 或 synthetic backend LP。

SUPPORT_INPUT.private.zip（727420 bytes，fc107246…）按原 manifest 验证全部29成员。原 primary closure 的833个 Fraction 只作源图和合法动作绑定；secondary 按原 secondary_nodes 的规则，把每一保存浮点概率解释为精确 F64 有理数，并按该行精确和归一化。这项旧归一化修正原样记录，不改用 primary 概率。

再逐项绑定已保存 potential 资格：

- 396 个 state、exact fee、tick；
- 437 个聚合控制边的两 law 精确概率；
- 792 个分别属于两 law 的终端 posterior；
- 原完整可达性和无 state+fee alias 的已存结论；
- rho 加权残差，绝不把零加权残差解释为两转移概率相等。

本轮不重拟概率模型、不生成 world、不把 secondary 称为新 holdout。潜在模型的数值正确性和 T/K 对完整 canonical history 的条件充分性仍继承源合同，不能从一张经验聚合表推出真实环境具有 Markov 性。

E6 的保存 PMF 仅解码一次；root SUBMIT_0 直接从原 node0/action4 的两个终端原子构成。两者精确指标必须与旧共同 Q1 的 full Fraction 字典匹配，E6 还与旧 NDU RESULT 的 SHA/Q64 绑定。由此避免误把 +0.12079 的 E6 改善当成本轮 root 相对严格正增益。

## 3. 单 law occupancy LP

令 x_(v,a)≥0 为 secondary 下执行合法动作 a 的期望占用量。共有1453个变量，无 z 缺陷辅助变量、无 free tau；单 law 不需要两 law 的 rho 耦合。

每个节点有流守恒：

sum_a x_(v,a) − sum_(u,a) T1(v|u,a) x_(u,a) = 1[v=root].

共396条等式。源图每次 continuation 严格增加 tick，deadline6，终端动作在当前 tick 计一次调用。因此每个完整 episode 最多7次调用。对任何规范 history 策略（及独立内部随机化），在固定 T1/K1 对完整 history 条件充分的前提下，其聚合 occupancy 满足这些等式；同一 law 可把正占用处归一化为 Markov 策略保持终端节点/动作 occupancy，因而保持本模型的 reward/calls 联合分布。此处没有把两个 law 分别 Markov 化后再声称是同一策略。

对列 j=(v,a)，定义：

- r_j=E[R|v,a]，仅终端动作非零；
- h_j=E[(−R−1)_+|v,a]，仅终端动作非零；
- 每动作调用系数为1。

归一终端总质量为1，所以 H_1=1+20 h^T x。固定 hinge 原目标为

J_1(x) = (r−5h−1/100)^T x −1/4.

三个预算行依次为：

−r^T x ≤ −M_E6；
20h^T x ≤ C_E6−1；
1^T x ≤ 7。

LP 最大化 J_1−J_root。源码把 −1/4−J_root 存为独立 offset，避免漏掉全局 η 项或误把它加到所有 continuation 列。

Root SUBMIT_0 的 occupancy 仅 x_(0,4)=1，严格绑定预算和零增益，构成固定 η 问题的已知可行下界0。每次实际 PMF 校验都另验396条流守恒及三个预算行。

## 4. 真 CVaR 与固定 η 的界

H_η(F)=η+20 E_F[(L−η)_+]，CVaR(F)=min_η H_η(F)。

故 CVaR≤H_1，J≥J_1。本轮要求最终候选 H_1≤原 risk cap；这比只要求实际 CVaR≤cap 更强，是原可行集的一个固定 η 子问题。对最终候选再单独按最差5%概率质量精确计算真实 CVaR。

全 η 最大 J 等于多个固定 η LP 最优值之最大；其 union 不能以一个 η=1 上界替代。报告分别给出：

1. 固定 η hinge-gain 的可行下界、精确 dual 上界和 gap；
2. 已找到实际策略的 true-CVaR gain 与三预算门；
3. all-eta capacity_zero_claim=false。

若实际 J 高于固定 η dual 上界，不构成矛盾：这个 upper 约束的是 J_1，不是该候选在其他 η 上更高的 J。源码只用 final_hinge_gain 与该上界比较。

## 5. 有界数值提议与精确 dual

使用既有隔离 ROG Python，记录实际 NumPy/SciPy/HiGHS、CPU affinity、线程环境和 getrlimit；不安装包、不尝试不同 backend。固定 highs-ds、10秒 solver limit、两项1e−9 solver容差。容差仅用于提议，不进入精确资格。

记 c=r−5h−1/100。对 max c^T x+offset 的 dual，y 为396个自由 flow 乘子，z≥0 为三个预算乘子。必须有

s_j = Aeq[:,j]^T y + Aub[:,j]^T z − c_j ≥0.

从最小化 −c 的 SciPy marginals 取 y=−equality_marginals、z=−inequality_marginals，逐个转成精确 F64 Fraction。负 z 先截为0，仅作为新 dual 提议，再完整复核列。y 不截断。

令 e=max(0,−min_j s_j)。在 calls 行乘子上加 e。因 calls 行对全部1453个非负变量的系数都精确为1，修复后的每列为 s_j+e≥0，RHS 实加7e。因此

U = b_eq^T y+b_ub^T(z+e e_calls)+offset

是本固定 η 问题的严格有效上界。源码独立计算修复前/后全部1453列，保存两个完整向量、所有 y/z、截断信息、e 和 RHS，并核每列差恰为 e。不存在 free tau 列。

若数值状态失败或 marginals 不可用，不把 infeasible 当证明。保留精确 root 下界0及简单结构上界：终端 reward≤R_max、H_1≥1、calls≥1，故 J_1−J_root≤R_max−1/4−1/100−J_root。此上界仅供有界完成结果，不声称有用的紧度。

输入、代码、序列化、资源或精确验证失败则进入硬失败路径，最终 upper/lower 为空；不能把认证异常误报成数值“未解决但完成”。

## 6. 最多四个完整策略提议

完全复用原 frozen exact_basis_candidates 与 quantized_candidate 算术：

- 原支持 cutoff=1e−10；
- 若浮点支持给出的非默认动作自由流数 k≤3，原 DAG 消元生成 affine flows，再枚举至多三种 active budget 小系统；
- 每种小系统用 Fraction 解和 exact nonnegative/budget 门，得到明确的完整策略；
- 加入一个原 Q40 整数概率舍入 fallback；
- 总候选数≤4。Q40 fallback 的随机自由度不限制为3。

这是有限菜单，不声称找到了所有顶点。k>3 时不改 cutoff、不重求 LP，保留该原因后只做既定 Q40 fallback。

每个候选完整实际 forward-PMF 只执行一次。独立按导出策略逐 DAG 行传播，不能拿 solver x 当部署 occupancy。若来自 exact-basis，则其重建 occupancy 必须逐1453坐标与实际传播相等。所有候选（包括失败、无增益和回到 baseline 的）原样保留。

## 7. 精确 root 混合预算修复

若原候选违反某些固定 hinge 预算，与已知合法 root SUBMIT_0 做独立起始混合。令约束 k 的 baseline 值 b0_k、原候选值 b1_k、上限 d_k，则预先固定

lambda = min(1, all (d_k−b0_k)/(b1_k−b0_k) for b1_k>b0_k).

使用的是 mean/hinge1/calls 三个线性约束；不根据 gain 选 lambda。Baseline 所有预算可行，所以 lambda∈[0,1]。

原图 root 不重入。最终完整 Markov 策略只改 root 行：lambda π_raw(0,a)+(1−lambda)1[a=4]；其他行保持原候选。最终 occupancy 和 PMF 可分别精确写为 baseline 与 raw 的同系数混合。源码除了验三预算和单位总质量，还逐节点逐合法动作验证 x_final=d_final π_final，因此没有把单纯 PMF 组合误称可执行策略。

真实 CVaR 不对分布线性，不能把两个 CVaR 加权；对最终混合 PMF 重新精确算 tail。只固定 hinge、mean、calls 的线性性用于 lambda。最终 true-CVaR 三预算必须全部通过。

最终 root 概率是精确有理数，不自动满足 u32 或任何 native RNG 实现。这个阶段是数学容量资格，0 native、0 159 可实现性结论。

## 8. 选取和保存

Baseline 先入选，候选按既定 exact active-set 顺序、最后 Q40 顺序处理；只有 actual J 严格更大才替换。同值保留先入项。这个选择只在已曝光 secondary 源内，不能称新泛化选择。

固定 η lower 是所有已通过候选的最大 hinge-gain 与0之最大。实际容量见证独立按最大 true-CVaR gain 选择。全部 raw proposal、raw PMF、lambda、final policy、final PMF/复用引用、actual flow 和 row checks 都保存，逐候选完成即 fsync。两种选择目的与两种 gain 都显式记录。

最多1次 LP、4次实际策略 PMF传播，无新 world、encoder/head、BP、policy teacher训练、旧 DP sweep、旧 PMF重跑或原权重写入。E6只解码保存 PMF，root只构造原两个终端原子。

## 9. 资源、时序和失败

固定 CPU软/硬45/50s、AS1GiB、alarm60s；H 请求75s、CPU100%、MemoryMax512MiB、nice19。数值 import、matrix、LP、每候选验证和最终 source after 分项计时；总计含写出，报告写出前与写出后口径。记录实际 getrlimit，H 请求和运行中 cgroup enforcement 不能混为同一证据。

每文件解压/写出最多8MiB，产物总上限64MiB；Fraction分子/分母最多65536bit。所有 inputs/source/proof/protocol before/after 一致才标 completed。失败保留 prefix；hard kill 可能没有 FAILED.json，以 durable job 终态为准；不自动换key/调后端/扩大资源重试。

## 10. 这项容量门如何约束新信号研究

如果本轮找到严格正 gain，只证明 secondary 单 law 的一个原预算内策略存在，不证明任何共同控制器或历史 bit 足以可靠选择它。

若未来通过完整全 η 证明 secondary 容量为0，那么仅帮助识别 law、且在给定 law 后与本 episode 环境独立的额外信号，不能让该 law 获得原目标严格正增益。因为这种信号至多选择/随机化原单 law 策略，仍属于相同 T1/K1 条件下的合法随机 history 策略类。

本轮单 η=1 结果尚不足以作这个全 η 否定。因此在结果出来之前，新信号仍停留在合同/可辨识性设计；不得以 TV 跨过必要阈值就跳到大规模采样或称全部结构 blocker 已闭合。
