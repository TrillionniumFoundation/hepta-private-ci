# Active-set v2 独立 saved reader：完整源码同行审阅

## 当前状态与责任边界

**结论：ADMIT_CONDITIONAL_SOURCE_ONLY。** 最终受审源码MF为6,296 B / `4a345bd3ee6ccc6e6724c4625b2c00f87c0945461f465b436c43d89c43dd0684`；完整SOURCE_ORIGINALS.zip为257,027 B / `8c848455f77fb61e9b972bb76d3b043ea3bc4510680c2bfe903fc3f70dcb08a3`。39 payload、40成员、展开251,603 B；八active最终正文60,127 B已经全文读过，最终全部原字与保全读本/精确差分一致。所审范围无新增确定must-fix；AR-B01源码修订闭合，但未实际触发时钟或运行reader。完整源码12个AST含历史原件，不把AST当语义审阅。

作者完整21成员delivery ZIP也已独立CRC/SHA/EOF对照，含producer v2r1整包。91项全源码字节/AST关系与104项最终来源/字段/normal/交付关系独立通过；这些195项都是元数据检查，不是算术案例通过。草稿、最终源码和所有交付原字分别保全。

本 reviewer 是 producer 的作者，**只对 runtime_hia 独立编写的 reader 作第三方源码审阅**，不把本报告称作 producer 的独立 peer。producer 当前唯一新来源为 8c4330d478ee12b92df96cbb09ea15d7a66b6106b2ac7c6bfaf6e17c3538d418；旧 bb509 包及其 AS-B01 保持原字、未运行。理论 47d227 已有独立理论 peer，本轮不重复授予全理论证明资格。

本轮只调用文件读取、SHA/JSON/AST/ZIP元数据检查与资源整数加法。未 import 或执行任何 reader、producer、Fraction 算法、isqrt、数学检查器、H、服务或 Git。

## 全文范围

| 活跃模块 | 完整审阅内容 |
|---|---|
| `source/asr_exact.py` | 精确类型、JSON、规范 Fraction、有理中间值位数、Q96格点及端点平方 |
| `source/asr_inputs.py` | 完整输入来源、20例顺序、61原子、原 candidate_q、不可拆分的值组 |
| `source/asr_support.py` | 独立 pairwise C、所有前缀、符号安全KKT条件、唯一正支持 |
| `source/asr_case.py` | 选中前缀全字段连接、规范根、qhat、值/q/τ、law/h/β导数与退化分支 |
| `source/asr_core.py` | 固定全部pin、逐例全部关系、精确计数、完整输入字节入口 |
| `source/asr_suite.py` | 十六个完整变异、确定拒绝码、保存顺序、失败边界 |
| `source/asr_host_io.py` | 全源与全输入读回、文件和目录身份、分角色帽、create-only与不退款预留 |
| `RUN_SAVED.py` | 四root flags、独立原件绑定、资源限制、数学入口、关闭、源/输入后像与模块路径 |

初读八份正文合计60,088 B；最终版合计60,127 B。第二读本仅修改入口两句和 producer MF 常量/说明，其余六个活跃文件原字不变，最终冻结版与第二读本相同。准确读本、token、字节数和SHA列在对应READBACK与READSET中。文稿、机器字段合同、root review模板、来源表和结构计数也全文读取。

## 1. 规范类型和独立根核验

`asr_exact.same` 递归比较每一层的精确 Python 类型，字典键集、列表长度及元素逐项相等，故 `False` 不能替代整数零。整数元数据另外使用 `type(x) is int` 和有限上下界。所有数学JSON拒绝浮点与非有限常量；`1e999` 不会通过浮点解析变成 inf。重复键也拒绝。

有理数必须是两个十进制字符串，整数往返相等、分母正、Fraction约分后分子分母仍与原串一致。它拒绝前导零、负零、空白、额外正号和未约分表示。单串2500字符与8192 bit检查是输入/约分结果门；Fraction内部临时乘法可达到两个操作数位数之和，不能把它表述为每个临时分配都限8192 bit。

`square_witness` 从已核常数派生 radicand，要求非负Q96格点。只接受两种情况：两端相同且平方精确相等；或相差恰好一个Q96 tick且两个平方严格夹住 radicand。非负轴平方严格递增，所以这唯一确定规范区间。这里无 sqrt/isqrt、Newton或精度循环；AST进口表也未出现 producer 或旧checker导入。

仅形状schema不能代替这些数值关系。每个根的 bits、radicand、两端均被核验，不能只核保存摘要或相信 producer 自报精度。

## 2. 全输入、全前缀与独立矩

完整字节入口先锁最终3ac15输入，而不是只比较20个名称。`document`连接原输入、b972 MF、47d理论与外部期待来源；固定case顺序、全部原字段、61坐标逐项核验。原 candidate_q 保留原有限导数域：正β严格球内，β0精确等于p；它既不替代新qhat，也不参与支持选择。

