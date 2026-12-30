# HIA PRICE 分组 argmax：冻结执行协议

## 范围与执行状态

本协议为一个独立数值组件：对 1–64 行、每行相同 2–16 个连续有效候选的有限 FP32 logits 计算首个最大值，累计正确数，并判断候选正确数是否严格大于基线。这里的 n 表示连续有效候选数；不支持任意稀疏 mask。唯一真实 fixture 的七个候选均声明为有效，原序无需语义逆置换。

本协议冻结时尚未编译或执行该 HIA 源。实际通过/失败、object/ELF 身份、真实调用计数只能取自之后保存的资格回执。Python 只负责 FP32 无损打包、有界调用调度、独立数值 oracle 和证据写入；argmax、正确数累计及严格改善判定全部调用实际 HIA 机器码。这个组件不包含模型前向、MCP 路由、可信外部评估回执接入或 artifact 自动恢复。

## 外部 ABI

所有参数和返回值为 u64；SysV AMD64 scalar ABI；无指针参数、外部缓冲区、堆对象或文件访问。显式 exports 仅包含下列五个函数：

| 函数 | 参数 | 返回 |
|---|---|---|
| price_row_first | n, label, p0, p1, p2, p3 | row state 或全 1 的 invalid |
| price_row_finish | row state, p4, p5, p6, p7 | 已完成 row state 或 invalid |
| price_group_begin | rows, n | 空 group state 或 invalid |
| price_group_add | group state, 已完成 row state | 更新 group state 或 invalid |
| price_quality_decide | 基线 group state, 候选 group state | packed decision；无效时精确为 2 |

每个 packed word 的低 32 位为前一项原始 FP32 位模式，高 32 位为后一项。例如 p0 的 bits 0–31 为候选 0，bits 32–63 为候选 1。first 处理索引 0–7，finish 处理索引 8–15；每段恰好最多八项有界迭代。

n≤8 时 first 返回已完成状态，不调用 finish；n>8 时必须保留 pending 并恰好调用一次 finish。finish 拒绝已完成状态；group_add 拒绝 pending。每个已传入 packed 段中，索引≥n 的未使用槽必须是全零位模式（+0）；未使用的 -0、非零或非有限位模式都拒绝。n≤8 时未传入的后半段不属于该次 ABI 请求。

有效 logits 包括正负零、次正规数及最大有限正负 FP32；所有 NaN（包括 signaling 位模式）和 ±Inf 拒绝。标签必须是整数，0≤label<n。Python 的传输层另外拒绝 bool、负数、非整数和超过 u64 的值；这类拒绝不计为 native 调用。

## 精确状态布局

### Row state

| bits | 内容 |
|---|---|
| 0–31 | 当前最佳 FP32 的原始位模式 |
| 32–35 | 当前首个最大值的全局索引 winner |
| 36–39 | label |
| 40–44 | n，2–16 |
| 45 | pending：1 表示需要后半段，0 表示完成 |
| 46–47 | 保留，必须为 0 |
| 48–63 | 格式 tag 0x5257 |

额外不变量：winner<n、label<n、best 为有限 FP32；pending=1 时 n>8 且 winner<8。tag 只标识格式，不认证执行历史。全 1（0xffffffffffffffff）是 invalid，不是有效状态。

### Group state

| bits | 内容 |
|---|---|
| 0–6 | seen |
| 7–13 | correct |
| 14–20 | rows，1–64 |
| 21–25 | n，2–16 |
| 26–47 | 保留，必须为 0 |
| 48–63 | 格式 tag 0x4752 |

始终要求 0≤correct≤seen≤rows≤64。begin 产生 seen=correct=0。add 仅接收同一 n 的完成 row，且原 seen<rows，然后增加 seen 和由 winner==label 得到的 0/1 正确数。invalid 输入传播成 invalid。完成后再 add 拒绝。

### Decision word

只有两组都有效、各自 seen==rows、双方 rows 和 n 相同时才做改善比较：

- bits 0–7：status，0=拒绝（没有严格改善），1=通过。
- bits 8–15：基线正确数。
- bits 16–23：候选正确数。
- bits 24–31：共同 rows。
- bits 32–39：共同 n。
- bits 40–63：0。

不完整、格式无效或 rows/n 不一致时，整个返回 word 精确等于 2，表示 invalid；不返回伪计数。**准入只能用 `(word & 255) == 1`。不能用 `bool(word)`，也不能用整个 word 是否等于 1。** 一个拒绝 word 因含有 rows/n，通常也是非零；invalid=2 也不是通过。

## 数值语义与有界性

