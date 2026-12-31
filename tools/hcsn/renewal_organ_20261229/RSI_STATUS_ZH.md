# HCSN 干细胞与 RSI 验收索引

截至 2026-12-31 这一批，研究分支有可复算的手填模型、子代参数、HIA 数值通路、受控的软件任务和反例。**通用基础模型与持续 RSI 仍未通过。** 主仓默认配置保持原状。各报告的有效范围以固定提交、试验协议、数据来源和实际运行的程序为准。

## 截至 12 月 31 日 08:35 UTC 的交叉验证

本批默认分支[逐件核验](results/clock/MAIN_41_ZH.md)截止 83a71aa。以下更新覆盖同一主题较早的状态，研究仍在独立分支。

| 原目标 | 实际结果 | 剩余限制 |
|---|---|---|
| 跨来源直接赋权 | [中英意图](results/large/massive/MASS_RESULT_ZH.md) 对 2,683 个严格留出对，双语同时命中 1,487→1,512，修复 27、损失 2。三档均有可重载读出和 [HIA](results/large/massive/INTENT_NATIVE_ZH.md) 对照 | 1,171 对仍未双语同时正确。量化结果与简单词表相同，新增别名语义由人工给出，不能证明规模优势 |
| 移动端任务 | [Android 复测](results/large/massive/android/DEVICE_ZH.md) 在同一零权限 APK 内运行三个头。受控草稿 12→16→12，五次进程启动检查数据库，失败尝试和修正一同保留 | 模拟器、已给定的槽位与许可、测试专用数据库，尚无真机独立用户的端到端效果 |
| 跨代保留 | [第二步](results/clock/direct24/order/R8_ZH.md) 后，[第三步](results/clock/direct24/order/R9_ZH.md) 在 6,664 字节内重新分配状态，通过六个主法则的有限检查 | 新增 16 条法则相对前一版九正七负。不存在对一般新任务始终改善的证据 |
| 逆解与保持 | [三参数排除](results/clock/window/WINDOW_ZH.md) 对 12 个请求给出整个连续盒不可达证据。改用 [按命中时间切换](results/clock/window/TAIL_ZH.md) 后，144 个条件子体均能保持前缀并改变尾部 | 原窗口读出也因此不会得到收益。对应的任务增益必须另测 |
| 表格 | [第二组留出](results/large/sheet/relational/role/R2Q_REPORT_ZH.md) 在 35,856 项上 27,143→28,000。另有[保留全部旧命中时的上界](results/large/sheet/relational/role/R2Q_CEILING_ZH.md) | 修复 1,126 伴随 269 处损失，未证明无损迁移 |
| 时间计算与音画 | [缩放](results/clock/direct24/belief/POWER_ZH.md) 消除限定域冲零反例。[条件 04](results/capsule/HISTORY_AV_CLOCK_FLOW_RESULT_ZH.md) 由 20/40 到 28/40，[32 位校正](results/capsule/HISTORY_AV_CROSS_ZH.md) 在定义域复现旧整数读出 | 无状态重置对照 32/40，未建立 HCSN 特有优势。新[跨句预案](results/capsule/HISTORY_AV_TAP_LOCK_ZH.md) 单独处理 |

在这些证据下保留可切换状态与直接赋权读出。时钟有条件保留证明，表格和意图有真实数据留出，设备执行有指定软件的实际事务。三种证据覆盖不同系统。仍缺少同一个可部署模型在未见来源上的多代自主提升、开放多模态任务和真实用户的独立消费。

## 截至 12 月 31 日 07:50 UTC 的新增结论

最近一次[默认分支增量核验](results/clock/main_39.json)至 7a242b9，后续变化另列。以下结论优先于后面的旧记录。

| 路线 | 可复核进展 | 仍不能推出 |
|---|---|---|
| 双状态时钟 | [两假设条件门](results/clock/direct24/belief/GATE_RESULT_ZH.md) 在六机制共 18 项局部检验全过，使用额外状态及两个头。[SafeTensors](results/clock/direct24/belief/STORAGE_ZH.md) 可逆，[原生 HIA](results/clock/direct24/belief/GATE_REPLAY_ZH.md) 在 6,291,456 条轨迹上判定对齐 | 静态两组增加，动态四组均有损失。对 EWMA 的相对优越性未获证实 |
| 多代修改 | [三次提交与回退](results/clock/direct24/order/R7_ZH.md) 在同一二值权重表上先后修改 3、27、8 位，重新打开库和截断日志复核通过 | 第一和第三步允许退化。普通 Markov 相对 R6 有严格负增益，不能认定持续 RSI |
| 直接解逆 | [两距离逆解](results/clock/reset/RESET_ZH.md) 与 [主仓核对](results/clock/reset/CROSS_ZH.md)。[双语联合投影](results/large/massive/MASS_EDIT_ZH.md) 的 12 组 F32 头和原算法一致，另处理了 696 项活跃约束 | 双语开发的四档边际均有旧命中损失。同一边际下三档主干的量化输出都等于简化表 |
| 表格 | [实测 Calc](results/large/sheet/relational/RQ_CALC_ZH.md) 复现 11,530 条预测查询，严格联合仅 8,719 正确。[前缀消元上界](results/large/sheet/relational/RQ_BOUND_ZH.md) 在保护全部旧命中时限制再增不超过 29 题 | 该界依赖旧的内容表示与动作接口。[新语义行](results/large/sheet/relational/role/R2Q_PLAN_ZH.md) 已另立复测协议 |
| 音画 | [条件 03](results/capsule/HISTORY_AV_CLOCK_RESULT_ZH.md) 主分 61.25%，四个检验均失败。[非线性阶数](results/capsule/HISTORY_AV_CLOCK_POLY_ZH.md) 与 [整数 HIA](results/capsule/HISTORY_AV_CLOCK_INT_ZH.md) 给出输出等价及约 11.94 倍内核中位耗时比 | 仅优化同一冻结头，尚无新的音画理解或开放生成能力 |

## 12 月 31 日补充核查与当前选择

截至本节冻结时，默认分支 [最新两批核验](results/clock/MAIN_38_ZH.md) 已至 63013c4。文末的旧批次数用于保留研究演进。对外使用时优先看下面的独立验证及失败项。

