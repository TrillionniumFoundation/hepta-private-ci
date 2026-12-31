# Trillionnium-Chain / Hepta：固定 506 主线审计增量

审计标识：a053 / V58。用户侧日期采用 2026-12-29（America/New_York）；源码路径、提交和原回执中的日期保持原值，不据其推算持续工作时长。

## 结论

Trillionnium-Chain 有详细技术开发文档，Hepta 已有普通 Worker 轨迹捕获、持久学习提交，以及显式的停止头部发布、查询和历史恢复路径。已有成果仍不能组成经验证的去中心化持续演化最终层：普通下一请求的真实 Cell 消费与采用、跨来源质量保持、独立运营者的数据保留、完整成本和生产共识资格分别有未闭合条件。

Chain 固定主线为 `660e56ddb933c9a30740599d86ea932d07dc6f5e`。权威配置中的 `runtime_implemented=false`、`work_profile_qualified=false`、`active_consensus_implementation=null`，以及生产、公开测试网和发行资格为 false 的记录保持。详细开发计划规模不能换算工程完成百分比。[Chain 配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/consensus-mainline.json) · [开发计划](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)

Hepta 本轮固定主线为 `5062087888e095631bcf48bd84d299dbfef5f3e9`。相对 `59dbd4fab62684ea17d7f4590e3ecc58f790c009`，完整变化叶子为 **965 项：930 新增、35 修改、0 删除**，其中 core 36、research 470、tools 459，ahead 139 / behind 0。三个 CSV 保存逐路径前后 blob 身份；完整路径枚举不等于全部正文已经语义审阅。

## 本轮已经完成的工作

| 工作 | 已取得的事实 | 验证范围 |
| --- | --- | --- |
| 核心增量源审 | 36 个当前 core 文件及 19 个旧文件全文；另 11 依赖与 9 研究文档，共 75 份、668,925 B | 固定来源源码与保存资格对账 |
| 原 typed R0/R1 发布 | 22 文件经真实格式入口和七个提交发布至 a70b3b9；逐文件完整回读 | 指定研究分支，未合 main |
| 字节门机械回归 | 三个固定旧基线候选的新 11 项回归一次通过，33 事件、8 输入前后相同 | 本地模型序列化与 adapter 替身，native/Owner/network 为 0 |
| 新 506 model 重定位 | 保留上游 2 MiB、正长度及原错误语义，加入早期行数与行宽检查；五项新测试一次通过 | 15 事件、6 输入前后相同；无 adapter/native/Owner/network 调用 |
| Cold CLI 对 506 合并 | 16 个候选源码文件，保留当前 authored/history/comparison 与原 R2 只读恢复 | 44 个 cold 相关测试定义；未编译、未执行 |
| 停止策略全成本推导 | 七个保存先验的成功率、期望观察数、价值及额外费用边界已核 | 固定模型和固定策略；真实费用与自然收益未测 |
| NDU 状态纠正 | 已读取较晚 F64 residual32 V2 完成记录，32 调用为 10 返回、22 预期拒绝 | 原科学 V1 失败和两个只读收集失败均保留 |

[已发布 R0/R1 完整目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1)。本目录只新增审计文档、成本推导和路径清单，不发布未验证的运行时补丁，也不增加原资格中的调用数量。

## 普通执行链的准确完成度

普通 `native_cli_shared_learning` 已调用 `run_intelligence_with_durable_learning`。后者已有 request 持久化、Observer 提交、完整签名响应持久化和 Commit。不能再把这段写成“没有普通 capture 源码”。新 authored publication/history、lattice query、stopping comparison 均有显式 CLI 分流；这些分支在默认 AppServer 运行路径之前返回。[普通接线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-infer-worker-host/src/native_cli_shared_learning.rs) · [durable learning](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs) · [Worker 分流](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs)

仍缺少同一普通业务流水的证据：实际轨迹形成数据集，独立评价与 Selector 准入，当前授权下选择具体 Cell artifact，下一普通请求真实消费，FinalUse 绑定该消费，再由 Credit 完成可对账结算。AppServer 当前 model 字段是 provider model 字符串；把停止头部参数放进字符串不能证明执行器消费了该 Cell。

`SelfEvolutionUnixTimeV1` 已实现一次 Unix 微秒取样及毫秒投影，并对旧 API 保持兼容。普通 Owner 尚无该新准备接口的 caller。账本毫秒和评价信任微秒必须保留各自原始签名语义；换算时间数值不能沿用一个不匹配字段的旧签名。[时间桥](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-intelligence-eval/src/self_evolution_time.rs) · [选择接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-intelligence-eval/src/self_evolution_selection.rs)

## 质量与研究结果

原 regime panel 的 2,560 条记录来自 1,280 个镜像对。十族整体相对 base 为 +0.859375 pp，但 simultaneous overall 下界是 **−8.3207900536 pp**；Markov 和高 hazard 两族相对 fast 分别为 −4.6875 pp、−3.90625 pp，原保持门失败，adoption 仍为 false。NLL 改善不能替代原终端决策指标。[完整独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/research/cell_system_review_20261231/REGIME_PANEL_INDEPENDENT_REVIEW_ZH.md)

较晚 dual-native 的 15 次固定调用、arbitrary-prior 的有限策略比较、R15 金融字段实验、R16 保存算术复核和 NDU V2 数值完成记录各自有独立范围。它们不能覆盖失败 panel 的旧门，也不能累加为新的自然任务样本。R17/R18/R19 的推导、源码和数值状态按各自记录区分。[当前研究矩阵](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/research/cell_system_review_20261231/CURRENT_RESEARCH_STATE_MATRIX_ZH.md)

