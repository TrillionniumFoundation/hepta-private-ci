# 新配对比较的结构与存储界：待审推导，未抽取任何新世界

## 1. 状态数上界 1317

域是原 `joint-current-at-due-fixed-deadline-v1`：初始 6 tick、budget 3；仅 READ 消耗一个 budget；REPAIR 不消耗 budget。生成器不把 STOP/SUBMIT 之后的终止对象加入搜索图。这里只计完整搜索树，包括零权重观察分支；按 canonical state 合并只能减少节点和所处理的出边，不能增加。

令 H(r,b)、D(r,b) 分别上界“没有 pending、设备 healthy/broken，剩余 r tick、budget b”从当前节点起的未合并搜索树节点数。设 H(0,b)=D(0,b)=1。对于 r≥1，

\[
H(r,0)=1+H(r-1,0),\qquad
D(r,b)=1+D(r-1,b)+H(r-1,b),
\]

而 b≥1 时，

\[
H(r,b)=1+H(r-1,b)+2H(r-1,b-1)+D(r-1,b-1).
\]

healthy 无 pending 时只有 WAIT 和可能的 READ；delay=1 的 READ 有两个成功观察和一个失败分支。broken 状态只有 WAIT 与 REPAIR，故 **D(r,0) 仍含 REPAIR 分支**。pending 状态不能 READ；失败发生时 pending 已清空，所以生成域内不能同时 broken 和 pending。

delay=2 的 READ 子树包含当前动作之后的一个额外 pending 节点，随后只可 WAIT 到完成。因此它不超过

\[
1+2H(r-2,b-1)+D(r-2,b-1).
\]

由上述递推，H(r−1,b)≥1+H(r−2,b)、D(r−1,b)≥1+D(r−2,b)。故 delay=1 的子树

\[
2H(r-1,b-1)+D(r-1,b-1)
\]

至少比 `2H(r−2,b−1)+D(r−2,b−1)` 多 3；它覆盖 delay=2 所需的那一个 pending 节点。r<2 时 delay=2 READ 本来就不合法。这样，固定 delay=1 的递推是所有原支持 schedule 的统一上界，并没有遗漏 pending 节点。

| r | H(r,0) | H(r,1) | H(r,2) | H(r,3) | D(r,0) | D(r,1) | D(r,2) | D(r,3) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 1 | 2 | 5 | 5 | 5 | 3 | 3 | 3 | 3 |
| 2 | 3 | 13 | 19 | 19 | 6 | 9 | 9 | 9 |
| 3 | 4 | 26 | 55 | 67 | 10 | 23 | 29 | 29 |
| 4 | 5 | 45 | 131 | 207 | 15 | 50 | 85 | 97 |
| 5 | 6 | 71 | 272 | 555 | 21 | 96 | 217 | 305 |
| 6 | 7 | 105 | 511 | **1317** | 28 | 168 | 490 | 861 |

于是每张完整图有至多 **1317 节点、1316 continuation/outcome 边**。出边界来自未合并搜索树的边数；合并若把多个前缀指向同一 state，只保留该 state 一份出边。这个证明只闭合结构 cap，不证明所有 NumPy/BLAS 调用、归一化或其它 profile 条件都会成功。

## 2. 全支持费用的保守算术界

在原 IID/OOD 支持中，单次 read price<181/1000，repair price<181/1000；原 F64 `latency_price*duration` 的结果<61/1000。这里使用宽于原 .18/.06 的有理上包，不把十进制常量误当其精确存储值。

假定与已绑定 profile 一致的有限 RNE64 乘加/减，无 FTZ 改写这些远离下溢的正数，记 u=2^-53。每 step 最多两次正加法，charges 从 0 开始，故

\[
c_t\le t(242/1000)(1+u)^{2t}<3/2\quad(0\le t\le6).
\]

一次 after−before 的真实费用不能直接替换成理想 price；但两个加法的正误差及最终减法误差之和远小于 1/4−242/1000=8/1000。可用

\[
\mathrm{fee}\le[242/1000+4u](1+u)<1/4
\]

外包。charges 单调，因此费用非负。数值 profile 前提仍需资格；这不是已经对所有 seed 执行过的断言。

## 3. 已 admitted 图的值界，与未闭合的全 law 条件

若图中每行非负质量≤S=1+10^-10，终止值绝对值≤1，fee∈[0,1/4]，且深度≤6，则任意固定策略根值满足

