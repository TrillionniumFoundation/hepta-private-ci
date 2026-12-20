# 固定 main 的 NDU / Hepta neuron 静态覆盖与真实调用边界

## 结论

本批已把固定 main 的 `codex-rs/hepta-ndu/src` **51 个直接文件和 5 个 bin 文件逐项闭合**。51 个直接文件中，我全文读 45 个，6 个沿用 ROOT 对相同固定原字的全文阅读；5 个 bin 中我全文读 3 个、ROOT 全文读 2 个。另完成明确列出的 Neuron、Agentd、Intelligence、构建约定与 CI 文件。完整账共 94 个固定 main 文件：本代理全文 86 件 / 25,356 行，ROOT 继承全文 8 件 / 1,443 行。这个统计不等于全仓所有文件均完成语义审阅。

**研究分支的 Z 坐标投影已有更窄修复，本批不增加重复修复。** 固定 main 与研究分支的两文件确实不同；23c1a4 admission 候选仅保留未应用历史，撤销把它归为当前研究分支新未修 bug 的说法。完整比较见 `coordinate_integration_difference/REPORT_ZH.md` 和原字 diff。

已读源码中存在真实可调用的 NDU evaluator、反馈/组合生成 executable、Cell/native feature 请求、持久 owner 和 Agentd 训练/发布/预测链。不能因某模块没有从 `lib.rs` 导出，就把实际 `#[path]` bin caller 判为 orphan。另一方面，这些链也不能自动等同于本轮实验的完整四模态 chance law、每 context 四质量底线或一般随机 recursive g。报告下述差距仅限实际读到的类型和调用，不扩张为整个项目不存在其他实现。

## 1. 固定身份与审阅范围

| 项目 | 固定身份 / 范围 |
|---|---|
| 仓库 | TrillionniumFoundation/hepta-private-ci |
| main 原件 | `bbe2f802c42748a3fbc53ad04937058f0dc459d9` |
| main tree | `620a80deab45f92a0787461bcfd299b4ef337e26` |
| main 父 | `e0385bd113d27568abcb475562941a243409f9c0` |
| 窄比较的研究提交 | `757a69d99948483c7961ba90e2e941b4c2b06cfc` |
| 研究 tree | `b0f0a1bef7f62ad57b8ff5f192f83c738ac2a148` |
| NDU 完整范围 | 51 direct src；5 bin；Cargo.toml / BUILD.bazel |
| 邻接全文 | Neuron 13、Agentd 5、Intelligence 5 个明确文件 |
| CI/约定全文 | 9 个 workflow YAML、workflow README、root justfile、AGENTS、source-policy script |
| 本批运行 | 0 Rust 编译/测试、0 AST、0 模型、0 solver、0 H/HIA 作业、0 ref 更新 |

`COVERAGE.json` 每行列出路径、Git blob、完整 size/SHA-256、行数、阅读者与具体语义范围。Neuron 其他顶层文件和其余 workflow 另列为 metadata-only，不能因列在目录清单中就计为全文。仓库 commit message 中的测试宣称也没有被当成本批实际测试原件。

## 2. NDU 有哪些实际数学，而不是名称上的等同

### 2.1 标量递归与多轴 evaluator 是两条不同接口

`recursive.rs::evaluate_recursive_utility` 的精确定义为

`U[k] = clamp(instant[k] + RNE_Q32(discount[k] * U[k+1]), lower, upper)`。

终值由调用者提供；允许 1..512 个顺序事件，折扣位于 [0,1]，每步保留 projection_count，返回 DENY_ALL。这里是已表示 Q32 数上的有限时域、标量、零噪声递推，不会从 digest 恢复终端原字或概率核，也没有通用 g(y,z) 学习器。原件：`recursive.rs @ e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d`。

`evaluator.rs::evaluate_candidates_with_policy` 则验证完整 contribution/profile/policy 后进行跨 organ 聚合、硬约束/风险/资源门、Pareto 和可选非负 scalarization。其有界性、evidence framing 和 owner 权限均真实存在，但不是上面的 backward recursion，也不是 Python 完整树 CE/32 floor 的另一个名字。原件：`evaluator.rs @ 072b84f7abd0cd4276092b0afd24af22a49f4032`；`owner.rs` 和 `scoring.rs` 的完整身份见覆盖账。

