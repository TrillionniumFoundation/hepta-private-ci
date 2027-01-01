# NDU 有理下界的真实 Hepta u512 实现：源码证明与边界

状态：仅源码。Core 文件由确定性的源码作者程序构造，未交 Hepta parser/verifier、编译器、VM、native 或 SDK 执行。有限病例尚未计算。本文件证明整数算法和源码结构的关系，不证明后端全域正确性，也不建立任何真实交易收益误差。

## 1. 固定来源与目标

固定编译器为 TrillionniumFoundation/Hepta@329f2fa161091262ae6f24bff91256a66047e4f5。使用原 v9 Core JSON、闭合 block 参数、u64/usize/u32、checked/wrap 整数指令、buffer.load/store.u64.le、函数调用和 borrowed-byte ABI。没有猜测 u128 指令，没有 Python 数值函数被包装为 native。

source/ndu_conditional_bound.core.json 的唯一声明 borrowed export 是 ndu_conditional_bound_v1(readbuf,mutbuf)->u32；10 个函数、52 个 block、805 个静态 op。其余函数是此 Core 内部的整数和内存辅助函数。本文没有声称这些统计是动态执行次数。

输入为 200 字节，输出为 704 字节，单缓冲 ABI extent 704。两份缓冲由原 caller 独立分配并在同步调用期间保持存活。原 ABI 数字检查不能证明任意裸指针存活；正式测试须沿原 HIAAgentService owned-buffer 路径。原 ABI 的无别名、长度和空指针门保持，不另开 FFI。

目标是将此前已审的条件不等式实现为精确整数事实：
J_child-J_parent >= reported_gain - kappa_upper*(epsilon_parent+epsilon_child) - eta_parent-eta_child。
kappa_upper 必须是全局 kappa 或共同方差上界 kappa_V 的有理上界。epsilon、eta、方差范围、完整收益法则和自适应联合有效性仍是外部前提。这里没有 epsilon 估计器、收益采样、动作优化、候选选优或新的接受权。

## 2. 输入与精确交叉乘

设全部分量为 u64：
beta=b/c，Delta=d/e，kappa_upper=k/ell。
wire 符号位 s∈{0,1}，数学符号 σ=(-1)^s。报告增益为 σ*a/gden，两个 epsilon 为 e0/f0、e1/f1，两个 eta 为 t0/u0、t1/u1，所需 margin=m/mden。
局部模式另给 V=v/w。

c,d,e,k,ell,gden,f0,f1,u0,u1,mden,w 必须严格正；其余幅值非负。wire 增益符号位 s 只能为 0 或 1；s=0 表示非负，s=1 表示负，禁止 s=1 且 a=0 的负零。全局模式强制 v=0,w=1。所有 JSON u64 必须通过 Python 精确整数或规范十进制字符串运输，不经过 JavaScript Number。

全局比较：
L=k²c²e，R=ell²(c²e+b²d)。
L>=R 等价于 (k/ell)²>=1+(b/c)²(d/e)，因各分母为正且 k/ell>0。

局部比较令 A=dw+ve>0：
L=k²c²A，R=ell²(c²A+b²vd)。
它等价于 (k/ell)²>=1+beta² V/(1+V/Delta)。使用局部结果时，真实父、真实子、代理父、代理子四个 law 的方差都要处于同一 V；输入有 V 不等于证明了该条件。

共同分母
D=gden*ell*f0*f1*u0*u1>0。
未约分的带符号分子
N=σ*a*ell*f0*f1*u0*u1
  -k*e0*gden*f1*u0*u1
  -k*e1*gden*f0*u0*u1
  -t0*gden*ell*f0*f1*u1
  -t1*gden*ell*f0*f1*u0。
再令 MD=D*mden，MN=N*mden-m*D。
严格正余量当且仅当 MN>0；等号不接受。分子用独立符号和幅值，零的符号规范化为非负。

## 3. 每一类中间量的上界

令 U=2^64。每个 u64 分量严格小于 U，分母还至少为 1。以下全部是绝对严格上界，不是测量值：

