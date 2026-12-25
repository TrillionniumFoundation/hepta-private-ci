# Q147 单坐标区间价值规划器：源码与数学对应

## 1. 本次交付和边界

本次把已经复核的《以整段权重的价值包围驱动有限搜索》落实为六个新的 Python 源码模块，并逐字保留五个现有模块。源码能够表达真实模型、原 F32 可行族、完整保存状态、两套固定 law、精确保护值、原生头请求、完整区间覆盖和拒绝结果之间的关系。本包没有运行任何新增模块，没有执行 endpoint、Actor、DP、候选选择、测试或训练，没有新实验结果。`closeout/SOURCE_SYNTAX_ONLY_*` 仅记录 `ast.parse` 与字节哈希。

这是原生权重规划子系统的**宿主精确规划与接口草案**。已有 HIA 顺序头作为未来调用对象；精确有理图规划尚未编译成 HIA，新的通用原生调用器、完整来源消费者、NDU 器官桥和进程封套仍待实现及资格。不能把这些 Python 源码称为已经运行的原生规划器。包内不提供 CLI、可运行请求或现场账户路径。

本实现严格限定一个 Q147 坐标。它不处理 B49、隐藏表示、状态改写、First-Passage/Reset 或 candidate-owned law。Q 单坐标只改变一个 continuation 分数；B 单坐标可能同时改变两个相反 terminal 分数并出现中间固定动作，两个端点动作不足以覆盖其全段。本包入口拒绝这种推广。

## 2. 代码结构和真正复用的原件

| 模块 | 实现内容 | 对应原件或证明 |
|---|---|---|
| `planner_contracts.py` | 完整身份、限制、计数、结果类型；来源、端点、点验收、NDU 四个边界 | 实际完整工件与独立消费者，不把自报摘要当资格 |
| `artifact_adapters.py` | 原 checkpoint gzip、4324 个参数字、原147族和 raw-world 的解析；调用原 law preparation | `joint-policy-v1`；原 family 5ee65e47…；value core b98f3c44… |
| `native_wire_contract.py` | 当前 256-byte 头、147 F64 参数、424-byte 状态行的字节接口；解析六分数和 first-legal | 42664-byte ELF 的 `hia_saved_head_f64_seq48_v1`；没有修改 ABI |
| `exact_interval_bounds.py` | 完整有理上下界、父允许动作正支持祖先更新、硬 floor 排除 | 已复核理论定理1、2及增量推论 |
| `exact_objective.py` | 固定正权和/min/max 目标、完整参数 L2、有限 F32 最近字、λ=0 择同 | 原整数 RN32/rank helper；完整研究目标 |
| `deterministic_planner.py` | 左先确定性二分、端点缓存、失败单元、域内 incumbent、全域覆盖账本 | 理论第5—8节 |

原模块为 `frozen_value_core.py`、`exact_words.py`、`rational_f32.py`、`f32_coordinate_interval.py` 和 `value_io.py`，全字节哈希见 `UNCHANGED_SOURCE_REFERENCES.json`。保留原源码并不追认旧运行的全部执行合同通过；特别是旧 policy18 和 loader6 的整体失败及 origin2 原始执行证据缺口均不改变。

治理理论原字为 14528 bytes、SHA256 `4a605f18ad6fc079b51afe294b63a2c419095be897cb58e3b793b7322105e410`。本包的 `reference/` 保存它，未改写原文。

## 3. 从真实 checkpoint 到合法族

`model_view` 读取一个完整 gzip，拒绝重复 JSON key、非有限常量、尾随 gzip 成员和超过冻结尺寸的内容。模型必须保留 `[85,48,4]`、43 个 public 输入、31 网格和四数组网络。按原顺序投影：4080 个 W1、48 个 b1、四个连续的 48+bias 头，共 4324 个 F64 原字。每个数先沿原 JSON-to-binary64 语义编码，再用整数解码成 exact dyadic；整数不能在转换中悄悄失真。

旧单坐标族的共同父点是原 `563a…`。Q147 在完整投影中的下标是 `4128+j`，其中 `j=49a+k`、`a∈{0,1,2}`、`k∈{0,…,48}`。对应动作是 `a+1`；`k=48` 是 bias。B49 和其余全部模型字段固定。坐标56是 READ 行的第7个特征，但通用接口不把所有族错误地固定在 e6 上。

