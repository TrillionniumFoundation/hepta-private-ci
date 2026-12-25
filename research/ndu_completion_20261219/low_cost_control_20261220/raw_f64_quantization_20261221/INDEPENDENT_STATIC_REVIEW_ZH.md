# 原始 binary64 字节转定点：数学与固定 Core 能力独立审阅

## 结论

固定 Hepta `a2bc7dd6d479ca667098b83bc4c9fcce87e92580` 的 primitive Core 和本次使用的 hosted x86-64 原生后端，已有实现这一转换所需的整数指令。无需增加 F64 arithmetic opcode：可从字节中读 u64，分解符号／指数／尾数，用有界整数右移与最近偶数规则生成 q，再 checked 转为 i64。

修正后的数学稿 SHA256 为 `cb05535f7fe5b672ad6ece7cd87529b8ccc23e192f4b3cbd566327db31e5e33a`。正规数公式、r≥54 与 r=53 的分界、次正规数、有号零、逐字段域、整数容量，以及与原 `round(math.ldexp(x,s))` 的关系均未发现剩余确定错误。结论限数学和已读源码语义；没有实现转换器、执行任何转换代码、编译或运行 Core/native/model，也没有速度结论。

## 已闭合的静态文字错误

初稿把 one-hot 总和等于 1 写成无条件要求，遗漏 blind 的 token 块也被置零；同时只写 state 末三列为零，遗漏 blind 的同一要求。已反馈给 root，修正版明确 confidence/state 恰有一个正 1、blind 前 90 列为数值零且不要求 token 和为 1、state/blind 末三列皆为零。初稿 `9b084396ce3538be2a473cd8b9e6384744df6d91a4e2ef011bae6336605a5195` 和修正记录保留；修正前没有运行。

## 数学核对

对正规数，m=2^52+F、r=1075−s−E 给出 2^s|x|=m/2^r。公共域 |x|≤1024 导致 E≤1033，s≤28 导致 r≥14；实际 s=20、24 的最小 r 分别为 22、18。E=1033 并不单独充分，只有 F=0 才位于端点 1024；原始幅值 bits 与 1024 bits 的比较已包含这个条件。

r≥54 时 m<2^53，故严格小于半整数，结果为零；r=53 不能一起丢弃。此时 m=2^52 恰好为 1/2，舍入零，而 m=2^52+1 应舍入 1。一般活跃范围 14≤r≤53 的 quotient、remainder、half 和 quotient 奇偶规则正好实现最近偶数；最后取负保持距离与偶性。因此负半整数不需要特殊的加 0.5 近似。

次正规数在全部五种 s 下的放大值仍远小于 1/2，±0 与合法次正规数都映射到整数 0。U∈{0,1,1024} 的整数端点保证 |q|≤U·2^s，最大为 2^38；checked u64→i64 和随后有符号取负均有充分余量。域 U=0 的非零次正规数仍须先被域检查拒绝，不能因为 q=0 就接受。

