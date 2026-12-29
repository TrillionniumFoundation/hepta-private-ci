# Q13 保存词资格与正式 Core：独立 source-only 审阅

## 结论与身份

**在本次完整源码、保存词绑定及公布 schema 的范围内，没有发现确定的阻断问题。** 本结论允许根代理据其权限决定下一次实际资格；它不是量化资格成功、官方 Core 接受、机器 refinement 或 loaded execution 的证明。

绑定冻结目录 `/workspace/scratch/29c21622cfa1/ndu_text_q13_hia_source_v1`：

| 原件 | 长度 | SHA256 |
|---|---:|---|
| `SOURCE_MANIFEST.json` | 20,020 B | `b039e4988c779493c317dec59a6b41eb959e3f369c22141c0e13ead0a17b6871` |
| `core/text_q13.core.json` | 22,308 B | `50a12b39046c9e5ff4fd4b7b84991bf19e7c6d5317e75c6194f55729537be2ad` |
| `SOURCE_BUNDLE.zip` | 173,048 B | `98e42c3c3c17caf2dda7c5a53f5fa04213ebd7529bef6d4bf8cc595e6e871cd2` |
| `HANDOFF.json` | 4,765 B | `cae3b673cb3d49d05ba45c35403722598d9ae8fa1bd794b7b414d0ad0ed8e7b3` |

独立元数据程序实际 exit 0，0.2500049049995141 秒，stdout 241 B、stderr 0 B，5,829 项检查通过。检查内容是全部 97 个 manifest 成员、完整 98-member ZIP 的原字/SHA/CRC/EOF、49 个保存输入及其当前原位置的逐字等同、9 个 Python AST、保存 schema/静态 SSA，以及 752 个原 F64 输出的来源绑定。这不是 5,829 次数学实验。程序没有导入或调用候选，没有执行量化、Core 解释器、Fraction affine/margin、新模型、codec、HIA、H 或 Git。详细返回和自己的请求/完整两流/进程原件在本目录。

## 实际审阅覆盖

全文语义阅读了四个运行模块 `q13_math.py`、`q13_io.py`、`qualification.py`、`run_once.py`；五个准备模块也全文阅读。完整 Core 的 63 条源指令逐条阅读。阅读了本包协议、理论补充、固定计划、HIA 边界、准备失败说明，以及保存的 Core 语言、scalar-call proof guide、独立 loaded-execution guide、backend/target/compiler/profile/workload 元数据。

对 opcode catalog 核对了本 Core 使用的十类操作、完整类型组/authoring 字段/effect/call 规则。对 export 测试源码只使用已保存原字身份、AST 与显式 exports 见证，不将该测试文件全套测试当作本轮已审或已运行。输入 49 件全部读取核身份；原 reference 的数值返回只做类型、形状、F64 原词和来源链接检查，没有重新求值原构造、原 affine 或其排序。`READ_SCOPE.json` 区分全文语义阅读、静态 schema 阅读和原字核验。

## 1. 原 752 F64 值的来源链

`qualification.admit_inputs` 先核全部 `INPUT_LOCK` 成员，再解释候选词；输入身份失败不会进入类量化。当前 49 件包括原 reference 的 manifest 与全部 38 成员、6 件原正常控制及 4 件已曝光 RAW。独审确认这些副本与锁所列 49 个现存原路径逐字一致。

参数 `T_weight.f64le` 为 48,128 B、`T_bias.f64le` 为 3,008 B，共 6,392 个 binary64 词。八份原 `REF_slot_row.REQUEST` 的每个权重向量与 bias 都逐词匹配这同一数组；每行 feature、每 slot 原 head、beta、position、label 与 before RAW 相符，before/after 的这些固定输入也相同。每份完整 RETURN 及 CHECKS 的 SHA 链成立；完整 `products`、`partial_sums`、`affine`、`scaled`、`output` 的预期形状与浮点类型已检查。

752 个保存输出词按 row/slot/ASCII 绑定到各自原 RETURN，清单保存在独立元数据结果中。这里所绑定的“原输出”是构造 v2 在固定 head、feature、参数词上的保存 F64 reference，不能改称旧完整模型、生成 codec 或新 N7 输出。新资格仍须从这些相同词计算 exact-affine 与 signed residual，并与原 CHECKS 中的 Fraction 记录比较；本次独审没有提前做这一步。旧 `candidate_correct_all_eight` 也没有被代码当作新 Q13 的成功条件。

## 2. 精确舍入及类误差界

`exact_word` 按 binary64 指数/尾数位解码正常数、subnormal 和零，指数 2047 拒绝；negative zero 的原字留在请求中，实数解释为零。这条路没有浮点乘加。

