# PFT、Hepta Cell 与 HIA：当前研究状态

本文件以实际已保存证据更新状态。旧过程记录仍在各版本目录及Git历史中；此前累计的状态全文保存在[69484581快照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69484581c57cac09b493b52e65925f0df83f0212/research/pft_stable_transport_20261230_9712/current_research_v1/RESEARCH_STATE_ZH.md)，不再把旧“准备中”段落排列为最新结论。

## 新完成：四主机单轮精确归约与私有207路由候选

固定186个已保存概率原子的四主机归约，邻近原子V2实际用1轮、4次worker取得规范结果，8个精确指标与先前参考值一致；V1为6轮、24次worker。独立保存记录审阅通过23,539项身份、终止及成本检查；独立BigInt数学审阅完成9,775次具名运算、6,941,630步最大公约数计算，从原始原子重新求尾部并核对全部8指标。原审阅器的编码错误和2,000,000步预算退出均保留在历史中。详见[实际结果与测量范围](../pooled186_neighbor_v2_public_v1/RESULTS_V2_ZH.md)。

完整worker wait4 CPU合计从1.439133秒变为0.244071秒，stdout从746130字节变为126208字节；整体owner CPU和端到端训练成本尚未完整测得。四台主机均由同一用户控制。原集中分布仅15090字节，仍需与集中传输和处理作匹配比较；本次没有生成新模型前向或概率分布。

