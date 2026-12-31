# 独立 root-local producer / saved reader 合同

## 1. 身份与授权

新 operation key：ndu-four-coordinate-control-gradient-local-29c21622-v1r1，producer与reader分别追加后缀-producer、-reader。runtime_kind固定root_local_process；不写成GitHubActions、H、Colab或其他scheduler。原687da1ee源和失败actual保持原字，不复用其输出目录、review或成功身份。

数学源和来源/预算变更仅在本包。physical原字、六算术核、原FIXED_INPUTS保持。SOURCE_MANIFEST.json的actual=null且author_approved=false；这两个字段不是root批准。正式root review必须由root另写，其approved=true、mode、冻结source manifest SHA和完整输入SHA都被运行时核对。

producer review的producer_observation=null。reader review必须包含该producer真实的完整外部观测；不能用producer自报passed替代。模板始终approved=false、实际字段null。

## 2. 两个独立进程

producer argv：
RUN_Q4.py --out ABS_PRODUCER --source-sha MF --review ABS_REVIEW --review-sha REVIEW_SHA

reader argv：
READ_Q4.py --out ABS_READER --source-sha MF --review ABS_REVIEW --review-sha REVIEW_SHA --producer ABS_PRODUCER

正式命令由root固定为两行：第一行set -o pipefail；第二行由timeout --signal=TERM --kill-after=5s 210s，python3 -E -s -S -B -u及完整argv组成，stderr重定向到独立外部文件，再pipe到tee保存完整stdout。所有路径由shlex逐参数引用。cwd=/、shell=/bin/bash、login=false、tty=false。精确形状由q4_local_origin.expected_shell核；其函数不用于作者运行。

normal模板的cmd保持null。必须先将argv的每个占位字段换为真实值，再对实际argv及stdout/stderr路径调用shlex.join／shlex.quote生成命令。不得在一个已对占位符加引号的shell串中做字符串替换；该做法会与真实argv重建的精确shell不一致。交付只生成模板，不填写root批准或执行字段。

root保存最初exec_command请求与返回、所有write_stdin请求与返回原件。仅接受同一个真实session、空chars只读poll、唯一exit0终态、所有返回output拼接逐字等于tee stdout。stderr必须完整读取且为空。响应中的有限wall_time允许浮点，但数学JSON禁止浮点。u64/纳秒等整数在Python原JSON中精确保全，不经JavaScript number重写。

reader自己的外部exit/full logs由root最终独立准入；reader不能签自己的外层成功。

## 3. 新资源合同

每个进程独立：

| 项 | 固定上限 |
|---|---:|
| 协作work | 120秒 |
| close | 首次进入关闭时起最多60秒 |
| 绝对内部wall | 启动后180秒 |
| CPU soft/hard | 90/120秒 |
| RLIMIT_AS | 768 MiB |
| RLIMIT_FSIZE | 40 MiB |
| 单个完整artifact | 32 MiB |
| 完整新输出总量 | 512 MiB |
| 新输出文件数 | 256 |
| RLIMIT_NOFILE | 64 |
| CPU affinity | 一个已有CPU |
| nice | 至少15 |
| 外部timeout | TERM于210秒，5秒后KILL |

这不是旧497e的80MiB profile。768MiB是程序实际设置并保存的RLIMIT_AS，不宣称存在工具级memory512MiB。外部210秒也不冒充内部180秒保证。

工作alarm先发布完整不可延长close_state元组、安装硬退出handler并arm，再抛异常。普通失败同样在保存ERROR前进入该绝对close合同。工作过期后不再调用新构图/求值入口；既有写入和source/readback保全可在close期限内完成。重入使用同一或更早的截止，绝不延长首次关闭。硬退出只保证已fsync的前缀和平台/外部日志，不保证最后manifest、receipt或archive来得及写完。

## 4. 固定完整工作量

13张物理图，每图564节点814动作：共7332节点、10582动作、1352Flow、5408atoms。

数值表为baseline主beta fixed-own/optimal/selected-own三表，beta0三表，以及12个位移主beta fixed-own表，共18表、10152值节点、14652动作槽、1872 risk intervals。每interval两次point，共3744point。Q6两点、截断补充一点、随机费用内外两点，共加5point：总3749。

主beta的15表产生3120个根；五个补充点各一根；moment和reverse各6个选中Flow，每Flow对S两端各一根，共24。总3149次构造。KernelBudget容量4096并逐种explicit operation计数；排序、Fraction内部gcd、Python执行数不是这些计数。

无额外FD重放：12个位移值就是登记的12个完整图。无新physical local VJP；总primitive JVP只与scalar NDU累计一次。beta0有数值表，不另冒充已运行beta0完整方向检查。

reader全部square检查零isqrt/零求根，零producer/physical builder导入。它核完整图保存的等式；不是调用build_graph重新生产图。16个negative各为完整已生成对象的单一固定变异，非no-op重建后调用相应独立保存验算。

