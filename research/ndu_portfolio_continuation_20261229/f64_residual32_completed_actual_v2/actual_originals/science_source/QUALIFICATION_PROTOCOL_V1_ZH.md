# F64 residual 固定32调用资格协议 V2

状态 SOURCE_ONLY_NOT_AST_OR_EXECUTED。当前只有完整源码、人工逐式检查、UTF-8/行数/SHA/JSON 元数据核对；没有 AST、导入、fixture 构造、enclose_residual、reader、参考数值、求根、原生或模型调用。实际执行只由 Runtime 在 ROOT 审源及具体 RUN/环境门后进行。

## 1. 科学目标与原件边界

V2 保持 core/ 的23件闭包规模和旧文件名/名义API，核心仅采用 ROOT 已独审的整数 log 递推，元数据和方法据此重冻；固定输入、手锚及两份 Rust basis 逐字未变。原V1全部87件及原ROOT两份旧审阅保留为历史，旧审阅不冒称批准当前V2。新数学核心独立30项评审为 blob 59583c58ad9229de09a4ba230fa468a14b9338cf；本次完整资格/运输接线仍待ROOT独审。

固定10P、22R，顺序和完整名字沿原 FIXED_QUALIFICATION_PLAN。每例恰一次原 enclose_residual；不重挑点、加案例或重试。原两 fixture factory 各一次，未来实际构造32个输入；这两次构造与包导入单列，不冒充0工作。所有32份完整有类型输入先 create-only 写入并逐字读回，再封 INPUT_SEAL，才进入第一个调用。每次调用后与阶段结束各再做有类型快照，共96次输入快照。

原输入是精确 F64 整数位字，所有正例都是人工合成点。没有真实 native 输出输入；native_origin/model_error/probability_projection_error/physical_cost 保持 null，execution_authority 保持 DENY_ALL。旧 numerical_error_bound=None 不回写。

## 2. 调用与拒绝

普通调用使用4096 primitive帽与分配时刻加5秒的 monotonic deadline；原 Work 的开始可能稍晚，所以不会请求晚于该开始加5秒的截止时刻。R21仅 operation_limit=1；R22仅 deadline_ns=0。R01–R21须是确切 ResidualError 且 code 全等；R22须是确切 ResidualDeadline/DEADLINE。普通 ValueError、系统异常或资格阶段截止不能算预期拒绝。

R21固定 attempts=2/completed=1；R22为1/0。10个返回须 completed=attempts≤1643，实际各 kind 总和等于 attempts。全部32尝试最宽上界为32×4097=131104，不将此上界冒称实际值。原 elapsed_ns 只截至 finish 快照，不含全部结果构造/最后门/调用方留存；另存 caller elapsed，仍不称 host费用。

每例先保存 ENTER，调用只出现一处。调用异常先保存原异常对象及 traceback，再做时钟/分类/诊断。只有恰好匹配并已完整保存的预定拒绝才作为正常科学结果解除；任何未预期异常立即阻止下一候选。每个已完成/部分输入、返回、错误或写入残件都保留；not_completed 明确列出未完成范围，不能补造完整32。

## 3. 返回原件与首错

正常返回先保存原 RESULT.mne 和 SOURCE.mni。q_capture 从实际名义 ResidualEnclosure 的全部20坐标、source_words及upward word独立构造规范编码，只用于实际对象到原wire的逐字身份关联，不是数学oracle，也不调用原wire helper。相同则保留一份原wire和真实相同SHA；不同时额外保存 OBJECT_FIELDS.mne并失败，不删原wire。

Fraction不写十进制JSON，不调用repr或pickle。MNE1包含完整既约有理数，最高3MiB；单个字段编码结构与20坐标最大长度另核2621773B。非法输入（True、list、空原子、宽字等）不能被强行变成合法MNI1，原INPUT.json保存其类型区别和精确hex整数。

原错误的code/work及有界原traceback帧保留；不调用任意异常的str/repr或格式化参数。诊断最多16帧，长路径/函数名显式截短，未知消息不执行格式化；仅BaseException内置args中的单个原str可按128字符复制，截断标记保留。原异常对象与原tb在进程中保持直到重抛；secondary最多8项并记录丢弃计数。磁盘、内存或输出流同时失败时，不保证新诊断文件能持久化，不把best-effort写入说成原件必然存在。

所有失败路径中的exists检查、文件操作、诊断建构和关闭都在Failure.attempt保护范围内。已经写出的原件不覆盖。当前例结果留存可在阶段到期后以emergency方式尝试，但不得再调用候选/reader；剩余树时限负责终止，原件仍按容量收费。

## 4. 封存和独立reader

完成32次后，核全部输入、源码与模块来源前后相同；封138个case原件的CANDIDATE_SEAL并逐字读回。此前q_reader/q_decode/q_math/q_relations/q_anchors/q_fixed_inputs必须未导入。原core已加载其定义，这是实际必要依赖，不声称所有数值模块不存在。

只有封存后才导入独立reader。reader不引用原残差/算术/超越函数/位字解码/编码/fixture模块，不调用同一sqrt、log、原生solver或新求根。它从已保存字节独立解码MNI1/MNE1：固定magic/version/长度、20坐标、最短大端整数、互素正分母、无负零有理数、可空字段位置、无尾文。原F64负零在MNI1逐字保留，与其有理数值0明确区分。