`preference.rs::solve_preference_target` 是有界阻尼目标更新与 revision/hierarchy 协议；`sngr_affine_shadow.rs` 是声明域内的确定性 affine/gluing 参考；`sngr_graph_shadow.rs` 是 additive chance / max legal-action DAG。它们分别提供可检验的局部算子，不能合称已经完成一般随机 FBSDE 生产内核。此前已经提出的 graph menu cap 与 415 行 projection-store 范围，本轮不当作新发现重复报告。

### 2.2 条件 Z 回归存在，但坐标契约必须对齐

`conditional_moments.rs` 以相同 conditioning identity 和 duration 构造中心化总体矩；`covariance.rs::solve_backward_regression` 解 `Z Σ = B`，并支持 rate convention 的相应归一化。其 ZEstimate 明确在 original-increment 坐标，f64 诊断残差不等于统计误差证书或完整 BSDE 解。原件：

- `conditional_moments.rs @ b0ab72d328508013f07aa915e7ab258924d43d7e`。
- `covariance.rs @ 985df3333fc8b7664ac867c53a9f7111e6dd999f`。
- `covariance_profile.rs @ 4c288a14e6f1763515a325d9d7bf21deb7a0c12a`。

通用 `convert_z_to_original_q24` 同时支持真正 original 与真正 whitened 输入；它的存在没有问题。问题是把已声明 original 的 ZEstimate 当作 whitened 再变换。研究分支已经在专用 projection 消费点拒绝这种组合，保留通用 admission 和 converter 的有效外部用途，详见第 7 节。

### 2.3 费用算子不把 unknown 变成零

`information_action.rs::information_backup_v1` 使用已表示 Q32 输入的精确 Q64 乘积，certain fee 在加权和外扣一次，outcome fee 在各 branch 内扣；weight_sum 被保留且不静默归一化。预支选择另外校验 context、单位、price、完整费用证据、共同 KEEP、未结 reservation 和所有声明 law 的最差优势。Unknown、overrun 和缺证据导致拒绝/保留状态，不是免费操作。原件 `484 行 information_action.rs` 的精确 blob 见覆盖账。

这也是三个数值语义应分开的具体例子：Cell affine head 的 checked Q24 除法、NDU multiplier 的 Q32 ties-even，以及 information action 的 Q64 原始权重，不能只因为都标成 utility 就相互替代。完整费用时点和未知状态比摘要相同更重要。

## 3. 已确认的真实调用链

`CALL_CHAIN.json` 提供逐节点函数、固定 blob 与直接调用/类型交接范围。下面是主要路径，箭头不表示本次跑过该链。

### 3.1 反馈与多模态组合并非未使用的 shadow 文件

`src/bin/ndu-feedback-generation.rs` 调用库协议；`src/bin/ndu-modality-portfolio.rs` 明确通过 `#[path]` 引入 portfolio 和 protocol，再调用 `run`。因此仅搜索 lib export 不足以判定 unused。portfolio 的 `choose → confirm_refinement / confirm_emission` 与 version/session/budget/immutable output digest 检查均是实际代码。

另一路 `generation_rollout.rs::evaluate_generation_rollout_v1` 确实调用现有 `evaluate_candidates_with_policy`，而不是自造替代评分器。它读有界完整 TSV，要求非 abstain 的 output mask 精确等于请求 mask，joint rollout 的实测 wall time（包含 controller）只收费一次，并将 modeled units 与物理秒分轴保存。支持行、metric manifest、objective/source/model 仅做身份绑定；它没有重新测量 utility、运行 decoder 或建立未来 chance law。

这里必须保留调用边界：本批没有仅凭上述两个 API 同时存在，就发明 portfolio 自动向 rollout adapter 生产完整证据的直接调用。Generation adapter 自称 offline research transport，返回 advisory DENY_ALL；这不妨碍其是实际可调用的 evaluator consumer。

