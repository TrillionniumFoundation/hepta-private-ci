# 原319状态必要动作外域：新增算术预算与完整输出上界

2026-12-21，source-only 第一稿。此稿提出下一次独立任务的范围和封套；尚无可执行请求，尚未导入新算法或计算任何外域、backup、head、DP、BFS或候选。catalog V3 原件和已通过结果不修改。

## 1. 固定输入和新问题身份

实际对象仍为 `old33_08_train_07`、N=319、root=0、原 independent/learned 两条固定 law，K=2。原12输入共72,463字节逐字复用；world SHA为 `f9f118b5931dd7f1e57854c8b02893d08b9fe9657cd6a95c60bc84fc6b67206f`。只把原 R3 的319 actions和两份完整 VALUES作为参考策略及 floor，其他旧策略文件保留完整来源但不再解析成新价值向量或作新求值。

新域命名 `fixed_law_all_legal_action_floor_necessary_outer`。初始集合必须从原六动作 mask 的所有 true 项产生，不能取 COMMON 安全集、三策略目录的允许动作并集或两个头端点的动作集合。新域不宣称属于某个 Q family，不生成共同策略或权重。

floor严格固定为同law的原R3完整精确VALUES：F_k(s)=V_R3,k(s)。既有V3实际结果给出638个R3等式和完整安全集合。新任务绑定V3的 RESULT、ENTRY、PROCESS、OUTPUT_MANIFEST、INPUT_DOMAIN_BINDING、COMMON和两份baseline原件，共8份资格输入；与原12件合计20文件、231,382字节。该总量只含当前已完成固定原件，不含未来源码/协议；正式冻结时再逐字核总账。

新任务解析638个必需floor Fraction，不再解析Adam/native四份旧VALUES，不调用旧 evaluate、verify_baseline，也不重做638个baseline backup或六次BFS。资格绑定检查读取既有baseline的全部638条原记录、原值字串及完整manifest关系；这是已保存记录一致性，单列计数，不冒充新Bellman等式求值。

新outer域与原catalog域分开。固定law适配器可以复用原语义身份，但输出必须携带新的problem digest；禁止通过伪造Family/rank或把新域命名为catalog来取得错误资格。

## 2. 唯一逆拓扑算法和保存内容

严格按318→0处理状态。对每个a∈A0(s)，调用原 `_row` 一次/law，使用已经完成的后继U_k；完整保存这两个backup以及与原floor比较的布尔值。动作只在两个law都满足 b≥F时保留。删除记录保存全部失败law，另按固定law序选首个严格失败law作索引；不以容差改变目标。

若共同保留集非空，各law分别取保留动作backup的最大值，等值按原动作编号取最小者作argmax见证。两law的argmax可以不同；这些逐分量见证不是一份共同候选策略。

若首次出现空集，保存该状态全部动作/两law backup/floor与已完成后继页，停止。未处理祖先没有U值，不补零或负无穷。一般模型中这是必要性排除；但本次另有已经绑定的可行R3基线，所以任何空集必须报告 `CONTRADICTION_WITH_BOUND_BASELINE`，本次资格失败，不能拿它宣称当前原世界不可行。

每个完成状态再做真正新增的检查：原R3动作是否保留；导入的A_in是否包含于A*；每个U_k是否不低于F_k；选定argmax的保存backup是否等于U_k；每个保留backup是否不大于U_k。这些新增检查按实际次数计账，不把它们写成旧638门的复用成本为零。

不会计算新的参数阈值、调用原生头、选择rank、评估策略根值或更改NDU。这里的新DP仅为一遍必要外域上界递推。

## 3. 源与一般数学边界

`frozen_value_core.py` 保持原完整SHA `b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314`，只调用原 `prepare_law` 和 `_row`。原prepare按完整raw mass一次正规化，_row直接消费正规化概率；不重写收费、终止支付、零质量或严格DAG语义。

新薄层只认证输入、调用原行核、共同筛动作、保存U和理由。预算和证据I/O可逐字复用已验Budget/Evidence，新增域类型显式独立于旧catalog DomainIdentity；不能为了复用类名放宽旧协议。原入口/父封套复制为新独立key和目录，V3旧源保持不动。

通用核的数学合同允许单law或多law，但本次包装只接受上述两条law。单law非空时argmax逐态策略证明存在可行解；多law非空仅为必要外域，不保证共同策略可行。即使单law，保留动作也不必属于任一满足全部祖先floor的策略。cyclic Reset、candidate-owned law漂移、负转移、仅root floor及非全动作A0不属于本次接口。

## 4. 算术与工作量上界

定义 L=Σ_s|A0(s)|，E为两law所有合法继续行动的完整raw边总数。已保存V3实际目录给出L=1173、E=704；正式worker从同字原mask/raw对象绑定并核对，而不是据该已知数省略遍历。通用结构界是L≤6N、每条继续row≤64，实际协议使用固定原件的L/E和明确完整计数。

