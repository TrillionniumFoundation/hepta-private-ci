# Bellman finite solver DRAFT01：独立源码审阅，暂不准入运行

## 1. 结论与准确边界

**结论：HOLD_SOURCE_PENDING_V1R1。** 已全文静读八个新活跃 Python 文件、README 和源清单，并核完整 DRAFT01 ZIP 原字。核心有限图递推、值盒、q-box 线性优化及168策略纸面计数未发现确定数学反例；但保存验收有三组必须修正的问题：注册案例/负例漏链、精确数值类型别名、归档源码与 REQUEST/lifecycle 来源未全连。root 已确认三组并将在独立 v1r1 修正。该确认不等于本报告已经审过修订。

绑定原版 MF：1,711 B / bc81fddbc4a23262eb0ad5dd306219bd55a5205eef1800d3ab51b55ec5ec6da0。

原 SOURCE_ORIGINALS.draft01.zip：99,242 B / 17f75011022b694ddf499e4d92c3b6c535701b16685dea768e81c20012c4da96；12成员，逐项CRC及与工作区源码的完整字节比较通过。

本报告没有运行 producer、reader、fixture、reference enumeration、测试、求根或任何项目函数；没有 H、云、native 或 Git 操作。所有数学判断都是纸面证明/逐句源码审阅；静态哈希、AST、JSON和ZIP检查不能冒称8图或16负例 actual。

## 2. 全文读集

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| source/finite_control.py | 12008 | 40720c3f8b7e28a2e6e117fe951d4615e3c9e7943378210ce43061ba89ec0595 |
| source/finite_cases.py | 3173 | e1a4fc5021724bf9a202693172130bc95bedd3569f73f0cc5b4edcbb69afa985 |
| source/finite_io.py | 2305 | f0f82c75dc83eb136701eb09835b5c533496974f5e978c98a85282df83ce5e2a |
| source/finite_runtime.py | 6285 | f66565f49969b17060a47ef17bf262be7d21557e7a1c57ab0c31d829aac8254e |
| saved/verify_control.py | 13331 | 1c7da31b13a7b1fadac0a762759ec142a3afba0f6baf4a3072010e5f55215f7c |
| saved/reference_enumeration.py | 3548 | 7eeaa3213da7d885b79a0ac2aa43b592bdc3f8278acd193a8cae7f0719067678 |
| RUN_FINITE.py | 11006 | 559d2d072e057447734b9cc4136b9cc8b04e07b21793efec46ee8b9dab7c31c4 |
| READ_SAVED.py | 10938 | d1138e3a7ff726766a395944eaa82a935d530eae3a11db36d61f82b1ec650a0d |

readset/ 保存上述全文及README、MF、两份原provenance。后两份 provenance 只在本次作完整字节保全，不冒称本轮全文数学复审。另完整读取并保存四份既有 joint-gradient H normal/start/status/log原件，只用于核官方已出现的JSON/流字段形状，不将那次 actual 赋给本次 Bellman。

作者为 root，审阅者为 ndu_theory_resume。root 尚在准备的外部 installer 和 v1r1 不在本次已审范围。

## 3. 必须修正 A：固定注册范围和负控制完整来源

### A1. 八图和168策略只被部分独立检查

READ_SAVED.main 循环读取 CASE00 到 CASE07，但没有核八个 graph.case 的固定顺序、唯一全集和每图策略数。它检查 RESULT.graphs==8、RESULT.enumerated_policies==168，却没有将本次 enumerate_all 的各 complete_policy_count 相加核成168。

qualification 对未知 case 的 flags 可以是空字典，all(flags.values()) 随即为真。analyses[g['case']]=a 也允许重名覆盖。后面的置换门只必需存在 skew_probability 与 skew_atom_permutation，不能替代完整八图注册。

因此现有 reader 能独立验证“收到的这些图各自的数学”，却没有完整证明“恰为所注册八图及168个策略”。纸面反例是重复一个已经合法的 CASE 原件、同步相应 RESULT 列表，并保留两个 skew 图；数学检查可以仍成立，而被替换的表示冲突或局部不全局案例已不再存在。本报告没有构造或执行这类假 actual，也没有假设能够修改已由真实H绑定的归档。

**最小修订方向：** reader 独立固定8项 case顺序及计数36/36/4/8/8/4/36/36；核节点/图的身份、各枚举原件计数及总和168，拒绝缺项、重名、额外和顺序改变。图参数的历史来源仍须由完整producer source、输入原字和真实生命周期绑定，而不是导入producer fixture重新声称独立。

### A2. 十六份“失败”不等于十六种注册反例

