# Hepta Weight-Space Programming：2026-12-25 增量研究

## 当前交付：第26批

本轮已推进超过20小时。优先阅读[主要结论](Hepta_WSP_Current_Findings_20261226_ZH.md)及[完整报告第26节](Hepta_WSP_Research_20261225_ZH.md)。以下结果均保留原来源、失败与成本；生产候选未被替换。

| 对象 | 当前实际结果 |
| --- | --- |
| Pocket4真实权重 | 170张量、321,908,998标量全部有限；基座和adapter身份核对完成 |
| 最后现场观察 | 纽约04:39仍0训练、0有效QUOTE、0prediction worker；原E5恢复阻塞仍在 |
| E6三偏置语义 | 2,772次完整Actor前向通过，128个实际动作驱动PMF独立重算严格一致 |
| 新独立留出 | 1,024对IID/OOD、8,192 PMF；联合质量INCONCLUSIVE，保留全部mean下降和IID不利结果 |
| 159参数同支持比较 | Direct二次目标低约8.45%，完整fit入口没有更快，两臂质量门都未通过 |
| 实际HIA往返 | 新官方context，2Core+2borrowed准入、2actual owned；32字节完整恢复、0活动租约，最终179文件目录门通过 |

- [完整Actor实际结果](e6_full_actor_bias_local_event_v2/public_actual_q1/RESULTS.zh.md)
- [独立根分布实际结果](e6_selected_actor_distribution_local_event_v2/public_actual_q1/README.zh.md)
- [全部留出结果](e6_fresh_holdout_prepare_v1/actual_public_v1/RESULTS.zh.md)与[完整原件封存](e6_fresh_holdout_archive_prepare_v1/public_q1/RESULTS.zh.md)
- [原生context恢复源码与结果](native_bias3_owned_roundtrip_context_recovery_v3/)
- [Pocket4最终状态](pocket4_status/fresh_read_v7/REPORT.zh.md)

## 历次研究记录

下方按原阶段保留证据与研究索引，阶段性的待执行状态由上面的当前结果及第26节更新。

本目录保存本轮新完成的工作；已有 B49、159 参数、SCAN 与 HeptaTrader 实验各自保留原来源。

最新结果见完整报告第22节：实际Colab阈值扫描已收齐128 world/1,386状态，886个continuation状态全域排名通过；HIA停止阈值60参考、120 Core与120 native通过。此前受限三偏置修改、事件适配器、精确半径前沿和Direct/Adam结果保留。完整事件与固定R=1实际候选继续接线；Pocket4仍缺新forward，生产收益未闭合。

