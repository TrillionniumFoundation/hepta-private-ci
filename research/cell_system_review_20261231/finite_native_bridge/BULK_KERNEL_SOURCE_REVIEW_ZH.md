# Integer Bellman：保持字节 ABI 的 bulk 候选与固定小头计步

## 结论与当前资格

本候选只改 `im_zero`、`im_copy`、`im_multiply` 三个内部函数。外部 `integer_mass_bellman(readbuf, readbuf, mutbuf) -> u32`、原 v8 语言、输入域、布局、状态码、Bellman 算术、停止优先及排序规则均未改。候选 135,837 字节，SHA256 `9ab814164f9dd60b3ca60fd955a2dc97bde4657e8e28ec5547118bfac68e9444`；完整 Git blob `54ae1d8584c54a9649015f37769dda5709e91097`。

已实际执行的内容仅为源码生成、词法/SSA 名称/跳转参数个数检查、静态 CFG 计数和抽象地址传播。**候选 HIA 验证、编译、CoreVM、native 均为 0。** 以下上界不是已通过的 HIA receipt，也不是 wall time 或进程内存的形式化上界。

原 R2 首例触及 `10,000,001 / 10,000,000` 步，native=0，结论保持失败；本候选没有修改或重派该请求。原回执没有 PC/函数级轨迹，不能把源码成本归因说成已经观察到某个循环正是中止位置。

## 固定源与可用真实操作

原数值源固定在 [d9510860](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d9510860b5238cfa7aab6b9f272104bfba8c4d4d)：

- [integer_mass_bellman.hepta](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_native_20261231/integer_mass_bellman.hepta)，SHA256 `50ed655ca6abc5a821bc1ac5014cb98d654600b37f5d007f66d156e384e24390`。
- [compiler.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_20261231/compiler.py)：完整模型到整数尺度的原推导。
- [layout.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_native_20261231/layout.py) 与 [raw.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_native_20261231/raw.py)：原缓冲区/完整输出合同。

安装源固定 Hepta `4959d90065628ef211531e7272e74d4f980d11b3`：

| 源 | 精确 blob | 与候选有关的既有合同 |
|---|---|---|
| `hepta/hia_opcodes.py` | `16dd0f0eb9c7d69cc0bbccc64ec28d4d85f58cf5` | `buffer.move_within` 自 v3、`buffer.fill_range` 自 v6 已存在；候选仍为 v8 |
| `hepta/hia_program_runtime.py` | `fc63fc236a4cbf56e4445c6b7e14ffc5e08feae4` | invoke、每 opcode、terminator 各计一 tick；bulk 操作先检完整范围 |
| `hepta/hia_bounded_memory.py` | `35deffb3582a10ab46728d6300f7244e0d616687` | fill/move 的 host scratch 至多 4 KiB，保留字节 fill / memmove 语义 |
| `hepta/hia_program_native.py` | `505343fd31b49fedcd1278fff05cd25532f0dc4f` | 原 x86_64 direct lowering 明确实现两操作，使用完整 range guard 与 libc memset/memmove |
| `hepta/hia_static_budget.py` | `d1933d7f903770ca68b5cee99bc9a2617a5bf369` | 无环路径采用加法/分支最大值；原工具拒绝有环 CFG，不能冒称它已证明本内核 |

这里没有发明指令，也没有更改 10M 服务合同。已有乘法在进入双循环前就调用 `im_length`，本来已经按有效 limb 数相乘；本候选不把这一点重复称作新优化。

## 完整字节与拒绝边界

### 1. `im_zero`

若 count=0，直接返回 0，不读取 extent，保留原空循环行为。否则先证明 offset≤extent，再计算 `extent-offset`，要求 `count≤(extent-offset)/4`；满足后才计算 `4*count` 并调用 fill_range。新算术不会在证明范围之前产生 usize 溢出或下溢。

快路只写 `[offset, offset+4*count)`，逐字节为 0，与原每次 `store32(...,0)` 一致。不能整段填充余下缓冲区；边界后的剩余 1–3 字节也不会被额外写入。任何范围不满足都进入原逐字节 scalar loop，保留其写到中途再 trap 的前缀与原异常先后关系（在资源充足、不被预算中断时）。

### 2. `im_copy`

两边完整范围均满足之后，只有 `destination≤source` 或 `destination-source≥4*count` 才使用 move_within。前者允许同地址或向前安全的重叠，后者为正向不重叠。危险的正向重叠，即 `source<destination<source+4*count`，保留原 forward-word scalar loop；不能用 memmove 悄悄改变原循环的逐次污染语义。

原 load32 先读四个 little-endian 字节，store32 再按相同顺序写四个字节。对完整可读范围，二者组合就是对应四字节复制；bulk 的 byte move 不需要增加 4/8/16 字节对齐要求，也不改变端序。`im_copy_ro` 完全未改；没有把 readbuf 重新解释成 mutbuf，也没有新增跨 owner 的复制或共享可写 owner。

