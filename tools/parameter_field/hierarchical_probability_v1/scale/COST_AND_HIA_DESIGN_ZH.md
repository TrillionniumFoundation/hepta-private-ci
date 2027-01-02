# 实际成本与 HIA 移植数值契约

本文只分析既有 50,000-token 单次运行和冻结源码，没有重跑实验或改变原件。下文新 HIA 布局与位宽是拟议契约，尚未实现或验收。

**现有 counts 和 global gap 使用稀疏活动路径；完整更新仍含 O(KV) 的参数 admission、候选重建、身份计算、未改行检查和输出。“Q96”不等于 96 位总字长，F64 也不能保证路径、责任、计数和判定精确。**

## 1. 实测证据和边界

数据见 [result.json](run_0001/result.json)、[gap.json](run_0001/gap.json)、[candidate_proxy_check.json](run_0001/candidate_proxy_check.json)。协议与源码身份见 [scale_profile.json](scale_profile.json) 和 [frozen_manifest.json](frozen_manifest.json)。逐项分析依据是冻结的 [model.py](frozen_source/hierarchical_probability_v1/model.py)、[statistics.py](frozen_source/hierarchical_probability_v1/statistics.py)、[interval_statistics.py](frozen_source/hierarchical_probability_v1/interval_statistics.py)、[solver.py](frozen_source/hierarchical_probability_v1/solver.py)、[arithmetic.py](frozen_source/hierarchical_probability_v1/arithmetic.py) 以及 [run_scale.py](run_scale.py)。

| 已测阶段 | Wall 秒 | Budget.op 次数 |
|---|---:|---:|
| 全树、模型、数据 admission | 1.206305617 | 210,186 |
| 稀疏 counts + bounded gap | 0.471375606 | 105,242 |
| 一次精确代理更新 | 4.362104006 | 439,318 |
| 候选代理内间隙检查 | 1.632103487 | 211,618 |
| 记录的总计时区间 | 8.353308590 | 967,388 |

这些阶段不是互为替代方案，不能将其相除称为加速比。总计时也不是进程启动到退出：起点在首次 `verify_bundle`、模块导入、协议读取和 Budget 构造之后；`--prepare` 另行完成。终点在最后源码复核与最终 result/checkpoint 自身序列化之前。中间产物写入在总计时内、单阶段计时之外。编译、进程启动、网络、远程调用和模型消费没有被这组数值完整测量。

本批观察到 255/50,000 个 token，活动内部节点 290/1,613，活动子槽位 9,280/51,612；仍全量验了 3,226 行、103,224 个参数标量。峰值 RSS 48,926,720 bytes 是进程高水位，不是内核独占工作内存。

## 2. 参数规模和当前复杂度

设 V 为叶数、I 为内部节点数、T=V+I，m_a 为分支数。树满足 E_tree=Σm_a=V+I−1，Σ(m_a−1)=V−1。所以 K 个组件存储 Θ(KV) 个条件概率，有 K(V−1) 个独立 simplex 坐标。本例是 103,224 个存储标量、99,998 个自由坐标，没有把整个词表压成 32 维。

再设 N 为样本数、U 为正权重样本涉及的不同 token 数、A 为其路径上的内部节点并集大小、S_A=Σ_active m_a。U≤min(N,V)，A≤min(I,UD)，S_A≤BA。下表先计算术调用/容器操作；大整数乘除、约分和比较的位宽成本另计。

| 路径 | 当前主要工作 | 常驻模型之外的空间 |
|---|---|---|
| `Tree.build` | O(V)：全节点/边、parent/slots/leaves、映射与身份 | O(V) |
| `Model.build` | O(KV)：全部标量检查、行和/floor、重建 tuple、完整身份编码与哈希 | O(KV) 引用/身份材料 |
| `Dataset.build` | O(N(K+D))，另含输入身份编码 | O(NK) |
| `interval_count_shard` | O(NKD+NK log K)，另有索引排序 O(N log N)、键排序 O(U log U) | O(N+KU) |
| `interval_global_gap` | 每端点 O(KUD+KS_A+KA log A)，两端点；另有质量/E检查 | O(K(U+A)) |
| `row_problems` | O(KUD+KAD+KS_A+KA log A) | 稀疏 O(K(A+U)) |
| `solve_row` | active-set 最坏 O(Σ_j,a m_a²)，B≤32 | 单行 O(B) |
| `step` 浅复制 | O(KI) 个行引用 | O(KI) |
| `step` 候选重建 | 再调用 `Model.build`，O(KV) | 完整候选/身份材料 |
| `inner_gap` | 活动行检查后扫描全部行；未改行 tuple 比较最坏 O(KV) | 活动行集合 |
| candidate JSON | 序列化全体 O(KV) 个值及对应数值文本 | 完整缓冲和输出 |

