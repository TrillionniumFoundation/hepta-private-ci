# 固定自举模板的局部 Core→指令语义引理

## 0. 证明层次

本稿给出有限位向量/字节内存模型中的手推局部引理，不是已经运行的 SMT、机器检查证明、或实际 affine image 的独立验证。H1/H2 原合同自身也信任 Python Core/x86/ELF 模型和 Z3；完整硬件 ISA refinement、Python checker soundness、并发/信号/硬件故障在其未证明项内。本稿不把这些前提改成结论。

本稿的字节模板直接取自固定 S1，相关 shift 亦在 S2 原文核到。S1 是 d3 自举源生成器；原 B3 确实按这些源码语义发射实际 bytes、实际 image 的每个实例与模板相等、parser/relocation/frame 映射正确，仍须后继独立验证。Python reference emitter 不能代替这一步。

设 U64={0,…,2^64−1}；M 为字节地址映射。程序区、活跃 stack 与三个 caller ranges 有明确、无回绕且互相满足分离要求的地址区间。所有被读 slot 已初始化。下列语义使用无符号寄存器值；独立机器模型须保留完整相关 flags，不得把未定义 flags 设成有利常量。

## 1. wrap 算术与 IMUL 低半部

源 int.add/sub/mul.wrap 的结果分别为 (a+b)、(a−b)、ab 模 2^64。[H8:224–226]

S1:662–676 发出 ADD RAX,RCX（48 01 c8）、SUB RAX,RCX（48 29 c8）、二操作数 IMUL RAX,RCX（48 0f af c1）。设入 RAX=a、RCX=b，且类型为 u64/usize，则 ADD/SUB 的低 64 位立即给出源结果。

IMUL 的有符号解释为 a′=a−α2^64、b′=b−β2^64，其中 α,β∈{0,1}。a′b′−ab 是 2^64 的整数倍，故其低 64 位同样等于 ab mod 2^64。这只证明低半部，不把 IMUL 的 CF/OF 当 unsigned overflow。H2:315–328 已正确将 CF 解释为有符号截断，将未定义 ZF 表为 fresh arbitrary。

其余 AND/OR/XOR 对每 bit 的真值表即对应源 bit 运算。bool.and/or 还要求入槽已规范化为 0/1。所有这些局部引理均不自动证明寄存器加载、保存、后继 flag 使用或 caller memory 的整体关系。

## 2. checked shift 的完整正常/拒绝分支

对 u64，S1:693–711 的连续模板是：

| 相对 offset | bytes | 转移 |
|---:|---|---|
| 0 | 48 83 f9 40 | CMP RCX,64 |
| 4 | 72 02 | unsigned JB 到 offset 8 |
| 6 | 0f 0b | UD2 |
| 8 | 48 d3 e0 或 48 d3 e8 | SHL RAX,CL 或 SHR RAX,CL |

前提：RAX=a∈U64、RCX=c∈U64；模板和所有跳转边界精确；UD2 按本顺序模型表示不返回的 abort，保留此前 memory。CMP 的 CF 为 c<64，因此：

1. c≥64 时不跳，必先到 UD2；shift 和后续保存均不发生。这对应 H8:238–242 的非法 count trap，不能允许机器的 count mask 把 64 误当 0。
2. 0≤c<64 时跳过且只跳过 UD2。x86 的 6-bit count mask 对该 c 不改变值。SHL 给 (a·2^c) mod2^64，SHR 给 floor(a/2^c)，正是源 unsigned checked shift。
3. c=0 时数据和 shift 前 flags 不变；它们此时是 CMP 设置的 flags。c>0 时 CF 是被移出的 bit，ZF 是结果是否为 0；其他未建模/未定义 flags 必须保守处理。后继若只使用原白名单 unsigned/equality 条件，CF/ZF 足够；不能据此开放依赖 OF/SF/PF 的条件。
4. 此模板本身不写 caller memory；参数装载/结果保存的 frame footprint 是另外的证明义务。

“checked”检查的是 count，不是左移丢弃高位；对合法 count，左移仍按源 _wrap 定义。把它改成检测数值 overflow 会改变当前 Core 语义。

