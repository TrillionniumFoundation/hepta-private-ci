# FIT64 oracle → 原共享 affine/Q24 head：最小接口草稿

状态：纯接口，未执行。沿用已接受的 graph、oracle、adapter、原 readout；不新增 teacher、world、候选程序或评价 law。参数生成和 native 验证由之后明确记录的一次调用完成，本稿调用数全部为 0。

## 1. 输入来自现成 API，拒绝把 scalar teacher 当目标表

输入：
- 原 graph JSON 及已接受 bytes/SHA；
- 已完成适配调用的 adapter 输出，保留 adapter.oracle_result 原字；
- selected=adapter.oracle_result["selected_policy"]；
- 原 clock/flow、graph、输入函数、P、readout/selector/费用身份；
- scope："target_reachable_equivalence"（默认）或 "complete_table"。

若 selected is None，没有可实现目标的值见证，返回 NO_TARGET_WITNESS；不把 upper=0 当可行表。oracle_status=work_limit 但 selected 非空可继续，输出同时保留 oracle_complete=false；实现成功不会补成 oracle 穷尽。

真实已封 API 字段为：
oracle_result["policy_key_registry"]：key_id、canonical_public_key、globally_legal_actions；
selected["by_key_id"]：[[key_id, action_string], ...]；
selected["by_choice_gid"]：{gid: action_string}；
selected["nodes"]：已选 plan 的节点 witness；active、mass、kind、selected_action；
selected["root_error_mass"]、["root_conditional_risk"]、["value_enclosure"]。

这里 action_string 是 "0".."3"，转成 native int 必须检查十进制规范串，不使用动作名称猜映射。同一个 slot 在根/子节点的语义由原 graph.actions 解析，训练只拟合 native slot。

公开 key 恰为原 adapter 的 canonical JSON：
{"schema":"hepta.fit64.queried-native-slot-table.v1",
 "query_input_q24":[800 个原整数],
 "legal":[4 个原 bool]}。
完整字符串或其 key_id 只用于查找/审计，不作为神经输入。episode_id、gid、support、terminal label、风险和 teacher 值一律不进入 x。

## 2. 目标域导出

1. 重用 registry 将 selected.by_key_id 转为 canonical key→slot；它应与全部 by_choice_gid 及原 graph 的 key 绑定相同。
2. 默认模式从原 graph.roots["queried"] 的正 count T2 根开始，choice 沿 selected.by_choice_gid，service 沿所有正 count child；原两层 prefix 无 choice，因此同一目标域也是全 EP11 的 choice 可达域。只是读取目录，不调用服务或 flow。
3. 独立比对该遍历的 choice gids 与 selected.nodes 中 active=true、mass>0、kind=choice 的 gids。零质量结构节点保留审计，不产生训练/匹配行。
4. 对这些 choice 取原 query_input_q24 与 legal，按准确 key 去重，每个 key 一条目标；可达 occurrence 清单保留作证书覆盖。全表模式则取全部 choice keys。
5. 每个 key 的目标必须合法。若同 x/mask 却要求两个 slot，输出 INPUT_ACTION_CONFLICT 和两个来源；有效原 oracle 目标不应出现该矛盾。
6. Rπ 模式的所有 off-path key 保持“未施加实现约束”，不是被改为某个默认 target。最终 native 可以在这些 key 任意返回合法 slot，路径归纳仍成立。

推荐导出描述：
schema="hepta.fit64.native-table-realization-problem.v1"；
scope、target_artifact_pin、oracle_status、oracle_complete；
graph_pin、law_identity、input/selector/clock/cost identities；
target_root_error_mass、target_EP11_value_enclosure；
rows=[{canonical_public_key, x_q24, legal, target_slot, audit_choice_gids}]；
parameter_profile={Q24:2^24, columns:4, features:800, rho:[65535,65536], ...}；
clip=[-1/16,1/16]、utility_scale=64、tie_rule="any_legal_top_tie_returns_3"。

