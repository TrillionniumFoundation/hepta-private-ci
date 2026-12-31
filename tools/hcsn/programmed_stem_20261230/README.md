# Hepta HCSN 直接赋权与分化实验

本目录保存可运行的研究模型、原始结果摘要、对照和失败记录。使用 CPU 直接写入权重。感知和语言任务分别标明额外数据。**尚未得到通用基础模型，未开放设备动作或生产自修改。** 研究分支没有改变主干默认运行路径。

## 首日审计、模型权重和最新对照

[首日审计与选型](REVIEW_24H_ZH.md)汇总[全分支对象检查](all_heads/ALL_BLOBS_ZH.md)、[三档权重与全地址读回](joint_scale/FULL_ZH.md)、[原生角色](joint_role/README_ZH.md)、[两代分裂](joint_multilineage/README_ZH.md)、[真实本地消费](joint_language_owner/README_ZH.md)、[合并页到设备](joint_union/README_ZH.md)、[大整数首达入口](joint_entry/README_ZH.md)、[保旧失败](joint_context_fusion/README_ZH.md)与[跨题自编辑](joint_reset/README_ZH.md)。每项分别列出新数据、旧题、对照、已知退步和仍未完成的目标。

## 第五阶段的结论与复验

[阶段报告](PHASE5_ZH.md)区分[首次跨来源 113 对](fact_time/README_ZH.md)和[按问题词表手填后 2,618 对](fact_names/README_ZH.md)。两者分母均为 5,604 问。包含[原生浮点头写入](policy_head_v9/README_ZH.md)、[角色和版本](neuron_world/README_ZH.md)、[历史保护](fact_retention/README_ZH.md)、[跨应用读回](action_relay/README_ZH.md)和[安卓共同错误](action_mobile_state/README_ZH.md)。旧任务保护不能推出未来无损。

## 第四阶段的结论与复验

[阶段报告](PHASE4_ZH.md)汇合[历史对象核验](source_audit/README_ZH.md)、[手填事实与 9,000 问](fact_path/README_ZH.md)、[交叉注意力等价测试](fact_attention/README_ZH.md)、[HIA 全域调用](action_native/README_ZH.md)、[原像素接入](neuron_perception/README_ZH.md)、[独立计算器](action_live/README_ZH.md)及[跨代提问策略](policy_teacher/README_ZH.md)。MQuAKE 的 3,000 题中至少一种问法答对 1,279 题，三种都对 972 题。手填关系有增益，时钟未超过静态对照。真实窗口内的行动仍限于隔离运行和已知任务。

## 直接运行

在完整仓库检出中的本目录执行。已验证 Linux x86-64、Python 3.12、NumPy 2.3.5、SciPy 1.17.0、C11 编译器 cc。HIA 需要仓库里保留的 q24_lerp 源文件、core 与已固定的本机二进制。以下命令无网络、无数据集下载、无 GPU、无用户应用操作。演示数据为人工指定。

~~~sh
export OPENBLAS_NUM_THREADS=1
python -B run_stem.py --demo
python -B run_stem.py --demo --variant balanced
python -B intent/route.py 'Play a song from the 1990s'
python -B intent_field/field.py 'Find a movie theater for a show tonight' both
python -B intent_field/field.py 'Find a movie theater for a show tonight' base
~~~

[三路数字入口](standalone/README_ZH.md)接收轨迹、8×8 栅格和 8 kHz PCM16 的任意非空组合。权重能输出候选或拒绝，离线 HCU1 帧无执行权。英文入口区分七类，无法处理任意语言与请求。通过 base 与 both 选择父权重或局部修订，不能据此执行设备动作。

## 统一入口与后续验证

从本目录运行 `python3 -B seed/run.py --demo`。完整环境检查、逐字节打包、单请求接口与撤销顺序见[离线基座](seed/README_ZH.md)。该包有自己固定的依赖清单。后来的实验各自保留冻结点，表中的新能力需要按对应目录运行，未全部并入这个包。

