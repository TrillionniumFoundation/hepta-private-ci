# HIA 原生能力与 P256／H36／two-pass 接口增量审计 V1

结论：当前源码与保留记录已经超过“只有 F64 仿射计算”的描述。新增的宽整数 HIA 内核确已执行有限 Bellman 资格；但它计算精确有限期望效用，尚不是本任务的递归风险型 NDU，也不能直接替换 P256、H36 完整续行或 two-pass。

本次固定 main 为 997da6981c92f05d3a1fbac476046ab7a1dda0d6（root tree cd4485186fa48532ef2718182e5b0cebda3fc5c0）。先读取最新 main，再读取非递归 root、research、tools/hcsn 及所列相关子树；这些树均未截断。Git 记录日期只作原提交元数据，不据此声明本次墙钟日期。读取范围与每个源的完整身份在 SOURCE_AND_EVIDENCE_V1.json。

这是对已有实现、资格记录和接口差距的增量审计。没有 AST、导入、编译、BUILD、测试、求值、参考计算、模型、设备或运行时 provider 调用；没有写 Git ref。未重新解包或复核原归档中的6,606件原件，下面明确区分本次直接读取的结果、既有独立回读和只有报告的结论。

## 1. 应更新哪一条架构判断

| 当前能力 | 本次直接依据 | 可以据此更新 | 不能据此升级 |
|---|---|---|---|
| 宽整数质量 Bellman | Integer526 的公开协议、RESULT、独立 ROOT RESULT；当前 compiler／raw／adapter／HIA 关键路径 | 两隐状态、两终止动作、h≤3 的无投影质量递推和精确有限停止选择已有原生执行 | P256 非线性 NDU、自然任务质量、长时策略、生产模型采用 |
| Q24 alpha 原生评分与 Q30 查询绑定 | 当前 binding 与 qualified_binding_02 逐字同源；独立 reader 源 | 完整头、bank、状态／运行时身份及原 index 可沿用 | 仅凭 reader 中的断言推定其历史运行已成功；把 Q30 视图精确当真实后验 |
| 同动作精确删行 | reduce.py、定理、RESULTS、独立 RUN02_CHECKS／REVIEW、native qualifier | 保留旧完整 alpha 语义，减少评分表／原生点积工作项 | 递归 NDU 编译；任意 JSON 计划准入；现有生产 typed binding 已采用 |
| 更早的整数原字终点风险选择器 | selector.hia 与数学／资格说明 | HIA 还可比较 binary64 原字和精确阈值 | 通用递归风险求解、完整 continuation、P256 向外数值 |

最后一行只是避免把历史能力再次压缩成“只有仿射”；不重开该旧资格。其函数接收六个 u32，风险阈值由宿主 Fraction 产生，原生只做域门与字序比较。原文报告 1,258 个输入、2,516 native 和 2,516 VM；本审没有重验这些全部原件。路径为 research/wsp_hia_terminal_risk_selector_20261221_0b80，selector blob e125f2845b1318bbc8604c109e56d89c383c8014。

已审过的算子差异稿 60ec77512a26d0b7085789ac89341cd1661f088e，已把 alpha 期望效用与递归 NDU 分开，并说明 HIA 整数 Cell／alpha 路径。本次不重复其反例证明。真正新增的架构依据是下述宽整数原生执行链、当前解析器版本差异以及三个目标入口的实际兼容性。

## 2. Integer526 的真实实现和数学对象

生产源位于 tools/hcsn/integer_mass_bellman_20261231/compiler.py 及 tools/hcsn/integer_mass_bellman_native_20261231/。
compiler.py 的 compile_model／Compiled／loads 从完整声明重新推导尺度、终值和上界；raw.py 负责 BMC1/BMI1/BMO1 编解码；adapter.py 的 NativeIntegerBellman 通过已有 HIAAgentService 和 owned 调用；实际入口是 integer_mass_bellman.hepta 中同名函数。

令 M=m0+m1，D=2^16，w_as=U_as−c_a。它求解未归一化质量值：

    F0(m) = max_a Σ_s m_s w_as
    Fh(m) = max{ max_a Σ_s m_s w_as,
                  −c M + (gamma/kappa) Σ_y F(h−1)(m_y) }

普通相位 kappa=D²，首次相位 kappa=D；首次只做发射，后续做转移及发射。Fh(0)=0 是零质量分支约定，不能把零质量除成 posterior。源码保留完整子策略原 rank、终止优先平局、零折扣和零质量分支；剪枝只用声明模型下的有效标量 upper bound。