| 工作 | 完整完成时或冻结上界 | 说明 |
|---|---:|---|
| 原12输入完整字节绑定 | 12文件/72463字节 | 所有原件保留 |
| 既有资格完整字节绑定 | 8文件/158919字节 | 不新增旧DP |
| 必需floor Fraction解析 | 638 | 仅R3两完整VALUES |
| mask项检查 | 1914 | 319×6 |
| A0合法成员构造 | 1173 | 每个合法动作一次 |
| raw law prepare调用 | 2 | 新正规化成本如实计入 |
| raw边验证/正规化 | 704 | 完整原边，含零质量 |
| 状态进入/完成 | 最多319/319 | 首空集或失败可只有前缀 |
| `_row` backup intents/completed | 最多2346/2346 | K×L；两种计数分开 |
| backup边项 intended/completed | 最多704/704 | 所有合法继续row各一次/law |
| b≥F精确比较 | 最多2346 | 不重复计算残差 |
| 每law保留动作max比较 | 最多1708 | K(L−N)，每非空状态首项直接赋值 |
| U≥F精确比较 | 最多638 | 完成状态两分量 |
| argmax保存backup与U相等 | 最多638 | 完成状态两分量 |
| 保留backup≤U精确比较 | 最多2346 | 每保留动作/分量 |
| 原R3动作保留检查 | 最多319 | 集合检查，非新baseline backup |
| 原A_in成员包含检查 | 最多403 | 固定COMMON实际成员总数 |
| 新baseline `_row`、Actor/head/native/训练/优化器/候选/BFS | 0 | 不混入本任务 |

底层算术成本还应按原源显式说明：每个已完成继续backup的每条边执行一次减法、一次乘法和sum的一次加法，完整外域为3E=2112个此类Fraction算术。prepare每条边参加一次mass求和及一次p/total正规化，分别E次；原字→Fraction转换按源为 K(1+7N)+2E，完整为5876次。这些是由已完成原调用、返回边数和原源导出的成本，不是偷偷加一个profiling执行。prepare若中途异常，不能把只在返回时写出的graph计数当作内部未执行的证明；保留intent、成功前缀与未完成内部工作UNKNOWN范围。

计数在调用前增加intent，在返回及序列化成功后增加相应completed。合作CPU/墙钟检查不能保证在一条Fraction操作内部中断；真正CPU/AS/墙钟由父子进程硬封套限制。

## 5. 有理位宽和序列化上界

沿用规范化Fraction分子/分母各最多8192位的保存门。这是本次资源拒绝条件，不是理论证明任意输入都能通过，也不把它当所有临时整数容量上界。每个边界操作后检查规范化结果；Python大整数中间量仍受AS/CPU限制。

用2^3<10可得8192位整数十进制数字不超过2731个；含符号、斜线及分母的规范化Fraction字串最多5464字节。每个状态输出最多6动作×2 backup，外加2个floor与2个U，共16个Fraction字串；所有其余固定schema、≤6动作、两law标签、状态索引、布尔和理由元数据保守限8192字节。因此完整状态记录小于16×5464+8192=95616字节，冻结每状态JSON行上限131072字节。

按逆拓扑每32状态一个JSONL页，共最多10页，每页至多4MiB；每个完成状态立即追加并fsync，故成功写出的状态前缀可保存。未完成状态/未成功写出的行不谎称已留存；不为补洞重算。每页完成后全字读回并写pin，异常页保留partial状态，不重开覆盖。

另保存一次首空集完整状态副本（≤128KiB），完整A*集合与页定位（≤256KiB）、输入/资格/语义绑定（≤256KiB）、事件流（≤1MiB）、RESULT和输出manifest（各≤64KiB）。所有删除动作的两law原backup和floor已在状态页，不能只留下正结果或一个汇总计数。

worker总输出冻结48MiB，单件仍≤8MiB；10页40MiB及其他上述小件留有余量。父raw66MiB、归档80MiB可原样复用，不依赖压缩率；正式打包前把源、20输入、控制输出和文件件数一并核算。若上界或原始写入失败，保留已写前缀并报告未完成，不放宽上限。

## 6. 原兼容资源封套

直接沿用已经实际通过的兼容上限：child CPU软7/硬8秒、wall45秒、AS512MiB、FSIZE8MiB、NOFILE64、NPROC0、CPU0、nice15；worker合作CPU6秒、wall40秒。parent CPU软8/硬10秒、wall75秒、AS1GiB、FSIZE80MiB、NOFILE128，同CPU/nice。父子CPU总声明软15/硬18秒；新任务仅一次Popen。

父在claim/Popen之前验证child hard不超过parent hard，沿用V3修复。源/原始输入/解释器、真实origin加载和结束guard完整保留；不放开pyc缓存或实际账户/network访问。没有因旧preexec失败增加CPU或权限。

这些是冻结上限，不是运行时间承诺。后续只允许root审完完整源、协议、真实输入pin和唯一request后执行一次。本稿本身没有调用上述任何算法。
