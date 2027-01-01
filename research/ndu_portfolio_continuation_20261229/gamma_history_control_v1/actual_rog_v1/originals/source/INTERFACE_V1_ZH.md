# Gamma 历史控制源码接口 V1

本文件是运行前源码合同，不是实际 RUN 或环境准入。原数值输入、费用、73历史/91状态/cap24及原 M9 词保持冻结。作者执行数均为0。

## 入口和导入闭包

- 候选：gamma_history_control_v1.solve_fixed(weights_path, *, work, trace)。
- 独立参考：gamma_history_reference_v1.entry.evaluate_reference(weights_raw, selected, *, work, trace)。
- 只读关系：gamma_history_reader_v1.relations.check_saved(candidate_raw, reference_raw, *, deadline_ns)。
- 原Work：fixed_law_multimodal_optimizer_v2.control.Work。每个科学phase接收caller-owned原实例；候选和参考没有内部new Work。
- 唯一ordinary文件：tests/test_gamma_history_control.py，class GammaHistoryTests，原六方法；导入根为 science_repo 和 tests。
- 原 M9九件在active science_repo逐字保存，origin指向原M20 packet内真实 parent_source/science_repo/...；原model/weights只作命名空间搬运。
- 新 gamma_phase_model_v1/__init__.py 仅docstring；原model字节不改。NumPy是原模型必需依赖，不能把本包当纯stdlib执行环境。
- 原 M9 package __init__ 仍会导入原 optimizer 及 contract；这些依赖完整携带，但本入口不调用旧optimize。

## 准入与环境

weights_path要求str、长度1..4096、canonical绝对路径、regular文件。读取使用O_NOFOLLOW；前后fstat及路径版本(dev,ino,mode,size,mtime_ns,ctime_ns)一致，严格477 B与原SHA。
原Model内部再次读477 B，外层在构造前后核同版本，原内部hash仍检查。不得用未验证path或模型自报identity替代保存原字。
源读取PINS明确六个实际直接数值模块；完整35 active源文件的路径/hash和模块导入位置由Runtime外层另核。不能把这六项读数说成全进程来源认证。
要求POSIX O_NOFOLLOW/O_CLOEXEC、little-endian binary64、gradual underflow、原NumPy行为、一隔离数值线程。实际Python/NumPy版本、二进制、原模块路径及相关浮点环境须在RUN中冻结。
不声称检测任意函数globals/defaults或外部内存改写；禁止并发修改源码/weights、counter reset或其他数值调用干扰。
原Work类型必须精确匹配；limit≤100M、最大300秒、整型字段与maps有限、sum(by_kind)==units、attempted≥reserved。先有限门再snapshot。
entry允许192个by_kind键，final允许256；library_observed≤16，secondary≤16项；旧值非递减，limit/start/deadline相同。若完成时违反容量/单调门，仍拒绝并保存此前原件。
library f/e计数只观察，不归零。并发/篡改不在允许执行假设内；最终计数必须满足原counter schema及非回退。

## 候选返回和partial

HistoryControlResult有problem_id、document、selected、root_bounds、root_gap_units、retained_state_count、action_count。document为完整canonical ASCII JSON+LF，≤8MiB。
trace有entry_units_before、work_binding、work_before、全部347调用记录/真实返回对象、91state原字、73summary原字、109概率行、182动作、73政策与上下界。
返回对象与原始bytes先保存到trace.provisional/document，再做final_work、原snapshot与末deadline。trace.returned只有最后检查成功才为true。
每个调用区分attempted、local_returned、outer_completed。原inverse的本地返回在原Work.atomic末检查前保留，不用外层失败抹掉原返回。
每个动作区分raw_rhs、raw_inverse、raw_outer、stage intersection、local_returned和completed。闭盒交不替代原inverse合法域门。
candidate document自身status是PROVISIONAL_BEFORE_FINAL_DEADLINE；只有doc不能证明完整实际成功。
首次异常对象及tb优先；诊断失败记录secondary/lost且不得替换primary。未通过Work门不得调用其snapshot。
原file read失败/close失败分开；已有primary时close异常只作secondary。不能用后续IO错误覆盖原科学错误。

## 独立参考与关系

参考输入严格为原477 B bytes以及73个合法纯动作ID的tuple。IDs仅定义被检完整政策，不提供概率/数值/误差/候选子值。
参考原字、概率展开、P512、series与root全部独立。使用同类型caller Work负责它自己的预声明phase，绝不续跑失败候选。
参考所有exact states、182最优动作与36政策观察动作、h/端点数、原counter前后、partial count累积器/最后series及root bracket均保留。
参考document首次最终源码帽为4MiB，仍用设计原8MiB record reservation；旧未冻结草稿2.5MiB已被此有限容量取代，不改数值调用/100M/300s。
这4MiB上界包括最大已准入旧Work maps；无重复无限counter或任意对象序列化。
关系reader只消费两份封存bytes。全数值比较可FAIL或INCONCLUSIVE，不提高cap/精度、换参数或追加模型调用。
reader不认证最终exit、路径/源identity或transport；这些由Runtime绑定。raw文件与live返回trace需要同时保留。
预期所有36观察lower与独立完整子政策参考lower比较，不用只检查最终73选中动作替代。

## 原始计量和完成字段

work_before在input_work_gate的65536预留后；总新费用用最终units减entry_units_before。不可把work_before差额误称含entry。
candidate完整成功固定79661904；reference完整成功13690240+1536*h_calls，上界99411328。reserved、attempted、metered_entries、原library_observed含义各异，不强制异种计数相等。
参考local_units_by_kind是其独立块内逻辑debit；原Work.by_kind是整块预留，不能混写成实际CPU操作数。
所有预声明计数仅用于完整正常路径。失败实际依attempt/returned/partial原件判断，不补预期次数或0。
原库内部observe调用predict(0)的72次仅是完整成功源码推论；本包未单独instrument该内部入口，失败时不冒称已观察72次。

## 运行前有限绑定

完整ordinary只准一次新隔离进程，六方法不增删、不重排数值输入、不重试。默认unittest排序使complete方法先于reference输入拒绝方法。
只有一条完整候选数值路径和一条完整参考数值路径；六个candidate拒绝在Model前发生。合成late-return例只测试capture边界，不称Gamma实际或原inverse失败。
候选原件/trace/seal先保存后导入参考；参考原件/trace/seal先保存后导入reader。later admission-only ordinary不被冒称在首次reference前全部执行。
Runtime必须fresh output root，完整保留全部预声明文件、部分文件、stdout/stderr、源/环境前后与实际终态。已有seal不授权失败后重启。
有限phase/文件/容量见ORDINARY_BINDING与OUTPUT_LIMITS。实际运行仍待ROOT源审及Runtime concrete RUN绑定；此包不触发执行。
自然calibration、真实sensor费用、owner/physical动作、严格观察收益均为unknown或不在scope，不能填0。

默认 unittest 未设 failfast：完整方法出错后后续有限拒绝/retention方法仍运行。完整候选失败不会调用完整参考；缺候选seal时最后reference输入拒绝方法先失败而不import参考。完整参考或reader失败后不重算完整数值；唯一额外reference入口仍只拒绝非法ID。
这些后续guard不恢复失败科学，也不能把整套状态改为PASS。实际次数以原记录为准，完整失败不能用计划的1/182/218填充。
