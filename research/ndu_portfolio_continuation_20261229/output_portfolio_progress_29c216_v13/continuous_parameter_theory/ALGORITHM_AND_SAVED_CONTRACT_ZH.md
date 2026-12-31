# 连续参数局部包围：有限实现与独立保存验证合同

## 0. 本包是什么

本文件是后继实现的冻结数学/数据合同，配合 `THEORY_ZH.md`，**没有实现或执行新的 cell producer、reader、LP 求解器或全局搜索器**。本包 `actual=null`；所有实验、独立源码准入和部署资格均待完成。旧13点实际仅属于其原登记问题，不继承为新的 cell actual。

唯一数学目标是 `ndu.q4.Gplus.duration-compute.gamma1.fixed-mu.v1`。参数域 Θ=[−1,1]³、固定 μ=(1/2,1/2)、h=1/4、β=1/2、γ=1、P=1/2000、C_T=1/1000。主证明的(1)完整定义 Stop/Flow/Reset 费用与时钟。未来源码必须保全父原件，不能改旧13点入口以静默接受新中心。

首版只实现全历史反馈最优值的连续参数 upper 和有完整策略见证的 lower。神经 actor 类可使用相同 upper；没有 actor 可实现性证据时，不得把任意 history 表的 lower 当作该 actor 类 lower。此处也不重新解释为标准 Merton 可交易资产问题。

## 1. 固定输入与独立接口

建议独立入口名 `CERTIFY_CELLS.py` 和 `READ_CELL_CERTIFICATES.py`，不得在尚未写成源码时标已可执行。producer 的内部接口约定为：

```
certify_cell(cell, source_lock, optional_verified_center, emit, guard)
    -> complete_cell_certificate
```

`source_lock` 包含本包父 READSET 的全部 bytes/SHA、目标全文与 h/β/γ/费用/μ/原子顺序。输入分数用约分的十进制字符串对 `[numerator, denominator]`；严格整数拒绝 bool，分母必须正，区间端点有序。JSON 拒绝重复键、浮点和非有限常量。身份与算术字段必须精确 typed equality，不利用 Python 的 `True == 1`。

每个 cell 输入保存 id、父 id、三个闭区间、精确中点、半宽、分割轴/分割点、继承上界和证据 pin、登记精度、停止 ε、总资源计数及启用算法版本。最初 cell 必须恰为 Θ；后继只能来自已登记的精确二分。中心属于当前盒且满足物理原语的输入类型/位数帽。

未来 adapter 可复用父原字的中心物理构造和 G+ 算术，但新中心调用不能伪造旧 `jp_suite` 的13点身份。全 cell primitive 包围是另写的区间实现，逐式验证 origin、α、z、raw、law 及三方向总导数；它不是用有限中心采样代替包含。旧物理 source 中历史 γ=4/5 字段须保留为来源，但新效用唯一使用 γ=1。

完整固定图为564节点、814动作、104个 Flow、416原子、146个 Reset。节点包含完整 request/history/n/k/b/clock/origin/z/raw，合法 mask 与参数无关。每个中心保存两张完整表：Bellman 最优区间表和根据中心表选出的完整策略的 own 表。own 所有 action 诊断必须引用自身 own children；不允许借用 optimal children。

## 2. 计算顺序与逻辑原件

对每个 cell，固定执行以下依赖顺序。重复子节点可以共享原始字段和已验证值，但不能丢弃重复原子各自概率、post fee 或入边贡献。

