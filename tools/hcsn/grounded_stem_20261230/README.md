# Hepta 干细胞实验 · HCSN 直接赋权与自编辑

**当前建议**　把输入驱动的双状态 HCSN 用作可编辑事件核。短动作使用从 0.1B 实体模型提取的读出。明确需要长期保持的信号采用带冲突和撤销检查的独立记忆。对精确访问记录保留集合对照，只在相同资源下有独立收益时才采用额外 θ 模态。至今未证明开放任务上的通用基座、全模态生成或持续递归自我改进。

本目录是独立研究分支。基线为 [fad954b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fad954b410ee4e7e320c9e6880d1243e584e5a3a)，主线增量已审至 [45441a24](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/45441a2417dfdabac4acd086cc708d1e2d2f9c19)。原模型、失败日志和负对照均保留。以下研究模型没有生产授权。

## 当前验收进度

[第十八小时核验](CHECKPOINT_18H_ZH.md)含[两次原 VM 选址](nh_resident_zh.md)、[合成约束与原隐藏卷](nx_resident_zh.md)、[子代合并反例](guard_product_zh.md)、[连续反馈与稀疏后验复算](route_window_cpu_zh.md)、[注意力计票对照](vision_attention_zh.md)及[未见说话人交付](saycomp_scores_zh.md)。原始识别失败仍阻止自动晋级。

[第十七小时核验](CHECKPOINT_17H_ZH.md)覆盖[实体反馈](feedback_zh.md)、[跨题库退化](feedback_sv_zh.md)、[第三来源](ap_results_zh.md)、[多机交付](joinrun_live_zh.md)、[反馈写回](joinrun_bank_zh.md)、[逐题切换](pair_physical_zh.md)与[双模态交付失败](audcard_scores_zh.md)。另见[主线增量审计](route_delta_ZH.md)、[48 列预算证书](route_joint_ZH.md)和[五档交付对照](audcard_gate_rated_zh.md)。后面三项晚于本次清单边界。

[第十六小时核验](CHECKPOINT_16H_ZH.md)涵盖[逐字节逆转与不可达证明](pf_minimum_cpu_zh.md)、[分化](pf_divide_cpu_zh.md)、[反馈长度外推](pf_feedback_cpu_zh.md)、[两图权重回放](sail_physical_zh.md)、[语音预算内失败](pacap_score_zh.md)、[工作簿](japp_cpu_zh.md)与[Android 受限接收](jphone_live_zh.md)。窗口后另有[双语算术留出](gsm_results_zh.md)。

[第十五小时核验](CHECKPOINT_15H_ZH.md)含 [0.1B 实体补丁](redial_install_zh.md)、[精简推理](redial_stage_zh.md)、[双机溢出和逆转](redial_transaction_zh.md)、[一处 F32 编辑后重新规划](compose_replan_zh.md)、[多步回输及三轨实测](pf_complete_cpu_zh.md)、[语音失败分析](pacoustic_score_zh.md)及[三项直接赋权](pf_saturation_result_zh.md)。窗口后另有[条件扩样](pf_tail_result_zh.md)和[真实路线 L](sail_l_results_zh.md)。

[第十四小时核验](CHECKPOINT_14H_ZH.md)包括[ReDial 物理分化](redial_physical_zh.md)、[在线短时改写](redial_link_zh.md)、[双机重启与错历史](owner_peer_zh.md)和[声学拒答的代价](openmic_result_zh.md)。窗口后另查至 [b342ce4c](pf_shift_audit_zh.md)，补充[保护读出和交替 θ 速率界](pf_shift_zh.md)。

[第十三小时核验](CHECKPOINT_13H_ZH.md)覆盖[原生 HIA 时序记忆](bind_native_zh.md)、[三档直接赋权](bind_interval_zh.md)、[跨语言复验](cross_score_zh.md)和[图声任务封存](kcycle_input_zh.md)。后续另审至 [221562eb](clock_audit_zh.md)，对齐尺度的平滑对照在终点略好。新增[观测误放下界](kscope_zh.md)与[延迟校正器](redial_guard_zh.md)。

[中文测试复跑勘误](cross_replay_zh.md)给出正确的审查摘要。[双语物理分化](timed_transfer_zh.md)和[双机撤销实验](kroute_pair_live_zh.md)已验证限定场景。原评分结论保持拒绝。