| 最新交付 | 实际结果 | 下一项约束 |
| --- | --- | --- |
| [真实Colab阈值与排名](e6_bias_threshold_colab_v1/RESULTS.zh.md) | 128 world/1,386状态；886继续状态全域排名成立，7原件收齐 | 原runtime释放仍对账；实际事件曲线待执行 |
| [HIA原生停止阈值](native_stopping_threshold_v1/RESULTS.zh.md) | 60参考、120 Core、120 native；最大44,951步 | 有界二分；完整Actor与新质量另验 |
| [HIA受限三偏置修改](native_bias3_patch_v1/RESULTS.zh.md) | 30参考、60Core、60native；3组32B恢复 | 实际候选与owned调用待绑定 |
| [真实事件适配器](e6_event_sweep_adapter_v1/RESULTS.zh.md) | 14方法64API、4独立人工前向一致 | 644实际输入与完整曲线待执行 |
| [精确半径前沿](e6_bias_radius_frontier_qualification_v1/RESULTS.zh.md) | 10方法31API；舍入平台和极端值通过 | 预固定R=1.0，真实曲线与候选待验 |
| [原完整头的U4捕获](e6_head_u4_capture_v1/RESULTS.zh.md) | 1,386个完整4×48 GEMV；5,544个父输出字全部一致 | 保存的u需绑定新偏置与原Actor执行 |
| [精确停止阈值直接解](e6_bias_threshold_inverse_v1/RESULTS.zh.md) | 93 API通过；两层中点逆像，无参数二分 | 真实行与全局事件曲线另行接入 |
| [全区间继续赢家条件](e6_rank_lock_qualification_v1/RESULTS.zh.md) | 32 API，9个已证/5个未证程序，18个拒绝 | 实际每行均须通过才能绑定共享偏置族 |
| [HIA三偏置真实距离](native_bias3_distance_v1/RESULTS.zh.md) | 32参考，64 Core与64 native；最大192,695步 | 最终候选半径与模型质量分别验收 |
| [Colab固定源码I/O](hepta77092_colab_contract_v1/RESULTS.zh.md) | 原44成员源码ZIP实际逐字核验，runtime已释放 | 不代表完整Hepta来源门或模型测试通过 |
| [七tick完整组合](e6_saved_train_multitick_v1/RESULTS.zh.md) | NDU +0.0631684；128向量恒等式及独立尾积分通过 | 366新到达状态；共享权重与新数据质量待核 |
| [终端/共享隐藏诊断](e6_train_terminal_hidden_diagnostic_v1/RESULTS.zh.md) | 286终端目标有23个超出冻结belief的Q-only实现域 | 91个Q目标只形成约束，未宣布全部可实现 |
| [精确停止事件扫描](e6_stopping_event_sweep_v1/RESULTS.zh.md) | 13方法、35直接前向、41独立尾积分通过 | 真实机器κ/τ与前缀门另行验证 |
| [HIA精确NORM159](native_norm159_v1/RESULTS.zh.md) | 26案例，52 Core +52 native；最大3,220,082步 | 非零父权重的真实差和完整λ控制器仍待接入 |
| [原生真实 TRAIN 求解](native_lsq159_train_fixed_lambda_recovery_v2/RESULTS.zh.md) | 一次 owned fixed-λ solve；实际159参数球预算通过；已编译二次型 gap ≤1.894×10⁻¹⁵ | λ 搜索仍来自宿主；无质量采用 |
| [E6 全 core 重建](e6_core_gauge_bridge_v2/RESULTS.zh.md) | 554 状态原输出词相同，Torch 行动相同；24项导数检查通过 | 尚无新完整 BP 拟合或 NDU 增益 |
| [官方 WSP 复现](official_wsp_reproductions_v1/README.zh.md) | SCAN 257参数修改，目标2563/2568；WeightLoop固定反馈输出层改进 | 公开已选择程序/合成例子，不替代Hepta质量门 |
| [NDU 同层动作计划](e6_saved_train_antichain_v1/RESULTS.zh.md) | 128 TRAIN、7个单tick抽象计划相对E6的mean/tail/calls均不退化 | 共享权重可实现性待核；tick6终端切换超出147Q-only域 |
| [Pocket4 最新状态](pocket4_status/fresh_read_v5/REPORT.zh.md) | 纽约01:48仍0训练、0预测worker、新段58连接失败/0QUOTE | 最新内嵌候选训练时间为11月4日；今日状态刷新不等于新训练 |