READ_SAVED 读取 NEGATIVE00..15 后只把 n.input_file 对应图和任意 n.mutated_analysis 送入 verify，检查产生某个 ValueError，并与 n.reason 相等。它未核注册的 kind/case/input_file/base_analysis_file 四元组；base_analysis_file 实际未用于验证；也未证明 mutated_analysis 是指定完整base的唯一预定修改。

一个已知会拒绝的完整错误对象可以重复16次，或某个注册名对应另一种错误，而 reader 仍只得到“16次拒绝”。这不足以证明逐项覆盖子值混用、reset折扣、费用、概率、并列策略等指定错误。

**最小修订方向：** 独立保留16项注册表；每项连接相应 CASE.INPUT、CASE.ANALYSIS 原字，再由不同代码路径精确重建预定修改，与完整保存 mutated_analysis 作严格类型、全字段比较。随后重跑独立 verify 的拒绝谓词，并核具体拒绝原文。不能调用 RUN_FINITE.negative 或复制一个 passed 标志代替这条关系。

注册表、总策略数及完整base→mutation是验收问题，不是对当前递推公式的反例。

## 4. 必须修正 B：Fraction 与 bool/int 的别名

finite_io.loads 明确允许普通 bool/int，同时用 fraction 标签解码 Fraction。这本身可以服务标志和计数；问题是 verify_control 在不少原件比较上只用Python的值相等，而未保持精确类型。

确定例：在 equal_stops 的 b0 flow 低点，16个leaf值相同，保存variance是 Fraction(0)，radical是 Fraction(1)。若只把variance改成False，point中的 saved['variance']==variance 仍真；radical改True同理。原根端点与其他数值不变，随后动作递推也不引用这两个保存字段重算，所以该类型变更不会被别处补查。

这不是浮点误差，也没有改变数学0/1的值；但它违背“完整精确有理原件”的ABI，且会使反例或类型伪装在声称完整验证时通过。evaluation 等处把保存tuple与重建Fraction tuple直接比较，也有相同的整数别名问题。

**最小修订方向：** 对数学原件作递归精确类型相等，或逐项要求type is Fraction，再比较值；别让bool/int作为有理字段通过。普通计数以及H exit_code等整数必须type is int后比较，布尔标志用is True/False。metadata中的实际耗时float保持在单独LIFECYCLE/PROCESS原件中，不要为了修数学类型而丢掉真实浮点字段。8192位域应覆盖所有声称受此帽保护的数学标量。

本报告把它列为保存类型准入阻断，没有宣称它能把一个错误实数值变成正确值。

## 5. 必须修正 C：完整源码归档、REQUEST和实际receipt

### C1. SOURCE_ORIGINALS.zip 只有库存pin，尚未接回冻结源

RUN_FINITE 从 ROOT/SOURCE_ORIGINALS.zip 读取字节并原样归档；source_check 只核 PACKAGE 文件树，没有核这份外部源码ZIP。READ_SAVED 只将 SOURCE_ORIGINALS.zip 计入expected inventory，没有展开其中MF/成员，也没有把全部内容接到before。

因此即使某次安装误放了另一份源码ZIP，实际运行仍可来自正确PACKAGE、正常完成数学并产生真实完整H receipt；当前 reader 也不会发现被归档的源码原件不是该PACKAGE。错误供件不需要篡改H状态或破解任何hash，现有执行链本来就没有这个对应关系。

**最小修订方向：** 独立展开这份固定source ZIP，限制成员/大小/路径，检查CRC、完整MF原字SHA、全部文件集合及逐成员bytes/SHA，与source_before==source_after==当前冻结source_check结果连接。可用已知wholeZIP pin辅助，但不能用一个任意ZIP的自身CRC替代其源码身份。

### C2. REQUEST和receipt的完整pin

REQUEST.json 虽被保存，却没有由reader核其argv/source_manifest/provider/host/cloud_execution_claimed/automatic_retry与真实normal对应。当前精确normal的脚本argv应为 normal.args[3:]（前3项为-I/-B/-u）；这个对应要在修订改变启动参数时同步明确，不能硬用错误切片。

lifecycle目前只比较receipt.archive.sha256与传入archive_sha256，未核archive.bytes和实际完整文件大小。source_manifest也只比较SHA，完整bytes来自另一条before链但尚未逐项核receipt一致。

**最小修订方向：** REQUEST按固定完整schema与正常启动原文相连；receipt.archive核完整bytes+SHA，receipt.source_manifest核完整pin；保留stdout和文件receipt各自原字，二者可以JSON语义相等，不要求compact和pretty原字相等。

上述三组修订均需另版身份及新normal。原bc81 DRAFT01不能因后继修好而被改写为原版已准入。

