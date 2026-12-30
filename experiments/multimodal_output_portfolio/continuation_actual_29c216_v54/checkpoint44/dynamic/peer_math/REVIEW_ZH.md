# 动态输出份额：保存值和可达见证的独立源码审阅

## 1. 结论及审阅身份

作者为root；本报告作者为ndu_theory_resume。审阅对象是root正在实现的`ndu_root/dynamic_share_forward_v1`内三个保存模块：`dsr_rules.py`、`dsr_value.py`、`dsr_witness.py`，并全文核对相应生产值、见证、预算、份额、生成及物理接口。本轮没有导入或调用这些模块，没有运行reader、模型、native、codec或H；没有实际档案准入或Git操作。

找到一项确定、会拒绝真实原件的ACK标签错误，已由root在原草稿上作两处精确修正。原读本及补丁完整保留。本报告最终结论为：**修后这三个保存关系模块，在完整物理图、原hard表和retained来源已由别处独立核准的前提下，可以进入后续整体源码审查；未发现其余必须修改的数学或值表ABI错误。** 它们不是完整physical/codec reader，也不能单独签发整次实验PASS。

最终读集的逐文件完整SHA见`READSET.json`。本轮三个主要最终身份为：

| 文件 | 字节 | SHA256 |
|---|---:|---|
| saved/dsr_rules.py | 4519 | e078ad5a737e7a09fde029d03fcc41f874e8837f7e590c8f7cd31cb0b46d6e05 |
| saved/dsr_value.py | 16699 | ece14bb5185c12ae9064b4ec4ccf2a9e1a76f4d74ffcc513e561d432adca292d |
| saved/dsr_witness.py，root修后 | 11138 | 3960e273021869b77976e3e1ca53d0569ed548ec5bf3f5ab9070fa829f6d3808 |

原witness为11138字节、85a98e35c8f9dca9f0a9afa61081abccdfe3879ba1e991ec89c48410a568e536。报告不声称root整体动态包已经冻结，也不为尚未读的外层、physical reader、artifact transport或normal背书。

## 2. 已关闭的确定阻断

生产路径是：`ds_transition.py`末行直接导入`ds_mix.physics`；后者最终以`G.keep(retain, 'ds.complete_current_physics', p)`保存完整物理记录。`ds_generate.visit`把这个原receipt逐字放入child的`last_transition.physics_receipt`。`ds_witness.inspect_row`再将其逐字放入每条16-atom见证边。

原saved witness却在两处调用`ret.check_ack(..., 'jw.complete_current_physics')`。父`jwr_retained.check_ack`严格核sequence、run identity、representation、sha、phase以及entry label；因此只要某个可达remaining_flows=1状态选择了flow，原witness读者就会在实际物理ACK处失败。这不是数值不足，也不是需要放宽ACK的情况。若没有eligible flow，此分支可能未触发，因此不能用一个无见证实际HOLD证明原标签正确。

root修正仅把这两个字面标签改为`ds.complete_current_physics`。本轮独立检查：修后原字精确等于原文件进行上述两次替换，没有其他改动；`check_ack`保持原严格实现。`ACK_LABEL_EXACT_CORRECTION.patch`保存全部差分，`corrected_readset`保存修后原件。后续physical图reader也必须使用实际`ds`物理标签，不能直接调用旧83图的`jwr_joint.verify_row`并称已支持动态图。

## 3. 有限动作与费用合同

新读者将法律动作从实际node资源字段重新构造，不信任值表自己的`legal`标签。

根节点仅允许共享U warm-up。第一层原子0或15、t=1/fuel=1时可选U、TA、IV及reset；对应reset子节点t=1/fuel=0仍可选三个份额；其他节点保留Stop。不存在root reset，也不把此211节点图称为完整818图。动态份额是T,A,I,V顺序中的U=(1/4,1/4,1/4,1/4)、TA=(1/2,1/2,0,0)、IV=(0,0,1/2,1/2)；原ActiveStep模式顺序仍由另外的physical reader核准。

读者与生产`ds_budget`的可行条件代数相同。设P=1/2000，现金b、剩余flow数t、entry标志e。当前决策费d=P当t>0，否则0；entry费为P当未付，否则0。flow预留要求

\[
b-d\ge c_{flow}+c_{entry}+P1_{t=2}+c_{emit};
\]

reset要求b-d≥2P+c_emit，并且当前图允许reset。额外P为reset后的下一个controller决策预留，费用不能把现金再从效用扣一遍。Stop在每个已保存node保持可行。

`dsr_rules`只使用外部已准入的实际fees；父图原件准入仍必须证明这些fees来自相同原F64价格词、同inputs/W/head/source。这里逐项核非负且≤1/16，不以此替代原收费来源链。

