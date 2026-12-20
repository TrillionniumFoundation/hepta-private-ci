# 两列递归单调性：最终独立窄审

已全文读原 verify_mixture.py 281 行、THEORY 80 行、INPUT 和 PROCESS，并核最终三处增量。最终 source 16095 B / SHA256 efe91f1951d82f2951920b22a4a0f03b6822a79762152e0f8835e97aa9bbe17f / 4ac47870d2a8e6890ee9a21ef946bff1126232f7；INPUT e8e5e797 原字不变。声明的有限两列域内无剩余静态阻断。14项字面/身份核＋17项有限Fraction核通过；没有执行/导入原源、AST、模型、LP/DP、exp/log、随机、远程进程或ref。

## 数学闭合

同一完整公开first group的A/B reach同为r>0，故组内后验A概率仍为p。m=mB+pΔm、s2=s2B+pΔs2，f=m−α(s2−m²)，有 f′=Δm−αΔs2+2αΔm m、f″=2αΔm²≥0。因此f′(1)≤0足够全区间非增；某正reach组f′(1)<0足够该组严格。h′>0把该顺序传给child。若reach不同，后验是prA/[prA+(1−p)rB]，当前公式不能使用；源码真实核全部group reach，不仅比较feature。

根对继续值的偏导为w[1−2α(x−M)]/h′。当前α=0或1/4、x,M∈[0,1]，括号≥1/2，故正质量严格child使根严格递减。首次continuation公开J时，child端点a≤b；同uniform标签耦合即可给逐点顺序。直接导数Σr(a−b)[1−α(a+b)+2αM]亦同号。全等只给弱单调，不能冒称唯一最优。

C=max(|f′(0)|,|f′(1)|)控制全区间；child导数或端点差至多qC，根再乘q(1+2α)，两种信息模型均得K=q²(1+2α)ΣrC。三个profile前因子1、3/2、32/27，C本身依profile，不能跨目标只比较该因子。参数不同的两层不能直接沿用平方。

质量门给[L,U]，严格递减的连续最优为L。p64=ceil(2^64L)/2^64仍须≤U，否则无可行格点；例如[L,U]={1/3}。已证条件下0≤V(L)−V(p64)≤K(p64−L)≤K/2^64。严格情形K>0才可把末项写严格小于。当前源码单列不伪造混合搜索。

完整来源合同与相同评价filtration给pε=ε+(1−ε)p64、V(1)≤V(pε)≤V(p64)。全部ε保持floor还须U=1；一般U<1仅ε≤(U−p64)/(1−p64)。hidden-J不能额外公开error flag/word/J；另一个变体仍只在first continuation公开J。新增费用、聚合时点和物理kernel均不由此覆盖。

信息条件确实必要：两层均用E−Var/4，A恒1/2、B公平{0,1}且列各半。隐藏J值15/32，first continuation公开J后为15/32−1/4096，同terminal law而值不同。17项Fraction核包含该反例、非dyadic单点和常数；没有评估新实际根。

八根1/8均值的可分性要求合法公开根可区分、独立混合可配置且所有跨根public/feature aliases保持。不得按隐藏context拆策略；有限持久J控制器不等于115共享NN参数，更不推出一般NDU/P50或新583913生成器最优。

## 最终源与未证出口

五固定JSON绑定同677d、原95899κ、实际controller、既有递归输入和profile。16根/6双列、全部条件矩/端点导数/质量区间/ceil/K/既有controller一致性均保存。first-event不符留INAPPLICABLE；符号条件不成立留false，不改profile或删组。输入完整性错误正常拒绝，complete不等于established。

首版未证时仍无条件命名optimality-gap，是已提出的解释风险。final加gap_established=monotonicity&&quality_valid&&selected_matches；未证时optimum字段null，candidate_rounding_expression保留。cohort同样受完整established保护。三处正反替换逐字还原，PROCESS仅source身份级联，INPUT/理论原字不动；PREEXECUTION_GAP_GUARD保留旧源未执行史。任意错误率端点必须与all_error_rates_bound_established合读，false时不授包络。

原输入后像、create-only五件、manifest、4MiB总界和正常exit须合并验收。单进程AS256MiB、CPU60/61、work100/alarm110不是cgroup；receipt是出版前计量。本审只证明冻结源码/数学适用域，不预填实际导数条件。ROOT正常运行与actual另行核验。