## 6. 核心递推的纸面复核

### 6.1 全策略域与同表children

validate要求完整节点、严格正归一law、16个不同atom child、所有child在插入序的后方，因此图有限无环。evaluate从逆序递推，所有动作读取本次values，不读另一份optimal或own表。

whole模式取每个动作区间下端的min和上端的max，归纳覆盖全部表策略；它并不是“最优区间”。所有备选Q和扣prefix后的两root都须完整落在K=[−1/16,1]，否则拒绝。这一强门可以拒绝真实值恰在边界而外向端点略越界的通用输入，但当前固定案例远离该下边界，且程序未声称接受任意预算图。

own模式以给定策略的自己children作所有动作备份。optimal模式对子区间与全部动作取max下端/max上端，是矩形离线有限图的最优值包络。共享child只对应同一节点值；并未给共享神经actor任意拼接性。

费用逐项一致：Stop为hard−emit−decision；reset为child−P−decision，系数1；flow为(4/5)(G−fee)−entry−decision；root prefix只扣一次。fixture中的fee=4P是明示的合成数学费率，不等于真实DS的refine+4P已被实际验证。

### 6.2 根区间与合法域

128-bit根构造先对radicand×2^256的有理数取整数下整，再isqrt。由整数平方单调性，得到不超过正根的Q128格点，必要时加一格，端点平方关系正确。reader不用求根，而以a²≤r≤b²、非负性、格位和宽度核包络。它允许数学有效的非最窄端点，不据此假称精确根。

reader方差用E[x²]−E[x]²；producer用中心平方。两者在完整归一law下相等。128位与独立160位枚举是不同路径；仅“两区间相交”仍不是独立正确性的全部理由，必须同时依靠各自的端点平方/有限递推证明。

在K内，flow
\[
q_i=p_i\!\left(1-\frac{(v_i-m)/2}{\sqrt{1+\operatorname{Var}/h}}\right)
\]
满足15p_i/32≤q_i≤49p_i/32且和1，故保序和sup非扩张。取一条盒内线段，积分后的导数权重仍在同一q盒内。整个仿射χ²球是否为概率与此无关；本核只使用合法值盒。

### 6.3 q-box LP与全局误差

probability_bound从15p/32出发，将剩余17/32质量按error降序填至min(1,49p/32)。上下容量非空且总上界≥1，故剩余质量可全部分配。任一可改善解都存在error_i>error_j、i仍有上容量、j高于下容量的一对；转移正质量严格增加目标。反之，当不存在这样的成对交换时可用线性目标/容量分解证明最优。saved lp_check确实检查所有16×16交换，不是重复调用排序实现。

own残差
\[
r_s=\max_a Q_a(V^\pi)-V_s^\pi
\]
非负，因为保留当前策略动作。程序保存其区间，并用上端递推
\[
E_s=\overline r_s+\max\{0,E_{R(s)},(4/5)\max_{q\in\mathcal Q_p}q^\top E_{\rm child}\}.
\]
此式沿整个图包含所有未选择动作，不仅当前reachable部分。由最优值与own值的逆序归纳、盒内均值定理和q-box上界，可得0≤V^*−V^\pi≤E。

prefix不改变同点两策略差。初始μ固定半半，q权重在[47/128,81/128]且和1，故初始误差至多(81 max E+47 min E)/128。再与直接optimal upper−own lower取min仍是上界；lower=max(0,optimal lower−own upper)。代码检查两边不矛盾，没有把own upper称作optimal upper。

### 6.4 安全策略改进

只在某动作的same-own-child lower严格高于旧own upper时切换；其余保留旧动作，包括并列和重叠。故新动作备份在旧V上不低于旧值。完整K域覆盖新策略，逆序用保序性得到新策略每个节点值不低于旧策略值。局部严格不保证初始严格，可能节点不可达；程序保留这一反例。

reader中 improved.upper≥own.lower 只是区间兼容性检查，不是单独的改进证明；真正依据是完整严格切换规则、同表children和保序归纳。当前代码没有声称已通过初始严格改善门。

### 6.5 特征alias与策略枚举

同一9维features及动作mask的组，计算
\[
\eta=\min_a\max_{s\in G}[V_s^*-Q_{s,a}(V^*)].
\]
下端>0就排除一个共同最优动作；下端=0不保证共同最优存在。每个Q仍接optimal自己的children，未拿own与optimal混算。该局部条件也不直接等于从给定root分布的部署regret，尤其可能不可达；独立枚举另算全局feature-measurable类。

## 7. 八图和十六反例的静态可达性

