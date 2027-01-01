# Head196 保存诊断 v3：真实字段合同修复与首世界结构资格

## 状态

v3 是待 root 审阅的源和输入声明修订；真实305世界诊断尚未运行。此前 v1 失败、微型夹具失败和 v2 真实失败全部保留。当前只完成源/元数据准备与首个原世界的键、shape、类型资格。

## 已定位的失败

v2 job 1a29b2c666b-d253-6b2f durable exit1，KeyError calls，发生于 causal_diagnostics.py 的 baseline PMF 读取。I/O闭包及终末资源账正常：CPU .21325159600000002秒、wall .28396379412151873秒、4032B、RSS79920KiB，resource_pass=true，但 completed_analysis=false。

它已经实际检查父368行、候选2576行、alias368、隐藏17664 words、SSE4920项、dyadic words25024、fraction parses2844、bounded adds7861、teacher合法Q1351、terminal Q误差5888项、target舍入247项；0完整world，0Actor/隐藏或头前向/拟合/DP/PMF。没有写出完整首世界 STATE_METRICS/CAUSAL_IDENTITIES，因此未来完整诊断会重复这部分保存数值分析，必须把原成本单列，不能称零重复。

原RESULT：1714 B / b327dbe37e370d6dce8486eb1ffc504777c0b4a5db332f40b007b6d7538e3a42。原FAILED：304 B / aa9e3a0c6c874cad4fe59963989ea4d717a9f32ceafd5cf18f8aa1151ee6f5b0。原TERMINAL：398 B / cc26a0417db45746ddc6056a4cf6069a34d00227f0532536de7619024b3fa0c1。

## 原 producer 的字段对应

本目录 source_references/baseline_six_arm_evaluate.py 是原六臂 producer，12671 B / 07ac1c04718b0c4fca7eda23dd7c4d34891b1b163103a6ebb0d36787e2ff7d97；原开发和确认目录中的该文件原字相同。source_references/head196_evaluate_heads.py 是已完成196事件 producer，12717 B / feefc17d2e1981529295dc504136404e6d54ccf675151b1419d2172005b7e617。两者只作为源证据保存，没有导入或执行。

| 诊断读取 | 原 producer 保存的位置/类型 | v3合同 |
|---|---|---|
| baseline E6/R3价值 | LEGACY/CANONICAL_VALUES.values_exact，n个字符串 | 保持 |
| baseline占用 | COMPLETE_PMF.occupancy_exact，n个字符串 | 保持 |
| baseline calls | 原SUMMARY.laws[law][base].calls.exact | 修正到此位置，PMF从未承诺calls |
| candidate占用/首命中 | 新COMPLETE_PMF.occupancy_exact/firsthit_exact | 保持；不重算首命中分布 |
| candidate价值 | 新LEGACY/CANONICAL_VALUES.values_exact | 保持 |
| own-C regret | C_REGRET.summary 的total/terminal/continuation.exact | 保持；不运行teacher或maxDP |
| candidate风险/费用 | 新SUMMARY.laws[law][arm] 的cvar95、cvar95_difference、calls、continuation、task_fees、call_delta、task_fee_delta | 保持 |
| 价格符号证书 | 原evaluation RESULT.aggregate.all.arms.direct_joint196.laws[law] 下legacy.e6.mean_root_gain与cost.mean_call_delta.e6 | 保持；不重新计算跨世界均值 |
| 状态及末层输入/输出 | 原world masks、C_OPTIMAL、H48、forward50、OUT0_4、TARGET4、TAIL8和ACTIONS | 原状态算法不变 |

原196 producer本来就从cached_summary读取baseline calls，并验证它等于sum(saved occupancy)。我的诊断把新candidate PMF的额外字段错误套到旧baseline PMF，是读取合同错误。

## 最小修订

仅 causal_diagnostics.py 的 analyze_case 改动：读出声明的 baseline_summary、核case_id与states元数据，再从其 laws/law/base/calls/exact 读取旧值。baseline占用求和与该值的精确恒等式保持。其余函数AST不变；bounded_arithmetic.py、diagnose.py、pinned_io.py、state_diagnostics.py四模块逐字不变。

输入manifest只新增每case的baseline_summary引用及对应305个原档案CAS pin。所有原引用、原case、参数、已曝光范围、世界顺序、305/134211轴、数学目标、精确恒等式、容差、操作界和资源界未变。新增的是同一个152472944B归档中已经由旧评价读取过的原SUMMARY，不是新数据或候选输入。

## 精确审阅pins

- PROTOCOL_V3_DRAFT.json：5310 B / a873752500e948d3cda7a41556ce746d19787616a1fce7177b65f967c6ab1eae。
- INPUT_MANIFEST_V3.json：6128785 B / bd1af650be939e7929250246099856100105bdcaceadbd7755597180f00b5d52。
- causal_diagnostics.py：9094 B / 78e935531d16fea13aad604f1a8c60154fc8bd82cdd23f9565b8c6e851b1f0b2。
- SCHEMA_REVISION_DIFF.json：40833 B / 02a28c022bc5cbdd4d74f56453113fd71ce310b5eb1461b035150c01323b35cd。

源/元数据准备job 1a29b2fad5d-d253-6b69 durable exit0，CPU .285540582秒/wall .3304370518308133秒；只检查旧源和archive元数据，不读取科学数组或导入科学模块。

## 一次首世界结构资格

qualify_structure_v3.py：7846 B / 848b8a8c7b15c50bccbc8443519f382f8008d8a577caab3e356c486f5922864b。唯一 job 1a29b311f54-d253-6b7d durable exit0，stdout321B、stderr0，post-fsync/readback CPU .15851379799999998秒、wall .16443034610711038秒、RSS70664KiB。

它只读取原 development_000 / old33_00_old_00 的91项保存资产（含原全局身份/结果元数据），检查所有使用字段的键、原始类型、数组shape、F64文件字节长度及内容SHA；新增calls引用是 evaluation_inputs/01506。没有Fraction数值转换、F64 unpack、SSE、argmax、teacher验证、首命中恒等式、DP、PMF、拟合或模型调用。

真实结构显示四份baseline PMF键均只有bucket_entries/cvar95/firsthit_exact/mean/occupancy_exact/path_edges/payoff，而新candidate PMF另有calls/continuation/task_fees。baseline与新candidate SUMMARY两套字段均完成独立结构检查。此资格覆盖首世界，不声称全部305的数值身份已经通过。

结构RESULT：16852 B / f6c362bb73eb74502a42b875a976633b26c8496fd3d9e647e5f8e750d8d8dc4f，位置structure_qualification_v3/RESULT.json。完整请求、launch、终态与stdout/stderr保存H_JOB_RECEIPTS_V3.json。

## 待审执行

拟定唯一key wsp0b80-head196-saved-causal-diagnosis-reviewed-once-v3，输出 /home/qian-qi/wsp0b80-head196-saved-causal-diagnosis-v3/output，PREPARED_LAUNCH_AND_ROUTE.json尚未调用。保持ROG隔离CPU和300/310 CPU、360/400 wall、512MiB、128MiB写前总帽。正式Colab private profile每文件4MiB/总8MiB仍不能接收原152MB归档和6MBmanifest；不绕过profile或借旧UNKNOWN。

需root审阅上述精确协议后才可执行。任何数值身份或资源失败继续原样保留，不自动换key重跑，不因结果修改门槛。原七权重的质量拒绝始终有效。
