# 三个固定版本的真实 NDU / 模型调用链审查

## 结论

本次首要缺口是**已完成的物理观察与下一次 utility owner 输入之间，缺少带原始数值、费用归属、时钟和目标语义的 producer 契约**。不能把它改写为“全项目没有 provider / 没有模型接入”：integration 分支已经实现真实 provider、初始模型加载、普通认知查询和分数排序消费者。

当前已读链不能由一次模型观察自动构造四模态完整 law / 32 个期望质量底线。Rust Rational32 是局部、精确的 promise 检验核；当前 Python 训练协议对完整保存树使用 Fraction 的 own-law floor。两者不是同一生产调用，未发现可以据此宣称的 Q32 生产取整错误。

建议第一段只生产并保留**已完成操作的数值与已观察成本**，由原 host 的下一次 utility owner 读取；完整模态质量、未发生分支和未来成本缺项必须保留 unknown。不要交换现有 canonical 的 utility / neural 顺序，也不要把新类型或 getter 的存在记成接线已完成。

## 1. 固定来源与结论范围

| 角色 | 固定 commit | 本次判断 |
|---|---|---|
| research | `230a08cd239560cfb8340f0e3c2912bb8752e0aa` | 当前研究产品及 Rational32 源；不随后续 ref 漂移 |
| main | `47601b765ac1f6831bb0403a64cb42200729850b` | 已合并主分支的对应入口；不继承旧 12,595 件 inventory 的“当前全审”称谓 |
| integration | `3377c65d771bacc304499ae422c1574b91d3f985` | 活跃在研分支；本次确认源码调用，不视为已经合并或运行全部通过 |

integration 分支名为 `integration/rust-reviewed-continuation-20261217-6d346`。正常只读观察 run `50557713611`，head 为该固定 commit，attempt 1，状态 `in_progress`、conclusion null。该状态不是测试或模型运行成功的证据。完整 run GET 原件单独保留。

读取账逐项区分完整正文、相关完整函数块、身份复核与仅目录定位；没有将目录扫描、完整 blob 下载或全仓文件身份计数算成全文语义审阅。本报告不判断其它未读分支存在与否。

## 2. 三源共用的 canonical 顺序

`codex-rs/hepta-intelligence/src/canonical_continuation.rs` 在三个固定来源均为 blob `91a5172d41ccb264aaaadb3875d64cc8a82ede9f`。

其 `prefix` 先运行 ObjectiveValidated，再运行 UtilityEvaluated；`finish` 才运行 NeuralSignalCollected。实际顺序由正文 118–169 确认。

对应 Agentd owner：

| 来源 | intelligence_product.rs blob | 实际 utility / neural 块 |
|---|---|---|
| main | `1781996175ec7f16f44b9f58ac3e2c2bd41358af` | 379–438 |
| research | `5297152542df570a018154ab223a12daa592df19` | 389–451 |
| integration | `3ceebe718ff8cf43e5868fd44f773bf20c545f58` | 380–438 |

三者的 `evaluate_utility` 均消费 owner 预先提供的 ContributionSet / UtilityProfile / scalarization / policy，实际调用 `evaluate_candidates_with_policy`。之后的 `collect_neural_signal` 消费 SparseConfig / SparseTick / previous checkpoint，并将 tick.ndu_digest 与 predecessor_digest 绑定，再实际调用 `sparse_tick`。

research 的已应用 carry 额外保留 utility receipt 和 neural checkpoint/receipt；main / integration 所读版本没有该 carry 字段。保留数值不等于本轮后发生的 neural 输出已经反向成为先发生 utility 的输入。这不是要求交换两阶段的证据。

## 3. main / research 的默认入口

main 与 research 的 `hepta-agentd/src/main.rs` 均为 `60595420f4bf42089b5745830ac611df1c7ec2c2`；`state.rs` 均为 `3f95e32841ce326f80be77dac9e0279d1602351b`。

完整 main 正文只在三个 intelligence authority 参数齐备时构造 runner；所读 main 本体没有 provider 的构造或安装。config 默认 runner/provider 均为 None；二者有独立 setter。state 637–745 的 canonical 启用要求二者同时存在，部分配置不能冒充完整 canonical；仍先执行原 intuition serving-profile 约束；仅在该门允许且相关 composition 都缺省的显式 development 路径，才可能返回 None。

这只是这两个固定源码及明确读取入口的结论，不能据此说其它 host composition 不存在。

## 4. integration 已有实际接线

### 4.1 真实 provider 组合

`hepta-agentd/src/intelligence_ingress_authoritative.rs`，blob `780793e6ade2cb1ab247f265069e0198a9210d50`，完整 294 行已读。

