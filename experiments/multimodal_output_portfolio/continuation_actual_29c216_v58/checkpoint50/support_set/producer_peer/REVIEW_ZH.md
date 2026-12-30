# 概率对偶 active-set v2r1 producer 独立源码审阅

## 1. 结论与唯一适用身份

结论为 **ADMIT_CONDITIONAL_SOURCE_ONLY**。对下列冻结版本的四份活跃源码、完整数学分支、入口关闭流程及正式待审 normal 完成独立全文审阅后，没有发现新的确定必须修复项。AS-B01 的两处关闭时钟次序修正在源码层闭合。此结论不授予 producer、独立 saved reader、归档运输或 H 生命周期的实际通过状态。

唯一 producer 来源为 `repo_audit/probability_dual_active_set_producer_v2r1`：

|对象|完整字节数|SHA-256|
|---|---:|---|
|SOURCE_MANIFEST.json|5530|8c4330d478ee12b92df96cbb09ea15d7a66b6106b2ac7c6bfaf6e17c3538d418|
|SOURCE_ORIGINALS.zip|481420|ae9badcc618654d8384ff066a2eb264e73c9e92d8b26b21ab676801a7ac4758f|
|FIXED_INPUTS.json|13600|3ac15b232c7c3af9b416be0b2b722bcfe9193557bf69738cd5c243f5af9af982|
|共同 RESULT_CONTRACT.original.json|8137|aca4b955968d53adc493044036f955f2603b8b5515db2e21da74a5559657ae04|
|最终理论原文|18001|47d227d452ab182b8c5339d2bf283eb1f44acbb7bacdb1ef481bf4c5740e1273|

旧 bb5098 保持为因已知 AS-B01 暂停派发的源码，不称为已经发生的算术失败。原 b972 的输入、求解器、实际结果和宽度标签也不由本审阅改写。新包保全完整旧源码 ZIP、旧 MF 与旧 normal。

本审阅者是独立 reader 作者，不是此 producer 作者。双方共用经 root 同意的字段合同；producer 的原矩、构根和运行实现与 reader 的 pairwise C、端点平方实现分别审阅。共用合同和可互读的结果并不替代未来两次真实执行。

## 2. 全文范围和可复核材料

四份活跃文件合计 **33409 B**，全部全文读取，原字保存在本包 `active/`：

|文件|字节|SHA-256|重点|
|---|---:|---|---|
|RUN_PRODUCER.py|10462|c9e420da759f4ea84228fc0fb46cf582f63d2bc4b3f0a7ff4ab8c02c749e1e77|来源、资源、写入、关闭|
|source/as2_exact.py|5918|6161b0893fbc7d350940866f04eadc8ec472c65c3e729cac50c52805add47db2|严格有理输入、Q96 根、显式计数|
|source/as2_support.py|6576|e5863edc954ea5074ced53baa742e6e0b2356bb17a09c15bad4ce6d5c2b2d013|完整前缀、符号门、q 与导数|
|source/as2_producer.py|10453|bce5f8d8d11ed64e8879a0ee935ca1a60180bc71fc41f92ced538b2db7145392|20 行输入、退化分支、完整结果与失败 journal|

另全文读取最终理论、算法与边界文稿、接口文稿、资源合同、版本修订、完整 9322 B 差分、共同字段合同和正式待审 normal。机器 RESULT.schema.json 的完整字节保全，并独立核对精确字段集和逐行固定输入约束；不把 JSON schema 的存在当作数学正确性证明。

`READSET.json` 给每个读本的完整身份。`SOURCE_ORIGINAL_READBACK.json` 保留初次全档核验。`VERIFY_METADATA.py` 是本同行独立编写并实际执行的元数据检查器，只调用标准库的文件、JSON、AST、哈希和 ZIP 功能，没有导入任何候选源码。其 `METADATA_VERIFICATION.json` 记录 **150 项**关系：33 payload、34 ZIP 全成员长度/SHA/CRC/EOF/local 原字、4 AST、父版原字/差分、normal、字段合同、20 输入常量、reader 预期来源以及交付档完整字节。这个数量仅表示记录完整性；以下数学与生命周期论证是独立的审阅内容。

## 3. 输入域、完整原始案例与严格格式

`as2_producer.produce` 先核整个输入原始字节的长度和 SHA，再解析严格 JSON。`as2_exact.parse` 拒绝重复键、所有 float（包括 `1e999`）和非有限常量；整数与有理数的类型、十进制表示、正分母、约分和位宽分别受限。不存在用 Python 的 bool 等同 int 来接收计数或来源长度的路径。

20 个固定案例前 14 对象与原 b972 输入逐字段相同，9347 B 的原输入另以完整字节保全。新增六项对应非均匀常值、最小值并列、零阈值并列、阈值两侧近邻、排列以及极小正 β。旧草稿和最终输入只改变理论身份，数学行未变。新输入仅在既定 whole pin 下可进入，不允许临时增加案例来选择有利结果。

