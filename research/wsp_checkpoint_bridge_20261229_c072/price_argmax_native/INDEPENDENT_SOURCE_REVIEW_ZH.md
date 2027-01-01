# HIA 分组 argmax 数值核：独立源码与冻结用例审查

## 结论及审查身份

对以下冻结版本，没有发现阻止按既定有限资格协议执行的数值语义、状态边界或外部 ABI 问题。本审查没有编译 HIA、加载 native ELF、运行模型或修改实现源码；实际编译、执行与逐项 oracle 比较是否通过，必须另读执行结果。

| 文件 | SHA256 |
|---|---|
| price_group_quality.hepta | c8a51b3145184825f31fae2f42112eafd257d3e73d67a49f0df202b3b948ea87 |
| qualify.py | a1f47e47e404a18df798f99a9e806436325706f532e965f657e23e61f7036734 |
| PROTOCOL.json | 390bd3694943dd3eb5111b255d595490c48cf5027181ba166fc23b9cd3d71815 |
| PROTOCOL_ZH.md | e28edf4acd5127aab05077b5a2f697e6645a611ce007be8f4d2ba4aafa578197 |
| cases.py | 0d242119cf2b92394b4b949c406fe42938358ee6093a216eca080d4506c2931a |
| KNOWN_PRICE_FIXTURE.json | fbe4ec66850f0f4189626328ec0d36828b9daedea196874d65238a6f36d8ad95 |

已完整读取生成器、HIA 源、调用器、fixture 提取器、用例与协议，并逐文件核对协议内的 SHA。还定向读取了既有 HIA assembler 的 exports 解析、Core 的 scalar_entrypoints 与 native emitter 的 wrapper 选择逻辑。源码审查的结论不等于对既有编译器作全输入机器精化证明。

## 执行前发现并已闭合的问题

初稿 HIA 声明九个函数，而调用器要求五个公开入口。既有 Core 在未显式声明 exports 时会把满足 scalar 签名的 helper 也列为入口，因此默认导出集合会与调用器资格门冲突。实现者在冻结前增加显式五入口 exports，最终 SHA 如上；生成器同步修改。没有用一次失败编译来试探，也没有已执行科学结果被覆盖。

独立回读确认：assembler 允许一次、位于函数前的 exports；Core 在存在该声明时精确返回该集合；native wrapper 只为 allowed_exports 中的函数生成公开符号。四个 helper 留在内部，driver 的五入口库存比较与最终源一致。

## ABI 与内存边界

公开入口的参数数分别是 6、5、2、2、2，参数和返回均为 u64。Python 逐项设置 ctypes.c_uint64 的 argtypes/restype，传输层拒绝 bool、负数、非整数及超 u64 输入。请求与结果在观测日志中使用固定十六进制字符串，避免将大于 2^53 的状态经浮点 JSON 数字传输。

每个 u64 打包两个 F32 位模式；first 处理 0..7，finish 处理 8..15。公开 ABI 没有指针、长度驱动的外部缓冲区或外部内存写入，因此不存在由这些数值输入直接指定宿主地址的问题。native 编译器自身的栈、内部调用与 ELF loader 仍属于既有后端假设，不能由“无指针参数”推成整个进程的普遍内存安全证明。

n≤8 时后半段不属于该次 ABI；已传入段内的未使用槽必须为 +0 位模式。协议明确区分了这两者，没有要求内核检查从未传入的数据。Python 用十六进制记录全部实际调用参数，便于复核真实请求。

## 有限 F32 比较与并列

有限性以 32 位宽度与去符号后的 magnitude < 0x7f800000 检查；所有 NaN payload（含 signaling 编码）及正负无穷都不通过。后续比较只操作整数位模式，没有先将非有限数送入浮点算术。

同号正数的 F32 编码顺序与数值顺序一致，同号负数反序；异号正数更大，但 +0 与 −0 被显式排除严格大小关系。只在严格更大时替换 winner，因此相等值、正负零以及跨第 7/8 项边界的并列均保留最早索引。最小次正规数、最大有限值和相邻表示也符合这个编码次序。