### 3.2 Cell 的实际 encoder / feature inference / state owner

`cell_population.rs::step` 通过已有 Cell 表和 witness journal 进入：

`enter_cell_step → prepare_cell_step → infer_cell_with_clock → decide_cell → commit_cell_step`。

准备阶段消费真实 raw input 的 encoder、owner snapshot、scope/generation/objective/预算/截止时刻；随后绑定完整 feature request。clocked inference 先持久化 pending admission，再采样 dispatch 前等待，调用真实 inference-control port，持久化原始 host queue measurement；native receipt 和 host queue age 合并后进入 decision。读回恢复拒绝缺失的 queue measurement，不拿恢复耗时或零替代。完成 replay 不会再次调用 encoder/model。

`cell.rs @ 2ed26e46ec0628a227982d1a57d6879074138361`；
`cell_inference.rs @ 6a3eca4f35dfe570c514836b5faf94dbc6fb665a`；
`cell_types.rs @ 712fe850d16abeea3dc859827e0082bf3343c780`；
`cell_population.rs @ c2cbf00fb7d6ff5fb0e9af64d1962ff7c3b85691`。

兼容入口 `infer_cell` 明确只报告 control port 的 queue 时间；要求包含 durable admission 等待时应使用已存在的 `infer_cell_with_clock`。这是接口范围区分，不是本批新造的零费用 bug。Cell 的 feature output、masked deterministic action 和状态提交不自动等于四模态解码输出。

### 3.3 已发生 Cell 信号可以转为 Group observation，但不是未来完整 law

`cell_head.rs` 提供动作/value/uncertainty 的有界 Q24 head；
`cell_evidence.rs::bind_cell_evidence_v1` 绑定 head 与 runtime/cost；
`hepta-intelligence/src/neuron_observation.rs::group_cell_observation_from_evidence_v1` 精确把 Q24 左移 8 位到 Q32，并把执行时间与 queue age 相加；
`group.rs` 用独立给定的 continuation candidates 和未来费用 quote 做 advisory 决策。

这个桥是真代码，不能说完全没有 neuron→NDU 接线。但单个 completed observation 只证明它声明的一次观测/费用，不会产生未发生分支、四模态 output bytes、conditional quality 或未来完整 law。Group 中观察到的 cell values 也不会自己合成 continuation candidates。

关键原件：`cell_head.rs @ 43e2259fd71a000c953cad69b85f024e506de1e3`；
`cell_evidence.rs @ de7c0f047710bf11de08c7b8a83d2b700667d682`；
`neuron_observation.rs @ 219b550851dbcdd239498a89af268b749d00471d`；
`group.rs @ 5557036931785474c250d74253cac1226d8104fe`。

### 3.4 Canonical owner 次序保持原样

固定 `canonical_continuation.rs @ 91a5172d41ccb264aaaadb3875d64cc8a82ede9f` 的 `prefix` 先 validate_objective、evaluate_utility，`finish` 才 collect_neural_signal、prompt、intuition、context、evaluation。suspend_after_ndu 持有原 owner borrows 与原绝对 deadline；resume 不会重评 utility。

因此“本轮刚生成的物理/神经结果参与下一次 utility decision”需要真实 next-decision producer 的持久事实和范围绑定；本批不交换 canonical 顺序，也不把新信号 digest 当作已经输入过前面的 utility owner。

### 3.5 Agentd 的训练与预测不是空声明

`shared_terminal_runtime.rs` 的配置 actor 实际分派 Train、TrainBound、Publish、Load、Predict 和 PenPhase。bound training 读 owner source、freeze terminal profile、核原 Decision replay bindings、读取 ledger records、fit，并在返回前再验证；publication、load/predict 有自己的 owner/ledger/current source 校验。

固定实现为：

- `shared_terminal_runtime.rs @ 6a265ec0890e4b8abc2e9facfd485a4b05428c58`。
- `shared_terminal_bound_training.rs @ 50621d381ddb58eb795039694fb776761f164855`。
- `shared_terminal_cell.rs @ cf41ee70b14473f8c590e3b593b0021642268709`。
- `shared_terminal_pen_runtime.rs @ 386c54de16c9e6f07522199755b71b60f5386fd5`。