| 目标 | 已验证 | 仍然缺少 |
|---|---|---|
| 大主干和分化 | [三档连续 SCAN](results/large/CONTINUOUS_ZH.md) 每档 20,910/20,910。另一个 [PIZZA 任务](results/large/SWITCH_ZH.md) 三档都复现规则读出的结果，也复现相同错误 | 同等预算的开放生成、跨领域迁移与独立扩参收益 |
| HIA 执行 | [24 维头的原生编译](results/clock/direct24/NATIVE_ZH.md) 对六组正反共 3,145,728 条轨迹的三份判定全部一致 | 整个通用主干的原生编译及端侧吞吐 |
| 直接权重写入 | [三次头](results/clock/direct24/CUBIC_RESULT_ZH.md) 通过指定平均增益及全体损伤门。[顺序状态](results/clock/direct24/order/R4_ZH.md) 对限定的六法则另有严格概率界 | 旧正确样本条件损伤、外部法则及同预算替代架构均需另查。额外状态的增益不可归给原 24 维头 |
| 保护性编辑 | [全组合可达性](results/clock/direct24/budget/BUDGET_ZH.md) 判断 2 × 3,876 个请求。[两假设扩展](results/clock/direct24/belief/BELIEF_ZH.md) 解决原四对的训练行预算阻断 | [换题候选](results/clock/direct24/budget/BUDGET_FAILURE_ZH.md) 与 [扩展候选](results/clock/direct24/belief/BELIEF_RESULT_ZH.md) 均未通过全部迁移门 |
| 自编辑 | [时钟第三版](results/clock/RESULT3_ZH.md)、[语义修订](results/large/pizza/PIZZA_SEM_ZH.md) 与 [询问机制](results/large/pizza/PIZZA_ASK_ZH.md) 分别记录收益、拒绝和损失 | 尚未证明独立新任务上多代自动净增和保留。受控提交、失败回退不能单独证明 RSI |
| 电脑与手机 | [表格留出](results/large/sheet/SHEET_HOLD_ZH.md) 的 227 个补丁可逆，主臂仅做对 1/98。[安卓草稿](results/large/pizza/phone/ANDROID_DRAFT_ZH.md) 是隔离模拟器应用内的版本和拒绝验证 | 真实设备的授权业务闭环、多应用任务与独立验收。不得把拒绝、可逆写入或模拟器当作任务成功 |
| 音画和多模态 | [旧模型回放](results/capsule/HISTORY_TRIMODAL_STREAM_RESULT_ZH.md) 和 [短语实验](results/capsule/HISTORY_PHRASE_RESULT_ZH.md) 有明确能力边界。[外部音画](results/capsule/HISTORY_AV_RESULT_ZH.md) 仅过一项。[固定时间窗](results/capsule/HISTORY_AV_REPEATED_RESULT_ZH.md) 正确 24/40，四项均失败 | 去除时长与基础统计线索后的跨模态理解、独立自然生成和对外任务效果 |

**选择原则。** 当前保留双状态 HCSN 作为可编辑候选，配合共用父本和独立任务读出。在时间更新、状态回退、局部预算验证这三个要求上有可执行证据。对简单端口仍并列保留 EWMA、统计观察器和规则机。没有证据表明 HCSN 全面最优，也没有将这些分开运行的器官当成单个具备全部能力的基础模型。

## 上一批补验和直接赋权的边界

- **审计覆盖。** [冻结历史清册](results/capsule/HISTORY_RECEIPTS_53_ZH.md)内 44,762 个去重对象已无缺失，含 42,322 件旧批混合记录、1,919 件身份核验、500 件结构核验与 21 件数值回放。该计数由固定分支快照定义，不能外推到后来新增的文件。独立子实验仍需逐项重跑。
- **架构选择。** 对直接写入、连续会话、可撤回和统一接口这一组要求，当前采用输入条件化的双状态更新核、隔离的任务状态、显式可改读出与有界 HIA 执行器。保留父本末层并共享其输入，或从父本数值探针接[分支](results/large/split/SPLIT_ZH.md)。前者验证了三档[精确回退](results/large/DRIFT_ZH.md)，后者降低附加状态开销。两者均以相同输入流为前提。端到端任务没有证明这一选择整体胜过其他网络。
- **三档大主干。** [按源重建](results/large/REPRODUCE_ZH.md)分别写入 100,824,092、503,687,196、996,692,508 个 F32 参数，无梯度或 GPU 训练。[全历史界](results/large/bounds/LANE_ZH.md)适用于限定的九位地址和 F64 核。冷启动控制器可复现 SCAN 规则，0.1B 连续路径也逐项复核。[有序树解析](results/large/pizza/PIZZA_RESULT_ZH.md)覆盖 1,357 句真实众包英文改写与自由表达，主臂和 HIA 各对 1,233 句。0.1B 改写 16 行后与主臂的逐条输出摘要一致。[合成重组](results/large/pizza/PIZZA_SYNTH_ZH.md)发现全局词义更新可在另一种常用句尾下造成整组退化。因果反转由删除和注入同一词行分别验证。
- **持续更新。** [父本预算和双向准入](results/capsule/HISTORY_RLS_QUOTA_CHAIN_ZH.md)给出每一步合规、总漂移超限 71 倍的反例。对历史开发集 20,646 行有 48 行只能退回零步。对当前合成时钟，[第一版](results/clock/RESULT1_ZH.md)拒绝，[第二版](results/clock/RESULT2_ZH.md)在新样本上由 109,966 到 110,750 / 131,072，仍损失 898 条。[实际版本事务](results/clock/OWNER_ZH.md)在独立数据库中验证持久切换、故障和回退。另有[顺序检验](results/clock/seq/ANCHOR_ZH.md)、[有限记忆](results/clock/automaton/AUT_ZH.md)、[无标签轨道](results/clock/orbit/ORBIT_ZH.md)、[证据重放](results/clock/evidence/EVIDENCE_REPLAY_ZH.md)及[整数状态计算](results/clock/integral/CLOCK_INTEGRAL_ZH.md)的独立限制。
- **操作前的负例。** [无命令识别](results/six/no_command/NO_COMMAND_ZH.md)、[双重过滤](results/six/no_command/SPEECH_FILTER_ZH.md)与[词序扰动](results/six/no_command/order/POSITIVE_ORDER_ZH.md)均不能消除所有误触发。[合成语音迁移](results/six/new/NEW_RESULT_ZH.md)也未越过普通对照。不得把有界语义、整句复制、模拟触摸或通过版本门的权重当作真实用户的操作授权。

## 整句识别、分化权重和状态回滚

- **主比较未通过。** [协议、权重和选型](results/six/SELECT_ZH.md)保留两臂各 5 套独立读出及一套显式时长对照。[封存后双重计分](results/six/RESULT_ZH.md)的 21 位留出说话者上，HCSN 由 1565→1805 / 2040，改对 273、改坏 33。匹配普通臂由 1569→1802，末代只差 3 条，符号检验 p=0.5078125。收益不能归为 HCSN 独有。这一部分用开发标注求解析解。
- **从音频到私有界面。** [消费与反向核验](results/six/ACTIONS_ZH.md)中主机识别、桌面离屏 AWT 面板完整语义 1805/2040，Android Droidloom 模拟器私有窗口 29/32。设备均未擅自调用其他应用。[手填发音](results/six/synth/SYNTH_ZH.md)只有 26/100 句被末代 HCSN 正确读回，未做人听。不能用 PCM 相同证明语义正确。
- **原生和回滚。** [HIA 部分求值](results/six/flight/FLIGHT_ZH.md)证实静音也能生成高余量词串。[会话换版](results/six/stream/STREAM_ZH.md)给出旧状态碰撞，合成测试直接沿用有 80/112 次整句异于新头重算。[HIA 有限图与整数回滚](results/lease/witness/WITNESS_ZH.md)和[历史循环耗散](results/capsule/HISTORY_RLS_CYCLES_ZH.md)给出有条件的撤回方法。
- **历史共享头。** [留出复算](results/capsule/HISTORY_RLS_REPLAY_ZH.md)、[按演员重采样](results/capsule/HISTORY_RLS_CLUSTER_ZH.md)、[324 个历史梯度对照](results/capsule/HISTORY_RECEIPTS_37_ZH.md)与[96 维 HIA 执行](results/capsule/HISTORY_RLS_VECTOR96_ZH.md)分别说明保留、分类和计算正确性。历史父本曾接受训练。

## 前序验证

