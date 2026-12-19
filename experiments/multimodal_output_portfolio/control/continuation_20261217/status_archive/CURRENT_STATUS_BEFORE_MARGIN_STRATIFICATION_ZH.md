# NDU 多模态输出组合：当前状态

本轮状态以以下固定提交和正常工具原件为准；沿用既有文件名。此前状态保留于 [312fbbe 之后的完整快照](continuation_20261217/status_archive/CURRENT_STATUS_BEFORE_20261218_1000_ZH.md)。[研究报告](continuation_20261217/NDU_MULTIMODAL_RESEARCH_DECISIONS_ZH.md)给出控制形式、训练分工、原件与适用范围。

## 本轮固定快照：完成约束实际运行、零文本增益定位与四 crate 工程验证

本快照新增 A+B 完成约束四臂的正常 succeeded/0：12 个 gated 提案全部 hold，16 次文本固定 μ 增益均为0，无门对照4次commit且末轮音频下降。Route A 原源码已完成320测试与整份归档验收；native history和Group消费者已分别由0fb38623/e0969050应用，新工程事件67e13bb0/run50466428852最新观察为queued。两个科学run的980份已保存原件正在统一保全；临时收件缓存重置不改变远端运行或已发布原件。

| 范围 | 实际完成或观察 | 剩余验收 |
| --- | --- | --- |
| 一般 NDU 与资源分配 | 一般 driver/HJB、编码充分性、数值误差及未知费用推导保留；新增计算率平方根扩散、条件 KKT、格点误差和真实价值残差界 | 系数来源、统一误差常数、一般 g 求解、STOP/reset、共享参数优化和自然收益；有限子问题不代替这些条件 |
| F32、Cell 与错后保全 | 925d28 的原词→Q24→20 维 stem、843c1a7 的真实 Cell owner 接线和 3a8ad6d 的 control 原 Result/owner 双错误保留已应用；645aa9e 再把完整 NDU EvaluationReceipt 与 Sparse checkpoint/signal 经私有 prepared result 保留到 admission 后 | 固定 645 新门尚无本快照已验收结果；真实 producer、新 profile head 训练/校准、decoder/effect 与状态充分性仍未闭合。事实保留不等于同轮 neural→utility 反馈；返回 Err 不证明 native 已执行或未执行 |
| Z 回归坐标桥 | [428e2a6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/428e2a64f20735bbf05ddaa560ee40251677462e) 两源修复的whole-NDU门run50455357053完整验收：155/155测试通过，XML/nextest均0skip，4指定叶实际成功；584成员ZIP与3771数据检查通过 | 5阶段70源针字节全同，fix/fmt后无补丁；不称fmt后重测，也不外推Neuron/Agentd或四模态自然训练收益 |
| 原645三crate工程门 | 事件 7ff9f589 固定 645aa9e，whole Neuron/NDU/Agentd；280 个源针、45 条必要叶，原 CLI build→test→scoped fix→fmt 和时间预算保留 | 新整 crate 总用例数及实际结果未知；不借旧成功或源码静审覆盖本次，也不把已发布事件写成已运行通过 |
| 旧 3a8 三 crate 门 | run 50426317393 实际 failure；原 JUnit 814 项：788 成功、26 失败，XML skipped=0；nextest 另报 6 skipped。CLI build 为 0，test 为 100，fix/fmt 均未开始 | 26 失败同在真实签名 fixture 的 Fleet attach 初始化；两源修复已由 5fb0eb7 应用。旧失败原件不改，修后通过须看新固定源实际回执 |
| 旧 Neuron/NDU 门 | run 50417917466 固定 925d 源，平台 completed/success，完整两 crate 步骤及 artifact 上传成功 | 大 ZIP、全部 JUnit/197 针/后处理差分仍须独立完整验收；平台成功不先写具体用例数，也不覆盖 843c Cell 或 3a8 双错误修复 |
| NDU、缓存与账本旧结果 | 原 NDU 153 项/584 成员保留；缓存 50395766805 的 fix/fmt 均 0、没有 test，四份真实后像已应用；账本 50387340004 为 136 个 JUnit 成功、46 命令均 0、548 成员完整原件 | 缓存旧 236 通过与 fix600 秒失败分开保留；后像未重测；账本另一个显式 ignored 增长测试没有执行，不能写 137 全运行 |
| 私有 owner 与具体编译错误 | 50386516568 为 391 个最终 JUnit 成功，fix600.054742 秒超时、fmt 未开始；50398509641 的 CLI build0、test no-run 编译101，原 Sha256Digest Display 问题由 b891865 仅改公开 as_str() | 两个原 CI 均保 failure；修后只接受新固定源结果。旧 Prompt50406283311/V3 50410430082 失败原件已正常收取，不重放旧源 |
| 持久化生命周期 | Stage1、五入口显式 attempt 迁移和 ca42f67 的 V3 轮换均已应用；旧历史只读、pending/未知状态不自动再训练 | 固定新源工程门、故障恢复和长期增长、外部调用者与真实部署；诊断资料或原成功返回不自动获得 commit/权限 |
| 历史模型与 first12 | 15 个模型资产共 1,525,810,627 B 曾完整核验；first12 的 12 次真实四模态 forward 成功，30 件原件完整保留 | 历次安装、传输和报告失败仍保留；当前 E64 只按下方独立作业记账，不反向覆盖旧失败或未知成本 |
| P v11 媒体准备 | 原作业 1a28cbe464c-774e-773b 正常 succeeded/0；152 件、2,117,385 B 全部接收，ROOT 559 项原字/JSON/角色检查通过；16 个参与者，8 train/8 eval 不交。实际 metadata 为445路径、5,730,161唯一字节 | 本阶段 encoder_forwards=0；完整媒体准备和身份验收不等于语义质量、自然泛化或训练完成，接收端没有再次读取原大视频 |
| E v11 真实编码 | 原job1a28cf58bac-774e-78e9 succeeded/0，64/64 forwards、16packets、hooks16/64/32；295件/2767770B完整接收，ROOT1358项检查通过；64向量、98304有限F32词、16concat验收 | 原accepted/training_executed/natural_semantic_quality_established/portfolio_improvement_established均false；文件身份与有限范数检查不替代训练、producer授权或语义质量 |
| 四臂神经训练 | v2 job1a28d2f4e89-774e-7b10 succeeded/0；16 proposal全部commit。parent/manifest/verification与14诊断路径已独立接收；四臂有限eval CE均改善，factorized严格高于joint约3.25e−8 | joint/ungated checkpoint相同，joint−static区间跨0，32代表文本全空。P06_02首步费用降45/4096，期望质量仅升4.50e−8；完成约束和真实byte梯度错配未闭合。490路径/74105304B全原件接收仍在进行 |
| 传输和历史未知 | 成功canonical/分片、失败partial、显式后继及独立成本逐件保留；P 已消费其已核组装来源，E 已实际消费 P 结果 | 旧unknown成本仍为null；future fence不证明过去未执行或当前全机quiescence，后续成功不改写旧历史 |
| V9 失败与 V10 实际收件 | V9 的 exit1、0objects、model_loaded=false及完整失败原件保留；V10 success0，回执报告16视频/1,956,384,776 B，69件业务原件/972,935 B及完整stdout均已归档 | 元数据接收不等于接收器再次读取大媒体；P与E运行、资源和各自输出接收范围另列，不由组装成功推出训练或自然质量 |
| 非负 d 的有限资源参考 | 固定 m=4、N=64：16 例通过、12 拒绝、766,480 个独立完整格点、原 worker6575 检查；19 叶/21 业务文件 231,174 B 全部接收；独立只读结构检查5538项通过 | 只验证固定可分离子问题；未重跑 oracle，未把 5538 与 6575 混成同一检查数；原格点哈希不等于保存全部逐点流 |
| signed-d 有限参考 | 独立固定源实际成功：16例/12拒绝/766,480点/worker7380检查；负系数反例中原greedy值−2、新方法值−1。19叶及report/manifest共252,292 B已归档 | 独立原字/结构验收7848项通过，与7380分账；ROOT补齐55 B stdout、0stderr。新方法不沿用旧非负HIA packed-gap接口，不证明连续或神经全局最优 |
| HIA | 227行候选与16例映射已归档；manifest/validation/workload/compiler/cost/artifact合同及objective原H结果完整读回；首次source_artifact请求accepted后unknown | 原job查询目录FNF不证明未执行；未进入candidate、编译或VM/native。lowering_refinement仍仅unsigned scalar acyclic shared，不外推signed/loop证明 |
| 资源与覆盖 | 四臂child wall269.312437秒、CPU253.325619秒、RSS543780864B；parent aggregate CPU255.835763秒。600秒/1GiB/CPU100外层正常结束；E原费用和295件完整bank验收保留 | 没有逐臂计时或完整物理费用分解；峰RSS不可相加。827123参数head训练、冻结encoder，不是foundation encoder训练或自然总体收益证明；旧云/HIA未知仍保留 |
| 计划—论文—实验—生产对应审计 | 43 blob/42路径宽审保留；1da0eef9已推完整固定索引：main45f4共12595 blob路径、research3f02共20368；4353目录SHA匹配。该research具名精确版本全文账203路径 | 完整目录核对不是全仓语义审计；3f02之后Route A实码另记。infer-core真实恢复、消费者与其他未覆盖正文继续审阅 |
| 共同 profile 与 Route A | fb486b6a真实checkpoint→Prepared→同请求scalar/native→owner及D_base+5n+9共同帧已通过run50461949445：320测试/6 binaries、26指定叶、零failure/error/skip；1856成员/41,098,841B、282针、5快照、46命令及8357独立数据核通过 | 原test绑定fb486；fix/fmt后5文件60941B补丁经静审但未复测。typed16与共同profile桥、真实critic覆盖、完整费用与默认Agentd调用仍开放 |
| A+B 完成约束实际训练 | job1a28d6921e7-774e-7d8d succeeded/0，224树/16提案；全部候选结构complete，但12 gated全部hold，16次文本μ增益0。ungated4commit、末轮音频负增量。32代表文本为单个合法但无目标质量的字符；204项ROOT纯数据核通过 | 三主原件与48小原件身份已保全，完整490路径75,797,956B统一归档中；尚须修复proposal跨实际argmax/EOS边界，无自然总体或foundation训练结论 |
| UTF8 完成构造 | 正常组件job1a28d54fdf5-774e-7c84：32768检查/30656合法转移/18 Unicode例/257首偏好，e47f45d1已推；A+B已实际消费相同codec | 非空合法UTF8不保证语义。NUL/控制字符仍属于结构语言，质量由独立内容门评价 |
| 历史恢复与实际Group消费者 | 0fb38623保留完成capture历史并允许合法用量修订后的只读恢复；e0969050将同请求实际scalar与回执/未知边界接入Group选择；两实际提交/28路径/8源身份已核 | 新四crate完整CLI→test→fix→fmt事件67e13bb0，run50466428852，327针/33必要叶；最新queued，未把静审或320 Neuron测试套到本次源 |