reader的固定输入蓝图单独逐字描述32例类型和位字，非调用原factory。均值与方差用原始一二阶矩，不用候选中心矩helper。sqrt仅通过平方不等式、96位格/邻格检查证明端点包围；不调用isqrt。risk/H/RHS/residual/导数帽/根盒/绝对误差/向上F64字均核精确有理关系和前一位字最小性。log大分支不重算同一正项级数；其可信度沿原严格证明与独立源码门，补粗通用不等式。

P01–P05用手写解析根/误差；P06用(8e+2)^2与5的两侧不等式；P07小分支精确有理端点；P08–P09用已知零根、原位字及最大误差。P10仅核原声明粗符号/尺度及区间关系，不把相容性称高精度独立超越函数oracle。新reader不构成对任意IEEE实现全舍入证明。

## 5. reader工作与位宽

Reader独立Audit记录source-level check、rational、add/negate/multiply/divide/compare/absolute、wire field、整数/F64解码、canonical gcd、固定输入蓝图/标量、元数据读/身份等逻辑操作；硬帽40000，首个超限尝试至多40001，异常后不继续核验。此口径不是core Work、CPU指令或真实费用。

固定循环最多32例、138 case身份、10×20=200坐标、200次规范gcd、≤140次F64解码；没有数据驱动求根/级数迭代。每个Fraction整数字段≤524288bits；reader在交叉乘、分母积、平方及Fraction构造前设4194304bits上界。一个有界大整数调用不可硬抢占；每个Audit入口与各阶段检查持久monotonic时钟，外层树监督仍是必要门。源码/元数据读按各文件4MiB、源总16MiB、树768项有界；它们不伪装成科学primitive。

## 6. 文件和容量

ARTIFACT_CONTRACT_V1.json逐名列出274个允许名称及单件帽；正常恰153件（138个case原件+15个全局文件）。32输入、32ENTER、32CASE及最多22ERROR每件16KiB；二进制SOURCE每件128B，RESULT/异常OBJECT_FIELDS每件3MiB。普通全局文件/失败记录/manifest每件256KiB；单文件系统上限4MiB。

正常总上界按单件帽为37324032B；代入MNE1数学最大长度则32084482B。一次意外拒绝例返回最多使返回数增至11；首个字段失配最多额外一份OBJECT_FIELDS，随后停新调用。以11个RESULT、1个OBJECT_FIELDS、11个SOURCE、全部预定小JSON、18个全局允许记录和1个case失败记录同时取帽，保守总上界44664192B<64MiB。此为固定控制流/冻结core合同下容量；任意超合同对象不被无界repr或无限写入。

所有write先计入文件/字节预算，失败/部分写入不退费。SCIENCE_MANIFEST或FAILURE_MANIFEST通过固定点计入自身字节与文件数，其self SHA由外部ECHILD后collector提供，不能自指伪造。若较早成功manifest后又发生最终保存/输出/时限失败，保留它并追加失败件；它的较早status不能替代最终exit和外部验收。

## 7. 资源、入口与最终门

固定Linux/Python3.12、CPU affinity1、AS512MiB、FSIZE4MiB、CORE0。科学阶段180秒（包括输入准备、全部32调用、reader和正常留存）、整树240秒、外层300秒。原core每次5秒是合作式检查，不承诺每个合法大整数路径都能及时成功。若任一固定例超时，保存失败，不换例或加时。

入口为 python3 -I -B qualify_f64.py --source-root ABS --source-freeze ABS/SOURCE_FREEZE_V1.json --source-freeze-sha256 PIN --output FRESH_ABS。只有源码实例和具体解释器/外层supervisor绑定后才是可执行RUN；本包不伪造环境/aggregate实测、PID或工作目录。

资格进程无子进程设计，但不能自行证明全树ECHILD。TERMINAL_GATE的process_tree_quiescence为null，只有Runtime独立subreaper/整树监督能核真实退出、清理和ECHILD；其身份、资源门、stdout/stderr帽和收取合同另冻。不能仅凭写出QUALIFICATION或打印PASSED视为完成。最终必须exit0、未持续到期、正常153件完整且无FAILURE/PARTIAL、全量SHA/容量通过、外部监督passed及ECHILD，再由只读actual独审接收。

## 8. 明确保留的未覆盖

R22只覆盖预先到期，不称已做晚到期信号注入；没有逐个未设计的名义类型、资源参数、reward域负例；没有真实native来源、概率投影误差、自然校准、训练或质量改善结论。ROOT原数学/源码PASS、作者SOURCE_ONLY、未来固定资格实际、后续真实输入接线四层证据分别报告。

## 9. V2 精确接线与历史

当前 Work 闭集为原16类加 series_add/series_gap/series_multiply/series_quotient，共20类。资格reader与运输reader均按这一闭集核对，类别容量使用len(KINDS)。1643是新计算次序的成功纸面上界，4096原帽和5秒不提高。原P08期限失败、8进入/7返回及reader未进入的原件保持，V2不续写旧输出目录。ROOT当前源码审与唯一Runtime具体RUN门另列；没有运行本包来声称五秒性能改善。