| 量 | 上界 | 幅值位数上限 |
|---|---:|---:|
| dw、ve | U² | 128 |
| A=dw+ve | 2U² | 129 |
| 全局 L | U^5 | 320 |
| 全局 R | 2U^5 | 321 |
| 局部 L | 2U^6 | 385 |
| 局部 R | 3U^6 | 386 |
| D、每一增益/误差乘积 | U^6 | 384 |
| 四项误差和 | 4U^6 | 386 |
| 负增益幅值加四误差项 | 5U^6 | 387 |
| abs(N) | 5U^6 | 387 |
| MD | U^7 | 448 |
| abs(N)*mden | 5U^7 | 451 |
| m*D | U^7 | 448 |
| abs(MN) | 6U^7 | 451 |

相乘按非负分量逐个进行。虽然分量可为零，任何非零中间前缀只含至多同表相应个数的 u64 因子；其上界不因后续零而失效。相加只累积同表有限项。比较后才对较大幅值减较小幅值。

所以 512 个 magnitude bits 足够。实现使用 8 个 u64 little-endian limbs 和独立符号字段；没有以“signed i512”偷换可表示范围，也没有依赖有符号溢出。所有对外符号都为单独 0/1 字段。

## 4. 加、减、比较和内存不变量

add512 用逐 limb 无符号 wrap 加法。第一进位是 wrapped(x+y)<x；第二进位是 wrapped(first+carry)<first。carry 始终为 0 或 1，两种进位不能同时成立：若第一次溢出，first 至多 2^64-2，因此再加至多 1 不会第二次溢出。OR 即下一进位。最终非零进位返回状态 3。

sub512 同理：第一借位 x<y，第二借位 first<borrow；若第一次借位，first 位于 [1,2^64-1]，不会再小于至多 1 的 borrow。OR 是正确下一借位。所有正常调用先按 cmp512 选择非负差，故最终借位为零。cmp512 从最高 limb 向最低 limb 比较，首个不同 limb 决定无符号大小。

10 个寄存器从输出偏移 64 开始，每个 64 字节；寄存器号固定在 0..9。copy512/add512/sub512/cmp512 只处理完整 8 limbs。输入最后一个 u64 在偏移 192；输出最后一个在偏移 696。所有访问都被精确长度门和原 Core buffer 检查覆盖。

同一 mutbuf 只作为一个参数传给辅助函数，再以整数偏移区分寄存器，避免给一函数传两个可能重叠的 exclusive loan。实际调用中的不同寄存器互不重叠。格式拒绝分支在第一条写之前返回，借用根由 caller 持有，Core 不释放它们。

## 5. u512 × u64：不依赖 u128 的精确乘法

令 B=2^32，把目标 512 位量视作 16 个 base-B digits。乘数 k=lo+B*hi。当前 digit x 满足 0<=x<B，入站 carry 为 c。

分别计算 p0=x*lo、p1=x*hi；两项均小于 B²=2^64，可用原 int.mul.checked。计算
low=(p0 mod B)+(c mod B)，
middle=floor(p0/B)+(p1 mod B)+floor(c/B)+floor(low/B)，
high=floor(p1/B)+floor(middle/B)。
输出 digit 是 low mod B，下一 carry 是 high*B+(middle mod B)。

直接展开可得
x*k+c = (low mod B)+B*[high*B+(middle mod B)]。
其中 low<2B、middle<3B，所以这些加法都远小于 2^64。不能只靠粗上界推 high<B；需要 carry 不变量：

当 k>0，初始 c=0<k。若 c<k，则 x*k+c < B*k，故下一 carry=floor((x*k+c)/B)<k<2^64。因此 high<B，Core 的显式 high<B 门必通过。k=0 时初始和以后 carry 恒为 0，所有 digits 变 0。下一 carry 的乘加因 high<B 且 middle mod B<B 也不溢出。

get32/put32 在同一个 u64 中选择低或高 32 bits。移位只为 0 或 32；mask 和 x*2^shift 都小于 2^64。put32 保留另一半字。逐 digit 覆写不破坏尚未读取的高 digits。

处理第 j 个 digit 后，低 j digits 是原数乘 k 的对应低位，carry 正是进向剩余高位的整数。16 步后若 carry=0，完整结果正确；否则返回状态 3。第 3 节保证本入口的正常乘积小于 2^512，所以该末进位为零。算法没有大整数库调用，VM/native 真正运行的是这些固定 u64 指令。