旧 H2 decoder 不接 D3、短 JB；其 UD2 分支会加入 fault，而非产生与共享库 abort 相同的 terminal outcome。需要新的显式 flat trap 模型，不能简单把缺少 outcome 当成功。[H2:137–142,343–350,401–402]

## 3. byte load/store 与规范化

S1:577–607 先加载 index 到 RCX、len 到 RDX，CMP RCX,RDX；短 JB 跳过 UD2。正常路径随后加载 base，计算 base+index，再以 0f b6 00 读取 byte 到 EAX，或以 88 10 将 DL 写入 [RAX]。

若 caller range=[p,p+n) 活跃且 p+n≤2^64，0≤i<n，则 p+i 不回绕并在 range 内；失败 i≥n 在 caller load/store 前 abort。MOVZX EAX,byte 零扩展到 32 位，而 32-bit destination 又清零 RAX 高半部，所以返回规范化 u8；byte store 只改变 M[p+i]，其值为源规范化 u8 的低 8 bits。

u8 归一化的 48 25 ff 00 00 00 对完整 RAX 与正值 255 做 AND；u32 的 89 c0 清高 32 位；u64↔usize 的位宽相同不需要截断。这对应源 wrap cast。旧 decoder 对这些实际编码没有完整支持，不能用“已经有 int.cast”抵消该缺口。[S1:937–961; H8:262–263]

f1 的 8 次 load 以 little-endian 权重 2^(8i) 累加；f3 每次 store (word>>(8i))&255。对 i=0…7，count=8i≤56，byte 访问区间为 [offset,offset+8)。在调用前满足该区间位于 buffer 内时，读写互逆；前缀中断只能承诺已完成的 byte 前缀。

## 4. copy_range 与 REP MOVSB

S1:1397–1406 的 range guard 先核 offset≤extent，再核 size≤extent−offset；没有用可能 wrap 的 offset+size 来判定合法性。S1:1453–1454 对 destination/source 都先执行此 guard，之后才做任何 copy。

设两个根对应 disjoint ranges，源 readonly、目的 mutable；源区间 [ps+os,ps+os+n) 与目的 [pd+od,pd+od+n) 均合法。条件成立时 ps+os、pd+od 和逐 byte 地址均不回绕；失败时保持 copy 前 caller bytes。零 count 在两边范围仍验证后直接跳过派生指针和复制。[S1:1455–1458]

非零 count 的相关尾部是 CLD; REP MOVSB（fc f3 a4）。按独立顺序语义，CLD 令 DF=0。归纳不变量：已完成 h 次后，0≤h≤n，RCX=n−h，RSI=ps+os+h，RDI=pd+od+h；目的前 h bytes 等于初始源前 h bytes，其余 caller bytes 不变。分离保证写目的不会改变尚未读取的源 bytes。每步 h 增一，故 n−h 为秩；正常完成得到源 Core copy_range 的完整效果，DF=0。

本 affine 在 bPublish 固定 n=256、os=32、od=0；workspace≥288、output≥256 已由入口门建立。源 VM 同样先验证两个区间与 distinct-owner loans 后才赋值。[H8:403–417]

若把 REP 当单个机器指令做符号摘要，摘要仍须证明每个地址的界、n-byte 效果和终止，并真实计入验证工作；不能以“一条 opcode”省略字节内存义务。信号/故障中断不在此前 caller 假设内；不能据正常完成定理宣称整份输出硬件原子。

borrow.read/loan.end 不等于内存复制：它们建立/撤销临时 read capability。必须证明 image 对已核 loan 的 erasure 不扩大后续可写集合；bPublish 必须在 loan.end 后才允许 f3 再写 workspace 的完成位。这个 CFG/权限关系不能从 REP 的数值效果推出。

## 5. SSA edge 参数与调用 frame

S1:350–388 对 edge 的所有 source 参数先写入私有 argument staging 区，第二遍才读 staging 并覆盖 destination SSA slots，然后发出相对 JMP。因此在 staging 与 locals 不相交、类型/arity/descriptor word 数一致时，它实现 simultaneous assignment；即使参数交换成环，也不会被顺序覆写破坏。

资源参数的两个 words 必须共同移动，并与原 root/parent/origin 图的 injective renaming 相符。H7 的形式化注释只声明该 capability renaming 关系；它没有证明机器栈写入或整个语言 soundness。