| 研究问题 | 代码、证明和对照 | 检验结果 |
|---|---|---|
| 不同采样时钟 | [轨迹驱动](event_clock/README_ZH.md) · [推导](event_clock/THEORY_ZH.md) | 沿同一折线重分段时，标记处的保留和连续积分有不同条件。丢失的几何细节无法由时钟还原 |
| 会话状态 | [历史补参](dialogue_cell/README_ZH.md) · [主动追问](dialogue_ask/README_ZH.md) | 20,018 个旧前缀中，保护历史比只取当前轮增加 2 个严格正确和 4 个未经证实的完整草稿。合作模拟中直接规则加确认同样达到 304 正确、0 错误齐备，少问 160 次 |
| 事实与组合 | [可撤销地址](fact_cell/README_ZH.md) · [关系查询](fact_return/README_ZH.md) · [新关系](fact_unseen/README_ZH.md) | 六项新任务直接迁移 285/6,000，加人工关系规则 5,918/6,000。字典和图搜索同分 |
| 空间事实 | [位置与路径](fact_spatial/README_ZH.md) · [过期与修正](fact_online/README_ZH.md) | 仅用位置不能恢复路径次序。有限网格 624 个唯一路径问题中，保留所有位置和起终点的上限为 400。局部修正和全图重算另对照 593,582 次查询 |
| 冲突与拒答 | [StepGame](step_field/README_ZH.md) · [压缩](step_compact/README_ZH.md) · [所有极大修复](step_repair/README_ZH.md) | 7,000 个新干扰问题中增加 671 个正确、43 个错误，未通过无新增误答条件 |
| 改一行如何影响答案 | [写入](table_writer/README_ZH.md) · [筛选](table_where/README_ZH.md) · [答案影响](table_impact/README_ZH.md) | 新增正确结构不保证执行值同步正确，曾出现旧错误条件恰好给出正确计数 |
| 跨表泛化 | [跨来源](table_transfer/README_ZH.md) · [跨列运算](table_reason/README_ZH.md) · [共同误差](table_joint/README_ZH.md) | WTQ 新面板 14,152 题中，程序及答案一致的 12,080 题仍有 8,817 个严格错答。合并检查漏过 7,558 个，另拒掉 260 个正确答案 |
| 从提议到客户端 | [整数候选帧](table_bridge/README_ZH.md) · [独立读出](bridge_client/README_ZH.md) | 16 道合成题中 11 题返回数值，5 题拒答。C、JVM 和 Android ART 的固定输出字节一致。独立 Calc 临时工作簿经过四种状态、八次读回。没有向个人应用提交操作 |

### 新任务与直接改权

| 证据 | 实验结果和保留的反例 |
|---|---|
| [分支与事实归纳](fact_induce/README_ZH.md) · [漂移](fact_detect/README_ZH.md) · [表格写入](table_induce/README_ZH.md) | 在封闭关系库能主动辨别。新合成表格题从 333 提高到 386，原 22,033 题新增 22 个正确并损失 1 个。直接规则有相同结果 |
| [HIA 原生读出](step_hia/README_ZH.md) · [历史重叠](dialogue_transfer/README_ZH.md) | 掩码简化后的固定域逐项等价。22,825 段对话严格排重后只剩 693 段，唯一严格日历目标未接收 |
| [原像素控制](pixel_cell/README_ZH.md) · [少探测](pixel_sparse/README.md) · [最坏下界](pixel_probes/README_ZH.md) · [两端账本](pixel_bundle/README_ZH.md) · [字体](pixel_font/README.md) | 未知键 32 条从 832 降至 500 次操作。错误回显可造成错存，两端临时事务读回不能发现同源目标错误 |
| [文章问答](span_cell/README_ZH.md) · [可区分性](span_theory/README_ZH.md) · [一致尺度](span_norm/README_ZH.md) | SQuAD 原快慢读头 2,776，统一尺度后 2,945，指数单头 2,970。对抗问答三组仅 143/3,000。36 个头一致且作答时仍错 316/341 |

### 与主干的关系

[当前全文与分支审计](current_audit/README_ZH.md)核对主干 db55ef2 的 33,550 项文件和符号链接，其中 32,650 份正文按词组检索。最后两次主干增量为 [6 次提交、26 个变更](MAIN_DELTA_9.json) 与 [23 次提交、133 个变更](MAIN_DELTA_10.json)。新主干的有限总体区间检查不能代替模型验收。研究分支中的消费者和权重均按各自标明的源版本复现。

### 第三阶段的可复查结论

[完整说明、选择依据与待验条件](PHASE3_ZH.md)。以下各测量单独成立，不能串接成已获执行权的系统。