`family_set` 消费原保存147项结果，要求实际全文 SHA256 为 `5ee65e47f1c4182ad38052b3bec9ced1601a1e4d0a9cf8aab0ac37b48c0356ce`。待分析坐标列表必须事先给定，不能在加载结果时按本次性能重新筛选。选中的原空族直接拒绝；不自动替换成另一个坐标。每个非空段的 rank 与端点 word 必须一致。

这里没有重新计算13165个仿射 slack、球交集或旧147族。整个 rank 段符合原46686、完整196头半径和外盒的证明，必须由独立 `ProvenancePort` 结合原实际 family-analysis、来源和基点绑定确认；单独一个 JSON 的 `empty=false` 不是这一证明。

原 F32 数值 rank 合并 ±0。若父字本来为零，选到零时保留父零的符号；否则固定 +0。`exact_unlift_f32` 只用整数把 F64 参数字反解到 F32 图像并正向核对，不用一次新的浮点 cast 或 RN。全模型工件仍须保存原字段语义，而不声称 JSON 文本和 gzip 压缩字节未经改变。

## 4. 实际状态、两套 law 与有理算子

每个 world 必须来自已有完整 `WORLD_RAW.json.gz`，原键恰为 `masks/public/raw_laws/root/states`；两套 law 恰为 `independent/learned`。每个 world 使用自己的原法则身份，不因名字相同就假设不同 case 的 law 相同。

`prepare_world` 原样调用 b98f `prepare_law`。它把存储 F64 raw mass、费用和终值解析成精确有理数；每条合法 continuation 行用同一行的正总质量 R 归一化，得到 p=m/R。后继保持原严格 DAG：child>state，tick 加一。终止动作仍是0、4、5。

后续任何 backup 都调用同一个原 `_row`，没有重写为 raw-mass 非归一化 DP：

\[
B_{s,a}(v)=r_{s,a}\quad(a\in\{0,4,5\}),\qquad
B_{s,a}(v)=\sum_u p_{s,a,u}(v_u-f_{s,a,u})\quad(a\in\{1,2,3\}).
\]

准备 law 的归一化是未来会发生的新有理工作，按 intent、完成 state 数和所有 action-edge 数单列。它不是免费元数据，也不是旧 DP 复用。准备后的完整有理 law 单独保存，与 world 原字和 source SHA 相连。

当前草案没有自动把旧保存 V 当成新的 bound cache。将来若用保存基线作 seed，须额外绑定原策略、完整值向量和 `verify_baseline` 的 Bellman equality 原件；不能只凭 root 值或近似相等启用。这是明确的缺失优化，而不影响当前从完整 law 求界的逻辑。

## 5. 原生头接口与单调前提

当前 ABI 的 `checkpoint` 字段必须是实际完整模型 gzip 的 SHA。新 `native_wire_contract` 保留五个 commitment：owner、完整 checkpoint、body/preprocess/profile、rows、problem。它没有把 checkpoint 字段换成一个 head-only capsule。

实际 H 输入按保存的48字使用，bias附加精确+1；`forward50.f64le` 每行前六字中的 q0、q4、q5 分别成为固定 STOP、Call、Put。保存 q1..q3 不能跨父族当固定竞争分数：原生头每次会对当前完整 Q147 重新计算全部三个 continuation 分数。每状态至少一个合法动作；六分数用原有限字比较，严格大于才替换 winner，故相等时首合法动作胜出。

每个原生 chunk 至多2048行，单 world total 至多13452。一个规划端点覆盖计划中的完整 state axes，而非任意一个旧策略的到达集。每端点预留 `sum_world ceil(n/2048)` 次 target 和 `sum_world n` 行，实际调用前缀由未来通用 runner 保存。原 iid17 两标签、425状态、两次调用 driver 不能通过改参数冒充这个通用 runner。

单调定理需要整个族的有限中间值和数值 profile。H 的每字 |H|≤1，当前头系数上限2^500，则48乘积与bias绝对值同受2^500控制；顺序累计在保守余量下远低于2^507，距 binary64 溢出界很远。每个变量 F32 字均在有限范围内，固定系数和完整 H 必须先核，RNE、FTZ/DAZ关闭、异常屏蔽及既有内核语义必须绑定。不能只用两个端点“最终分数 finite”替代整个运算域证明。