`rne_q13` 先对 `8192*x` 作带正分母的整数 `divmod`，所得 `lo` 为 floor、余数非负。大于半格上舍入；等于半格仅在 `lo` 为奇数时加一。因此负数也执行正确的最近舍入且恰半取偶。该函数具有奇对称性；在每个权重确为 `alpha*s_j`、`s_j` 属于 {-1,0,1} 的前提下，独立舍入权重等于 `s_j*round(alpha)`。代码仍把这个等式保留为实际逐类检查，而不是省略检查。

零权重对应的 feature 在打包前置零，符号规范为正。设 masked feature 为 g，则 `W·g=W·f`，且其 L1 范数不大于原 f。若每一项最近舍入误差不超过 `delta=2^-14`，逐项展开给出

`|Wq·gq-W·g| <= delta*||W||1 + delta*||g||1 + 16*delta^2`。

H 与 bias **分别**舍入，各增加至多 delta。故候选使用的

`B = delta*(||W||1+||f||1+2) + 16*delta^2`

是充分的保守界。`alpha<=4`、16 维及 `||f||1<2` 给 `B<=68*delta+16*delta^2`。前提还包括 beta 精确为 1、同一非零幅值、`|H|<=32`、`|bias|<=4`，均在实际类返回里保留。没有把这些门从八个旧正确预测推断为必过。

令保存 F64 输出为 L，按相同词解释的 exact-affine 为 A，量化后实数为 Q。`epsilon=|L-A|` 是固定这一组词的保存残差，不是机器全图误差估计。由三角不等式得 `|Q-L|<=B+epsilon`。因此 target 对每个竞争类 c 的保存 margin 大于 `B_target+B_c+epsilon_target+epsilon_c` 时，量化 signed margin 严格正。代码对每组全部 93 个竞争类保留该严格门；八组共 744 项。即使量化 argmax 偶然不变，只要充分 margin 门失败，整体仍为失败。

## 3. offset-binary、signed Q26 与六字 ABI

第一至四个 u64 各包含四个 16-bit offset-binary lane：`raw=t+32768`。正号选择 raw，负号选择 `65536-raw`，都可写为 `32768+s*t`。特别是负号且 raw 为零时中间值为 65536；Core 没有把它重新截成 16 位。四 lane 求和减 131072 后就是 signed 四项和的模 `2^64` residue。四次 helper 的和因此得到完整 16 项。

第五字的低 16 位只表示负号。第六字低 16 位保存 unsigned alpha_Q13，其最大值 32768 **不能**解释成 signed16；后续 20 位保存 `(H_Q13+bias_Q13)` 的补码，剩余高位为零。Core 的 `(raw_base xor 524288)-524288` wrap 正确得到 signed20 的 u64 residue。

于是主函数的 wrap 乘加严格对应

`N = alpha_Q13*sum(s_j*feature_Q13_j) + (H_Q13+bias_Q13)*8192`

模 `2^64` 的值。原 feature 的 L1 门及 16 次舍入给 `sum|feature_Q13| < 2*8192+8`；alpha_Q13 不超过 `4*8192`；两个独立有界标量的和不超过 `36*8192`。故可取 `|N|<=44*2^26+2^18<2^32<2^63`。因此按 signed i64 解释返回 residue 后恰为 N，除 `2^26` 才是量化实数。该界没有承诺 i32 安全。

独立 unpack 参考与逐条 Core 参考的运算顺序不同，但定义同一 N。后者保存所有 opcode 输出和五个函数调用输入/返回，不是官方 Core VM。`group_margins` 用有符号 N 比较，而非直接比较可能回绕的 u64；原 F64 与量化预测均保留 first-maximum tie 规则。

## 4. 正式 schema 与尚未获得的 HIA 资格

保存 catalog 支持当前使用的 const、wrap 加减乘、checked 右移、and/xor、compare.ne、select 和 call。`attrs.value`、`attrs.function`、select 参数顺序、SSA 名称/类型、entry 参数、ret 结构均相符。两函数各一个 block，唯一显式 export 为 `text_q13`，helper 不导出；四个 helper 调用构成无环图。所有右移量为已声明且小于 64 的常数。

计数为 37+26=63 条源操作、4 个 call sites；含 call 节点的保守展开 174。与保存 scalar-call proof 的 64 源操作、256 展开操作、2–4 函数、最多六 ABI 参数范围一致。两函数声明 `trap` 是必要的：catalog 把 `int.shr.checked` 标为 trap，call 继承 callee effect。不能因该固定 shift 不会实际触发 trap 就删掉语言要求的 effect。