目标候选严格为

\[
Q_{stop}=H-c_{emit},\quad
Q_{flow}=\tfrac45(G_{p,1/4,1/2}(children)-c_{flow})-c_{entry},\quad
Q_{reset}=child-P.
\]

候选比较后统一扣当前d；行根值再扣共同prefix费用一次。reset不折扣，entry在flow折扣外，现金只约束路径可行性。新reader这些位置与producer原字一致。

## 4. 两套递归为何必须分开

对同一行、同一policy class，读者逆原node插入顺序遍历。每个子引用都必须先已检查，并有严格child-sequence<parent-sequence的原ACK。所有动作的envelope候选都用子节点`optimal_envelope`；节点envelope取全部候选下端最大和上端最大，再扣d、向外Q72并显式与证明盒相交。

在父盒K=[−1/16,1]内，固定正law的G+已由父理论证明单调。若各孩子真实该class最优值位于对应区间，则每个动作真值位于其候选区间；有限max仍被两端max包住。这是条件有限矩形policy class的最优包络，不是某个已部署shared actor的最优证明。

选择规则从固定顺序Stop、U、TA、IV、reset开始，仅在新动作的**候选下端严格较大**时替换。读者重新构造该规则；并核`true_argmax_from_overlapping_intervals=False`。区间重叠时不能称选到了真实argmax。

随后同一个已选择action重新使用孩子的`own_policy_value`求值。Stop无孩子；reset使用实际reset孩子自己的值；flow使用全部16孩子自己的值。自身结果和own-child ACK再独立核。于是保存的全节点选择表确实定义一个有限策略，其own值区间由逆拓扑归纳成立。即使选择规则受最优envelope下端影响，也没有把不属于该策略的child optimal上界放进own值。

盒相交不是无条件数值截断：`unclipped`的Q72端点先按动作公式重核，再验证`proved_box`和非空交集。真值在盒内必须由完整现金路径和父正盒风险证明保证。若前置图/费用或value域未闭合，这三个模块本身不创造该证明。

`jwr_risk.enclosure`从保存的两个端点point检查概率、子向量、均值、二阶矩方差、72-bit相邻平方界、风险G、q/g区间及正q。均值和方差使用独立二阶矩形式，而生产端使用中心偏差循环。它不调用新sqrt/root；h和β由长度16或2锁定，不接受把initial与flow尺度互换。这里没有复跑原四模态law生成器或原物理模型。

## 5. 两请求及全部九个静态对照

每个请求保存五类全node表：三个固定份额class、dynamic以及诊断class。所有class共享同一hard表、同一物理节点、同一预算和共同prefix。

三个固定份额分别在每个合法post-warmup状态保持U、TA或IV，但仍可针对state选择Stop/reset。两请求的全部3×3=9对照均独立聚合；这比只比较U_U、TA_TA、IV_IV三个同份额别名更强。读者要求完整名字全集、完整row原值与因果receipt，不能删除不利对照，也不能把另一个请求的row表替过来。

主外部权重μ=(1/2,1/2)固定。这里的聚合是明示的静态跨请求G+风险，**不是外层线性期望**。另一组由当前固定W的两个输入首词得到的parentν仅单列诊断，在本次不同class间保持同一来源；它不作为任务重权更新。读者以两行实际embedding原首词核准ν，并同时重核两种measure下的optimal和own两个聚合。

严格动态优势门是

\[
\underline U_{dynamic,own}>\max_{(a,b)\in\{U,TA,IV\}^2}\overline U_{static(a,b),optimal}.
\]

这给该有限offline动态策略相对九类全部允许Stop/reset策略的严格优势，前提是所有值区间与来源已准入。它没有使用dynamic optimal upper代替own lower。反向结论则单独检查某个static own lower>dynamic own upper。两严格方向不可同时成立；不分离保留UNKNOWN/HOLD性质。

work上界从结构可独立核：每行三个static类各至多5 envelope+5 own风险调用；dynamic至多13+5；diagnostic至多5+5，总58；两行116，加11个候选×两measure×两kind=44，合计160。实际若Stop较多会少于该上界。reader记录自己的实际enclosure计数并要求生产记录相同；每enclosure含两个保存point平方检查，不能把计数相同本身当作独立数学证明。

## 6. 原概率可达与真正份额见证

生产见证用栈遍历策略；保存读者按history长度重新拓扑传播。flow用原conditional p，而不是风险导数q；reset概率1；Stop结束。所有16概率要求正且和为1，孩子历史严格多一项，孩子不能重复合流。完整正reach字典必须与生产记录逐键一致。

