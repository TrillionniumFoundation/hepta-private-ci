# 真实输入映射、原生接口与剩余缺口

## 1. 这份接口不提供默认实验

`admit_context(plan_pin, plan_raw, raw_by_role, provenance, meter, journal)` 是未来的唯一宿主输入入口。计划本身和每个输入都有完整 size/SHA，role集合必须完全相等。代码没有扫描目录、猜测最新模型、从结果选择世界、获取账户或发起云作业的功能。

`ProvenancePort`、`NativeEndpointPort`、`PointGatePort` 是待接入实际消费者的接口，不是任意传入一个 `accepted=true` 即可完成的资格。Pin校验只证明字节相同；原始来源、完整覆盖、同一模型及已执行资格仍须由这些消费者解析原回执并交叉绑定。当前不存在默认成功实现，也没有完整运行请求。

## 2. 输入字段与现有原件

| 计划字段/角色 | 对应真实原件 | 已实现的解析或检查 | 仍需绑定的来源 |
|---|---|---|---|
| `parent_checkpoint_role` | 原 support≤1 共同父 `563ac58c…` 完整 `.model.json.gz` | 原 `joint-policy-v1`、4324字投影、全部有限、Q坐标原F32图像 | 原 family-analysis 实际 RESULT/源/输入/父checkpoint完整SHA |
| `reference_checkpoint_role` | 冻结的完整 R3 或其他事前声明参考模型 | 完整4324个参数距离；不只147字 | 本次目标究竟采用哪一完整原件，不能由旧最小距离字段反推 |
| `family_results_role` | `ALL_147_F32_FAMILY_RESULTS.json`，120494B，5ee65e47f1c4182ad38052b3bec9ced1601a1e4d0a9cf8aab0ac37b48c0356ce | 147个coordinate身份、事前所选非空连续rank段、端点word | 不是重新计算95族，也不把全部147项当本次已分析 |
| `family_cover_role` | 原 support≤1 完整实际 RESULT、源、原46686/球/外盒证明闭包 | 交独立来源消费者核对；不信元数据布尔值 | 要证明整个rank段而非只有e6点通过 |
| `worlds[*].raw_world_role` | 每case保存的完整 `WORLD_RAW.json.gz` | 原五键、两law、全部state/mask、原b98f准备 | 每world完整输入包、case/parent law的原身份 |
| `worlds[*].head_input_roles` | `candidate_H48.f64le`、`candidate_FORWARD.f64le`、原masks、完整row identity | 384/400 byte行长；固定STOP/Call/Put；所有状态 | 原同次predict的H48/forward绑定、body/core未变、完整轴，无新H计算 |
| `observation_identity_role` | `H48_IDENTITY.json`、原case summary/actual terminal | 外部来源消费者解析 | 同次观察，不把另一个profile或相近向量拼接 |
| `floor_role` | 原完整 exact values、delta/R3值来源的固定导出 | 新 schema `hepta-bound-value-floors-v1`；索引唯一、值为有理字符串 | **适配尚缺**：需从原values/deltas导出并固定全部保护项；当前未生成任何新floor |
| `uniform_numeric_domain_role` | 原ELF/profile/数值定理及当前全部H/参数域验证 | 必需输入、交来源消费者；不能仅用端点finite | 全族全部中间有限、RNE/FTZ/DAZ/异常屏蔽、固定竞争分数/首合法语义 |
| `native_implementation_role` | 已保存42664B ELF a9198b3b9a10478897af5bdf5d51de48dab1a6f176da563efef495fd65d0e49d | 新字节codec保持原头/请求/输出布局 | 新通用runner尚缺；原iid17 runner只有2标签、425行，不直接扩大 |
| `ndu_hard_gate_contract_role` | 当前NDU profile、policy、器官全集、objective/generation/axis与归一化manifest | 强制四组NDU门加入点验收 | **适配尚缺**：全部真实器官贡献和候选依赖字段，不能用value平均数替代 |
| `value_core_role` | b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314 | 必须原字；调用 `prepare_law/_row` | 当前preload/进程封套尚未冻结 |