旧[四臂审阅及完成缺陷](continuation_20261217/neural_media_training_pyav11_v2_actual/review/FOUR_ARM_ACTUAL_RESULTS_AND_COMPLETION_DEFECTS_ZH.md)保留原结果。新[完成约束实际报告](continuation_20261217/completion_constrained_v1/actual/RESULT_ZH.md)记录合法STOP/menu/oracle与固定μ门的完整运行：门阻止了零文本增益提案，接着推进明确的离散margin与最小范数头编辑。旧目标、负结果、全部hold与资源记录不改。

V9的[完整失败归档](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f5c1b6f237c90dced40a1a92a6b2dd2810e1c915)保留 source/graph 身份、零对象、原 stdout 与终态。V10 作业 1a28c5f11e5-774e-72da 的[最终收件索引](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/88c760f06d287db2a0ce97046ed73f8342f501c7)确认 68 叶 857,735 B 加完整 receipt 115,200 B；8 页 stdout 与磁盘 receipt 原字相同，stderr 为 0。全部 69 业务原件与正常读取原件已随 [7f831b70](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7f831b70469ae231feffdc24a7cf5965197b07fa)归档，接收端没有重哈希大媒体。P 的元数据输入上限仍为 8 MiB，输出为 4 MiB/152 件；E 为 8 MiB/295 件、64 forward，600 秒外层及扣除 shim 后的原窗口保持。预算和完成资格分别验收。