### 3. `im_multiply` 的输出尾段

原 352-limb 产品 scratch 仍完整清零，原 active-length 乘法、carry、所有低位/高位乘积均保留。新尾段只在 destination 的 704 字节完整有效且与以下两个区间都不相交时进入：

- 全部产品 scratch `[104728,106136)`，不是仅与低半区不相交；
- 原 overflow word `[1484,1488)`。

快路复制全部低 176 limbs，再逐项读取全部高 176 limbs，按完整 u32 bitwise OR 累积到原 flag 后写回一次。它没有把 flag 归一化成布尔值，也没有只检查最顶 limb 或前四 limbs。高位原 bit pattern、既有 flag 和最终低 704 字节均相同；整个 scratch 本身不变。destination 若覆盖旧 A/B 输入但与 scratch/flag 分离，也是安全的，因为尾段不再读取 A/B。所有别名/范围不满足情形回到原完整 copy loop。

由于原唯一 mutbuf 借用不允许并发外部观察，合法快路中无 trap 的重排不产生新的中间可观察状态。其它 `im_add`、`im_subtract`、`im_child_mass`、normal-sign、旧 overflow 检查与返回 15 分支逐字未改。

| 边界 | 原源 / 新候选关系 |
|---|---|
| readbuf 两个输入、mutbuf 长度 | 原 1136 / 1040 / 106136 字节合同不变 |
| 输入质量/目标/深度/保留字段检查 | 外部入口逐字不变；状态 10/11 的输出不变性不弱化 |
| little-endian / 未对齐 offset | 字节级相同；无新对齐前提 |
| 同根安全重叠 | 证明与原 forward-word copy 等价后用 memmove |
| 同根危险正向重叠、越界、usize 极值 | 原 scalar fallback，保留原非资源性 trap/前缀语义 |
| 溢出拒绝与全 176 高 limbs | 原完整 bitwise flag 保留；不能以当前小头高位为零为理由删除检查 |
| 输出空白、未访问 frame、scratch、高位零 | 同一全部字节，不只比较 action/value |
| 固定 tick 上限下的中止位置/部分输出 | **允许不同**，这是减少执行成本的目的；不声称相同 10M 中断前缀 |
| host OOM / 时间/步骤等资源结果 | **不主张逐次等价**；bulk 存在至多 4 KiB host scratch，实际进程仍须同预算验证 |
| 机器码身份 | 必须新编译并冻结新 ELF；不能沿用旧 `9738…61d6` 的通过身份 |
| 权限、owner、真实观察发生、原科学数据 | 未增加任何资格，桥和 owner 合同未由本改动放宽 |

## 72 个原调用点的地址前提

`static_address_guards.py` 读取原 source SHA，并把所有内存载入与函数返回值当 UNKNOWN；它不读取/执行 Bellman 模型，而是传播常量、缓冲区身份、有限索引和所有保守 CFG 分支。精确 ABI extent 是前提。原优化 helper 的 72 个静态 call sites 都必须出现在结果中，否则拒绝生成报告。

已完成 166 个函数/地址上下文、347 个不同地址行：zero 6、copy 165、multiply 176；全部新快路条件满足。完整行表保留函数、block、原行号与整数参数。即使 first/depth/prune 或比较结果未知，也不会只选有利分支。该源码级检查支持“原入口合法布局均走快路”，不替代 HIA 所有权验证或机器码差分测试。

## 固定头的四 active limbs：包括所有中间值

只对原冻结 ordinary 查询：`b=1/2, p=3/4, c=1/64, hazard=0, discount=1, H=3, masses=(1,1), prune=false`。记 `D=2^16`，已消费 t 次观察、余下 r 次时 `t+r=3`。原编译器给出 `Qw=64, G=Qg=1, C=1`，terminal 系数为 64 或 0，action cost=0。

原 `im_prepare` 同时计算 ordinary 与 genesis 数组，不能只看实际 ordinary 最后返回值：

\[
S_r=D^{2r},\quad S_r^g=D^{2r-1}\ (r>0),\quad
B_r=64D^{2r},\quad O_r=63D^{2r},\quad O_r^g=63D^{2r-1}.
\]

S0 与 genesis S0 均为 1。递推中的 `G*D*D*B_(r-1)`、`C*S_r`、逐次乘 D 的中间量、terminal 系数乘 S_r 都不超过 `64D^6=2^102`；相减得到 O，不扩大绝对值。四组 terminal 的 signed-add、max 与零 action-cost 不产生更大值。