- **独立视听检验没有通过。** [同一录制、说话者隔离的主结果](results/lombard/RESULT_ZH.md)合计 1930 → 1942 / 2040。按原定分母补 60 条缺失也计错则为 1942 / 2100。双侧说话者符号检验为 0.2265625，普通发声净损 5 条。80 条六路输出一致但语义错误。[原生核重放](results/lombard/NATIVE_REPLAY_ZH.md)、[设备解码](results/lombard/android/ANDROID_RESULT_ZH.md)与[Android 选色面板](results/lombard/action/ANDROID_ZH.md)分别覆盖状态、合成媒体和专用窗口触摸，未验证第三方任务。
- **从整段波形输出六词。** [事前方案](results/six/PLAN_ZH.md)、[独立显式时长对照](results/six/DURATION_DEV_ZH.md)与[动态规划权重初筛](results/six/PILOT_ZH.md)分别给出限制和开发结果。整句任务与视听主结果共用来源，不能计作另一个独立数据集。
- **先补足状态，再讨论权重。** [两位在线补丁](results/lease/async_patch/PATCH_ZH.md)证明在指定离散事件上，事后读当前完整原核仍会丢失历史，逐拍加入两个持久位才可普遍补齐。限制前导和瞬间可读槽位后另有[三态构造](results/lease/async_triad/TRIAD_ZH.md)，仍需两位定宽。[96 项通量整数证明](results/capsule/HISTORY_FLUX_Q24_ZH.md)与[HIA 原生复算](results/capsule/HISTORY_FLUX_NATIVE_ZH.md)核到导数，使用范围限于固定算子。
- **上游变更。** [主线 53 文件变化](results/capsule/MAIN_PHASE_ZH.md)单列相位模型、七坐标接口、扰动预算与 102 次回退。仅保护旧输出不能计作采用新能力。

## 跨任务、基座和软件证据

- **跨分区任务结果。** [SQA 双分区 34 版本](results/sqa/SHEET_RESULT_ZH.md)在封存 68 份摘要后计分。原主比较逐问 2308 → 2349 / 5277，整段 286 → 301 / 1809，按表双侧精确符号检验为 137/32768。两区各自净增，仍丢掉原对的 13 问和 5 段。普通位移算术输出完全相同。34 个版本仍有 2481 问都错，不能靠重排候选解决。[全宽 26 行验证](results/sqa/SHEET_FULL_PORTS_ZH.md)三档每档检查 106496 项。残差内直接写入干扰旧头，隔离读出在有限探针上未改变父通路。
- **基座与直接写入。** [主线动态消费者](MAIN_DYNAMIC_ZH.md)给出分裂、会话锁版、完整状态和 HIA 入口。[直接赋权与论文](EDIT_SYNTHESIS_ZH.md)关联[动态行列子代](results/lease/LEASE_MEMORY_ZH.md)、[全量关闭缓存](results/lease/COLD_MEMORY_ZH.md)、[收缩与谱审查](results/lease/stability/LEASE_STABILITY_ZH.md)、[共同时间约束](results/lease/CLOCK_SHARED_ZH.md)和[连续时钟反例](results/lease/stability/LEASE_CLOCK_ZH.md)。510 个有限前缀上，联合读出的第二位扰动余量超过仅用隐藏量最佳上界的 2.79 倍。该结果不能外推到任意时钟、任务或特征尺度。[新增主线对象](results/lease/flow_source.json)记录随后 11 件文件。跨核心保护必须重放，固定特征结论不能直接平移。
- **设备和受控动作。** [Calc 窗口](results/sqa/application/ui/CALC_UI_ZH.md)、[Android 私有窗口](results/sqa/application/pixels/PIXEL_RESULT_ZH.md)及[同一像素流的权重干预](results/lease/mobile/LEASE_MOBILE_ZH.md)分列。Android 是 Droidloom x86_64 模拟器。原头和恢复头均为 3/12，两种新头均为 12/12。Java 在应用内读取和触摸，HIA 原生核在桌面核对，不计为真实手机或跨应用验收。
- **跨模态和收益。** [同一语句的预先方案](results/lombard/PLAN_ZH.md)要求说话者隔离、音视频来自同一录制，识别正确与输出忠实度分别判定。[多步成本与迁移边界](results/transfer/finite/FINITE_PATH_ZH.md)和[历史正确率不能排除回退](results/capsule/HISTORY_LOSS_BOUND_ZH.md)给出评价限制。

### 表格开发和较早阶段

- **多轮表格问答。** [SQA 协议](results/sqa/SQA_PLAN_ZH.md)固定整段为主指标，另有[独立计分和冲突上界](results/sqa/review/SQA_REVIEW_ZH.md)。[八轮时间编码](results/sqa/ROW_CLOCK_ZH.md)和[联合读出](results/sqa/JOINT_CLOCK_ZH.md)验证特定扰动下的恢复与碰撞。[直接七头](results/sqa/SHEET_INITIAL_ZH.md)与[逐坐标改写](results/sqa/SHEET_WRITE_ZH.md)只用了 TRAIN。六代后逐问 5033 → 5167 / 12276、整段 602 → 659 / 4257。相对初版损失 27 问、5 段。逐问无损的约束在训练侧只接受另一项编辑。这是开发结果，独立分区见上。
- **接口与真实应用。** [OpenPI 的过期建议](results/openpi/STALE_RISK_ZH.md)、[桌面](results/openpi/DUAL_DESKTOP_ZH.md)与[Android 模拟器](results/openpi/mobile/DUAL_MOBILE_ZH.md)分开核验。264 行传递一致，93 次拒答保持空白。可撤销、可读回无法保证语义正确，专用应用也没有替代独立用户和实体前台的验证。
- **从数值保持到任务收益。** [积木逐步输入的语义复核](results/blocks/streaming/semantic/SEMANTIC_TRAIN_ZH.md)在训练的 168 个世界中，单步从 1010 提到 1036 / 2592，终盘从 26 到 30，碰撞增 7。[端点边界](results/blocks/streaming/semantic/ENDPOINT_FRONTIER_ZH.md)和[概率与续值联合误差](results/transfer/VALUE_TRANSPORT_ZH.md)给出了不同条件的证明。后者对共同动作、值域与总变差假设给出取等见证，并检查 581.51 万组精确算例。若真实费用、行动集或观测机制改变，需要重新验证这些前提。