| 目标 | 结论和证据 |
|---|---|
| 同样的权重能否由原生接口使用 | [神经元](neuron_consumer/README_ZH.md)、[时间](neuron_elapsed/README_ZH.md)、[三路草稿](neuron_task/README_ZH.md)已接入隔离进程。官方读出仍弃权。另一个 [MemoryRead 窗口](memory_role/README_ZH.md)在合成时限、真实路径的 512 项检查上通过，同信息过滤器也全对 |
| 分裂后能否稳定长出新能力 | [词形生长](role_growth/README_ZH.md)经 [Rust 写入和撤回](role_bundle/README_ZH.md)完整复现。11,584 个问答中第一代多对 9 个，第三代少对 4 个。已隔离[时钟导致的遗忘](growth_law/README_ZH.md) |
| 何时保留原历史 | [时钟状态机](clock_machine/README_ZH.md)与[可逆存储下界、手写注意力](clock_compare/README_ZH.md)。十代可逆列至少 16 位。无限历史若可改任意旧值并退回，就必须保存随历史增长的信息 |
| 权重维数能否补齐语义 | [编辑余量](role_margin/README_ZH.md)、[句法作用域](role_scope/README_ZH.md)、[自然语言迁移](scope_transfer/README_ZH.md)显示，已有类型不够时不能只调末层。新任务 47/103，简单规则 71/103 |
| 如何读取真实会话 | [餐厅确认](dialogue_confirm/README_ZH.md)在 755 份任务仅填对 27 份。[长历史固定检索](long_read/PROTOCOL_ZH.md)在 470 道正题完整覆盖 408 道，30 道负题误接 21 道，[预设门槛失败](long_read/S.json) |
| 计算正确离能点对还有多远 | [整数解码](action_certificate/README_ZH.md)及[原生 HIA](action_integer/README_ZH.md)核对七个动作头。[像素单错修复](pixel_robust/README_ZH.md)与[跨运行时](pixel_pair/README_ZH.md)仅限试验面板。[公开安卓轨迹](action_history/README_ZH.md)中 5 次建议仅命中 1 次 |

## 新增的整体验证

| 要验证的能力 | 实现和复验 | 当前边界 |
|---|---|---|
| 长历史 | [流式注意力对照](stream_compare/README_ZH.md) · [原始时延范围](stream_compare/TABLES_ZH.md) · [随机生成元与二阶矩](renewal_moments/README_ZH.md) | 可压缩的衰减状态只需 24 字节，化简后的注意力也一样。精确随机键回忆仍需可寻址记忆 |
| 分裂后改权 | [职责分裂](field_division/README_ZH.md) · [缓存绑定](composition_cache/README_ZH.md) · [跨场景](composition_cache/TRANSFER_ZH.md) | 已知坐标变换可恢复。缓存漏掉权重代次会使 7,706 个更新失效 |
| 自检和自编辑 | [原型重放](rehearsal/README_ZH.md) · [子集穷举](rehearsal/SUBSETS_ZH.md) · [辅助路径](rehearsal_path/README_ZH.md) · [空对照](rehearsal_null/README_ZH.md) | 内部三条评分规则均未选中满足原联合条件的短路径。事后可行与自主发现不同 |
| 保留旧接受标签 | [证明与损益](selective_edit/README_ZH.md) · [HIA 与实际机器码](selective_hia/README_ZH.md) | 旧接受全部保持。新增 74 个正确与 20 个错配误接，禁止自行晋级 |
| 图像迁移 | [同源对照](sensor_baselines/README_ZH.md) · [校准](mnist_replay/GEOMETRY_ZH.md) · [不同采集域](optical_transfer/README_ZH.md) | 校准后 USPS 以 0.5B 读出最高，1B 净少 5 条。所有预设比较均未在两个域同时逐类保护 |
| 语言动作 | [三语关系](context_edit/README_ZH.md) · [新来源 SGD](context_transfer/README_ZH.md) · [交易否决](context_veto/README_ZH.md) · [SCAN 组合](composition/README_ZH.md) | 三代修改在 SGD 首轮没有改变决策。已知有限命令语法可完全匹配，解释器亦可 |
| 表格任务 | [WikiSQL](table_cell/README_ZH.md) · [真实 Calc](sheet_organ/README_ZH.md) · [Android](mobile_sheet/README_ZH.md) | 公开问题只检验操作和列。两端 96 个结果均吻合，仅覆盖固定 24 个操作与列组合 |
| 设备输入与输出 | [桌面](digit_form/README_ZH.md) · [Android](android_form/README_ZH.md) · [错绑](mobile_binding/README_ZH.md) · [六轨](cue_organ/README_ZH.md) · [29 个新键](cue_edit/README_ZH.md) · [口语](cue_speech/README_ZH.md) | 1,440 个时刻为十个预对齐输入组合。原生按钮时序固定，口语读回跨识别器差别明显 |

