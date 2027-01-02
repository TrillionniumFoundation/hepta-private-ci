# 固定 main 的 Cell 激活、H36 与全局终值 NDU：真实接口窄审

状态：SOURCE_ONLY；0 H、0 Rust、0 模型、0 测试、0 普通 ref 修改。结论是固定源码调用关系，不是新的运行结果或故障复现。

固定提交 `b16af72e22148822ae4956c71bf6e508e480de83`；完整树 `bb1723c2c2ec7b081183ba5bb141bc4b4e4f6cbc`。来源为已交付的完整四树清单和原字段/OID，未用截断的 GitHub compare 300 项代替全树。旧 85f 基准仍为 2040/3898；本次 support、重复字节与新 main 源审不增加其信用。

## 结论

**CellPopulation 已读决策入口仍以 kernel activation 的正值 argmax 产生 one-hot 建议；它没有把 `ndu_snapshot_digest` 解析成终值 law、费用模型或求解器结果。** 但“整个产品只传 NDU 摘要、不计算 NDU”是错误概括：Agentd 和控制平面的另一条生产路径真实调用当前 NDU evaluator。它实现候选贡献轴的聚合、约束、Pareto 与可选标量化，不是 H36 或全局终值均值—方差目标的自动接入。

最短缺口是：带明确目标、模型/权重版本、费用单位和终值 law 来源的评价结果，尚未成为这条 Cell 决策或权重激活路径的可验证输入。再传摘要不能补齐接口；H36 的离线递归包络也不能直接标成全局终值 NDU 的接受证明。

## 1. Cell 的实际执行入口

`codex-rs/hepta-neuron/src/cell_population.rs` 的 `CellPopulationRunV1::step`（130–151）依次执行 `enter_cell_step`、`infer_cell_with_clock`、`decide_cell`、`commit_cell_step`；`recover_step`（157–184）只恢复原推理结果并进入同一决策/提交，不重新发模型。staged population 冻结原 cohort/version vector，先准入再提交。这里有真实模型调用、状态、原操作身份、readback 和成本，不是只有空 one-hot 壳。

`cell_types.rs::CellStepInputV1`（63–73）包含 objective/NDU 摘要、观察、候选 mask、时间与 scope；没有原子概率、终值/费用联合 law、beta/delta、aux_eta/aux_lambda 或费用到效用的校准类型。`CellDecisionReceiptV1`（156–178）除 policy 外还保存模型输出、checkpoint 前后、共享 drive/prediction 表示、置信/OOD、成本及 DENY_ALL。

`cell.rs`（74–76）拒绝零 objective/NDU 摘要；`decide_cell`（175–310）把 NDU 摘要放入 `SparseTick`（203），真实调用冻结 kernel 的 `step`（211–214）。候选选择（238–264）从合法 mask 中取正的最大 activation，按原次序处理相同值，未找到时保留 abstain；policy 对 selected 写 1,000,000 ppm，其余写 0。这不是新的全局 NDU 优化收据。

`CellStateProposalV1::settle_at`（cell_types.rs 240–267）可因实际交付超时把建议改为合法 abstain，但保留实际使用成本。`CellExecutionCostV1`（143–151）及 cell.rs 289–297 保存延迟、队列时间、resident/transient/checkpoint 字节、输入消费/截断量。这些有单位的物理观测不能直接相加为 NDU 标量费用；已读路径中没有效用换算或未来费用联合分布。

`cell_mixed.rs` 当前有六类 kernel，含 `PhasePairProgram`，不是旧五类。`phase_pair_program.rs` 与 `phase_pair_numeric.rs` 完整实现固定 16 状态联合相位信念与目标程序读出；NDU 摘要用于非零/输入身份约束，不作为 beta、费用或全局终值参数。有联合概率不等于已接全局 NDU。本文不对未展开的外部模型内部目标作否定断言；结论限于列明的 Cell 选择层。

## 2. 反证：产品确实执行已有 NDU

