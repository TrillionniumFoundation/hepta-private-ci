# 五动作 P count guard：HIA 源、参考、workload 合同

## 1. 交付状态

本包是独立工程准备，不执行 HIA、Rust、模型、Hamilton、DP、solver、exp/log 或科学实验，不修改 ref。只正常读取 HIA 官方 manifest/grammar/opcode/profile/workload schema，并运行本包独立纯整数参考及保存 occupancy 的 Fraction reader。HIA admission、VM、native emission、encoding、native refinement、evaluation、adoption 全部未知；由 ROOT 单独正常执行并保存实际回执。

固定数学依据：111 行原稿 36fa2be2b71dcc5d85cbaa61dbf46ff6872917d5；完整独审605f2e3f00ef539f9556f8dcff5d882a792af585。这里直接检查计数类 P，不运行从 F32 权重到计数的 Hamilton 过程。

## 2. 精确输入输出

唯一导出 count_guard(a:u32,b:u32,c:u32,d:u32,e:u32)->u32。输入是按调用者冻结动作顺序给出的五个计数词；全部五个实际动作均须合法，不接受将缺失动作补零解释成同一个五动作类。ABI 本身允许任何五个 u32，数学输出始终恰为0或1。

返回1当且仅当各词在[1,10]、整数和16，且对每个i≠j有2n_i+n_j≤22；其他任意u32输入返回0。负数、浮点、JSON bool、超u32的JSON整数或错误arity不属于ABI，外围应拒绝，不做窄化或重编码为另一个输入。workload每例严格5个JSON整数，expected为一项整数0/1，不使用bool返回ABI。

返回1只表示P成员，不能证明计数来自某个旧F32后端、ratio<21的实际词、共享神经参数可达性、quality/law/费用/clock/owner事实。它是新策略类的局部guard；不自动接入默认owner、不改原CE或32质量底线。

## 3. HIA 算法及任意u32正确性

先生成每词0<x<11的十个比较、五个配对AND及四个总AND。其后加法是明确的u32 wrap，Boolean AND不具有源级短路语义；所有整数操作仍有定义，不需要trap effect。

若任一范围谓词假，最终AND为假，因此无论和或pair表达式发生何种模回绕，都返回0。若范围全部真，和值≤50、2max+second≤30，全部wrap加法都等于数学整数加法。不能删去范围门，仅看回绕后sum==16。

前两个输入先排序为max、second。依次插入c/d/e时保存旧max：若x>oldmax，newsecond=oldmax；否则newsecond=max(oldsecond,x)。相等最大值正确保留重复值：例如x==oldmax会把second提升到同一最大值。没有要求次大值与最大值数值不同。

令m为带重数的最大值、s为次大值。所有有序i≠j的2n_i+n_j最大值恰为2m+s：选最大位置为i、次大位置为j达到它；其他i若不取最大，则2n_i+n_j≤2s+m≤2m+s。因此单个比较2m+s<23恰替代全部20条pair约束。2m只由add表达，没有shift/mul。

这是对任意五个u32的手推语义证明。纯整数参考网格是补充核验，不是全部2^160输入穷举，也不替代实际机器映像的独立验证。

## 4. 源与 profile 计数

HIA text是hia-asm.v1、primitive hepta.hia.program.v6，59行、2699B，SHA256 351a5e1fa0c84ea12ebd5e7d727269c378bd7dc0fd83e27147abc4dba7ef2cb3，Git990c25aa07c593897480d4af2b320b486d6a3488。函数/块各1，输入5个ABI words，返回1个u32，effects()，无loop/call/内存/trap。

53个操作定义：const5、compare.lt18、bool.and11、int.add.wrap6、compare.eq1、select12；另有1个ret终结符。即使把ret另计，也仅54条。53个SSA结果名全函数唯一，另5个entry参数；函数签名与entry参数按官方语法精确重复，不是另造五个SSA定义。

当前正常只读官方返回：Agent catalog61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8；assembly grammar412afc4f…；v6 opcode catalog原字SHA b79a92bf…；Safe Core guide4c679d0e…与validation profile32cab06e…。限定单unsigned acyclic函数、≤6参数words、≤16blocks、≤64ops；本源只用其明确支持的上述六opcode。具体完整原字/引用在PROFILE_BINDING和HIA_DISCOVERY_READS。

这些是静态形状满足性，不是已完成native准入。最终ELF、ABI、机器路径/步数/stack与SMT deadline仍须对实际artifact验证；模型/solver与真实loader/caller前提保留。manifest未提供tool_catalog键，本包不把另一个Git HEAD目录冒称为当前已观测请求schema，也不制造未观察的context/verify/evaluate请求。

## 5. 独立参考与 workload

Python参考用任意精度整数检查全部20个pair；另一个word model按固定32位回绕及流式top2计算。Rust参考使用u64 sum与全部20个pair，全文提供但未编译或执行。词域判定和JSON类型独立检查，拒绝Python bool冒充整数。

WORKLOAD_512有512个不同五词输入，warmup_iterations=0、repetitions=1，252例expected1、260例expected0。包括全部50顶点、全部45个正D16排除表、128个分散P代表、五位置边界、重复最大值、错误sum及模和16的越域功能边界。类别标签允许重叠，不能把标签频数相加当独立case数。

build_workload_and_check.py运行通过1205条文本/身份/shape/整数检查：全部1365正D16表中1320属于P；完整[0,11]^5的248832向量及九值u32极端网格59049向量，共307881，两个独立整数参考全相同。没有导入、翻译或执行HIA，不将文本name/type核叫官方admission。全部512逐例arity/参数类型/expected宽度已核，避免旧workload漏参历史重现。

## 6. 实际677d基线的独立保存数据结果

另读ROOT已经运行完毕的cached-breakpoint v2原件。CERTIFICATES.json计算Git ca624dcbaa60ac518b9b1f5e33517e8e5f83e102；mapping.original.json计算Git65a2eaf2c33de1966550cf7c0e3637001e1339d6。完整大小/SHA与当次ARTIFACT_MANIFEST相等；input绑定current677ddee8…，floor_center仍95899eac…。

只取roots.public_history[0..7].baseline_feasible.occupancy，origin必须original_677d_baseline；逐360项与mapping.baseline_occupancy原有理数相等。不是优化后的feasible或best dual/极点。按context/node/action变量索引核身份，根reach=1、八子节点reach=对应根动作质量/2，逐项count=16·occupancy/reach必须是整数。全局prior1/8另存，不误乘到条件根reach。

1692个纯保存数据检查得到：72/72属于P、0例拒绝。71节点counts=[3,2,2,3,6]，1节点=[3,2,3,2,6]。完整位置、reach、max/second及全部counts在SAVED_BASELINE_72.json。没有跑模型、改权重、clamp或新adopt；不由这些计数反推旧F32 ratio guard全域成立。这个结果只为新实验准入提供已保存基线样本事实。

## 7. ROOT 后续正常验证边界

ROOT可用原59行source与完整512 workload进行正式HIA保留/准入/发码/完整验证和实际评测。每个阶段应保原结果和范围；unknown/unsupported不提升为通过，数学参考或有限样例通过不代替全输入native refinement。当前包不启动这些步骤。

若未来接实际策略，最小入口在真实count产物产生后、既有验收前，保存原五词与节点/动作身份，失败沿该实验的HOLD/拒绝协议；不能用此guard填造未观测分支、质量、费用或owner权限。默认生产链及旧无guard类保持原身份。
