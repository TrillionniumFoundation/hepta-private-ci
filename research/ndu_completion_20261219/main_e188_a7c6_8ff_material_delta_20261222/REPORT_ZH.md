# 固定 e188 映射、PR base a7c6 与实际 main 8ff 的限定差量审计

## 结论

实际 main 新增了**经验 outcome/successor 联合律、固定正风险 entropic backup 和完整候选表**三个已导出的 Rust 原语。这是可复用的接口增量，不能继续笼统写“main 没有联合律原语”。它们仍不构成一般递归 NDU、可训练 critic 的全域误差界、普通 Agentd 的真实 owner 装配，或自然四模态生成训练闭环。

同时，原函数映射绑定的 e188 是合并检验提交，包含研究分支代码；PR 返回的 a7c6 是更早祖先。直接比较两棵树时看到文件缺失，不能写成 main 删掉了已经合入的功能。本审阅固定这三个对象，不以移动分支名称替代来源。

## 1. 对象、祖先关系与覆盖

| 对象 | 完整 commit | 含义 |
|---|---|---|
| 原映射 | e188958e6638321b17688c3ebb94f00f0c862fc9 | 两父合并检验快照；父为 17568f4011b1947a3731dbc764689244b6ef0ac5 和 64a549e870526c4ee5cad937ce6beb2349357e2a |
| PR 返回 base | a7c6c37848ffaddba8f4addd808c4a97945b3975 | PR 8660 元数据的 base_sha，不是本轮直接 main ref |
| 直接 main ref | 8ff72549f6972c29fa4466e1b77be918ad353b83 | 本轮直接读取 refs/heads/main 后固定的对象 |

Git 比较显示：a7c6 是 e188 的祖先，反向比较 behind 1315；a7c6→8ff 是 ahead 658。e188 与 8ff 已分叉，共同祖先为 17568f4011b1947a3731dbc764689244b6ef0ac5；main 一侧有 10 个提交，e188 一侧有 667 个。main 一侧的完整 62 路径增量只有两个前缀：hepta-bellman-operator 的 10 文件，以及 experiments/multimodal_output_portfolio/native_joint_20261223 的 52 文件。[祖先比较][cmp]

三棵根树各 56 项；e188 与 8ff 有 50 个根项的 path/mode/type/SHA 相同。对发生变化的相关子树作定点读取，不把这些对象计数称为语义覆盖率。a7c6→8ff 的 Git 比较返回文件清单达到 300 项上限，故未将它当作完整 658 提交文件审计；本轮采用树身份和共同祖先后的 62 路径界定实质新内容。

主体差量审阅取得 25 个固定文件版本，全部重算 Git blob 一致。其中 13 件全文读取；另 12 件按完整 unified delta 及上下文审阅。另回读原映射的已发布链接。28 个选定子树 API 均未截断，三棵根树也未截断。没有重新运行 Rust/Python 科学、原测试、云任务、数组计算或模型，也没有合并、rebase 或修改原源码。

## 2. 原函数映射的精确继承范围

| 原映射部分 | 实际 main 身份 | 本轮结论 |
|---|---|---|
| recursive.rs / evaluate_recursive_utility | blob e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d，完整 5219 B 与 e188 相同 | 原有限路径、Q32 递推和 authority-free 范围未改变 |
| shadow_system2.rs / suggest_ndu_shadow_v1 | blob 745b6943c1b649d05848df60306d61fcf1aff540，完整 14096 B 相同 | 建议/身份绑定没有变成 critic 误差或执行授权 |
| evaluator.rs / aggregate_values | 整文件由 e410699b… 变为 072b84f7…；目标函数 1333 B 逐字相同 | Sum/Maximum/Minimum/RequireEqual 仍是原轴聚合；不等同光滑隐式 NDU aggregator |
| 原六个研究 Python 映射 | 属于 research/ndu_completion_20261219 | 该研究分支目录不在本次 main 树中；仍须引用 e188 或实际发布的研究提交，不能称 current-main 实现 |

evaluator 整文件差异是 e188 所含的聚合前逐观测 risk/resource/uncertainty 非负拒绝段在 main 中不存在。此处保留这个功能差别；它没有改变 aggregate_values 的数学形式，也不是这 10 个 main 新提交造成的删除。[当前 evaluator][eval] [原 evaluator][oldeval]

