# D1 新 signed identity-feature binding 合同

实际 d1-test-attempt01 在编译时发现 Arc<[i64]> 显式迭代错误，未进入测试；修正后 d1-test-attempt02 执行9测试：1通过、8在旧 binding 构造处失败。所有原源、结果与日志保留，失败不改为PASS。

已完整读取旧 cell_action_head.rs：旧 source_input_width 固定5..256，旧 input recipe 为 witnessed-cell-sparse-activation-q24-v1，实际请求还要求非负输入。因此仅将数值solver改成4096维并不能承载signed1024-feature真实owner路径。不能假填14维，也不放宽旧binding或旧用途。

这次增加独立 CellHeadDualFeatureSpecV1 / CellHeadDualFeatureBindingV1：新 profile 与 recipe；1..4096个有符号Q24 identity-feature输入，feature_input_width必须等于真实parent head输入维数；完整 parent artifact SHA、head、cell、generation、encoder、source profile与有序action IDs全部绑定。实际每条SharedEncoder batch的input digest必须等于其完整feature值的canonical input digest，feature digest也必须与同一完整值吻合；相邻代retention仍由真实owner分别产生。不能把真正非identity encoder批次套入该profile。

该桥只证明这些现成特征经过原SharedEncoder批次及完整行承诺；不证明Qwen在这个入口生成了它们，不证明跨模型隐层对齐，不证明source profile/teacher标签真值。新context、dataset、request、strict journal、Replay与ModelUpdate沿同一新binding类型。旧Sparse ActionHead port、primal64、旧scalar1024请求和旧publication用途不升级。

更新后的10个测试增加：真实非identity SharedEncoder driver产出同样feature值但不同input digest时拒绝；错误假填14维拒绝；旧binding对1024/4096本身拒绝，旧primal对65+继续拒绝。所有signed highdim正例必须用新type，不靠变更fixture声明绕过。D2–D4仍需独立实际原owner/journal资格。