普通内部 call 在 S1:445–503 先将所有参数写入 private argument table，以 LEA 将其地址放 RDI、将 result table 地址放 RSI，再 E8 call。每个 scalar result 的接回由 S5:85–118 从 result table 读回到 caller slot；同一相邻参数可重复传纯 scalar，但不能重复制造 mutable capability。

局部组合引理：若已验证 call target 对应同一 callee Core，参数/结果 slot 与 live caller locals 不冲突，callee 只写其 frame、结果区和许可的 caller bytes，且恢复约定的寄存器/栈，那么 caller 的 call→return 对应源 call。E8 的 return address 入栈、RET 弹出和精确返回本 call 的后继，均是引理前提需要单独检查的机器事实。

仅要求 RET 落在任一已解码指令边界不够建立这条组合关系；必须关联到当前 call frame 的正确 return continuation。rel32 必须符号扩展、目的在本绑定 image 内、并与真实 instruction boundary 一致。

重复调用同一 helper 是正常情况；H2 的全路径 visited-PC 集合目前会拒绝第二次进入。后继不能简单清空 visited 来允许任意循环，应在有已验证 callee contract/loop invariant 的边界进行组合。

S1:920–935 的 frame 与 slot 公式给出可检查的具体布局；需按真实 canonical SSA/生成 image 证明各 frame 不重叠和最大同时活跃栈字节。4 层 Core 调用本身不证明旧 16 KiB stack 足够，也不提供 wall-clock 界。

## 6. flat 入口 wrapper 的条件引理

假设 SysV 进入时 RSP≡8 mod16，six words 依次在 RDI/RSI/RDX/RCX/R8/R9，RBP 与其他 callee-saved 值任意。S1:850–878 的 PUSH RBP、建立 RBP、扣 64 B 后，call 前 RSP≡0 mod16；六 words 保存于 RBP−64…−24 的三个 16-byte 描述符，结果槽在 RBP−8。

若该私有区活跃、不与 caller ranges 重叠，且 f0 callee 满足约定、结果槽得到规范化 u32，wrapper 读槽→LEAVE→RET 返回同一 zero-extended u32 并恢复 caller frame。此证明没有 packed ABI error 高半部；本 flat wrapper 没有 pointer/alias 验证。

实际 byte runner 先创建相互分离的 source/output/workspace 并保持引用至 return；它是这条窄 caller 前提的来源，不是任意外部指针可信的证明。其 time/CPU/AS 限额仍是运行约束，不是这个局部定理的结论。

## 7. 终止与已经可用的源级秩

| 源循环/cutpoint | 非负秩与条件 |
|---|---|
| f1/f3 byte loop | 8−i，0≤i≤8；每次完成一 byte 后 i+1 |
| f10 bit length | bitlen(x)，x>0 时右移一位令其下降 1 |
| f7 左规格化 | 对非零 m，min(e−1,max(0,55−floor(log2 m)))；实际门 e>1,m<2^55 才循环 |
| f0 dot/row | 129(32−j)−k，0≤j≤32,0≤k≤128；k+1 或 (j,128)→(j+1,0) 各降 1 |

f7 的零值已走独立返回；左移时 m<2^55，故一次 m<<1 不丢 u64 高位。f0 的 finite 检查可以提前正常拒绝，不延长循环。相邻 cutpoints 之间的已知有限无环块不需要每指令都降低同一秩。

调用图无递归，可以按 callee 深度证明源总性，再对有循环的函数应用秩归纳。这仍是源级结果。必须先建立具体机器 cutpoint 与 Core state 的模拟关系，证明每段机器路径既不能跳入未声明位置也不能无穷停在段内，才可把秩转成机器模型终止。

## 8. 本稿确实完成与仍缺的内容

完成：对所列定长 x86 转移定义，推导 wrap 算术、checked shift、byte 访问、range-copy 正常/拒绝、SSA staging、call/entry wrapper 的局部条件，以及可用的源秩。

仍缺：真实 flat image 的独立完整 decode/CFG 与模板实例匹配；机器 frame/caller-range 模拟关系；Core/机器 cutpoint 不变量逐实例验证；完整 return/abort/bytes 与终止 obligations；实际 proof query/receipt；compiler、trusted model 到硬件的更强证明。当前任何一项不存在都不能由本文手写 proved 状态填补。