`[list(component) for component in model.rows]` 只是行引用浅复制，没有深复制所有 Fraction；全量成本主要在后续完整 admission、身份、比较和输出。当前 gap 为两个端点重复计算路径概率、按组件重复排序活动节点。不可变 parent 下可缓存概率、按深度桶处理节点，但本次没有测这些优化。

本次 sparse counts 文件 23,443 bytes，完整 candidate 733,286 bytes。changed-row patch 可减少输出；但旧 `Model.identity` 是全量线性身份，继续生成它仍须处理全部参数。层次表示使给定标签概率可在 O(KD) 路径计算，并不使所有输出或整个更新变成 O(KD)。

## 3. Budget.op 没有计入哪些工作

一次 `add/sub/mul/div/compare` 记一次 Budget.op；`total` 通过 `add` 计数。操作数/结果/临时位宽及累计上限确实检查。但 **967,388 不是 CPU 指令数、limb 运算次数或全部计算次数**。下列工作不各自成为一个 Budget.op：

- JSON/字符串读取、解析、编码，Fraction 输入构造，容器分配与回收。
- `Budget.value` 类型/bit-length 检查、循环、分支、索引、parent 遍历、字典/集合操作。
- 部分直接 Python 比较、整数 `sum`、舍入中的 `//` 和余数控制流；排序中显式 `budget.compare` 仍计数。
- Fraction 内部的大整数交叉乘、除法、GCD 约分步骤；单个高层操作可能包含许多底层操作。
- 全量身份材料构造、SHA-256、源码复核、产物序列化和文件 IO。

`peak_value_bits=88` 是被检查操作数和已约分结果的峰值，不是全部临时整数/内存大小，也不是新 HIA profile 的允许字长。HIA 应同时报告 reference-op、limb 工作量或硬上限、wall/CPU/RSS、序列化/传输字节以及编译、启动和消费成本；一个任务的预算不可在各阶段重置。

## 4. 分片和通信

P 个 worker 本地样本 N_s、不同 token U_s，在已验同一不可变 parent/tree/gates 后上传三组 raw counts，数值量 O(KΣ_s U_s)，覆盖元数据另 O(N)。初始模型分发仍 O(PKV)，完整候选重发也 O(PKV)。若每个 worker 都覆盖 V 个 token，通信不会与 V 无关。

拟议 binary payload 每 token 用 u32 ID、每组件三组 uint256 counts，另用 u32 样本索引，则主体为 `(4+96K)U_s+4N_s+header` bytes。本例为 51,004 bytes 加 header，反而大于短分数 JSON；固定宽度保证布局/运算边界，不保证每次更小。

全参数 Q53 若按 u64 存储，本例 825,792 bytes；578 个已改的 32-child 行参数主体为 147,968 bytes，另有身份和事务数据。后者仅为拟议布局大小，没有测传输。所有 chunk 还须计总任务额度；K=8、U=65,536 时三组 uint256 counts 已超过 48 MiB，不能假设符合既有 32 MiB artifact 上限。

归并必须同 parent/data/gate schema/profile、完整无重复覆盖、包含所有已见正权重 token、raw counts 与真实 W 求和。不能平均 shard mean 或局部最优权重。身份检查不证明远端诚实算出统计：当前 `verify_interval_summary` 会原始数据重算，仍花 O(NKD)。分布式契约必须明确可信执行边界或接收者重算，不能拿相同 digest 替代计算真实性。

## 5. 拟议 HIA buffer 与状态契约

以下不是已存在的 HIA native API。所有 extent、stride、端序、对齐、数值范围和乘加后的长度须在读取前检查；整数编码明确采用 little-endian。

