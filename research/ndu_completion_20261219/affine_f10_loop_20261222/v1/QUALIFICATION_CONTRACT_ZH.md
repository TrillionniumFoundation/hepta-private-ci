# 同一 image 的完整 f10 有限资格合同
本包 SOURCE ONLY；实际运行只由 Root 在发布与原件回读后派发。既有 20 件 call capsule 源、R2 七件源、d3 checkout、旧结果及 actual image 不修改。此入口直接复用原 R2 字节读取/写入/库存函数，不新建进程 owner。
## 十个事前固定案例
L01 核同一完整 affine 六原件、f10 全部 428 字节/四 block/六 op/实际 frame 与 slot。L02 实际调用完整七项证明，必须从 started/returned/result 推出 1 SAT+6 UNSAT；L03 再读每个原 query 核字节 custody，不能只信 passed。
L04 翻转完整 image 的第 19648 字节，必须在原输入 SHA 门拒绝；L05 只在解码 fixture 将回边目标从 114 改到指令中间 115，必须由具体 branch-boundary 错误拒绝。
L06 从完整 receipt 删除最后一个义务，要求 seven-query-evidence 拒绝；L07 将 whole-affine 标志改 true，要求 no-promotion 拒绝。超时或其他异常不是这些预期错误。
L08 在 Core fixture 将同一 b2 常数 1 改 2，使 shift 和 increment 都变 2，实际查询其返回偏离独立 bit_length；输入 1 已给手算反例 2≠1。L09 将机器局部 PC334 的 48 01 C8（ADD RAX,RCX）抽象指令改 SUB，输入 1 可返回 2^64−1≠1。两项只改新建内存模型。
L10 临时把新抽象循环 cap 从 64 改 63，查询保存 cutoff path 必须 SAT；最高位为 1 的 word 是手算可达例。finally 在求解前恢复整个原 LIMITS 等式，绝不修改源文件。该例防止把未展开路径丢弃后误称完备。
成功恰好 10 cases、10 次新 Solver.check＝主 1 SAT/6 UNSAT＋三个 SAT 反例。没有重跑旧 15 leaf/19 call 查询，没有 Native、HIA 编译、神经模型或输入数组计算；新 f10 也不借前一批通过作为 oracle。
三个反例分别保存真实查询原字节、开始/返回/耗时与精确 u64 witness；printer 文本可能内部省略，其标志只描述手动 16384 字符裁剪，不称完整赋值。
## 时间与内存
H 请求固定 180 s、512 MiB、CPU 100%；入口原 160 s 截止含收尾，主七查询合计 60 s，三个 SAT fixture 共同 20 s。每次返回和 stdout flush 后仍核截止。没有延长旧资源合同。
上述为拒绝边界，并非完成保证。达到步数、query 字节、源读取、内存或时间帽均实际失败；incomplete/unknown 不自动重试、换 key 或删除 partial。
## 完整成本及输出
原 io.read 累计预留 256 MiB，含首末两遍实际 d3 1080 来源（每遍独立 80 MiB 帽）、本包 source freeze/R2 七源、六实际输入、selection、query custody 与两遍输出库存。
checker 来源身份另最多 5 MiB×2，solver 身份最多 3 遍（每遍 binding 4 MiB＋library 128 MiB），bootstrap 独立最多 19059 B。显式读取 API 保守总界小于 663 MiB；系统 loader 隐式读取不虚报成这些 API 的已测成本。
主七对 query/result 最多 14 MiB；三个 SAT 对最多 6 MiB；三件 metadata 每件最多 2 MiB。因此完整成功布局最多 26 MiB，仍逐字核原 32 MiB/64 文件门。每个 query/result 至多 1 MiB，底层两个 QueryFiles 各保持 18 MiB/40 文件门。
成功实际集合恰 23 个普通单链接文件：queries 下 14、counterexamples 下 6、F10_PROOF.json、RESULT.json、OUTPUT_MANIFEST.json。两 metadata 写完后核完整集合/字节与截止；manifest 本身仅排除自己。
计划主模型完整 Core/机器各一次，L08 额外 Core 一次并只构造机器 assumptions，L09/L10 各额外机器一次；所有已完成或部分的 Core processed blocks/operations、机器 steps/states/header/cutoff、query IO 都保留。source/byte 资格不称真实机器时间或 Linear MAC。
## 首错与闭合
首错保留；proof partial 在 finally 尝试完整保存，来源或保存失败加入 cleanup_errors 并取消通过。收尾前已过期则尝试限额内失败 RESULT 后直接非零，不继续算法或库存。
RESULT 的 tracked_io_before_metadata/elapsed_before_metadata 是较早快照，最终 stdout 是最后库存窗口，二者不相加。Root 须独立保存真实 H exit0、两流完整 EOF、complete/durable/terminal_confirmed；只有 RESULT.passed 不够。
崩溃、kill、文件写失败可能只留下 partial；没有自动 inverse、重放、替换 image 或清理失败。bootstrap 自身失败保留小 RESULT，明确 complete_inventory=false。
## 最终证明范围
若所有未来查询/来源/收尾均实际通过，可称固定 Core/x86 Python 模型中这个完整 f10 的条件 bit_length/termination/ABI/observable-byte 性质。它不证明真实硬件 ISA、f12 caller、其他 helper、整个 affine buffer ABI、公共 lowering_refinement 或生产采用。
当前仅源码写入与全文回读；没有候选 import、AST、solver、Native 或本资格执行。
