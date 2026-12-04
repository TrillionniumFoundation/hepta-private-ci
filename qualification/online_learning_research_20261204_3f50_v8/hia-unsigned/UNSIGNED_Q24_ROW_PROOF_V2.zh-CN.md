# HIA 无符号子集表达 Q24 行算子的构造性证明

## 结论与资格

**固定 64 维、所有输入和参数绝对值不超过 8·2²⁴ 的原 Q24 仿射行，可以用 64 位无符号环运算精确表达。** 负数以模 2⁶⁴ 的字编码；先完成全部乘积和，再恢复绝对值、作一次无符号除法、恢复符号。这避开当前 self-hosted v9 缺少 signed scalar type 的表达障碍，但没有证明实际 HIA 编译器或机器码已经正确实现它。

本文依据整数代数证明及一次预声明的有限整数核查。没有调用 HIA admission、emit、verify 或原生 runner，没有修改原 Cell caller。旧 emit `1a23fc0978a-e37d-81db` 及只读文档 job `1a2423bcaef-e37d-ad69` 的 UNKNOWN 状态保持原样，没有换 key 替代旧记录。

本目录 `ROW_ABI_DRAFT.json` 是新提案，不是已有 HIA schema、已接入 ABI 或通过审批的执行入口。三个 buffer 参数与文档所述 f0 形状相容，不等于完整语法、资源规则、lowering 和真实 caller 已经相容。

## 1. 等价目标与来源

固定源 `hia-fixed-implementation-reachability-v1/source-113391/codex-rs/hepta-neuron/src/cell_head.rs`，11,487 B，SHA-256 `2d61547d8d36cbb19a4972435c2a2ca4e070f43cf4069d91c249c436a42b26fd`。本文重新读了 evaluate 的绑定检查、逐行整数运算及行后范围门，以及 validate_head_shape 的参数范围门。该文件保留原 4,096 维通用上限；本文不改变它。

特征范围锚点为保留的 `hia-typed-circuit-contract-audit-v1/source/shared_encoder.rs.txt`，SHA-256 `ebefa03fcce093d371896445935a280ffe403d0ed0ed492fd42046f88508cc04`。实际 validate_output 对每个坐标检查 ±8·2²⁴，本文重新读了该部分。当前 worker 的整个 cell_head.rs、shared_encoder.rs 文件身份与这些保留文件不同；因此本证明只声称固定算术语义与下述显式前提，不能说成当前 worker 整包已验证替换。

固定文档 `SELF_HOSTING_SUPPORT.json`，31,336 B，SHA-256 `69202c3ecc52b0783cd3a73335c91d13adb50f1880390193e5278322c0e472ea`，列出 u8/u32/u64/usize/bool、borrowed buffers、unsigned comparisons、select、wrapping add/sub/mul、checked div/rem 等有界支持。文档不能代替未取得的编译器实现正文或实际编译证据。

原 CellHeadV1::evaluate 的可观察顺序是：先查 encoder/generation/cell membership/feature width；按行计算，每行立即检查输出范围；所有行结束后检查 uncertainty 非负，再产生动作、value、uncertainty、abstain 和摘要。替换纯算术不能提前放行这些检查，也不能把每行错误延迟到所有行完成以后。

## 2. 整数域和严格上界

定义 Q=2²⁴=16,777,216，M=8Q=134,217,728，d=64。权重 wᵢ、特征 xᵢ、偏置 b 均为整数，绝对值≤M。原算子的分子及输出为

\[
N=bQ+\sum_{i=1}^{64}w_i x_i,
\qquad s=\operatorname{trunc}_0(N/Q).
\]

trunc₀ 表示向零截断。偏置已采用 Q24 编码，必须先乘 Q 才与乘积处于相同尺度；不能直接把 b 加在未缩放乘积上。

对每个前缀 j∈{0,…,64}，有

\[
|N_j|\le |b|Q+\sum_{i=1}^j |w_i x_i|
\le(8+64j)Q^2
\le4104Q^2
=1,155,173,304,420,532,224<2^{61}<2^{63}.
\]

所以原 i128 checked multiply/add 在这个域内不会溢出。Q 正且非零，除后绝对值最多 68,853,694,464，亦可表示为 i64。这是整数表示上界，远大于原 ±M 输出门：合法参数仍可能产生被原 caller 拒绝的输出，该拒绝必须保持。

同一粗界在 d=511 时为 9,207,609,438,158,979,072，小于 2⁶³；d=512 时为 9,225,623,836,668,461,056，大于 2⁶³。这说明本单字唯一有符号代表证明不能直接推广到全部 4,096 维输入，并非证明更宽的无符号多字实现不可能。运行提案仍只接受 d=64，没有据此扩到 511。

## 3. 模环构造与等价证明

令 U=2⁶⁴，E(z)=z mod U，取值为 0,…,U−1。u64 wrap 加减乘是环 Z/U Z 的运算，故

