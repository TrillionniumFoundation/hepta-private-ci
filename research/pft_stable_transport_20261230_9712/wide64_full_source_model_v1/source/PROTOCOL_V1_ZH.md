# wide64 完整源程序模型核验协议 V1

## 1. 当前状态与任务

本协议只准备一次新的、有限预算的源程序模型核验。冻结前不得执行其中的 SMT 查询；执行前由根节点审阅实际字节、资源预算与唯一请求。原 SHR32 的 16 项查询和 Stage A 不重跑。本协议不调用 HIA admission、producer、direct emit、lowering refinement、evaluate，也不编译或执行任何新的本机机器码。

被检查程序是原始 wide64.core.json 的全部两函数程序：multiply_high_u64 与 compare_u64_products。四个任意 u64 参数 a,b,c,d 输入，返回 u32：0 表示 a*b<c*d，1 表示相等，2 表示大于。数学乘积按非负整数定义，最大值小于 2^128。

当前 wide64 程序原 SHA256 为 24448f579f54653e3bb8c390eb97161c656386309ff5c1fca4ab09baca142f29。隔离补丁 Core 源 SHA256 为 04721073e033eb47e4f40b8b0ad7ab7de7e9493053b43008028eadbdfe2e42eb。任何源字节不同均拒绝，不能把未经冻结的替换实现称为这次结果。

## 2. 检查边界

checker 从精确冻结的 Core 源中按 AST 选取 14 个完整顶层节点：九个常量定义、SafeCoreRejected、require、完整 _Theory 类、完整 _solver_identity、完整 _scalar_call_profile。AST_SELECTION_V1.json 记录每个完整节点的名字、种类、起止行、原始字节数及 SHA256；实际运行重新解析并匹配全部记录。选取节点内部不编辑，不用手写模型替代 reference 或 call expansion。

这不是整份 hia_safe_core.py 的模块导入，也不是官方 CanonicalProgram admission。闭合文档的独立形状与类型审计逐项检查恰好这份完整原程序；FrozenDocumentShape 只提供精确原文，不宣称它是 canonical 类型。实际执行冻结的 _scalar_call_profile，展开两次完整 helper 调用，然后调用冻结 _Theory.reference 解释整个展开后的比较函数。

全部原程序 34 项静态操作、两处 helper 调用、五处静态 SHR32 都受覆盖；完整展开恰为 50 项非 call 操作、两次 call、十次 SHR32。检查原 helper 与 main 的单个控制流 ret，并同时检查 main 的 less、equal、greater 三种数据流返回情况。EXPANDED_SOURCE_MODEL.json 保存实际展开全文及摘要。没有“只核 helper、却把 main 当作已证明”的范围扩张。

不加载 x86 模型，不接收 ELF，不执行 producer，不验证 emitter ABI 或 live profile。成功结论仅限这份完整原程序在上述冻结 Core 源程序模型下的语义。既有 SHR32 单位资格提供独立来源，不能代替本协议的新查询；本协议也不能反向扩大旧单位资格范围。

## 3. 数学对象与无额外前提

THEORY_ZH.md 给出 B=2^32、W=B^2 下逐项进位与中间不溢出证明，并证明两个 64 位字的词典序比较等价于 128 位乘积比较。main 的低字乘法允许模 2^64 截断；helper 内乘法与加法由数学界保证等于普通整数运算。

SMT 的四个输入是任意 64 位 bit-vector。独立乘积 oracle 先把每个输入零扩展到 128 位，再相乘。完整比较查询不假设 helper 正确，不把手工推导的中间界、乘法恒等式、进位关系或输出范围当作前提。它直接比较整块实际展开语义与独立 oracle，并把失去正常终态、abort、内存改变和非法返回值同时纳入反例条件。

所有右移都为 unsigned u64 的固定字面量 32；无符号与类型事实来自精确原文审计及冻结 Core 的实际操作语义，而不是把任意 shift 或 signed 运算放宽为支持。

## 4. 唯一查询序列

最多执行六项，每项仅调用一次 check，不自动重试、切换 tactic、拆任务或换 solver。

| 编号 | 名称 | 输入限制与待判命题 | 预期 |
|---|---|---|---|
| 0 | whole_source_terminal_and_memory | 四输入任意；寻找缺少正常覆盖、abort 或内存改变 | UNSAT |
| 1 | return_less | 固定 (0,2^64-1,1,1)，要求正常返回 0 且 oracle 为小于 | SAT |
| 2 | return_equal | 固定 (2^64-1,2^64-1,2^64-1,2^64-1)，要求正常返回 1 且 oracle 相等 | SAT |
| 3 | return_greater | 固定 (2^64-1,2^64-1,2^64-1,2^64-2)，要求正常返回 2 且 oracle 为大于 | SAT |
| 4 | reject_low64_only_oracle | 固定 (2^32,2^32,1,1)，要求原完整源返回正确值 2，并与错误的低 64 位乘积 oracle 不同 | SAT |
| 5 | full_source_product_comparison | 四输入任意；寻找异常终态、内存改变、返回值超出 0..2，或任一种比较结果不符 | UNSAT |

