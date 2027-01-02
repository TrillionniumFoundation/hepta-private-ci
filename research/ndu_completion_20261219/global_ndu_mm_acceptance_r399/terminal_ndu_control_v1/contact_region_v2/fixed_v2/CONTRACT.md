# Contact-region V2：实现合同与最小固定对照

状态 SOURCE_ONLY。旧 e794 V3、其七例及已完成 actual 均不改、不重跑。新实现没有数值执行/H/Rust/模型；本文是新方法的可审接口。

## 1. 保持原问题与原算术

依赖原 finite_terminal_control.py，17505 B / 9e7061985d7877b0fcbe4c476b379992276378b1a6d0162bbe4581a14f9eb044，Git e794f2888901e088dd6d03d7b705d2129dd5a4b9，全字不变。
入口 solve_contact_regions(problem, contact_lambda_upper, tolerance, max_cell_calls, journal) 用原 Problem 和原完整 admit，包括原 support 宽域覆盖门。原两阶段 Problem.lambda_upper 仍9/8，不能把27/25塞进原字段来绕过检查。新 contact_lambda_upper 另存，并用三矩证据单独验证。
同一 Arithmetic 实例贯穿整个调用：250000 checked-call/256bit门不按cell重置。仅把当前留存字典切到对应scope，global operations/maxbits始终累加。算后位宽拒绝保原返回，不声称零临时分配。

新helper169行、新controller161行均小于500行；不调用原 solve，复用原 bellman、induced_law、objective_band/square_root_band。返回值仅针对完整声明有限树，不准入物理law/统计模型/NN策略类。

## 2. 三个线性矩与接触域

同一已准入树上分别计算 min EY、max EY、max EY^2，保每节点/每动作/概率项/部分和/choices及返回值；终端一直来自原净Y，不修改费用或样本权重。
a=min_{m in [m-,m+]}m^2，含0时必须为0；m_c为原支持中点在均值区间的clip。
vbar=min((U-L)^2/4,(m_c-L)(U-m_c),q+-a)。
新R要求精确Fraction、1<=R<=64、R^2>=1+vbar/delta。三个候选上界及每步派生值都保留。均值区间不能替代原payoff支持。入口保留原宽域admit，所以本版没有扩展原V3已拒绝的输入域。

## 3. 区域值、覆盖与失败

每cell中心用原固定rho Bellman，随后原law与有向J包围：
Braw=M+b/(2lambda)*(h^2+delta*k^2)，有父时 B=min(Bparent,Braw)。
下界来自该中心实际返回策略的 max(M,Jlo)。全局incumbent保所有已完整返回cell，包括已退休父，不要求其接触点落在产生它的cell。

重要：B只上界“接触点在此cell”的策略；中心Bellman可能返回接触点在外的最优G策略。故实现不要求 cell.upper>=cell.policy_lower。只对完整覆盖的 max upper 与全局incumbent lower核一致性。
原两阶段第一次lambda左分后，左子B=-142/255，而返回R的J大于它。这是合法情形，固定对照明确保留。

active_cover从完整根cell建立。优先选最大B叶，平局取最小cell id；按h^2与delta*k^2较大者二分，非退化平局选eta。
两个孩子完整返回后才一次赋值替换active_cover。child1成功可提高LB；child2预算拒绝或任一算术错误均保持父覆盖。所有cells、pending_split、before/after cover、原界与当前操作都保留。
预算是max_cell_calls精确整数1..256。用完时追加NOT_STARTED_WORK_LIMIT计划行但不进入该cell，不重放；抛精确CellWorkLimit，保partial_bound_available与last_valid_bounds。未覆盖根时无有效全局gap可报告。
所有算法异常保首错；scope/顶层分开保留次错。kernel失败不把tolerance_reached写成真。返回complete则明确gap<=tolerance。

tolerance=0可以输入，但理论有限终止保证只适用于epsilon>0；本固定两例零容差仅用于beta0及完全singleton，它们本身有精确零gap。其他零容差可能触及工作/位宽门。

## 4. 固定对照（不新增旧菜单）