`parse_case` 的 n、概率、价值盒、h 和 β 条件完整；原 `candidate_q` 仍按原注册语义检查：正 β 严格球内，β=0 精确等于 p。它不进入新支持选择，不替换新 qhat。该来源/角色分离在函数的数据流上成立。

## 4. 支持集判定与唯一性

`as2_support.prefixes` 按精确 v 和原 index 排序，每次加入一个完整同值组。每一个前缀都保存，而不是遇到首个通过者就停止。结果包含每个原坐标的活动标记、c、lhs、rhs、关系名和拒绝原因。总 40 个前缀、127 项坐标检查是固定输入的完整范围。

producer 使用 S0、S1、S2 计算 P=S0、m=S1/P 和 C=S2−S1²/P。独立 reader 使用的主式是

\[
C=\frac1P\sum_{i<j\in A}p_i p_j(v_i-v_j)^2.
\]

展开两边可得它恰为 S2−S1²/P，C 使用原始概率质量，未多除一次 P。producer 没有把条件方差与该 C 混淆。P>0、h>0 导致 H=h+C>0。

正 β 下，r=(1−P)/P、M=hβ²−r、H=h+C、Z=MH 按原式精确计算。即使 M≤0，该前缀的原矩、全部 c 和 MP²c² 仍保存，但不构造根，也不应用需要正 M 的 KKT 比较。

对 M>0 的前缀，活动 c≤0 自动满足严格正权重；活动 c>0 使用 **MP²c²<H**；非活动同时要求 **c≥0** 和 **MP²c²≥H**。平方之前的符号门保留，等号属于非活动侧。完整并列组不会被拆成部分活动、部分不活动。拒绝代码按原坐标顺序记录。

数学上的完备性来自理论的概率球内极小点和严格凸性：KKT 给 q_i=τp_i(θ−v_i)_+，故正支持必为上述前缀；任何通过全部条件的前缀给出唯一极小点。程序在全部前缀完成后强制恰有一个 admissible，而不是靠扫描顺序决定支持。该检查能揭示实现/数据矛盾，不能代替未来实际计算。

β=0 不复用 M>0 门。此时可行域是单点 p，程序仍保存所有前缀，但仅全支持通过，坐标 passed 为 null，关系明确为退化专用类型。这一分支与正 β 的球内结论没有混用。

## 5. Q96 根、最优值与可行有理 qhat

`Arithmetic.sqrt_interval` 对 X≥0 取整数

\[
k=\operatorname{isqrt}(\lfloor X2^{192}\rfloor).
\]

因为 k² 为整数，k²≤X2¹⁹² 等价于 k²≤floor(X2¹⁹²)，所以该实现给出精确下取整根。下端 k/2⁹⁶；若下端平方等于 X 则精确退化，否则上端 (k+1)/2⁹⁶。中间缩放有单独位宽门，未使用浮点或近似判零。

正 β 对 Z=MH 和 R=M/H 分别构根，β=0 只对 h(h+Cfull) 构根。固定上界 19×2+1=39；没有精度重试。39 是当前案例数的结果，不是任意内层求解的固定成本。

最优值直接由 m+hβ−sqrt(Z) 得到，符号翻转时上下端互换正确，宽度至多 2^-96。程序没有用条件数较差的 τ 或 qhat 目标值重造最优下界。τ 的派生上界与精确 β 取 min，其原规范根仍保存；τ≤β 来自非负散度，属于合法交集。

qhat_i=p_i/P−τ_l p_i(v_i−m)（非活动为零）没有裁剪或重新归一化。它是条件分布 p/P 与真实 q* 的线段点，严格处于概率球内，并满足 d(qhat,p)=r+τ_l²C。`qhat_relation` 对归一化、非负、散度恒等式和正余量分别复核。最优 q 的区间才与已证明的 [0,1] 相交。qhat 被明确标为可行有理候选，未当成精确优化器或最优值下界。

值宽度、导数资格和执行预算分别记录。若精确运算触及 BudgetExceeded，入口保存不完整失败 journal，不能把它补成20行正常 RESULT。正常结果中的宽度状态也不能覆盖格式、KKT 或平方关系错误。

## 6. 价值、law、h、β 导数及退化边界

正 β 且 τ_l>0 时，程序分别保存价值导数 q、概率切空间导数 ell_i=−(q_i/p_i)²/(2τ)、h 和 β 导数。概率梯度的 gauge 与 Σdp=0 域完整标明，没有用 q 替换 law 导数。

law 下端选择 q 上端平方和 τ 下端，再取负；上端反向选择，非负比值保证方向正确。丢弃 q、τ 相关性只会扩大区间。β 导数 h(1−β/τ) 对 τ 递增；h 导数 −(β−τ)²/(2τ) 等价于 β−τ/2−β²/(2τ)，在 0<τ≤β 上导数为 (β²/τ²−1)/2≥0。程序的端点次序与这两个单调性一致。

τ_l=0 时没有偷偷补 epsilon、增精度或除零。值和 q 区间继续有效，law.values、beta.interval、h 同时置 null，状态为 Q96_TAU_LOWER_ZERO。此状态不表示概率最优值不存在，仅表示这一精度不能给有限除 τ 导数界。