- **公开空间指令。** [Blocks 预登记](results/blocks/BLOCKS_PROTOCOL_ZH.md)区分单步、碰撞和全盘，训练侧[独立上限](results/blocks/review/WORLD_REVIEW_ZH.md)只有 160/168 个世界可能同时满足每步和终盘。[直接写入和训练内自编辑](results/blocks/WORLD_WRITE_ZH.md)将 joint 从 14,880 提升到 14,977 / 23,385，未丢失原有 joint。[几何前提](results/blocks/SAFEGRID_ZH.md)和[污染与成本分析](results/blocks/landing/LANDING_CONDITIONAL_ZH.md)分别限制单步与部署保证。[冻结后两分区](results/blocks/WORLD_RESULT_ZH.md)联合正确从 5893 到 5931 / 9930，38 项改对、0 项改坏，只在 MNIST 增长。静态 safe 为 5932。滚动正确维持 455/1100，终盘均为 15/72。[误差追查](results/blocks/WORLD_POST_ZH.md)发现其中 35 项改进落在后续改述，15 个方案合计仍有 3218 条指令没有任何可选正确动作。
- **两次自编辑与效应范围。** [七组直接读出](results/openpi/OPENPI_MODEL_ZH.md)在训练侧三轮 360 次试探，接受两次。[HIA 数值与准入](results/openpi/OPENPI_NATIVE_ZH.md)复现写入与撤销，[可达性](results/openpi/OPENPI_BOUNDARY_ZH.md)和[主题重加权](results/openpi/OPENPI_SHIFT_ZH.md)给出通过旧验证仍会退化的反例。30 页共 330 份[无标签输出](results/openpi/OPENPI_CACHE_RESULT_ZH.md)恢复原始顺序后全部匹配。[正式核分与独立复核](results/openpi/OPENPI_REVIEW_ZH.md)见到主体多 6 个，核心联合正确仍为 19/220，F1 从 0.1271 降至 0.1195，自编辑未带来联合收益。[额外地址上界](results/openpi/OPENPI_BOUND_ZH.md)与[按主体查询](results/openpi/OPENPI_CHILD_ZH.md)按不同条件检查。后者在 TRAIN 逐步增加候选到前五核心 562/1894，同容量关闭额外历史为 563，否定及歧义仍能产生不当建议。
- **内核与可见任务。** [Hepta Neuron 原生六路编辑](PROCESS_NATIVE_ZH.md)、[时钟](results/span/SPAN_TIME_ZH.md)、[双槽](results/dual/SPAN_DUAL_ZH.md)、[独立地址盲写](results/blindlane/BLIND_LANE_ZH.md)分别验证。合成反馈更改四种[文档](results/dualdoc/DUAL_DOC_ZH.md)的内容后可撤销。[桌面与 Android 进度](results/spanhost/SPAN_HOST_ZH.md)在桌面和专用 Android 模拟器核对了 12 次相同操作，5 次接受、7 次拒绝。另有[离屏图形任务](results/blocks/TILE_HOST_ZH.md)与[中英文暂停和替换](results/blocks/TILE_LANGUAGE_ZH.md)。尚无个人真机或第三方宿主验收。历史侧见[精度与等待](results/recovery/HISTORY_RECOVERY_ZH.md)和[状态分裂](results/division/HISTORY_DIVISION_ZH.md)。
- **权重干扰与隔离。** [在残差上叠加端口](results/blocks/DENSE_REPLAY_ZH.md)在[三档实物](results/blocks/DENSE_ALL_ZH.md)均干扰旧探针。[只读分支](results/blocks/DENSE_TAP_ZH.md)在三档全宽执行时保持旧输出，另有[混合输入](results/blocks/mixed/MIXED_REPLAY_ZH.md)与[OpenPI 全宽检验](results/openpi/OPENPI_FULL_ZH.md)。没有实证支持单凭扩大规模增加语义能力。
- **自编辑的代价。** [HIA 两仓顺序实验](results/stream/HISTORY_STREAM_ZH.md)中双态打败平权，但 7/8 单时标的文件等权损失更低。新主仓条件律的[独立预登记](results/lawgate/LAW_GATE_PREREG_ZH.md)及[合成复算](results/lawgate/LAW_GATE_FIRST_ZH.md)限定适用范围。另有[名册污染界](results/lawgate/LAW_ROSTER_POST_ZH.md)、[有理数校准](results/calibration/CALIBRATION_TIGHT_ZH.md)、[有限信念表示](results/finitebelief/BELIEF_PACK_ZH.md)及[28 案验证](results/finitebelief/RESEARCH28_ZH.md)。
- **连续权重与 HIA。** [五拍不清零](results/blocks/streaming/STREAM_TIME_ZH.md)、[整数噪声界](results/blocks/streaming/native/DUALSTREAM_ZH.md)和[原生 35 头的编辑与撤回](results/blocks/streaming/fused/BANK_LINK_ZH.md)分别检查状态、数值与串扰。合成两次自编辑打平最强固定对照。
- **整包校验。** 提交 b0902001 独立读回时，check_release 核对本目录 3,947 份记录、1,638 个 JSON、1,826 个本地链接及 745 个父代张量条目，生产准入仍为假。后续新增文件另按提交回读。

- **公开自然语言留出失败。** [42 臂完全锁定](PROCESS_TEST_PLAN_ZH.md)后在 [ProPara 50 段](results/propara/PROPARA_TEST_SCORE_ZH.md) 上评测，live 与短版都对 786/1483，改对 47、改坏 47，整段 0/50。[逐格候选复核](results/propara/PROPARA_TEST_COVERAGE_ZH.md) 表明即使事后逐格择优，仍错 370 个。新增 [OpenPI 协议](results/openpi/OPENPI_PROTOCOL_ZH.md) 将从原句找实体和给定实体后的状态准确率分开。
- **完整 HCSN 实验。** [六个物理读出](PROCESS_SIX_ZH.md)之后，[第 42 个时序单元](PROCESS_SPAN_ZH.md) 用受门控的参考通道消除了三档各 9,600 个旧图像和声音分数的变化。保留[连续读取的 11 拍反例](results/span/SPAN_REPEAT_ZH.md)。[受控 Android 与桌面](results/processhost/PROCESS_HOST_ZH.md) 的收据仅支持专用环境。
- **仓库复核。** [新增 780 路径](MAIN_DELTA_780_ZH.md)有 708 个不同对象。三次成功路径不能代表整笔费用。[旧模型量化余数](results/carry/HISTORY_CARRY_ZH.md)与[折叠后 HIA 审查](results/carry/HISTORY_FOLDED_ZH.md)保留了相反反馈引起退化的反例。另有[振荡器](results/oscillator/HISTORY_OSCILLATOR_ZH.md)、[保留性](results/retention/HISTORY_RETENTION_ZH.md)、[联合编辑](results/pairwrite/HISTORY_PAIRWRITE_ZH.md)、[多组对照](results/panels/HISTORY_PANELS_ZH.md)的原始核算。

- **独立自然语言开发集。** [17 臂协议](PROCESS_PLAN_ZH.md)和[双评分](results/propara/PROPARA_DEV_ZH.md)保留 32 段、857 个句后状态。主版由 395 到 443，改对 66、改坏 18，完整实体轨迹只有 4/128，全段完整正确 0/32。主净增门通过，逐格保持、单纯自编辑、在线严格增益和联合准入均未通过。[离散编辑分析](results/processcube/PROCESS_CUBE_ZH.md)给出自检全过仍损害训练侧的反例。测试另行预提交。
- **三档写入与应用复核。** [两个物理读出](PROCESS_FULL_ZH.md)同时激活，重放 120 对原图像和语音，三档各 960 个决定与 9600 个分数不变。原读出对新列的权重为零。[桌面和模拟器](results/storyapp/STORY_DEVICE_ZH.md)从英文重选先后和次序门，端侧分别重算 120000 个答案。桌面 Calc 重开后逐格相同，Android 私有 SQLite 回滚后按重开参数重放 20000 次通过。设备测试为 Droidloom x86-64，未证明实体 ARM 或第三方宿主普适使用。
- **连续记忆边界。** [九室 HIA](results/room9/ROOM_NATIVE_ZH.md)覆盖冻结 28 位、可更新 31 位和含未知标志 32 位。[后置查询](results/scenestream/SCENE_STREAM_ZH.md)在 3874500 个主体和目标组合上无差异，多目标可复用。实际单问比旧地址版用时多约 18%。[参数场重放](HISTORY_STREAMFORMS_ZH.md)中同一增量重复三次令全部 48 批损失上升，限制步长后原单次写入 48 批均不退化，尚未获得留出保证。