FP32 位模式先检查宽度和有限性。对有限数，同号正数按无符号位模式正序比较，同号负数反序比较，异号的正数大于负数；先排除 +0 与 -0 的严格大小关系。只在新值严格更大时更换 winner，所以相等值保持最早索引，跨第 7/8 项边界也如此。

顺序 argmax 不变量是：每处理一项，保存已处理有效前缀中的首个数值最大值。first 的前缀最多八项，finish 从已验证状态继续处理最多八项。HIA 不做 FP32 加乘、量化或舍入，只比较已有位模式；其语义不是 Python 浮点比较的替代输出。

所有循环索引限制在 0–8 或 8–16，lane shift 只有 0 或 32。状态移位均小于 64。group 在 seen<rows≤64 和 correct≤seen 下递增，两个 7-bit 计数不会向相邻字段进位。decision 各计数≤64、n≤16，移位后的字段互不重叠。这是源码层面的整数/终止论证；本协议没有申请或声称独立机器码全输入精化证明。

## 外层必须保证的关联

合法格式的 state 可以被调用者直接构造。内核不能仅凭 tag、阶段和计数认证“确实执行了那些历史行”，也不能认证基线/候选的 label 序列相同、行身份相同或来自指定模型。伪造一个语法有效的完成 group 可以通过数值门；协议预声明一个真实 native scope control 显示此边界，不把它算模型质量证据。

外层仍须绑定模型/工件完整 SHA、实际执行来源、同一批次行顺序/标签、mask、dtype 和评估协议。已声明 source SHA 与模型结果的文件关联不会自动成为 native 工件的认证链。稀疏候选 mask、NDU/收益目标、统计置信界、独立 holdout 和生产指针均不属于这个组件。

## 冻结资格用例

确定性 corpus 由 cases.py 提供，完整顺序和原始 u32 输入流 SHA 在 PROTOCOL.json 中固定；没有随机重选。

- n=2..16 的每个 winner × 每个 label，共 sum(n²)=1,495 个定向行组合。行数不是 native ABI 调用数；n>8 会调用两个 row 函数。
- 16 个有限 FP32 边界值的全部有序 pair 与两种 label，512 行，包含最大/最小正规数、次正规数、正负零及 1 附近相邻值。
- 90 个显式首项 tie 行，包含跨半段 tie 和正负零。
- 定位在前/中/末的 NaN/±Inf，以及非法 n、label、非规范 padding。
- rows=1/3/64，n=2/7/16，对正确数相等、增加、减少和边界进行 48 个分组比较；同一比较的 label 序列固定全 0，改变 logits 的 winner 来改变正确数。
- 完成阶段、重复 finish、遗漏后半段、保留位、标签/索引、seen/rows/correct、少行/多行、组间 n/rows 不匹配的定向控制。
- 一个合法但人为构造的完成 group 对，明确展示这个数值 API 不认证历史。
- 唯一真实 fixture 为原完整 CPU 结果 ec60840822dc3e0e762f645cb7ea01419332dd1148bc0cb5b86576511c8678bf 中原序 child 与既定 unprotected direct 的索引 0/15/31、3×7 logits。JSON 值必须有限且可逐值、包括零符号地无损 round-trip 为原 FP32 位模式。已知 0/3→0/3，native 判门必须拒绝；这是旧结果集成重放，不是新模型评估、盲测或收益证据。

总测试类别、原生函数调用数和每项原始 u64 请求/结果分别记录，不能把 Python oracle、host 类型拒绝、后端编译或旧模型执行数混为新的 HIA 调用。

## 后端、资源与写入

使用既有审阅过的 Hepta HIA direct Linux x86-64 emitter。Python 承载前端/后端，GNU ld 仅链接其直接生成的 ELF object；没有 Rust/C 算法替代、LLVM 或外部汇编器。模块 SHA、整体 backend implementation SHA 和 linker SHA 固定于 PROTOCOL.json。生成 object、最终 ELF、build receipt、完整观测流和资格结果均写入一个全新的输出目录。

执行限额为单 CPU affinity、nice +10、进程 RLIMIT_CPU 60/70 秒、RLIMIT_AS 512 MiB、单文件 RLIMIT_FSIZE 16 MiB、180 秒 alarm，链接另有 30 秒界。RLIMIT_AS 是每进程地址空间限额，子进程继承，不宣称这是 cgroup 汇总内存上限；记录实际本进程 max RSS。源码、原 fixture 与原结果不覆盖；失败保留原输出，不能隐藏后重写同名 PASS。不得自动启动第二次科学资格。

本次不修改 Runtime CI commit 0d1ca654，不重跑旧 60,250 例、既有模型、拟合或原训练作业，不写生产状态。