P 的[完整收件报告](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/645943ca44e6ab3f98a98e0bd355ca6f7c6b3297)及正常终态已归档。E 的[完整接收](continuation_20261217/epic16_encode_e11_actual_v1/ROOT_RECEPTION.json)与[结果说明](continuation_20261217/epic16_encode_e11_actual_v1/RESULT_ZH.md)保留全部295件原字；unit范数最大F64 point偏差1.5717262602521487e-7，16个concat逐字一致。实际参数744371488与API744371512相差24尚未解释。后继训练的[冻结请求与失败原因](continuation_20261217/neural_media_training_pyav11_v2/SUCCESSOR_BINDING_ZH.md)保留正常目录错误、原9源与独立资源账；新结果只按实际终态和完整原件判断。

旧 3a8 门的[执行回执](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/eb555741ada9be73b8279c1e851b08d772d388f8)、[完整 JUnit](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/ead3fa5ee72f95a6d48fc6a4726d7a77d9dfa792)及[原 test stderr](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/533920ee06de09d912e7364447807a1e4b76405a)分别支持命令返回、XML 结果和另外 6 个 skip；这些计数不能互相替代。后处理未开始，不能把这次失败称为修后或 fmt 后验证。

非负原件与HIA准备源已随[ea500b18](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ea500b18ba48f27f6ed3bc708ae01662731d1b9b)归档；signed的[实际归档](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/182915c2bdf5533fe9a6a1fd954a3313060f95fa)与[独立验收](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/1e5f997cda4c2462af582839861a6eccbc311d17)分别保留原运行和只读数据核对。worker成本均截至最终report写出前，外层成本由各自H回执界定；不作不同输入的速度胜出比较。