β=0 的价值导数为 p、law 切向导数为 v、h 导数为零；风险导数仅是右导数 h−sqrt(h(h+Cfull))。程序保存根的角色和 `right_at_zero` 标签，不将其冒充正 β 公式或两侧导数。

最终理论的固定 Stop/折扣修正已全文核对：有限 max 与非负行和1的 continuation 映射保证非扩张，固定 Stop 一般破坏 cash 平移；折扣严格小于1才得到压缩唯一固定点。producer 只实现内层，不据此宣称全离散动作、连续控制、真实 encoder 训练或 HIA 原生接口已验证。

## 7. AS-B01 最小差分与关闭时限

唯一活跃差分为 `RUN_PRODUCER.py` 的两句：工作信号处理器在抛出 TimeoutError **之前** 调用现有 close_clock；普通异常分支在 `str(exc)` 和 traceback 格式化 **之前** 调用同一函数。删除这两句后，完整 entry AST 与旧 bb509 逐节点相同。三个数学模块逐字相同，既定输入、理论、字段合同、资源数值均逐字或精确对象相同。

close_clock 的既有实现先置 CLOSING，且仅首次调用设置闹钟，终点为 min(原 START+180 秒, 当前时刻+60 秒)。finally 的再次调用不能延期。关闭期再入 SIGALRM/SIGXCPU 直接 os._exit(124)，不会被外层 BaseException 重新转换成工作阶段。普通数学异常在抵达入口前仍受工作时钟；若这段展开未及时完成，工作处理器先进入关闭阶段后再抛异常。

这关闭了原先工作闹钟触发后、finally 之前无关闭闹钟的已知窗口。静态源码并不证明真实 OS 调度、信号递送延迟、不可中断 I/O 或硬截止时每个原件均成功落盘。入口只保证它已完成的 fsync 前缀；实际终态、stdout/stderr、关闭错误及资源使用仍须根的外层采集。正常请求的210秒上界与 child 的120+60秒合同比例明确，未将它改成无限重试或超时成功。

## 8. 来源、写入与失败保全

入口在 import 三份数学模块之前核 expected MF SHA、完整 all-and-only 文件/目录、每件完整长度/SHA/EOF 与路径/token；整树上限64 payload/1MiB。当前完整34件展开476800 B，处于该帽内。读取要求真实目录、无 symlink、owner、regular/nlink1，并用 O_NOFOLLOW 和前后 token 绑定实际文件；源码后核必须与前核完整相等。

输出为 source 树外新 namespace，mkdir/create-only；每件先按完整待写字节非退款预留，再 O_EXCL、file fsync、目录 fsync、全字读回。partial write 也占已预留预算，不返还额度制造额外输出空间。最多8种固定输出角色，每件3MiB，入口总帽32MiB；8×3MiB=24MiB 只是已列输出角色的内容上界，32MiB 是实际硬门。此数不包含后继 ZIP、H 日志或另一个 saved reader 的输出；需要外层独立记账。

RESULT 成功保存后，source-after 失败仍使最终 passed=false，不覆盖先前 RESULT 来掩盖关闭失败。receipt.durable_written 只列其自身之前实际完成的文件，避免自身哈希循环；receipt 写入失败也使 stdout 最终状态失败。发生硬关闭或输出帽失败时可能没有完整最终 receipt，只能据实际已写前缀判定。

未来 normal 只替换 task/root/key 为 v2r1，再填当前MF；工作、内存、CPU、环境与解释器边界未改。producer 函数的 source_manifest_pin 语法检查不能独立证明权威来源；入口全源核与 root 保存的实际 normal/start/status/logs 必须接上。独立 reader 的 expected_source_invariants 已静态核为相同五个完整 pin，最终实际还须根作独立来源绑定。

## 9. 有条件可运行范围与尚未闭合事项

本包可作为根后续受审小型 carrier 的候选算术入口，条件是完整安装与源身份、独立 output namespace、root 审查和真实资源合同先行闭合。固定调用为一次 produce、20案例、40前缀、127坐标条件、最多39根，无模型、native、HIA 或新增优化外环。

显式 Fraction 调用帽32768、显式比较8192、约分有理数8192 bit和根中间32768 bit均存在。它们不是 Python排序/Fraction内部gcd/系统指令总计，更不是120秒或256MiB内必完成的证明。超帽应保留完整实际前缀并失败，未来不能删案例、提高精度或静默改预算来沿用同一执行身份。

以下仍为实际待办，未由本同行填写：安装；一次真实 producer；全部源/输入/进程前后关系；完整 RESULT 与失败原件；归档 SHA/CRC/EOF；独立4a345 reader 的真实20正例及16完整变异拒绝；实际正常退出、关闭完成和完整原始 H 日志。root flags、actual 和独立执行结果均保持原始空值。

本审阅未执行 producer、reader、isqrt、模型、数学验证函数、H 或 Git。仅运行了文档/字节/AST/JSON/ZIP 元数据检查。结论不包含 HIA 原生资格、加速、通用参数域完成保证、全局策略最优或真实训练收益。