[第十二小时核验](CHECKPOINT_12H_ZH.md)新增[跨机精确重建](gate_recover_zh.md)、[实体计时子代](timed_cell_zh.md)、[原版 HIA 与多进程回滚实测](kroute_run_zh.md)和 [ABCD 留出失败](abc_results_zh.md)。主线另复核至 [7df9370e](evidence_recheck_zh.md)。

[第十一小时核验](CHECKPOINT_11H_ZH.md)新增[可装载独立权重](star_isolated_zh.md)、[推理部署](star_stage_zh.md)、[Doc2Dial 子代与分布界](doc2_bank_zh.md)、[六区业务回放](regional_zh.md)和[图表回读](regional_media_zh.md)。模型可回滚，跨域严格升级失败。

[第十小时核验](CHECKPOINT_10H_ZH.md)覆盖[六代实体编辑](meta_physical_zh.md)、[独立日语测试](meta_ja_results_zh.md)、[延迟后查关系](depth_delay_zh.md)、[12 级延迟与位置注意力和 θ 对照](depth_register_zh.md)、[双状态条件证明](delay_bound_zh.md)以及[桌面和 Android 实测](district_hosts_zh.md)。手写语言线索有明显作用，策略跨域严格改进仍未通过。按实际证据保留[整数额度门](budget_gate_zh.md)作为候选。

[联合检查点](joint_physical_zh.md)在同一模型中保留五个进度区域及关系、光学和原角色。另测[独立撤销](joint_typed_zh.md)、[两种反馈路径](joint_select_zh.md)、[Calc 和媒体](district_results_zh.md)。[扩展测试](inventory_extended_zh.md)与[最新主线差异](transfer_delta_zh.md)分别记录实现复验和上线条件。

[第九小时核验](CHECKPOINT_09H_ZH.md)包含[物理知识读出](knowledge_physical_zh.md)、[三轮实体反馈](progress_physical_zh.md)、[五域预选与回退](progress_select_results_zh.md)和[未知后继反例](unknown_zh.md)。首批外部问答与持续改进均未达标。

[第八小时核验](CHECKPOINT_08H_ZH.md)汇总了[六槽事件对照](typed_clock.md)、[实体光学权重](RECEIPT_PHYSICAL_ZH.md)、[人声留出](human_digit_hold_zh.md)、[训练与测试的决策边界](BOOKING_FRONTIER_ZH.md)和[跨步概率误差界](BELIEF_RATIO_ZH.md)。

[七小时记录与不晋级决定](CHECKPOINT_07H_ZH.md)、[六小时进度与未决项](CHECKPOINT_06H_ZH.md)和[首四小时记录](CHECKPOINT_04H_ZH.md)保留迭代次序、计算范围和硬件切换。代码与失败证据均在本独立分支。完整数组按构造器与 SHA-256 重建。实验用的原始数据、设备文件和多 GB 权重未纳入版本库。