本包只读取了 family56 已保存对象的键结构，用于确定上述字段接口；没有重新遍历95族求区间，也没有读新H或新V进行值计算。模型、世界、floor与NDU的完整未来数据闭包尚未在此包冻结。

## 3. 计划 schema 的必需字段

未来 JSON计划使用 `schema="hepta-interval-value-plan-source-v1"`、`mode="research_exact_value_l2"`、`parameter_scope="Q147_one_coordinate"`。除表中角色外必须有：

- `context_digest`：由来源消费者重算的完整上下文身份，覆盖有序world列表、全部law、父模型、族子集、数值/owner/profile和计划目标。用户提供的字符串本身不产生资格。
- `artifacts`：每项 `{role,bytes,sha256}`，完整且不重复。
- `selected_coordinates`：事前声明的非空、不重复、0至146列表，顺序也被冻结。
- `worlds`：每项固定 `world_id/raw_world_role/observation_identity_role/head_input_roles`，完整world identity另由原输入消费者核对。
- `required_point_hard_gates`：至少原46686、完整196R4、原box、完整checkpoint，以及下节四组NDU硬门；可另加事前声明的真实Actor/profile/value门。
- `objective`：固定的 expression、完整reference SHA、`lambda_exact`、secondary与search_mode；这里只支持研究有理目标。
- `limits`：全部操作名cap、Fraction位数、中间位数、单件/总输入/输出、world和state上限，以及未来process封套的独立CPU/wall/AS/文件条件。

这只是接口定义，**不是已经填完的冻结计划**。缺少role或cap会拒绝，不能在运行中补默认值。无需创建一个包含假SHA或假values的“示例实验”。

## 4. 当前 NDU 的真实边界

本次字段映射依据 `hepta-private-ci@7e6060e2290d126527565933ba74a50836990ed0` 中 `codex-rs/hepta-ndu/src/model.rs`、`evaluator.rs`、`scoring.rs`、`fixed.rs` 和 `recursive.rs` 的完整保存源码。对应SHA在 `CURRENT_NDU_SOURCE_PINS.json`。

| 原结构/函数 | 适配必须保留的内容 | 本规划源码中的接点 |
|---|---|---|
| `UtilityContribution`、`ContributionSet`、`validate_contribution_envelope` | candidate/organ、objective_digest、generation、feasibility、utility/risk/resource/uncertainty、support_digest与完整贡献顺序 | `ndu_contribution_envelope_objective_generation`；不能省掉未变化器官 |
| `RequiredOrganSet`、`validate_required_organs` | 每候选全部所需器官、重复/缺失判定 | `ndu_complete_required_organs` |
| `UtilityProfile`、`EvaluationPolicyV1`、`validate_profile/validate_evaluation_policy` | registry/normalization、轴方向、全四类聚合规则、Pareto tolerance、required organs、风险和资源ceiling | `ndu_complete_axes_policy_normalization` |
| `FeasibilityPosture`、`exceeds_any/finalize_candidate` | HardConstraintViolation；risk/resource大于ceiling才失败，等于ceiling可过；checked数值域 | `ndu_hard_feasibility_risk_resource` |
| `pareto_frontier/dominates` | 完整效用轴和规定tolerance；不是只比较一个新均值 | 只由未来 `RegisteredNduPort` 调用原实现 |
| `score_frontier`、`ScalarizationProfile` | 可选、仅frontier>1；非负Q32权重、完整轴、sum1和checked乘加 | 当前不实现、不返回伪Q32 score |
| `NduEvaluationReceiptV2` | base evaluation、policy digest、v2 digest、advisory/abstain与slow-path | 当前不存在实际回执，不能凭研究argmax发部署建议 |

`normalize_axis_values` 的排序/去重不等于数值归一化；normalization manifest必须另绑。`canonical_scalarization_digest` 也不等于已检查权重sum1。常策略不固定资源、候选代际、完整器官结构、uncertainty或其他成本；这些量必须由适配器逐点核，或者先给整段不变/有界证明。