它们证明有真实、受 owner 管理的训练/发布/推理接口，不能据此声称默认启用了本轮 multimodal generator 或已经提供完整 recursive g。constructor、export、test caller、production consumer 和实际启用必须分开。

## 4. Belief / call-risk / reset / 时钟的实质范围

`hcsn_qvi.rs @ 2494aed61430e9b3b712dd669d8b1e8de253cc67` 不是只有术语：实际 State 有每 cell boundary、40 active bins、8 age bins 和 escape mass。`phase_observations_with_fields` 从 active/age 概率形成 call 与 risk；`law_step` 在 active drift-diffusion 上做声明的 Euler 步，保存 top escape，重置释放沉积到**新 boundary frame**，并验证非负/质量和。该文件明确是固定 166 参数、8 cells、外部归一化 5 维输入、10 logits 的研究 CPU profile；没有默认 selection/adoption 权限。

`hcsn_shadow_readout.rs @ a7baf65fc51e0bf8e1920d0521c825bc3541e1a0` 绑定具体 frozen-flow ridge head，声明 LegacyStepInitialActiveRisk；不能与 PhysicalStepFullPopulationRisk 互换。其 `predict` 仍 DENY_ALL。`hcsn_pen_phase.rs @ 74946f3a54486a8d9f191001baa418d0e1bd1ea7` 是另一固定 24-cell HCSNPD01 原件/profile，不冒称兼容上述 QVI。

`continuous_time.rs @ 03b25e51dc4025824b7ad95ad2c66148bda1eb44` 将物理时长、目标/金融时钟、epoch、owner checkpoint 区分，提供 bounded plan 与 commit。相同单位或摘要不能代替原始 clock/epoch 来源；planner 通过不等于数值核已运行。

## 5. 对原目标最有实质意义的剩余接口差距

| 已存在的事实入口 | 尚不能从它推出的事实 | 后续真正需要的 producer 数据 |
|---|---|---|
| Cell raw input→encoded features→native output→owner state | 完整四模态生成输出与其所有 chance 分支 | decoder/runtime 对应的实际 payload bytes 或可恢复对象、input-availability 与 requested-output 独立语义、每分支可见 history/合法动作与条件质量 |
| CellEvidence / Group observation | prospective continuation law、32 conditional floors | 同一 objective/model/owner/epoch 的下一决定候选及完整概率/质量支持；未知分支不得由 digest 补造 |
| generation-rollout completed TSV | 未发生候选的质量 law、NN 可实现性、严格 CE | 已发生完整输出与测量协议可进入该 adapter；前瞻 law 须由独立冻结生成器/采样协议提供，而不是把完成条目改名 |
| InformationContext / cost manifest | 真实价格、全面成本或原时钟已认证 | sunk settled cost 与 prospective quote 分列，覆盖事件/费用时点/未结项和原时钟；不可重复扣费或 unknown=0 |
| Q32 / f64 局部算子 | Python 全树 Fraction 原 floor 或一般 g 的等价实现 | 明确数值 profile、外向误差界/条件 law、同滤过与成本时点；新的局部 shadow 不改变已跑科学结果 |

这是已读类型的**能力边界和下一个生产者契约需求**，不是对未读仓库路径的全局不存在证明。本批不新增一个没有实际消费者的 wrapper，不改 owner/DENY_ALL，不静默把一次 observation 扩成整树。

## 6. CI 的真实入口与证据边界