| 最近推进 | 实际证据 |
|---|---|
| 直接赋权的选型 | [五角色 0.1B](HIA_STACK_ZH.md)和[扩展 0.5B/1B](hia_wide.md)均通过指定读出与回滚核验。只有大档能为 CLINC 与 Alarm 分配分离的输入行。未保护的隐藏表示仍有变化 |
| 自动编辑的外推 | [九步实体编辑](VENUE_EDITS_ZH.md)在已知数据改对 24 个场地。[BiToD 全测试](VENUE_TEST_ZH.md)上 610/821 条完整正确，比原策略少 3 条、手写先验少 5 条，拒绝晋级。两种语言共 33 次错参 |
| 端到端动作 | [第二批七槽盲题](BOOKING_NEXT_RESULTS_ZH.md)仅 10/64 次正确提案，[Calc 独立核对](BOOKING_NEXT_DESK_ZH.md)拒绝 8 次错参并重开、撤回 10 项。[双记录](booking_mirror_report.md)无法识别同时恢复旧快照 |
| 手机服务切换 | [第三批 72 题](SCOPE_RESULTS_ZH.md)全对 47 条，12 个允许项中 9 次提交，[Android 14 模拟](mobile_scope_report.md)逐项创建、重开、撤回，无额外写入 |
| 多轮留出 | [首次开发集](TURN_DEV_ZH.md)的 196/229 未转化为合成题上的可执行能力。[修订后官方测试](TURN_TEST_ZH.md)为 885/1,139，原版为 900。新 72 题仅 40 题全对。[Android 消费](mobile_alarm_run_report.md)拒绝唯一一次错误提交，应执行的 12 条全部漏掉 |
| 时刻与确认 | [三头注意力及最小状态机](hia_compare.md)在 2,305 个受限事件案例上全对。原 θ 模式与时刻槽仍会丢失确认上下文。[HIA 原版控制](hia_turn.md)及[独立草稿机](hia_draft.md)保留了逐轮和边界核对 |
| 权重和控制规则 | [HIA 权重选择](hia_field.md)、[跨来源周期](hia_generation.md)和[联合条件](hia_joint.md)分离可终止与持续改进。[新一轮局部写入](TURN_RESOLUTION_ZH.md)保留了开发集回退及撤销。[有限支撑的风险界](main_delta_zh.md)限于给定后继和风险形式 |
| 直接赋权与分化 | [四语 60 类](MASSIVE_RESULTS_ZH.md)中 946 个事件的三档前向一致，四语全对 777/2,974 组，未达到 30%。[11 笔自编辑](PEER_RESULTS_ZH.md)在新分区多 41 个正确及 8 个错误，拒绝自动升级 |
| 跨任务迁移 | [操作共享](BIND_RESULTS_ZH.md)在末批 46,056 条上多 117 个正确、少 662 个错分，但非目标 51 类多错 30 个。打乱同伴仍能取得更高收益。[新来源](ALARM_RESULTS_ZH.md)四面板均不及直接规则。[配对上界](ALARM_BOUND_ZH.md)证明两个英文面板上仅融合离散答案最多持平 |
| HIA 基座 | [整行输入](hia_readout.md)及[只给地址](hia_readout_ids.md)均在 V9 内完成完整 60 类累加、排序与拒绝。后者全批 54,301,784 步，输入 368,448 个地址，2,763,360 个分数完全相同。仍由宿主处理文本，固定程序每条至多 8 个事件 |
| 实际持久化 | [V3 原生复测](plastic_v3.md)中每笔日志及见证约为检查点的 9.95 倍。[V4 可逆表示](plastic_v4.md)和 [V5 写进程中断](plastic_v5.md)复核字节恢复。[双笔页](plastic_v5b.md)进程写入量约 3.37 倍，需要两笔一同确认，未验证断电或设备磨损 |
| 语言到动作 | [Android 14 框架](mobile_next_report.md)按结构化输入 30/30 符合预期，写入后独立重开和恢复。独立出题的[首轮](mobile_next_nl_report.md)18/36，[次轮](mobile_next_nlx_report.md)29/36，旧版本在第二批同题为 21/36。第二轮仍有一笔误设真实测试文件和两题标签冲突，均撤销。[数量与操作分离](mobile_next_quantity_report.md)是已见情形的回归。未在实体手机上验证 |
| 检查范围 | [测试清单](UNITTEST_REPLAY_ZH.md)逐项列出 393 个项目测试和 56 个上游测试。功能测试通过不改变以上失败结论。真实用户闭环、开放生成、全部角色准入与稳定递归升级均未通过 |

## 读者入口