F64 residual32 V2 的较晚完成记录明确记载：32 个合成 supplied-word 调用，10 正常返回、22 预期拒绝；科学执行 1 次、科学重试 0，独立 reader 3,326 检查，神经网络和 native 调用均为 0。此前 V1 的第 8 次调用超时及后续两个只读收集失败仍是历史事实。V2 不能据此声称自然模型校准、真实成本或一般组合最优性已经闭合。[V2 完成原文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/research/ndu_portfolio_continuation_20261229/f64_residual32_completed_actual_v2/reviews/ROOT_ACTUAL_ACCEPTANCE_V2.json)

## 性能的实质约束

固定先验 1/2 的长期停止策略将目标价值从 413/512 提至 393/448，同时把期望观察数从 19/8 提至 39/7，观察数量比为 **312/133**。更多有效信息有代价，不能只凭目标价值增加声称整体 Throughput 增加。[七先验原记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/research/hcsn_binary_stopping_field_20261231/arbitrary_prior_qualification/QUALIFICATION.json)

同一额外单位观察费用 κ、其他期望费用差 ΔF 下，固定策略的净增益为

`ΔJ = ΔV − κΔT − ΔF`。

费用必须换算到同一目标单位，并避免与原 c=1/64 重复计费。完整推导、七先验精确表和不同策略单位成本的情况见 [NET_COST_CONDITIONS.md](NET_COST_CONDITIONS.md)。

R1 的索引减少了选中片段前的 metadata 扫描，但构造索引仍有成本。九组原时序均保留；q>1 的重复批次摊销是条件性外推，不能称为额外实测。模型质量、Owner 激活、网络、验证、持久化、取消和失败成本仍须接入同一个业务计量口径。[R1 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/FINITE_RESULTS.md)

## 数据面与总体架构

按内容定位、不可变分块、多源获取适合作为 Cell 权重数据面。一次模型加载必须固定 release 根，并取得完整类型依赖闭包：张量角色、dtype、布局、路由器、tokenizer、量化参数和 runtime ABI 共同决定可加载对象。字节集合足够大、发现了 peer 或已有若干 Cell，均不能替代完整依赖闭包和当前使用授权。

建议保留现有 typed codec、内容身份、持久 intent、原 witness、Owner 生命周期与 CAS。把候选编辑、独立评价、权重可用性、链上排序/结算和本地采用作为独立计量边界，并用明确版本与用途身份连接。训练本身保持分布式；每个节点的当前采用由原本地授权控制。

Chain 当前已有 TCA3 完整版本持久保留根、普通 Node/M12 接线与 rooted GC；DHT 也已有最多 8 查询/32 peers 的有界 IPv4 多跳实现。旧文档中“尚无完整版本 owner”或“一跳”的文字不能覆盖现有源码。详细字段与接线边界见 [BT_INTEGRATION_SCOPE.md](BT_INTEGRATION_SCOPE.md)。

已有固定 LAN/断源/typed 恢复 profile 不证明公网独立运营者和长期数据可用性。普通 Hepta 的 NPZ 格式接入、活动任务向保留 owner 登记未来读取需求，以及独立可取得性仍需闭合。进程内 Arc 不证明远端块可取得，但磁盘 GC 也不会让已经完整复制到独立 RAM 的模型自动成为悬空指针。分发、保留、授权和实际模型消费分别需要原始证据。

## CI 与后续执行

Hepta 506 的 postmerge-ci 53046272863、blocking-ci 53046272864 均为 cancelled；required job 164259121700 也取消。Chain 660e 的 trnm-required-baseline 51581706042 为 failure，CodeQL 51581706300 取消。本轮只读原状态，没有把取消解释为通过或补跑任务。[Hepta CI](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53046272864) · [Chain CI](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51581706042)

本地执行器短暂恢复时，已完成新五项 model 的唯一机械运行并保存完整输入、输出与根对账；随后再次离线，HeptaRuntime tunnel-client 仍断连。新 model 与两个 adapter 的候选代码尚未发布，真实格式门尚未取得；Cold CLI 的 506 合并候选为 SOURCE_ONLY，仍需正式工具链资格。原 unknown 请求保持原身份，不以新请求覆盖。用户已授权持续推进；这些状态是实际工具与证据边界，不是要求重复授权。普通入口、独立公网与跨来源稳定收益仍沿原闭合条件验收。

后量子工作继续限定为标准组件集成、版本合同、编码、轮换/撤销、持久恢复及跨实现功能互操作。现有证据不支持宣称整条生产链已完成抗量子迁移。密码分析、原语硬度和量子攻击算法研究不在本次工作范围，相关未执行项不登记为通过。

## 覆盖清单

- [CORE_CHANGES.csv](CORE_CHANGES.csv)：36 个 core 变化叶子。
- [TOOLS_CHANGES.csv](TOOLS_CHANGES.csv)：459 个 tools 变化叶子。
- [RESEARCH_CHANGES.csv](RESEARCH_CHANGES.csv)：470 个 research 变化叶子。
- [EVIDENCE_AND_INTERFACE_GAPS.md](EVIDENCE_AND_INTERFACE_GAPS.md)：具体来源、历史资格和缺口。
- [BT_INTEGRATION_SCOPE.md](BT_INTEGRATION_SCOPE.md)：Chain 已有保留与发现实现、普通 Hepta 的格式及生命周期边界。
- [MODEL506_FIVE_ACTUAL.json](MODEL506_FIVE_ACTUAL.json)：新五项机械运行的有限结果与原件身份。
- [PUBLICATION_MANIFEST.json](PUBLICATION_MANIFEST.json)：本文档集的内容身份与范围。
