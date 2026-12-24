# f8 三调用组合 A–C：独立限定静态审阅

## 结论与范围

已全文审阅冻结 A–C 的 14 件、72880 字节，核对三个 batch 清单；结合此前已审的 11 个调用、内存、f7 核心依赖，25 路径共 170376 字节初末完整内容、大小、SHA 均相同。本范围未发现确定源码阻断。所有读取是独立文件快照；没有执行 binding、解码器、import、AST、Z3、HIA、Native、H 进程或 Git。

本包不是最终可执行资格入口：f7 实际 metadata pins 仍为 null，资格入口、外层读写与 H 请求尚未在 A–C 中完成。未把这些空值当真实通过，未核收 f7 实际 25 个输出。结论不扩大为 f8 已经运行、硬件 ISA 或公共 lowering_refinement 已证明。

源根 /home/qian-qi/.cache/ndu-affine-f8-caller-checker-source-282018167c22-v1。三个 batch manifest：
- BATCH_A_MANIFEST.json：704 B / fbe907c031b5953a31873037d88f7f8f490cee59e22fc0170434f0e6e72f3050。
- BATCH_B_MANIFEST.json：615 B / c8bb88ffbeb3190a363073049bb618b64b6b1ea2fd496c8f8d7cd76beb5365a8。
- BATCH_C_MANIFEST.json：665 B / c899c7b1f6b3d629a71123b6239ac776a7bbd4e3e0b2327296350f869c2b8889。

## 1. 完整目标与三个窗口

binding 固定同一完整 image 35798 B 及 f8 的 [16276,19473) 3197 B、完整 Core 源 SHA、12 块/40 操作、92 个首次出现 SSA 名与 2064 B frame。三调用按源 block、callee、参数顺序、输出名和完整机器窗口逐条对应；不是仅匹配 E8 或源行号。

f6 窗口为 61 B/9 条、两参数；两个 f7 窗口各 75 B/11 条、三参数。原 decode_call_window 的实际门是长度不超过 75 B、指令不超过 11，而不是必须等于 75/11，因此 f6 不存在此前 f13 的 89 B 被误拒问题。旧 decoder 和 profile 未放宽。

新完整解码器固定三个绝对目标、全部分支集合、三个 RET、四个 UD2 和 495 条指令。逐指令起点的 DAG 检查拒绝中间字节目标、环和逃逸；Core 独立检查全部结构可达块，不能靠忽略未走分支取得通过。局部预算耗尽仍失败，不当作不可能路径。

## 2. Core、机器与 bool.and

两个解释图独立获得实际参数：Core 从 SSA 环境取参数，机器从已经验证的 frame scratch 槽读取；同名 callee 的 abort/return UF 在同一 Theory 中共享，参数不同仍为各自应用。这样不允许两侧分别选择不一致函数，但也没有用 UF 断言 f6/f7 的数值性质。

Core 的整数 wrap、checked shift、unsigned compare 沿原语义；bool.and 作用于已规范化的 bool 字，位与保持 0/1 含义。机器继续保留 CL count mask、零位移时旧 flags、SETcc/MOVZX 和 UD2；没有用浮点宿主运算替代原 u64 指令。

完整 coverage 是独立义务。callee abort 进入终态，正常分支加 Not(abort) 后才能续行；返回字和外部可观察八字节内存另行比较。当前仅审义务的构造，没有宣称 solver 已返回预期结果。

## 3. 栈、返回字与 child-private 投影

令 f8 入口 SP=S，prologue 后 RBP=S−8，分配后 SP=S−2072，E8 压入 continuation 后 child SP=S−2080。f6 的 4096 B 子私有上界到 S−6176；f7 连同嵌套 f6 的 8192 B 上界到 S−10272；12288 B combined span 足够覆盖这两种情况。

每次调用独立核 RBP/SP、参数表与结果表位置及 SysV 对齐，压入 codebase+实际 continuation，读取实际 16 B 步长槽，写八字节结果 scratch，再核返回地址和恢复的 SP。callee-saved 保持，允许的 volatile 寄存器与 CF/ZF 各次 fresh 任意变化；caller 不能依赖未承诺的寄存器值。