| 想判断的问题 | 证据与结论 |
|---|---|
| 选取了哪些已有架构 | [范围与缺口](AUDIT_ZH.md)核对 41 个可见仓库、264 个具名分支。[增量复核](AUDIT_REFRESH_ZH.md)后主线和具名 HCSN 分支累计 12,134 个不同代码或 Markdown 对象。[140 个相邻分支](AUDIT_RELATED_ZH.md)和[后续 29 个主线提交](AUDIT_NDU_ZH.md)扩展至 16,483 个。[再追加 97 个主线提交](AUDIT_DELTA97_ZH.md)后为 16,727 个，[新 6 个提交](audit_follow_zh.md)增加至 16,739 个。[架构比较](architecture.md)区分 QVI、相位、移动边界、renewal、显式地址和各角色读出 |
| 怎么填权重 | [研究依据](literature.md)和[三档构造器](scale_replay.py)。DCT 投影、置换、时钟、角色探针、成对驱动与读出全部由明确系数生成。CPU 执行，无 GPU 训练、反向传播或预训练教师写入。使用历史训练权重作对照时另列 |
| Hepta 要求什么 | [接口审查](interfaces.md)列出 7 个族、11 个角色、56 项指标及权重和生命周期约束。[原生资格复核](role_audit.md)中有三个候选统计，完整绑定为 0/56。[四域 Rust 复核](native_q24.md)覆盖 528 个摘要和 53 份 Cell 输出。网页的六种动作头是行动角色内部的细分，不能替代全部角色 |
| 大模型有没有真正运行 | 三档原始 F32 参数均已逐张量构造、落盘及重读。见[构造与失败](architecture.md)、[动作前向](physical_ui_zh.md)、[层间刷新](physical_refresh.md)、[完整数组摘要](scale_results.json)和[实际更新行](physical_rows.json) |
| HIA 执行到了哪一层 | [HIA V9](hia_action.py)执行整数动作选择，Q24 原生算子推进 θ 插值。[V11 原程序](hia_v11_full166.md)回归 56/56。[分段入口](hia_v11_segments.md)在单次原预算内推进至 16 步。大模型矩阵和宿主适配仍有 NumPy/Python 运算，166 系数的图也与三档 F32 图不同 |
| 参数如何分裂、局部修改和回滚 | [参数场约束](literature.md)、[分片与读回](pft_paged.md)、[0.1B 原生代际包](native_cell_bundle.md)、[0.5B 和 1B 多页验证](native_paged.md)。三次本地提交均为 DENY_ALL。跨页目录是新增的实验实现，原版单清单仍受 1 GiB 限制 |
| 与 Transformer 比有什么优势 | [匹配的因果对照](causal_transformer.md)、[带误差界的刷新](refresh.md)、[流式时间与持久状态](streaming_cost.md)、[标量优化](streaming_scalar.md)。HCSN 可保留定长状态和局部读出，原始模型在长时任务上先输给注意力。显式三值状态机也能解决该任务 |
| 真实操作效果如何 | [0.1B 每步浏览器控制](LIVE_RESULTS_ZH.md)、[提取版](COMPACT_ZH.md)、[真人示范](human_controls.md)、[Android 记录](PIXEL_RESULTS_ZH.md)。没有访问真实用户账户或手机系统。浏览器结果只限离线任务，Android 回放有人工轨迹和指令 |
| 能否自行持续进化 | [编辑器跨代实验](transfer_zh.md)、[写字与识别的自编辑](PRACTICE_RESULTS_ZH.md)均显示收益有条件，尚未超过所有静态对照。正式发布必须与实验评估分开 |

## 最近可复核的结论

| 要验证的能力 | 实验和边界 |
|---|---|
| 凭手写知识理解多领域请求 | [CLINC150](INTENT_RESULTS_ZH.md) 在 0.1B 中实写 1,018 个非零关联，域内正确 2,696/4,500，域外误放 199/1,000。HCSN、[同知识因果 Transformer](intent_attention.md)和整数参考的 825,000 项分数完全一致。[阈值上界](INTENT_CEILING_ZH.md)证明固定打分下，若只许 50 次域外误放，全局双阈值至多答对 1,783 条 |
| 关系改写能否跨来源改进 | [495 个系数的修订](ROLE_INTENT_RESULTS_ZH.md)在 BANKING77 四服务下从 126/160 到 128/160，越界误放从 182/2,920 降到 109/2,920。CLINC 另一分区从 1,842/3,000 降到 1,719/3,000。拒绝默认升级。[条件 NDU](INTENT_NDU_ZH.md)给出新旧版本随拒答代价反转的区间证明 |
| 自改策略是否有用 | [查询顺序编辑](ORDER_RESULTS_ZH.md)完成 47 次实体写入，末 32 题仍比最佳固定策略多 11 次查询。[原生 Plasticity](PLASTIC_RESULTS_ZH.md)重开日志并复算五项指标，32 次撤销和重放成功，但相对即时父版本下一题净增 5 次查询。[分块快照](plastic_fast.md)保留有追踪和无追踪的时延结果 |
| 图音共同决定输出 | [两路一致的上限](duet_zh.md)、[分差门控](margin_zh.md)、[按人分组](group_risk_zh.md)。[新语音来源](group_risk_gsc_zh.md)的主档仍误放，最严档零误放的全部交付仅依靠一段录音 |
| 能否真实编辑并验证撤销 | [三语四路回执](organ_out_report.md)覆盖有限的文字、PNG、三帧 APNG 和语音。[原生 Calc](organ_loop_report.md)用新建私有表格，6 次正常编辑均命中，6 次错行均被发现，另 12 次停手。12 次撤销内容重开均恢复，原生成功标志却全部为假，见[回调分析](organ_loop_callback.md) |
| 动作错误能否减少 | [功能语义](semantic_report.md)和[禁用候选拒绝](refusal_report.md)在不同的公开桌面分片上检验。最后一片 328 个问题，保留 188 个正命中，错点从 5 变为 4，漏点从 68 变为 69。均为离线提案 |
| θ 和联合风险 | [多通道推导](multi_coupling.md)及[三路、四路 G4 实验](G4_RISK_RESULTS_ZH.md)的联合风险比最佳固定方案低 3.85% 和 9.15%，但仍输给即时贪心。外部随机过程的效果不能归于原主干或单独归于 θ |