新增目录的复现命令中，engine 指本目录，data 和 knowledge_weights 是同级实验输入目录。旧命令保留各自实验的原工作目录与依赖要求。所有设备试验使用独立实验目录或测试运行时。没有对用户文档、系统闹钟、生产模型或主分支执行更改。

## 多感官权重和闭环复验

[小版](knowledge_stem/README_ZH.md)从自写笔画与音素生成 656,640 个 F32 键参数。它不使用前述旧入口的有监督声学读头。另有相同状态核和扩充读出的[三档版本](sensor_tiers/README_ZH.md)。最大版参数近十亿，任务仍只有十个数字。约 4 GB 权重块按代码重建，直接可读的[小型 Q24 权重](knowledge_distill/KEYS.i32.z.base64)与[读出示例](knowledge_distill/README_ZH.md)另行保存。

|问题|证据|结论边界|
|---|---|---|
|扩大地址表是否增加能力|[0.1B 至 1B](sensor_tiers/README_ZH.md) · [一次扫描](sensor_tiers/ONESCAN_ZH.md)|1,700 条对齐正确 468 → 600，错位笔迹误接 22 → 67，未通过|
|权重能否移植|[指令路径](simd_repeat/README_ZH.md) · [旧光学原键](address_export/README_ZH.md) · [整数读出](knowledge_hia/README_ZH.md)|原键可核验加载，Q24 存在翻转首选的反例|
|能否形成手机或桌面命令|[双轮复测](modal_alarm/README_ZH.md) · [三路编辑](orbit_field/README_ZH.md) · [重组穷举](all_triples/README_ZH.md) · [预算上界](rank_collision/README_ZH.md)|命令结构正确也能传播识别错误，冲突时无自动执行资格|
|手填声音能否被读回|[参数修订](voice_return/README_ZH.md) · [跨读头](voice_independent/README_ZH.md)|开发读头扰动 138/140，另一读头 83/140，未测人耳可懂度|
|主干能读哪种接口|[序列和冻结](hcsq_bridge/README_ZH.md) · [十类合并](hcsq_digits/README_ZH.md)|Rust 切片可验证 8×48 输入及 1×384 读出，改形状要换身份，真实授权派发未测|
|词序和位置决定什么|[流式](action_stream/README_ZH.md) · [多面板](joint_replay/README_ZH.md) · [新来源](mtop/README_ZH.md) · [作用域](scope_edit/README_ZH.md)|可重放 51,129 个前缀，截断前的结论仍可能改变|
|HIA 成本和恢复边界|[标量](hia_loop/README_ZH.md) · [分组](hia_loop_batch/README_ZH.md) · [冷启动](hia_recovery/README_ZH.md) · [见证](hia_witness/README_ZH.md)|分组保留实际调用，慢于直接动态规划。两个本地存储同时回退仍可恢复已撤销输出|
|模型切换后如何重放|[状态前缀](resume_edit/README_ZH.md) · [已撤回候选](live_rebind/README_ZH.md)|按已锁定模型输出重算变化后的后缀，不向真实应用写入|

## 证据导航

