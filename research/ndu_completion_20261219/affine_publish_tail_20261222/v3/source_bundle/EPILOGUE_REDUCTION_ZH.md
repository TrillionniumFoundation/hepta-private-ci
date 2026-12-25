# Publish-tail v3：完整返回条件的逐字等价归约

## 1. 原失败与当前交付

原 v1/v2 源、运行与失败保留。本版只写不可变源码，未执行 Python、AST、Z3、SMT、Native 或 H。
V2 实际 H 为 1a2acdbe5c5-d253-25dea，digest 49342ff769d2d8540fabe22a5e7423e59edb5264df384756b9f7f68bdc8fca28；原件 ref 148240d5354a09bc7bedbe498509d7c82508bf34 / affine_publish_tail_20261222/v2/actual_v1。
本次全文读并核原 RESULT 2454 B / 1854a2eca6cbe7cb5a6969f6ae1ce3afa0670ae2398257102e945b87c8322c6a，proof 26479 B / 983886db806c4d017763b4467aad2988ce4653c12bd1469fe3026d790d8232c5，及第六 SMT 54744 B / 0aba8b071b7303191392be6d7630c5f9a627eeaa1512666577f90b4b887b66c3。
前五项目为1 SAT、4 UNSAT；第五归约目标耗0.9367123530246317 s，第六原返回目标20.026153762824833 s后 UNKNOWN / timeout。
T06 incomplete、七案例 not_run；内层 retained_evidence_after=null。外层身份末核不能代替未执行的内层收尾。
本版不重标旧 UNKNOWN，不保证在原时间帽内完成。原第六完整SMT的十项析取与下面源码原目标一致；只作文本审阅，未解析/求解它。

保留28H、同163字节/24指令尾段、原TailModel、同f3摘要和全部原访问条件。
第五投影公式保持；只把第六原十分量条件按已核逐字等式规范化。
其余七查询、三个raw-Array mutant、三个模板负例、原query_once与实际收尾入口原字节保持。
仍九次Solver.check、每次20 s、proof60 s、outer160 s、H180 s、512 MiB/CPU100。

## 2. 原字语义与完整返回目标

令F为frame，S=[F−7480,F+16)，P/L为workspace，R为外层结果地址，C为代码基址。
M是进入尾段的任意byte Array；Read8/Write8为原little-endian八字节运算，地址和值均为u64。
H的前23项原样保留；后五项恰为Read8(M,F−2416)=P、Read8(M,F−2408)=L、Read8(M,F−8)=R、
Read8(M,F)=saved_rbp、Read8(M,F+8)=return_pc。核重建完整读并与原H逐项结构比较后才登记等式，没有新增初值假设。

令t_j为原normal run的以下十个终态表达式，v_j为原右端：

|分量|原期望v_j|来源|
|---|---|---|
|rax|256|事件19完整写、20完整读|
|rdx|R|事件21完整读与原H|
|rsp|F+16|原LEAVE的F+8，再原RET加8|
|rbp|saved_rbp|事件23完整读与原H|
|return_pc|return_pc|事件24完整读与原H|
|rbx|initial_rbx|原call摘要保留、尾段不改|
|r12|initial_r12|同上|
|r13|initial_r13|同上|
|r14|initial_r14|同上|
|r15|initial_r15|同上|

原差异B=∨_j(t_j≠v_j)。调用处仍逐字生成original_wrong_return。
核要求原列表恰十项、五个preserved名称/顺序精确，并将从完整终态重建的析取与原析取做结构相等检查。
因此不能取易证子集，也不能把常数覆盖到原模型。外层Write8(R,256)仍由第五完整外部字节义务覆盖。

## 3. 25个原事件与17个待证guard

固定15个不同八对齐frame offset为−3384,−3376,−3368,−3360,−3344,−2864,−2544,−2528,−2512,−2496,−2416,−2408,−8,0,8。
G含15个完整frame字在S内的条件，以及P+24、R两个完整外部字的非回绕且与S分离条件。
原H的F/P/L/R界蕴含这些条件；实现仍不把G加入H，而在两个目标中各自保留¬G反例分支。