\[
E(a)+_{wrap}E(b)=E(a+b),\quad
E(a)\times_{wrap}E(b)=E(ab).
\]

从 A₀=E(b)×wrap Q 开始，依次作

\[
A_j=A_{j-1}+_{wrap}\big(E(w_j)\times_{wrap}E(x_j)\big),
\]

归纳得 Aⱼ=E(Nⱼ)。编码负数的无符号乘积可能大于 u64 表示范围，这正是需要 wrap 的地方；不能换成 int.mul.checked 并将其失败误判为原 i128 溢出。

由 |N|<2⁶³，A₆₄ 的有符号解释唯一：A₆₄<2⁶³ 时 N=A₆₄；否则 N=A₆₄−U。用无符号比较选择

\[
m=\begin{cases}A_{64},&A_{64}<2^{63},\\0-_{wrap}A_{64},&A_{64}\ge2^{63},\end{cases}
\]

即得 m=|N|。再令 q=m div Q，并令

\[
R=\begin{cases}q,&A_{64}<2^{63},\\0-_{wrap}q,&A_{64}\ge2^{63},\end{cases}
\]

有 decodeᵢ₆₄(R)=trunc₀(N/Q)=s。负的非整除值向零而非负无穷取整；|N|<Q 时正负输入都返回整数零。

取绝对值须采用 int.sub.wrap(0,word)。当前 unsigned int.neg.checked 只对零有不溢出结果，不能充当有符号取负。直接对负数模编码作 unsigned division 也会得到错误的商。

必须全部求和后只除一次。例如两个乘积各为 Q/2，原总和除 Q 得 1；每个乘积先截断则得 0+0。负数情形同理。本文证明原顺序构造；任何融合或重排仍需完整 caller 级审查。

## 4. 输入编码和拒绝边界

每个有符号整数采用 8 字节 little-endian two's-complement 字编码。这是新内核边界提案，不改原 head/action digest 的 big-endian canonical 编码；caller 要显式打包和解包，不能直接 reinterpret 现有 wire。

对 word∈[0,U)，用 word<2⁶³ ? word : 0−wrap word 得 magnitude，要求 magnitude≤M。word=2⁶³ 代表 i64 最小值，所得 magnitude=2⁶³，因而拒绝，不会误认为合法小负数。

合同先验证精确 input/output extent 及全部 129 个 word 的幅度，再发布输出。类型、存活期及无别名要求须由实际 caller/runtime 和 HIA checker 满足；caller 必须保证整个调用期间 input 无并发修改，不能在范围验证后换入另一组数。整数范围检查不能证明有效地址。

有限 Python 核查额外含等于 2⁶⁴ 的伪 word，用来检查 emulator 的 pre-wire 表示门；它不能由合法 8 字节 wire 表示，不是实际 HIA parser 拒绝证据。

## 5. 三缓冲区 ABI 草案

| 对象 | 提案 | 待核实边界 |
|---|---|---|
| entry | f0(readbuf input, mutbuf output, mutbuf workspace)→u32 | 真实 grammar、资源转移和 emitted ABI 未验证 |
| input | 精确 1,032 B；bias 0..7；64 个 weight 在 8..519；64 个 feature 在 520..1031 | caller 先通过原授权、binding、membership、generation、shape 门 |
| output | 精确 8 B，成功写 signed raw score 的模 2⁶⁴ 小端表示 | caller 解码 i64，立即执行该行 ±M 范围门 |
| workspace | caller 提供存活、私有、不重叠的 mutable allocation；草案算法不读写内容 | 零读取不等于零 runtime/RSS；最小 extent 需核实际 ABI |
| Core return | 提案 0=完整结果，1=extent 不符，2=输入幅度不符 | 文档 seed profile 的高 32 位 ABI status 与 Core u32 分开；successor 返回 zero-extended Core u32，新内核 decoding 尚待核实 |

固定 self-hosted compiler 的 f0 另有成功返回 emitted image byte count 的程序合同，编译 workspace 要求 1 MiB。那是编译器程序的合同，不能照搬为此内核返回语义或 scratch 成本。

raw score 超出 ±M 时，内核仍可返回完整 8 字节算术结果，由原 caller 按原顺序返回 OutputRangeViolation。这与无效输入在写 output 前拒绝不同。

仅对已定义且写 output 前确定的输入拒绝承诺 output 不变。中断、机器错误、执行状态丢失和中途退出不能由此推出原子回滚。caller 必须得到完整、已对账成功状态才发布到 head output；未知执行不能伪装成 ArithmeticOverflow 触发普通重试。

## 6. Caller、租约和失败时序

固定 Rust head 的算术是进程内纯函数，原外部 indeterminate fence 属于 encoder driver。引入机器内核后新增加载、调用、执行状态及资源租约生命周期；原 fence 不会自动覆盖它。