保存值组必须组内同值且原下标递增无重复、组间严格递增，全部组恰覆盖原坐标一次。相同值不可能拆成两个严格递增组，遗漏或复制原子也不能通过。前缀第k项必须是前k+1个整组的原下标并集，长度和保存数组完全对应。

reader 主计算为

\[
C=\frac{1}{P}\sum_{i<j,\,i,j\in A}p_i p_j(v_i-v_j)^2,
\qquad P=\sum_{i\in A}p_i.
\]

它随后独立核中心一阶矩为零、中心二阶矩等于C、原矩相减也等于C。producer主路径是raw S0/S1/S2相减；reader没有调用这一路计算。完整原矩、P/m/C/r/M/H/Z、所有centered值、逐坐标条件和拒绝理由都作严格类型全对象比较。

正β先要求M>0，再用带符号条件：活动c≤0自动通过，活动c>0要求MP²c²<H；非活动必须先c≥0再要求MP²c²≥H。没有只平方而遗漏符号的分支。等号留在非活动侧，故零权重不冒充正支持。M≤0仍核完整常数和全部诊断，但不对负Z求根。全部保存前缀必须恰有一个admissible，并与selected索引相同。

β0仍保存完整前缀诊断，仅全支持合格，passed为null，不拿M>0门套退化球。固定输入及全部前缀给出20例、61原子、40前缀、127条件；这些元数据已重新按固定输入数组和规范串分组核对，不曾运行支持算法。

## 3. 值、qhat与导数

正β分别核R=M/H与Z=MH两个规范根，值直接用m+hβ−sqrt(Z)两端；不通过qhat目标或条件数较差的τ反求值界。β0只有h(h+Cfull)单根，供右侧β导数。固定根见证数19×2+1=39；这不是任意问题的固定复杂度声明。

τ派生区间是原根与已证τ≤β的交集，保存原根未被覆盖。q区间为原仿射式的像与已证[0,1]相交；这只是包围区间收紧。qhat按下端τ原式构造、未裁剪归一化，并核三种散度身份、非负、和一和严格球内余量。reader还核qhat各坐标位于对应q区间。名义生成law仍为p，q是价值导数/风险最优权重。

law导数固定在Σdp=0切空间的gauge：−(q/p)²/(2τ)。reader使用q上端及τ下端形成负下界，反向选择形成上界。β导数h(1−β/τ)在τ>0递增；h导数β−τ/2−β²/(2τ)在0<τ≤β递增。它与producer的−(β−τ)²/(2τ)采用不同代数写法，精确Fraction结果相同。

τ下端零时，值/q依然核验，law.values、beta.interval、h严格为null，不添加epsilon。β0报告p价值导数、v切向law导数、零h导数及右侧β导数，不声称双侧可导。源码分支存在不等于该分支已经在固定案例中实际覆盖；目前全部案例尚未运行。

值宽度状态与导数状态分开。LOCAL_WIDTH_MET只对应1e−6值宽度；任意格式/KKT/平方失败会拒绝，不能改成BUDGET_HOLD。规范直接Q96区间理论上不超过一个tick，也不能从这条源码证明实际墙时或内存一定够用。

## 4. 十六项负例的语义顺序

| 变异 | 注册拒绝码 |
|---|---|
| 缺完整case | RESULT_INVENTORY |
| 拆同值组 | GROUP_VALUE_ORDER |
| 非最低前缀 | PREFIX_WHOLE_GROUPS |
| 改P、改C、改M | PREFIX_COMPLETE_RELATIONS，各独立一项 |
| 选择含零边界的全支持 | SUPPORT_UNIQUE_CERTIFICATE |
| 破坏qhat概率 | CASE_COMPLETE_RELATION |
| 非Q96端点 | Q96_GRID |
| 非平方却折叠根区间 | Q96_CANONICAL_SQUARE |
| 反转根区间 | Q96_GRID |
| 用q替代law导数 | CASE_COMPLETE_RELATION |
| β0伪造奇异τ根 | BETA_ZERO_ROOT_ROLES |
| 改h导数为正一 | CASE_COMPLETE_RELATION |
| False冒充零调用计数 | COMPLETE_EXACT_COUNTS |
| 改来源pin | SOURCE_INVARIANTS |

变异针对原已核正例，使用deepcopy后单独构造；原始正例不被改变。`omitted_penalty`用于矩与根负例，其输入为等权0/2、h=1、β=1/2；原C和M与指定错误替代不同，Z非平方，所以相应变异不会成为无变化负例。这个判断是纸面检查，不是运行算术所得PASS。