- **文字自编辑和组合错误。** [封存协议](STORY_PLAN_ZH.md)锁定 16 种编辑组合的无标签选择及 12 个预测版本。[双评分](results/babi/BABI_SCORE_ZH.md)确认 20,000 问严格正确由 19,547 提升至 19,993，去重且训练未见仍净增 446。[八项检查](results/babi/babi_gate.json)通过，最后一代的四个变化只涉及排列，主版与直接索引逐题等价。该结果只覆盖人工语法。[新场景解释器](SCENE_ZH.md)修复组合数据下的槽冲突，保留原版反例。[自然语言网格](results/propara/PROPARA_PLAN_ZH.md)单列来源、开发和测试验收。
- **真实参数与设备历史。** [三档完整读出](LEXICAL_FULL_ZH.md)验证全部 4096 个有序字对地址及旧分支保持。[原生构建恢复](results/hiarestore/HIA_RESTORE_ZH.md)在第二个链接环境按原摘要复现 HIA 事件核。[手机权重](HISTORY_RESETDELTA_ZH.md)给出旧的 33 处改写在新历史上越界的实证，另加 19 项非零、显式布尔输入、冷启动的建议头，不能用作任务完成凭据。
- **第六组语音。** [原生接口](VOICE_NATIVE_ZH.md)核对 Rust 结构与数值参数。[成对判定](results/filmsixth/SIXTH_GATES_ZH.md)中 768 问联合从 690 到 692，答案集合从 681 到 682。较旧同前端父代净增，但破坏部分旧对，原声学集合也达到 682。参看[距离下界](results/dtw/DTW_CERTIFICATE_ZH.md)和[训练检索](results/retrieve9/TRAIN_EVENT_ZH.md)。在[另一份训练内筛查](results/retrieve9/PRESCREEN_ZH.md)中双路候选由 501 到 510，改对 17、改坏 8，须计算第二路的费用。
- **历史复核与编辑代价。** [两态控制](results/bayeschain/BAYES_CHAIN_ZH.md)在指定三步问题中需要 43 类。[双价格桥接](HISTORY_PRICEBRIDGE_ZH.md)在指定十六步问题中需要 109 类。两者均为有限问题的可区分历史数。[历史混合](HISTORY_BETAMIX_ZH.md)对已训练父版有效，不能归到新手填权重。[末端证据](HISTORY_TERMINALPROOF_ZH.md)恢复 885 个历史片段。

- **自编辑实际写入。** [第五组 1536 条独立校准](FILM_FIFTH_WRITE_ZH.md)在预测封存后抽一半，另外一半通过 375 条、拒写 393 条。写入 1175460 个整数坐标。伪标签上界只针对这一批，仍须看新问题。参见[累计访问费用](results/replayrisk/REPLAY_SELECT_ZH.md)、[下一组抽样](results/filmsixth/SIXTH_PROTOCOL_ZH.md)和[第四组同名问题](results/filmfourth/FOURTH_GRAPH_ZH.md)。
- **真实 HIA 与控制算例。** [连续控制](JUMPEDIT_ZH.md)和[余数处理](JUMPCARRY_ZH.md)复核给定假设的 56 种选择，另有[解析判定](results/jumpcheck/JUMP_INDEPENDENT_ZH.md)。[两状态单步 HIA](results/bayes/BAYES_GATE_ZH.md)修复 6 个格点动作，反例限制多步迁移。

- **第四组 768 条语音。** [预注册判定](results/filmfourth/FOURTH_GATES_ZH.md)中主臂 675 个集合正确，相对同前端初代净增 190，相对旧保护净增 14，一跳少 5，相对原始声学少 2。旧模板逐代保住原正确，全部样本逐代不损失未通过。另有[两套局部权重由 HIA 重建](TILE78_ZH.md)、[有限名册校准的边界](results/gatefive/FIFTH_GATE_ZH.md)与[模型复用限制](results/gatefive/CALIBRATION_GATE_ZH.md)。
- **方法复核。** [允许逐条退化的前缀比较](results/signedprefix/SIGNED_PREFIX_ZH.md)与[语音费用敏感性](results/signedprefix/VOICE_PRICES_ZH.md)限定于给定成本和已观察分布。另见历史决策的[一位读出](HISTORY_BITROLE_ZH.md)和[两坐标精确投影](HISTORY_TWOWORD_ZH.md)。

- **新增语音盲测。** [第三组 384 条](results/filmthird/THIRD_RESULTS_ZH.md)完整集合由 263 到 330，修复 69、损失 2。旧模板联合与集合原正确均保留，旧模板宏 F1 下降。混合和原始声学的联合均为 327，未证明时序额外收益。另有[事后块诊断](results/filmthird/THIRD_BLOCKS_ZH.md)、[训练主体提案](results/filmspan/FILM_SPAN_ZH.md)和[第四组抽样承诺](results/filmfourth/FOURTH_PROTOCOL_ZH.md)。
- **编辑与真实采纳。** [θ 六步双向写入](THETA151_ZH.md)有 18204 个正常拒绝的原位保持样本。[R2 受控使用](PFT24_PROVIDER_ZH.md)对 15 个局部会话采纳 150 次，32 次改变建议，回退后保留已发生的观测和支出。合成控制器无外部操作权限。

- **可逆写入。** [HIA 价格场](PFT24_ZH.md)穷举非负约束下全部 16777217 个端点，2730 轮回到原始整数系数。旧的逐步最近解有零合计编辑仍漂移的反例。
- **训练增量。** [保护下界](GUARD598_ZH.md)与[四代 HIA 权重](FILM_THIRD_PLAN_ZH.md)实际重放了每个旧决定。598 条训练内逐条排除，主体和路径同对从 247 到 274，放弃保护到 301。[按实体与程序保护](results/filmproto/FILM_PROTO_ZH.md)另做整组留出。

- **同一组权重跨输入。** [六拍语音](HISTORY_VOICE_ZH.md)复用笔迹的 24 个通道与整数参数，反馈开关各 19586 次原生重算。手填听觉顺序模板 2075/4620，融合相位 2022，屏蔽反馈 2023。旧有监督模型的时序依赖和新权重增益须分开。

- **语音到图查询。** [七臂独立评分](results/filmjoint/JOINT384_ZH.md)的 384 问中，实体与路径联合 228 条，集合全对 236 条，其中 224 条三项均正确。相对整句复制多对 230 个集合，相对同时关闭类型与联合重排多对 64 个。原始声学臂同为 236，额外时序门未通过。[独立发音不可辨识界](results/filmfactor/FILM_FACTOR_ZH.md)仅在指定观测下成立，参看[关键词误触发](results/filmfactor/FILM_FACTOR_KEYWORD_ZH.md)。
- **端侧实际重算。** [笔迹宿主](results/penapp/PEN_DEVICE_ZH.md)在桌机与 Android 模拟器从坐标重算 59952 个决定，Calc 重开逐项核对，Android 在私有应用中回滚、重开、卸载成功。保留首次失败。未证实实体手机前台的通用消费。
- **旧编辑保留。** [递归读出](HISTORY_EDIT_MEMORY_ZH.md)恢复了三种先验强度的 54 个单批权重。旧编辑 NLL 改善 45/45，保护组恶化 44/45。原父模型经过完整反传，只作对照。

