# 式 (1)–(20) 到固定保存字段的最小映射

本表是 source-only 审核底稿，供后继 capsule 对接；没有读取仍活动的 science_run_v1，也没有执行保存值算术、解压、NPZ、模型、AD、LP、exp/log。公式以作者 revision_02 为准；实现身份沿上级独审的 READ_IDENTITIES.json，十个直接相关源 pin 另列 SOURCE_PINS.json。

“proposed”指 robust_word_slot.metrics 返回、e96_staged_decision.assess 实际消费的字典。外层 PROPOSAL 的包装位置须由最终 caller 绑定，不能据文件名预设嵌套。TRACE、CE_TRACE、SUMMARY 必须来自同一已完成 trial，且先核来源、manifest、角色和 ID；下表没有填入未来实际路径或数值。

| 式 | 已存在的生产入口与字段 | 零新增 exp/log 能做什么 | 必须保留的缺口 |
|---|---|---|---|
| (1) | robust_word_slot.metrics：direction、radius、scale、base_radius、actual_steps、old/new_original_bias_hex、old/new_proposed_bias_hex、inward_adjustments、actual_step_norm_inf | 精确读 96 字，核 s、新旧字、u=radius×direction 与 e=s−u | 每个新 Fraction/乘加必须登记；零方向负零字不能丢；不把浮点减法当精确 s |
| (2) | proposed.root_reference_prediction、armijo_reference_threshold；DECISION.reference_prediction、armijo_rhs；e96_saved_reference.slope | 核 p>0、阈值=p/4及父子同值；在原 g 真正入集时才重核 g·s/g·e | proposed 不含完整 g；只有 p、direction 和 s 不能恢复 g·e或g·u。未读完整 g 就标不提供，不填零 |
| (3),(4) | SUMMARY.root_net_CE_gain 或完整 cheap mean_delta，加 p | 可包围 ΔJ−p；其他三指标若各原参考行入集可求相应总残差 | Df、系数误差、Taylor 余项和 paired bridge 不能由两端总残差分别识别 |
| (5) | StagedAcceptance._ce_row：CE_TRACE.endpoints[role].root_mixture_row_moment；finish：SUMMARY.root_moment、root_net_CE | 逐512行同序有理累加/原 over(512)外包，核保存 root moment；核保存 CE/gain 的有理差 | moment 来自原 exp 图；本后处理没有重验其超越函数值。不能把 mean conditional CE 代 root |
| (6)–(8) | SUMMARY两端 root_moment、root_net_CE_gain，proposed的p | 正下端比值得Y；总残差、E_M、K_log的包含及可用时a²/[10(1−a)] | 真 moment 正不代替保存下端正；相关区间不删端点；空交集是证据不一致；无CE则全部not_evaluated |
| (9),(10) | staged_metrics.paired 的 expected_deltas、history_qplus_TV；endpoint.metrics.Pstar_history；原320叶数组 | 有原完整叶值和两端律才能重折叠law/payoff和Pstar/q+ | 只有均值或TV不能恢复逐叶交互项；本轮若只读TRACE，不应声称已核原数组全部恒等式 |
| (11) | 共同固定 reward 的跨度及同域两律TV | 可保留符号上界；已有单独数值包含时可消费其来源 | 直接数值 exp/log 属新增工作，不在零新增合同；不同 reward须保留payoff项 |
| (12) | endpoint_row.leaf 的I/IT同图门、paired上游门；原pixel数组与counts | 完整字值齐备时按10个I与100个TI项核精确抵消 | 不能仅凭上游SHA或均值声称逐叶pixel同字；如果capsule不读这些值，此式仅作条件解释 |
| (13) | hard_mac_actual.live / row_cost_delta；TRACE.integer_MAC_identity、paired.expected_deltas.macs；SUMMARY.mean_integer_MAC_delta | 同完整上游counts、掩码、320费用合同核整数MAC公式 | 保存证明字段是原执行事实，新的独立重折叠必须真正读取所需counts，不能只采信verified布尔 |
| (14),(15) | TRACE.endpoints[role].nodes 的family/position及返回概率/整数律；actor2每prefix STOP/T | 用保存F64的精确归一π核normalized MAC；每prefix有理比值再160位外包后汇总，可避免跨512异分母膨胀 | π必须除真实STOP+T总和；原pT投影与normalized分开；宽区间不改阈值；不自动叫曲率 |
| (16) | row_metrics.score_row 的F64 reward/quality与leaf_macs、固定fee_binary64_hex | 有逐叶数组可核δ_score与reward均值恒等式 | TRACE均值不足恢复逐叶评分舍入；fee单位不能与评价器forward账或CPU混加 |
| (17) | SUMMARY.mean_conditional_net_CE_gain−root_net_CE_gain | 有理区间相减得到ΔΠ包含，KL方向为u‖w | 不新增KL/exp/log；其他候选的比率不能移用；不同收益分解百分比不能相乘 |
| (18) | 完整512行 paired.expected_deltas 的quality、pixel_error、macs | signed harm=(-Δquality,+Δpixel,+ΔMAC)，核mean、max和全部argmax；污染支持值 | full512不可省略；每行损失和均值损失不同；eps固定1/512，不改TV球 |
| (19),(20) | 完整512行配对CE moments，且与TRACE.staged_CE_payload两端pin相同 | 同权重512顶点的差和比值外包；r_U>0时给(1−r_U)/5，r_U<1时严格正 | 两端不得各选不同context权重；CE未评没有该向量；某差下端≥0只排除全顶点严格改善，跨零未决 |