## 6. 有符号增益和输出含义

Core 首先形成正增益幅值 P 和四项非负误差和 E。若报告增益为负，改为 P=0、E=E+原P。比较 P 与 E 后相减得到 abs(N)，同时设置 Nnegative。这样既覆盖负增益，也避免任何机器 signed 乘法。

再形成 abs(N)*mden 和 mD。N<0 时幅值相加且结果为负；N>=0 时按比较相减。因为 m>=0，负分子加非负阈值不会跨成正。零都规范化为非负。最终 strict_margin=(not MNnegative and abs(MN)>0)。

输出 header 为 NDO1、模式、kappa_valid、strict_margin、Nnegative、MNnegative、0、0。
寄存器 R0/R1 是 kappa 的 L/R；R4 是 D；R7 是 abs(N)；R8 是 MD；R9 是 abs(MN)。R5/R6 保留 P/E。
R3 在成功终态为 0。R2 在 N>=0 且 MN<0 时保留 abs(MN)，其他成功情况保留 mD。它们是版本化算法残留，不是额外金融价值。
kappa 拒绝时 R2 为 b²d（全局）或 b²vd（局部），R3 为 0（全局）或 A（局部），其余增益寄存器仍为零。独立参考用这些闭式量直接组装全部字节，不模拟 limb 指令。

状态 0 表示 kappa 合格且整数下界已完成，不代表 strict_margin 必为真；状态 1 是格式/域拒绝且输出原字不变；状态 2 是 kappa 不足，输出含确定的比较中间量；状态 3 是算术溢出防线。后端 trap、超时、异常或未知终态都不能解释为上述成功。

## 7. 原16病例与独立性

本轮严格复用此前已审原16份输入：7个有效算术结果、2个kappa拒绝、7个宿主类型/域拒绝。原字文件与SHA绑定，不重新挑选。原16中包含最大u64分量案例，但不穷尽整个输入域。

未来16次request encoder尝试产生9个包和7个预期拒绝；9个Core cases的状态0/1/2计数为7/0/2。七个宿主拒绝不进入Core。特别是负零、畸形wire和全部边界的机器行为在本轮没有动态覆盖；这些性质仅有前述源码证明。不能把host拒绝误报成native格式拒绝。

独立参考使用Python Fraction直接算kappa平方条件和收益下界，再乘严格共同分母得到整数，并逐项组装全部704字节。它不调用Core作者程序、VM或limb helper。原16例的手工预期另查下界和strict位。

官方borrowed workload的expected.buffers接受byte_length/SHA，不是原始bytes。本协议保存完整独立期望字节，并要求VM/native的输入与输出长度/SHA全同。标准evaluate的实际native缓冲不被本路径回收；不能把期望字节当作实际native字节custody。若以后需要额外capture、malformed wire或新大分量病例，须新冻结调用和成本，本版不添加。

先前额外6个极端请求与14个malformed wire的源草稿另作未执行历史保留，不在本轮source active workload或18/18计数内。

## 8. 限定执行路线，不扩大接受权

后续只能在独立新 task/store 和新 Root admission 中沿固定官方 Session 路线运行。Core 为 292299 字节，超过 inline utf8 65536 字符上限，必须通过原 hia_artifact 的 path+expected_sha256+max_bytes 入口，路径处于新的管理员已授权 artifact root；不能削减原源码或绕过边界。

计划一个 import、一个 verify、一个 emit、一个 encoding check（后者真实第二次编译/链接），然后同一 native artifact 作为 baseline 和 candidate evaluate。9 cases×2 roles=18 VM cases、18 native calls，warmup=0、repetitions=1；没有 adopt、acquire、invoke_lease、release 或模型调用。原 service constructor/discovery 的内部工作另记，不冒所有 HIA parse=0。

这只验证已实现的算术和有限输入上的后端一致性。它不能替代全域 lowering proof、真实 epsilon/eta、四-law 方差绑定、选择有效性或实际任务完整收益法则。连接现有 AlwaysRestore 时只能追加事实字段；现有负策略、原 stage/CAS/restore 和生产权限都不改变。