`AgentdIntelligenceInvocationV1::authoritative_provider` 已实现 request + 七个 owner reader 的具体组合。每次 build 针对同一 durable RunStart 重新读取各 owner；正文 239–247 实际调用 objective、utility、neuron、prompt、intuition、context、evaluation closures，随后验证完整 invocation 绑定。

它是实际 provider 实现；但它显式不自安装。utility closure 返回现成 ContributionSet，neuron closure 返回 SparseTick 等；接口没有自动从一个模型 forward 构造完整多模态 quality law。

在 main476 / research230a 对此精确路径的正常读取均返回 404；仅能证明该路径在这两个固定 commit 不存在。四个精确路径查询原件已留存，不能把它扩成全仓负结论。

### 4.2 普通认知读取已消费真实模型数值

真实链条是：

1. `smollm_initial_agentd::prepare_public_initial_smollm_agentd_v2` 消费原 selected material / CURRENT owner，调用原物理 preparation。
2. `AgentdConfig::attach_selected_initial_neural_cognitive_bootstrap` 将选中的 generation-one 模型安装为 cognitive ranker；不是 evaluated-child admission。
3. 普通 `cognitive_context` 经 ranker 调用 `InitialNeuralCognitiveInferencePortV2::execute_initial`。
4. `InitialCognitivePort` 调用原 `SmolLmNeuralReadPortV1`；`execute_physical` 真正进入 `worker.run`，核对原 admission / terminal settle。
5. `InitialNeuralCognitiveModelV2::score` 验证 request、维数、receipt、DENY_ALL；返回实际 scores_q32。
6. `PinnedCognitiveRanker::rank_with_execution` 按实际 scores 排序，最后通过 `items.clone_from_slice` 改变返回的候选顺序。它不是只有 digest 的装饰性记录。

关键文件：

| 路径（codex-rs 下） | blob | 本次语义读取 |
|---|---|---|
| hepta-infer-worker-host/src/smollm_initial_agentd.rs | `b5dbc6f929e956d2f38b4156c628681cf0af86ac` | 全 153 行 |
| hepta-agentd/src/initial_neural_cognitive.rs | `ff103572384aaf4285a08874a0cd6c12f9fcbef1` | 全 165 行 |
| hepta-infer-worker-host/src/smollm_initial_query.rs | `467394f5b3ffd26b4e58075bc642e829440e1a99` | 全 133 行 |
| hepta-infer-worker-host/src/smollm_neural_read.rs | `a1c8a7d57a35d1cae5fa304285cf23f7047700c3` | execute_physical 596–742；其余不冒领全文 |
| hepta-agentd/src/cognitive_ranker.rs | `09e24c4b11405e2a6511ae30770205f3122e9978` | 686–804 实际排序/写回 |
| hepta-infer-worker-host/src/smollm_neural_measurement.rs | `5022b905bc6abc08243126e48166377c20f89521` | 1–150、246–305 |

测量对象保留真实 execution_ns、input_tokens、observed_rss_bytes 与同一 load / request / reservation / response 身份。它没有四模态 payload、参考 target、每分支 chance probability 或期望质量值。排序使用的 scores_q32 也未在上述接口中声明为四模态质量标签。

### 4.3 ordinary model loop 的实际测试边界

`smollm_initial_agentd_tests.rs` blob `9efc0a395ffea3b143604bac2505b07f4ae45a40` 的真实 session 块 240–449 调用正常 Agentd::run 和 client.cognitive_context，并从原 port 验证真实 forward / load；不是只用伪造分数。

`smollm_public_initial_loop_tests.rs` blob `c0eac0c356e52ed31363d4035daf774b475c51e4` 全 264 行已读。其三个训练轮的断言要求 `hold-no-positive-gain`、`installed_child=false`、`product_qualification=false`，并重开相同普通 owner、确认原 CURRENT 未变。该测试证明目标是“真实候选训练后保留原模型的闭环”，不证明被训练子代已自动安装。

workflow `fa011bd0614c046de97b488aeb80a733c6ff0f7a` 的相关 1–224 行已读；本报告不替代完整 workflow / artifact 验收。正常 run 尚无本审阅获得的终态与完整 artifact。

### 4.4 Cell / Circuit 也不是空接口

integration `circuit_cell.rs` blob `3b4ca45c53d2633bf96d2c1b0fca3ed1ae30c114` 全 335 行：原 owner 执行 enter → admitted inference / readback → decide → commit，`finish` 核 exact request/scope/候选/消费字节，再返回实际 CellDecisionReceipt 和 CircuitCompletion。失败保留原 reservation，缺 receipt 不解释为零计算。