当前PointGatePort只为通过这些真实硬门的点更新研究incumbent。研究F不是当前NDU scalarization的替身。若未来采用当前Q32目标，要把整数舍入和checked overflow上界接入剪枝；不可把实数上界与已舍入整数直接比较。

## 5. 原生请求必须怎样绑定

`native_wire_contract.header` 保留当前布局：magic `HQ64HD01`、version1、n、rowbytes424、Q147、8-byte字、first与total；五个32-byte commitment；generation、profile1和原零保留域。每个chunk的trusted header要从已验证的上下文构造，不能从未验证request照抄。

`make_request` 的 Q147 必须从**实际完整gzip读回后的4324字投影**抽出；不能用独立修改的Q数组冒充已保存模型。完整gzip必须单独create-only保存、全字读回，再证明除了 `4128+j` 之外的4323个参数字与原父相同；把变更字恢复后，完整JSON规范化对象也须与父相同。这里既保留非网络字段，也保留B49和另两continuation行。

每个world的row manifest绑定完整H48、原forward50、原world、同次观察identity、顺序以及实际424N payload SHA。row commitment指向这个完整manifest。body/profile、owner、problem和generation均要由当前所有者合同验证。不能只以工件名字相同作绑定。

实际通用runner必须沿原qualification方式保留输入/expected/output全部前后字、canaries、原生status、fenv前后/恢复、ELF/解释器/libm身份和每次原tool终态。新bytecodec解析不是这些运行条件的替代。原生拒绝、异常或未知效果不触发自动重试。

## 6. 保护值、incumbent与外部参考

floor导出需要精确值的原始来源链，而不是从当前端点动作推断一个有利floor。R3根floor和全状态floor是不同集合，plan必须明确。两law的所有指定项分别判断；平均值不能抹去单项失败。

当前实现的incumbent最初为空，之后只能由本域内常策略单元的已接受代表产生。没有外部seed注入接口，因此不会把旧939b/e6/R3域外点混为已找到的本域最优。外部参考可给一个固定严格提升阈值；相关剪枝结果单独命名，完整coverage也不自动变成域内argmax。

原46686及参数域证明覆盖全部原族；实际point仍完整复验这些门。它们通过不代表所有NDU/真实Actor门通过。native cell代表在真实Actor门失败时，该cell保留未决，不重新选一个点“试到过”。以后若要增加这一能力，必须先冻结另一个完整可行子集或均匀门证明。

## 7. 资源、加载与持久化

`EvidenceJournal` 只把已有 `value_io.Evidence.event/json` 适配成类型化接口；前者每条事件同步、后者完整读回。没有静默回退到print或临时内存。运行时仍须固定新输出root、原始字节/manifest、失败前缀、outer process终态、Library完整留存和最后owner检查。

六个新模块尚未 import，更未执行。未来wrapper需要真实origin的已核源字加载和完整允许读取集合，不依赖未绑定pyc。旧18/6/2不重跑、不追认。当前包只有AST语法检查，没有将旧异常路径或新的任意fixture称为通过。

图/缓存/输出大小随所选family与world数量变化。每个endpoint查询实际覆盖所有声明状态，可能比一个closure实验更贵。normal Colab private输入/资源cap不能因本算法需要更多而自动扩大；没有本次完整输入字节账和封套前，不能选择云场地或宣称可装入现行profile。

## 8. 当前完成度

已落实的是输入解析、Q-only约束、完整parameter距离、当前ABI字节映射、原DAG算子的exact min/max、正确父图增量、确定性搜索/择同/覆盖/未知处理。

未落实的是一般原生执行消费者、完整来源/owner验证器、当前全部NDU器官桥、精确floor导出、新运行封套与任何新实际资格。源码中的四个Port不会因为已有某个小实验通过而自动完成。本包可供逐源审阅和下一轮有限实现，没有新增科学结论。