在这些前提下，改变一个 Q 字只改变一个分数，其方向由固定 H 符号决定；bias方向非降，H=0时数值恒定。其余五分数固定。因此每状态策略至多切换一次，端点动作集合恰足以包围该段所有动作。B49不满足“只改变一个分数”，本实现不接受它。

## 6. 区间上下界与父图增量

`endpoint_action_sets` 从两份已资格的完整 endpoint receipt 取

\[
A_I(s)=\{\pi_l(s),\pi_h(s)\}.
\]

它只接受相同 context、原世界顺序、完整状态轴和合法动作。单点区间复用同一次 endpoint，不新调用第二次。

`bound_law` 按 state 编号逆序求

\[
L_I(s)=\min_{a\in A_I(s)}B_{s,a}(L_I),\quad
U_I(s)=\max_{a\in A_I(s)}B_{s,a}(U_I).
\]

原 law 后继系数非负，所以从末层逐层归纳即得 `L≤Vπ≤U`。上下界放宽了不同状态共享同一参数的耦合，也放宽了两套 law 共享策略的耦合。它们是安全包围，不是已经找到的模型或可实现最优策略。

对子区间先逐状态核 `A_child⊆A_parent`。令 D 是集合确实改变的状态。`parent_ancestor_closure` 使用 **父区间所有允许动作的全部正支持边**，把 D 及其全部逆向祖先加入更新集。集合外状态的 action set 不变，而且它们的父允许后继中没有受影响状态；逆拓扑归纳得其 L/U 不变。更新集按逆拓扑重新取 min/max，因此结果与完整重算相同。

只使用某一个 endpoint 策略的反图可能漏边。当前实现不这样做；它也不把两个 law 混成一个随机 switching law。每个 world×law 有独立 cache 和 preparation SHA。更新过程中复制父向量，先完成子记录再返回；异常不会把父 cache 改成部分结果。

每次更新核对精确 `L_parent≤L_child≤U_child≤U_parent`。这能发现运行错误，却不能替代来源、单调性和同一 law 的证明。当前草案对变化后的下一层反图仍作完整重建；只有值backup限制在祖先集。图扫描成本单列，没有实现边引用计数的增量维护，也不据此声称总复杂度已经降低。

## 7. 保护、研究目标和当前 NDU 的接口

每个 floor 是 `(world,law,state,exact Fraction,source)`，来自事前冻结的完整导出。源码不从这轮好坏结果重新生成 floor。`U<floor` 排除整个区间；全 `L≥floor` 只表示这些值保护通过，不能替代任何参数或 NDU 硬门。全部原46686、完整196头 R4、原外盒和完整模型身份都仍是 point admission 的必需项。

实现的研究目标是

\[
J(t)=F(v(t))-\lambda\|\theta(t)-\theta_{ref}\|_2^2.
\]

F由冻结的正权和、min、max与常数组成，在所有有理向量（包括松弛上界）上有定义且逐分量非减。目标必须覆盖每个声明 world 的两套 law；具体 state 与权重在计划内固定。它不是运行过程中可自由选择的新均值。λ≥0。完整4324参数与参考模型逐字投影，固定 body、B 和其他 Q 的距离贡献都包含在常数项中。

因此 `F(U)-λ*dmin(I)` 是上界。这里 dmin 用原整数 RN32 作为最近字的种子，再精确核相邻距离；最多两个距离并列点按声明的 rank/word 规则决断。没有 F64 双舍入。

当前 NDU 必须保留真实顺序：完整 objective/generation 和贡献封套、required organs、轴和 policy 结构、hard feasibility/risk/resource，然后 Pareto，只有 frontier 多于1时才可用可选 scalarization，最后 advisory/abstain。`PointGatePort` 强制至少绑定四组 NDU 硬门；没有真实贡献/器官/profile 的适配器，就不能返回接受。

本实现**没有**伪造 `UtilityContribution`，没有用 rational J 替换 `FixedQ32`，没有把 scalarization digest 当 sum1 验证。若以后需要当前注册 Q32 目标，必须补入原规则下的整数上界或已证明的舍入误差包围、完整器官与 normalization 映射、checked arithmetic 成功及实际 `NduEvaluationReceiptV2`；当前 `missing_registered_ndu` 明确拒绝该模式。

## 8. 确定性剪枝与平分

初始化只按计划给定的族顺序放入完整 rank 段。用固定 LIFO 的右后左先插入，得到左先遍历；mid取整数中点，两个孩子 `[lo,mid]` 和 `[mid+1,hi]` 不重叠不留洞。相同 rank 的多个状态切换通过完整策略同时出现，不生成虚假的中间策略。