|要核查的问题|实现和复验|主要限制|
|---|---|---|
|为何选择双状态事件核|[架构比较](ARCHITECTURES_ZH.md) · [历史对照](history_audit/HISTORY_ZH.md) · [4,665 份文档](coverage/README_ZH.md) · [权重编辑论文](WEIGHT_RESEARCH_ZH.md)|有界时序状态和完整首达分布具有不同含义，未证明全任务最优|
|时钟与权重怎样落地|[状态方程](STEM_CHECK_ZH.md) · [HIA θ](HIA_THETA_ZH.md) · [原生定点读出](native_head/README_ZH.md) · [整数运算](ready_circuit/README_ZH.md) · [时钟实验](clock_organ/README.md)|部分数值仍由宿主实现，精确规则不代表自然任务可靠性|
|三种规模是否带来收益|[0.1B、0.5B、1B 构造与重建](TRACE804_ZH.md) · [三档完整读回](TIER_RESULTS.json) · [偏置对照](tier_pen/FOLLOWUP_ZH.md)|大文件按档释放。使用原固定 Git 对象及 --keep 可重建。未证明大规模优势|
|父权重能否跨传感器分化|[笔画](PEN_PROTOCOL_ZH.md) · [图像](optical/README_ZH.md) · [均衡](optical_balance/README_ZH.md) · [逐代](optical_lineage/README_ZH.md) · [合成声学](voice_output/README_ZH.md) · [编辑](speech_edit/README_ZH.md)|类别相同，图像依赖派生地址，声学效果未由独立听者验证|
|能否理解新请求|[七类意图](intent/README_ZH.md) · [手写 Transformer](intent_control/README_ZH.md) · [局部编辑](intent_field/README_ZH.md) · [多轮槽位](task_memory/README_ZH.md)|初版两列在 13,765 条中判对 13,004，深度补偿后 13,036。三类各退步 1 条|
|能否保持并撤回|[七职责与参数场](FIELD_ZH.md) · [隔离候选](direct_owner/README_ZH.md) · [反馈交接](feedback_handoff/README_ZH.md)|需可信宿主、同序输入和独立复查，不能撤销已发生的外部效果|
|能否持续自我改进|[跨仓](OCTOBER_TRANSFER_ZH.md) · [延迟反馈](delayed/README_ZH.md) · [收益分摊](credit_assignment/README.md) · [跨域风险](disagreement/README.md)|跨来源、逐代、强固定对照均有失败，不能自动晋级|
|能否操作真实应用|[Android](ANDROID_ZH.md) · [隔离表单](live_form/README_ZH.md) · [输出回读](OUTPUT_TASK_CHECK.json)|推理与数字编码已跑。隔离表单 8/10，手机系统应用及第三方宿主未验证|
|三档权重真正读了多少|[完整前向](tier_intent/README_ZH.md) · [来源核对和修正](tier_intent/CORRECTION_ZH.md) · [判决余量](tier_check/README_ZH.md) · [内部写入](tier_circuit/README_ZH.md)|三档都跑了已见的 700 条，完整读出未超过小模型|
|深层写入能否迁移|[逐层补偿](depth_transport/README_ZH.md) · [跨任务](depth_transfer/README_ZH.md) · [按语义重建](semantic_transport/README_ZH.md)|大批结果用低维等价路径。更换任务后读出可辨，未得到稳定新增收益|
|编辑会损伤什么|[新来源 CLINC](cross_intent/README_ZH.md) · [局部扰动](field_risk/README.md) · [事件风险](jump_ndu/README.md) · [逐代资格](lineage_risk/README.md)|旧面板全部保持也能新增范围外误收，未得到真实外部回执|
|意图能否形成可消费的结构|[53 个槽位](slot_expansion/README_ZH.md) · [自然请求](slot_replay/README_ZH.md) · [多值记忆](slot_memory/README_ZH.md) · [事务回放](slot_replay/TRANSACTION_ZH.md)|严格事务条件下完整正确 8,376 / 13,765，草稿仍有 4,540 条错误|
|跨语言如何分化|[双语词场](bilingual/README_ZH.md) · [新生与撤回](pair_edit/README_ZH.md) · [原生合并](hia_lineage/README_ZH.md) · [复核](pair_edit/NATIVE_ZH.md) · [256 个子集](pair_edit/SEARCH_ZH.md)|代理指标通过的 8 组与目标同时改善且误收未增加的 18 组没有交集|
|能否比较候选真实损益|[封闭清单协议](finite_feedback/PROTOCOL_ZH.md) · [成对界与 NDU](finite_feedback/BOUND_ZH.md) · [新动作层](action_field/README_ZH.md) · [成对审查、全表和撤回](finite_feedback/README_ZH.md)|清单内损益不同于未来服务风险，不得用于发放执行权|
|如何提取日期和时刻|[日期与时刻](bilingual_slots/README_ZH.md) · [首轮测量](calendar_eval/README_ZH.md) · [边界权重](clock_spans/README_ZH.md) · [六分区](transport_eval/README_ZH.md) · [循环权重](loop_field/README_ZH.md)|仅计日期与时间位置。新提取在六组无标注句中都增加了误报|
|真实运行了哪些设备步骤|[临时窗口](calendar_form/README_ZH.md) · [双桌面](calendar_eval/LAB_ZH.md) · [手机 ART](android_calendar/DEVICE_ZH.md) · [Rust 四子细胞](organ_bridge/README_ZH.md) · [可恢复索引](closed_consumer/README_ZH.md)|11 条合成草稿与 6 次回退。未安装应用，未写入个人记录|

保留文件中每项实验各自的锁、环境与时间边界。额外复验需要对应公开数据和原仓的固定 Git 对象。复核旧权重请使用原版本，不要跳过摘要检查。新增研究结果不覆盖原指标。