四项 SAT 都是明确的可达性或反向控制，不是等价性反例。最终查询若 SAT，则必须保存该完整源的实际反例，不把它混入预期 SAT。前五项各最多 1000 ms，最后最多 50000 ms；每项还受同一个 _Theory 60000 ms 截止时间限制。剩余预算不足 100 ms 时记录 unknown/incomplete，不启动该项。

每项在 solver check 之前写出完整 SMT2 并 fsync 进度记录；保存实际查询 SHA、准备/尝试/完成计数、耗时、状态与 unknown 原因。每份 SMT2 最大 1 MiB。SAT 保存完整模型文本及四输入、实际返回值、128 位 oracle 值、独立 Python 整数乘积和比较结果；完整模型最多 1 MiB。用于 witness 的 Python 整数计算不作为求解器约束。

## 5. 精确依赖与来源

唯一 solver 为已只读核对的 Z3 4.15.4。实际运行逐一检查 binding tree SHA256 = 47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61，以及 native library SHA256 = 56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3。版本字符串相同但任一摘要不同仍拒绝。

执行解释器来自原 build 回执的已观察路径；原 proof 回执未直接记录解释器。后续单次只读 probe 和已完成 SHR32 新资格确认该路径的上述 solver 身份。公开源绑定只发布摘要与来源关系；物理路径保留私有请求/回执。

Core 基线为 Hepta@809f3523b585a33f2229db941de052cce9b35be8。根节点报告其最新只读比较显示 main=7f1074ed48cc3b7b574b9eddf1eb2d3daa2c53ee 未改 Core/x64 checker 与 discovery；本任务不将这个根节点报告冒充自身新抓取。新增 emitter ABI 改动不在本次源程序模型核验范围内，未来 native 链必须另审。

## 6. 资源、进程与退出

正常 HeptaRuntime 单次 process_start 请求：一 CPU，512 MiB，外层 90 s，独立新任务目录和唯一稳定 key。新 launcher 只校验冻结源 ZIP、写入全新隔离目录并 exec 新 operator，不安装依赖、不修改旧 release 或 live worker。

operator 冻结自身、checker、Core、原程序、AST 清单、理论、协议及来源绑定。启动一个 -I -B Python child。child 的可观察限制必须为单 CPU affinity、RLIMIT_AS=512 MiB、RLIMIT_CPU=(65,66)、RLIMIT_FSIZE=16 MiB、RLIMIT_CORE=0。operator 的 communicate 最多 70 s；超时 kill 整个子进程组，随后 communicate 最多 5 s，再 wait 最多 2 s；异常清理同样有界，不使用无期限 wait/communicate。

只把实际观察的 affinity 和 rlimit 称为已核验；请求中的 CPU/memory 与未独立读取的 cgroup 配置严格区分。输出最多 32 个普通文件，单文件 16 MiB，总计 24 MiB，拒绝目录/符号链接等异常输出。实际完整模型与 SMT2 仍受更小的 1 MiB 上限。

正常终态分为 source_model_all_inputs_passed (exit 0)、source_model_unknown (exit 2)、source_model_counterexample (exit 3)、failed (exit 1)。只有六项都按预期完成且源前后相同才允许第一个状态。unknown、超时、资源终止、请求身份未知或部分输出不能升级为通过。出现 unknown 保留原 job/key 只读收集，不重新提交替代任务。

## 7. 记录与成本口径

完整保留 source before/after、冻结清单、实际资源、六项查询记录、SMT2/模型、进度、stdout/stderr、operator 终态及成本。partial trace 区分准备、尝试和完成；若子进程未被成功回收，CPU/RSS 标为 null，不能伪造零成本。

operator wall 从自身源前置校验之前开始，至子进程收集和报告核验之后；后置源校验、最终文件清点及 receipt 落盘单独明确不计入该字段。child CPU 与峰值 RSS 来源于被回收子进程的实际 rusage。Library 上传和后续只读报告整理不计入 SMT 运行成本。全部机器成本都是此新资格，不混入旧 16 项。

原始远端回执、物理路径和完整私有执行资料保存 Library 私有包。公开源/结果经过字段白名单，不公开目录或解释器路径。新源码包保存 Library，Git tree/commit/ref 仅由根节点处理。

## 8. 明确未覆盖

本任务无模型 forward、NPZ 解码、权重修改、优化器运行或训练；无新的 native ELF 执行。即使最后 UNSAT，这也仅完成 wide64 完整源程序的有限语义层核验。HIA 正式 admission、live shift 能力、更新后的 emitter ABI、完整 Core-to-x86 refinement、真实 ELF/native ABI 以及多 limb 有理数求解器仍分别待核验，不能把这次结果写成这些目标全部闭合。
