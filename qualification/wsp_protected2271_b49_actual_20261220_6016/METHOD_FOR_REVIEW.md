# 原 SAME50 + BP4 正确状态的 protected B49 单次规划

## 1. 新问题与冻结边界

前一个固定 B49 候选在 SAME50 为50/50，但同平台2288保护门有5修复/86回退，已经拒绝。这里是明确不同的保护约束问题；不重投旧unknown joint-Q+B，也不重跑旧候选。

约束集合按已保存结果确定为 S = 原SAME50 ∪ {原BP4当前argmax符合原label的状态}。前者50行，后者2267行，重叠46，固定并集2271；其余17行仍完整报告，不事后改成成功目标或去掉出现回退的行。worker必须再次核对全部身份、mask、label、原action/match字与并集SHA。全部2288均已在本研究曝光，901行historical Fresh128不是新OOS。

固定Q147、W1/b1及其它所有checkpoint字；只改Belief49含偏置。初始化仍原BP4，不从失败的b980候选热启动。原全196到原R的L2半径4/平方16、eta=1/2编辑盒、mu=2^-16、logit级数N=24保持。最多一次99变量LP及一个F32候选，0 actual head/body/represent/DP/backward/optimizer/新标签；新的实际候选全2288门待真实SHA后另准入。

## 2. 原字输入与保护选择

使用已完成共同平台配对门的CURRENT_H48和BASELINE_Q6原字；H的完整SHA为09503668f821fa85c051c132f5f508fdaf5c999c57f40fedc3c0e1d39f634c0f，已观测与先前H完全相同。保护选择只读取保存的BASELINE_MATCHES/BASELINE_ACTIONS和原labels，不能重新跑argmax、模型或按候选表现选择样本。完整原mask/identity保留。

同50原H/基线Q6/label/mask/identity与旧输入逐字绑定。实际baseline分数只是固定Q0..3的来源，不把保存p当作全候选精确sigmoid。所有Q/H和F32原字用纯整数IEEE解析成Fraction，避免FP装载次正规假设。固定Q条件是理想参考族；新候选仍需原Actor实际数值检查。

12数据角色加worker/helper/method/protocol共16件；普通private-input上限16文件、每件4MiB/总8MiB。本准备不改变正式route的cap；使用哪个正常venue由最终执行封套冻结。本阶段不安装依赖、不读写旧任务ledger。

## 3. 每行精确概率区间

令非terminal q0..3为固定Fraction，q4=1-2p，q5=-1+2p，外域p∈[0,1]。对目标t与每个合法j，比较 q_t-q_j=A p+C。j<t时必须严格大于0，j>t时允许等于0；这是原最小索引打平规则。

A>0时给p下界-C/A；A<0时给上界-C/A；A=0时直接检查固定C。每侧保留最紧阈值、开闭性及全部同值来源；同值的严格约束使该侧打开。起始[0,1]闭区间，交集非空的充要判据为L<U，或L=U且两侧皆闭，且没有固定分差失败。所有2271行完整输出，不从中挑一对有利例子。

可选范围不是候选实际p；这是对理想双terminal参考族的点态必要充分区间。任何点态空区间精确排除该理想B49保护问题，actual_FP_exclusion始终false。baseline实际成立也不被默默当成该理想区间成立。

进一步按完整384字节H行分组，所有完全相同H要求同一p；对每组再次精确相交，保留全部冲突来源。别名组空可给共享B49理想不可能反例；不使用近似H相等，不以单条必要约束不通过代替可行性证明。无矛盾只允许继续，不宣称存在共享B49。

## 4. 有理logit充分域与有界序列化

p∈(0,1)的logit使用原exact_numeric.py中相同24项atanh范围缩减与正尾项界。每次严格包含结果再向外取2^-80 dyadic端点：L80=floor(2^80 L)/2^80，U80=ceil(2^80 U)/2^80。重新验证U80-L80<=2^-64。向外取整只使包含域变宽，不把近似log当精确log；N、mu和原精度拒绝策略不变。

每个有限下界用U80+mu，每个有限上界用L80-mu；再与[-700,700]相交。概率0/1的不可达有限单点、固定mu内域空、RN32预留后空分别记原因。内域空不等于原B49全域不可行。包含界只按端点值缓存，最多4542次端点请求/唯一计算，log2一次；不提高N或减小mu重试。

新输出不为每行复制49个有理H或庞大精确级数分母。原H字作为重放输入，端点完整记录p的原有理字及80位dyadic整数，约束行记录位置、界、reserve和原z0。JSONL使用固定逐记录上限与总输出限额；失败保留，不能无声截断证据。端点舍入本身是本新规划的一部分，准备阶段不执行。
## 5. 唯一LP及量化/范数门