| 逻辑原件 | 必须包含的完整内容 |
|---|---|
| `CELL_INPUT.json` | 本节所有输入、父/源/目标身份、中心与盒、预算初值 |
| `CELL_PRIMITIVES.json` | 全564节点和814动作的原始关系；origin/z/raw 与三方向总导数区间；104 Flow 的 α/p/dp、416原子和真实费用/时钟；Reset raw carry 与同 θ origin |
| `CELL_VALUES.json` | 每个合法动作、全部净 child 区间、中心名义 p、law TV 半径、两端 G+ 输入/根/输出、与已证值域的交集；每个最优 max 的完整操作数 |
| `CELL_COTANGENTS.json` | m、pairwise 方差、S 的平方端点、q/ψ 区间；概率盒上下界与和约束；law 三种有效上界及中心化/Δ 结构依据 |
| `CELL_LP.json` | 每个 Flow×三参数方向的 child Lipschitz 输入、q-box、完整 primal q、dual λ 和等式(9) |
| `CELL_LIPSCHITZ.json` | 全节点/全动作递推、严格支配证书、可能最优可达图、外部 μ 汇总、父与旧全局常数的有效交集 |
| `CENTER_REFERENCE.json` | 同中心 θ 的完整物理图、Bellman optimal 表、完整所选 policy、以自身 children 重评的 own 表、根上下界；如使用残差，另含全部 residual/greedy-gap 操作数 |
| `CELL_BOUND.json` | 所有可用上界项及最终 min、该中心可行 lower、w_C、g_C、完整源和操作数 pins；不得仅保存选中结果 |

文件可在未来 runtime 采用可逆分片，逻辑 whole bytes/SHA 必须保留。不得用小摘要替换全动作、失败 prefix、根见证或覆盖历史。上表是逻辑 schema，不承诺现有平台能容纳其全部物理文件。

包含计算按主证明第2节进行。若 q-box 不可行、区间空交、费用/时钟不一致、缺失 action/child、根平方关系失败，立即拒绝该 cell。拒绝不能自动删掉该 cell 在原覆盖中的父节点。任何 clipping 或归一化都必须是数学上已证明的交集运算，不得用它掩盖矛盾。

## 3. 不同路径的保存算术验证

独立 reader 不导入 producer、其区间界生成器或 greedy LP 代码，也不调用新求根。它从原始 primitive 数据和已保存端点进行以下重建：

1. 验全部物理输入/children/rank、mask、预算、clock、费用、原子和 μ；逐式用精确 Fraction 运算核父区间经原多项式包含在子区间。总 JVP 约定不得与局部偏导混用。
2. 中心 G+ 用原有独立平方关系；全 cell 方差用 pairwise 式，不采用 producer 保存的单独 variance 字段作为 oracle。核每个下端平方≤被开方数≤上端平方和端点方向，再重建 G、q、ψ 包围。
3. 重新核 law 的零和、精确 Δ 方向、TV 半径及共同值域。q-box 必须包含全部推导出的真 q，且与 simplex 相交；不能只核某一个可行 q。
4. 每个 LP 核完整 primal 约束及 dual 等式(9)。有相等证书即证明最优，无需复用 producer 的排序/填充。weighted median 另外核两侧总权重均不超过一半，并直接核目标值；三个 law 界取 min 的每一个候选都必须分别成立。
5. 重新按 rank 验每个 action 的 Lipschitz 界及有限 max。对(14)删除的每个 action 核严格全盒支配；没有这条证据的合法 action 必须在根上界中保留。可达性不能由某张 fixed-own 表代替。
6. 核中心 optimal 与 own 的全部操作数、策略动作合法性及同 θ。任何 own 行不得引用另一张表的 child。使用 residual 路线时，完整全动作 residual 和同数组 greedy gap 另验；未写的 residual 不能补为零。
7. 独立重放覆盖 journal。最终连续上界来自完整叶覆盖的 max，可行下界来自单个完整参数/策略证书；点区间、点梯度和有限登记表排名都不能直接替代这个关系。

上列是独立实现计划，当前未有该 reader 源码或任何 PASS。后继实现须分别做源码 peer 和实际 producer/reader；第一份 bound 程序内的 self-check 不是第二实现。

## 4. 覆盖事务与失败规则

每条 journal 记录包含单调序号、前一条 whole pin、当前完整证据 pin 和类型。建议状态仅有以下转换：