输出幅值 G=Qw·Sh·Fh，BMO1 的 denominator 是 Qw·Sh。正质量下若要归一化 V=F/M，还须显式再除 M；不能直接把该 Fraction 当概率价值。该归一化也不会把期望效用变成 NDU。

输入域是两隐状态、两终止动作，h≤3；两个输入 mass 各≤4096 bits，Qw≤1024 bits、折扣分母≤128 bits。固定 176 个 u32 score limbs 和 132 个 mass limbs，最多15节点。静态资源稿给中间幅值<2^5603、总质量<2^4193；这是该模型、尺度和 h≤3 下的界，不能外推成 P256／TV104／更大 DAG 的统一位宽证明。

实际 HIA 源包括有号加减／多精度乘法、Q16 子质量更新及四个静态深度函数。关键源码定位：im_multiply、im_child_mass、im_node_1 的展开／择优路径，以及最后 integer_mass_bellman 的 buffer／域准入和 commit。它没有递归 NDU 所需的方差惩罚、sqrt/logcosh 或 h 的逆算子。本审完整取回 HIA 字节并核身份，只对上述关键路径作语义阅读，不把本审写成全部 3,081 行机器实现的新独立证明。

既有 research/ndu_mass_bellman_20261231 的 core.js 是 V8/BigInt 研究实现；其240条件、无剪枝／剪枝合计480次与后来的原生资格分别记账，不能把 V8 次数当 native 次数。完整 alpha 枚举、剪枝证明和 F32 tie 差异已在该目录保留。

## 3. 已执行范围：526 native 与另6次 VM

以下是本次直接读取的 research/integer_mass_bellman_native_qualification_20261231/RESULT.json 和 root_review/RESULT.json 的交叉字段：

| 项目 | 已保留结果 |
|---|---:|
| owned 查询 | 520 = 480 保留面板 + 8 宽整数 + 32 拒绝 |
| native 构建准入 | 6 = baseline 3 + candidate 3 |
| 合计 native | 526 |
| 另外的非 native Core VM | 6 |
| 返回节点／质量更新 | 1,968／1,480 |
| upper stop／零折扣／零质量 | 114／62／61 |
| 本次读取520行的状态分布 | code0=488，code10=21，code11=11 |
| 本次元数据求和 | sequence连续1…520；frames合计1,968 |

该链保留 Core准入、encoding检查、有限native资格和独立保存输出算术核对；不能由早期64-op无环selector的独立Core/x86 profile，自动推出本3,081行内核的全输入机器码等价证明。

6次 VM 由 integer_mass_bellman_core_vm_accounting_20261231/RESULT.json 单独澄清。旧字段 new_reference_query_calls=0 指未生成新的完整 alpha 科学参考查询，不表示没有 VM 解释执行。不能将两种口径混写。

冻结 HIA SHA256 为 50ed655ca6abc5a821bc1ac5014cb98d654600b37f5d007f66d156e384e24390，131,102 B；image 为 9738afa1be18a752b607bf0dada64535f29b7e2518d65ac01f7e4642ee6c61d6，145,824 B。
原 runtime 为 47b2727aa2cdd2a10e99457caa4f9cb0bc0611c02cb55a30b93c1ef923888bfc；协议为 6f9cbda08551089936c88dc579a9102af936d7647f341fe6a3fc23a1793934a8；Hepta 源 pin 为 4959d90065628ef211531e7272e74d4f980d11b3。

独立 ROOT 结果记录其读取原 archive 的6,606原件、644冻结文件、全部520回执／节点算术和32拒绝。原 archive 4,740,185 B，SHA256 2184f3e22130dcf9f5e2f766ebb18d0eac699e991a5c71cd364a678d366548b1；公开 NUMERIC_EVIDENCE.zip 是另一个有来源说明的衍生包，不能冒充原完整归档。本审读取该独审的原始 RESULT、协议与报告，不重复运行其 review.py，也没有独立重算全部节点。

status10/11 的合同是整个输出不变；status15 是 commit=0、staging可能改变，不能称完全失败原子。当前面板直接验证的是32个10/11拒绝；不新增一条虚构的实际overflow案例。耗时176,780,343,297 ns含进程／服务／工件／持久I/O，是一次资格过程观测，不是端到端速度对照。

## 4. 当前 main 与已测 runtime 不是同一身份

本审按公开协议的完整 source_manifest，直接取回并核对13件源（1 compiler +12 native目录源）：12件与冻结 SHA/bytes完全一致，唯一变化是 raw.py。

| raw.py | SHA256 | bytes |
|---|---|---:|
| 原526冻结 | 4cc2bae3e495117c9da85c7af29b88961ec8b609879029adb36dd310af71556e | 7,252 |
| 当前 main | 57b4437d5512d763c7e9bd1ef564a63b9da85952b2d9379cd3696c09d76dc25f | 7,699 |

