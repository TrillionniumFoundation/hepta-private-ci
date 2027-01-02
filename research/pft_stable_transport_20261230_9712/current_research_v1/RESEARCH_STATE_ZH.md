# PFT、Hepta Cell 与 HIA：当前研究状态

本文件以实际已保存证据更新状态。旧过程记录仍在各版本目录及Git历史中；此前累计的状态全文保存在[69484581快照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69484581c57cac09b493b52e65925f0df83f0212/research/pft_stable_transport_20261230_9712/current_research_v1/RESEARCH_STATE_ZH.md)，不再把旧“准备中”段落排列为最新结论。

## 本次接续：实际结果与 Runtime 路径修复

HIA 固定 r3 已在独立新环境完成真实冷启动资格，11 项检查和精确七文件恢复通过；B3 及所有权回收原件已保全。此结果与原 x230 环境恢复、原 HIA33 请求分别记录。[完整实际与 Root 复核](https://github.com/TrillionniumFoundation/hepta-papers/tree/3021affeedb46ab5fbd56cec5b966929425ad586/research/hia_fixed_r3_new_cold_actions_actual_v1)。

私有 NDU 的首次可编辑状态上界 V3 已实际完成，完整原件与独立接收通过并发布。正上界仍不证明可部署策略的净效用为正；新固定尾密度/mean Bellman 的更紧上界处于源码准备阶段，没有把原 UNKNOWN allSAFE 请求改成成功。[私有实际与复核](https://github.com/TrillionniumFoundation/hepta-papers/tree/3021affeedb46ab5fbd56cec5b966929425ad586/research/ndu_first_edit_upper_actual_v3)。

同一 12 个保存真实锚点的四臂比较已实际完成。F64 一步梯度与精确有理更新后舍入在 12/12 个 cell 的保存权重逐字相同；F32 解析与 F32 梯度相差 239 个目标词。独立保存行读回已核 48 组响应残差与 hybrid margin。此项没有新模型/native调用，也没有匹配计时设计，不报告训练加速比。完整原实际包已保存 Library，补充解释与精确读回包正在发布。

Runtime 原 run [53254708511](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53254708511) 实测为：locked 全目标/全特性构建通过、新 7 项实际通过；收取 JUnit 使用错误目录导致整体失败，原 23 项未执行。原 artifact 完整保存并通过 313 项接收检查。R1 只修复 JUnit 的 workspace 相对路径；新版本独立准入和运行结果单独验收。[原失败、官方来源与 R1 说明](../direct_ssh_owner_build_once_v1r1/ROOT_R1_REVIEW_AND_PRIOR_ACTUAL_ZH.md)。

## 最新推进：解析更新与梯度基线的同问题对照

已完成并全文复核[解析头与投影 GD 的关系](../projected_head_gd_equivalence_v1/PROJECTED_HEAD_GD_EQUIVALENCE_V1_ZH.md)及[公平比较合同](../projected_head_gd_equivalence_v1/FAIR_COMPARISON_CONTRACT_V1_ZH.md)。同一固定 H、K、完整残差 R 与保护投影 Π 下，最小范数解为 R(ΠK)†；从零开始的投影 GD 在合法步长下收敛到同一代表。单目标 z=Πk≠0 时，η=1/||z||² 的一次 GD 就是 rank-one 解析更新。

多目标的一步条件、不可拟合残差与谱收敛已经明确；预条件一步与伪逆相同，但不能省略预条件求解成本。普通 GD 另有无需 SVD 的合法步长 η=1/||ΠK||F²。解析/GD/预条件三支的特征、保护、目标残差、求解、存储及完整验收费用分别计入，代数等价不等于机器字节或耗时相同。[Root 全文审阅与工件核验](../projected_head_gd_equivalence_v1/ROOT_REVIEW_V1_ZH.md)已保存。本项没有新增模型或优化执行，不报告新的加速比。

## 最新推进：多节点组合条件、非线性保护与运行恢复

已完成并独立审阅[多节点受保护编辑组合证明](../multi_node_protected_edit_composition_v1/MULTI_NODE_PROTECTED_EDIT_COMPOSITION_V1R1_ZH.md)及[联合候选合同](../multi_node_protected_edit_composition_v1/MERGE_ALGORITHM_CONTRACT_V1R1_ZH.md)。在同一完整保护算子A下，Av_i=0的增量可以组合；给定系数还须核所有跨目标响应、预算Gram和真实rank/容量。非线性映射则有全混合区域上的交叉界LΣ_{i<j}||α_iv_i||||α_jv_j||，缩放局部端点另有L_iα_i(1−α_i)||v_i||²/2；不相交坐标和父点Hessian为零不能替代这些条件。

共同风险口径也已给出精确条件：固定同一η时分片贡献可加，各片自行优化风险后取平均并非pooled目标。手推有理反例中，两片局部增益为7/40与1/80，完整混合却下降7/400。父完整分布的最优η和真实联合候选占用给出有效改进下界；合并后仍需完整输出、共同任务效用和权威generation提交。此项是证明与算法合同，没有新增模型/策略/云计算或生产CAS结果。Root[全文审阅与版本核验](../multi_node_protected_edit_composition_v1/ROOT_REVIEW_V1R1_ZH.md)随包保存。

已完成并复核[非线性受保护边界编辑证明](../nonlinear_protected_boundary_edit_v1/NONLINEAR_PROTECTED_BOUNDARY_EDIT_V1R1_ZH.md)与[有界算法契约](../nonlinear_protected_boundary_edit_v1/ALGORITHM_CONTRACT_V1_ZH.md)。固定父模型和可编辑参数坐标，令保护映射为 G、目标映射为 F，A=DG、B=DF、P 为 ker A 的正交投影。线性化任务 Av=0、Bv=r 可解当且仅当 r∈range(BP)，最小范数步为 (BP)†r；这给行为约束的候选参数，不识别未知历史权重。

真正的非线性误差已有显式界：保护泄漏≤LG||v||²/2、目标残差≤LF||v||²/2。完整保护正则且 aL||v||≤1/4 时，法向修正球的自映射常数为25/32、收缩率≤5/16；理想不动点精确保留G。有限迭代、存储、量化及原生误差须另加，不能把单点 Jacobian 零空间当作真实输出精确保留。统一右逆、曲率和留域条件下，联合Newton及投影—法向方法都有二次残差递推；没有取得新模型的这些常数或运行该算法。

这也明确了 PFT/FBSDE 的边界：对已知系数求状态与从端点识别未知系数是不同逆问题。若已有父模型、指定可编辑类、额外观测及可验证局部条件，可以做受保护行为编辑；仅知道初始input与最终output仍不能一般唯一恢复原大模型parameter field。Jacobian与投影的构造可能使用反向自动微分，闭式末步不等于整套无BP或高效。

私有有限研究继续保留正负结果：精确Q绑定已核全60984别名；扩大的64项可选目录完成唯一实际前沿。最小最佳代表为k=1，k=1至13在固定Q分布下同最优值，k≥14均低于当前300。最佳绝对J约−0.05798103554920294，相对当前300约增加0.00001015625，绝对净效用仍负。[完整实际与语义审阅](https://github.com/TrillionniumFoundation/hepta-papers/commit/4da445b67ad23d0d4c2bf74e7d9b689a6c81b6c1)。固定策略/轨迹下，另以精确有理数余项界证明从Q净值改用RN64(r−C)后该代表的增益仍严格为正，原有界证明没有把整个最优平台等同为机器算术平台。[舍入界与HIA源](https://github.com/TrillionniumFoundation/hepta-papers/commit/919ce841e85b45ce90238f0886b00c2de8aa2169)。这不是新Actor执行或大模型训练加速。

固定共享线性层的全保护/目标可实现性也已有必要充分条件和最小范数代表：对U H=0、U K=R，P=proj ker Hᵀ、Z=P K，需要R=R Z†Z；自由rank-r因子类另需rankR≤r。实际hidden矩阵与秩仍未取得，不能把有限表oracle策略直接说成同一个共享头已经实现。[证明与原件](https://github.com/TrillionniumFoundation/hepta-papers/commit/18ac0a57fb52e3a897788092ebcdc4a92d0ad624)。

当前实际执行状态单列：原allSAFE Colab请求仍unknown，已取得阶段链的574项保存记录检查，固定原调用在24次PUT后因archive readback OSError离开，未到科学wrapper；原因尚无errno/traceback，不能自动重放。HIA新的33例冻结资格只尝试第一artifact，因选中部署的解释器文件缺失而worker未启动，0 context、0 VM/native、0 adoption；不影响早先独立版本的实际通过事实。原安装脚本与payload的精确来源已恢复，但尚未完成部署恢复。

正常Colab观察路径的判断已更正：真实registered view已经选择CPU600协议，先前额外selector候选对该view不兼容，已停止部署。六项实际mock测试的通过保留且只适用于其mock范围。正常原stage-inspect已尝试，H wrapper为launch_unknown；随后原status/read通道报告SSH owner停止，健康挑战通过不代表进程通道可用。没有替换owner、改ledger或更换原科学请求。[完整更正、实际测试及恢复状态](https://github.com/TrillionniumFoundation/hepta-papers/commit/c5deff1f0822f9d9f9860142cf0053f67b2bd753)。

## 新完成：真实 held152、完整原件及摘要缺陷定位

唯一 R3 运行 [53230001514](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53230001514) 已完成 152 次真实模型 forward、2032 个 token positions、88 个原生路由、64 个同进程父反事实和 155 个持久 RPC outcomes。12 个 teacher 达到原完整词表 margin 门，64 个保护输入的全部 50304 logits 与父模型原字节相同，四条序列依据逐次实际 argmax 到达 EOS；最终 seal.done 绑定已知退出与完整流。[完整实际报告](../runtime_weight_held_live152_actions_actual_v3/ACTUAL_RESULT_V3_ZH.md)。

独立保存记录审阅 44236/44236 项通过，并发现、保留 12 条递归 RPC summary 的共享 list 后缀污染。原 REQUESTS.jsonl、done request hashes、forward/native 当次输入副本仍保留实际因果前缀；结论以这些原件为依据，不使用污染 summary 证明递归。最小 list(ids) 修复只作为源码保存，未重跑或改写原结果。2534 件科学原件、两份原始 artifact ZIP、完整日志及各版接收/审阅失败已全量保全；Git 同时提供完整原 ZIP 的分段编码重构。

七个直属阶段 wait4 CPU 合计 88.193375 秒；其中 held_model 72.274754 秒包含 worker 69.423670 秒及 helper 约 0.369531 秒，不能重复相加。固定 fixture 已暴露，外部 generation 权威、多运营商、全局泛化与训练效率仍须单独验证。

## 新完成：四主机单轮精确归约与私有联合候选

固定186个已保存概率原子的四主机归约，邻近原子V2实际用1轮、4次worker取得规范结果，8个精确指标与先前参考值一致；V1为6轮、24次worker。独立保存记录审阅通过23,539项身份、终止及成本检查；独立BigInt数学审阅完成9,775次具名运算、6,941,630步最大公约数计算，从原始原子重新求尾部并核对全部8指标。原审阅器的编码错误和2,000,000步预算退出均保留在历史中。详见[实际结果与测量范围](../pooled186_neighbor_v2_public_v1/RESULTS_V2_ZH.md)。

完整worker wait4 CPU合计从1.439133秒变为0.244071秒，stdout从746130字节变为126208字节；整体owner CPU和端到端训练成本尚未完整测得。四台主机均由同一用户控制。原集中分布仅15090字节，仍需与集中传输和处理作匹配比较；本次没有生成新模型前向或概率分布。

私有NDU的207路由候选已完成115,270次真实Actor前向，并保留完整400字节输出和参数恢复记录。它在冻结TRAIN有限状态下满足191/377个目标，原60,607个保护别名均保持。独立保存记录审阅14,027,204个谓词通过，属于对原件的检查次数。净效用相对父策略提高，来源是带价格的调用数下降；平均收益下降的负结果一并保留。完整数值、原始记录与当前仍为负的净效用见[私有实际提交](https://github.com/TrillionniumFoundation/hepta-papers/commit/e4930f7b9425498f461f3823cc5f98235c0df537)和[独立审阅提交](https://github.com/TrillionniumFoundation/hepta-papers/commit/eb109ad12a3e4966c330a7a8d5f5b21996970ee3)。

多tick联合非负优势选择已从材料化推进至三臂真实验收。current205、joint296、joint300均完成冻结全域真实Actor返回，完整保全400字节输出、384字节hidden、参数恢复及各自策略分布；两候选保持原保护和SAFE，实际净效用严格高于既有207候选。绝对净效用仍为负，平均收益下降；计价调用节省与实际CPU成本分别报告，不能把前者称为端到端训练加速。完整原件见[040878de提交](https://github.com/TrillionniumFoundation/hepta-papers/commit/040878def636b852da90a9babec3038782d0d75d)，Root实际核对与成本范围见[5810bdbe提交](https://github.com/TrillionniumFoundation/hepta-papers/commit/5810bdbe8dabaf7dc94cd9c7fdb86c7116e6ca9b)。

独立保存字节审计V2已完成384个native容器、16,944,690个有限F64词、345,810个FENV事件及全部精确标量核对。其后置文件检查因对原ZIP误用8 MiB默认cap失败，V2原状态永久保留FAILED；另行一次身份补全R1已核完原2,158件、192,310,726 B，全部与V2保存身份一致，完整child CPU1.275694秒。组合结论是“固定V2已完成数值审阅节＋稍后的完整身份补全”，不证明两次观察之间文件连续不变。V1嵌套/扁平回执错误与补全V1历史路径拒绝均完整保留。[精确修订、有号补偿方案与失败谱系](https://github.com/TrillionniumFoundation/hepta-papers/commit/b084a9423b2b674344d1c0d727ac43d576316745)。

精确优先级索引先完成1,263行合成等价控制，再完成固定三臂172,905条真实保存观察的old/new/original路由与投影逐行比较，408件输入前后身份一致。激活路径重复状态序列化从最多两次减为一次，原优先级和输入拒绝域保留。真实保存记录检查完整child CPU26.181256秒；局部计时仅含lookup/projection，不含模型或新原生head。新索引尚未取得完整Actor执行的匹配成本结论。完整实测lookup原件与补全身份历史已推送[08561ca9](https://github.com/TrillionniumFoundation/hepta-papers/commit/08561ca959891a1a43c1f1a1f018415bee156dac)。

两候选同PMF的原因已经另行闭合：完整60984别名和256动作向量核对后，全部四个动作差异在five296基线下的精确到达概率均为0；seven300同样为0。第一次分歧必须先到达完整差异并集，因此同一已归档状态图上首次分歧概率为0。此论证不能把任意一项零占用编辑独立删除，也不等于权重、完整head输出、执行成本或新环境相同。唯一检查读4个occupancy文件、56个有理数，完整child CPU0.487271秒；无Actor、DP或PMF重算。[完整原件与证明9a5c1d3e](https://github.com/TrillionniumFoundation/hepta-papers/commit/9a5c1d3ed3469f6d237b53f117275113e19ecea0)。

当前300之后的93项缺口已分为16项既有路由锁定、29项实际输入保护冲突、48项旧逐别名非负充分门排除。新有号联合补偿方案以当前300为基线，保留原SAFE/保护和路由优先级，使用候选占用与风险阈值重优化slack；旧205的B和Γ不作为新增益。追加48的V2完整结构筛查已唯一执行完成：12输入8437754 B、全57635物理状态/60984别名、60607保护、original SAFE和旧300优先级通过，计划动作表58171 B，计划覆盖332/377。完整child CPU0.964217秒，658684项join检查；无模型、native、lookup或PMF调用。332仍是计划策略覆盖，未成为实际新head或收益验收。固定128世界新PMF已完整完成，追加48整包降低净效用：少调用没有抵过平均收益下降与风险增加，完整负结果及前一次报告字段缺失的失败均已保全于[私有d89f5f85提交](https://github.com/TrillionniumFoundation/hepta-papers/commit/d89f5f85718008a832f0f7495e94e2897232ab26)。随后对这48条的全部子集做精确目录求解：26世界110局部PMF、260个损失阈值、469300次DP转移和49次独立tail回验完成，458件科学原件完整。k=0至4的最优J等于当前300；k=5至48的最优J均严格更低。目录内没有严格增益，最大非降k=4，所有绝对J仍为负。该结论是固定目录的完整最优性结果，不推广到其它动作或输入表示；源码、证明与唯一入口已发布[私有d7af60b2](https://github.com/TrillionniumFoundation/hepta-papers/commit/d7af60b20f6077ffe375cb311d2a1b705b39da34)。完整child CPU9.376477秒、wall9.510155827秒，Root外层wall11.580869272秒；计时范围分开保留，没有新Actor或原生部署。完整实际原件与独立审阅已发布[私有a2602ff0](https://github.com/TrillionniumFoundation/hepta-papers/commit/a2602ff084db5b7fbecb4a017f6b3427d75339cb)。

原费用图的逐边字节和精确费用记忆条件也已完成：128 个世界、60984 个别名的原边闭合、单调费用、完整链接和原生舍入字已核验；完整 child CPU20.583084 秒，完整808成员包与实测误差推论见[私有2834cbee](https://github.com/TrillionniumFoundation/hepta-papers/commit/2834cbee2f19b9cfb183b74e28a49d8f2e250379)。这是后续精确控制的输入条件，不是新模型训练。全60984行精确Q绑定与64位可选目录的R1实际前沿现已完成，结果见本页最新推进；原V1错列的静态失败保留。全SAFE动作域共同风险阈值源码已冻结，原Colab请求在上传读回阶段离开，尚无科学结果，不将准备代码或保存记录审阅计作全SAFE求解完成。

## 新完成：逐条到达请求的持久原生helper

R2唯一实机执行完成88个已保存请求、176份退出后快照和单helper真实wait4 exit0。361件原文件1151643字节保全，Root独立核全部原件、inventory与raw stream。完整helper CPU为0.183011秒；owner自身CPU/墙钟前缀为0.152963461秒与3.369214747秒，不含最终receipt写出及退出。88次通信合计65.436971毫秒，含准备/保全查询合计2.649900243秒。[实际结果与测量范围](../native_persistent_sequential_actual_v2/ACTUAL_RESULT_ZH.md)。

R1首query发送前的SEND_DEADLINE失败保留。R2将一秒通信窗放在持久准备之后，准备/验证仍受115秒全程预算；新局部时长不是旧端到端窗口的同指标。14组字面控制、7个AST及全文回读先通过，随后唯一实机成功。

外部Runtime generation lease与adoption仍未实现，R2输入仍为已保存query。新[held generation研究接口源码](../runtime_weight_held_generation_v1/README_ZH.md)已基于固定hepta-runtime main准备：真实Session/Dispatcher、单helper逐条hidden、完整输出、provisional回复、最后seal.done确认持久化后提交。61件V1源码/基线/协议已保全。原控制launch在解释器文件身份检查处失败，尚未启动owner或控制；独立诊断已取得官方Python文件0777的具体观察。V2另修abort的流捕获完整性声明，保留原24控制并另加10项，合34项。新Actions运行53221554900已完成34项控制、已知exit0与完整原件，独立保存字节审阅5390项通过；[实际结果与可重建原件](../runtime_weight_held34_actual_v2/ACTUAL_RESULT_ZH.md)。真实live152/2032/88接线源码和独立审阅已完成。首次唯一Actions运行53226904043在读取相对admission路径时因CANONICAL_FILE拒绝，供给phase为空、模型owner未请求，0新模型/原生调用；setup-python已成功，其成本不写为0。[完整失败原件与定位](../runtime_weight_held_live152_actions_actual_v2/ACTUAL_FAILURE_V2_ZH.md)保持原样。新的绝对路径入口修订保持科学源和严格路径门不变，随后唯一R3真实运行及完整审阅已完成，结果与12条原summary缺陷见本页首节。[诊断原件与具体范围](../runtime_weight_held24_runtime_stat_actual_v1/ACTUAL_RESULT_ZH.md)，[V2源码与协议](../runtime_weight_held_generation_v2/README_V2_ZH.md)。该候选使用显式新provider，不改旧布尔HIA协议；旧profiles的done.counts增加provider_budget:null，旧journal不宣称逐字节不变。

## 已完成：同一运行时的逐条与批量原生路由对照

固定88条已保存query、generation 2的6272 B body和原HIA ELF，在同一精确CPython 3.14.4运行时完成single88与batch88两组：88个helper对1个helper，每组88次真实原生路由。完整176个u32结果、readbuf身份、前后源/输入身份全部匹配；独立保存字节审阅1730项通过，完整原始275件实际文件与642成员源/输入归档已保全。[完整结果、原件身份与成本范围](../native_saved88_runtime314_actual_v1/RESULTS_V1_ZH.md)。

这次完整arm wait4 CPU分别6.590930与0.212789秒，墙钟（含cleanup）分别7.11034983600257与0.24437938100163592秒；单次观测比值约30.974与29.096。两条路径同时改变helper启动、加载、序列化、留存成本，不能把差额全部归为纯进程启动。顺序固定A→B、各一次，未作统计重复；没有新增模型前向、权重构造或训练。native内部仍执行原gate的Q16解码/量化，不把这些内部操作计为零。

这88条query已预先存在，包括先前生成的递归输入；在线自回归不能提前取得未来hidden。后续持久顺序R2与held研究源码分别推进逐条到达请求和真实body接口；外部generation/lease及实际系统成本仍单独验证。该结果不等于LLM推理或去中心化训练的端到端加速比。

## HIA 索引、Runtime 与真实模型联合验证

**Indexed152 R2 已完成并通过原八项科学门。** 唯一运行 [53173533283](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53173533283) 绑定源提交 `21ecb6eff887aa0091902bf52ab273bdabc69cf6`：152 次真实模型前向、2032 个返回位置、88 次原生 HIA 索引路由及 154 次完整 RPC。12 个 teacher 的完整词表 target margin 均≥1；64 个保护输入实际走 parent，并与同过程父模型的 128 维 hidden 和全部 50304 logits 逐字相等；四条递归序列各三步到达冻结 EOS；每次返回后的全部 76 参数恢复通过。[完整结果、成本与原件](../runtime_indexed152_actions_actual_v1r2/ACTUAL_RESULT_V1_ZH.md)。

这次实际接通固定 generation 2 的 hidden→已封存 HIA ELF 索引→真实完整模型 head→持久 Session 输出。381 件源、12 件 Actions 绑定文件和 7 资产前后一致。四个原 artifact 共 41,304,975 B，全部保全；模型内层 1900 成员已核 CRC/SHA，保存记录审计 8,044,975 项和接口审计 2821 项通过，审计无新模型或 ELF 调用。公开原 ZIP 按≤512 KiB 连续原字节段提供，并附完整重组清单。

固定 64 点仍是已经暴露的 development fixture。12 teacher 和 64 parent 的历史 hidden/logit hash 差异全部保留；当前同过程配对通过不改写历史逐位失败。当前结论限定于这个 Linux Actions worker 上的有限组合验证，多运营商、独立留出与效率比较继续分开验证。

## 此前已完成的两条实际链

**Native176 同进程配对验证通过。** 一次精确rank-one构造和176次真实模型前向、2272个输入位置完成。12个teacher与12个递归步骤的margin均≥1，最小1065111/1048576；64个已曝光保护输入的完整50304维logits与配对父模型逐位相同；4条序列到达冻结EOS。88对hidden、未编辑50303坐标以及最终76参数恢复全部通过。Root保存字节算术审阅7472项通过，另一独立身份/成本审阅11631项通过，均无新模型重跑。[完整报告与原件索引](../rank_one_actions_matched176_v1_actual/PFT_Native176_Matched_Result_20261230_ZH.md)。

原状态仍为 `completed_matched_pass_historical_drift`：八个matched门通过，独立historical门失败，combined=false。当前同进程反事实效果与旧环境逐位重现分别记录。64例属于开发暴露数据，不能作为新鲜泛化样本。完整原始两ZIP、77件admitted源及所有审阅记录已保全Library；签名下载配置不发布。

**HIA Variable24 V2R1 真实机器资格完成。** 新链8个mutation、1个context、2次构建、48次VM、48次native；326项保存记录检查通过。17件服务工件2315682字节完整收取，包括object与ELF。有效N覆盖1、2、12；未执行140个模型hidden、N64或生产adopt。[完整实际报告](../hia_variable24_v2r1_actual_v1/ACTUAL_RESULTS_V2R1_ZH.md)。原注册UNKNOWN已按原request-key对账，旧context的E_HIA_NAME拒绝保留；R1仅修正module名称与已独立修复的响应解析路径，不修改195个源op、ABI或24个字面案例。

## 新完成的 geometry 与合成 wire 桥接控制

固定原 Native176 几何的唯一一次桥接小控制完成40/40（16返回、24预期拒绝），66对闭球严格分离；generation=2 的6272B body SHA256 为 `ceea54455e7074be3008d191f2a22684d4a174be934bf3fb80539e0166c109ac`。完整请求、高位u64错误拒绝、原始日志、前后源身份及wait4费用均已保留。[报告与原件](../native176_variable_index_bridge_delivery_v1/ACTUAL_RESULTS_V1_ZH.md)。

该桥接控制本身的 runner/Core/VM/ELF/模型调用仍为0；运输回执为明确标记的合成控制。child CPU0.115376s，launcher观察的owner及已wait后代CPU0.294802s，后者包含前者。后续真实联合证据来自上面的独立 Indexed152 R2 运行，不能把真实运行成本与这次小控制混为一项。

## indexed12 来源与失败修复谱系

联合验证所需的 381 件源闭包已冻结，连同清单与说明共 388 件文件保全；其中包括固定 Hepta 提交的 339 个 Python 模块、25 个 Runtime 模块和明确的 owner/worker 入口。[源、协议与预算](../runtime_pythia_indexed12_provider_v1/README_V1_ZH.md)。原 152 前向、2032 位置、88 native 工作量在 R2 全部完成；接口与模型两阶段分别通过，旧布尔路由协议保持原样。

本地首次接口资格尝试在进程所有权初始化时因 `/proc/self/task/5/children` 不存在而退出，owner 记录 `start_attempted=false`、`handle_returned=false`、`terminal_unknown=false`；没有启动接口 child、模型或 HIA。后续使用真实 Linux Actions runner，保持先接口、后模型的原顺序。

Actions V1 在 HIA 安装 roster 对资源文件的检查处失败，0 模型/ELF；R1 已返回 86 次模型和 49 次 native，随后目录扫描发生缺少 filename 的 FileNotFoundError，下一业务请求有 pending 而无 response，状态未知且未重放。[失败历史与当前表](../runtime_indexed152_actions_actual_v1r2/CURRENT_EVIDENCE_TABLE_V1_ZH.md)。R2 使用独立 namespace，仅对已枚举子项的 ENOENT 进行有界完整重扫；实际 111 次扫描尝试取得 108 次完整遍历，三条 `.pending-*` 竞态被完整记录，0 失败调用。R2 观察不重建 R1 没有保存的 filename，也不把旧 UNKNOWN 改成成功。

## 当前问题与证据对应

| 原目标 | 当前可支持结论 | 尚需完成的义务 |
|---|---|---|
| 从输入输出反推未知历史权重 | FBSDE解的唯一性不推出系数场可识别性；已有明确非唯一反例 | 额外观测、结构与选择原则须先固定，不能把缺失信息当待优化参数 |
| 求满足指定行为的参数场 | 固定父body的线性精确条件、有限自回归推导，以及非线性投影/法向修正的局部充分定理已完成 | 实际曲率/右逆/留域验证、跨分布与大模型规模、真正新鲜整轨迹 |
| 存储后的真实模型编辑 | Native176当前12Cell完整词表与递归效果通过 | 原生算术图的全域形式证明；历史逐位漂移保持失败 |
| HIA可用性 | 既有indexed13、Variable24、Indexed152及88查询对照通过；新33例未运行，选中部署文件缺失 | 先恢复原运行环境；另需生产调用、全输入机器语义、多平台资格及真实body端到端成本比较 |
| 完整F32输出持久保存 | F32 raw sidecar V2原锁offline构建、12父控制和4个受控SIGKILL恢复通过 | 真正checkpoint/lease/驻留tensor生产闭环、断电情形 |
| Runtime接口 | 原接口控制、Indexed152与held152真实模型后端、持久Session及76参数恢复通过；held152摘要缺陷由原wire/done记录独立审定 | 外部checkpoint/lease、崩溃恢复与多运营商闭环；summary副本修复尚为SOURCE_ONLY |
| 去中心化权重编辑 | 本地四分块精确合并通过；四台同一用户主机的保存分布精确归约已核验；多节点线性/非线性组合与共同风险验收条件已证明 | 真实联合候选和外部权威generation提交；四个独立运营商的覆盖、传输、故障、成本和版本一致性实测 |
| 高效训练与净效用 | 已有具体构造/执行成本，私有NDU逐代完整Actor验收及正负结果 | 匹配任务强基线、净效用转正、独立轨迹与跨来源收益 |

## 已完成理论及其范围

[有限自回归Cell实现](../finite_autoregressive_cell_realization_v1/FINITE_AUTOREGRESSIVE_CELL_REALIZATION_V1_ZH.md)把逐前缀完整词表严格margin、固定body和停止合同连接到完整序列及EOS。相同量化key可以共享可行补丁；同一实际状态的相反严格目标，或共同margin系统不可行时，构造不能实现两者。

[保护预算和容量](../preservation_capacity_v1/PRESERVATION_AND_CAPACITY_V1R1_ZH.md)给出可达条件、最小能量和泄漏界。固定128保护hidden的实际实秩为128；要求理想完整logits精确不变且只改一个全局线性头时，ΔW必须为0。该结果不排除非零容差或条件参数场。[完整父轨迹first-hit推导](../autoregressive_first_hit_retention_v1/README_ACTUAL_V1_ZH.md)给出条件保留率界；独立新鲜整轨迹、系统失败概率与自适应版本预算不能由已曝光token计数代替。

[共享key参考构造](../shared_group_reduced_margin_reference_v1/README_ACTUAL_V1_ZH.md)在固定小规模有理数问题中完成32次API控制、266项断言和333项Root保存记录核验。它没有执行生产模型或网络。

## 保留的负结果和成本

原共享全局头在新64输入上的严格保护为0/64，argmax保持63/64；完整原始数据保留于[joint76_new_retention64_actual_v1](../joint76_new_retention64_actual_v1/ACTUAL_RESULTS_V1_ZH.md)。Native88 V5的三个单位margin不足、历史身份失败也保留于[原报告](../rank_one_actions_native88_v5_actual/ROOT_ACTUAL_V5_ZH.md)。Native176采用新的当前父anchor构造，不倒改这些结果。

Native176完整科学child CPU26.285940s、wall31.377400565s、RSS735764KiB。Actions science阶段已包含它；七个互不嵌套阶段CPU合计42.909743s，不能再加一次内层CPU。Variable24服务CPU/RSS未返回，保持null；95.253s是coordinator工具跨度，64.684s是context客户端窗口，不能称为CPU。详细包含关系见各实际报告。

Indexed152 R2 的 model 完整自有进程树 CPU66.959556s、wall84.29905934s、最大记录RSS668516KiB；它已包含内层科学child CPU52.190075s和扫描成本。七个互不嵌套阶段CPU合计78.440377s。单独native runner的wait4 CPU/RSS及原始stdout/stderr未产生，保持null；setup-python、checkout、上传和货币成本也未完整计量。现有数据不构成与Native176或其他编辑方法的匹配加速比较。

本地Physical4原精确计算CPU11.259702s。common四次单播和双向payload合5757740B，相比1536B最终F32行补丁大得多；它不是四主机实验，也不支持去中心化通信加速结论。

AlphaEdit、StableEdit、MEMOIR已有[源码审阅和冻结比较设计](../baseline_execution_static_peer_v1/EXECUTION_PATH_REVIEW_V1_ZH.md)，尚未执行匹配基线，不报告SOTA或训练加速比。

## 私有NDU与当前开发路线

私有原始数据、动作/收益记录及相关Cell推导仅在[hepta-papers的研究分支](https://github.com/TrillionniumFoundation/hepta-papers/tree/journal/jmlr/research/ndu_net_utility_repair_971240_v1)保全，不复制到公开仓库。固定射线头的实际零增益、可观察单Cell诊断与后续完整Actor验收按独立版本记录，条件证明不代替实际新策略净效用。

私有207路由候选及其独立原件审阅已经完成，296/300联合候选已完成真实Actor和完整新分布验收；剩余目标仍须区分保护冲突、既有路由锁定与旧逐alias非负充分门。新索引已完成保存观察等价，补偿编辑与持久模型接线继续执行各自新资格，不修改或重跑原合格三臂来替换历史成本。公开运行时已完成88条保存查询的逐条/批量对照，持久顺序helper R2已完成唯一真实88请求及完整保全，首轮发送前截止失败仍保留；真实held body接线已完成有限fixture验收，独立轨迹、多运营商和生产部署义务继续推进。正常HeptaRuntime链曾用于HIA资格。此前正常compute就绪检查中三个Colab账户为ready、三个Kaggle候选仍401；随后原Colab科学请求已真实进入正常分配/上传链，但archive readback失败，科学run保持unknown，尚无结果。正常stage-inspect的源接口已核定并尝试；目前H进程/文件通道与owner状态阻塞恢复，未更换原身份或直接SDK重放。新的HIA33例也因部署缺失而未进入worker。完整失败与当前恢复证据见本页最新推进；此前提交前所有权拒绝和旧UNKNOWN均保留。GitHub Actions承担独立后备实验，未冒充Colab/Kaggle运行。

全仓路径清点不等于所有文件语义审查。先前覆盖记录是10个仓库、11个完整ref加PFT子树共568001路径，语义读取48份完整、3份局部。生产安全、跨运营商收益、全平台机器证明和完整大模型训练不能由这些有限资格统一标为“所有blocker闭合”。


## Runtime 只读观测补丁的实际构建提交

原 one-shot Actions 已返回真实失败：固定 Runtime837d、五个 overlay、Rust1.95.0 与 nextest0.9.137 的 locked 全目标/全特性构建通过，新7项实际通过；随后 JUnit 收取路径错误，旧23项未进入执行。原件已全量接收。R1 在新目录和新 workflow 中独立准入，仅修正 JUnit workspace 路径；实际新结果另行接收。原停止的 direct SSH owner 与原未知 Colab/HIA 操作不重置、不重放。