- **定位与识别。** [Theta 原生听觉](THETA20_ZH.md)给出含实际定点权重的误差界。[笔迹手填对照](HISTORY_PEN_ZH.md)上几何相位融合多对 34 例，但破坏原正确 131 项，关闭反馈多对 3 例。[第二分区](PEN_HOLD_ZH.md)在 7494 条上再现融合增益但损失 257 个原正确。倾斜扩展融合最高 5940。另见[时间窗与按事件撤销](results/filmhistory/FILM_HISTORY_ZH.md)。

- **新架构对照与方法。** [手填 24 路相位](HISTORY_PHASE_BANK_ZH.md)有八步误差界，已完成 [HIA 原生递推](PHASE24_NATIVE_ZH.md)和 3498 条笔迹无标签核对。见[近期编辑论文与可检验假设](EDIT_REVIEW_ZH.md)。
- **新语音分区。** [384 条盲测](results/filmblind/BLIND384_ZH.md)和[训练内交叉设计](results/filmcross/TRAIN_CROSS_ZH.md)单独登记。主体、路径与最终回答分别验收。

- **从语音直接回答。** [独立评分](results/filmaudio/AUDIO_CHECK_ZH.md)的假设未通过，作者合成语音的 MFCC 输入 288 条，renewal 选中正确路径 170 条，raw 为 169 条。无主体的全对集合仅 6 条和 7 条，且全是其他主体碰巧返回同一集合。原型绑定的答案支撑集上界为 41 条。补给真实主体后为 171 和 170 条，此项仅诊断。
- **训练监督和参考残差。** [只在评分端重建](results/filmstructure/STRUCTURE_ZH.md)的 12 份答案逐字节一致，521 个人工模板均吻合官方训练路径。即使允许每题任选一条程序，仍有 523/39093 个目标集合不可达。五折误改的 1 条是实际路径退化。
- **实际权重与 HIA 自写。** [三档完整前向](FILM_FULL_ZH.md)覆盖全部 19386 种电影打分时序，各档取整零错。相同输出不能推出规模收益。[原生增量编辑](FILM_EDIT_ZH.md)将配对共识编成 100 态的权重表。4939230 个键事件、24 次按代回退、4 个全量检查点和所有 24 组页身份已核验。冲突吸收会限制后续纠错。
- **全图检查。** [可见单删](results/filmguard/FILM_GUARD_ZH.md)在给定原图按起点跑全程序最少 11898 个起点。固定面板要覆盖所有删边子图，最少 16456 个。原图逐调用计费的[加强界](results/filmguard/FILM_GUARD_TIGHT_ZH.md)为 25706 至 26175。

- **电影图迁移。** [初始四臂](results/filmfirst/FILM_CHECK_ZH.md)的脉冲方案答对 73374/78186 份完整集合，高于词袋 140 份，却在改写二跳少 256 份，预定门未通过。[四代自写](results/filmadapt/ADAPT_CHECK_ZH.md)从已标关系的原句和配对训练文本构建新权重，第四代达到 76517/78186，但测试中所有 NTM 词序已见。[五折整组排除](results/filmfold/FOLD_CHECK_ZH.md)后为 74442/78186，NTM 三个跳数均超过父版，改对 1069 条又改坏 1 条。四代文件相同，只有第一代净增。这里有人工路径监督、公开主题和共享外部图。
- **桌机与 Android 实际消费。** [同一组参数](FILM_DEVICE_ZH.md)交给桌机 JVM 与 Pocket4 的 Droidloom x86_64 API 37，三代与切回父系的全量答案编号相同。LibreOffice 重开核对 312744 个值。Android 应用四个库共核对 312744 条记录，运行后清除。语义保留、路由撤回与执行可靠性分开。没有真实 ARM 手机的个人前台或第三方生产服务验收。
- **分化和检查成本。** [未知路径分支](results/mqincrement/MQ_INCREMENT_ZH.md)在给定 2400 个上下文、每案已知起点、未来二至四跳保护的范围内，允许重分组时最少 12 支 846 项。原三支固定时再扩展有不同答案。[电影图辨识](results/filmprobe/FILM_PROBE_ZH.md)无故障时仅需三个起点就能区分 49 个候选程序，这三个起点却漏过 132783 个潜在单删。全图不变性不能由程序辨识代替。
- **额外状态。** [一位](HISTORY_ONEBIT_ZH.md)和[两位](HISTORY_TWOBIT_ZH.md)在指定 33 态全域及 Q24 误差预算内有严格最小位数。原始 33 态必须在压缩前可读。[共同存储成本](HISTORY_FIELDCOST_ZH.md)与[闭式守恒](HISTORY_SUPPLEMENT_ZH.md)不支持把完整 BP 检查点训练改称为局部直接赋权。另有[守恒表的可寻址压缩](HISTORY_FORCE_PACK_ZH.md)。

- **共用版事实与旧承诺。** [固定矩阵](REM_FILLED_RESULT_ZH.md)让 27513 条英文问题逐条访问同一个全局编辑版本，四组实验的原正确损失为 86、75、32、0。最大组命中 15482/19002。[开发修正](REM_GUARD_RESULT_ZH.md)使未编辑请求的原正确损失均回到零，最大组降到 15438/19002，仅测试案命中 5402/6096。[增量二值保护](REM_WITNESS_ZH.md)完成 175 次逐层重建核对和 110052 次逐题复核。见[冲突上界](results/remcounter/MQ_COUNTER_ZH.md)及[面向未知路径的分化](results/mqfuture/MQ_FUTURE_ZH.md)。保留旧路径依赖真实主体能被命中和未修改路径确实存在。
- **数学复核。** [时序精度](MQ_ROLE_BITS_ZH.md)在固定实现假设下分析 40 位事件组合与读出位宽。[原跳跃控制后验界](JUMP_ENCLOSED_ZH.md)直接检查 3725 次反求、24576 个 Euler 步和两个闭式值，1260 次有竞争的网格动作均有严格首选。没有识别真实 HCSN 的噪声和收益过程。
- **自编辑的反例。** [全局限幅](HISTORY_FINITE_ZH.md)保住 48600 条校准决策，却只保留三个新域 5.29% 至 6.72% 的原始增益。[按父子首选分开](HISTORY_COMPARTMENT_ZH.md)将增益保留提高到 76.61% 至 86.63%，但六组逐一排除时 1146 项由对变错，1065 项由错变对。依赖历史候选和旧输出，不能计为新模型自主改进。[量化观测碰撞](HISTORY_OBSERVATION_ZH.md)与[补充通道](HISTORY_CHANNELS_ZH.md)给出何时必须预先保留额外信息。
- **跨领域测试。** [电影关系投影](results/metaproto/META_PROTOCOL_ZH.md)和[四臂试验](FILM_PLAN_ZH.md)分开编写者与评分者。521 项句式级路径由人工指定，保留作者主题，不属于开放语言生成。