当前 raw blob ba89df2aa8e5dcd51b75d4012500b080e0ae6603 增加 reason 与深度／质量／prune／action 的必要结构一致性检查。它仍不自己证明 query/config 的算术或 Bellman 最优性。INPUT_GUARD_ADOPTION 和 QUALIFICATION 明确保留旧526，并报告另19/19项 host 校验资格、0 native；本审读取该修订说明及其原 RESULT 摘要，未执行或重验该19项。

因此“内核本体和旧冻结执行通过”与“当前新 host runtime 已完成相同原生准入”必须分开。旧 raw 可从不可变79313c58a6dddcc25b03d75fa4f9ce24b2ecb639取得；当前源码身份不能继续冒用原47b272… runtime。此处是版本绑定边界，不是要求重放历史526。

## 5. Q30、alpha 和删行：可复用什么

当前 tools/hcsn/ndu_alpha_native_20261231/binding.py 等于 qualified_binding_02.py（ba7d91e314c8c9887b6bc97045ff1e9095a501a7）。
BoundNDUHead从完整已准入head恢复表与误差，绑定bank／runtime／状态cursor阶段，消费Q30整数视图，保留最小原index和child表。相对于01，02补入宿主依赖身份。research/ndu_native_independent_20261231 只有两份冻结binding和reader；reader中预期19+1调用不能单独成为新的实际成功记录。

Q30误差合同70c5d9e71c390e89be78f457043731f5f783434e明确使用 b_hat=q/sum(q)，不是默认除2^30。价值区间还需真实belief误差ε和系数量化δ：半径span(alpha)ε/2+δ。整数评分精确，只消除评分算术误差，不消除ε或世界模型失配。

必须区分“精确整数状态上只在查询时投影”的单次误差与“反复Q30更新的状态误差”。同一合同保留后者的49步支持丢失反例：先24次正、后25次负，最终L1=3/2，分类动作regret=1/2；不能把一次floor的局部界当任意历史统一界。

删行目录的独立算术检查覆盖20表、280原行、174删除边、106保留行和18历史查询；完整head及child编号未改。RESULTS报告新压紧native18+构建6=24，输入／输出沿旧NAC/NAS及image e9901eee…；本审读了报告和真实入口源，没有把算术独审的0 native误写为对这24次原始回执的新复核。

其收益是原评分配置95,296→38,464 B及工作项减少，不是新NDU目标或自然质量改善。RESULTS明确当前runtime尚未采用compact view。最小后续接口需从完整Bound head生成／验证覆盖计划、映回原index并绑定新的runtime；不能把研究config(plan)当任意JSON的生产准入。两条线都不允许借删行丢掉未评动作后声称全目录gap。

## 6. 对本任务三个入口的兼容性结论

| 目标入口 | 必须保留的真实语义 | 现成整数Bellman能否替换 |
|---|---|---|
| P256 M4/M9 | h⁻¹(Ev−β(sqrt(1+Var v)−1)−fee)，向外端点、完整像域检查、冻结ρ/λ/β、受界原语 | 不能；没有这些非线性原语及其向外误差合同 |
| H36 complete paths | 原I/S目标、5首动作的完整固定续行、最多36实际槽、TAIL逐剩余WAIT、tick/10^10费用；每槽仍调用原horizon1树 | 不能；h≤3停止树并非36槽已声明续行，p=1也不允许删掉原_point_risk向外矩计算或非线性h⁻¹ |
| rectangular_tv_two_pass_v1 | 全图／全行准入、共享真实叶、逐行矩形TV lower、同一完整可行P*及同点有号梯度、paid face、一次Gap | 不能；两状态alpha／有限停止没有TV104整行、完整DAG、signed gradient、P*与lower共同来源合同 |

这不是单纯把score limb数从176增大即可解决的问题。当前源证明的是另一目标和另一有限域；其精确最优值经P256整数转换，仍只是那个期望效用模型的值，不能伪造成NDU包围。

仅在另外冻结的特殊线性化目标中，才可检查beta=lambda=0、相同终值／停止时刻／观测树、gamma=1/(1+rho)及费用除法位置的逐项对应。已有反例稿也允许确定律等退化等价；本任务当前非零lambda和完整风险合同不据此切换。

H36当前接点是 numerics._call→原tree_solver.solve→_backup→inverse；其源码6c1e06ed3e7510717d69557f856023f552cbeeee与原solver ddcd7f372c5e8a67538e31d65bfdde720f3dc1f1已读。逐调用原计数、局部返回、末检查失败和原异常均保存，不能靠原生化抹掉。