八图均由20节点构成：两root、两branch、16leaf。所有leaf只有Stop。注册动作数的纸面乘积为：

| 图 | 完整策略数 |
|---|---:|
| equal_stops | 3×3×2×2=36 |
| all_action_own_children | 36 |
| alias_opposite_reset | 2×2=4 |
| shared_reset | 2×2×2=8 |
| unreachable_local_improvement | 8 |
| reset_exact_tie | 4 |
| skew_probability | 36 |
| skew_atom_permutation | 36 |
| 合计 | 168 |

reference_enumeration对完整nodes的动作笛卡尔积枚举，保留所有20节点policy/value，而非只存赢家。其每图128策略帽覆盖注册最大36；160-bit根的区间[0,2]覆盖本域radicand≤1+(17/16)²<4。其根构造为有理平方二分，不导入producer或saved verifier。

表示冲突例可手核：offline两root扣prefix后的最佳值为.894与.868，初始G至少.868；同features只能共同Stop或共同Reset，二者均值分别.494与.493，G不大于各自均值。因此该固定例具有严格全局feature gap；它不证明任何真实encoder有此数值。

unreachable例root Stop为.899，扣prefix后两row均.894。b0改flow可从.124到.697，但reset到它仍低于root Stop，故局部改进和初始值完全不变可以同时成立。shared_reset例两root的误差通过同一b0以系数1传递，不应乘4/5。tie例用branch emit/decision为0，使root Stop与reset精确相等，严格切换门应保留旧reset。

按当前fixture与mutation逐句查看，16种预定修改都具有非平凡被修改对象；没有发现“乘0仍为0”导致必然不拒绝的已注册负例。这里仍是纸面检查，不能写为16actual拒绝；A2的完整负例来源门必须补齐。

## 8. 运行与保存边界

两个entry在-I下显式插入自己source/saved路径，故不依赖被-I排除的脚本目录自动导入。metadata/time浮点使用plain JSON；数学finite_io拒绝浮点和非有限常量、保留tuple/插入序并拒绝重复数学JSON key。整数不会经过JavaScript Number，历史H原件中的u64 request_fingerprint原文也完整保留。

Budget实施AS256MiB、CPU90/120、单CPU、nice至少15、FSIZE4MiB、NOFILE64、CORE0；work alarm120秒，close独立最多60且不越start+180，关闭时signal直接os._exit(124)。work中异常转入有限关闭；最后print仍受已armed alarm和外H210秒约束。操作系统阻塞/介质错误下只保证已fsync前缀，不能承诺完整archive必定形成。

Writer为新目录/O_EXCL写入、fsync文件及父目录、全字回读，单文件4MiB/累计32MiB；archive含完整FILE_INDEX，index不自哈希，ORIGINALS与最后receipt在archive之外。成功producer预期归档56成员；这个计数由声明文件集合推得，不是actual观测。source预检或输出目录已存在时可在writer可用前失败，只有外H原日志可保留，不能声称必有内部失败ZIP。

archive_read核wholeSHA、≤96成员、展开≤32MiB、单件≤4MiB、去重及CRC/INDEX全pin。这是有效的保存完整性门，但不替代C1的源码语义身份。

lifecycle的成功/完整/耐久/空stderr、两流连续offset/EOF/wholebyte数、receipt语义比较的方向正确。normal/start/status/read_pages当前接口是精确H body JSON字符串；若交付完整MCP wrapper，必须按正式模板另保全wrapper并提取唯一text原字，不能直接假设顶层有job。历史参考原件只证实body字段确曾出现，不代表本任务已获真实运行权限或资源。

资源帽是上限而非成功时间预测。本报告未实测168枚举的秒数、峰值内存、文件大小或最终压缩率。代码没有为了通过而自动缩图、删负例或延长预算；超帽应失败并保留前缀。

## 9. 后继闭合要求

root计划另建v1r1，旧bc81和本报告均保留。新peer closure至少核：

1. 八case/每图计数/总168及16负例完整注册和独立mutation关系。
2. 数学原件严格类型与H整数类型，不破坏metadata浮点保全。
3. sourceZIP逐成员→MF→before/after，REQUEST→normal，receipt完整pin。
4. 科学有限图、风险参数、费用、168策略、16原负例、独立求根/交换路径原字或准确差分；若新增schema负例，另计其范围而不替换原16。
5. 新命名空间、MF/完整ZIP、正式normal、failure-prefix与实际状态全部重新绑定，不将v1原件写成修订后已通过。

未写的外installer、本次future actual和root完整审批都不在本报告批准范围。本报告的最终状态保持HOLD，而不是条件PASS后期待实际自行补门。