## 研究判断

encoder 形成共同信息状态，再以递归 NDU 控制多个真实生成过程，是可实现的训练和推理方向。Merton 结构适用于共同预算、联合风险和真实同时执行的资源组合；随机选择一个生成动作是另一个变量。现有证据支持条件数学与有限实现，没有已验收的四模态端到端质量优势、共享神经参数全局最优或全面替代 BP 的结论。

## 此前固定来源证据（当前状态以上表为准）

| 项目 | 当前事实与范围 |
| --- | --- |
| 仓库覆盖 | main 8e49 全树 12,592 路径、239 Cargo、190 workspace 成员、52 Hepta crate；55 件全文及明确局部语义阅读。main 1c9bba2 的四个 Rust 增量已审，盘点 12,594 文件。另已完成 main 009f202 的 provider-turn snapshot 净差分3文件/543新增行及3文件全文审阅；准确范围见[owner与main增量原账](continuation_20261217/owner_terminal_joint_design/OWNER_JOINT_TERMINAL_DESIGN_ZH.md)。固定快照的计数和阅读范围不自动外推到后续main。固定main009f另完成12个新文件全文（301,978B／7,813行），已与旧三份阅读账去重；[新审阅](continuation_20261217/main009f_encoder_pipeline_audit/MAIN009F_ENCODER_PIPELINE_REVIEW_ZH.md)确认真实Q24投影/序列reader存在，但媒体encoder、decoder完成回执与在线NDU连接仍缺。7c2c37a是旧PR base。最新已审固定main430f相对009f有15提交、净1测试文件+4行，Root完整读608行/19773B，生产净差分0；[范围原件](continuation_20261217/main430f_incremental_audit/READ_SCOPE.json)不外推为全仓每行已审。 |
| 生产接线 | 另有 19 件全文、5 件局部的逐件阅读账本；Q32 owner 评价/proposal 和窄 terminal 的真实 Decision/Outcome→训练→发布→载入→预测路径存在。通用 CellUpdate、完整 joint critic 及自然控制消费者仍需接线。 |
| 共享前缀 | 新独立 V2 已实际完成：12 端点与原 25 步端点逐字相同，600 batch/4,800 sample 调用，36 checkpoint，18 个拒绝场景无新增调用。完整 1,243,496 B/49 成员 ZIP 在 afff73a；2038c6c 的独立 reader 又核 865 个 NPY header、全部 600 trace 与 36 checkpoint。旧未知请求历史保留，不能据 V2 改写。只关闭同进程固定网格分段恢复，不等于自然 NDU 收益。 |
| 联合经验 Rust | 14ef7d2 增加不可变 joint model，保留整数 count/N 和真实配对；e8732f2 增加固定风险 entropic backup，内部从该模型查询，continuation 必须完整，所有经验/总体数值保证仍分别记账。源码已双审。 |
| Rust 实际工程门 | run50287439796绑定bc45090，已在原workspace实际完成just test→just fix -p→just fmt：59测试全部通过，含4个新owner与12个joint/entropic测试。原1,466,256B/332成员ZIP及35项独立复核在890ffef；4个实际fix/fmt后文件已按原preimage应用。其中1处Clippy改为同语义match guard，其余为格式；测试绑定fix/fmt之前的源，后处理源未额外重测。 旧e873的54/55与harness失败原件保留。 |
| 新Rust数值与生产更新 | [52a8584完整报告](continuation_20261217/owner_numeric_actions_v1/actual_50314502248/RESULT_ZH.md)：64测试、46命令、六组严格接收；两个实际numeric格式文件按正确前像应用。后续[8c4bc46私有更新](continuation_20261217/terminal_table_update_v2/ROOT_APPLICATION_ZH.md)已推源码，尚未编译测试；旧数值门不覆盖它。 |
| 正单调有限求解 | 456c9b0 的正倾斜/Fenchel 证明与 b451a9a 的 Python 参考已发布；实际 6 组、18 次成功求值、43 次预期拒绝。保留 Gaussian Euler 负权反例及有限 facet 偏差，不把正权经验算子当连续总体解。 |
| 经验到总体 | 08b8ffd 给冻结 payoff 的独立校准、统一类与 W1 路线，并证明当前容量内的数据自适应反例。唯一固定算术检查 exit 0、CPU 0.25555 秒，原源未改；不是自然 IID、严格 F64 区间或策略改善证明。 |
| 严格经验数值包络 | 149c6ad 的整数/Fraction区间核心已独审；314f189 保存首次实际8成功、4内含独立有向参照、26指定拒绝全部通过，CPU0.190504秒。输入域内成功返回的CE区间有证明；52a8584已完成六组真实Rust point/owner/model/target绑定与严格区间接收；生产普遍数值字段仍None，tilted weights与总体范围开放。 |
| policy90 | ddb85c8 完整 44 件原件；16 encoder、1,152 旧状态、1,156 新检查，四组逐位兼容最大差 0，四态有理概率及 14 顶点独立核对。没有训练或新 rollout，accepted=false。 |
| HIA 有限控制 | TT run 50228551485 实际 2,304 native 与 2,304 fresh VM 一致；170 成员 ZIP、原资源与身份已闭合。不是高维张量、浮点生成或物理采样证明。 |
| 当前HIA合同与新实际核 | 6cf6c13已发布实际22例四臂、object/ELF、5 SMT与完整成本账，64成员ZIP171,192B。整数终值核的正常与overflow均符合原语义；baseline=candidate、净收益未证明，旧canonical读取unknown保留。最终tiny参数的条件解析绑定给出四条风险质量行与Z=55/128，没有新增native执行或扩张为浮点/tensor/GPU能力。 |
| Natural36 | 原 11 件/5,469,231 B 完整；独立复算 1,264 指标最大差 9.992e-16，另 14 输入比较在原门限内。无模型/RNG/训练重放；旧 1/7/25 独立全网格仍不可改称早停前缀。 |
| 早期格式门 | 修复 Git 线程配置后 run 50254848491/attempt1 已成功实际调用 just fmt，完整 89,571 B/57 成员 ZIP 在 88f2a69。其源码是 29d14d2，不能替代新 e873 Rust 测试。 |
| 根目标与风险状态 | 9cc4/487720完成固定根η、随机折扣与η变换证明及首次7/7精确检查。88e968f保存有限隐藏状态双滤波/DPP首跑：6组、134策略、16,402条完整原路径，128主策略在两种参考观测分布下与独立穷举一致。物理belief与风险mass必须分别保留；完整策略域限于非零风险和相同support、可行预算。 |
| 训练误差与更新门 | c3955df给自归一化偏差、随机分母联合界、ESS反例和可行误差步。c967b4c首次实际完成4轮partition梯度训练、262,144条路径计数：1步接受、3步hold，Z由0.71875降至0.6250455421，距共享独立策略类最优0.625约4.55e−5。完整历史反馈类最优0.25未达到；固定PRNG不证明条件IID，非自然模型训练。 |
| 序列缓存实现 | f6c3430的6个Rust文件已由6da03ec接入固定源码、原workspace两crate工程门。run50304023397真实编译因缺两个include_str文档输入失败，完整187成员原件在fed0f26，尚未进入JUnit；V2 run50335953407实际200pass/1fail、35未运行，1200秒超时；6新增测试pass但完整门失败。9843b06保留194成员ZIP；7c6aef7新V3门50373299389当前build/test/fix/fmt步骤in_progress，固定同f6并先构建真实CLI。旧消费者/owner current-use/跨重启边界仍须接通。 |
| 四媒体联合训练首跑 | 840c44f完整发布正常Colab首跑：16输入context×4有序输出模态对×4轮，共262,144路径；实际发送并接收text/PNG/WAV/AVI完整bytes，两共享参数3步接受、1步hold，最终ω=p=3/4、Z=55/128，达到预先固定两参数类最优。最优同模型static Z=29/64；扣固定反馈fee后的CE改善严格下界67/1856>0。完整科学ZIP274,385B与独立原件包307,416B，接收reader独立复核通过。是有限codec与随机生成模型的真实训练，不是自然语义foundation model。 |