- **新增单问与物理赋权。** [去重补集](MQUAKE_REMAINDER_RESULT_ZH.md)的 14301 问，输入原解析器、只读原图与本世界请求，要求恰好消费每条更新后重排，实体正确 9389→10747，未损失原正确项。仅凭编辑关系可得 9036，故仍需去掉每问专属的编辑集合。[五拍时序角色](MQ_PHYSICAL_ZH.md)在三档完整模型中复现整数法读出，先前 960 个传感器分类及分数保持，未超过宿主算法。逐问和共用版本不可混同。另见[句法回退与旧拒答修补](results/mqsyntax/MQ_SYNTAX_ZH.md)。
- **消费与撤回。** [原始双输入复核](results/avverify/AV_VERIFY_ZH.md)让两代草稿的误放从 88 降至 6，也把正确放行从 51 降至 23。[私有预览](results/avlife/AV_LIFE_ZH.md)覆盖 12 代、133 个消费进程，拒绝旧授权与重复提交，权威记录损坏仍需隔离。前台真实设备与独立第三方消费未闭合。

- **分裂与部署。** [子代分化](JOINT_SPLIT_ZH.md)与[三档实际补丁](JOINT_CHECKPOINT_ZH.md)可复核。[裁剪依赖](COMPACT_SENSOR_ZH.md)保留 1,023,492 字节数组，在 ROG 与 Pocket4 的 120 组人工配对上重现三档输出。[实机回读](COMPACT_PANEL_ZH.md)在桌机与手机的 Linux 私有窗口各完成 480 条双字段草稿重开。单代语义最好 43/120，尚缺手机前台应用和授权服务的独立消费。
- **时间、事实与英语。** [反事实 2400 个世界](MQUAKE_RESULT_ZH.md)在 7200 个问题答对 4586 个，[补充原知识](MQUAKE_EXPAND_ZH.md)后 5011 个。[0.1B 时序寻址](MQUAKE_CLOCK_ZH.md)更慢且无法拒绝完整重放。[局部保持核查](results/mqlocal/MQ_LOCAL_ZH.md)与[时间更新](MQUAKE_T_RESULT_ZH.md)区分事实与请求。后者 4966/5604，逐跳多出的 3 问全属同一更新键。共享版本多改对 77 问也改坏 3 问。[同页双列](MQUAKE_DUPLEX_ZH.md)已复现隔离输出。[最坏查询数](results/mqbound/MQ_IDENTIFIABILITY_ZH.md)以实体编号为准，扩大图 5010 个编号正确，另有 1 个仅别名匹配。模型读写外给的旧图，尚无脱离题设的开放生成。
- **跨语音库。** [原尺度留出](COMMAND_RESULT_ZH.md)中首代 2417/4107。见反馈后的[按有序对路由](COMMAND_ROUTE_ZH.md)在同一测试集达到 2529/4107，仍有 41 问退化。[精确容量](COMMAND_REAL_CAPACITY_ZH.md)只适用于限定的偏置和保护集。[回测](COMMAND_ROUTE_BACK_ZH.md)中 AudioMNIST 为 23229/30000，低于无序对的 23297。FSDD B 总数提高 4，组效用没有严格为正。[漂移反例](results/speechguard/SPEECH_DRIFT_ZH.md)保留在案。
- **视听输出。** [英语手写波形](results/voicepatch/AV_PATCH_ZH.md)的一个风格整句从 341 改到 361/400。[普通话](results/mandarin/AV_DIGITS_ZH.md)使用手写发音，另以外部合成作对照，外部识别与频带联合判定仍有 30/40 近音误放。[原生曲线](results/glyph/AV_GLYPH_ZH.md)的旧模板兼容从 0 到 100/100，独立形状规则却从 56 降到 48。[两代私有草稿](results/avjoint/AV_JOINT_ZH.md)中达到全部产物要求的 139 份里有 88 份忠实表达了错误的上游预测。没有开放词表或人听结论。
- **数学与费用。** [状态包络](HISTORY_BAYES_ZH.md)在同一控制与观测序列、四个正事件矩阵的前提下给出任意长数值误差界。[价格冲突](HISTORY_PRICE_ZH.md)和[主线计算选择](MAIN_DELTA_AGGREGATION_ZH.md)保留精度、历史回报及未知实际成本。编辑后换策略不能直接使用同轨迹界。

## 其余已核对范围

- [正式三档重建](MAIN_REBUILD_ZH.md)的 1480 个权重分块与此前研究版摘要相同。旧研究编译器的清单在正式入口会拒绝，须从正式源码重建。固定到原主机和双线程时，三档探针逐位复现，跨环境有偏差。
- [九拍双输入](JOINT_STEM_ZH.md)把 64 路图像与 120 路声学写进同一状态。120 份人工配对的双字段草稿，纯手写两条路径同时正确 37 或 40 份，含早前对错位反馈的组合为 43 或 42 份。三种尺寸的投票没有区别。单个器官输入改变仍可扰动另一器官分数。
- [外部语音库](AUDIO_TRANSFER_ZH.md)的 30000 条数字中，手写父版正确 18180、手写仅频谱 19138，正负反馈首代 22425，第四代 20645。首代净优势伴有旧答案损失。[服饰留出](FASHION_TRANSFER_ZH.md)中，第四代比第一代多答对 22 张，仍落后纯手写姿态 256 张。没有统一赢家或持续改善证据。
- [桌面与移动宿主](SPEECH_DESK_ZH.md)和[原生触屏](android_touch/README_ZH.md)分别核验自建窗口、Android 整数执行与一次性模拟器。480 个手势意图全数落盘，但内容准确度由上游决定。物理手机 Linux 私有窗口另见上文，真实服务的授权消费仍缺。
- [随机事件费推导](results/marked/MARKED_NDU_ZH.md)及[服务实测](results/meter/METER_ZH.md)区分所需查询次数、计价与真实延迟。[提交恢复](results/redo/AV_REDO_ZH.md)在新格式下封结旧故障场景。外层证据缺失时保留未知结果，不重放已用许可。

## 架构与早期基线

1. [架构选择](ARCHITECTURE_ZH.md)与[七族职责](INTERFACES_ZH.md)。选输入条件化的双状态 renewal 作记忆骨干，理由是每层给定输入后可以组合时间推进、保存和恢复，允许对可达路径作证明。独立寻址记忆承接精确事实。既有静态任务常由小算子打平或超过大主干。没有全局最优性证明。
2. [直接赋权三档](SEM_PRECISION_ZH.md)与[消融](SEM_REDUCE_ZH.md)。v2 约 0.1B、0.5B、1B 的实物均可逐张量赋权，已知的 640 个样本各档均从全零末拍恢复手填判决。后续层对这一路没有贡献。缩减后仅需 480 个状态标量。服饰和数字语音测试仍只有 128/256、18/64。这里的 v2 与[早期三档](RUN_ZH.md)是不同配置，参数总数和成绩分开。
3. [θ 与参数场](THEORY_ZH.md)、[固定 NDU 的 HIA 机器证明](NDU_PRODUCT_ZH.md)、[历史读出反例](HISTORY_READOUTS_ZH.md)。推理时间、可编辑参数、旧承诺、动作费用、恢复与验收分别记账。按最优后续动作求出的局部改进会使实际策略在 96 个起点变差。有限状态里换用冻结父策略的后续价值可消除此反例，推广依赖环境模型和观测律。

## 对上游十二项的判断

上游来源、主线后续变动见[前期](MAIN_DELTA_NEXT_ZH.md)、[42 项提交](MAIN_DELTA_42_ZH.md)与[26 项提交](MAIN_DELTA_26_ZH.md)、[48 项提交](MAIN_DELTA_CATALOG_ZH.md)、[随后 26 项提交](MAIN_DELTA_AGGREGATION_ZH.md)、[19 项提交](MAIN_DELTA_FINITE_ZH.md)与[再 18 项提交](MAIN_DELTA_STORAGE_ZH.md)。下表按上游 B01–B12 编号概括。局部通过以链接内的正式协议为限。

