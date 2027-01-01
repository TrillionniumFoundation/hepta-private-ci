# 可变 N 的整数 Cell 索引 Gate V2：源码与完整边界

状态：SOURCE_ONLY。本稿和新 Core 只做源码准备；没有调用 HIA、Core VM、native、模型、旧资格或任何真实 hidden。旧 fixed12 Core 与 indexed13 实际原件保持不变。新模块 4 函数、27 blocks、195 source ops，其中新入口 24 blocks／142 ops；前三个 helper 的规范 JSON 片段与旧源码逐字相同。仅作作者层 JSON 名称、边引用和参数类型/个数检查，不是安装版 whole-program admission。

## 1. 与已冻结 V2 body 的唯一接线

入口为 `q16_cell_index_bounded_v2(query:readbuf, body:readbuf, generation_lo:u32, generation_hi:u32)->u32`。两个 buffer 只读，generation 不是经 double 舍入的单一 u64 数值。body 精确使用已冻结 `codec_v2_gate.py`：32B header 与 N 个 520B 记录，N∈[1,64]。

header：0..7 为 50 46 54 47 49 56 32 00；8..11 为 LE u32 2；12..15 为 N；16..23 为 u64 generation；24..27 为 u32 128；28..31 为零。第 i 条位于32+520i，前512B为128个 packed biased Q16 u32，后8B为平方半径R。每个中心字必须≤2^25，R必须≤2^55，R=0合法。codec 接受至2^57的半径不意味着这个 Gate 会接受；这里继续明确拒绝超域，不clip。

输入 query 必须恰512B，逐词读取原 binary32 raw，不从Q16倒造浮点。量化仍是已审 helper：对有限 |z|≤256 输出 round-to-nearest-ties-even(2^16 z) 的 u32 二补码，否则0x80000000。±0与次正规按原helper；源和数学不重新实现。

## 2. 完整 u64 generation

body generation 用原 loader 分别读取32位低字、高字。两个期望参数也为u32，分别 compare.eq，再bool.and；两半相等当且仅当完整u64相等。

调用端只能由规范 u64 字符串、BigInt 或原8B取得generation。例如用BigInt解析后，lo=Number(g & 0xffffffffn)、hi=Number(g >> 32n)，仅最后两个≤2^32−1的量转换为Number，因而精确。禁止先Number(g)再拆分。g=2^64−1对应(4294967295,4294967295)，无需一个超2^53的JSON整数。

这个比较仅证明调用者给出的期望值等于body原值。它不证明该generation已授权、active、最新或通过CAS；调用者仍须绑定body SHA、context、roster顺序、parent和展开patch身份。

## 3. 返回码和检查顺序

0表示miss；1..N表示冻结顺序中的第一个命中。高位错误码为：0x80000000 query非法；0x80000001 body非法；0x80000002 allocation失败；0x80000003 generation不符。低码至多64，与四个高位码互斥；其它码由caller拒绝。

顺序为：query长度；body至少32B；header字段与N域；精确总长度；generation两半；全部中心和半径；分配cache；全部query词；距离扫描。body错误可早于query数值错误，generation不符可早于body记录数值检查；这些优先级明确，不能笼统声称任何非法query都先返回。query长度0仍优先于body长度0。

任意低码命中或miss都只能发生于header、generation、全部N×128中心、全部N半径和全部128query均通过之后。即使第一个球本来会命中，后面的非法center或R也必须先导致body拒绝。Core没有把“前面命中”当作跳过剩余body验证的理由。

## 4. 每一个字节读取都在界内

在header读取之前已知body长度≥32。原loader读取包含目标u32的对齐8B，再选低/高半；header最大word7对应offset24，末端32。

N通过1..64后，520N≤33280、32+520N≤33312，故usize wrap乘加不会在LP64上溢出。必须与实际body长度全相等，拒绝缺字节或多余字节。

第i个record、第j个center的u32逻辑下标为8+130i+j，0≤i<N、0≤j<128。record起始32+520i是8B对齐；最后一对center的u64读从base+504到base+512。radius从base+512读到base+520，最后record恰到总长度。对N64，最后center配对读33296..33304，最后radius33304..33312。没有跨记录借用radius为center，也没有忽略奇偶u32顺序。