正二进制幂缩放在指定有限域没有溢出，也不丢弃有效位；正规数有效位不变，次正规数向更大指数移动仍精确可表示。因此这里没有中间浮点舍入再引起的 double rounding。这个数学等价是相对于同一有效 F64 输入和同一 s 的原量化结果；并不把后续 exact-real linear argmax 提升为旧 F64 dot/softmax 动作等价。[binary64 表示](https://docs.oracle.com/cd/E19059-01/stud.10/819-0499/ncg_math.html)、[Python ldexp](https://docs.python.org/3.12/library/math.html#math.ldexp)、[Python round](https://docs.python.org/3.12/library/functions.html#round)。

## 已确认的 Core／后端接口

| 需要的操作 | 固定源码中的能力与边界 |
|---|---|
| 读取原始 8 字节 | Core v9 `buffer.load.u64.le`；后端先检查完整剩余 8 字节，再形成地址并作不要求对齐的 word 读取。96 项输入需要确切小端 768 字节合同。 |
| 位域提取、mask、奇偶 | `bit.and/or/xor/not` 与 u64；常量必须是对应类型范围内的 JSON 整数，不能以 float 常量代替。 |
| 左右移 | `int.shl.checked`、`int.shr.checked` 两个操作数须同整数类型。u64 右移对应逻辑 SHR；i64 对应算术 SAR。checked 仅拒绝 count≥位宽／负 count，不检查左移丢失的高位。 |
| 比较与分支 | u64 compare 使用无符号条件；结果为 bool。Core 有 CFG 条件分支，能在非法移位或下溢前分流。 |
| 条件加一 | bool 不属于 `int.cast` 的 integer 输入组。应使用已定义 u64 常量 1/0 的 `select` 得到增量，再 checked add。 |
| 加符号 | 正幅值 q checked cast 到 i64 后，再 `int.neg.checked` 或 i64 的 0−q。u64 的 checked neg 非零会 trap；u64 的 0−q 会下溢。 |
| 保存有符号结果 | word store 接收 u64。负 i64 若作为二补码字节保存，应使用明确的 wrap cast；checked i64→u64 会拒绝负值。 |
| 效果与版本 | checked 整数、shift/cast 和 word 读写须声明相应 trap/read/write 效果；word op 必须声明 v9，不能只借用旧 v6 profile 名称。 |

这些事实来自固定 [opcode 表](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/hepta/hia_opcodes.py)、[VM operation](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/hepta/hia_program_runtime.py)、[hosted native operation](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/hepta/hia_program_native.py)及 schema。这里没有把 opcode 目录本身当成新实现的运行资格。

`select` 选择的值必须已经定义；即使 native lowering 使用条件跳转，也不会撤销此前计算的另一分支值。因此 `r≥54` 必须用 CFG 分支跳过移位，不能先计算 `m>>r` 再 select 零。非有限／域检查也必须在无号计算 1075−s−E 前完成。只有活跃 r 才能构造 `1<<r` 与 `1<<(r−1)`；此范围的常量、mask、m 和加一均无 u64 溢出。

## 原始域与拒绝顺序

原始幅值 bits 的大小顺序支持精确域判定；正零和负零必须按幅值零统一处理，不能简单以 sign bit 拒绝非负字段的 −0。对全部输入先检查非有限、字段域、one-hot/used 关系和消融零列，再单独判定预算 r 字段是否是“有限但超出快域”。否则一个预算域外值可能遮住其他字段的 NaN 或非法标志。

finite-budget-out-of-fast-domain 应与非法输入、原生算术错误分开；它不能伪装成已做完 288 个整数 MAC。新 adapter 的实际费用状态仍须另行定义并核验。若要保证拒绝时整个输出不变，必须先验证完全部字段再提交输出；单个 word store 自身的范围检查不提供整段调用的事务性。

## 现有 binary64 应用能说明什么

已读固定版 [binary64 formatter 生成源](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/tools/generate_hia_agent_binary64_format.py)的入口位分解、非有限拒绝与整数舍入段，以及 [decimal→binary64 生成源](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/tools/generate_hia_agent_binary64.py)的 quotient／tie-even 段。它们证明仓库已有以整数表示 binary64 的应用写法，而不是现成的本任务定点转换函数。

现有 Python formatter adapter 仍为每个 Python float 调用 `struct.pack('<d', value)`，再分配缓冲并进入 native。不能把复用这个 adapter 描述成已经消除了逐元素 pack。新接口若接收既有连续 F64 ndarray 的原始小端字节，还须明确 dtype、endianness、shape/stride、对象生命周期和输入不变性；是否减少耗时要待真实测量。[固定 adapter](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/hepta/hia_agent_binary64_format_native.py)、[Python struct 字节约定](https://docs.python.org/3.12/library/struct.html)。

## 未运行的边界案例建议

以下只用于后继资格设计，没有在本审阅执行：

- r=54、m=2^53−1 应为 0；r=53 的 m=2^52 与 m=2^52+1 分别为 0、1。
- 输入 x=±{0.5,1.5,2.5}·2^−s，覆盖放大后整数舍入的偶数／奇数中点和取负；每个输入中点的两侧各取一个相邻 F64。
- ±0、最小／最大次正规数、最小正规数；零列上的任意非零微小值必须拒绝。
- 1 与其上方相邻 F64：后者虽然可量化回 2^s，原始 [0,1] 域仍须拒绝。1024 的上方相邻 F64 仅对预算字段属于有限域外回退类别。
- 正负 infinity、quiet/signaling NaN 原始位；应先拒绝，不经过指数差或 F64 回退。
- 合法 blind 全零 token 块应接受；confidence/state 全零或两个 1 的 token 块应拒绝；双 used 标志为 1 应拒绝。

这些建议不构成已经通过的测试。新转换器、原生 ABI、整个 actor 路径和费用账本仍各自需要冻结后执行证据；本次仅完成固定源码能力核对及修正稿的数学静态审阅。