\[
-S^6-\tfrac14\sum_{j=1}^{6}S^j\le V\le S^6.
\]

此区间跨度小于 4，所以任意两策略的差属于 [-4,4]，四格交互属于 [-8,8]。不需要把原存储行权重归一化。它首先是一个 **给定图通过这些检查后的数学命题**。

全 sampling law 的完成性仍没有证明：可能的失败包括 profile 不合格、checked_mm audit 不通过、观察归一化失败、存储 schema 不支持、运行时/预算失败。1317 的结构界、旧 128 次成功、X85 充分性均不能单独填补这个缺口。因此本设计默认禁止总体置信区间；绝不只对完成前缀或通过 admission 的子样本声称全 law 推断。

## 4. 任意有限 F64 的精确值位宽：取消网格筛选

第一稿的 `2^-64` 额外存储 admission **撤回且从未执行**。不能为了存储方便，把合法极小概率或 fee 舍入、截断或排除。旧稿完整保留，新稿使用可变长精确 dyadic coefficient/exponent。

### 4.1 分母指数

任意有限 binary64（包括最小 subnormal）都在 `2^-1074` 网格。设从状态到终止最多还有 d 条 continuation 边。归纳：终止 V、G、C 的分母至多 `2^1074`；若 child 分母至多 `2^(1074*d)`，`V_child−fee` 的分母仍至多该数，再乘一个原 p，只增加至多 1074 bits；有限求和不会引入新素因子或额外分母位。故 d≤6 时

\[
V,G,C \in 2^{-7518}\mathbb Z,\quad7518=1074(6+1).
\]

这不假定概率已精确归一化，不要求任何输入恰在更粗网格。

### 4.2 不借质量或收益界的通用整数界

此处甚至不用前节的 p 行质量、fee≤1/4、terminal≤1。任何有限 binary64 的绝对值严格小于 `2^1024`。一个价值展开项由至多 6 个 p 和一个 terminal 或 fee 的乘积组成，所以每项绝对值严格小于 `2^7168`。

必须使用 **完整展开树** 的 1317-node/1316-edge 上界；仅用合并 DAG 的边数不能上界路径项数。每个可达状态的剩余 tick≤6、budget≤3，且状态类别满足第一节前提，故其完整展开子树也受同一上界控制。对于一条固定策略，终止项数≤leaf，费用项数≤edge，二者合计≤`2×1316+1=2633<4096`。因此

\[
|V|,|G|,|C|<2633\,2^{7168}<2^{7180}.
\]

写成共同网格整数 `N=2^7518 V`，有

\[
|N|<2^{14698},\quad14698=7518+7180.
\]

去掉 N 的全部 2 因子得到唯一奇数 coefficient c 与 exponent e，不能增加 coefficient 位宽；非零时 `−7518≤e≤7179`，`|c|` 至多 14698 bits，即 **1838 B**。零唯一编码为 coefficient0/exponent0。这里保存的是各策略自己的 V/G/C；派生差值、四格交互和非 dyadic 统计均值用独立 exact Fraction 结果格式，不能未经调整套用这个单策略上界。

在已 admitted 的行质量/收益范围内，`|V|<4` 还会给更紧的 7520-bit/940-B 上界，但这只用于描述实际输出紧凑程度，**不会作为 seed 筛选门或容量保证前提**。neuron_proofs 已对分母、展开项数、两段位宽和指数范围做纯数学同行核对；没有调用任何模型、DP 或新样本。

### 4.3 无损记录格式与完整身份

拟议 `HNDYAD01` 每数组 16 B 头（magic、u32 count、保留0），每 scalar 为 sign u8、exponent i32LE、magnitude-length u32LE、最短 unsigned big-endian magnitude。每 scalar 上界 `9+1838=1847 B`。不允许 leading zero、偶数非零 coefficient、重复零形式、截断或尾随 bytes。原输入 F64 词另存，故 exact-value 的 canonical zero 不会抹掉输入或 source49 score 的 signed-zero 字。

`dyadic_transport.py` 是新、未执行的纯格式实现。所有 exponent/bitwidth 检查来自上述全域定理，不是额外概率网格/数值截断。必须在旧图资格中证明：所有已算 exact V 逐值 encode/decode 相等，state order 与完整 model/graph/profile manifest 相同，重新形成原 native coefficient/exponent 规范和完整 value trace 一致。此 codec 不计算策略价值、不读取图、不导入模型；接口来源和数值计算成本仍归实际 producer/batch owner。