| 入口 | 实际调用 | 范围 |
|---|---|---|
| `hepta-agentd/src/intelligence_ndu_owner.rs` 65–125 | `AgentdCurrentNduEvaluationV1::evaluate` → `owner.evaluate_current(contributions)` | 真实 owner 评价，不是任意 receipt 字节冒充活 owner |
| `hepta-ndu/src/owner.rs` 232–255 | `evaluate_current` → `evaluate` → `evaluate_candidates_with_policy` | 冻结 policy，只保弱 incarnation；不新增 projection 写入 |
| `hepta-agentd/src/intelligence_product.rs` 409–455 | current utility 观察真实 owner；legacy 直接调用 evaluator | 两条都不是仅凭摘要求值 |
| 同文件 458–485 | neural tick 的 NDU 摘要须等于 predecessor，随后执行 `sparse_tick` | 上游评价身份接入 neural 链；原子 law 没有进入 Cell argmax |
| 同文件 525–573 | 最终选择来自 `decide_calibrated_v2` 的 disposition/propensity | utility receipt 不是执行授权 |
| `hepta-control-plane/src/planner_ndu.rs` 142 及后续 | evaluator → bind NDU plan evaluation → finalize plan | 实际规划建议接线，仍需 owner 正常约束 |

`hepta-ndu/src/model.rs` 的贡献是 utility/risk/resource/uncertainty 轴及硬可行性。`evaluator.rs` 全文实现完整 organ/axis 聚合、风险/资源上限、Pareto；`scoring.rs` 实现定点加权评分。它们没有终值原子概率、全局方差、H36 horizon 或固定旧 eta/lambda 接受核。`intelligence_ndu_value.rs` 只允许读取已有 frontier/scalar score，不为缺失 score 编值。

`intelligence_product_runner.rs` 的 prepare/prepare_and_admit 使用 canonical ports，保留 worker、deadline、重新核验与 Agentd run/context 准入。它不证明 CellPopulation 已自动进入普通 Agentd 主循环；cell_population.rs 亦说明 host 保有推理端口和 effect authority。公共可调用入口不等于本次已实际部署。

## 3. H36 的真实目标和费用

本次读的是固定树最短路径 `research/ndu_portfolio_continuation_20261229/h36_p256_full_graph_v1/source_v1`：六份核心源码与两份接口/费用稿。清单中各 OID 有 14 份嵌套副本，只计一个内容对象，不重复信用；不声称穷尽所有 H36 历史版本。

`producer.py::evaluate_graph`（31–129）要求原 controller、Work、source generation 和当前 snapshot，重核 graph/plan/quality/objective/history。`admission.py`（46–78）冻结完整 2,478 节点和 7,844 服务边并逐字重编码，费用/terminal 先过原域门。scope（107–124）明确 law 是固定确定“服务成功”模型，没有失败校准。

`numeric.py` 服务递推（66–72）在 child continuation 中先扣当槽 fee，再用非线性逆映射的仿射上下界；TAIL 按真实剩余 WAIT 槽数到 36。`sweep`（75–123）反向 DAG，共享 child，每节点选最大 lower，并保存完整 policy version。

方法原文目标是 `T_c(v)=h^{-1}(v-c)`，`h(u)=(1+rho)u+lambda*log(cosh(u))`。末端 terminal 是保存的 I/S reconstruction 质量、未完成偏好/cleanup 的整数 tick；future 每槽 fee 只扣一次，历史费用留存但不再次扣取。每步都经过 h 的逆，不能改成费用合计后只做一次全局 NDU。

`policy.py`（26–38、75–80）及 `producer.py`（98–112）明确 offline supervision、DENY_ALL、`actual_owner_policy_feasibility_proved=false`、`true_policy_regret=None`、`dispatch_calls=native_calls=model_calls=0`。`contract.py`（63–77）把 `full_online_net_value`、自然校准误差留为 None。声明图的 lower policy 不自动成为真实 owner 在余额、存储、限流和未确认输出下可执行的政策，也没有替换其旧选择。

## 4. 全局终值与其他实现不能混称

全局目标 `F(law(Y))=E[Y]-beta*delta*(sqrt(1+Var(Y)/delta)-1)` 在同一完整终值 law 上取均值/方差。若 Y 是净终值，质量和费用必须在同一原子/轨迹、明确单位内形成 Y，不能把 Cell 的微秒、字节和 NDU 旁账直接相加。固定旧 eta/lambda 的 MM 接受需要同一目标、参数、旧间隙及误差界；摘要或 argmax 不提供这些条件。