## 目前最能区分能力的试验

| 任务 | 结果及可核对的边界 |
|---|---|
| 终局反馈能否改写物理权重 | [连续四次网页自编辑](ALIAS_RESULTS_ZH.md)使 0.1B 在相同 96 个新网页上依次完成 7、11、53、88、95 个。同反馈的离线符号图也完成 95 个。写入来自网页奖励，算法本身预置 |
| 换一个判据还能否直接用 | [词典与 Calc 迁移](ALIAS_TRANSFER_RESULTS_ZH.md)在 75 个有目标查询里完整答对 9 个。任何单一分组在这个参考上最多 56 个。原有完整网页成绩不代表通用语义理解 |
| 能否把多义关系写到同一子体 | [两组新读出](SPARSE_RESULTS_ZH.md)在 1,051 个精确聚合值的监督下写入 60 个词义和 606 个县域关系。词义、县域、旧网页分组和七头探针同版验证。撤销一个关系只改两个方向。符号算法也全对。[跨版本增量条件](graph_delta.md)另测给定变更上界的合成图 |
| 桌面输入、停手和实际执行 | [双语实例](bound_action.md)在 50 个负例上仍误动 9 次。[桌面新片](desktop_expand.md)的 320 个正例命中 187，64 个负例全停手，功能描述 0/79。缩放修复本身就命中 191。这些是可访问性树上的离线提案。[原生决策](decision_port.md)和[网页反事实重放](decision_cf.md)单独验证提交与拒绝，不授予真实设备权力 |
| 移动端和改写保持性 | [单行改写](INTERRUPT_FIELD_ZH.md)在[新 Android 轨迹](INTERRUPT_RESULTS_ZH.md)上将 357 步的联合正确数由 215 提到 229，逐步全对仍为 11/61。拒绝把步数提升当成完整任务达标 |
| 图像与输出的跨来源证据 | [手画局部修正](nine_zh.md)在 UCI 净增 66、MNIST 净损 87，未采用。[保留原图拓扑的新读出](morph_zh.md)在 USPS 命中 1585/2007，原法 1525，去 θ 同为 1585。[跨书写来源](pen_math.md)修正后 208/301，原法 209 |
| 均值能否证明联合风险下降 | [15 维闭合与路径模拟](JOINT_RESULTS_ZH.md)在相同均值下得到不同风险。[凸序定理和反例](risk_order.md)区分固定终点、停时和严格排序。[短时选择器](risk_selector.md)需要目标预先指定和对称速率。两细胞随机模型是扩展，不是对原确定性主干真实噪声的测量 |

## 三个物理模型和受保护读出

| 规格 | 层数 × 宽度 | 实际 F32 项 | 有效参数字节 | 层间刷新后 65–80 步 |
|---|---:|---:|---:|---:|
| 0.1B | 24 × 1,024 | 100,824,092 | 403,296,368 | 48/48 |
| 0.5B | 30 × 2,048 | 503,687,196 | 2,014,748,784 | 48/48 |
| 1B | 38 × 2,560 | 996,692,508 | 3,986,770,032 | 48/48 |

三档共 784 个张量、6,404,815,184 个有效字节。Git 内保留确定性构造程序、校验摘要、选定的实际增量与短动作参数。多 GB 原始数组未放入 Git。层间反馈、动作读出和原生分片实验是同一母体上的不同版本，不能将各项最优结果拼成一份已通过联合测试的检查点。

未刷新时，三档模型在第 17–64 步均为 72/144，手写单层因果 Transformer 为 144/144。改过的三稳态小电路在限定输入和连续时钟条件下保持到第 2,048 步。三条流、2,048 步时，小电路保存 24 字节，匹配的内容注意力保存 3,538,944 字节 KV。这个数字只统计各自的历史状态，也没有计入模型参数。均匀注意力可化成常数状态。不能把有限线索实验解释成一般语言和推理能力上的胜负。

