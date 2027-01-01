# 两次 RN64 的原生停止阈值：源码准备与证明

状态：仅源码生成、Python AST 检查和静态指令计数。没有调用 HIA 编译、Core、native、参考舍入、菜单构造器、真实模型、图 PMF 或训练。后续资格需要独立审批；本文不是已执行结果。

## 1. 要证明的有限程序

设 \(F(w)\) 是有限 binary64 字的精确实数值，RN 是渐进下溢的 round-to-nearest、ties-to-even，每次加法单独舍入，零遵循原 RN64 程序约定。给定固定字 \(u,b,T\)，研究

\[
q(t)=\operatorname{RN}\!\left(F(u)+
       \operatorname{RN}(F(b)-F(t))\right).
\]

参数 t 只取符号位为 0 的有限 binary64 字，包含 canonical +0。该字序与数值顺序一致。输入的 u、b、T 可使用 ±0；比较时两种零表示同一个实数。

输入还提供整数 \(s\in\{0,1\}\) 和 \(e\in\{0,\ldots,1020\}\)。令 \(A=2^e\)，要求 \(|F(u)|,|F(b)|\le A\)，且 \(0\le F(T)\le1\)。s=0 使用 \(q(t)\le F(T)\)，s=1 使用 \(q(t)<F(T)\)。

输出是闭区间 \(0\le t\le8A\) 中首个使谓词为真的字，以及本次实际执行的谓词查询次数。本组件只计算一个读出行的阈值，不编辑偏置、不选择状态、预算或阈值，也不采纳任何策略。

## 2. ABI 与拒绝优先级

入口为 first_stopping_threshold_rn64(readbuf, mutbuf) → u32，借用两个分离的 buffer。所有多字节整数均 little-endian；工具传输使用完整 byte hex，不通过 JSON 浮点数传值。

| buffer | 位置 | 含义 |
|---|---|---|
| 40B input | 0、8、16 | u、b、T 三个原始 F64 字 |
| 40B input | 24、32 | unsigned 64-bit 整数 strict、e |
| 16B output | 0 | 首个参数字，非负 canonical 编码 |
| 16B output | 8 | 实际谓词查询次数，unsigned 64-bit 整数 |

正常返回状态按以下顺序：

1. 长度不是 40B / 16B，返回 3，不读输入字。
2. 前三个浮点字任一非有限，返回 1；这个门优先于 strict/e 和数值域。
3. strict 不为 0/1，e 大于 1020，或幅度/终端值超域，返回 4。
4. 证明下不可出现的内部 RN 标志、端点不真或查询上界不变量失败，返回 2。
5. 成功返回 0，输出完整两个字。

strict/e 是 wire 整数而非 F64；例如 all-ones 字是超域整数。Python 包描述拒绝 bool 冒充整数。T=-0 合法，内部规范为 +0；u/b 的零符号保留给原加法。输入 byte 不修改。

所有非零状态路径均在任何 output store 前返回；因此正常返回的拒绝保留完整 sentinel。成功路径 16 个 byte store 的索引均已证明在界内。此结论不授权把异步终止、机器故障或外部 trap 解释为跨进程原子事务；这些仍需保留原 runtime 终态及完整 buffer 证据。

原 qualified borrowed runtime 的分离 owner/buffer 构造合同是调用前提。组件不制造租约或采纳授权；不能把原 qualified borrowed 路径冒充 owned 调用。

## 3. 全域有限性和端点真

字 \(K=(e+1026)\ll52\) 精确表示 \(8A\)。对所有允许的 t，实数 \(F(b)-F(t)\in[-9A,A]\)。两端都是有限可表示数，RN 的单调性给出

\[
-9A\le\operatorname{RN}(F(b)-F(t))\le A.
\]

故第二次加法的实数输入在 \([-10A,2A]\)。e≤1020，所以 \(10A\le10\cdot2^{1020}<2^{1024}-2^{970}\)，低于溢出中点。两次 RN 均有限。这里保留两层舍入，未把程序替成实数 u+b−t。

