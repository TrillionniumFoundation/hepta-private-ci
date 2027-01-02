# binary64 概率位串到 Q16 的整数核 R0

本候选只构造源码；官方解析、编译、VM、原生调用均为 0。它从给定概率位串计算动作，不认证概率来自哪份 Gaussian 模型、历史、选择 receipt 或业务 owner。

## 精确舍入

设 K=65536，目标 j=RNE(K(2p−1))。K 为偶整数，所以 ties-to-even 满足 RNE(x−K)=RNE(x)−K；令 u=RNE(131072p)，得到 j=u−K。没有执行浮点减法 2p−1，也没有新增一次浮点舍入。

先用 unsigned u64 比较 p_bits≤0x3ff0000000000000。这恰好接受 canonical 非负有限 binary64 的 [0,1]，包含 +0；所有负号位（包括 −0）、NaN、无穷及 >1 都拒绝。encoded exponent E=p_bits>>52。

E≤1004 时，全部次正规、+0 和这些正规数满足 131072p<1/2，故 u=0，严格单位动作拒绝。E=1005 的最小 significand 对应恰好 1/2，仍由后续 ties-even 算得 u=0；不能把 E≤1004 的早拒绝误写为全部端点拒绝。

在 E>1004 且 p≤1 时，M=2^52+fraction，s=1058−E 满足 35≤s≤53，131072p=M/2^s。计算 q=M>>s、r=M−(q<<s)、h=1<<(s−1)。若 r>h，或 r=h 且 q 为奇数，令 up=1，否则为 0。于是 u=q+up 是精确 RNE。仅 0<u<2K 才发布；u=0 或 2K 返回独立单位拒绝码。

有限字宽：2^52≤M<2^53；q<<s≤M；0≤r<2^s≤2^53；h≤2^52；u≤2^17。checked shift 的计数都小于 64，所有被执行的加减均在 u64 内。输出符号/幅值从 u 与 K 比较并先选大/小后相减，避免 unsigned 负差。exact_sign 则比较原 p 与 1/2，量化为零时可与输出 sign 不同。

## 原缓冲合同

Core v9 单 f0(readbuf,mutbuf,mutbuf)→u32，逻辑 80/128/64 B，共同 foreign extent=128 B。保留原 borrowed wrapper 的三 loan 地址/范围/别名审查；不把 extent 当单独 work 上界。Core 先验证三个精确长度、magic/version/Q/K、lambda Q24 word 范围、depth≤4、prefix<2^depth、两个零保留字以及概率域，再算舍入。所有 load 均在长度门之后；最后 publish 才写完整 128 B output 和 64 B work。

正常 Core 返回 128；长度/域错误返回 0xffffffff；单位动作返回 0xfffffffe。所有 Core 拒绝不写三缓冲。原 wrapper 的长度超过共同 extent 或重叠 loan 则由 ABI 拒绝，不可计为进入 Core。输入标签只做格式检查，不赋予选择/采用权限。旧模型、旧 owner 和旧科学资格不转移到此新 profile。

## 图与静态资源

采用已实际资格的 source_builder.py 原字节（Git 1f42885a271f8623b88f4cf8b7534e7eed6757de）。生成 2 函数、11 基本块、204 个源码操作含 terminators；按全部 acyclic 分支组合计算主调用最大 198 个源码操作，包含被调用验证器 58 个。该数是可重算静态上界，当前不冒充官方 runtime tick 实测。没有 buffer.new 或额外 HIA 堆；三个原 loan 共 272 B，外部安全 redzone 另计。

## 穷尽与后继桥接

全部 131072 个半格 p=(2k+1)/2^18，以及各自 binary64 前一格、原格、后一格，共 393216 个确定性记录。半格本身精确可表示，位串由整数 bit_length 归一化构造。第一半格的前邻和 tie、最后半格的 tie 和后邻共四个单位拒绝，不应错误要求全部正例。

加上低指数端点、正规指数端点、非法位串、标签组合、坏 header、长度与真实别名，总冻结调用数 395584。它们是数值覆盖记录而非独立统计样本。新分数参考直接对 signed K(2p−1) 舍入，与内核的正数平移实现分开。

若某个保存的精确 D5 动作距最近舍入边界为 μ，且对齐同一模型、同一历史/预测时点后的 Gaussian d=2p−1 误差严格小于 μ，则动作相同；等价的概率误差条件是严格小于 μ/2。该条件必须来自另一个完整概率误差与同律证据，本转换核不建立它。业务任务采用、完整计算成本、owner checkpoint/receipt 接线仍是独立未闭合事项。
