# Mixed96 双角色端点核心：独立静审 V1

## 结论

完成10件46950 B冻结包及关键调用闭包只读审查，确认一项失败证据保存缺口F1，已同步作者与Root；未发现第二项确定阻断。F1不会把失败误判成功，但应在完整装配前最小修复。此包自述execution_ready=false，不能因本静审或已通过的24字值形成就称双角色真实端点可执行/已通过。

源根：/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/endpoint_runtime_core_review_v1。
MF：1235 B / 128c6ed0697c9c9e167fe7ecf3f879d93b5a45ca0dddc875cd171b25e92f189b。10件首末全文相同，完整SHA逐件匹配；8件依赖重新全文读取并匹配声明pin，另结合此前已读的原exact_cost/candidate_gate/backtrack_math及E96字值/预算核心。RUNTIME_DIFF的5个hunk、22增/12删从原954bed80…完整字节反构为新56055009…，没有候选import/AST/运行。

## F1：角色计数拒绝会跳过MODEL_ROLES落盘

位置：e96_backtrack_runtime.py finally中，roles=edit.report()后的primary is None分支。完整2069/1045及2倍copy计数、poison、phase、逐copy validated门执行在output.json("MODEL_ROLES.json",roles)之前。任一门拒绝直接进入except，已有roles只留局部变量，TRIAL_RESULT不包含它；即使存储仍正常，也不会保存已发生的assignment_events/parameter_copy_attempts/returns。

这是可定位的失败证据缺口，不是模型数学错误或错误接受。最小修订是让MODEL_ROLES写入独立于成功判定，例如先保存原roles，再核成功门；后续门失败仍保持primary及TRIAL_RESULT.complete=false。不得为此放宽计数、poison、恢复条件或增加预算。原V1完整保留；本次未改源。

## 已核正确接线及范围

1. 两块精确为theta.image_refiner__2__bias[64]与theta.image_refiner__0__bias[32]，CPU float64、无梯度。原字逐hex核对，候选字规范/有限/小端SHA核对；完整21角色起点相同，候选identity只替这两个role的SHA，其余19固定。构造仅克隆，不写模型；构造失败前未发生role copy。
2. 每个role调用先登记event，逐参数在copy_前登记attempt、返回后登记return、字节核对后validated，最后核完整21角色再增加assignments。第二块失败不会抹掉第一块返回记录。异常置poisoned=true；之后candidate被拒，baseline仍可恢复自有两块，但恢复前仍要求其余19角色相同/对象未换。成功恢复不清poison；不能称两块原子事务。
3. witness仍10条、每条进入role及finally恢复各一次；完整origin的512×2端点各进入/恢复两次，再加trial finally一次，role总2069；hit基线不新copy，剩余1045。两块copy_目标写次数分别4138/2090；此口径不是forward MAC，也不包含构造clone/NumPy证据复制等全部机器工作。异常不能用成功常数填账。
4. CANDIDATE_BIAS.npz明确两个命名member及64/32 shape；candidate_arrays只在完整candidate role实际观测后可取，不以计划identity冒称已返回。未来父端必须核两个member，不能继续调用旧单member candidate_bytes。
5. assess使用完整96实际存储步的actual_signed_products[0]，以32768位接口读取，并核等于actual_directional_products[0]；p>0，原Work登记p/4并核armijo_reference_threshold一致。没有误用旧64较小斜率。原inner_actual_gates接收该完整Fraction，按原根CE区间下端>=p/4判断。
6. 原三cheap门仍为平均quality非减/pixel error非增/物理期望MAC非增；整数MAC窄恒等式须与全叶期望差相等。cheap不全真时CE和Armijo为null/not_evaluated，原负CE列表也null；全真才要求512完整CE，保留原三主门、五键、布尔合取。完整96参考维数显式，未声称q+可微或泛化。
7. 两bias只改image_refiner，原draft/x0/xt/p0/pt/actor0/actor1固定门仍适用；I/TI图像、feature2/actor2/pit可变化。消费同运行完整baseline-origin时须保持原完整状态/26物理数组/ReferenceNode门；不得跨run借旧cache。新candidate不与旧64历史candidate要求相等；旧TRACE缺失仍是历史复核blocker，不能据此填历史通过。
8. trial原异常保持primary；恢复失败与角色保存分为独立try，恢复异常不会直接跳过角色report尝试。模型identity本身不可读时report亦可失败，不得编造已恢复/完整role证据。原view.close/partial输出失败保持真实失败。F1是该路径中仍需补的成功计数门前置导致跳过保存问题。

## 未扩大为整体资格

当前尚未接完的保存候选准入、k-major/seed升序搜索、父端双member/完整96决策独立核对、复制账和最终owner装配仍按作者声明保留；不另立框架或以这些未交模块作额外源码缺陷。普通execute/prototype的旧单bias接口不能直接冒充新入口，当前仅复用其retain_partial。

原Work每次10s/50000 Fraction/200000 operations/32768位，最多24次参考判断的上界独立记；原实际endpoint/CE/Dense/路径MAC算术未改。真实时限/RAM/文件/总费用仍须最终装配执行证据，本报告不保证成功或提前运行。所有审查0模型/参数copy/新求解/资格/HIA/Native/Git；只读取固定源、重算字节摘要和反构文本diff。