同理，e188 所含的 evaluation-provider、invocation-worker、freshness 等文件与若干生成 completion/execution 接线不在本次 main 树中。这个比较不能替代先前研究分支各自的实际验证，也不能把它们的验证结果迁移为 main 已部署。原映射的完整来源仍见固定来源表。[原映射][mapping]

## 3. 真实新增的联合律接口

| 代码 | 已实现的限定能力 | 保持开放的边界 |
|---|---|---|
| joint_world_model.rs | 按同一 next_state 与精确 Q32 outcome 合并原样本；精确概率为 count/sample_count；独立导出 largest-remainder Q32 观察量；最多 16384 样本、每 state/action 1024 atoms；未知 pair 拒绝 | 只保存现有字段，不造 duration、innovation、reset；身份不证明观测真实性；预测仍 synthetic/DENY_ALL |
| joint_entropic.rs | 冻结正 eta、净 reward 合同与完整 continuation；直接消费不可变联合模型，计算固定 eta 的 −log E exp[−eta(reward+continuation)]/eta；缺 continuation、非有限值和正质量下溢拒绝 | 冻结律下的 payoff sensitivity 可用；不是 law-changing/encoder 全梯度。numerical_error_bound 与 population_error_bound 均 None |
| joint_action_table.rs | 1..64 个唯一动作按原顺序完整估值；先预检 3×Σatoms 整表结构预算；任一项失败不返回部分表；共享 deadline/cancellation | 不选择动作、不改 owner；结构量不包含 clone/provenance/hash，不是 MAC、CPU/latency 界或跨表累计预算 |

这些模块在 lib.rs 有真实 mod 和 pub use；dataset_bound 新 wrapper 复用既有 VerifiedWorldModelDatasetV2 的 evidence-membership 准入，没有另降认证要求。它不独立认证调用者填入的数值 outcome 或状态含义。[联合律][world] [backup][entropic] [候选表][table] [导出][bellmanlib] [membership][dataset]

新 backup 的 outcome 是已扣当前节点费用的净奖励。调用者若再次扣同一软费用或将完整 episode 回报再加 continuation，会改变目标。代码不包含隐式折扣、STOP、decoder、clock 或 reset；零风险不在该 V1 域内。这是固定风险经验 profile，不能替换原 NDU 仿射目标或一般隐式 driver。[原生范围][native]

保存的 stage4 测试日志记录 65 tests、65 passed、0 skipped；本次读取的日志 SHA 与 SCOPE 声明一致。它保留一个未使用 imbl patch 的 warning。本审阅没有重新获取该历史测试进程终态，也没有运行测试；该日志不能当作当前 PR 全 CI green 或端到端生成验证。[保存日志][testlog]

## 4. 对当前 MP1 / HIA / owner 任务的影响

当前 main 的 ndu-modality-portfolio.rs 明确是独立版本的 MP1 研究 executable，通过 path 模块载入原 owner/protocol；不是 production dispatcher。hepta-ndu 当前 Cargo.toml 没有 hepta-bellman-operator 依赖，lib.rs 也没有新增联合估值适配器。main 新 62 路径没有改 MP1 或 Agentd 的调用点。[MP1 入口][mp1] [依赖][cargo]

因此，新的联合律原语可以作为后续 adapter 的被调用接口，但尚不能据此宣称已完成当前状态/动作/目标/成本的映射、Emit 终端来源、实际 successor 回填、普通 Agentd 的 provider/trust/神经状态 owner 装配或生产评价 provenance。仓内 INTEGRATION 明确“适配函数尚未实现”，并要求所有估值检查在 session 变更前完成；choose 后 pending execution 不能以预测或伪 acknowledgement 清空。[接线设计][integration]

原 MP1 固定研究预算与结构 work units、真实墙钟不同。当前接口没有把 clone、哈希、传输、取消前耗时、decoder 全成本统一成同一费用账本。先前研究分支 MP1 208/208 的实际测试仍按其 source71c95/results20ef255 单独引用，不外推为这个 main 的 Bellman→真实执行已接通。

docs/DEVELOPMENT.md、architecture、contracts、control-plane、intelligence 等相关根对象在 e188、a7c6、8ff 间身份相同。docs/modules 的 154 个递归条目只有 README 和 CARGO_BINDINGS 两个 blob 与 e188 不同：e188 中 compiled-use/fuzz 支持包的两条归属及说明在 main 中不存在；不是新增运行权限。共同祖先之后这 10 个 main 提交没有 HIA 数值后端或运行授权变更，也没有改变本任务原 HIA UNKNOWN 的证据状态。

