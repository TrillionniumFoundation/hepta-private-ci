# HIA next64 与原 C G+ 的最小混合接线

本包是新 source-only 身份。原 parent/ 十件源、固定 29 正例／15 拒绝例、8 个原 saved 变异保持字节不变。native/NATIVE_OBJECT.o 是已真实发射并经过 32 个固定边界调用的 HIA next64 对象；没有用 Python 或 C 实现替代该符号。

三个新活动源：
- hybrid_cash_gplus.c：包含原 C，宏仅把其全部 nextafter 调用转到真实 next64。原加减乘除、sqrt、fmin/fmax 仍是 C/libm；没有声称完整 G+ 已成为 HIA。
- verify_hia_calls.py：纯保存字检查。只用整数位操作验证每次 HIA 返回，接回每个区间节点／guard；不执行 native、float 或 sqrt。
- read_hybrid_saved.py：同一新 saved 进程调用原独立 reader 一次（含其原 8 变异），再消费完整 HIA 调用流。只在两套关系全通过后写 HYBRID_RESULT.json。

HIA 外部 ABI 是 Linux x86-64 SysV AMD64，uint64_t next64(uint64_t bits,uint64_t direction)，RDI/RSI 入、RAX 出。方向0向下、1向上；NaN或非法方向规范为qNaN。只提供结果字，不承诺errno或浮点异常等价。C父未用这些副作用判定数值。

调用记录包含连续序号、case、原 C 行号、区间 node、方向、input/output完整16位hex。每次调用前不可退款预留256B；硬限40000调用／10MiB，complete footer只在原C成功且调用流fsync后满足最终进程通过条件。失败不补齐虚假末尾；已有prefix保留，最终真实exit/完整日志仍由root owner核。

原父数学reader并未被替换：独立pairwise variance、每运算有理包围、sqrt端点平方、最终G±fee和原8具体变异均保留。新reader继承原固定输入的全字pin，并把每个HIA扩大返回接到同一个数学trace。它检查的是实际保存区间有效和调用使用关系，不能外推所有平台libm的普适正确舍入。

EXECUTION_PLAN.template.json给出3阶段的精确argv模板、原资源与完整保存要求。它不是新执行器；parent/RUN_STAGE.py原字保留为原controller来源，不可直接拿旧schema/旧argv套本包。root按该计划做最小controller接线、实际source before/after与正常退出准入。此次未编译、未调用native或reader、未H/Git；所有new actual=null，root flags=false。

本实验是本地有界CPU参考。10MiB调用流和最多5MiB数学流不是CPU600的4MiB单文件合同，不能原样派到云。未来云承载必须另立从写入开始生效的完整分片合同。
