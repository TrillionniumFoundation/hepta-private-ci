# 固定 affine→F32 单次后处理：最终独立静态审阅

## 1. 结论与固定身份

**无阻挡既定唯一后处理的源码缺陷。** 本结论是静态准入意见，不是22项控制、384次实际RNE或新候选质量已经通过的证据。

最终作者tree：85188e39cc8d34cbb831efedf1688cfef25ec651。主脚本 affine_rne_postprocess.py 为24,069 B，blob d4a070dc946ecd79746644e95e4adb09eaa31cd9，SHA256 be9d51643bbe210e0d8fac6632f00b69c1af4b4f3a328a5f4beff54ace91b264。已完整阅读524个分隔行（含末尾空行）及原69行RNE、执行协议、freeze、delta和delivery manifest六件。原RNE为2,541 B / 59b22bce2744b4e17376f6d386b70095cebb007fe566d32772ce858282b2c456，未改。

原数学快照tree95136326a272aca9bc2ff073e4d9d4418ba6f281，20,357 B / 4a7d643d383c3cc808f5e07fefbebe338ab1bd060376f8e14d36907db9e0a454已先全文读。逐非空文本和ceil(旧前导空格/2)核对表明，最终保留其数学内容；唯一已有主体增量是clock显式重抛Failure，另追加写出、资源、main及有界顶层错误出口。没有运行Python/AST来作该比较。

本次未读取actual归档、witness、summary或数组，也没有调用RNE、资格、旧solver、模型或云。所有数量以下均为源码规定/静态推导，不计为实测。原文件和ref/commit未改；审阅结果另保全。

## 2. 读取与证据接线

归档固定2,765,970 B / efad138bcaa85e86a703eaec5d858499de1b45a1a421741af83ee2e5f248f6aa。主脚本一次os.open完整读取、同fd前后stat、精确长度与SHA；后续ZipFile仅用内存快照。17名roster、无重复、ZIP_STORED、flag0、regular mode与无comment均有门。

只读取manifest、硬pin的witness/input/summary，以及从硬pin summary与manifest双绑取得完整SHA的trace。没有补造已知前缀余位。选取成员完整读取到EOF，由ZipFile核CRC，并逐身份核验；未声称逐个抽取旧源码成员或全部成员独立CRC，它们的原字节由整archive pin覆盖。

前后源码各一次完整读取，成功路径显式文件read共5次；读返回字节立即累计，close失败不吞掉此前读取费用。归档不在结束后再次全读，报告明确archive_full_read_after=false。read字节、内存成员读取、hash字节不等于物理磁盘/缓存/网络流量。

capsule42008B仅base64一次，五段实际解释为teacher/protect/parent/oldY/rowIDs：6400个F32与3个I64；36个D按hex dyadic解释。第六段parent-new32在整包身份内，但没有新32数值解码/评价。固定大小、逐段SHA与原row IDs均核对。

## 3. 原问题与精确数学接线

H按protect32后teacher12，K为128×44转置；P为原3行，Y为原KL存储3行。B=PK+[0,Dᵀ]，D在2^298单位上精确构造，指数门−56至−49，不经F64。

独立读取旧固定contract的problem_digest相关源码，确认header、K/P/B/Y次序、shape行、带符号小写hex规范分数与dual:none逐字规则一致。6532标量=5632+384+132+384。负数的normalized只移除确切2因子，零为0/1，得到与原Fraction规范相同的字节。旧run/lift结果序列化相关代码也已核对；没有重做旧求解。

optimum按3×128完整shape读取，规范有理字段/5906bit门后，直接对384个绝对X*调用原RNE；不先舍入增量。各调用attempted、returned、finite/word validated分别登记。输入位cap不被当成全部中间整数或完整资源界。

PK、新storedK、旧YK三组各16896个乘法/累加，共50688。B有132加法，新旧合计264残差相减。旧132残差逐项与原witness做精确交叉乘法；旧半平方objective也交叉核对，并与summary一致。原rank44/6RHS/最优性是沿用既有固定证据，不是本次再次求解。

两个更新平方能量各384项，共768次差/平方/累加。平方范数输出分母2^298；half_squared_objective分母2^299。signed_difference与ONLY_if_feasible gap明确区分，旧Y不可行时gap=null；新stored若精确可行，还核非负gap。保护stored残差门仅为有限缓存hidden上的实数点积判据，native_gate=null、candidate_installed=false。



## 4. 22个新增literal边界控制

静态逐项核对预期word：±零、±半最小subnormal、±1.5个subnormal单位、subnormal→minnormal ties、normal偶/奇ties、F64双重舍入区分点、±maxfinite、±(Ω−1)、±Ω，以及分子/分母各自32769bit拒绝。它们与原RNE数学一致。