设C_Q=||Q0-RQ||²，d0=b0-RB，G=C_Q+||d0||²。C_Q>16时精确报告固定Q占尽原球，0LP。对每坐标M_j=|b0_j|+eta，采用原RN32误差界epsilon_j=2^max(floorlog2(M_j)-24,-150)。每行E_s=sum|h_sj|epsilon_j；logit pre-round上下界分别再加E_s、减E_s。

变量为delta49、u49、t1；|delta_j|<=eta，u_j>=|delta_j|，t>=u_j，u/t∈[0,eta]，目标min t。全196内球约束为
2d0·delta+eta sum(u)<=16-G-E_norm，
E_norm=sum[2(|d0_j|+eta)epsilon_j+epsilon_j²]。
它包括全部Q固定消耗、49个Belief坐标及偏置与最终RN32 reserve。

2271行各两个界，加98个abs、49个t及1个内球，共4690条不等式，99变量。完整float64 LP literal matrix先保存，约3.76MB、小于单件4MiB；所有行及原精确数据可重放。最多一次scipy.optimize.linprog(method=highs-ds)，presolve=true、time_limit12、maxiter10000、primal/dual tolerance1e-9、threads1请求。源码/实际NumPy/SciPy和警告完整记录；不将选项当作精确证书或硬12CPU限制。

若solver无有限向量或报告infeasible，只记本次数值规划的状态；没有精确Farkas证书就不能升级为B49或原保护问题不可行。不追加solver、半径、候选或精度。只有有界有限向量才直接把b0+delta的精确有理值RN32一次，创建至多一个checkpoint。

F32存储后独立核全部2271个精确logit充分界、[-700,700]、原完整R4、|Bstored-b0|<=1/2及每个非B原字。原连续LP向量的4690个精确slack/盒/量化reserve另行统计，全部违反索引和最负精确反例保留，原数据与向量足以完整重放；不把求解器容差当合格。stored posterior通过才给有限理想保护资格；status1不否定独立已证可行，但始终不声称离散最优。

## 6. 预算、保全与后续

计划沿用单scientific child CPU45/46、wall60、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、affinity1、nice15；内部40CPU/55wall。未计时，不声称大于原50的工作必定完成。调用LP前要求已用CPU<20且wall<30，为12秒求解请求和完整后验留余量；不满足即保存有限资源拒绝，不缩数据、增时或重跑。

H解码、最多4542端点和2271个候选精确点积是新数学计算，必须实际记账。0 NumPy Actor/GEMV/exp/sigmoid、0训练/新H/DP。既有实际baseline分数读取不算新forward。所有输出每件4MiB、合计8MiB；失败也保存INTENT、计数、实际异常和已产生原件。科学封套不将父子进程限额冒称aggregate CPU/memory硬限制。

新候选只有理想资格。后续须绑定其实际SHA，在同平台用原Actor全部2288行复核：2271保护目标全通过；17无约束原失败行的变化也全报告。若任一保护失败，保留并拒绝采纳，不追改候选。NDU/law/Reset、真实价值与OOS仍独立，不能从标签或动作直接继承。

匹配传统训练必须从同BP4初始化、同B49/固定Q/原R4/eta、同2271个目标与保护条件出发，固定优化目标、步数和最终迭代，不能选最优中间checkpoint或用旧matched161/T替代。标准CE平均损失与本LP的硬保护/minimum-edit目的不同，需要明确报告；降低loss不自动代表满足全部保护。训练源码/预算另冻结，不包含在本次一次LP预算中。

这份方法、源码与准备包不授权执行。必须在完整pins、资源封套、入口和实际输出收集合同审阅通过后执行唯一新key。原两unknown云任务、旧失败b980配对结果保持原样。

技术拒绝界：保存H的精确分子/分母至多128位且|H|<=1，原两头系数绝对值<=16；solver向量需有限且各元素绝对值<=2才创建候选。这些是有界处理条件，任何拒绝不等于原问题不可行。已用过的 loaded-libc cache 只为 threadpoolctl 的真实库存查询提供现存 libc；不替换线程数函数。Python audit 禁网络/额外进程/SDK，数值库实际线程数在LP前后检查为1，未声称这些快照等同内核线程历史硬隔离；硬CPU/内存是原进程限额。

## 执行前 v2 保全修订

v1完整源/入口/协议/封套已Library保全，科学执行0。v2仅修复失败记录：完整alias组与全部成员/界/见证继续保存在EXACT_H_ALIAS_GROUPS.json；最终RESULT只引用该文件pin、失败组总数及全部失败位置，避免重复嵌入全部组而超过131072B。local supervisor用scientific.get("status")保存缺少status的异常终态。原12数据、数学约束、计数、唯一key、最多一次LP/一个候选和全部预算不变；不重算任何科学结果。