需分清三层身份：opcode catalog 内容自身的 `de65169b…`、Agent/backend/compiler/profile 共同的 `e2f7a237…`、每份原 artifact 的整文件 SHA。它们的 schema 和作用不同，不是拿一个 SHA 替换另一种身份。独审核对正式 artifact 原字，且保留三份 display 文本比 artifact 多一个 LF 的原区别；没有以 JSON 值相同冒充 byte SHA 相同。

已保存的 scalar-call **proof** guide 允许 pure computation 与 explicit trap；本 Core 静态落在该公布源域。另一份管理员显式 `scalar-call-loaded-execution-v1` 文档要求 empty effects，本 Core 不属于该另一个执行域。冻结包已经明确它没有选用或修改该管理员 profile，因此这不是本次纯资格的源码阻断，也不能写成未来 loaded execution 已通过。服务的实际 Core 归一 SHA、candidate/context、machine/build artifact、独立 `validation_scalar_calls` 回执以及真实执行权限仍全待取得；raw 源 SHA 不能替代 canonical Core SHA。

两份计划 workload 各 376 案，处于保存 schema 的每份 512 案上限内，warmup 0、repetitions 1；expected 为 returned 单个 integer。Python int 写完整 u64 十进制 JSON，同字 base64 和独立十进制字符串映射保全。后续运输只能传原 bytes/base64，不能经 JavaScript Number 重编码；字符串映射也不能替代正式 integer workload。

## 5. 请求、返回、失败前缀与全包门

`Store.invoke` 的顺序为保存完整 REQUEST 并同步、进入函数、保存完整 RETURN 并同步目录/全文读回、再保存并检查 CHECKS。数学函数异常时已发生的舍入返回、packed 结果和 Core trace 由 progress 保存为失败前缀；返回的后验门失败时完整 RETURN 已经在磁盘上。状态默认 FAILED，源后验和 completion checks 全过才置 PASSED。

完整成功路径是 1 次保存输入准入、752 类、8 个全竞争组、2 个 workload，共 763 请求/763 返回。类内为 26,320 舍入返回、130,848 opcode 返回、3,760 函数返回。这些都是同一次有限资格的内部数量，不是新的 HIA 调用或独立实验数。两个 workload 文件只在各自行完整类返回之后写出；下游仍必须以完整最终 receipt 为门，不能消费提前出现的 row0 文件。

外层复制全部 97 成员及 manifest 到新执行目录，核原路径与副本前后身份；child 是唯一 `-I -B` 进程，无重试。child RESULT、完整 science manifest 与所有实际文件集合、正常退出/两流、source-before/after 共同决定初步成功。随后完整 ZIP 每一成员做 SHA、CRC、EOF 和全清单核验，保全失败把最终 `passed` 置 false。最终 receipt 不因 child exit0 就跳过归档门。

失败语义也保留实际限制：硬终止、磁盘故障或 reserve 不足只能保证已经 fsync 的前缀，不能保证尚未写出的返回。源码与协议没有把此类失败写成成功。两次历史 source-preparation 换行身份失败仍原样保留；没有变成一次通过记录。

## 6. 资源边界与待实际观察

child CPU soft/hard 为 60/75 秒，wall 90 秒；parent CPU 20/30 秒，完整 wrapper wall 135 秒，两个进程各 512 MiB AS。fork 前 parent hard 保留 75，child 设定限制后 parent 再降到 30，避免继承 hard 上限不足。CPU 是每进程限制而非 aggregate 75 秒。

科学输出总 64 MiB、单文件 2 MiB、4,096 文件；普通保存预留 1 MiB 失败空间。完整 raw/ZIP 上限各 80 MiB、最多 5,000 件；child stdout/stderr 1 MiB 是成功门，child 文件 OS cap 为 2 MiB。入口要求实际至少 192 MiB 空闲空间。返回大小、fsync 时延、实际 CPU/RSS 与能否在截止前归档仍须实际运行观察，本次没有把静态预算当成实测或自动提高任何门。

## 根可据此采取的下一步

本 peer 不要求改动冻结源。根如决定运行，只能绑定上述 MF/Core 和完整输入、选定满足既定资源的执行环境、使用唯一新输出目录并保存完整正常原件。成功结论必须等此次实际 752 类、744 margin、全部保全和最终 receipt；无论本地纯资格结果如何，都不得据此宣称官方 HIA machine/refinement/loaded execution 已取得，或宣称七个 prospective 视频、完整 owner/codec/NDU 与实际速度收益已得到验证。