原 hazard=0 child kernel 对每个隐藏状态满足 `m'_z=D*e_(z,o)*m_z`，`0≤e≤D`，两个观察的 e 相加为 D。因此单路径 `m_z≤D^(2t)`，总质量 `M_t≤2D^(2t)`，且两个孩子的总质量相加精确为 `D^2*M_t`。

终止分数、terminal 中间乘积、准备好的观察上界乘 M，以及各 child 的最优分数均可用 `64*M_t*S_r` 控制。对实际观察分支，原两个孩子值先相加，其上界为：

\[
64(M_0'+M_1')S_{r-1}=64M_tS_r.
\]

再乘 G=1，不扩大；原成本中间量 `C*M_t` 再乘 S_r 为 `M_t*S_r`。因为停止动作可用、代价非负，所选值在 `[0,64M_tS_r]`；反事实观察值在 `[-M_tS_r,63M_tS_r]`。因此所有这些乘积、相加结果和被下一次乘法读取的 scratch 绝对值均≤`128D^6=2^103<2^104`。这使用了 `t+r=3` 的相关性，不能把两个独立的最大尺度相乘。

最后 ABI 的未归一化分母是 `Qw*S3=2^102`；桥另乘原总质量 M=2 才得到概率值分母，不能误称 ABI 自己已输出归一化概率。原 15 路径节点校验和 `V=413/512` 仍是后续运行的目标，不是这次静态计算生成的新 native 结果。

入口完整清零、原全宽 arithmetic/copy 以及新尾段仍写全宽零高位，因此不能从此前 scratch 残留引入额外 active limbs。所有 `im_multiply` 两端实际整数和其乘积都严格小于 `2^104`，从而各端 active length≤4。一般合法 ABI 允许远大于这一范围的整数；该前提不能用于其它头或 4096-bit 初始质量。

## 实际候选指令计步

原 VM 对调用入口、每 opcode、每 terminator 各计一 tick。本程序无递归 chain drop 等额外收费操作。各固定循环先给显式迭代数，再将无环父函数按分支最大值和调用代价组合；这是本包自有源码分析，不冒充既有 HIA 静态预算工具的已签发证明。

`load32=31`，`store32=27`。原 `zero(N)=37N+7`、`copy(N)=71N+7`、`length(N)≤43N+7`。候选合法快路 zero≤19、copy≤29 ticks（包括 guards、调用和返回）。设 A/B 为声明 limb 上限，a/b 为有效长度，则：

\[
T_{mul,old}\le43671+L(A)+L(B)+81a+113ab,
\]
\[
T_{mul,new}\le7694+L(A)+L(B)+81a+113ab,
\quad L(N)=43N+7.
\]

新 176 高 limb 归约尾段保留 176 次真实 load32：固定尾段上界 7664 ticks。不是把高 limbs 省略。N_A=N_B=176、a,b≤4 时，单次 multiply 从 60953 降到 24976 ticks。

| 范围 | 原 source 上界 | 候选实际 source 上界 |
|---|---:|---:|
| 固定小头，完整 H3 路径的保守 CFG 上界 | 14,908,847 | **7,540,370** |
| 声明的整个 limb 宽度 | 209,302,175 | **201,933,698** |

候选小头上界比 10M 留出 2,459,630 ticks。完整 limb 范围仍明显超出，保持未资格。源中非法 header 的早退路径也纳入父 CFG 最大值；没有通过删去拒绝分支来降低上界。

## 与 wall/memory 合同及下一步的关系

固定 10M 服务合同没有可用 steps flag；改服务/runner/catalog 是另一个安装身份，扩大 wall time 本身无效。当前候选优先保持原安装、原模型/ABI，只用已存在 bulk 操作降低解释执行成本。

7.54M 是步骤证明，不自动证明 Python CPU≤600s 或进程≤512MiB。原 R2 首参考进程约 9.384s 触达 10M 仅是既有经验；不是本候选的新实测或统一速度保证。bulk helper 的 host scratch≤4KiB，比逐字节操作多了一项有界临时内存；仍须保留原 OS/服务资源限制与完整成本日志。

下一次首先应以**新的 compile-only 身份**完成原 4959 安装下的真实 core/encoding 验证和新 ELF 冻结，0 CoreVM、0 native；不能在原 R2 中覆盖 source 或 ELF。随后才以完整新 source/image/protocol 做一次明确预算的有限 native 资格。新 ELF、adapter 常量/receipt image 检查与协议绑定必须成套冻结；原 adapter 的旧 SHA 常量不应被运行时 monkeypatch 绕过。

若送入真实 VM，可保留同一三个 admission 输入（原正常 H3、原状态10、原状态11）及原 owned 根查询。验收仍须完整 15 节点、所有 returned buffer 及原停止 tie/非法观察规则；T=19/8 与成功率27/32只作为原有限头理论量，不应冒称由未输出它们的 ABI 直接测得。