| 固定文件 | 触发 / 实际作用 | 本批证据 |
|---|---|---|
| blocking-ci.yml @ a37c11e515baeaf8f10ca149d7244e471c8a23ea | PR / main push；exact source scope，四 native owner/reverse-consumer shard，按范围 full-repo fan-out | 全文 297 行；不是实际 run |
| postmerge-ci.yml @ 9e2754d6bc9fa7330ccb2925b83cc647aaa886b1 | main push；rust-ci-full + v8-canary + fan-in | 全文 52 行；不借此计两个 child 全文 |
| hepta-architecture-convergence.yml @ 6164b484aea89ecaf735da406907b7fc43ab43fc | PR / manual；source-head 与 synthetic base-merge 深层资格检查 | 全文 324 行 |
| hepta-ndu-recursion.yml @ 2d4d44b3e920bc0e025704ddae82054103a8688f | reusable / manual；NDU 库、source policy 与 named-host 定义 | 全文 152 行，不称每 PR 自动运行 |
| hepta-converged-learning.yml @ 612b8821d7ff64fb547017845dbed540f838f868 | reusable / manual；组件/持久跨 crate 学习资格 | 全文 222 行 |
| hepta-consolidated-source.yml @ c7d7e7acbec213f2380ca2457737bf2e8aae9087 | reusable / manual；实际 Cargo dependency 计划与 owner test/clippy、双 lane receipt | 全文 726 行 |
| development-docs / repo-checks / rust-ci | 文档身份、仓库约定、fast Cargo scope | 全文 131 / 129 / 282 行；不是所有 crate nextest 结果 |

root `justfile @ a215a76cf407ace9715bca39c20497014e7dd4dc` 的 working-directory 是 codex-rs；normal `just test` 调 run-nextest，`just fix` 调 scoped clippy --fix --tests，`just fmt` 调 format.py。codex-rs/justfile 不存在不表示工程入口缺失。AGENTS 和 source-policy 已全文读，原 numeric argument 注释、原 API/owner 和原格式流程继续有效。

这些 workflow 通过正常 helper 计算范围、读取 Cargo graph、执行命令并保存记录。没有把 helper 名称当成其内部全文审计，也没有用 workflow 的 echo 或 commit message 代替实际 JUnit/日志/后像。源码定义的测试仍应由 ROOT 在准确应用后的 source/tree 上走正常 test→fix→fmt；本批没有执行这些命令。

## 7. 坐标整合差异的最终处理

main 的 coefficient profile / tests 为 `6643f52a… / 274029ed…`；研究为 `8bd0abef… / 6faa4760…`。研究投影函数在原有 ProfileMismatch 条件里检查 `source_coordinates == OriginalIncrement`，保留 expiry→authority→missing digest→profile→dimension→conversion/output 的错误顺序。它不禁止通用 admission 使用 whitened 配置，通用 converter 仍支持真正 whitened 数据。

已有研究测试分别验证 Increment/Rate 的真实 conditional regression 都投影到同一 [3,−1]；以及 original Z 拒绝 whitened projection、同时真正 whitened [5,−3] 的 converter 保留有效输出。这两项是**已读测试定义，非本批测试通过证据**。

四个关键依赖 covariance/covariance_profile/z_conversion/Intelligence admission 在两个固定提交完全同字。最小且已存在的消费点检查是当前研究行为。23c1a4 早期 admission 候选不应用，不覆盖研究独有字节，不产生新 CI 事件或额外 patch。本批只记录整合差异，若未来同步 main，由 ROOT 决定并以新前像正常验证。

## 8. 交付与保留边界

- `COVERAGE.json`：94 个完整身份/读者范围及尚未全文的 metadata-only 清单。
- `CALL_CHAIN.json`：4 条实际调用/类型交接链、7 类数值与权限边界。
- `CI_ENTRY_COVERAGE.json`：完整触发条件/正常入口范围，执行结果均明确未观察。
- `coordinate_integration_difference/*`：两个固定分支原字差异、现有测试、withdrawn candidate 历史。
- `AUDIT_DATA_CHECKS.json`：只检查固定原字身份、目录覆盖与报告关键字面；不是测试生产代码。
- `READER_NEGATIVES.json`：工具参数/阅读过程纠正，不覆盖旧记录。

没有新增科学、旧错误演示、攻击流程或密码分析；没有改变默认 owner、转换 API、存储原件或 branch ref。T56 的完整保存件验收是另一项已完成的数据接收任务，本报告不把它算作 main 源码测试覆盖。