私有NDU的207路由候选已完成115,270次真实Actor前向，并保留完整400字节输出和参数恢复记录。它在冻结TRAIN有限状态下满足191/377个目标，原60,607个保护别名均保持。独立保存记录审阅14,027,204个谓词通过，属于对原件的检查次数。净效用相对父策略提高，来源是带价格的调用数下降；平均收益下降的负结果一并保留。完整数值、原始记录与当前仍为负的净效用见[私有实际提交](https://github.com/TrillionniumFoundation/hepta-papers/commit/e4930f7b9425498f461f3823cc5f98235c0df537)和[独立审阅提交](https://github.com/TrillionniumFoundation/hepta-papers/commit/eb109ad12a3e4966c330a7a8d5f5b21996970ee3)。

多tick联合非负优势选择已完成一次真实材料化：原205路由加91或95个新类，生成296或300路由，保留150份科学文件共8086652字节。548个输入、26件绑定源码前后匹配；两个tick0 seed的精确正下界与J205相加的恒等式通过独立整数核验。完整child wait4 CPU为3.582265秒。这一阶段没有运行新Actor、DP或PMF；目标覆盖280或284仍须联合新头真实前向和完整新策略分布验收。状态为MATERIALIZED_NATIVE_VALIDATION_PENDING。新保存标量审计精确得到Gamma=J207−J205，因此联合条件下界为J_joint≥J207，不保证严格胜207；三臂实际仍待执行。完整155原文件与变分/占用证明已推[098c962b提交](https://github.com/TrillionniumFoundation/hepta-papers/commit/098c962b4480c27192095bf2eae30cc6879a36f6)。[完整材料化结果与独立数学审阅](https://github.com/TrillionniumFoundation/hepta-papers/commit/474d1998a72cdc42730f5e429d5778a71e9ee187)。完整原始状态、零占用别名和原205路由优先权保持约束。

## 新完成：逐条到达请求的持久原生helper

R2唯一实机执行完成88个已保存请求、176份退出后快照和单helper真实wait4 exit0。361件原文件1151643字节保全，Root独立核全部原件、inventory与raw stream。完整helper CPU为0.183011秒；owner自身CPU/墙钟前缀为0.152963461秒与3.369214747秒，不含最终receipt写出及退出。88次通信合计65.436971毫秒，含准备/保全查询合计2.649900243秒。[实际结果与测量范围](../native_persistent_sequential_actual_v2/ACTUAL_RESULT_ZH.md)。

R1首query发送前的SEND_DEADLINE失败保留。R2将一秒通信窗放在持久准备之后，准备/验证仍受115秒全程预算；新局部时长不是旧端到端窗口的同指标。14组字面控制、7个AST及全文回读先通过，随后唯一实机成功。

外部Runtime generation lease与adoption仍未实现，输入仍为已保存query。通过Indexed152的研究provider尚未进入最新默认weight worker包；下一步将持久router、真实body逐步hidden及同generation账本接入实际接口，测量完整系统费用。

## 已完成：同一运行时的逐条与批量原生路由对照

固定88条已保存query、generation 2的6272 B body和原HIA ELF，在同一精确CPython 3.14.4运行时完成single88与batch88两组：88个helper对1个helper，每组88次真实原生路由。完整176个u32结果、readbuf身份、前后源/输入身份全部匹配；独立保存字节审阅1730项通过，完整原始275件实际文件与642成员源/输入归档已保全。[完整结果、原件身份与成本范围](../native_saved88_runtime314_actual_v1/RESULTS_V1_ZH.md)。

这次完整arm wait4 CPU分别6.590930与0.212789秒，墙钟（含cleanup）分别7.11034983600257与0.24437938100163592秒；单次观测比值约30.974与29.096。两条路径同时改变helper启动、加载、序列化、留存成本，不能把差额全部归为纯进程启动。顺序固定A→B、各一次，未作统计重复；没有新增模型前向、权重构造或训练。native内部仍执行原gate的Q16解码/量化，不把这些内部操作计为零。

这88条query已预先存在，包括先前生成的递归输入；在线自回归不能提前取得未来hidden。下一步需要逐条真实请求可用的驻留调用及其generation/lease合同，或接回真实body后的批量调度与成本验证。该结果不等于LLM推理或去中心化训练的端到端加速比。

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
| 求满足指定行为的参数场 | 固定父body、结构约束和有限状态下，已有闭式rank-one、共享key约束及有限自回归实现推导 | 跨分布与大模型规模、真正新鲜整轨迹验证 |
| 存储后的真实模型编辑 | Native176当前12Cell完整词表与递归效果通过 | 原生算术图的全域形式证明；历史逐位漂移保持失败 |
| HIA可用性 | indexed13、Variable24、Indexed152联合运行和已保存88查询的逐条/批量原生对照通过 | 生产调用、全输入机器语义、多平台资格及真实body接入后的端到端成本比较 |
| 完整F32输出持久保存 | F32 raw sidecar V2原锁offline构建、12父控制和4个受控SIGKILL恢复通过 | 真正checkpoint/lease/驻留tensor生产闭环、断电情形 |
| Runtime接口 | 原接口控制及Indexed152实际模型后端、持久Session与76参数恢复通过 | 生产checkpoint/lease、崩溃恢复与多运营商闭环 |
| 去中心化权重编辑 | 本地四分块精确合并通过；四台同一用户主机的保存分布精确归约已核验 | 四个独立运营商的覆盖、传输、故障、成本和版本一致性实测 |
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

私有207路由候选及其独立原件审阅已经完成，296/300路由已完成材料化，当前继续真实Actor和完整新分布验证；每个新候选都须完成原生前向、完整策略分布与净效用验收。公开运行时已完成88条保存查询的逐条/批量对照，持久顺序helper R2已完成唯一真实88请求及完整保全，首轮发送前截止失败仍保留；真实body接线、独立轨迹、多运营商和生产部署义务继续推进。正常HeptaRuntime链已用于HIA资格。当前正常Kaggle readiness命令已结束，三个候选均401且authenticated/ready=false，remote_effect_unknown原样保留；未分配资源或重试认证。[云状态与实际运行分表](../runtime_indexed152_actions_actual_v1r2/CURRENT_EVIDENCE_TABLE_V1_ZH.md)。此前Colab提交前所有权拒绝及旧UNKNOWN不因Actions成功而消除。GitHub Actions承担独立后备实验，未冒充Colab/Kaggle运行。

全仓路径清点不等于所有文件语义审查。先前覆盖记录是10个仓库、11个完整ref加PFT子树共568001路径，语义读取48份完整、3份局部。生产安全、跨运营商收益、全平台机器证明和完整大模型训练不能由这些有限资格统一标为“所有blocker闭合”。