| ID | 新方法的实质检查 | 计划完整cell |
| --- | --- | --- |
| CONTACT_TWO_STAGE | 原两阶段同一净law；3矩+1中心；M=-23129/41600，error=89/41600，U=-36/65；严格gap<1/4096 | 1 |
| CROSS_ZERO_MEAN | NEG/POS/FAIR三动作，均值跨[-1,1]；a=0、vbar=1；M=143/160、error17/160，U=L=1 | 1 |
| ONE_COORDINATE | 只有公平±1 law；eta固定0，lambda分割；一次完整split，最终U=-9/88，gap<=1/512 | 3 |
| SINGLETON | Y=-1且support singleton；双坐标退化，零容差精确返回 | 1 |
| BETA_ZERO_CONTACT | 原两阶段beta0；R按均值最优，零容差；仍复用原objective根函数 | 1 |
| INTERRUPTED_SPLIT | 原两阶段strict tolerance、cell预算2；root+child1完成，child2未进入，父0仍覆盖 | 2 |
| R_TOO_SMALL | 原Problem保持9/8；新R=1在三矩返回后拒绝；原始1与29/25平方门留存 | 0 |

唯一调用口径：7次新solve，5返回+2预期拒绝；21次moment Bellman返回；10次cell计划、9进入/返回；9次原objective整数根返回；1次split提交；0旧solve/旧资格重放。来源只有已有同一原两阶段树和明列微型边界树，无新模型或采样。这些是预声明计数，尚非actual。

## 5. 独立参考与失败前缀

qualify_contact_regions.py从固定输入完整整策略law枚举参考，复用已冻结 finite_terminal_reference.py 的纯moments/surrogate函数，不调用它的isqrt或旧qualify。
全菜单13份整策略law分别从原子算原始/中心矩，再求m-/m+/q+。9个返回cell上15份整策略G直接用二阶矩公式，对比新Bellman及所选完整law。根用已保存整数k独立平方见证复核，共9次，不增加isqrt。
所有原始case、prepared Problem、journal、return/exception和参考中间值先保存再断言。一个case失败即保原首错，计数刷新错误只可次错。新测试没有被用来改变旧阈值或删除负结果。

固定界对照不是一般性能benchmark。checked-call静态预测依次194、147、270、81、194、306、85，总1277；不计所有Python运算，不以此伪造actual。原两阶段单cell与旧51点相比的调用量/结果仍须新版本唯一运行后确认。

## 6. 固定工作/输出范围与物理接合

原generic保护仍32nodes/96edges/最多256个cell调用，每次全局250000 checked/256bits。固定菜单最多7节点/6边，9完整cell、10计划cell，输入15843B；五runtime每件小于500行（旧core393、旧ref111、新helper169、controller161、qualifier254）。
完整report保留原journal及参考，不用摘要替代。OUTPUT_BOUND.md按全部别名展开逐块计数：每case最多784个Fraction出现，向上取1024；统一采用参考侧1024bit的600B wire界，另计2048×128B普通字段/容器。每case<=876544B，七case加1MiB owner/输入/check余量共7184384B，小于8MiB并落入原16MiB RESULT帽。
此界只覆盖固定菜单，不推广到任意256cell实例或任意异常字符串；工程门遇阻必须保前缀而不是删字段求PASS。

物理层从已审21375B owner作身份/5MODULES/入口/计数的窄适配，CPU10/15、AS512MiB、工作40/总45墙钟、单文件16MiB/全部regular输出64MiB、单CPU/nice15、128MiB free floor均不扩。
新source-only准备脚本读完整8份Python并AST、当前解释器whole pin和全部固定输入，才写create-only RUN_FREEZE与独立EXECUTION_REQUEST。它不执行kernel。root审新freeze后才能唯一实际；不会借用旧七例解释器/exit0为新方法信用。
原读取EOF/first-secondary、before/use/after、短写prefix、fsync/close、EXIT_FAILURE及stderr有界预览全部保持。完整before/after/diff随包。

## 7. 声明域

固定输入只含精确Fraction和已冻结dataclass结构；这不是任意反序列化对象的安全沙箱。未知类型的原始输入若要进入物理接口，调用方必须在数值调用前按明确type/repr或安全wire完整保留，不能让不受支持对象破坏错误报告。
没有改变原fee、law、信息结构、payoff支持、路径预算或共享NN策略类的前件；源里的物理/统计准入标志保持false。
发布保持独立新文件；所有新Python与小规格本体均小于500行。原1269行输入只作为包内完整历史原件；若另行逐文件发布，应分批遵守每提交500行门。普通refs由root处理。
