# 32 项新增分支的有限资格源码

此包专门覆盖新 robust-first-feasible 与 closed-origin 的源码边界，不重跑旧10例，不继承旧115/15例为本新分支通过。没有模型、Torch、NumPy、真实 NPZ、旧运行原件、LP、exp/log、H 或 Git 执行。本次只写源码；所有32个预期在 CASE_PLAN 中事前固定。

## 实际被调用的代码与替身

完整新 Search/decision、OriginAudit、parent robust Checker 和 IO refold 由正常固定路径导入。不能正常导入而不带 Torch 的几个类，按其固定源码抽取完整 AST 定义，使用明确替身：Tensor/FixedState、原 CE 返回、selected NPY 值及旧 BaselineReuse 的未到执行分支。替身不冒充实际 Torch 确定性、真实 NPZ 解码或旧来源 H。源级依赖论证与真正的全量来源门仍由科学入口/父端执行。

CrossRunState 的14字段与全21张量门、source_closure 的22份实际源字节/模块路径/别名门被新函数原文消费；fixture sys.modules 是局部命名空间，不改进程实际模块表。唯一实际模块全局替换是 gzip 关闭故障注入，finally 原样恢复。完整源/runtime首末及已加载模块位置仍由入口检查。

History.saved 正对照调用实际方法，分别消费旧扁平成员表与诊断包装的 files；原完整包装保留。错误 schema、布尔 exit code、原 key 篡改、部分 ready、26 数组首字变化、EOF、主错加 close 次错均有指定错误文本。

## 手算 oracle 与有限工作

九门测试保持旧五门值不变。三个 synthetic 接受为7103/k3、8207/k5、9301/k4；实际新启动顺序只含五槽，旧十槽先按其原位置消耗。全拒绝最多十四槽；不具备字资格时零新物理工作。fixture 工作计数是合成状态计数，绝不是模型测量。

同权重 moment 两端恒为1/2，给原不新增log的下界1/10；错配两端极值会给50，明确不采用。pixel 的一行+1、其余−1/511使均值0而 ε=1/512 support=+1/512。MAC零被允许；区间[1/2,3/2]保持unknown。

完整 origin 正对照是三组×16卷×32行，39936次数组hash、264118272 B payload；selected服务只返回预制字节，不调用ZIP。五个 origin fixture 总计至多612个内存成员读取、51次selected调用/真实内存gzip打开、40820次hash和269964640 B被hash payload；构造240个合成gzip。每个fixture同时持有的物理数组5502464 B，行结构固定，32条单卷；这些是固定程序的界，不是外部任意输入准入。关闭拒绝等失败仍保留实际已完成前缀。

源 AST 抽取14次，额外固定源码读取最多83次/8MiB；全freeze和stdlib两遍完整身份另列。没有调用数值候选来准备本计划。原 qualification 的独立100秒 cooperative/120秒H、256MiB、CPU100和单RESULT1MiB保持；有界源码/固定fixture不是按时完成保证，任何错误或超时必须非零，不自动扩大预算。

## 入口和后继消费

qualification/robust_boundaries.py 复用原 stdlib entry 的源/runtime双核、FE_TONEAREST、隔离no-site/no-bytecode、完整RESULT保存/回读和stdout后deadline。其入口、三fixture模块、全部生产源与原依赖必须在同一真正 SOURCE_FREEZE；实际RESULT和完整H由Root填入新 robust_qualification receipt，不能使用旧 state_qualification 结果换名。

后继新gate只接受完整32项、精确源freeze、固定stdlib身份、完整H0/EOF。资格不能替代外部三origin真实全量字节/RNG依赖/旧H核、父独立重折叠或九门实际科学结果。source-only，execution_ready=false。