接口中的常数值可用整数或分子/分母字符串序列化；目标 value/risk 是已有证书，不进入输入特征。实际 hashes 和 rows 由被调用时的原件填充，不能用本草稿的占位符冒充实测。

## 3. 三种解题/证书路线分开记录

A. ideal_unique_affine：
对每个目标 slot a 和其他合法 b 建比较行 ((e_a−e_b)⊗(x/Q,1))。求 Aθ≥1，或产生 λ≥0、Σλ=1、A^Tλ=0 的精确有理排除证书。若 target=3，记录 forced_unique_abstain=true；其无解不排除实际 tie→3。它是连续结构诊断，不是原 native 的必要充分解算器。

B. registered_C_robust_margin：
在原 C 内用三条 clip-margin 条件。全族通用 η=805/Q，或经验证的统一误差界；未知候选不得借用旧候选较小的 ε。输出真实可行参数 witness、已核 margin lower，或 C 支持函数 dual 排除证书；有限预算停下则输出 unknown。C-margin 无解不改写成无界 affine 不可分。

C. exact_native_witness：
使用原 F64 weights/bias、原 quantized_critic 导出与 quantization_certificate；在每个目标 key 核原 reader 的 scores/ties/selected。target 3 按真实选择器接受，无需 unique3。此路线可接受 B 未覆盖的精确有效 witness。

任何自动候选生成均应固定 finite cap，保留已有可行点/证书，不以 interval midpoint 断言 exact optimum。不要求先证明 A 或 B 可行才允许验证一个具体 C witness；这些是互补路线，不是新增资格门槛。

## 4. 最终 native 验证伪代码

下面是拟实现的调用关系，不是已执行记录：

    problem = bind_saved_target(graph, adapter_output,
                                scope="target_reachable_equivalence")
    theta = proposed_F64_columns                 # 外部有界求解产生
    verify_original_C_exact(theta)               # dyadic，L2 用平方比较
    model = original_quantized_critic(theta)
    qcert = original_quantization_certificate(theta, model)
    rows = []
    for bucket in problem.rows:
        x, mask = bucket.x_q24, bucket.legal
        p = original_critic_projections(model, [x[:384], x[384:768]], work)
        q = original_critic_scores(model, p, x[768:800], work)
        top = [a for a in legal_indices(mask) if q[a] == max_legal(q, mask)]
        selected = top[0] if len(top) == 1 else 3
        rows.append(actual q, top, selected, target, exact match)

    if every target key matches:
        result.policy_equivalent_on_target_law = True
        result.root_error_mass = target.root_error_mass
        result.EP11_enclosure = target.value_enclosure
    else:
        result.policy_equivalent_on_target_law = False
        result.inherited_risk = None
        result.inherited_EP11_enclosure = None

original_* 指既有已封源码，不建立新的 exp/flow 或近似 score reader。对原 common_clock_readout.read_scores 全函数作调用时，它要求完整 320 行并检查固定计数；不能谎称用该原函数只跑了 Rπ。最小局部 verifier 可直接复用其原 critic_projections、critic_scores 和同一 tie 逻辑，对 Rπ 去重桶求原整数分数；同时把与 graph 原输入的接合及全部可达 occurrence 覆盖记入 witness。

按 240 桶最坏结构上界，局部 verifier 需要 1920 次原 head（每桶 4×2）、2,949,120 次 projection_multiplies，以及 30,720 次 control_multiplies。它没有 encoder 或 task-head 调用。注意这里是拟调用原 critic 的上界，不是本稿的实测工作；原计数器上限、整数大小及外层时间/内存预算需按实际代码保留，不能拿这几个计数替代完整资源记录。更少的 Rπ 桶按相同比例下降。

若只提供整数 coefficient witness，可先验证反量化 θ_Q∈C 及原导出 bounds，再用原量化/reader 关系；这一窄接口是充分子集，不能用其失败排除完整 F64 导出族。不要在原 quantized_critic 的二维数组 API 上猜列表兼容性；实际包装须保留原形状和经验证的导出路径。

## 5. 结果记录保持正交，不把技术完成改称策略成功