|项|实际证据|缺口|
|---|---|---|
|B01 版本|[两种版本与三档构建](VERSION_MATRIX_ZH.md)及[双环境读回](VERSION_HOST_ZH.md)|上游已正式修复来源门。早期归档执行和新应用须分别验收|
|B02 动力学|[时序与状态](TEMPORAL_ZH.md)及缩减证明|其他动力学与本模型的状态不普遍互换|
|B03 七族分化|[全宽重放](ROLE_FULL_REPLAY_ZH.md)与[直接编辑](LOCAL_EDIT_ZH.md)|七个头的数值接口不代表七项独立能力，主干改动实测影响其余头|
|B04 共同语义|[同次采集核对](CAPTURE_BOUND_ZH.md)、[图像及语音包](WIRE_ZH.md)|独立来源的服饰与英语数字没有四模态共同目标|
|B05 记忆效用|[相位补偿](PHASE_ZH.md)、[语音槽](SLOT_ZH.md)、[识别](TERMINAL_CLASS_ZH.md)|重建改善，直接包可打平，任务保持有反例|
|B06 输出与确认|[双语终端](WOZ_REPLY_ACTUAL_ZH.md)、[设备](EDGE_ZH.md)、[应用链](AV_CHAIN_ZH.md)|双语草稿的当前服务仅 3586/4136 完全对齐，未取得通用桌面和手机的真实验收|
|B07 条件律|[配对约束](pairing_bound_ZH.md)、[风险](RISK_ZH.md)|不能从单独模态边际识别联合收益|
|B08 有限求解|[时间和约束](HISTORY_TASK_VALUE_ZH.md)、[决策保护](HISTORY_READOUTS_ZH.md)|观测、有效动作与续走假设有限，未知环境另需检验|
|B09 工件生命周期|[落盘恢复](AV_DISK_ZH.md)、[持锁读回](results/lease/AV_LEASE_ZH.md)|本机故障试验未给出生产端跨代交接与物理断电保证|
|B10 全成本|[128 代应用](AV_SELECTION_ZH.md)|两组均未胜过按上一代局部标记选择，尚缺跨任务净增益|
|B11 HIA|[原生执行](AV_NATIVE_ZH.md)、[固定输入域证明](NDU_PRODUCT_ZH.md)|部分推进和决策已执行，整图仍有宿主与 PyTorch 依赖|
|B12 默认入口|[Rust owner](AV_OWNER_ZH.md)、[端侧重开](qt_resume_ZH.md)|研究重放与授权主体的真实接收、消费、撤销仍有距离|

## 审计覆盖与复算

固定历史对象通过[重新绑定清册](results/rebind/HISTORY_REBIND_ZH.md)和[新增 151 项交叉验证](results/contrast/HISTORY_CONTRAST_ZH.md)，再结合[归档](results/capsule/HISTORY_CAPSULE_ZH.md)、[细胞](results/capsule/HISTORY_CELL_ZH.md)、[时序](results/capsule/HISTORY_SCHEDULE_ZH.md)、[类别信息上限](results/capsule/HISTORY_CEILING_ZH.md)与[初值保留](results/capsule/HISTORY_RETAINED_ZH.md)，加入[发射](results/capsule/HISTORY_EMISSION_ZH.md)、[宿主](results/capsule/HISTORY_HOST_ZH.md)和[转移矩阵重写](results/capsule/HISTORY_Q31_ZH.md)，继续纳入[多路径核验](results/capsule/HISTORY_THREE_PATHS_ZH.md)与[历史读出](results/capsule/HISTORY_LOSS_BOUND_ZH.md)后，继续纳入[历史分段读出](results/capsule/history_route_split.json)、[分层核验](results/capsule/HISTORY_RECEIPTS_ZH.md)和[日志身份](results/capsule/HISTORY_RECEIPTS_36_ZH.md)，再经[第 37 批](results/capsule/history_receipts_37.json)与[第 38 批](results/capsule/history_receipts_38.json)，累计有记录 **42,984 / 44,762**，尚余 **1,778**。核验范围和原始对象缺口见[大批次](HISTORY_OUTERBULK_ZH.md)、[策略向量](HISTORY_PORTABLE_ZH.md)和[设备定点判定](HISTORY_BOXCERT_ZH.md)。另有[24 个训练快照](HISTORY_COLDCHECK_ZH.md)、[存储块去重](HISTORY_STORAGEPANEL_ZH.md)、[仅靠汇总不能识别的损失](HISTORY_LOGITBOUNDS_ZH.md)。逐个核实身份与独立复验科学结论分开计数。主仓另核对至 [5a98361c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5a98361c9cfc66d26143ece1a7e07e9f56775d89)，不把新变动计入固定历史分母。

[258 个引用](branch_heads.json)与[固定历史对象](history_inventory_ZH.md)统计口径不同。按[地址缺口](HISTORY_ADDRESS_ZH.md)、[历史小网络](HISTORY_SMALL_ZH.md)、[检索](HISTORY_RETRIEVAL_ZH.md)和[隐藏层复核](HISTORY_HIDDEN_ZH.md)及后续三模态、有限编辑与[量化观测清册](HISTORY_OBSERVATION_ZH.md)，加上 [field](HISTORY_FIELDCOST_ZH.md)、[补充实物](HISTORY_SUPPLEMENT_ZH.md)与[并行对照](HISTORY_PARALLEL_ZH.md)，再纳入[移动边界排序与相位对照](HISTORY_FLUX_ZH.md)，截至此前的阶段性盘点，累计核对 36,695 / 44,762 个不同对象，新核对的批次见[编辑与保留](HISTORY_PENAUDIT_ZH.md)、[反馈对照](HISTORY_FEEDBACK_ZH.md)、[累计编辑的记忆代价](HISTORY_EDIT_MEMORY_ZH.md)、[原生声音](HISTORY_VOICE_ZH.md)、[价格场档案](HISTORY_FIELD_TICKS_ZH.md)、[合成教师](HISTORY_TEACHER_ZH.md)、[信息价格](HISTORY_PRICING_ZH.md)、[历史动作](HISTORY_BITROLE_ZH.md)、[跨机策略](HISTORY_COSTPOL_ZH.md)、[分数残差](HISTORY_SCALARGEOM_ZH.md)、[最小位宽](HISTORY_RIDGEGRID_ZH.md)和[谱编辑](HISTORY_SPECTRALPARTS_ZH.md)。对象身份、解析、逐项人工读审、实际运行和独立复验分别计。主线新提交另算，较早阶段已读至 6b1c5f943748344b708a6752b5294dde3cdde307，见[41 个 B07 获取对象的独立复核](B07_RELEASE_ZH.md)、[随后 69 个提交](MAIN_PREFIX_69_ZH.md)和[连续控制 6 个提交](JUMPEDIT_ZH.md)。没有所有 GitHub 分支的逐文件语义审计声明。

在这一目录运行 `python3 -B check_release.py` 核实收据、内部链接和摘要。它只检验已有文件的一致性。重建张量、生成新预测和控制应用需依每个专题的命令和依赖分别执行。标为有监督对照的结果使用训练标签，人工编写的权重与有监督结果不合计。原机的个体输入和设备授权材料不随研究分支分发。