预定账本为22入口、20返回、18finite、2overflow、2预期拒绝；实际384 RNE另计。首个控制失败后不读取归档/进入实际转换。有限返回value/error另以literal word的精确单位解码核对。这是当前新控制的源码意见，不是通过记录，也不重跑旧suite。

zero_policy字符串只完整表达“exact rational zero时根据父-0决定”；其“otherwise +0”不能用于非零负underflow。最终协议明确补上非零负微量按helper保留负号，源码也如此，故无需为此更改已冻结计算或增控制。

## 5. 有界生命周期与输出

单一Python进程，无子runner、monitor、网络或安装。main核参数后要求Linux/CPython3.11–3.14，设置CPU soft29/hard30秒、AS128MiB、FSIZE1MiB、CORE0、NOFILE32；限制在原allowed affinity一核、nice至少15、SIGALRM35秒。这里只核源码与合同，不推测128MiB实际必足。

输出目录首次mkdir，路径及源由root绑定。四文件各写一次0600的.partial，返回字节立即计账，再close/rename；写/close失败不把旧输出当新成功，partial保留。全新私有目录及无同UID攻击是可信边界，不是任意并发恶意文件改写的沙箱。

文件上界8192+1536+262144+65536=337408B；脚本stdout≤4096B，顶层类型诊断≤256B，合计341760B。初始解释器故障和外部服务日志不自动受此脚本账本覆盖。输出1536B新行也不是完整checkpoint。

clock现明确重抛Failure，避免吞掉deadline/CPU拒绝；其他普通计时失败返回null。sourceafter在科学输出写前核同；归档只使用全SHA核验的内存快照，没有声称结束后再读原归档。



## 6. 终态、receipt和完整成本的验收边界

receipt中的计时和显式计数截止于其自身最终序列化之前；START/CPU_START也在解释器初始导入之后。因此它们不是完整进程成本。源码将whole_process_cost保留为null，不提供虚构RSS。输出写入、最终receipt、stdout和退出阶段须由外部终态一并解释。

completed可先于最终receipt/stdout完成而被写入。late deadline、receipt写失败、stdout失败或硬终止可能留下partial文件、短错误诊断，或已写completed但最终非零退出；不得只凭一个布尔字段验收。必须合取：本次已知exit0、完整四输出及其身份、receipt无错误/sourceafter一致、正常路径登记计数吻合。普通异常保留已观察partial成本；缺失或未知成本不可写成0，也不能为取得更好结果换key重派。

本脚本不保证所有进程级故障均能写出完整fallback；例如最终clock重抛Failure时，外层可能只留下短诊断。其准入依赖正常外部监督记录终态，并诚实保留未完成输出。这个限制已在最终协议中明确，不是对当前已冻结数学代码的新增修改要求。

## 7. 执行主机补充：来源与未执行边界

本节仅记录根节点在静态审阅后的执行安排，尚未独立读取其HOST_BINDING文件或任何新实际结果。原协议使用H持久日志外壳；根节点报告H text_editor源码staging发生MCP request timed out，该写入outcome保持unknown，但没有调用process_start，科学dispatch为0。此未知staging不被当作失败后可重复科学运行，也不触碰其他既有UNKNOWN。

根节点随后报告本地物化的两源码与固定2765970B归档均与原SHA匹配，准备由本地Linux执行同一主源be9d5164…及原helper。内部CPU/AS/alarm、数学输入、22新literal控制与384实际RNE范围均不变。主机和监督外壳的变更不构成新数学版本或额外资格运行。

最终外部方案据根节点消息为/usr/bin/python3 3.13.5、Bash builtin time -p与/usr/bin/timeout -k 2s 45s；/usr/bin/time不存在，不能称已用GNU time。外部wall/user/sys只有0.01秒显示分辨率，包含timeout监督小开销，不应当作更精确的纯child CPU；RSS未知保留null。应将该外部记录与内部receipt分别保存，不能拼接成未经观察的完整RSS或高精度whole-process成本。

执行权限和唯一dispatch仍由根节点掌握。本审阅者未启动该进程、未读取归档中的实际数组、未执行22控制、384RNE或旧solver。后续实际是否成功只能由该唯一调用的原始终态和输出决定。

## 8. 最终意见

对上述六件固定来源与最终主源，无阻挡既定唯一后处理的静态缺陷。数学部分正确区分绝对最优实数行、逐坐标F32存储行、精确存储残差、norm²和半能量；资源及异常路径须按第6节与根节点主机补充的限定验收。

本次交付是独立静态审阅和逐字来源核对。它不预写控制通过、候选可行、native margin通过、总体保持、速度优势或历史权重识别等结论。没有新增科学调用、模型/数组解码、资格套件、分支或commit修改。