child-private 并未逐字保持。实现把该区投影掉，依赖的两个门是：普通 caller frame-register 写仅入口 [1,4]，LEAVE 后紧接 RET；原内存模型禁止返回后的 caller 读取当前 RSP 以下区域。外部参数/结果与整个 combined span 分离，完整 text 与所有可写结果/栈分离。返回字单独处理，不混进可任意变化的私有区。

这些是模型与 caller/loader 前提；没有实测真实 loader 的不可变性、异步异常或硬件写集。无论调用 summary 如何计数，child 的真实机器指令未模拟，不能称为已测 child CPU 或 MAC。

## 4. f6/f7 的实际证据消费门

f6 仍经原 verify_leaf_evidence 消费固定 33 件/128365 B 的完整 retained leaf 原件、15 个 query/result 对和原 source/image/solver；不重放旧 solver。

f7 入口要求三个实际 metadata pin，按其完整 OUTPUT_MANIFEST 建立 24 件加清单自身的精确 25 件集合，并逐成员 bytes/SHA 核验。manifest、proof、result 互相绑定；不接受缺成员、未知成员或只有主证明的摘要。成员上限 2 MiB、清单 32 KiB、整套 32 MiB 都明示。

verify_f7 接着核固定七核心、同 image/Core、原 receipt、七主 query/result、16 个 case 顺序与 11 次结果统计（5 SAT/6 UNSAT），并核四个 SAT 负例的完整 query/result 及最终集合。f7 中的 retained f6 合同必须逐字段等于本次独立读取 33 件得到的合同；不能沿用不同 solver 或不同 leaf 证据。

F7_SOURCE_FREEZE 是预期源码身份，并不由本函数查询 H 或发布回执。实际 H0、完整 stdout/stderr、最终出版身份仍须后续 Root 准入；本函数返回也明确写出此范围。当前 null pin 没有任何默认成功路径。

## 5. 新义务、收据和失败范围

五个计划义务是前提非空 SAT，以及内存、ABI、完整 coverage、return/abort/可观察 memory 四项 UNSAT。完整报告只有五项全部真实 started/returned 且符合预期、首末 source/solver 一致后才标 complete。solver unknown、非预期 SAT、时间/文件/字节帽均进入 incomplete，保留首错、阶段、已保存 query 和已返回结果。

receipt 核完整 subject、不可变/分离前提、58 件前件 join、逐 query SHA 和独立 result、完整解码/frame/summary 计数，且 whole_affine_lowering_refinement、hardware_ISA_proved、production_adopted、serialized_receipt_authorizes_execution 均必须 false。它不是执行许可。

每次 proof 计划总 60000 ms、五 query 每件 1 MiB，沿用 QueryFiles 的 40 件/18 MiB 保留门。Core 为 1024 blocks/8192 ops，机器为 512 states/65536 steps。CallerTheory.summary_applications 实际是 reference 与 machine 共用的累计 1024 帽，另有 machine attempted 帽；文中“每模型 1024”不能解读为允许两侧各用 1024、总计 2048。已向作者说明，这是更严的实际上限，不是门被放宽。

诊断模型文本允许明确标记的 16384 字符截断，不冒称完整 valuation；完整 SMT 与结果记录另存。A–C 不包含最终外层 inventory、source publication gate、有限负例入口与 H 资源闭合，因此本审阅不覆盖这些未来部分。

## 6. 后续必要边界

后继必须从 Root 真正收取并固定 f7 三 metadata、25 完整原件和 H0/出版身份，不把源码 freeze 当实际证据。最终入口仍应保留本次新源与旧依赖的完整身份、失败原件、全部计划查询及输出末门；本次无需改原 image、旧 decoder 或 callee 权限。

待上述来源及入口闭合后，可以审阅并运行新的有限资格；本报告本身没有启动或授权它。公共 caller、f0 循环、三 affine buffer alias/内存、全部 IEEE 非有限输入和生产采用均不在此证据范围。

完整源与复用依赖的初末身份见 READ_IDENTITIES.json；本报告与清单均为独立新文件，不改作者 A–C 原件。