- INIT：建立完整 Θ 根 cell 与独立验证的初始上/下界，或保持 NOT_INITIALIZED。
- PENDING_SPLIT：登记父、轴、中点、左右闭子。父继续是活动覆盖叶。
- CHILD_COMPLETE：保存某子全部证据。单子完成不改变覆盖。
- COMMIT_SPLIT：在两个子都独立验收后，核两子并为父、交为分割面及来源一致，原子地用两子替换父。父原件永久留档。
- INCUMBENT：登记一个完成的 θ/完整策略 own lower。可来自已完成但尚未替换父的子中心；它只更新 lower，不取得子覆盖资格。
- PRUNE：核该 cell upper≤当前 lower+ε。cell 作为休眠覆盖叶保留，不从最终 max 的证据集合消失。
- FINAL：完整报告覆盖叶、global upper、incumbent lower、非负 gap、未完成子、停止原因和已耗资源。

几何核只使用精确有理坐标；覆盖是层级二叉划分，不通过有限抽样判断。全局界必须先验核 upper≥lower，负差不许直接 clamp 为零。只有有效完整覆盖且 gap≤ε，才给 CERTIFIED_EPS_REFERENCE；预算/精度/策略表示不足均保留 BUDGET_HOLD 或明确的未准入状态。

写出、fsync 或独立回读失败时，不宣称该 transaction 完成。前一份有效覆盖仍可报告；未完成 child 或错误记录不取得数学资格。未来 runtime 必须在 work 超期前后使用同一不可延长绝对关闭期限：禁止新的数学工作，允许已授权的原件保全；不可通过创建新 Clock 延长工作或关闭窗口。

## 5. 首次有限计划与确定的结构上界

首版建议固定最多4次二分尝试、最多9个完整 cell、最多9个不同中心、最多5个最终覆盖叶。分割选择使用完整已验证上界最大 cell，再取最大 r_j L_j 的轴，严格并列按登记轴号；没有可验证的中心或 cell，不以缺省零替代。全部区间都覆盖同一完整564节点图，不为通过时限缩成 selected reachable 图。

中心使用两张值表：全动作 optimal 区间表，及完整所选策略的 own 区间表（包含其全动作诊断）。首版不额外求参数梯度，也不额外评估 residual；(16)–(18)作为下一版本可接的严格停止依据，未启用就不能写 residual=0。

直接按本合同的计算路线，每个中心至多104×2×2=416次标量平方根区间见证请求：104个 Flow、每表上下两个净 child 向量、两张表。每个 cell 的值包围至多208次请求，q/ψ 方差区间两端至多再208次，共416。9个中心加9个 cell 至多7,488次区间见证请求；这不是已经测量的 integer-isqrt、CPU 或总 Fraction 操作数。实现若采用一个见证内多个内部根/前缀检查，须另外计数，不能把7,488误叫全部底层调用。

每个 cell 至多104×3=312个四原子 q-box LP，全部9个 cell 至多2,808个 primal/dual 证书。最多5,076个 cell 节点记录和5,076个中心物理节点记录；中心值表最多18张、10,152个值节点。每个记录仍包含全部相关 action/atom，不能只按节点数隐去结构。

第一次实现可先声明 Q96、单个有理分子/分母最多8,192 bit、单中心输入遵循原64-bit Fraction 帽、二分深度最多30。运算中间量也要检查位数帽；输入合法不保证过程不超限。固定 Q96 与位数帽不保证达到用户指定 ε，任何更高精度后继需要独立来源和预算。

资源方案需在具体源码冻结时完成，而不能由本纸面计数伪造耗时。建议保持工作120秒、关闭60秒、内部绝对180秒，单CPU、CPU90/120秒、AS768MiB；逻辑单文件≤32MiB、累计原件≤512MiB，预留关闭证据额度，所有数学输出在写前不可退款地占用字节/文件槽。外层执行、stdout/stderr、source/input 前后和独立reader各自实际进程门另立，当前未生成 executable normal。