每个负例先写完整INPUT/变异RESULT，再调用独立verify；只有捕获指定Rejected且code精确等于注册值才通过。错误拒绝码和意外接受也先保存完整REJECTION，再使suite失败。不是用任意异常作为负例成功。变动位置是完整JSON pointer，并且汇总只列完整文件pin，未把十六份大RESULT嵌套进一份摘要。

suite至多17次verify，未重新调用producer。成功52份数学原件。所有负例现在都未执行；本审阅不把预期拒绝码当成已观察结果。

## 5. 来源门及其实际权限边界

core只接受固定3ac15、b972、47d和唯一8c433 producer MF。不能传一个自洽的兼容SHA绕过来源。完整RESULT.source_invariants与根提供的expected表逐字段、逐类型相等。纯verify(document,...)本身不证明输入字节；正式入口调用verify_bytes绑定完整原输入。

entry全读自己的MF/全部成员，再保存source-before。root review必须是精确schema、passed=true、四个具名flag全true；绑定reader MF、producer MF、producer RESULT、producer actual admission完整pin。源内模板这些flag和passed全false，未知实际RESULT/admission及reader自身MF为null；源外最终模板只填入实际冻结reader MF，其余两项未知实际pin仍为null、四flags仍false。

actual admission原文被完整复制和pin绑定，**entry没有重放H status、分页stdout或归档**。因此条件准入依赖root事先确实核完producer完整实际来源，不能将一个自行制作的admission文件加四个true当作证据。当前这不是完整host carrier，README和资源合同明确保留了此边界；未据此判为数学reader必修缺陷。

源后像核全文件字节与token，输入后像核每个完整原件及token，另核所有已加载独立模块路径；任何producer或旧checker导入均拒绝。文件必须owned/regular/nlink1、真实非symlink父目录、完整size/SHA/EOF；source目录集合也精确封闭。ROOT review与来源原文中的u64保留Python整数，不经JS重序列化。

## 6. 有限保存与关闭

独立逐角色加总，包含一个失败前缀，得到63个文件、59,606,816 B；相对64文件/64MiB硬帽，字节余量7,502,048 B。该表已保存为资源算术原件，数值与作者文稿一致。固定20例每次pairwise项保守上界322，17次最多5474；这只是有限结构上界，不是运行时间保证。

Writer在创建前登记路径槽及完整字节预留，partial写失败不退款；每个角色O_EXCL一次。文件全写、fsync、直接父目录fsync并全字读回后才记durable_written。每个新目录先同步其父目录。路径最多四段、UTF-8最多192B；完整数据超过角色或总帽就失败，不删除、截断或跳案例。

64MiB是raw逻辑内容帽，没有ZIP创建。未来宿主若同时保存raw、ZIP、manifest、日志及传输，须另外列完整峰值，不能挪用这张表假称全任务64MiB。

草稿01的work alarm只raise，finally才进入关闭时钟，留下unwind窗口；根指出AR-B01后，草稿02在alarm抛出前和outer except格式化前各新增一次close_clock。去除这两句后完整入口AST与旧稿相等。close_clock保持once-only，截止取min(START+180s,now+60s)，finally不延长；关闭alarm直接os._exit(124)。旧草稿完整保留且未运行，不标记为实际失败。

CPU90/120、AS256MiB、单CPU/nice15、120/60/180秒及文件帽都是失败限制，不保证所有固定例完成。硬截止可能只留下已fsync前缀；绝不预填完整receipt或归档。启动前、参数错误及宿主异常仍须由独立host lifecycle原件保存。

## 冻结身份及最小实际准入条件

最终 normal 为1,444 B / `dc282e3bece49e3362842bd1695ec1c82bce6478b4344ab3962df56c1575f117`。与源内template相比只有reader MF占位符被替换，七项参数与入口parser精确相同；review SHA仍为显式待填占位。ROG、/usr/bin/python3、-I/-B/-u、新任务root/key、210秒/512MiB/单CPU/nice15均一致，没有假云运行或增加child预算。它目前不能直接作为已批准执行请求。

1. root完成8c433 producer实际运行及完整原始source、normal/start/status/所有日志/receipt/archive准入；未成功或来源未闭合不得将四flags写true。
2. 将已核producer MF、原RESULT和根实际admission原字装入指定输入路径，填根review实际pins与SHA；完整安装本reader40成员源码，不增加未审模块。
3. root审阅外层保存/归档/运输合同；本包只有child，没有installer或H lifecycle重放，不把64MiB raw预算当完整宿主峰值。
4. 唯一一次独立saved实际运行，保留52份数学原件、元数据与失败前缀；最终全档准入后再报告实际正例和负例结果。

当前结论只准许继续上述来源完备的实际准备。没有实际PASS，没有性能或浮点误差资格，没有共享模型训练或外层全局策略结论。
