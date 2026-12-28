# HIA 受限多字数值核：固定父源码支持与证明边界

固定父：TrillionniumFoundation/Hepta @ e8e4620c38ddad64a57a8fc54aed027fb85b82b7。
本稿只读这 7 份明确源码；没有 describe、编译、emit、solver、native 或基准调用。

## 1. 可确定的结论

**没有原生 u128/i128 Core 类型，也没有公开的 128 位乘除或 limb 指令。存在用 u64、显式固定循环及借用字节缓冲区构造受限多字运算的现有 emission 路线；其新数学与 native 精确向量资格仍须独立完成。**

hia_opcodes.py 的 WIDTHS 和 hia_program_native.py 的 WIDTHS 都严格枚举 i/u8、16、32、64 与 isize/usize64。不能将 x86 的内部 RDX:RAX 临时值当作 Core 已暴露的 128 位值。unsigned checked multiply 实际 MUL 后检查 RDX=0，故高半非零时 abort；unsigned division 先清 RDX，实际输入仍是单个 64 位分子。

| 层 | 已读真实支持 | 不应继承的结论 |
| --- | --- | --- |
| Core v1–v9 | 闭合 SSA；jump/branch backedge；u64 add/sub/mul/div/rem/shift；带界 word load/store | Core admission 不等于机器 refinement 或循环终止证明 |
| direct Linux x86-64 emitter | u64 checked MUL/DIV、word memory、backedge、内部调用 | 没有原生 u128；没有自动向外取整 |
| borrowed-byte ABI | 1–8 ranges；每项 pointer/length；extent/null/wrap/alias guard；u32 Core 返回包装 | guards 不证明原生 pointer 的分配归属或存活 |
| 固定父 Safe Core v1–v3 | unsigned、最多一 borrow、6 ABI words、16 blocks、64 ops、acyclic | 明确拒绝 loop/recursion；无 checked mul/div/rem/source shift 的完整接口 |

旧 K256 的后继 checked-arithmetic/split-carry 私有 checker 是另一来源。本次只读父源码没有该后继全文；已接受 181 项只覆盖其固定原 subject，不能用于多字核。原 actor 的有限 native 比较同样不是本核资格。

## 2. 精确源码入口

- hia_opcodes.py: WIDTHS/TYPES；算术 opcode 目录。
- hia_program.py: _function_shape 检查闭合 edges 与资源流，entry 禁止入边但明确允许独立 loop header。
- hia_program_native.py: _Function.edge、operation、render；emit_program_machine；compile_program_machine。
- hia_machine_x64.py: Code.mul/div/imul/idiv、shift_cl/shift_imm；这些只是 64 位机器编码原语。
- hia_native_byte_abi.py: normalize_exports 与 emit_wrapper；实际 manifest 为不可变 tuple ((function_name, maximum_extent), ...)，Core function returns=[u32]。
- hia_safe_core.py: _profile / LIMITS / OPERATIONS；明确 acyclic 边界。
- hia_safe_core_x64.py: 独立 final-byte decoder/executor；父 profile 不能凭 producer 支持自动扩大。

重要：native 的 int.shl.checked / int.shr.checked 在这里检查 count < 源位宽；左移后的高位丢弃并不作为数学 overflow 单独检查。因此 limb 算式仍须预先证明移位前范围。不能因 opcode 含 checked 就省去该证明。

## 3. 最小多字路线（设计，未执行）

令 B=2^16，每个 limb 存为 u64 且入口严格验证 0≤a_i,b_i<B。8 limbs 表示 128 位无符号量；所有内存 word 固定 little-endian。不要把文件里未检查的高位悄悄 mask 掉。

乘法采用列卷积，并先保留 16 个输出 limbs，最后仅在全部高 8 limbs 为零时返回低 8。每列至多 8 个乘积；若 carry≤8(B−1)，则列和≤8(B−1)^2+8(B−1)=8B(B−1)<2^35。输出 digit=S & (B−1)，carry=S >>16。以 carry≤8(B−1) 作归纳不变式即维持这一上界。这里 16 位乘积、列和、carry 以及移位均安全落在 u64，甚至 signed64 内。若调用方已验证更紧输入域也仍保留高位 overflow 检查。

除法优先用固定 128 位 restoring long division，避免依赖未验证的 double-width hardware division：按高位到低位处理分子，R←2R+bit；若 R≥D 则 R←R−D 并置当前 quotient bit。循环恰 128 次，比较/减法按 8 个固定 limbs。入口 D>0；本 Riccati 受限域 D<2^90，因此 R<D ⇒ 2R+bit<2^91，8 limbs 足够，不会产生遗漏的第 129 位。若以后放大分母域，需另用第 9 limb 或重新证明；不能沿用此结论。

每轮不变量：已处理的分子前缀 = quotient_prefix·D + R，且 0≤R<D。结束获得精确商余。最后才核 quotient 的接口上限（Riccati ≤2^34、exp ≤2^48，含端点）；超界显式拒绝，不截断。固定 numerator<2^124/exp product<2^86 等约束由具体上游公式及入口门证明，而非外部布尔声明。

向外取整使用精确 q,r：非负 floor=q，ceil=q+1{r≠0}；每次 +1 再检查接口幅度上限。负数以独立符号/幅度记录，floor(−x)=−ceil(x)，ceil(−x)=−floor(x)。denominator=0、非法 limb、高位溢出、最终幅度超界分别保留显式失败；不能用 wrap 或 clamp 代替。

## 4. 建议 ABI 与执行界

可以用一块固定 extent 的 mutbuf 持有不可变输入域、工作区与结果区，从而复用真实 borrowed-byte wrapper；也可用独立 readbuf + mutbuf（emitter 允许，但超出父 Safe Core 单 borrow 的证明范围）。无论哪种，函数首先检查实际 length 恰为冻结布局，并在读取每个值后核 limb 与 domain，所有 offsets/word-access bounds 仍走原 Core gate。

建议先单独冻结 unsigned multiply/divmod/outward-rounding 原语，不一次把全部 Riccati 图塞入 Core。流程可用原 verify_program→emit_program_machine→compile_program_machine，再在有界子进程对固定精确整数向量做比较。只有完成新源、原参数域、实际 machine/ABI 身份与参考端点逐项核对后才可称有限 native 资格；若目标仍要求 all-input final-ELF refinement，还必须另给 loop invariant / compositional primitive proof 或独立有界展开方案，不能悄悄放宽旧 16-block/64-op/acyclic profile。

现有 emitter/byte-wrapper 的 selector 与完整 _implementation_hash 身份门仍须沿已接受的实际入口原样绑定；本次读取的 reference 路径不允许用来默默绕过已选择的实现。

Core 固定迭代次数给算法工作上界，但 direct backend 不自带 VM 步数/heap/调用配额；仍要保留已有外层 H/子进程 wall/memory/CPU caps，以及真实失败前缀。新核的工作量和性能应单独测量，不复用 actor benchmark。

## 5. 本次未做与下一必须绑定项

未读取任何新模型/数据，未运行 Rust/HIA/SMT/native。本次只是现有源级路线成立与旧证明边界定位。

下一份可执行源须绑定 Root 正在确认的 Riccati/Q48 具体输入域、所有 denominator/ceil/overflow guards、固定向量及独立整数参考；保持最小通用 limb 原语、不改共享 backend 或旧 checker。尚未获得新 native 数值通过结论，尚未证明实际性能优势。