这些是拟定硬上限，不是承诺9个 cell 必在帽内完成；完整 schema 的最坏字节界和实际耗用仍待实现后核。帽不足就保留旧覆盖/HOLD，不能减少原图、丢弃失败 partial 或追加未登记时间。尤其不能因有完整有理证明就宣称现有 CPU600 云 profile 已兼容所有输出。

## 6. 固定证伪计划

下面是首版应冻结的16类非 no-op 变异。这里只给完整触发关系和拒绝义务，不声称已有程序生成、接受或拒绝它们。未来每个实际变异必须保存修改前后原件、精确路径、基件 pin、变异后全件 pin，并验证字节确实变化；不得拿 parser 恰好失败代替指定数学关系失败。

| 编号 | 完整变异 | 必须发现的关系 |
|---|---|---|
| C01 | 以中心冻结最优策略的梯度替换全动作 cell L | 全动作/全盒导数覆盖；正文§8.1反例 |
| C02 | 把 law 直接项 ψ 换成 q | 概率切空间链式；正文§8.2反例 |
| C03 | 删除一个不能由严格区间支配的合法 action | 原 mask 完整性及(14) |
| C04 | 删除 root 的合法 Reset，或把 Reset discount 改成 γ=.8 | 真实 action/单位 Reset/目标 identity |
| C05 | 将 selected own 的 child 引用换成 optimal child | 同策略 own 递归完整链接 |
| C06 | 使一个 dp 方向和不为零，或交换Δ中单个符号 | simplex 切空间与原精确 law |
| C07 | 改 q-box lower 使其和>1，仍给归一化后的 q | 原区间必须包含真 q，禁止修复矛盾 |
| C08 | 改 LP 的 primal 或 dual λ，仅保留声称的最优数值 | 可行性和完整 dual 等式(9) |
| C09 | 把平方根下端调到真实根之上，或省掉 upper 平方核 | 定向平方关系 |
| C10 | 合并重复 child 的原子并丢掉其中一条不同 post fee | 原子/费用/入边各自保存 |
| C11 | Reset 覆盖 raw 或恢复 n/budget，而保持 root 标签 | 完整物理原语与非退款时序 |
| C12 | 一个 child 完成即删除父覆盖 | 双子完成前父必须仍在覆盖中 |
| C13 | 从 FINAL 叶集合删除一块 PRUNED cell | 全 Θ 覆盖，不等于仅活跃队列 |
| C14 | 使用另一 θ、另一 source 或旧γ=.8的 center/value pin | 全链参数与目标 identity |
| C15 | global gap>ε 时按点 residual/迭代差很小宣称 ε | 完整连续上界减可行 lower |
| C16 | 空域交集被置0/翻转，或将 own upper 作为 optimal upper | 含域一致性与上界对象 |

上述16项不要求第一次 cell 实验产生16份完整564图副本；未来可保全完整共同基件加精确变异，再由独立reader机械重建并保存新全件。不得省去基件、完整变异或 non-no-op 检查。究竟采用逐字全件还是可逆重建应在源码冻结时固定，不能运行后为通过资源临时换模式。

## 7. 仍待闭合的事项

本包已经给出数学递推、两个小优化子问题的可验证最优证书、可保持覆盖的事务规则和有限首版范围。尚未完成的是区间 primitive 程序、cell producer、第二算术 reader、完整最坏字节证明、具体 owner/normal、源码独立peer及首次实际。所有对应状态必须为 null/false 或明确 NOT_IMPLEMENTED。

下一次实际必须另有 source manifest 和完整 source-before/after、外部进程退出与全日志、输入只读身份、输出归档/失败prefix等控制。其正确性不能由本报告的公式或原13点通过直接继承。本轮无新增数学或模型调用，不对项目权重、旧源码、Git refs 或云状态作任何修改。