`circuit_cell_ports.rs` blob `e92a3672af94d8953e1820138aebb647be9173a6` 全 208 行与 representation encoder `75cf47f97c14b77dc44725d259beaafac2d8d4e9` 全 85 行，已经把真实 drive/prediction Q24 数值传给后继 Cell。policy 是已选候选的一点质量 1,000,000 ppm，不能当作实验的正整数五动作 law。

其语义输出刻意不含费用、operation IDs、checkpoint 等，以保持 no-progress 语义；独立 completion / Cell decision 保留这些审计值。不能修改语义输出使费用噪声变成行为变化，也不能只解析语义 bytes 后声称成本齐全。

`config_circuit_task.rs` `35d097f9b368cd509c10c228221e89a90f8ac3ed` 明确该 ordinary Circuit profile 与另一 canonical intelligence executor 互斥。跨 profile 的下一决策输入必须由真实 host 明确接入，不能在本次审计中偷偷同时启用两个执行器。

## 5. 首要剩余阻断与最小可实施边界

可直接编码的第一段是**从原 owner 已验证的已完成操作取得、保存并转换已观察数值**，而不是重新写 provider 或一次性制造完整四模态 evaluator。

优先复用两处既有真实入口：

- SmolLM：`execute_physical` terminal settle 后的 `retain_forward`，以及现有 `with_current_initial_read` / `with_measurements` 有界回调。先保同次原 request、action-ID→score、原 response bytes 与 measured cost；不要另执行 forward。
- Cell：`AgentdCircuitCellOwnerV1::execute/finish` 返回的真实 decision + 原 CellStepInput + 原 admission / completion。原 CellStateOwner 已有 pending/lookup/commit/reconcile；不建立新的授权或复制状态 owner。

第一段输出必须能被 `authoritative_provider` 已存在的 utility_owner 闭包读取；不能止于又一个无消费者的 getter。具体建议与必要数据项见 NEXT_DECISION_PRODUCER_CONTRACT.md。

当前**不足以直接构造完整组合输入**的原因是数据缺项，而非需要一个类型转换技巧：

| 缺项 | 必须增补或读取的真实生产入口 |
|---|---|
| 四模态 raw outputs / codec / requested output mask | 真实 decoder adapter 的返回值；当前 SmolLM query/scores 与 Cell drive/prediction 不是四个 payload |
| input availability 与 requested output 的独立原值 | 真实 encoder 的已接收输入记录与 decoder request；不能从一份泛称 mask 推导二者 |
| 参考 target / quality evaluator 身份与实际 Q 值 | 原 objective / evaluator owner 对真实 payload 的评分；scores/confidence/OOD 均不能自动替代 |
| 完整 action / chance law、STOP/failure 与 public history 原字 | 生成器/调度 owner 在同一 decision epoch 的实际离散定义或经验证的全支持枚举；一次被选择输出没有未发生分支 |
| 当前费用闭合与剩余 budget / clock epoch | 原 admission、队列/原 worker usage、commit / settlement、pending-prefix 与 budget owner；elapsed budget 上限不能当已花成本 |
| 当前及下一决策 objective / generation / candidate 对应 | 原 durable RunStart / CandidateSet owner；旧操作的 selected ID 不自动等于下一轮候选 ID |
| 原 32 κ、质量单位和 profile | objective / profile owner 的真实固定输入；局部 Rational32 shadow 或摘要不提供这些事实 |

单次已花成本属于历史费用；不能重复塞入每个未来候选后又相加。未结束、失败未结算或未知部分保留 unknown；不能因缺记录设为 0。RSS 是观察到的内存量，不是累计内存费用；execution_ns 是 worker reported 本次执行时长，不是所有上游媒体处理、队列和失败成本的总和。

## 6. 此次交付的实际状态

这是源码调用链审查与可落地 producer 设计，不是新产品能力声明。未写入产品源、未触发模型/训练/测试/CI/H/ref，未对任何旧失败做复现。没有改变 owner、DENY_ALL、canonical 顺序、已跑 Python floor 或旧 Signed32 已完成 194 项测试、而新 Rational32 run 50561642895 仍排队的工程状态。

在环境重建后恢复的固定源原文以本地纯 byte hashing 重核 Git blob SHA1 / SHA256；这只验证身份。此前读取范围保留，不因恢复下载而计为新全文审阅。一次将 canonical_continuation 误放 Agentd crate 的 404 已明确记作 reader 路径错误，实际 Intelligence 路径在三源均闭合。

后续最小代码应先闭合一条真实完成记录 → 原 utility_owner → 原 evaluator 的单向、下一决策路径；测试必须真的经过该 producer/caller，保持缺失全模态资料时拒绝完整组合。详见合同的 8 项回归边界；不把一个可编译类型或方法的存在记为实际部署。