| 对象 | 数据结构 | 必须成立 |
|---|---|---|
| ProfileHeader | version、N/V/I/K/D/B、各小数位、幅度/分母上限、累计预算、总字节 | profile 属于身份 |
| TreeHandle | 内部节点 CSR row_ptr[I+1]/child_id[E]；node_slot/parent_node/parent_edge；leaf_node[V]/token映射 | root唯一、可达、父唯一、child>parent、arity≤32、D≤4、叶双射 |
| ParentHandle | tree身份、K、固定行序、Q53 u64 参数、不可变内容身份 | 行整数和2^53、原floor、bytes与句柄一致 |
| FixedGateBatch | sample/token ID、gate Q96整数、weight分子u64/分母指数u8 | gates非负和2^96；weight指数≤32；data身份 |
| IntervalShard | parent/tree/data/profile、覆盖、排序token、三组Q128/u256 counts、真实W Q32/u128 | 完整已见token；质量守恒、同坐标、非负、每分量≤W |
| ActiveTreeWorkspace | token路径并集、逆深度节点、各组件端点Q96/i256 costs | 由已验tree生成；未见子树cost=0，不删除概率质量 |
| RowPatch | parent、component/node、旧行身份、新Q53 words、candidate身份 | 唯一坐标、旧行匹配；实际sum/floor/retention；原子发布 |
| DecisionReceipt | W、gap端点、E、实际eta上界、tau上界、allowance下界、状态 | 绑定真实保存后读回的candidate/parent |

完整 tree/parent admission 可在同一 owner 的不可变句柄中复用。候选仅验 changed rows 还需持久化行表、逐块身份和新 patch 格式；不能静默替换旧全量身份。物化旧文件/旧身份仍有 O(KV) 成本。

采用新 parent 后必须重算责任或证明严格等价更新。某条件行没变，祖先质量仍可变化，所以旧 leaf-probability cache/counts/gap 不能直接复用。

## 6. 一个明确的 Q96 窄数值 profile

### 6.1 Q96 是小数位数，不是总字长

忠实移植现有一般 Fraction API，需要保留 1024/4096/8194-bit 输入、结果、临时约束或在同样的位置拒绝。uint256/uint512 不自动覆盖该 API。

下面另定义拟议窄域：D≤4、K≤8、B≤32、N≤2^17、V≤65,536；节点参数 Q53、gate Q96、责任包围 p=96；weight 非负、分子<2^64、二次幂分母≤2^32；原树 floor 固定1/64。首版 solver 只覆盖 c=1/2、kappa=0。

**Qp 表示 p 个二进制小数位。** Q96 的数值1需要整数2^96，单是这个端点就需97个无符号有效位。拟议表示使用 u128/u256/i256 存储和 u512 临时量；若 HIA 没有原生类型，必须显式实现多 limb 算术。

一般有理 gates 不能静默量化为 Q96。不在此网格的输入需回到一般有理参考，或另行声明、支付 gate 误差，不能仍声称包围原目标。本次 /256 gates 属于窄域，但实测用 p=64；**没有执行这里的 p=96 native profile**。

### 6.2 depth4×53bit 的精确路径

单个 \(q=m/2^{53}\) 可以精确装入 binary64，但四层乘积为

\[
P=\prod_{d=1}^4q_d=\frac{\prod_dm_d}{2^{212}}.
\]

例如每层取 \(q=(2^{52}+1)/2^{53}\)，它及二叉补项都大于1/64；奇数分子乘积不会消掉分母2^212。节点 F64 exact 不推出路径 F64 exact，96个小数位也不能精确保存一般路径。

建议保留 exact 路径整数：深度 d 的分子乘积左移 \(53(4-d)\)，统一 Q212。分子<2^212，可放 u256；检查每次进位，中途不压回 Q53/Q96。若改成逐层区间路径，必须另将路径误差传播到责任和gap；不能把当前 exact P 换成无包围的近似 P。

### 6.3 责任除法需要最多404位的临时分子

设 \(M_j=P_j2^{212}\)、\(G_j=a_j2^{96}\)，\(\sum_jG_j=2^{96}\)。令

\[
A_j=G_jM_j,\qquad S=\sum_jA_j.
\]

由 \(M_j<2^{212}\) 和 gate 精确归一可得 \(A_j,S<2^{308}\)。责任 Q96 下端点是

\[
L_j=\left\lfloor A_j2^{96}/S\right\rfloor.
\]

除法分子<2^404，u256不够，须 checked u512 和完整商余数除法。余数非零时上端点为 \(L_j+1\)。各分量共享 S，largest-remainder 可以比较这些余数；相等时按 component index。

检查 \(\sum L_j\le2^{96}\)、待分配单位数<K，分配后整数和精确为2^96。producer 因此质量守恒，端点总和则不必为1。

### 6.4 weight、counts、gradient 的存储和临时位宽