first 在有效 n、label 后以第 0 项初始化并顺序验证至最多八项；finish 继承当前 best/winner，并只在 pending=1、n>8 且第一段 winner<8 的合法格式下运行。完成后的再次 finish、短行 finish、pending row 直接加入 group 都会拒绝。

## 状态、计数和移位

row 标签、winner 各有 4 位，n 使用 5 位，足以容纳 n=16；header 掩码包含 tag 与保留位，不能用额外保留位混入有效状态。best 必须有限，winner 与 label 都小于 n。全 1 invalid 与合法 row/group tag 均不同。

group 验证 0≤correct≤seen≤rows≤64、1≤rows、2≤n≤16。add 进一步要求 row 完成、n 相同及 seen<rows。此时 seen+1≤64、correct+hit≤64，两个 7 位计数字段都不会向相邻字段进位。循环各最多八步，lane shift 只有 0 或 32，固定状态移位均小于 64；有效分支内的 checked 算术不会由声明的最大维度导致整数溢出。

decision 只接受完成、rows/n 一致的两组，比较 after>before；等于或下降返回 status 0，格式或阶段错误返回整个 word=2。实际准入必须解析 (word & 255)==1。包含 rows/n 的合法拒绝 word 本身通常非零，故 bool(word) 是错误接口使用；冻结 driver 没有使用这种判断。

这些 tag 和计数仅检查格式，不认证执行历史。合法状态可由调用者自行构造；内核不能认证同一行顺序、同一标签序列、指定模型或真实评估来源。协议及一个预声明 native scope control 都保留此限制。这同样适用于 row state，不能仅凭 best/winner 字段证明该行真实运行过。

## 冻结用例与真实 fixture

本审查只读生成确定性用例流并核对其摘要，未调用 native：

| 类别 | 行数 |
|---|---:|
| n=2..16 的 winner×label 网格 | 1495 |
| 有限 F32 边界有序 pair | 512 |
| first-tie | 90 |
| 非有限有效槽 | 84 |
| 非法 n / label / padding | 4 / 9 / 16 |
| 合计 | 2210 |

另有 48 个分组改善/持平/下降比较；两个完整用例流 SHA 与冻结协议一致。阶段、保留位、过量/遗漏行、n/rows 不匹配、计数上界、host 类型拒绝和合法伪历史控制均在 driver 中实际列出。行用例、group 比较、host 拒绝与原生函数调用是不同计量单位，结果必须分别报告。

真实 fixture 已逐行对回原 CPU RESULT SHA ec60840822dc3e0e762f645cb7ea01419332dd1148bc0cb5b86576511c8678bf 及其原协议/执行回执。选取恰为原顺序的 child 和既定无保护 direct、索引 [0,15,31]，标签两边都是 [3,3,1]；七项 logits 与原记录完全一致，逐值 F32 编码和原 logits 摘要字段也一致。这里的比较基线是 child，不是另一个 historical parent adapter。

这个 fixture 的 0/3→0/3 已知在先，正确行为是拒绝严格分类改善。它是原结果到数值接口的集成重放，不是新的模型观测、盲测、独立 holdout 或重跑 encoder；不能从资格通过宣称模型能力有所提升。

## 资格解释边界

driver 固定 compiler/module/backend/linker 身份，保存 object、最终 ELF、build receipt 和逐次 u64 观测。Python 的角色是无损打包、循环调度、独立参考和证据写入；正常分组中使用的是 native 返回的 row/group 状态，计数与最终严格比较并非由 Python 的预期值替代。

资源是每进程 RLIMIT_AS 512 MiB、CPU 60/70 秒、单 CPU affinity、单文件 16 MiB、180 秒 alarm 与单独 30 秒链接界，不是 cgroup 汇总内存承诺。信号终止等情况可能来不及写 failure.json，因此实际审查还必须保留外层进程终态与 stderr，不能凭缺失失败文件判 PASS。

即便本次有限 native corpus 全通过，也只资格化这个独立数值组件和这些被执行的用例。没有 MCP 路由、可信模型/执行回执接入、稀疏 mask、NDU 目标、artifact 自动 restore 或生产激活。合法伪历史能够通过数值比较的范围控制尤其不能写成认证成功。
