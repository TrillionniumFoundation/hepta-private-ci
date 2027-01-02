# HCSN 采用与重复评估：固定源审计

基底：47054355a2590f50ec247c13a787afa886d7c58c。
状态：只读源码及保存结果；0 新模型/测试/CI，0 ref 变更。

## 已有机制与具体接缝

Python tools/hcsn/leased_stem_20261230/owner.py 的 adopt 原子核 epoch、parent、有限损失、改善与保留误差，但 Evaluation 只有五个标量/文本字段。independent_cases 是调用方声明；没有 case/window 暴露历史、跨代风险或费用回执。事务回滚不能撤销实际计算。旧 lease 与新 active 的状态合同不因评估通过而消失。

Rust codex-rs/hepta-intelligence-eval 已经具有以下机制，应直接复用：
- closure.rs：FinalHoldoutRegistry 同 digest 或 window 不得给另一个 plan；完全同 plan 可 IdempotentReplay。
- holdout_journal.rs/fenced_holdout.rs：完整 replay、expected head、CAS 后发布；stale/unknown 拒绝或 poison。
- risk_budget.rs：BudgetedFinalHoldoutCasStoreV1 在原 CAS 上累计 family_alpha_ppm，并拒绝无变化 CAS 的再次 provider release。
- product_runner.rs：先消费、再释放，核 cohort，再运行原 temporal/OPE estimator，按冻结指标映射生成区间，经签名和持久 sink 形成 sealed qualification。
- artifact_product_runner.rs：实际借用 bytes/generation/runtime/adapter 绑定冻结 estimand；真正执行、数据权限、资源预算仍属 host adapter。
- metric_roles.rs：主目标优越性、非劣、绝对约束。
裸 IdempotentReplay 不等于 exactly-once inference；artifact provider 明确可能再次执行，应使用已有 budgeted CAS。

PRODUCTION_CONTRACT.md 区分 evaluated_shadow 消费 sealed ProductQualificationReceipt，和 Agentd 对调用方 bundle 直接走 signed V2。签名认证断言，不等于重新计算数据或证明独立性。原 self_evolution_selection.rs 还核真实 ledger membership、长期窗口与 actor，最后仍不授予模型或设备权限。

## 旧数据与范围

| 原件 | 已保存结果 | 边界 |
| --- | --- | --- |
| leased JOINT_RESULTS.json | 180条：阈值106、精确记忆180；强有限状态基线也是180 | 同族，旧公开数据 |
| mixture_state_transport_v1 | 17 steps、41 checks、14 readout products；4 probes loss 0.0000152587890625到0 | 规定的+1/1024观察头目标，不是四个独立任务 |
| theta RESULTS.local.json | 14 proposals；40 train/257 validation；一次1024 holdout；SSE 0.007055299586773188到2.0818442636662355e-11 | 已知标量函数，未激活模型 |
| temporal_v2_credit_r2 | 16 histories/78 τ；33改善、26恶化、19相同 | 固定前缀；owner_adoption=0 |
| durable_state_v1 | 17 cases、8并发children、3 crash children | 实际模型调用0 |
| workflow_compute_v1 | 7 tests；forward19、point5；预留35，退款0 | 预留不等于实测；最终格式后字节未重测 |
| time_uniform_confidence_actual_v1 | 8 Rust tests通过，原collector失败后只读补收 | 有限整数实现，无自然校准 |

这些都已公开，只能用于开发/回归或核原结果，不能重新叫 fresh。Leased 前四类 panel 曾影响最终修订；mixture target 从parent及规定转移定义，不是环境未知真值。

## 下一实现合同

只做 HCSN provider/coordinator 薄接线，复用原模型、holdout、资源 owner。
读取真实模型/actor/receipt API，选择能实际调用的 HCSN/Pair/Program，不以全mock替代模型。
先冻结字节、generation/runtime/adapter、objective、开发证据、评估族、费用单位与强基线。
先预扣资源，再消费holdout；成功后provider才执行双方。失败无退款、已揭示不得变回未用。
原ProductRunner给区间，原actor/selector决定资格，最后模型owner核identity/epoch/lease。
若评估已消费但最终active CAS失败，保留费用与证据；只重核发布，不重新揭示或计算。
不能宣称跨库exactly-once、旧pending自动迁移、真实长期观察或开放自主RSI。

净收益包含所有选权、双方评估、失败和重放。单位不能统一时保留多指标约束。
paired二元成功D的固定条件律TV半径r给mean(D)-2r下界；在B/Δc/K/C已预定的合同下可要求 K*(B*(mean(D)-2r)-Δc)-C>0。
四probe SSE不是成功率，参数数目不是费用。已有adaptive_sampling_calibration_v2和time-uniform整数核可复用，但固定条件律与结果前可预测选行仍是外部前提。

新资格先冻结：真实模型计数、重复holdout/plan、预算耗尽、失败无退款、错artifact/epoch、最终CAS失败不重评。
本文件不表示新候选已实现或执行，也不转授旧资格。

所有路径及数字均绑定上述固定Git提交：
https://github.com/TrillionniumFoundation/hepta-private-ci/tree/47054355a2590f50ec247c13a787afa886d7c58c