当 t=8A 时，先有 \(F(b)-8A\le-7A\)，而 -7A 精确可表示；再有

\[
q(8A)\le\operatorname{RN}(A-7A)=-6A<0\le F(T).
\]

所以严格、弱谓词的 K 端点均为真。代码仍实际查询 K，若返回不真或内部标志则失败，不伪造这个观测。

## 4. 单调性与 ±0

实数减去增大的非负 t 单调不增；RN 单调，固定 u 的外层加法及 RN 也单调。因此 q(t) 数值单调不增，谓词真集合为字序的一个后缀，包括 K。

不使用 signed 字序比较 F64：程序先识别 score 是否为负非零；若是，因 T 非负，严格和弱谓词都真。否则把 score 的 ±0 规范为 0，非负有限数直接以 unsigned 字比较。T 在域门后也用其去符号的数值零表示。这样 −0 < +0 为假，−0 ≤ +0 为真。

两次调用分别为 f64_add_word(b, t XOR SIGN) 与 f64_add_word(u, changed)；不是 FMA，不略去 b−t 的存储舍入。t=+0 时翻符号得到 -0，原 RN64 规则处理 signed zero；最终谓词按数值比较。

## 5. 首真二分、不溢出与查询数

初值 lo=0、hi=K；始终维持首真字 \(\kappa\in[\mathrm{lo},\mathrm{hi}]\)。每次 lo<hi 时：

\[
m=\lfloor(\mathrm{lo}+\mathrm{hi})/2\rfloor.
\]

I(m) 真则 hi=m；假则 lo=m+1。单调性保证区间仍包含 \(\kappa\)。循环结束时 lo=hi=\(\kappa\)，不需要假设 lo 初始为假，因此阈值为 0 也正确。

最大 K 为 \(2046\cdot2^{52}=2^{63}-2^{53}<2^{63}\)。故 lo+hi≤2K<\(2^{64}\)，checked u64 加法不溢出。循环里 m<hi≤K，所以 m+1 安全；HIA 的 eager select 即使计算未选分支也不发生下溢/溢出。e 的域门先于 e+1023、e+1026 和移位，畸形整数不能触发 checked arithmetic trap。

令宽度 \(w=\mathrm{hi}-\mathrm{lo}>0\)。真分支新宽度是 \(\lfloor w/2\rfloor\)；假分支为 \(\lceil w/2\rceil-1\)，亦不超过 \(\lfloor w/2\rfloor\)。初始 w<\(2^{63}\)，最多 63 个 midpoint 查询；另有 1 个 K 查询，所以总数≤64。这里是首真 lower-bound 更新的 floor 宽度，不借用未来 λ bracket 的 ceil 宽度结论。

代码 count 从 1 起，每个 midpoint 查询后恰加 1；下一次查询前要求 count<64。它不偷做 origin 或 immediate-prior 查询，不把 host oracle 的验证调用计进 native count。输出 count 是实际路径次数；拒绝路径不返回伪造计数。

## 6. 原语复用和静态 Core 预算

从已资格 RN64 PRIMITIVES.hia 逐字复制且只复制四个完整函数：

- shr_jam64
- round_pack64
- f64_add_word
- load_word64

原 HIA SHA256 为 1f860d095d12e050df001ce578345fd3e7c092b59a58dde47a283c4f559831b2。原 Python scaffold SHA256 为 5cc8fa85cc17da8da8d2fc459f600e6376d1df13b970bf063c6d4c8165e251b5。新程序只追加一个谓词 helper 和一个 ABI 入口；没有重写 RN 函数、没有使用 rounded 乘法。准备回执另存四个函数在新旧源中的 byte/hash 比较。

静态计数基于原 Core 合同：每个函数进入、每条 op、每个 terminator 各记一个 tick；call 指令本身和被调函数预算分别计入。计数器读取已生成 HIA 文本，不运行解释器。

