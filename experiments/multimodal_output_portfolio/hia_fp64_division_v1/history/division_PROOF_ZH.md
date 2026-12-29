# 研究 FP64 除法：源码与有界正确性论证

状态：SOURCE_ONLY。未调用 compiler、reference、native、模型或 H。本文的 native 论证以 ISA 语义和原有限合法机器状态为前件；它不等于新 artifact 的机器精化证明或已执行资格。

## 1. 目标与独立研究版本

选除法是因为它直接出现在原 implicit step 的 bracket `rhs/(A±C)`、Newton `r/H′` 和七个 envelope numerator/H′ 中。本次只增加一个原语 `f64.bits.div.rne : (u64,u64) -> u64`。数值由新研究快照的 direct emitter 发出 SSE2 DIVSD；没有把 C、Python 或 libm 运算作为 HIA 实现。

新增 Core schema `hepta.hia.program.fp64_words_research.v2`，profile `closed-ssa-fp64-word-div-rne-sse2-research-v2`。它在原 v1 研究 grammar 后添加一个版本门。官方 v1–v9 与旧研究 v1 的 feature/opcode 准入不变，均拒绝 div。LATEST_CORE_SCHEMA 和现行官方 catalog 不改。旧三叶的完整包和任何实际结果不变。

两种入口服务于同一原语：纯 scalar raw-word 入口用于检查全部 binary64 类别；16 B/8 B 的 checked borrowed-byte 入口用于 NDU 的有限 numerator、正有限 denominator。前者返回原始 u64 结果，后者返回高32 ABI/低32 Core 状态并在成功时写一个结果 word。

## 2. 完整 raw-word 语义

令 RN 为 binary64、nearest ties-to-even、gradual underflow。NaN 结果全部规范化为 `0x7ff8000000000000`；不保留 payload 或 NaN sign。

| 输入类别 | raw 结果 |
|---|---|
| 任一 qNaN/sNaN；0/0；Inf/Inf | canonical qNaN |
| 有限非零数除以 ±0；Inf 除以有限数（含零） | 符号异或后的 Inf |
| 有限数除以 Inf；零除以有限非零数 | 符号异或后的零 |
| 有限非零数除以有限非零数 | 精确商的一次 RN，含渐进 subnormal 与 overflow |

该 raw 原语允许返回 Inf/NaN。这不是 checked NDU 入口的成功范围。原始异常 flags 不作为额外输出，整个 caller MXCSR 在正常返回时恢复。

## 3. direct 编码与浮点环境

原 helper 已将 RAX、RCX 的 raw words 装入 XMM0、XMM1。新增操作只把 scalar 指令字节选为 `F2 0F 5E C1`，即 legacy SSE2 DIVSD XMM0,XMM1。旧 add/mul/widen 对应字节保持不变。

顺序沿原 helper：STMXCSR 保存原32位；在独立32 B scratch 中写 `0x1f80` 并 LDMXCSR；MOVQ 装 word；DIVSD；LDMXCSR 恢复完整原值；MOVQ 取结果。`0x1f80` 将六种异常 mask 置1，rounding=nearest-even，FTZ=DAZ=0。原 lowerer 随后仅用整数位运算规范化 NaN。没有 reciprocal approximation、FMA、扩展精度暂存或编译器浮点重关联。

函数构造器原 `self.temporary = self.allocate(4)` 保留32 B，与SSA/edge/call/result槽及 saved ABI 寄存器槽不重叠；helper只使用保存位置和其+8位置。XMM0/XMM1/RAX/RCX/R11 均按原 SysV 临时寄存器约定使用。borrowed-buffer wrapper、参数搬移、frame limit、所有原内存保护和 effect 检查均无变。

前件仍是已启用 SSE2 的 Linux x86_64 LP64、合法栈/代码映射、原正常同步调用，以及未被并发修改的 caller buffers。硬件 fault、异步中止或信号异常路径不承诺完整恢复/返回；未来 owner 必须保留 durable intent 和已观察前缀。全 MXCSR 的 RNE/flags/FTZ/DAZ 恢复需要实际原生检查，不能由本源码自动升级为已通过。

ISA依据见 PRIMARY_SOURCES.json：Intel SDM Volume 2 DIVSD 的 SSE2 编码与 operand 次序；Volume 1 §4.8.4 的 nearest-even 和 MXCSR RC；§11.6.4 的初始化位型。这里使用架构前件，不宣称已证明芯片微码实现。

## 4. 有界独立整数参考