若 \(w=n_w/2^s\)、\(s\le32\)、\(n_w<2^{64}\)，统一 Q32 weight 为 \(U_w=n_w2^{32-s}<2^{96}\)。于是

\[
W<2^{81},\quad U_W=W2^{32}<2^{113}.
\]

Q96责任乘Q32 weight得到Q128 count。单样本乘积<2^192；累计N≤2^17后每个count整数<2^209。u256足以存储，但乘法不能截掉高位。

| 量 | 小数位 | 此窄域整数界 | 建议表示 |
|---|---:|---|---|
| node q | 53 | 每项<1；行整数和2^53 | u64 |
| path P | 212 | 分子<2^212 | u256 |
| gate / responsibility | 96 | 0..2^96，含1 | u128 |
| joint与S | 308 | <2^308 | u512 |
| responsibility除法分子 | — | <2^404 | u512 |
| 单样本weight | 32 | <2^96 | u128 |
| 总W | 32 | <2^113 | u128 |
| 三组counts | 128 | <2^209 | u256 |
| 单叶gradient Q96单位 | 96 | 幅度<2^201；舍入端点仍在i256内 | i256 |
| gradient除法分子 | — | <2^389 | u512 |
| K个root costs之和 | 96 | 幅度在2^204量级以内 | i256 |

这里 \(P\ge(1/64)^4=2^{-24}\)，故 \(|-C/P|<2^{105}\)。若 \(U_C=C2^{128}\)，gradient回到Q96时需计算

\[
U_C2^{180}/M,\qquad180=212-128+96.
\]

分子<2^389。结果能装入i256不是允许临时乘移位溢出的理由。

这些界依赖D≤4、delta=1/64、Q53、Q96、weight和N上限同时成立。更小floor、更深树、一般kappa或更大输入要重新证明或拒绝。u512也不是所有后续算法的通用宽度：对较宽有理z作对数级数再求exact z²，分子/分母平方可能超过512位。应另证位宽，或先得到可信dyadic z区间再有向平方；不能把本表当saved-NLL对数内核的验收。

### 6.5 负数舍入和每层DP

对d>0，数学除法为 \(n=qd+r,0\le r<d\)，floor=q、ceil=\(q+[r>0]\)。语言向零截断不是负数floor。可用

\[
\lfloor-a/d\rfloor=-\lceil a/d\rceil,\qquad
\lceil-a/d\rceil=-\lfloor a/d\rfloor.
\]

若 \(C^-\le C\le C^+\)，则

\[
g^-=\operatorname{down}_{96}(-C^+/P),\qquad
g^+=\operatorname{up}_{96}(-C^-/P).
\]

每个内部节点采用原树线性最小值算子，再分别向外舍入。delta=1/64时，子cost Q96整数为x_i，运算化为

\[
\operatorname{down/up}\left[\frac{\sum_ix_i+(64-m)\min_ix_i}{64}\right].
\]

中间分子相对最大子幅度至多多6位；checked i256可覆盖上述窄域。上端点始终上舍入、下端点始终下舍入，不能只在根添加未经证明的误差。

最终必须用真实W：

\[
\Gamma^-=\max(0,-W-\sum_j\psi_j^+),\qquad
\Gamma^+=-W-\sum_j\psi_j^-.
\]

不能拿endpoint counts总和代W；DP的delta是原树约束，不能换成这一步retention lower。溢出、除零、方向无法证明或区间不一致须拒绝，不能通过饱和、回绕或任意clamp继续输出有效判定。

## 7. Waterfill、真实保存与接受

窄solver取kappa=0、c=1/2，系数为Q128 raw child counts；\(\ell=\max(1/64,q_{parent}/2)\)统一Q54。若A为自由系数整数和、R为剩余质量Q54整数，proposal比较可写为

\[
q_i<\ell_i\iff a_iR<\ell_i^{int}A.
\]

系数最多209位、R/lower最多54位，乘积可能需要**263位**。输入都在u256里，也必须用u512乘积。全零系数行保留parent；部分零系数须按nonnegative KKT处理。

理想解通常不是Q53。产生新的Q53 parent须受约束整数投影：保留Q53 anchor，lower取\(\lceil2^{53}\ell_i\rceil\)，分配余量使整数和精确2^53，再检验实际floor/retention。旧anchor已在网格上且可行，故这些向上取整lower仍有可行行。[saving.py](../saving.py)的`quantize/encode/decode`是参考语义；本次scale未调用保存链。