## 已测任务及限制

- **动作。** [小模型](WEB_RESULTS_ZH.md) 的 23 个已知页面在两种输入方式下各 460/460。再换六个种子，0.1B 全宽版和提取版各自的鼠标、模拟触控均为 138/138。提取版每档只保留 1,263 个动作计算系数，还依赖解码标尺、英语分句和界面适配。关键路径在可证明的子空间，规模上升没有带来本面板的成绩增长。
- **迁移。** 128 份历史网页记录的首次有效控件一致 107 次。PixelHelp 169 条留出指令中 108 条逐步全对，与精确集合无差异。第三批自由表达探针首次只有 52/100，见[事后修订](RELATION_ZH.md)。[AndroidControl 首批](ANDROID_RESULTS_ZH.md) 在 95 个不同演示中 13 条逐步全对，307/547 步联合正确，直接整数头结果相同。回放不验证误操作恢复。
- **感知与输出。** [手填笔迹识别](pen_zh.md)在 3,498 例中正确 2,763，低于[历史模型](pen_previous_zh.md)的 2,880。[英语数字语音](voice_zh.md)正确 175/300。[连续书写](pen_motion.md)和[多笔画修改](pen_motion_v2.md)分开验证几何与识别，第二次字形替换被拒绝。[文字、PNG、WAV 与 GIF](effector_zh.md)只承载有限动作提示。[数字发音器](utter_zh.md)的 120 个合成输入读回 109 个。[听写与点击组合](ORGAN_RESULTS_ZH.md)显示自写回读拦下 8 个错点也损失 18 个正确动作。
- **自编辑。** [运动编辑](EDIT_RESULTS_ZH.md)在换来源时可变差。改为继承已接受版本后，在给定区间条件下可保证各受测点不退化，同提议数的静态方案仍更准。写字细胞给识别细胞新增的三个自写原型在另一批 7,494 条真人输入中改对 15 条，改错 4 条。固定错误触发规则不是已证明的递归改进算法。
- **字节预测。** [前缀在线编码](byte_law.md)在冻结的不同语言和代码来源上与 KT、PPM 和同特征衰减器逐一比较。每篇从空状态开始，得到新字节后才更新计数。[第二批独立来源](byte_pole.md)匹配衰减与初值后，双态比单极点节省 0.000170315 bit/字节，未达到预定门槛。预测下一个字节的能力不能代替自然语言任务验收。

## 快速复核

[全清单复核](release_roots_zh.md)在固定增量上检查 193 个清单和 2,051 项引用。预测器九源默认从仓库根读取，稀疏检出时可用 --predictor_main 指定源根。verify_release.py 同时复核清单、网页原始记录与组合结果的计数，默认列出外部依赖缺项。用 --vm、--v11、--miniwob、--roles、--decision 和 --math 分别指定 VM、V11、MiniWoB HTML、Rust 工作区 codex-rs、包含该工作区的源码根目录和[固定数学包](main_delta_zh.md)的 science_repo 根目录，可检查全部外部清单。完整单测按 [依赖清单](interfaces.md) 准备固定 VM、Linux x86-64 的 HIA 算子、相同的仓库根和本目录导入路径。仓库中没有第三方原始录音或手机演示数据。

~~~bash
python verify_release.py
sha256sum -c LIVE_FROZEN.sha256
sha256sum -c action_fields.sha256
~~~

从仓库根目录重建时，令 vm 指向固定 Hepta 源码的根目录，work 指向有充足剩余空间的独立目录。先做小模型测试，需要时再执行三档重建。

~~~bash
src=tools/hcsn/grounded_stem_20261230
pkg=tools.hcsn.grounded_stem_20261230
export PYTHONPATH="$PWD/$src:$vm:$PWD" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest "$pkg.test_scale_replay" "$pkg.test_refresh" "$pkg.test_physical_actions" "$pkg.test_action_extract"
python -m "$pkg.scale_replay" --smoke > "$work/smoke.json"
python -m "$pkg.scale_replay" --export "$work/weights" > "$work/scales.json"
python -m "$pkg.action_extract" "$work/weights" > "$work/fields.json"
~~~

各实验文档记录具体版本、执行方法及失败情况。没有获得真实执行者、独立观察者和发布策略绑定的结果只作研究记录。后续验收须将感知、规划、行动、独立验证和撤销放在同一版本下，按新任务和新来源报告失败及总成本。