有限非零值的绝对值精确表示为 `n·2^ea` 和 `d·2^eb`，其中 `1≤n,d≤2^53−1`，`ea,eb∈[-1074,971]`，故 `e=ea−eb∈[-2045,2045]`。符号另由 xor 保存。

初值 `k=bitlen(n)−bitlen(d)`。用整数移位比较 `n/d` 与 `2^k`，必要时只减1，得到 `k=floor(log2(n/d))∈[-53,52]`；于是 `L=k+e` 为精确商的 leading exponent。

取格点 `q=max(L−52,−1074)`。将精确商除以 `2^q`，仅通过左右移构造正整数 `N,D`，再作 `N=tD+r, 0≤r<D`。若 `2r>D`，或 `2r=D` 且 t 为奇数，则 t 加1；否则保留 t。这正是最近格点、半格取偶。它同时处理 normal 格点和统一间隔 `2^-1074` 的 subnormal 格点。

舍入值为0时保原商符号。否则 `E=bitlen(t)−1+q`。若 E>1023，返回带符号 Inf；若 E<−1022，则 q=−1074 且 `0<t<2^52`，直接编码 subnormal。其余情况下 significand 在 `[2^52,2^53]`，只有恰为 `2^53` 的单次进位需要右移1，已计算的 E 保持不变。subnormal→normal 接缝的 t=2^52 由同一路径覆盖。最大有限数与 Inf 之间的 half-way 也由同一 ties-even/overflow 规则处理。

保守整数界：L∈[-2098,2097]，q∈[-1074,2045]，所以移位绝对值≤4090；两个 scaled 整数至多4143位，`2r` 至多4144位。代码设 shift≤4096、整数≤8192位、调用≤256、显式步骤≤8192。没有不定长数值搜索或收敛迭代。该计数是显式参考操作，不冒充 Python VM 微操作或物理耗时上界。

源码入口 `run_fixed_menu(menu,publish)` 在每次 raw/checked 计算前记录 started，在返回后记录完整整数审计；异常保留已完成行、开始位和计数。48固定 raw pairs 加28个已准入 checked division，共76次 oracle；其余20 checked rows 在输入/分母门拒绝。48条 expected words 是冻结设计值，当前未执行验证。

## 5. 正有限分母的普通失败合同

checked leaf 的优先顺序固定为：ABI → exact16/8B lengths → 两输入 finite → denominator sign=0 且word非0 → 一次 div → quotient finite → 单次 store。

- Core1：shape错误；无输入load。
- Core2：任一输入 exponent 全1；不执行浮点除法。
- Core4：finite denominator≤0，包括两种零；不执行浮点除法。
- Core3：有限输入除法的 RN 结果非有限；不写输出。
- Core0：结果有限，允许 signed zero 和 subnormal，写8 B。

全部 ordinary 拒绝边都早于唯一 store。checked 入口的返回必须保存为完整 u64，不能丢高32 ABI状态。只给正 denominator 并没有缩小 raw opcode 的全部输入域；这是 NDU caller 的显式附加合同。

`1/s` 对正有限 s 的数学逆值不是所有真实 denominator/law 的认证；真实 H′、其 profile/witness/tape、单位与费用来源仍由原 owner 绑定。数学上 A−C>0 不能代替实际 rounded denominator>0 的门。

## 6. 接入原 NDU 算序

保持原 residual 接受门：先计算 residual；如果已接受则零 slope、零 division。仅未接受时才计算/检查 slope，再以 numerator=r、denominator=s 调一次 direct division。随后原 bracket/stagnation/64步限制和原减法、回退规则继续独立执行。

禁止将 RN(r/s) 换成 RN(r·RN(1/s))。例如 r=5,s=3，直接商位型为 `3ffaaaaaaaaaaaab`；RN(1/3) 乘5的独立RN位型为 `3ffaaaaaaaaaaaaa`。这可由 `RN(1/3)=(2^54−1)/(3·2^54)` 及精确格点距离比较得到，不能用实数恒等式消去一次舍入。

原七个 numerator 的 fsum、完整 covariance 项、law/clock/fee导数全部保留。只将每个实际最终 `/H′` 接到同一次division语义，不凭相同分母合并、重排或预乘倒数。七输入seed后续 scale7 也保持原乘法顺序。除法给的是最近舍入点值，不是 outward interval 或全局最优证书。

源码成功也尚未闭合 sqrt/hypot、稳定 expm1/log1p/tanh/logcosh、原 fsum/平方实现、隐式根误差、共同参数总梯度或完整模型训练。本增量不改任何费用、时钟或协方差定义。