保存后读回实际words，重新计算候选代理间隙上界eta，不能沿用理想解eta=0。[acceptance.py](../acceptance.py)采用

\[
\eta_a\le\sum_i z_i^+(q_i-\ell_i)
-(1-\sum_i\ell_i)\min_i z_i^-,\qquad z_i=-a_i/q_i.
\]

因为\(q_i-\ell_i\ge0\)，方向成立。Q96 eta与Q128 counts/E须先变换共同网格，不能直接相加编码整数。误差继续使用

\[
E=\sum_{j,v}\max(\bar C_{jv}-C^-_{jv},C^+_{jv}-\bar C_{jv}),\qquad
\|\Delta n\|_1\le E.
\]

共同代理收费为\(\tau\le\log(1/s_*)(1+\kappa)E\)，不能逐节点重复收费或遗漏。窄域kappa=0、s_*=2^-24时可用有理上界16.8，计算仍须安全舍入。接受门槛d(epsilon)若不精确，须取下界；tau/eta/stop gap取要求的安全端点。此窄域有

\[
s_*=2^{-24},\quad t_{max}=1/262145,\quad M=2^{49},\qquad
d(\epsilon)=\tfrac12\min(\epsilon/262145,\epsilon^2/2^{49}).
\]

固定p=96和Q53保存网格不能保证任意小epsilon都通过门槛；无法证明就返回`inconclusive`，不能改称收敛或自动采用。以上是契约设计，不是完整HIA接受器的新验收。

## 8. 已有测试支持的义务

[test_independent.py](../test_independent.py)和[test_interval_statistics.py](../test_interval_statistics.py)可作为移植oracle，不能直接当native HIA的PASS。

| 已有覆盖 | 必须保持的契约 |
|---|---|
| 完整叶分布、穷举顶点 | 完整token责任、原树polytope gap，不逐节点混合重归一化 |
| 不等权/空shard、重复/缺失覆盖 | raw counts、真实W、完整覆盖与绑定 |
| endpoint质量不同于W | gap只用真实W |
| 非负active-set、全零行 | 零系数KKT、全零保留、unseen conditional row保留 |
| stale parent拒绝 | 同形状不是同parent |
| 四层53-bit路径 | node exact不等于F64 path exact |
| 512素数分母样本 | 每样本先包围再聚合 |
| 256叶深8分母压力 | 每叶及每内部DP节点都向外回公共网格 |
| p/weight上限和累计预算 | 不扩大域、不重置、不以近似fallback替代拒绝 |

深8压力例属于Python一般profile；本设计窄ABI只准入D≤4，不能转移为D=8保证。50k运行支持冻结输入在预算内执行；E=0来自相同组件与dyadic gates，eta=0来自精确有理解。它没验收新p96 native内核、宽除法、保存接受或分布式一致性。

## 9. HIA已有证据和实现顺序

已读取的[HIA maxmargin示例](https://github.com/TrillionniumFoundation/Hepta/blob/cc5541adf0df073aec3aee7b365f927320466792/examples/hia_maxmargin_q53/README.md)展示固定域整数优化、整数构造exact F64 words、经既有Q96 codec接affine159并核对Q192 score；它区分当前源码与历史资格运行。该例不提供本设计的通用u256/u512、signed DP或宽有向除法验收，也不使两个同名Q96布局自动兼容。

具体实现顺序：

1. 固定typed-buffer/profile，完成extent、端序、范围、行守恒和身份reader，缓存已验不可变tree/parent。
2. 显式实现多limb加减、进位/借位、有符号比较、完整乘积及商余数除法。若仅有64-bit原语，可用更小limb构造，不能假设64×64高半部或native u128存在；缺少已验原语时拒绝profile。
3. 移植exact Q212路径、Q96责任包围/largest-remainder、Q128统计、原树Q96双端点DP，与独立Python oracle逐项比较。
4. 再接nonnegative waterfill、真实Q53保存与保存后eta/接受。changed-row patch上线前定义身份、不变式、owner发布协议，完整物化成本单独计量。
5. 固定同样精度、输入、parent和接受条件，分别测内核、完整本地管线、通信和消费；编译/初始化区分冷与热。未执行阶段不计作已关闭blocker。

本文件只补充成本与接口义务，没有新增实验、调用HIA、修改原始证据，也没有把层次代理更新升级为一般LLM参数反演或训练结论。
