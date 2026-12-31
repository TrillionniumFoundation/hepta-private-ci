# 待审阅：MIB1 nested rebind 固定有限资格准备

这是仅准备的独立包。未导入/调用候选、独立参考或监督器，未生成 first_run_v1。原候选 9510 B 与原 MIB1 4387 B 逐字不变；原 7700 B 验收设计、完整证明与 consumer 提交边界保留。

建议审阅顺序：

1. PROPOSED_ACCEPTANCE_PLAN_V1R1_ZH.md 与 ACCEPTANCE_PLAN_FROM_V1.diff：新增 P08 长历史合法正例；R11/R12 使用非全域 h 旧盒；K00/R40 链式收窄与 stale 记录；S00 非真实性反例；完整计数与资源。
2. QUALIFICATION_INPUTS_V1.json、EXACT_CALL_LEDGER_V1.json 与两个原始 prefix 文件。它们由 metadata-only 脚本写成，没有调用候选来挑选预期。
3. qualify_nested_rebind_v1.py：构造阶段顺序、逐原始记录 fsync、代码对象 profile 计数、全部候选输出先封存，再导入参考。
4. independent_rebind_reference_v1.py：独立两状态 Fraction 质量更新，共 21 步；手工 32B 布局；解析 all-model 前提；S00 真值反例；四条短续接的双 baseline 风险。
5. run_rebind_qualification_supervised_v1.py 与 SUPERVISOR_FROM_LABELED_V1.diff；owned_children_v3.py 保持原 caf326e 全文。原单 CPU、child512MiB/30–35CPU/45wall、parent60wall、file1MiB/total4MiB 都保留。
6. RUN_PLAN_V1.json、EXECUTION_ARGUMENTS_V1.json、FROZEN_MANIFEST_V1.json、METADATA_FREEZE_REVIEW_V1.json。执行参数只是待批准材料，不是已执行回执。

预期而未观察的工作量为：52 值记录＋16 后继比较记录，33 次 rebind 入口（11 接受、22 入口拒绝），另 19 构造拒绝；175 次原 MIB1 构造、135 loads、43 dumps、32 step、64 ratio。P08 的 65536 字节历史按 p=1/2 的解析包含前提直接构造，0 长轨迹 step。全包 0 普通 consumer、0 外部标签取得、0 旧面板重跑。

所有实际输出若未来获准，必须放独占 first_run_v1；非零/未知保持原事实，不按改名或预算调整自动重试。完整原件须先保存，再做解释；任何通过也不升级外部真实性、参数校准或普通 Owner/共识资格。