真实接线须定义独立 typed attempt：固定实际 artifact bytes/entry/profile、输入绑定和运行资源，确认可对账的原调用身份，持有原 current-use lease 到实际执行结束及最后一行完成。超时或 ACK 丢失若不能确认停止，须保留 Unknown 并完成对账或 quiescence 证明，再决定释放、重试或采用。数值相等不授予执行权限。

原行顺序仍是 action rows、value、uncertainty；第一条越界行立刻结束；最后 uncertainty 非负及 abstain 比较不移动。逐行调用、融合调用和网络远程调用具有不同失败边界，不能仅凭最终整数相同就视为相同实现。

## 7. 已执行的有限核查

计划 PLAN.json，3,770 B，SHA-256 `09510645afb125aff5dd47b6e2e0a7f4efce67e9e70d6ff7de5cbc3a5e293449`；脚本 check_unsigned_row.py SHA-256 `7bce4eee59269af117557022521095b631783e0d6a0b6bb5087b24e38f71724c`。仅一次 Python 标准库整数 emulation，记录耗时 0.0015068559951032512 秒。

RESULT.json，39,057 B，SHA-256 `7479b5add6ab3bcd059008141f46d6603443cf9e967a334d7a2e230a7b0506aa`，含 16 合法行、6 拒绝输入。每个合法行比较独立任意精度参考与 u64 wrap 模拟的 numerator 编码、signed score、8 字节及原行门；六拒绝输入保持 sentinel 不变。

| Case | 精确结论 |
|---|---|
| 最大正/负 numerator | raw score ±68,853,694,464；均被原输出门拒绝 |
| 交替极值抵消 / 先正后负抵消 | 0 / Q |
| N=−(Q+1) | −1，向零截断 |
| N=±(Q−1) | 均为 0 |
| 两个正/负半 Q 乘积 | +1 / −1，不能逐项截断 |
| raw score=±(M+1) | 算术一致，caller gate 拒绝 |
| M+1、−M−1、i64 最小值输入 | 写 output 前拒绝 |

有限 case 支持实现草图检查；覆盖全部合法输入的是第 2–3 节代数证明。Python 时间不是 HIA 速度或 Rust/BP 对照，不能报告加速比。

## 8. 成本和融合

单行最小数学工作是 64 个 feature×weight 乘积、64 加法、bias 缩放、一次最终除法，另有范围验证、编码、资源检查和调用。真实 lowering 可能产生 spill、逐字节 load/store、bounds 检查及分支；不能把数学运算数直接换成 CPU cycles、RSS 或端到端 latency。

若 head 有 r=action_width+2 行，原上限 r≤18。逐行 wire 重复打包输入为 1,032r B。未来另设计融合 profile，只放一次 512 B 特征，加每行 512 B 权重及 8 B bias，则为 512+520r B；r=18 时从 18,576 B 到 9,872 B。尚未计 header、binding、alignment、复制次数和输出；这是字节计数，不是现有融合能力或实测节省。

融合内核必须在计算第 j+1 行前执行第 j 行原范围门，否则后行错误/耗时会改变第一个可观察失败。shared feature、同机 Cell 调度和跨机 Cell 各有租约、当前性、通信延迟问题；固定文档 profitability_passes=[] 不会自动生成这项优化。

只有编译、证明、加载成本在真实复用次数上摊销后，再加打包、校验、调用全成本，仍低于原 Rust，才可报告时间优势。须同输入、source/profile、结果及拒绝语义、资源限额作原生比较，并保留失败和未知成本。

## 9. 对训练与 Neural Circuit 的作用

此构造解决一个具体表达疑问：unsigned subset 不必然阻止有限 signed Q24 行。它可以成为跨 Cell 的确定算子合同候选，明确 profile、幅度、精度、资源和 byte identity。

它没有创造训练信号，没有扩大固定 encoder 保存的信息，没有学习新 feature，也没有将闭式行拟合推广到任意深网。是否避免 BP、怎样生长连接、怎样评估泛化及分配 PoUW 仍取决于训练/验收协议。加速前向行与减少达到同质量所需的总训练时间需分别证明。

后续真实资格要求：取得正式 source locator 及完整 grammar/实现；编写实际三-buffer程序；在已授权运行边界完成编译、可重现 artifact 和行为/refinement 验证；接回真实 caller 行顺序及 indeterminate fence；用完整成本比较。旧 UNKNOWN 只按原身份对账，不能以新程序、新 nonce 或新的成功结果覆盖。

## 证据索引

- 本目录 PLAN.json、check_unsigned_row.py、RESULT.json、ROW_ABI_DRAFT.json。
- 相邻固定文档 ROOT_DOCUMENT_REVIEW.json，SHA-256 `43d6d61b1bdfb11c1ce9ba4c34f42cb2f37e3d88b90d66552992817a753efd2e`。
- 全部公式为本次从实际行语义自行展开；无外部论文复现、无新增原生项目资格。