`hepta-bellman-operator/src/moment_ndu.rs` 确有 count-law 均值/方差及隐式 H 反解 primitive，最多 1,024 原子，输出 source-word digest、residual、`numerical_error_bound=None`。它的浮点点估计不是所有 roundoff 的外包围证明。调用者可以给合适 primitive 传完整 terminal law，但这里的 Cell/Agentd 闭包没有这样做。`stochastic_finite_ndu.rs`、`finite_moment_ndu.rs` 将 primitive 用作递归 backup 并另做包围，不能自动等同于一次全局 terminal-law 评价。

`generation_control.rs`/`generation_execution.rs` 实际 solve → plan → begin → observe，但风险种类是 ExpectedValue/递归 Entropic，费用是声明模型预算，物理 dispatch/decoder 和成功验证仍由 caller 提供。`recursive.rs` 是零噪声 Q32 递推；`ndu_snapshot.rs` 是身份/currentness 绑定；`ndu_stochastic_admission.rs` 是声明 artifact/profile/proof 准入，不能因名称 NDU 就说已接本次全局 MM。

完整读的 D5 `saved_risk_bridge.py` 保留 HOLD 和未知成本；`full_cost_gate.py` 对声明九类成本上界做 exact 保守比较，仍 `deployment_authorized=false`。它们提供 saved-law 成本门范例，但没有自动校准 Cell 物理成本或授权当前权重激活。

## 5. 最小后继适配设计

复用 current NDU owner/product utility boundary，新增独立版本的 **global-terminal typed evaluation**，保留原贡献轴语义。输入绑定旧/新完整 controller 或权重版本、objective family、beta/delta、旧 eta/lambda、完整有限 law/共同输入身份、净值单位和费用映射、source generation、预算及可行性前件。必须来自实际 producer，不能只接受“通过”布尔值或 digest。

评价器接根侧已经审查的全局接受核，输出原量、向外误差/旧 gap、接受/拒绝/未知及原 law 身份。未知费用、旧 gap 或不完整 law 不按 0 补齐。现有 owner incarnation/currentness、最终版本检查、pending readback、mask/deadline/DENY_ALL 保留。

两种用途必须明确分开：

1. **权重/控制器接受**：在 artifact/model 发布前验证候选相对旧版本；之后 Cell 仍执行原真实前向和 argmax。接受固定有限目标上的更新，不意味着其动作是全局最优。
2. **动作选择**：在 `decide_cell` 生成 proposal 前增加新策略类型，消费候选完整 continuation/net-terminal law 的真实评价收据，核同一候选表、mask、checkpoint/version 和预算。只有当前 activation/摘要不足以实现此分支，也不能把单 kernel argmax 当作多个输出的数值混合。

优先以第一种窄接口对齐根侧已验证的 MM 语义；随后是否进入真实 owner 发布仍取决于费用、数据和可行性。可辨别的源码回归应覆盖同 activation 而 law/费用不同、仅摘要替代被拒绝、版本/单位/旧 gap 错配、unknown 不发布且旧版本保留、拒绝后不丢原已发生成本。以上为设计，未运行，也未新增权限或故障注入逃生口。

## 6. 原件与范围

`FULL_READ_LEDGER.json` 仅记录真正连续读到 EOF 的原件；`SEMANTIC_NOTES.json` 给逐件语义；`FETCHED_BUT_NOT_REVIEWED.json` 明列仅 materialize 或部分定位的文件。当前状态文档的 grep 命中不算本代理全文语义读；Root 自己的全文阅读不冒记到这里。

六个 immutable raw batch 保留原 Git 读取响应，每个源按 Git OID、UTF-8 size、SHA256 接合。四树索引 packet 为 `bb4dc0ea3160e58e1ce5ca92b9bce6794960b4c7`。否定性判断仅限列明入口/函数，不宣称全当前仓已审、所有原型不存在、已观测真实净收益或已部署 solver。没有重跑原训练、视频或历史 unknown 作业。