|序号|事件|地址|由原H或此前事件得到的值|
|---|---|---|---|
|0|store|F−2496|24|
|1|store|F−2512|1|
|2|load|F−2416|P|
|3|store|F−3376|P|
|4|load|F−2408|L|
|5|store|F−3368|L|
|6|load|F−2496|24|
|7|store|F−3360|24|
|8|load|F−2512|1|
|9|store|F−3344|1|
|10|store|F−3384|C+8269|
|11|load|F−3376|P|
|12|load|F−3368|L|
|13|load|F−3360|24|
|14|load|F−3344|1|
|15|store|P+24|1|
|16|store|F−2864|0|
|17|load|F−2864|0|
|18|store|F−2528|0|
|19|store|F−2544|256|
|20|load|F−2544|256|
|21|load|F−8|R|
|22|store|R|256|
|23|load|F|saved_rbp|
|24|load|F+8|return_pc|

每个before必须结构等于前一after，load value必须是完整Read8(before,address)，store after必须是完整Write8(before,address,value)，最终链必须等于原normal.memory。
地址和值只使用此前有效字等式替换；只准固定frame槽或按序的两个外部字。半字、未知地址/槽、缺失或额外事件均拒绝。

## 4. 归纳与完整返回等价

在H∧G下同时保持：(A)槽表每个已定义值等于当前Array对应完整字；(B)任意a∉S的当前byte等于仅保留已见外部写的Array的该byte。
初始(A)由五个原H，(B)是M本身。frame字非回绕、两两不交；完整frame写通过Read-over-Write更新一槽、保持其他槽和S外全部byte。
外部写均与S分离，保持所有槽；在两边追加同一完整Write8保持(B)。load不改内存，由(A)证明且只登记该完整原读表达式的等式。
因而25步后所有替换等式在H∧G下有效。这不是引用此前某个实际UNSAT作为本次额外假设。

令N(t)为用这些等式同步替换并按固定Z3 simplify规范化后的表达式。等式同余性给H∧G⇒t=N(t)，适用于原十个终态t_j。
simplify的语义保持仍是固定checker/Z3可信边界；没有新增求解调用证明这些等式。
令B'=∨_j(N(t_j)≠v_j)，则H∧G⇒(B↔B')。
新第六查询恰为H∧(¬G∨B')，仍28+1断言。它UNSAT意味着每个H状态满足G且¬B'，由等价推出¬B。
guard版可比裸原公式更强；不声称两公式在没有H/G时无条件相等，也不把新SMT结果冒充原54744 B公式直接结果。

第五仍令T=Write8(Write8(M,P+24,1),R,256)，提交H∧(¬G∨[a∉S∧Select(T_projected,a)≠Select(T,a)])。
自由a仍遍历所有u64外部地址，不能缩成返回槽或有限样本。第五表达式正文与v2相同；两目标都不假定另一目标结论。

## 5. 同callee组合仍有独立义务

归纳针对原TailModel正常摘要；实际同image组合仍要求本次全部九目标与证据首末完成。
序号2必须证明原f3的20条件及8个合法byte索引，序号3必须证明五后读与callee-private [F−7480,F−3376)分离。
五后读仍为F−2864、F−2544、F−8、F、F+8。真实f3可写其完整私有栈；只有完整同callee证据与后读分离成立，省略这些私有写才不改变后续可观察字/返回值。
原CALL continuation、栈关系、参数/访问目标及raw-Array mutants保留。v2前五项通过不替代本次重验证；任何未完成项或收尾都不构成整包通过。

## 6. 费用、保存与限制

原4run/96instruction/4summary、57/50word、456/400byte、100条事件日志不变。
归约仍25event、13load、12store（10private/2external）、256个重建byte、2个observer Select、17guard。
原54次规范化=15槽地址+2外部地址+25事件地址+12写值；加十个终态值后恰64，保持原64硬帽。
新return_values计数恰10，先登记再调用；rewrite_returns仅真实返回后增加。组件名表必须完整。
没有额外solver/parser/check。常量/谓词构造与Z3内部工作不伪称由注册计数全部覆盖，仍在原总体时限和内存门内。
proof保留两个original_*_formula_direct_solver_result=null；两归约query分别记录target、same28H、零新增guard假设和全部九义务依赖。
结构差异、归约/查询超时、UNKNOWN、负例异常、来源变化或末端失败均保留first_error/partial/not_run。
原query与receipt全字节回读、39件callee证据首末、所有输出/读取帽不变。完整f0/affine、caller可达性、loader、硬件ISA、原子发布及生产采用仍未证明。
当前新H/SMT结果为空。