只有可达、选择flow、remaining_flows=1的node可进入eligible集合。读者核完整集合及每个原node身份、现金、physical tick、fuel、entry和history。在同一请求内，比较physical depth、cash、remaining flow、remaining reset和entry全部相同而share不同的全部pair。这不将不同预算或不同请求误认为状态依赖配置。

每个eligible节点保存全部16条实际边：原atom ordinal/p、child key/identity、child node ACK、physical ACK以及实际held的五个完整F64词。修后物理ACK必须指向同一run、同一phase/sequence、同一ds完整physical原件；物理必须先于child，child先于见证。读者不凭数值相等到别处找一个physical记录替代。

因此最终`STRICT_DYNAMIC_GRID_GAIN`需要**值区间严格分离**和**正概率下同资源不同份额见证**两者同时成立。单独声明share名字、单个有利atom、风险q质量或不可达节点都不够。

这些见证不证明一个已训练共享actor能从其实际可见features实现该策略。完整history/node身份包含offline信息，Stop/reset也是目标评分后选择；代码明确不宣称online target-free controller。不同share进入四乘三加和16物理步由独立physical reader核准；此处不额外要求所有不同share的held词都不同，也不声称所有环境下不同份额必有不同输出。

## 7. 必须由整体reader提供的来源前提

三个模块的API接受`graph`，不能单靠其形状证明它是真的。`dsr_value`明确返回`physical_and_codec_premises_checked_here=False`；`dsr_witness`再次保留该边界。最终整档通过之前，调用方必须另行关闭：

1. 严格source/normal/run身份，固定W、head、两个inputs和target law；原始retained全成员/typed graph/ACK/alias与失败关闭。
2. 211上界动态图的实际拓扑与全部合法三share分支，`ds.current_node`及`ds.complete_node_children`，五signal父/13action contexts等实际计数；不能直接复用旧83图的固定quarter reader。
3. 每条law的四原始probability_plus词与实际kernel请求返回相连；四维law保持原T,A,I,V置换与完整16原子。
4. 每个share的四RN64乘法及三个有序RN64加法，包括零项，随后完整16个q.step、current cache、mask15四模态实际输出；reset回当前W origin，完整raw/output carry，现金/时间/fuel不重新开始。
5. 双生成封存、唯一原target release、每node实际完整codec/ordinary hard return，与`graph['hard'][(row,key)]`的value和sequence精确连接。
6. 旧ordinary paid-J回归独立保留；本次静态外层G+并不等于该旧J；新的离线树选择也不是shared-W梯度更新。

旧父`jwr_joint.verify_row`具有83节点、`children.flow`、固定quarter、旧profile/label约束。它只能作为新physical reader的来源，不能未经精确改接直接作为本图完整读回。根正在另外实现的外层和physical模块不属于本报告已审范围。

## 8. 建议在完整reader中保留的否定合同

以下是纸面拒绝设计，没有运行任何测试；对代数可恰好相等的对象，应选非退化保存例再检验。

| 改动 | 应触发的具体关系 |
|---|---|
| 把实际ds物理ACK当jw标签 | 严格entry label，不放宽receipt |
| 漏一个静态候选或只保留三个别名 | 全部九候选名字全集及comparison字段 |
| own递归换用optimal child | own child区间与原ACK关系；非退化例中不相等 |
| 用dynamic optimal upper声称严格改善 | dynamic own lower减全部static optimal upper |
| 互换两request或class row | 完整row_values、row_classes和原receipt |
| 将reach p换成q | 原p乘积与完整mass字典；选择p≠q的例 |
| 只留一个有利atom或删除第16边 | 16条完整edge及原孩子顺序 |
| 相同share或不同现金/fuel当见证 | exact同quota比较与share不同条件 |
| child/physics receipt指向未来或别run | 严格因果sequence和原ACK身份 |
| 伪造正旗标而区间不分离/没有见证 | 最终status及两个布尔门重新构造 |

最后一类counterfeit是伪造整个`graph`连同相容值表。三个关系模块故意不独立认证输入图，因此必须由第7节的完整来源与physical/codec reader拒绝。不能拿本报告替代那个门，也不能把未来单元拒绝记录预填为实际通过。

## 9. 实际与后续状态

本轮仅本地源码/AST/完整原字metadata核验；没有新的policy、值、模型或reader实际。原标签错误和root修正均可完整复核。修后本范围没有其他确定must-fix，整体forward/science、完整parent源闭合、两种实际reader及root最终admission仍应各自保留未知状态。

本报告不修改root源、不冻结root尚在写的整体包，也不为后续任何不同SHA的文件默示批准。