推荐结果字段：

- technical_complete、first_error、bounded_work、source/input pins。
- target_scope、target_key_count、target_reachable_choice_count、all_worlds_covered。
- oracle_status、oracle_complete、target_root_error_mass、target_value_enclosure。
- representation_route：ideal_unique_affine / registered_C_robust_margin / exact_native。
- certificate_kind：real_affine_separator / ideal_affine_dual / C_margin_witness / C_margin_dual / native_action_match / native_additive_rectangle / unresolved。
- forced_unique_abstain：准确标记 A/B 的额外条件。
- native_match：true/false/null；rows 保留 target、actual scores_q32、top、selected。
- policy_equivalent_on_target_law：仅完整 Rπ native 匹配时 true。
- inherited_risk / inherited_EP11：未匹配为 null，不能填 0。
- lift_vs_cheap：若目标值区间为 [Lπ,Uπ]，cheap 为 [LC,UC]，有效差区间为 [Lπ−UC,Uπ−LC]。
- strict_positive_lift：仅 Lπ>UC 时 true。
- positive_lift_excluded：仅 Uπ≤LC 时可断言非正；区间重叠为 unresolved。
- model_accepted / deployment_adopted：本接口不自动写成 true；动作转移证书及已有实际费用/风险/NDU 条件仍按原任务语义使用。
- actual_fit_calls、actual_native_head_calls、actual_encoder_calls、actual_flow_calls、actual_exp_calls：区分新执行与本稿的全 0。

若精确 native 匹配，则无需为了核同一有限 policy 的风险再制造新 rollout：可直接使用已验的目标图与路径等价命题。若任一新特征、source、service 时长、费用或其他状态更新改变，需显式取消“原图完全等价”前件，不能只复制原 target 的正 lift。对未来 law 或未见输入的泛化仍没有从有限匹配自动得到。

## 6. 已可作出的最小判断

已有 charged-LR seed 提供一张解析可实现的风险可行表，W=0、b0=1/64、其余0；所以“找不到任何原 readout 可实现的风险可行表”不是当前剩余 blocker。真正待决的是：同一有限图是否存在满足风险预算且优于 free cheap 的表，以及这样的改进表是否能在其 Rπ 上被当前原 native 参数族实现。前者属于有限 constrained oracle，后者由本接口处理。当前原负增益和 oracle WorkLimit 不能被分别改写为正增益或容量不可能。

本轮已完成：精确条件、可核反例、两个解析构造、目标域/证书/API/工作计数边界。未完成且未冒称完成：实际改进表、参数求解、原 reader 新执行、任何新的正 NDU 实验。

## 后续实际证据状态：等待 Root 完整读取

本节在上述作者稿完成之后追加。保留前文“改进表尚未证”的作稿时描述，不把它改成当时已经知道了实际结果。

Root 随后报告一次 risk-v2 实际 H 成功：receipt rog1a2b604f1c0-d253-3a502，digest 73b58f76c8b8d356d48e1aab40f422f5644989d915c3882eb32808d8dba3b4a8；oracle_complete=true，status=optimal_value_enclosed；2438 flow calls，小于原 4096 cap；八个原件合计 1844623 bytes。Root 已读的完整 SUMMARY 报告预算 (10,11)、strict_positive_lift_witness=true，增益区间约 0.0075488796698139045，有限表类 gap 上界为 155/1267650600228229401496703205376。

此时 Root 尚在读取其余完整 ADAPTER 等原件，未作最终接受。本作者没有重新读取这些实际原件，以上仅为 Root 报告的摘要，状态明确为 actual_evidence_pending_root_full_read。它一旦被完整接受，将关闭“该有限表类是否存在风险可行的正增益表”这一项；不会自动关闭“该具体表的 Rπ 能否由原共享 affine/native 参数实现”，也不会修改旧 candidate 的负增益或证明泛化。

下一步可直接用原 selected_policy 提取目标及 Rπ，按本接口产生原 native 动作 witness。不能把 table optimum 本身当成新 head 参数或部署结果。