two-pass当前接点是lower.inverse_envelope中的原e.inverse(point(rhs.lo))与完整模型backup中的原a.inverse(rhs)；源码755acb91b79a7ffac483484de4a530605cd72777、32ecefb1f1cd4b6fc6a292095b060f5fdb6c0173。点逆100000／全逆200000是逻辑预留，原lower没有执行名义P0内部值；不能移植成“两个native最优行相减”。

## 7. 最小可实施接缝，而非另一套求解器

现成可复用的是宽整数基本运算实现经验、受界buffer布局、版本化输入／图像绑定、owned调用、原件先留存和不确定结果停止机制。不得直接复用资格adapter的旧key：它写死520-call上限和integer-bellman-native01/sequence，构造阶段还会进行6次native及6次VM准入，并采用隔离资格slot；它不是已经无副作用的生产query函数。

对本任务最小数值增量应位于原P256 primitive／inverse接口，保留现有host图、owner和selector：
1. 新版本明确绑定M4或M9及完整参数字；输入是原P256 raw整数端点和严格域，不把F64中点或未归一化质量值装成Interval。
2. 若先加速一个inverse，仍需其依赖的带方向乘除、平方根、logcosh和有界求逆；端点必须向外并保留整段rhs像域门。原h1树和two-pass全图算法不因后端变化重写。
3. 宿主继续使用原累计Work／绝对deadline和原reservation；原生计数单列，不冒充旧Python原语实际次数。成功端点先写入原Progress／trace，再做原末检查；晚取消保留局部结果但不返回成功。
4. 接口绑定完整task／encoder／model／objective／law／fee单位／state／point／action／policy horizon，输入原件和source/image/runtime身份。字符串或hash仅作身份，不证明校准、可观察充分状态或权限。
5. 原有P256→Q32向外转换及MP1独立pending/ack可继续沿用。NDU net utility中已含的费用不能再次扣除；物理调用／评分成本另在同一预算入账。一个动作gap或五条固定continuation不升级成全H36策略regret。

这五项是缺失接口的最小约束，不是本审已实现的新后端，也不授权新的科学执行。当前最有根据的路线是复用原算子和host控制，只为缺少的数值原语建立窄native版本；无需再造一套Bellman目录、运行器或owner。

## 8. 可直接用于架构总稿的替换段落

“HIA 已具有整数原字检查、终点阈值选择、Q24 alpha评分，以及两隐状态／两终止动作／h≤3的宽整数质量Bellman原生实现。后者固定资格保留526次native与另6次Core VM，独立记录复核覆盖全部520 owned回执和1,968返回节点。当前host raw解析器另有版本修订，原526不自动转授新runtime。上述有限期望效用内核不是本项目P256递归风险型NDU；H36完整固定续行、矩形TV two-pass、同点梯度和既有owner仍需原P256及其真实共享预算。可复用HIA的有界算术与owned执行机制，缺失的是具有原目标／向外数值／范围／身份／费用保证的窄native接点，而不是再给旧alpha结果换名。”

## 9. 证据与范围

主源码：compiler b5ca56fbe1db20b7eb216e32b87a909a9f399858；HIA43fe377bd3186fe78544efccf0f990fd9d6d1b9a；adapter f21fddcafc5b3b69c0bfb76c034a33fee0325720；current raw ba89df2aa8e5dcd51b75d4012500b080e0ae6603。
原生结果5d421219442aadf162b682d4132cf866df7a82b4；ROOT结果a40d0059582044ee8a03ea8bfda4ef03d9200a7e／报告9e0c746a609c42570efaf1a101010927136aea7c；VM结果3f9857654d0fc6004efa91bf4ccb78fffa36ba14。
当前版本说明0ff37f224b797dd3195b0b1d6938ee440a1d2951／fe90e5d3519d5d59ccd39977936ef62de4bdf5ff；Q30合同70c5d9e71c390e89be78f457043731f5f783434e；删行结果32f0a778cdd449021e60d1006ad914506d899459／独审检查9bfb64e9a58fb3adbc076c999b98f5d0263052aa。
SOURCE_AND_EVIDENCE_V1.json保留精确路径、完整SHA／bytes、非递归树、读到的原件与语义阅读范围、13件逐字比较和目标源pins。本人先前编写的H36适配器在此只作接口对照，其独立接受仍以ROOT／General原审阅为准，不把重复读取计为新peer。本次没有查询私有controller registry、UNKNOWN job或实际设备，没有读取自然媒体／权重来推断新质量，也没有新增科学样本或训练结论。