## 当前最直接的理论与实现路线

完整固定 payoff X=r+C(S') 先冻结，再使用有效独立校准样本，能直接接当前 count/N 接口，无需先估出高维总体 TV。连续无原子总体与有限经验表的原始 TV 恒为 1；hash 和 immutable target 不会解除数据依赖。已给 N=1,024、16,384 个状态的容量内反例，经验与总体 CE 误差始终大于 14/15。

真实政策改善采用两份完整冻结策略的评价误差：只有根 critic 差的有效下界减去两份误差预算仍严格为正，才接受。严格受限经验数值包络的首次检查已完成；真实owner→joint窄终端adapter已经实现，原workspace59项实际测试通过；六组实际Rust point与参考区间身份已由52a8584绑定；独立校准、总体范围、支持/continuation、节点覆盖和实际 actor 残差都须有自己的证据。

## 保留的负结果

teacher 候选 CE 0.5213081062，仍低于 static 0.5866760645；count-tail v5 改善区间 [−0.0023542241430545487, 0.0219752058802012493] 跨 0，均未接受。Natural36 的 7→25 步 cosine 平均增益仅约 0.000106585，sampled 约 0.000083978，第三 seed 为负。同输入重构保留 identity-copy 基线。

EmbeddingGemma 2的15资产已经完整拼装并核LFS/Git/SHA，首12修复批次也已真实12 forwards成功，完整收件进度以上表为准。原524178767 B前缀、V1 set报告失败和原CPU/RSS缺失继续保留。普通Colab原runner的32MiB文件增长上限不能容纳1488915288 B权重，未改限额或分片绕过；Kaggle认证故障也保留。本轮完整模型编码使用正常desktop CPU环境。真实自然64-forward、神经四臂训练、自然质量收益以及HIA高维tensor/梯度/GPU执行仍开放。

## 云资源与原件

新的tiny业务仅一次正常plan、execute、collect，实际计算成功、原件验证及release均确认。owner整体198.273秒；worker记录CPU54.849714秒、发布前wall55.092881秒、RSS109,805,568B。正常T4分配不表示使用了GPU；32MiB是文件增长限额，不是RAM额度。原owner的numerical gate字段未篡改；独立接收reader另给finite pass，记录见[tiny完整原件](continuation_20261217/tiny_multimodal_joint_20261218_v1/ACTUAL_RESULT_ZH.md)。

旧 Colab 请求的 execute/manifest/terminal 三锚已恢复；原 CAS 只见两个日志。原 collection-only V3 明确返回 COLAB_FIXED_CLOUD_RUNTIME_NO_LONGER_EXISTS，19 件旧科学数据未取回，失败保留。

新业务 ndu-generator-step-projection-20261218-reproduction-v1 的唯一原执行，后来由正常inspect-v5观察到REMOTE_TERMINAL/compute_succeeded；当前CAS完整449 B stdout自报云端scientific_complete与transport_complete。正常collect-v2仍实际返回COLAB_FIXED_CLOUD_RUNTIME_NO_LONGER_EXISTS；CAS只有两个日志，19件科学文件未回收。649e466已保留原runner身份、安装源码闭包和缓存原件。终态写入先于逐文件缓存，因此终态与缓存失败可以并存；源码不能证明runtime消失的责任方或时刻。云端打包自报不是接收端科学验收；旧unknown历史及future-launch fence均保留。

Kaggle 11:31正常evaluate三账户均HTTP_ERROR；11:46同一普通qiqian quota入口实际定位为refresh/HTTP401/UNAUTHENTICATED，尚未进入quota或notebook。240 B完整stdout及源码追踪已在40a8dc2发布，另两账户的HTTP阶段未确定。没有账户轮换、凭证修改或科学任务提交。

B0–B6 的关闭条件见 [BLOCKER_ACCEPTANCE_ZH.md](continuation_20261217/BLOCKER_ACCEPTANCE_ZH.md)。持续按具体证明、源码、真实执行与原件验收推进；没有建立周期续研任务，也没有把计算等待或已用时间当作目标完成。