incumbent 从空开始。只有本声明域内、实际完整 checkpoint 和全部点门接受的代表才能进入。默认严格 `upper<incumbent` 才剪枝，等分继续保留，避免丢失最终字节择同。外部模型只能提供“必须严格超过”的阈值：若 `upper≤threshold` 可证明本段无法严格胜过它，但不能把该域外模型返回成域内最优。

完整策略恒定单元里，所有原 fixed-law exact value 恒定。λ>0时选最近参考字；λ=0时按显式 secondary：要么完整 L2 再 coordinate/rank/word，要么直接 coordinate/rank/word，此时单元内取最小rank。源码不会暗中增加 L2 次目标。零字使用原父的固定规则。

如果这个理论最优代表通过所有点门，单元可关闭：其他点的研究目标或择同不更优，即使某些其他点不满足额外门也不影响结论。反过来，代表失败通常不能关闭整个单元；参数代价、真实 BLAS Actor 或其他字段可能在单元内部变化。当前代码将它保留为 unresolved，不挑第二个点，不擅自改 gate，不扩展支持。只有单点单元的明确硬门失败才排除该单点。

每个实际 endpoint 和每个点门都有独立假设计数；不能因为最终只返回一个 incumbent 就说只考虑了一个候选。失败或 unknown 的同一 endpoint 不自动重试，也不改 key 重放。

## 9. 覆盖、失败与成本

覆盖账本只把叶区间列为关闭、未决或尚未开始。对每个原族排序后检查首尾和连续性，必须无重叠无缺口。split节点不重复计为叶。达到任何冻结计数、资源、分数位长或来源条件时，保留当前节点、全部未处理队列、失败前缀和真实计数，输出 `INCOMPLETE_NO_GLOBAL_CONCLUSION`。

完整覆盖加上合法剪枝/已接受单元代表，才能得到声明域及本原生语义下的 argmax。external-threshold 模式若只证明没有域内点严格胜过外部参考，结果明确采用该语义，不伪称已获得域内 argmax。

Meter区分 reservation、intent、return；原生status0与完全资格、参数假设、模型序列化、完整读取、law归一化、bound backup、祖先访问、目标运算和失败都应单列。外部 native runner 还需记录3 Q/state、144 mul/state、147 add/state，以及libm/fenv的实际调用，而非只给变化的一个Q收费。

每个有理数 numerator/denominator 有独立位数上限；对一条m≤64行，若输入最多B位，原 `_row` 未约分中间量使用保守 `3Bm+ceil(log2 m)+2` 位上界。这个检查只约束该调用的分配风险；父进程 CPU、wall、AS、文件上限与输出配额仍不可省。原 law preparation 也受外部封套约束。本次没有选择数值预算，不能据 `O(S+E)` 个有理标量操作承诺几秒完成。

若每状态至多一切换、只对非恒定单元二分，节点数沿已审理论受 `min(2|I|-1,1+2C ceil(log2|I|))` 控制。恒定单元的其他门 unresolved 时本实现不继续分割，因此不会偷偷扩大该树界。不同族的成本相加；祖先闭包最坏仍是全图。本次没有全95运行、速度数据或与Adam的新比较。

## 10. 尚缺什么才能变成一次可执行研究

需要补齐的是真正的输入/实现，而不是再给一个通过布尔值：完整父563a和参考checkpoint、原族实际来源链、全部拟用 world/H48/forward50/行身份、每world两个固定law、精确floor导出、完整NDU器官与硬门合同、整个区间native数值域证明、一般端点runner及不变输入/输出/fenv资格、单点原46686与实际Actor验收适配、唯一进程请求和有界持久输出。细目见 `REAL_INPUT_MAPPING_AND_NATIVE_NDU_GAPS_ZH.md`。

这些缺口存在时没有可发出的真实规划请求。原 iid17 两端闭包唯一任务已经 retired_unobserved/fenced，历史科学结果仍 unknown；不能把它当成已取得或未来必能收齐的完整排除，也不得换key重放。本包没有依赖它的任何未保存科学结果，不因本草案扩大原预算、额外读取H/V或新增端点。后继若要资格本包的纯DAG算子，应另冻结明确且独立的保存原件目录与有限合同，保留旧任务的未知状态。
