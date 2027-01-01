# 去中心化轨迹学习与 Cell Circuit：当前 V11

[当前中文审计](Hepta_Decentralized_Learning_Audit_20261231_ZH.md)和[R2机器状态](R2/CURRENT_STATUS.json)区分实际执行、条件证明、静审候选和未闭合目标。当前完整Hepta清单固定a968（42,428个blob），Chain main固定660e56dd；不声称每行已审、全仓CI通过或全部blocker闭合。

## 新增可复核结果

- [内部算子九组实际执行](R2/operator_rank_one_edit/ACTUAL_READOUT_ZH.md)：330断言，独立/联合更新耦合与惩罚坐标边界；原清单身份更正保留。
- [Markov七组实际执行](R2/markov_rank_one_candidate001/ACTUAL_READOUT_ZH.md)：2,109断言，平稳与固定持有时间扩展；一次执行、0重跑。
- [原物理reset推导](R2/physical_reset_bridge/RESET_PARAMETER_BRIDGE_ZH.md)：真实端点resolvent差，保留共同域、固定时间和随机reset合同边界。
- [完整目录与差异](R2/latest_a968/README_ZH.md)：全部6,853个tree身份重算一致；7600→a968产品Rust整树未变。
- [最新HCSN](R2/latest_a968/MAIN_A968_HCSN_AUDIT_ZH.md)与[NDU/Cell复核](R2/latest_a968/NDU_CELL_REVIEW_ZH.md)：原件读取，不把并发上游结果重计新执行。
- [生命周期](R2/memory_lifecycle/LIFECYCLE_REVIEW_ZH.md)、[Q12候选](R2/memory_profile_001/FULL_SOURCE_REVIEW.json)：新原生资格仍待取得。
- [CI并发修复](R2/architecture_lane_concurrency_002/CURRENT_PUBLISHED_STATUS.json)：PR8906已正常推2641e0f，required原逻辑不变，远端仍queued。
- [并行R3](R3/AUDIT_REPORT_ZH.md)：原callback与Chain诊断保留，未重写并行成果。

## 原始历史

前序完整README与各阶段索引保留在[91af880固定版本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/91af880cfe880292e73ef0c508ea3019c29456b7/research/decentralized_cell_learning_20261231_ed6d/README.md)。所有旧源码、实验、失败与资格文件保持原路径；这里整理当前入口，没有删除原件或重跑科学。根AUDIT_STATE是初始历史截面，当前状态请读R2/CURRENT_STATUS。