round_pack64 的左规范化对非零整数 m 至多 55 次：进入该路径前 m≥1，而每步翻倍，达到 \(2^{55}\) 即停止；若 e≤1 更早停止。零已单独返回。左循环头最多 56 次。其余原 helper 路径无循环；保守计数把互斥块也全部加上，不据样例拟合。

外层 loop 头最多 64 次、query/middle/update 最多 63 次，谓词 helper 最多 64 次，原 RN add 最多 128 次，输入 5 个 word load，成功输出 16 个 byte store。最大调用深度为 5：entry→predicate→add→pack→jam。完整块上界与源身份在 STATIC_BOUND.json；默认每例 10,000,000 Core ticks 足够与否由该源计数 gate 检查，而不是运行失败后调高。

有效 ABI 外部空间只有 56B；预声明单 buffer 长度拒绝菜单的最大总长度为 57B。无 workspace、owner allocation 或递归。静态 ticks 不保证某个硬件/进程墙钟完成。

## 7. 独立参考与固定菜单

新 HIA 使用 word bisection；host 参考直接调用已资格的两层 RN-cell 逆像解法 single_threshold，先通过第一个加法的上中点、减 u、向下取允许 bias 字，再通过第二层 RN 上中点转成 t 的最小允许字。这不是运行相同 HIA 的 Python 翻译。

原 direct source threshold.py SHA256 为 dcc684daa6b4b9198759cc0eb609fc3d20eca6895600128a32a58a093222ec01；参考 RN source 为 34a6c733b746ba05168a89f25773230385d4aa899947ba15a9d61d61ed9563be。本目录分别原字保存为 threshold_inverse.py 与 rn64_reference.py。原 hand menu 的 20 对 weak/strict 字答案保持相同 AST；准备只比较 AST，不导入/执行菜单。

本次预注册 40 个成功数学例，加 20 个拒绝例：4 extent、6 nonfinite、10 domain。原 40 例覆盖 ±0、最小次正规、两个 RN 中点的奇偶、存储偏置 plateau、已知 RN 反例、e=1020、次正规 T，以及 t=0 已严格停止。拒绝例覆盖所有三个 F64 字、两个整数、正/负尺度外一字及 T 范围，包含状态优先级组合。

参考先以 Fraction 逆像求出 threshold，再与原 hand literal 比较。查询次数由已知 threshold 的相对 rank/区间 cardinality 推导；这只独立核算控制路径深度，不宣称另一个浮点阈值 oracle。direct 为其答案实际做的 endpoint/prior RN 验证分别计数；它们不并入 HIA 输出 count。

后续最小固定资格计划为 60 次独立参考；每例在两个同实现角色各做一次 Core 和一次 native，合计 120 Core +120 native 调用。逐例核完整 readbuf/output SHA、status、两个输出字及失败 sentinel。两个同实现角色不是两种算法，也不作为独立性能重复试验。编译身份须实际产生后才绑定，现无猜测的 Core/native hash。

## 8. 研究范围

strict 的调用方映射不能丢失：若合法终端为最低索引 STOP=0，continuation 平分可停止，使用弱谓词；若终端为 CALL/PUT=4/5，而 continuation 索引 1..3 更低，则需要严格谓词。该入口不核合法 mask、终端 winner、captured u 的来源；上层必须另核这些条件。

一个成功的有限人工菜单并不证明任意 NumPy/BLAS 的 4×48 GEMV 等价，也不替代实际 captured 四字加法合同。它不证明 prefix 可行性随 t 单调，不选择最优 t，不推出 NDU/预算改进。per-row 首停阈值、三偏置实际 F64 旧/新距离、整条 policy prefix、pooled 风险门和写回事务是不同层。

本任务不改变 checkpoint、原预算/温度/控制参数、原 Bias3 距离结果、旧逆解结果或真实 TRAIN/TEST。decision=null、adoption_authorized=false。当前仅完成可审源码；只有后续真实审批和终态能把资格计数从 0 改成执行值。