query读取i<128，配对u64最大offset504、末端512。cache用8i读写，最大末端1024。所有checked shift只用原量化helper已界定的0..25/0..1、loader的1/3/5及最终0或32、半径cap的30；均小于相应位宽。新入口没有除法或由未验证N决定的分配。

## 5. signed Q16、距离和早停

合法量化q∈[−2^24,2^24]。先确认u32量化结果不是sentinel，再作u32 wrap加2^24，随后widen到u64。若q<0，其u32表示为2^32+q；相加再mod2^32恰为q+2^24。若q≥0同样得到q+2^24。结果均在[0,2^25]。不能把负二补码先零扩展到u64再加bias。

已验证的中心也在[0,2^25]。先用compare.ge/select选高低，再sub，得到精确非负差≤2^25；平方≤2^50；128项和≤2^57<2^64。因此源码的u64 wrap乘加在本入口合法路径中不发生数学溢出。R≤2^55是准入域，不应误写成距离和上界。

固定i从0到N−1、j从0到127。部分和非负单调；只在partial>R时拒该闭球；若完成128项仍未超过R则命中，包括等号。拒球不改变其他球，也不调顺序、R或中心。因此早停与完整距离检查严格等价。所有球miss才返回0。存在重叠时实现仍确定返回最低index；是否允许重叠以及是否保持旧参数场属于外部已审几何/更新协议，不由Core证明。

## 6. ownership、ABI和支持范围

只有一个1024B `buffer.try_new`。成功量化每次borrow.mut/store/loan.end，距离每次borrow.read/load/loan.end；跳转只在loan结束之后。query非法后的owned路径、hit、miss、allocation-failed路径均owner.drop一次。body/header/generation拒绝发生在allocation前。入参readbuf不是Core创建的owner，不被drop或写入。资源耗尽下实际机器行为仍需未来真实准入和观察，当前没有故障注入。

现存byte wrapper源码明确接受loans+scalar的组合：两个readbuf展开为4个pointer/length words，再加两个u32，正好6个SysV词。建议显式foreign_buffer_exports max_buffer_bytes=33312；Core自己把query严格缩到512。包装返回uint64的高32位是ABI状态、低32位是Core返回。caller必须先拒绝非零ABI状态，再读低32位；不能把包装拒绝误当miss，也不能将Core高位错误码误当外层ABI状态。

现有被读backend列出bool.and、checked shift、call、readbuf、buffer.load.u64.le、alloc和loan操作；本稿只引用这些已有opcode和已运行旧Core的JSON格式。没有放宽profile。这个195ops／loops／borrowed入口不属于64ops单函数独立scalar machine-refinement profile。未来可尝试正常whole-program admission→直接emit→同实现encoding check→有限VM/native比较，但当前尚无任何新Core接受、编译或运行结果。

## 7. 有限工作与后续需要

一次调用最多N×128=8192个center域检查、N=64个radius域检查、128次query量化、8192个距离平方。cache始终1024B；两个外部buffer合计≤33824B。source ops数不是执行次数、CPU或机器指令计数；没有将其转换为实测速度。

需要未来独立核的区分边界包括N1/N64、R0、最后index、query−256 bias、完整u64高半差异/最大值、末record非法但首球潜在命中、所有header门、query最后一词非法以及ABI/owned清理。有限样例不能扩成全输入proof，不重跑原indexed13以代替新入口验收。

正常workload.v2当前只接受bytes_hex或整buffer fill_byte。合法N64 body为33312B，其hex单字段66624字符已经超过65536字符inline artifact门，fill_byte无法表示非均匀必需header。故仅body低于1MiB/32MiB profile不能证明整个N64工作负载可inline派发。需合法配置的artifact capture路径或另一个明确支持的运输方式；此前140 capture-root缺口仍未解决。不得猜路径、改白名单或把小N有限观察说成已跑N64。当前没有为这一运输问题启动任何作业。
