# 保存区间上界资格：实现、收尾与执行合同

状态 SOURCE_ONLY；本包没有执行候选或独立代数菜单。只有源文本检查可以在封存前进行，并另留原记录。

## 1. 两个实现的职责

- sparse_moments.py：按条件概率归一化后的 B3，保留4个 allocation 变量和最多二次的16个 θ 符号。
- bernstein_bounds.py：用下降阶乘换到次数8 simplex Bernstein；从系数差构造交换导数。
- independent_moments.py：另用20维指数元组，从完整 pY/pY² 原子式重建矩；把 Σa 的幂完整齐次展开。
- independent_checker.py：对齐次单项式直接求交换导数，再除以多项式系数；逐项比较完整包围和资格旗标。
- saved_inputs.py 只读解析已保存原件、按 SHA/长度与完整案例边界接合，从不 import 原 scientific runner。
- exact_work.py 只提供 Fraction 操作预算、位数、项数与软时间检查；两条数学实现共享这些机械原语，不共享矩构造或换基/求导实现。

两实现不是两个模型预测，也不是重新求值旧 risk/H。它们产生新的多项式资格工作，必须另计时间和 Fraction 操作；不能把“0 新 risk”写成“0 新计算”。

## 2. 精确输入与源

必须提供原 ZIP 3,195,335 B / 31dd75122aa7452fab40ad2434846f158f960f71d6c17e2bbb1d8efd7a70f3b0。只打开其中已声明的六科学源及 ROWS/RESULT；其他31成员的身份由整个 ZIP pin 绑定，不读取或公开原私有 control 正文。

解析必须覆盖原518行完整 case/state 架构，明确192 STATE、316 BACKUP、2 CASE_START/COMPLETE。此处是保存身份/结构接合，不再次验证每一个旧 KKT 或重算原逆函数。原旧科学资格、严格区间意义及一阶段定理是此次数学的前件，不能由 hash 单独推出。

输入得到16个 θ 区间和16个两步 STATE。完整32行及其原行号另存 INPUT_JOIN.json；不生成替代输入。程序检查原六源 before=after 身份与本文使用的常数映射，并检查原共同值盒/profile/STOP。新的源由 SOURCE_FREEZE 与外部不可变整包身份绑定。

## 3. 固定工作量

固定15个非全完成标签，完成→未完成48个一阶方向、24个二阶方向，两个充分多项式；共15759个区间系数/实现，原表和结论需逐项相等。不存在看到结果后提前删失败状态、增加次数或加细网格。

两实现各自保留 arithmetic 计数。候选最多12,000,000次、checker最多24,000,000次被计量的 Fraction add/multiply/divide；这些计数仅覆盖 exact_work 原语，整数索引/组合数、读取与 JSON 操作另由固定有限尺寸和进程时间约束，不冒称每条 Python 指令都被计量。有理数最大4096bits、稀疏多项式非零项最多50000、allocation最高次数8、θ最高次数2。

单进程使用 Linux 标准库，无新依赖、无子进程、无线程池、无网络、无原 evaluator import。程序给当前进程设置最多1 GiB地址空间软上限，并以 SIGALRM 及数学阶段 deadline作450秒软停止。**实际执行 owner 必须另施加480秒全生命周期外界**，留30秒用于保全；内层 alarm 不是外部监督，不能保证阻塞文件系统/硬杀之后仍完成回执。根代理决定首次受监督运行的资源，不得因预算失败现场放宽。

## 4. 产物与容量

只写全新输出目录，不覆盖原件。正常共21个文件：

1. START、SOURCE_BEFORE、INPUT_JOIN；
2. 15个 STATE_kkkk.json；
3. AUDIT、SOURCE_AFTER、RESULT。

独立差异时可另存 INDEPENDENT_MISMATCH，总尝试仍≤24件。每件≤4 MiB，累计预留≤24 MiB；普通产物最多24 MiB−256 KiB，最后 RESULT 独享256 KiB预留。总量按所有已尝试的保留字节收费，包括失败的部分文件，不以“只数成功文件”逃过总量。超过门限不裁系数，不删除失败样本。

STATE 保存所有上下界、对应方向和 domain、每族最小下界、符号矩规范 pin 及明确的 PROVED/UNRESOLVED。中间符号哈希是辅助身份，独立程序会从原输入另算并逐项核完整数值。

每次写入使用 O_EXCL/O_NOFOLLOW，write→fsync→close→完整读回；完成计数只在完整封存后递增。close/readback 异常保留最初错误和附加错误，不把部分存在文件计作已完成。最终 RESULT 记录的是 evidence_before_final，避免自引用；stdout 另给 RESULT 的完整 pin。最后 RESULT 自身若写/close/read失败，stdout发有界结构化摘要，包含原失败、收尾失败和新增最终错误，退出非零。不承诺 stdout不可写或强杀下仍能保全。

## 5. 成功、未决和错误

- 所有有限计算与独立比较完成，且15状态 B4/B5 全通过：COMPLETE_GLOBAL_VERTEX_PROOF。
- 所有有限计算完成并完全核同，但至少一状态系数下界未证明非负：COMPLETE_WITH_UNRESOLVED。该状态不是成功证明；原条件 gap 不升级。
- 预算、源或输入身份、独立计算差异、上界低于合格策略下界、收尾错误：FAILED，退出非零，保留实际前缀。

前两类可正常退出0，表示固定验证过程完成；只有单列的 vertices_global_proved 才表示对应数学结论成立。不能把进程exit0自动翻译为角点最优。未决时仍保存 B8 的独立保守上界（若一致性通过）；不把负 Bernstein 下界当实际反例。

candidate_states_started/completed 与 audit_states_started/completed 分别记录。第二阶段失败不会丢弃第一阶段全部已封系数。任何最终身份变化均阻止数学成功状态。

## 6. 结果如何接回目标

一阶段解析缩减处理预算1或时钟1，以及强制/全完成 STOP。两步 θ 表始终为真实最优 continuation 的包围。各个两步节点通过后，原 grid_value 高端直接控制其连续最优，旧 fixed_policy_value 低端控制真实旧策略。无需把旧策略等同新最优策略，也无需让某个中间区间点扮演真实值。

初始 gap≤3/2^32 只有完整初始资格、独立接合、收尾身份全通过时才标记。所有15节点通过后才声明整个冻结有限域的顶点缩减闭合。原 wide upper/gap 不改写，新界作为后继附注。

不声称实际训练方法、真实 encoder 充分性、真实 media decoder、未来数据泛化、平台资源释放或一般连续时间 PIDE 由此完成。执行成本未纳入原 utility；本次只是原保存有限模型的全连续 action 数学资格。