## 5. 新理论与保存实验的可用范围

FINITE_HORIZON_SPLIT 给出另一项实质补充：有限状态/动作、固定正 eta、已知总体奖励范围、全部动作单元覆盖、阶段数据独立、未来 continuation 不接触本阶段数据时，条件集中和两次 1-Lipschitz 归纳给出价值误差 B、已学可行贪心策略损失 2B，其中 B 为终端误差加阶段最大残差之和。[有限时域][finite]

这里状态须容纳硬预算和输出义务；策略可逐状态拼接。它不直接覆盖共享参数策略约束、自然连续状态、随机持时局部风险系数重置、一般 NDU、额外网络拟合或数值误差。它也没有把原生 None 的 population/numerical 字段改成已验证上界。故原 critic 残差链、共享参数曲率和隐式混合导数界仍是独立任务。

新 cloud/RESULTS 保存的是一阶段四原子合成联合律实验的本地完整 fallback。工程预跑与冻结 fallback 用同一 seed schedule，不能相加为独立重复。报告给出联合拟合优于边际独立积/风险中性的局部结果，同时保留动作边界错误；这不是 encoder 或自然多模态训练。[保存结果][results]

较新的 parent_reconciliation 明确另一独立 Colab job 的 public_resource_contract_mismatch 发生在科学子进程前；取消已请求、规范 release 仍被 UNKNOWN guard 拒绝，停止/释放未确认。这个旧 main 实验记录既不能修复，也不能改写本任务 Omni metadata UNKNOWN 或 after-absence-v2 allocation_unknown。[后继原记录][reconcile]

research 顶层的实际 main 157 项全部与 e188 同身份；e188 额外的两个目录是本研究 ndu_completion_20261219 与 ndu_portfolio_risk_20261221。此结论是对象身份比较，不是对 157 项逐件语义重审。对 a7c6 而言新增的 156 项也不应全部称为“本轮 10 提交的新研究”。

## 6. 仍缺的具体接口与误差界

1. 固定条件联合样本怎样来自真实 owner、模型版本和可复用充分状态；身份/成员资格不能证明分布或 outcome 语义。
2. 对普通生成控制器，哪些动作在硬预算与完成义务下合法，Emit 的真实终端值来自哪里，如何将同一选择送到 prepare/commit/实际执行再确认。
3. 对原隐式 NDU，全域 A_v、A_theta、A_vtheta、A_vv、critic 值/梯度残差、shared-parameter Hessian 和有效域仍须具体构造；新 frozen-law tilted weights 不提供这些量。
4. 正风险多步目标的真实时间单位、STOP/reset/终端结算、阶段独立或其他同时统计界及 law-changing 梯度必须按各 profile 明确，不能以单步 entropic 接口自动继承。
5. 数值误差、候选筛选、编译/读取/控制/生成全成本、独立评价与回滚出口仍要各自有实际证据。

本包只交付这个限定差量审阅。没有新资格运行、模型结果、部署、授权、CI 重跑或资源动作；原 V5.8 v4 与全部历史结果不修改。

[cmp]: https://github.com/TrillionniumFoundation/hepta-private-ci/compare/e188958e6638321b17688c3ebb94f00f0c862fc9...8ff72549f6972c29fa4466e1b77be918ad353b83
[eval]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-ndu/src/evaluator.rs
[oldeval]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e188958e6638321b17688c3ebb94f00f0c862fc9/codex-rs/hepta-ndu/src/evaluator.rs
[mapping]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/55f55467f3be593d89e05dac87af404a2ea023da/research/ndu_completion_20261219/recursive_critic_residual_implementation_mapping_20261222/FUNCTION_MAPPING_ZH.md
[world]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/joint_world_model.rs
[entropic]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/joint_entropic.rs
[table]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/joint_action_table.rs
[bellmanlib]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/lib.rs
[dataset]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/dataset_bound.rs
[native]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/NATIVE_MAPPING.md
[testlog]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/verification/stage4_test.log
[mp1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-ndu/src/bin/ndu-modality-portfolio.rs
[cargo]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-ndu/Cargo.toml
[integration]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md
[finite]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/FINITE_HORIZON_SPLIT_ZH.md
[results]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/cloud/RESULTS.md
[reconcile]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/cloud/parent_reconciliation.json