| 目录 | 本轮结果 | 适用范围 |
| --- | --- | --- |
| `looped_replay/` | Colab 官方 LoopedWSP 权重、循环消融、独立 BFS | 已写权重的机制复现 |
| `ndu_budget_lp/` | 276 阈值三预算占用流、精确策略验证与上界 | 固定 396 节点来源世界 |
| `root_coin_math/` | 9 概率表示、16 格点组合、K/K+1 精确边界 | 固定根混合和续行策略 |
| `continuation159_fixed_decoder/` | 正概率终端状态给出固定解码冲突 | 原 159 continuation 合同无法实现指定新目标 |
| `risk_control_eta1/` | 显式 η=1 + 一字 READ；四臂及 32 行 native 资格 | 同源八行续行；根 K 与新控制合同独立 |
| `pythia_same_support/` | 六任务同支持 257 参数：直接编辑 0/6，BP 1/6 | 独立机制对照；非论文原表或普遍能力结果 |
| `pythia_saved_diagnosis/` | 事后解析原六任务：三直接法各6/6间隔提高、0/6目标成功；局部F64读入分数与完整输出分开 | 0 新模型调用、0 新候选；十点网格失败不等于全参数类不可达 |
| `eta1_scalar_bp/` | 同一 READ 标量：解析与 margin64 均 8/8；CE 固定步数均 7/8 | 已曝光八状态；保留全部 16 项表示资格与 128 backward 成本 |
| `eta1_maxmargin/` | 同一 READ 坐标全 Q48 唯一最大共同 margin；8 actor + 8 codec | 同 η=1、同八行；保留连续 gap，不增加 J 或替换原候选 |
| [Hepta 原生 maxmargin](https://github.com/TrillionniumFoundation/Hepta/tree/f54616877f0b10e59965199dfd16296432c47528/examples/hia_maxmargin_q53) | HIA 自行选 Q48 权重并构造参数；32 优化器 + 8 仿射 owned 调用、0 活动租约 | host 提供有身份的包络与舍入界；同八行全分数一致，无额外 J；324 编译源文件与固定 Git 身份一致 |
| `root_robustness/` | 固定根混合 q>0 的 secondary 改进必负；相对各自根 SUBMIT_0=4 基线的 maximin 唯一 q=0 | 两条已曝光 law 的代数推论；K 上界继承原 K+1 拒绝证据 |
| `base170_numeric_audit/` | 实际底座 170 张量、321,908,998 数值全部有限；完整逐张量统计 | 同一643.8MB顺序流统计及SHA；无模型调用，无质量改善结论 |
| [Hepta 原生 F32 补丁](https://github.com/TrillionniumFoundation/Hepta/tree/efc25976cddc127aca6ec763aea404a723adc7e1/examples/hia_f32_patch) | 29 合成 + 4 实际 adapter 隔离副本 owned 调用；9988B完整逆补丁恢复、0活动租约 | 两阶段全部检查后写入；公开合成输入，实际原字仅私有；无模型收益或生产采用 |
| `act_rank1_machine_bound/` | 合并 F32 范数到未合并 rank-one 动作间隔的条件界；68 案例 × 4 算序全部覆盖 | 精确有理算术与独立 binary32 参考；实际后端、激活和预算合同需另行绑定 |
| `f32_norm_gate_bound/` | F64 norm gate 的条件外包围与逐候选精确预算；16 案例、1,488 组合 | pow 误差须另有后端合同；1,030 个条件接受组合全部覆盖，0 模型调用 |
| `joint_source_bundle/` | 根 K、η、159 参数与质量同包切换/整包回滚；53 owned、八个 SIGKILL 窗口 | 主44 complete/0 lease；独立UNKNOWN保留1 pending+1 root lease；0新模型，secondary退化保留 |
| `law_mixture_robustness/` | 整回合隐藏law混合的共同η证明、临界secondary占比23.50855%、价格/比例矩形最坏增益 | 固定原续行；35/140/50/50精确代数，0新PMF/模型/策略选择 |
| `act_head_real_noop/` | 原环境72行真实ACT缓存逐字节重现；40行ACT仍20/40，推荐全部升级处理 | 0 encoder/BP/编辑；原温度与5/6阈值固定，七数组独立字节审计，无交易收益结论 |
| `wsp4vla_record_replay/` | 固定官方表格全重算；592条记录独立配对审计，发现平均保持可掩盖个体损失 | 0模型/机器人/Agent新实验；保留全部8设置，不分发上游源码或CSV |
| `f32_mcp_independent_audit/` | 原42f MCP F32档案独立核对：261文件、5产物、8分页、2次调用与9988B逆补丁恢复 | 只读原日志和数据库副本；0新增native/模型，不覆盖新源码或质量 |
| `act64_geometry/` | 真实72缓存的精确PRICE秩32/ACT秩35/合并秩36；固定B的64维预算族排除20个原raw错误修复 | 两预算中心分别保留；条件F32与理想PRICE/推荐明确分开，0新模型 |
| `act_variable_factor_bound/` | 扩至全部有限64A+2B仍排除旧预算目标；必要层预算约183倍才能可能修复任一原raw错误 | 必要非充分；额外精确层门与原gate交集、有限IEEE条件；0候选/BP |
| `two_law_terminal_structure/` | 437边中432势等式精确成立、5个终端汇合精确失败；独立重构及终端缺陷上下界设计 | 不改两种law、不把微小残差置零、不声称共同策略不可能；本阶段仅诊断；后续运行见two_law_eta1_lp |
| `pocket4_status/` | 12:44纽约只读刷新：RUNNING=0，当前段281失败/0quote，内存与窗口均不足 | 非原子三文件快照；未修改服务、权重或broker |
| `act64_unbounded_response/` | 固定64坐标与非零反对称B、PRICE原理想响应保持时，三个全目标均有精确Farkas反证；原坐标独立重构通过 | 无半径限制仍不可满足全部目标；不推广至256维，不排除部分改善；PRICE漂移必要界限于ACT logit-gap |
| `two_law_eta1_lp/` | 原两law的U11/L11两次LP完成；全1469列对偶复核，固定eta=(1,1)共同gain在[0,1.656e-14] | 反投影候选恰为根SUBMIT_0、实际gain=0；微小概率残差保留；不是全eta结果 |
| `all_eta_readonly_screen/` | 原276项upper逐来源核验，primary仅eta=1存留，secondary仍192项 | 0新LP/DP/PMF；184项数值未解决由已验证Bellman上界排除，未把status当证明 |
| `diagnosis_record_replay/` | 原629会话统计及4000次配对bootstrap逐字节重放；九模型Astra−Adam区间含0，约束迁移平均略高但repair-only选择0/15接受 | 82个上游文件固定身份，0新模型/BP/编辑；公开历史记录重放与本轮实测区分 |
| `act_full256_anchor/` | 原72×256激活精确满秩72，PRICE保持后40维ACT自由响应；三固定等式anchor均精确实现，独立原坐标验收通过 | 只扩已有head可编辑支持；指定anchor范数巨大且非分类必要预算；0新模型/F32权重/原gate/泛化声明 |
| `secondary_eta_partial/` 与 `transport_dual_family/` | 唯一67点partial保留失败；独立精确首点证明同一transport上界族全域仍为P，无需重复扫描 | 0新LP/DP/模型；真实共同增益仍0，实际最优仅在原[0,P]区间；不把(1,1)上界泛化 |
| `act_full256_price_bound/` 与 `act_full256_unprotected_bound/` | 一次精确 PRICE 消元及原256坐标独立审计；撤去PRICE等式后，原raw错误必要L仍约45.9%、v2约27.7%–32.9%，原0.5%预算逐行排除全部错误 | 理想实数层预算必要界；240旧界复核+240无PRICE新界，0候选/QP/BP/模型，原部署门保持 |
| `f32_semantic_rollback/` 与 `f32_semantic_independent_audit/` | 实际 Rust 返回载荷接入 Torch head；固定负对照因 PRICE 保持失败拒绝，inverse 恢复完整 9,988 B 和 72 条 logits/v2；574 原始 payload 独立审计通过 | 2 owned 调用、3 released/0 active，另计编译准入；无质量提升或原生浮点 head 声明 |
| `pocket4_status/REFRESH_20261225_1506_NY.json` | 15:06 纽约时间新只读快照：RUNNING 0，QUOTE 0，内存压力和窗口不适配继续阻塞 | 3 个研究服务 active 不等于训练正在运行；不触发 broker 或改变 guard |
| `diagnosis_numerical/` | 九来源八臂实际编辑/BP；独立737指标、72菜单及36万官方correctness标记逐字一致 | 局部damped均值略低于Adam、测试门9/9对8/9；已曝光基准复现，原NPZ容器身份缺失仍open |
| `rn_f32_primitives/` | 481固定F32原语案例，962 Core与962 native全四观察一致；q1失败与独立保存数据审计保留 | 整数HIA加/乘/固定dot64；未证明Torch BLAS、ACT2或完整编译器等价 |
| `law_observation_scope/` | tick2原记录反例澄清432项是势平衡，不是相同转移概率 | 0新图/PMF/model；微小终端势残差不是轨迹TV上界 |
| `var_tail_farkas/` | 低184阈值点严格反证；独立两矩阵／六向量／8814列复核通过，全阈值共同上界收至正U11 | 中心、primary筛选及世界构造仍继承；0新模型／PMF／策略 |
| `law_observation_scope/COMMON_HISTORY_SCOPE_PROOF.zh.md` | 同一规范历史下x/z占用映射，条件扩展共同历史策略上界 | 保持转移、终端条件核、预算与信息；不扩展L11恢复或实际市场 |
| `research_contract/` | 六模块与实际Laya接口、159解析梯度和fit-only成本澄清 | 旧源码和回执只读核对；无新拟合或生产语义等价 |
| `act2_b_cache/` | 真实三profile、72缓存行、222案例，444 Core+444 native全部逐字一致；独立79输入/355ZIP成员/39journal复核 | 原stage依旧REJECT；0新holdout、0质量提升、未接正式quality role |
| `dual_sensitivity/` | 原对偶预算、目标价格及外部信息TV必要门；独立64恒等式与28区间通过 | 改目标后的改善不等于原NDU改善，信息必要界不是构造 |
| `paired_statistics/` | 15,150坐标、121,200+121,200包围、30报告和10拒绝门通过 | 8对人工夹具，0真实新world或模型PMF；原D/A未恢复 |
| `pocket4_status/` | 17:07无训练无quote；17:44默认tools.sock不存在且无监听 | 只读非原子快照，gateway active不证明工具就绪 |
| `Hepta_WSP_Research_20261225_ZH.md` | 完整研究报告更新至第23节 | 当前实现、合成资格与实际收益分别由证据支持 |


新根门最大安全 u32 阈值为 427465620。整数门保留来源预算；浮点阈值与整数格点
组合可能意外向上舍入而超预算。新策略 primary J 优于旧 support_safe，但 secondary J
更差，完整保留该负面结果。新的求解域尚不能等同于原 159 参数网络。新检查进一步
证明旧固定终端解码合同阻止该指定策略落入原 159 类；这不等于所有 159 策略都无效。

本轮实际 Pocket4 读取于 2026-12-25 08:36:47 EST：trainer service 活跃，调度器
0 RUNNING、114 COMPLETED、2 FAILED；当时捕获段 187 FAILURE、0 QUOTE。
17:07纽约再次读取仍无新训练或有效quote；17:44本地工具端点缺失。详见 pocket4_status 的最新只读快照。权重检查已经完成；生产 HeptaTrader 的端到端能力改善尚未取得验证。

公开 Git 保存程序、协议、摘要与上游MIT/Apache-2.0许可的公开材料；私有 checkpoint、
输入、完整 PMF、主机日志和云账号绑定保存在私有交付中。

## 来源

- [Looped Weight-Space Programming，2026-12-24](https://arxiv.org/abs/2612.41432)
- [Weight-Space Programming as Knowledge Editing，2026-12-22](https://arxiv.org/abs/2612.36214)
- [Exploring Weight-Space Programming，2026-11-06](https://arxiv.org/abs/2611.09382)
- [WSP4VLA，2026-12-24](https://arxiv.org/abs/2612.41035)
- [From Diagnosis to Repair，2026-12-09](https://arxiv.org/abs/2612.14947)
- [Hepta owned lease 实现](https://github.com/TrillionniumFoundation/Hepta/commit/5b486bb60da16f0444f8f894c1e6f792af6bf861)

上述五篇论文均为预印本。论文结果、旧仓库结果和本轮新测量分别归属其来源。


## 2026-12-25 19:16 America/New_York 更新：固定源容量与正式 Runtime 质量路由

最新完整说明见 [研究报告第十六节](Hepta_WSP_Research_20261225_ZH.md)。原 secondary、原 mean/CVaR/calls 预算下，相对自身根 SUBMIT_0 的最优增益已由完整 192-η 覆盖和四个新精确对偶收紧为 **[0,0]**，并通过独立矩阵/对偶复核。该参照不是 E6，也不覆盖新的当前 episode 信息或其他世界。

- [四阈值闭合与数学范围](secondary_capacity/four_eta_duals/RESULTS.zh.md)
- [独立四对偶审核](secondary_capacity/root_four_eta_audit/RESULT.json)
- [完整 all-η 及旧外界](secondary_capacity/all_eta_q64/RESULTS.zh.md)
- [正式 Runtime quality 结果](formal_quality/PUBLIC_RESULT.json)：原72条完成前缀已独立审核，新144条成功，总216 owned分属两个session；stage拒绝、inverse接受，0新模型/训练，无生产收益声明。
- [Pocket4实际启动阻塞诊断](pocket4_status/readonly_diagnosis/README.zh.md)
- [broker reconciliation来源与恢复边界](pocket4_status/reconciliation_design/README.zh.md)
- [旧177输入搜寻结论](old177_recovery/STATUS.zh.md)：真实归档已定位，但checkpoint不同，不能替代缺失的旧D/A精确输入。

历史设计和旧上界保留原字节。当前状态优先采用本更新及各新结果，不把旧文档中的“尚未执行/尚未闭合”误读为本次最终数学状态。新LS159同条件实验和controller自动回滚集成仍在推进，未将准备源码算作实测收益。


## 信号、遗憾和原生事务后续增量

新增[当前事件信号精确边界](current_episode_signal/RESULTS.zh.md)、[159参数拟合到策略遗憾的证明](lsq159_regret/REGRET_PROOF.zh.md)、[已完成480例RN64原语资格](rn64_primitives/README.md)、[完整参数修改与补偿回滚结果](formal_transaction/PUBLIC_RESULT.json)，以及[新直接求解/Adam对照的组件资格](lsq159_preparation/ANALYTIC_QUALIFICATION_RESULT.json)。完整报告保留所有此前内容并新增本次实际计数、首败与适用范围。

RN64为960 Core+960 native观察；完整新事务q2为146 owned/4 Core/150 native，含首败累计147 owned/8 Core/155 native。组件资格不等于真实新世界对照结果；后续TRAIN/selection/TEST另记。公开路径投影说明和逐文件字节身份见PROGRESS_PUBLIC_PROJECTIONS.json与PROGRESS_PUBLICATION_MANIFEST.json。


## 真实LS159结果与原生数值链的新交付

| 材料 | 已完成的工作 | 范围 |
| --- | --- | --- |
| [新匹配研究](new_lsq159_matched_study/README.zh.md) | TRAIN128、SELECTION64、TEST1024对；Direct近最优、30联合门/6primary失败 | 同159二次型对照；不是完整encoder BP或实盘收益 |
| [除法资格](rn64_division/README.zh.md) | 224独立参考、448 Core、448 native | 有限binary64除法菜单 |
| [LDL源与编译](native_lsq159_compile_v1/PUBLIC_RESULT.json) | 三块53维HIA源、63,728B直接机器码 | 编译完成，尚未执行完整数值核 |
| [数值回执](lsq159_numeric_receipt_v1/RESULTS.zh.md) | 14方法/17合成review通过 | decision=null，无质量/采用权限 |
| [原E6语义与动作边界](e6_zero_preserving_design_v1/PROOF_AND_DESIGN.zh.md) | 零编辑、147边界、向量优势、反链干预与首次分歧证明 | 数学/源码准备，非新模型效果 |
| [策略混合几何](ndu_policy_mixture_geometry/GEOMETRY.zh.md) | 根随机化上界与有限支持LP等价；当前经验混合调用门排除 | 不重新拟合或使用曝光TEST选择 |
| [Pocket4现场刷新](pocket4_status/REFRESH_20261225_2131_NY.json) | 三个原版本文件只读，0 RUNNING、0有效quote | 非原子快照；不修改服务/交易 |

源码、历史准备状态和实际完成结果分别保留。外部原147参数比较的新失败及完整研究暂存回滚，在总报告第17.4节注明独立提交来源。

## 完整 Actor 与独立分布复核：第23节增量

| 材料 | 本批次实际完成 | 仍需执行 |
| --- | --- | --- |
| [完整Actor入口](e6_full_actor_bias_equivalence_v1/RESULTS.zh.md) | 目标环境源码准备、两次独立静审、8方法/35调用合成资格 | 唯一候选的2,772次完整前向 |
| [独立分布复核](e6_selected_actor_distribution/RESULTS.zh.md) | 原事件wire的12次固定边界调用通过 | 128次真实Actor动作驱动的独立根传播 |
| [owned候选往返](native_bias3_owned_roundtrip/RESULTS.zh.md) | 正式接口源准备与来源静审 | 实际输入绑定、两次native invoke及完整字节恢复 |
| [硬策略NDU几何](HARD_POLICY_NDU_GEOMETRY.zh.md) | 固定外部law、动作局部常数、三偏置事件和真实距离的证明 | 新样本收益不由TRAIN证明替代 |
| [新world有限样本推导](FRESH_WORLD_NDU_CONFIDENCE.zh.md) | 共同η、paired功能差、3,030坐标与pooled交叉项的连接 | 新seed、world、真实候选和质量确认 |

原Colab事件任务的输入包上传超时及UNKNOWN状态保留，正在核完整来源与正式恢复合同。旧Direct/Adam独立TEST失败、Pocket4无新forward收益的结论不变。合成资格不记为真实候选成功。

## 第24节：真实事件扫描与共享偏置候选

128个TRAIN世界的完整887区间事件扫描已完成，严格legal-action wire修复通过15方法/72调用及真实首world结构回归。预先固定R=1的半径选择产生真实32字节候选，TRAIN J从−0.13276769到−0.13108025；风险与调用下降，平均收益也下降，完整模型和独立留出验证继续。新留出入口16方法/40顶层合成资格已经在目标环境通过。

- [原失败、CPU600来源与事件扫描](milestone24_evidence/README.zh.md)
- [真实动作索引wire与语义合同](WSP_ACTION_SCHEMA_AND_SEMANTICS.zh.md)
- [共享头可实现性、最小修改与预算下界](SHARED_HEAD_REALIZABILITY.zh.md)
- [完整研究报告第24节](Hepta_WSP_Research_20261225_ZH.md)

新候选与其机器实现、统计质量分别验证；已保存不利结果保持原样。


## 第25节：完整Actor通过，新留出未获质量确认

固定三偏置候选的2,772次完整Actor前向已通过，实际动作与解析事件表逐项一致。随后独立完成1,024对IID/OOD世界、8,192个条件PMF、25,384次Actor前向。混合J点估计提高但mean下降，联合置信门未通过，没有采用候选。全部六组结果与成本保留。

- [完整Actor实际结果](e6_full_actor_bias_local_event_v2/public_actual_q1/RESULTS.zh.md)
- [首次新留出全部结果](e6_fresh_holdout_prepare_v1/actual_public_v1/RESULTS.zh.md)
- [3030坐标独立精确算术核验](e6_fresh_holdout_prepare_v1/actual_public_v1/VERIFY_AND_PROJECT.py)
- [TRAIN分量约束次要诊断](e6_shared_bias_train_pareto_diagnostic_v1/RESULTS.zh.md)
- [Pocket4最新现场状态](pocket4_status/fresh_read_v6/REPORT.zh.md)

原生owned首次入口因旧context过期在0实际invoke处拒绝，正在正式新context中接续；独立TRAIN根分布复核仍单独进行。