## 5. 完整原件保留、容量与实际实现前置

不再要求把完整 state 压成 80 B 才准入。**原 producer 的完整 canonical GRAPH JSON、原 native graph wire、共享 X85/H49/B、所有 19 个 Q/actions/exact-V、root G/C/V 和所有原 stdout/stderr/收据都留在远端原目录**。可逆模型包只传一次完整 cce6 加原 18 个已冻 raw JSON patch，不把 19 个完整 checkpoint 复制进每个世界请求。未知云请求不重提；本地只取摘要、全文件 SHA/size manifest、统计与独立核验收据，大原件与封存压缩包留在已获准的远端存储。

以下是拟议批接口的逐项上界，**接口尚不存在、未做旧图资格，不能凭这张表运行新 seed**：

| 每状态保存项 | 原始字节上界 |
|---|---:|
| X85 + H49 | 1072 |
| 共享 B logit、belief、两个 terminal score | 32 |
| 19×3 Q scores | 456 |
| 19 actions | 19 |
| 原 state IDs（32 B，准确恢复 lowercase ASCII64） | 32 |
| 19 个 exact V 的通用变长记录 | 35093 |
| 原 HNDAG001 wire 的 per-state 数据含 baseline action/order | 69 |
| 完整原 canonical graph JSON 的 per-state 预算 | 4096 |
| **合计** | **40869 B/state** |

每边另存原 wire 的 20 B 和 JSON 的保守 80 B；每世界 root57个 exact scalar≤105279 B、20个 dyadic array headers共320 B、wire header20 B、完整 graph/public/global JSON预留8192 B、固定小输出/receipt/stderr上限65536 B。因此主要完整数据上界是

\[
1317(40869)+1316(100)+105279+320+20+8192+65536=54135420\ {\rm B/world}.
\]

JSON 项来自固定源字段：每 state 原对象≤1024 ASCII B、其完整转义 key≤2050 B；terminal/qstar 两个6值数组、posterior/optimal/mask/order和分隔符合计落在余下预算内；每条 edge 两个有限 F64（序列化上包32 B/词）与≤4位child及全部分隔符≤80 B。固定 Python 最短 round-trip F64 表示只需至多17个有效数字及有界3位十进制指数，因此32 B含符号/小数点/指数标记的上包宽松；资格仍须绑定实际 encoder。公共 id 使用预冻结 ASCII 格式，原 packet名/hash长度固定。此为固定已知 producer/source 的格式上界，不是对任意外来 JSON schema 的承诺。

最终容量采用更宽且易审的 **64 MiB/world**，相对上述54135420 B仍留至少12 MiB/world余量用于冻结的请求/完整日志/格式元数据。必须将新接口所有 bulk arrays 放在已列的原始 binary artifact 中，stdout 只作固定小 manifest；若最终接口选择重复输出全文数组，则在抽熵之前重新增加容量，不能执行后删除原 stdout 来挤进旧预算。上述完整原件仍要 hash/readback/fsync，并原样纳入封存档案。

为了完全不依赖压缩率，远端容量按 **每 world 64 MiB 原件 + 64 MiB 归档副本** 预留，再留 **1 GiB 全局源/模型/临时 staging/失败收据**。64/128/256 每域对应 128/256/512 世界，分别需要至少 **17/33/65 GiB**。原件与 archive 都保留；实际压缩节省只在执行后如实报告，不降低预准入。此处1GiB是待冻结 owner 的有界全局开销合同，最终完整调用链必须证明其覆盖所有临时文件。父线程已观察 AI395 约270GB可用盘；本稿不把那条旧观察冒充执行时新 statvfs。最终 owner 必须对唯一合法目标卷作当时容量准入，科学完成性仍单独受 CPU/wall/profile 限制。

## 6. 计算与科学结论边界保持

19 个策略共用一次原完整图和 H/B。每状态是57个 Q49 行及1个 B49 行，不可用旧 `head_actions` 反复算19次B却记一次；新 batch adapter 必须保留 source49 运算顺序并独立资格。全部原始策略结果先保存，完整真值参考 gate 的回滚只作另列的描述控制，不能当归纳部署质量。所有预测后失败、预算终止与 NOT_EXECUTED slots 都保留；不删前缀、不补抽、不改候选，不以任何压缩筛选 scientific support。新样本 n 仍是 null，总体 CI 仍禁用。原第一轮 ENOSPC 的完整训练成本仍 UNKNOWN，不能由本次新运行补成0。
