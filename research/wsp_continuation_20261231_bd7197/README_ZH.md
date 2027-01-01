# Hepta WSP：实际权重、全局目标与HIA实现

当前完整结论见 [WSP_CONTINUATION_REPORT_ZH.md](WSP_CONTINUATION_REPORT_ZH.md)。该报告同时给出真实结果、失败、数学前提和剩余阻塞。生产采用为0，所有目标尚未闭合。

## 当前结果

- 真实HCSN重建checkpoint完成10臂直接编辑/Adam/bias-only/随机对照。direct 10%的测试MSE比parent低66.888%，仍未胜静音；全部10个候选未通过静音门。
- 两份联合posterior字段通过原354行约束；完整1536行新seed面板的12门中10门通过，两个high-hazard门失败。
- 六个F32字改变的解析控制局部改善high-hazard，同时保留其他场景退化；未采用。
- 原生Q16价值核和96字条件编辑/恢复核已执行。新联合字段的native shadow、正式owner及崩溃恢复仍未完成。
- Pocket4已完成权重身份与全量有限值扫描；计划170次完整父子forward，实际0。
- 新推导覆盖表示alias、Continuation Q残差、递归/终值目标差异，以及全局NDU的两辅助标量规划。实际可行权重编译和质量资格独立。

## 复核入口

- [原始重建协议](PROTOCOL_ZH.md)；[实际结果](actual/RESULT.json)；[消融图](actual/HCSN_Decoder_Ablation_20261231.png)。
- [完整保存面板](fresh_validation_resume_v2/)；[原字恢复清单](RECOVERY_AND_MATH_APPEND.v1.json)。
- [新增数学](new_math_supplements/)；[全局NDU规划](global_ndu_planning_v1/)。
- [最新证据状态](CURRENT_EVIDENCE_STATUS.json)；[完整文件清单](ARTIFACT_MANIFEST.json)。
- [v5实际执行](saved_numeric_audit_v5_execution/)与[独立复核](saved_numeric_audit_v5_review/)：数值验证完成；严格封装因4次拒读失败，关键原文及完整归档已恢复，原失败不改写。[完整归档补充独审](saved_numeric_audit_v5_archive_review/)通过新的来源前提；[草稿快照](saved_numeric_audit_v5_draft/)保留原阶段身份。
- [Runtime PR #764](https://github.com/TrillionniumFoundation/hepta-runtime/pull/764)；[Pocket4 PR #548](https://github.com/TrillionniumFoundation/heptatrader/pull/548)。

v4保存数据审核的真实成功外层终态已保留，原完整结果包在临时目录丢失后尚未恢复。完整面板及原源码已按哈希恢复；新的审核必须取得自己的执行证据，不能重建丢失报告冒充原件。

原阶段报告可从 [d371643的README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d371643423998fd9af535b2d93c2138e2346c016/research/wsp_continuation_20261231_bd7197/README_ZH.md) 阅读；它是历史阶段状态。冻结的科学输入、源码、原结果和失败保持原字，追加稿不重写历史执行。

未创建周期续研任务，没有完成连续20小时研究的声明。执行宿主经历断连后已再次恢复，v5完整归档的独立原字审核通过；最后一次HeptaRuntime连接复核仍失败，完整目标保持开放。

## 后续追加

- [完整策略矩库](global_ndu_planning_v1/moment_bank/)：解析构造(d,f)，直接比较全局NDU；有限合法树和真实核等前提保留。
- [ReLU构造与仿射head下界](global_ndu_planning_v1/relu_compilation/)及[独立复核](global_ndu_planning_v1/POLICY_MOMENT_AND_RELU_ROOT_REVIEW.json)。
- [实际纯导入夹具](guard_fixture_validation_v1/)：默认加载4次pyc拒读、仅源加载0次、输出一致；不恢复旧v5未知路径，不重写其失败。
- [当时CI回退路径核查](ci_route_audit_v1/)和[未执行加载器初稿](guard_loader_draft_v1/)为各自阶段原文。夹具的实际结果在上方独立目录。

Library报告已更新第2版，对应c364cbc快照；本追加的新数学与导入夹具以本分支文件为准。

## 最新固定主干与执行状态

[完整更新报告](WSP_CONTINUATION_REPORT_ZH.md)已纳入[4a5867主干增量](read_only_main_increment_v1/MAIN_INCREMENT_REVIEW_ZH.md)及[方法增量](read_only_main_increment_v1/WSP_NEW_RESEARCH_INCREMENT_ZH.md)。当前native v3r2完成19源/18输入最终独审，但宿主在root派发前离线；新native/head实际仍0。旧v5失败、两个high-hazard门和Pocket4完整forward缺口均保留。后续结果只按真实外部终态追加。