## 实际连接中容易错用的字段

物理 TRACE 在 endpoint_pass.pair_attempt 中固定保留 root_mixture_row_moments=None、paired.paired_CE_gain=None、CE_evaluation_status=not_evaluated。这是原cheap阶段记录，即使本trial后来评过CE，也不能把该物理行的None当缺失、零gain或CE失败。真正CE行在独立 CE_TRACE_*，其每角色 qplus_CE/root_mixture_row_moment/payload 与完整行状态才是CE来源。

CE_TRACE每卷32行、每trial16卷，input_index与identifier须和物理TRACE、SUMMARY.input_ids及proposed.input_ids逐项相等。CE行的payload.reward/numerators pins应分别等于物理TRACE.staged_CE_payload，不能只核同seed/k或行数。

SUMMARY只有cheap三门全过才有 CE_evaluation_status=evaluated、CE_rows_completed=512。cheap拒绝明确保留六个根级CE字段以及CE负项列表/count为None；后处理应输出not_evaluated，不能为了完整表格调用原CE或补旧候选数据。

SUMMARY.accepted_for_retained_training_domain 只对应原三项summary门，最终五门是DECISION.checks及Search完成/恢复闭包。不能单取这个旧字段宣称本次最终接受，更不能覆盖outer H失败。

## 状态、费用和断点

真实来源未发布、仍活动、缺文件或正文未完整返回，属于unavailable/incomplete；它们不是cheap拒绝、不是robust失败，也不是数值零。初末pin变化须失败，不读取旧缺失TRACE的替代版本来冒充原件。

root/ratio/score所有分母与下端先验必须显式检查。p或系数缺失不可用保存均值反推。zero norm下按norm归一的描述量未定义，不填0；位帽、操作帽、读取帽或时间耗尽都保留已发生费用和未完成状态。

预算应按真实返回的Fraction/整数包围分开计量，包含解析、差、归一、dot、ratio、支持值、最终验证及失败尝试；不得用1536/2048行数代替操作数。每次新生成的有理值还需位帽，不能只核原输入。若先算每prefix的异分母比值再投到固定160位网格，必须用精确floor/ceil并保留宽度/未决，不把投影端点当精确值。

这些映射要求不扩大原五门、八步或first-feasible选择。诊断可以只实现一个明示子集；未实现的式子应列未提供，不以“零模型”声称完整理论误差项已测得。
