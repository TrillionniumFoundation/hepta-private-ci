# HIA 性能目标与 typed NDU：本轮风险规划的接口边界

日期：2026-12-21。只读源码审计；无新 Actor、DP、拟合、生产切换或价格注册。

## 结论

已执行六臂实验中的 canonical 二元任务支付、CVaR95 和逐根非退化，是该研究 protocol 自行冻结的指标及门。它们没有自动成为用户原始 NDU 全局目标。HIA 的当前性能评价接口与 private-ci 的 typed NDU 规划接口是两条不同的调用链；不能把原生执行正确、文件变小或延迟降低的 receipt 解释成生产 NDU 收益。

以下结论以读取到的固定源码为范围，不声称已经枚举运行时所有用户 profile，也不声称源码存在等于生产已激活。

## HIA 原生服务实际接受什么

仓库 TrillionniumFoundation/Hepta，固定 commit `5d680b82367d77337b17fabf0f61dec6d2edb057`：

| 文件 | Git blob | 已核内容 |
|---|---|---|
| hepta/hia_agent_contract.py | c09ce639aa5ab07ebf3f5cedd7cc07085da93315 | OBJECTIVE_SCHEMA / COST_POLICY_SCHEMA |
| hepta/hia_agent_service.py | d1ae04b73590ea5cc3eddbaf0d873cfea6528226 | context 校验、实际评价、成本 ledger、adopt 门 |

OBJECTIVE_SCHEMA 的 metric 仅允许 `latency_ns` 与 `artifact_bytes`。其余字段是 required_claims、allow_unchanged、min_improvement_ratio 和可选 require_net_benefit。该 schema 没有 Hepta Neuron 的支付、CVaR、风险系数 λ 或 GPU/工具价格字段。

实际 `_hia_evaluate` 在 correctness 与完整执行之后比较 artifact 字节数或 native 时间。`_cost_ledger` 保留失败尝试，把 external_costs_complete=false 时的所有外部值转成 null；external_costs 包含 model_tokens、model_wall_ns、discovery_wall_ns，以及 expected_invocations。它明确输出 full_search_cost_complete=false、net_optimization_benefit_proved=false，adoption_wall_ns 仍未知。

`_reference_adoption_net_benefit` 遇 require_net_benefit=true 会拒绝，原因是该前缀没有建立完整模型/发现/采用/未来使用账。不能通过填零、放宽原目标或假设调用次数把此限制消失。

## private-ci 的 typed NDU 实际调用链

固定源码读取 ref `08b5ef864a92ff7b4d28a97e31783ff553efc717`：

| 文件 | Git blob |
|---|---|
| docs/readiness/NDU_SYSTEM_EXECUTION.md | 9e21bd587e229de3a0b51d11c3d6e8de81505c6b |
| docs/modules/utility.ndu/IMPLEMENTATION_MAP.json | 2d71332833870dc00537f9f67f3ae525fb9acf65 |
| codex-rs/hepta-control-plane/src/planner_ndu.rs | 9ed0897a941bed8b1a688a7733271c9644bf40f9 |
| codex-rs/hepta-ndu/src/evaluator.rs | 072b84f7abd0cd4276092b0afd24af22a49f4032 |

`NduPlanningInputV1` 接收完整 ContributionSet、UtilityProfile、EvaluationPolicyV1，以及可选 ScalarizationProfile。`evaluate_prepared_plan_with_ndu` 先检查 immutable objective、generation、policy digest、候选覆盖和实际 owner 覆盖，再调用 `evaluate_candidates_with_policy`。结果只绑定到 authority-free 的规划投影；函数本身不激活任何模型或执行业务效果。

实际 evaluator 对每候选依序执行：完整贡献与注册 axis 检查 → hard/risk/resource 可行性 → Pareto → 可选注册 scalarization。缺少目标、support、required organ、utility/risk/resource/uncertainty 值都会拒绝，不视为零。无 scalarization 且 frontier 多于一个时返回 ParetoSetRequiresSlowPath，不擅自挑一个权重最优解。风险上限来自 profile.risk_ceilings，不是写死的 CVaR95，也不是本实验的 baseline 非退化条件。

IMPLEMENTATION_MAP 把 authenticated production caller、selected writer、activation/release 等仍标为未建立；历史 read-only execution 断言还明确区分“没有找到执行 receipt”与当前资格。该文档状态不用于替代实际部署检查。本轮没有提供把 J196 任务支付和费用转换为该 immutable UtilityProfile 的实例、注册单位/归一化、真实价格、owner contribution 和完整选择链。

## 对下一风险协议的约束

下一候选使用 allowed learned 图的 canonical 实际二元支付做研究规划，输出 mean、完整 CVaR95、费用、调用、容量和模型误差余量的 Pareto 证据。CVaR 门来源固定为研究 protocol，不能改名为已实现 NDU。

双目标 oracle 中出现的 λ 是固定 hinge 约束的拉格朗日对偶斜率，由 exact 支撑点确定，不是用户偏好权重，也不是任意挑选的生产风险系数。外部价格、真实转移误差半径、未来次数没有注册时保持未知；不把模型误差的 stress 半径解释成有数据支持的置信界。

原始文件的固定链接：

- https://github.com/TrillionniumFoundation/Hepta/blob/5d680b82367d77337b17fabf0f61dec6d2edb057/hepta/hia_agent_contract.py
- https://github.com/TrillionniumFoundation/Hepta/blob/5d680b82367d77337b17fabf0f61dec6d2edb057/hepta/hia_agent_service.py
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08b5ef864a92ff7b4d28a97e31783ff553efc717/codex-rs/hepta-control-plane/src/planner_ndu.rs
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08b5ef864a92ff7b4d28a97e31783ff553efc717/codex-rs/hepta-ndu/src/evaluator.rs