v1r1负例的两条LRU缓存只减少重复解析和解码；每次base/donor使用仍读全原件、核pin/EOF/token和完整原字相等。producer用递归路径复制，reader用独立逆序父栈重建；所有Nxx仍保存完整JSON，reader与标准完整canonical编码逐字比对，之后调用原数值verifier。原16例的顺序、内容、non-noop门和全部正例未变。

## 5. 空间、位长与不保证完成

primitive作者给13图raw JSON的208MiB保守结构上界，本包保留该原证明。这不是本包所有文件的总量；18表、根见证、导数、16个完整negative、source与关闭原件另计。

所有数学Fraction在每个接口处有8192bit约分分子/分母上限；Q96内部整数上限32768bit。原physical输入上限64bit、保存primitive上限512bit；参数注册仍13点。合法输入并不自动保证所有中间值都在帽内；超帽是保存前缀后的明确失败。

单个完整wire在32MiB门后写入。每次尝试在open/write之前以一个完整元组预留全部请求bytes和一个文件名槽；O_EXCL、write、fsync或readback失败都不退款。失败后的ERROR/FAILURE_PROCESS也必须使用剩余额度，故已写但未纳入成功清单的partial文件不能绕过512MiB或256件上限。成功清单另记实际完整bytes；成功关闭前要求预留集合与成功集合一致。超过上限即拒绝，不截断、不删case、动作、prefix或negative。内存中的物理图与全表按theta释放；reader逐文件读取，不将全部数学raw或13图常驻内存。baseline同时复用需要的表，完整结果都落盘后才释放。

这些是受审程序的资源上限，不是未经运行的完成时间或内存测量，也不是由宽松逐文件上界推出的“必在512MiB全部完成”定理。完整固定产物如触发帽，本版必须失败；不得为了完成而自动扩大帽、删原件或继承父actual。根可在读源后决定是否接受这一有界首次运行。

设source namespace含S件（含manifest），producer完整成功目录恰S+70个文件。S<=64，因此总件数最多134，小于256。40个数学文件、16negative和12个metadata payload全部在OUTPUT_MANIFEST，另加OUTPUT_MANIFEST/RECEIPT本身。reader核确切集合，不只核存在的文件。读取producer总量门也为512MiB；源树/producer目录文件只读，new reader输出另create-only。

## 6. 结果与关闭门

必须同时满足：

- root批准的完整source/input身份；
- 真实进程exit0、唯一终态、完整stdout/stderr；
- PROCESS COMPLETE、preservation_errors空、elapsed<=180秒；
- source每件before/after pin与token不变；
- 所有payload与manifest、receipt、result和外部stdout语义完整一致；
- JSON pins、source before/after、stdout/receipt以严格递归类型比较，禁止以true/false替代1/0；
- producer 40个数学原件、16变异和所有注册点都齐；
- 独立reader全部正关系通过，16非no-op负例逐个精确拒绝；
- producer所有文件/目录在reader前后全字pin/token/EOF不变；
- root另核reader自己的外部生命周期与所有输出。

任一缺失保留FAIL/HOLD。局部已通过字段、输出flag、self-observed PID或hostname都不单独证明实际执行身份。

## 7. 归档与保存

source ZIP是完整flat namespace、含SOURCE_MANIFEST；安装只做SHA/CRC/AST/逐字复制，不导入候选。运行时完整保存source_originals。

producer和reader各自有完整OUTPUT_MANIFEST及RECEIPT。root收集时可按manifest用标准库打包原字；归档不是数学再运行。reader保留完整原producer索引、before/after与逐件读pin；原producer文件必须随整项交付保全，不能只上传reader摘要。旧497e实际和本source-only状态分开。

本包冻结前独立生命周期审阅提出Q4-L01、Q4-L02和Q4-L03：分别为失败写入未预收费、部分来源关系的bool/int宽松相等、构造失败分支重新arm一秒可能延长原关闭期限。修前3件完整原文及逐字patch保存在交付provenance。本版dispatch先持有唯一Clock再初始化，Runtime构造失败仍沿同一Clock关闭；不发布新一秒期限。未执行的故障路径对照不记为actual通过。原13点、18表、16数学负例和资源上限不变。

## 8. v1r1失败观测

工作信号先进入原不可延长关闭，再尽力记录实际callback signum、monotonic_ns和工作阶段。FAILURE_PROCESS保存该记录或null、失败保全时的elapsed/process CPU纳秒、rusage的F64 hex秒数与Linux KiB，以及写本记录之前的预留／成功账本。诊断不可用时单列available=false，不把诊断异常冒作原工作异常；旧687d没有signum，仍不可追认其超时来源。成功PROCESS/receipt的schema与门不变。

全部诊断仅在原时限内尽力保存，不刷新计时器，不启用新科学调用。失败后不执行保存reader；root须先取得本次新producer完整成功身份，才可派发独立reader。优化的实际收益需新原件支持，本包不预保证本次工作会在原帽内完成。
