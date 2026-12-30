# 普通 ObjectiveStart 的生产装配审计

日期：2026-12-30（用户时区 America/New_York）。这是固定源码的只读装配审计；不代表部署或模型质量实验。

## 固定来源

逐文件审读基准为 `12565105917835b452d65ab311a6ec2423223ada`。后继实现以已整合该提交的 `b05b25b1fd5481637bcc5d2122c0f88c82228bd7` 为唯一父基准；该基准还包含现存主线 owner fence、预算与 macOS 测试路径修复，不回退这些变化。逐文件 Git blob、固定链接和搜索范围见同目录 AUDIT_SOURCES.json。

跨分支对照仅限明确固定的 RSI `4c70ce172c273b4acd582653c9253a76ae28609f` 和 robust `f564ad396e3142fa306b6a40305c6c24b33f539d`。GitHub 符号搜索覆盖默认 main `8f76f94205906ce70aeb6d8c558cb5b1524d609b`，不能据此声称搜索了所有分支。

## 1. 普通请求的实际调用链

1. `main.rs` 从已有进程配置启动。intelligence 的三个 authority 参数仅创建 `AgentdIntelligenceProductRunnerV1`；该 CLI 未构造 invocation provider、product policy host 或 evaluation trust。已有 plasticity descriptor loader 也不安装 invocation provider。
2. `config.rs` 的 runner、provider、intuition host 槽默认均为 None。`with_intelligence_invocation_provider` 只接受宿主已拥有的 Arc；请求体不能提供这个对象。
3. `runtime.rs` 克隆配置中的对象，创建真正的 `AgentdState`，随后安装对应 OnceLock。它不会从 CognitiveStore、请求字节或签名摘要推导一个 provider。
4. `ObjectiveRuntimeHost::submit` 保留真实 authenticated publication/readback，然后把原 envelope、profile、context 和同一 Prompt owner 交给 canonical material。原材料不能从 digest 重建。
5. `AgentdState::start_canonical_intelligence` 首先检查产品 intuition host。默认 ServingProfile 为 Production；没有 product-ready host 会明确拒绝。显式 Development 下，只有部分 runner/provider/host 存在仍会因 canonical composition 不完整而拒绝。
6. 完整配置才进入当前 RunStart/Fleet/AuthBus 校验、同一起点/permit 的 provider build、原始三项输入逐值核对、独立 evaluator factory、七 owner runner、产品 policy 与最终 context admission。原始 deadline 不因这些阶段重置。
7. embedded App Server options 已接真实 Cognitive 和 Prompt runtime host。这一装配本身没有创建 canonical invocation provider，也不会把普通 App Server turn 自动变成完整的 ObjectiveStart 学习闭环。

固定源码：[main](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-agentd/src/main.rs)、[config](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-agentd/src/config.rs)、[runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-agentd/src/runtime.rs)、[State](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-agentd/src/state.rs)、[serving gate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-agentd/src/intuition_policy_serving.rs)、[App Server options](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-agentd/src/app_runtime.rs)。

## 2. 七 owner 已执行的算法与尚缺的实际材料

当前 runner 调用真实 owner 算法，并非仅盖七个 receipt；但是宿主必须先提供它们实际消费的数据。

| 阶段 | 已有真实调用/材料 | 普通生产装配仍须提供 |
| --- | --- | --- |
| Objective | 原始 authenticated material；admit_and_compile_objective_v1 | 已由本轮 material 接线提供，继续保持原 publication/Fleet/AuthBus 约束 |
| NDU | evaluate_candidates_with_policy | 当前贡献集合、utility profile、scalarization 和 evaluation policy；不得编造收益 |
| Neuron | sparse_tick；AgentdNeuronOwner 可持有长期 runtime 与 inference.control port | 合法 SparseConfig、真实 tick、前一 checkpoint；普通 daemon startup 没有自动构造该长期 owner |
| Prompt | 同一 live durable Prompt registry 可精确枚举候选；optimize | 对真实已登记候选建立对应的优化请求和当前 model tuple；枚举本身不授权选择 |
| Intuition | decide_calibrated_v2；独立产品 host 验证签名资格材料和提交 Decision | 当前 calibration/OOD/profile、真实 assignment/scoring、签名证据与 ledger predecessor |
| Context | compile | 与实际选中候选、run snapshot 和资源约束一致的 compilation 请求及后续字节交接 |
| Evaluation | 在实际 selection/context 后索取独立签名证据；activated trust/currentness 校验 | 普通宿主的独立 evaluator/session；训练 loss、物理 Completed 或 capture 成功均不能替代 |

`AgentdIntelligenceInvocationProviderV1` 的已有产品 seam 是正确的宿主边界。当前已核对的安装路径没有具体生产 provider；测试中的 observer、拒绝型 probe 或七 owner 夹具不证明生产部署。准确的搜索结论是“在记录的固定生产路径和默认分支搜索中未找到”，不是跨全部分支的不存在证明。

固定源码：[owner inputs/真实阶段](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-agentd/src/intelligence_product.rs)、[provider](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-agentd/src/intelligence_ingress.rs)、[原始 material](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-agentd/src/objective_canonical_input.rs)、[Prompt owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-agentd/src/prompt_runtime.rs)。

## 3. 已有 Cell 消费器及不能跨越的合同

真实实现包括 `CellHeadRidgeUpdatePortV1`、`PreparedCellHeadPublicationV1`、`LoadedPublishedCellHeadV1::load/load_campaign/predict`，以及 `run_authorized_feature_v2` 与 `SequenceReaderProviderV1::run_authorized`。前者已使用真实 artifact owner 的 CURRENT/ACK、冷加载和逐次撤回复验；后两者通过已有 FinalUse、durable control、worker WAL 与数值 receipt journal 执行。不能把这些实现写成不存在。

它们也不能直接互换合同：CellHead ridge payload、sequence Reader head、Sparse tick 并非同一种参数/语义结构。Memory Replay 许可、source principal/purpose、真实语义 owner 的 feature/action/row 声明、Cell/Circuit lease、scope/NDU、FinalUse 和合法 generation 边界必须分别满足。两个非零 source digest 并不构成外部来源授权。

目前仍缺三个实际资源/装配点：

- action-head source/semantic resolver：把当前 Memory/轨迹来源许可和同一 ledger dataset receipt 解析成合法 encoder/projection/action-row 合同。
- 普通路径的独立 evaluator/session：认证 exact payload、完整 request binding、dataset 与数值合同，独立决定是否允许后继消费。
- active-head adoption owner：在合法 generation/journal 边界安装独立选择的版本，使下一普通请求通过真实 feature execution owner 消费；不能把 registry 最新文件当作已选模型。

固定源码：[Cell publication](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-agentd/src/cell_head_publication.rs)、[feature V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs)、[CPU Reader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/12565105917835b452d65ab311a6ec2423223ada/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs)。既有专项审计见 [ORDINARY_RUNTIME_BINDING_AUDIT_20261230_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1348b181d54615afa0bd6aba4c30b104e034c953/research/cell_update_port_20261230_b949/ORDINARY_RUNTIME_BINDING_AUDIT_20261230_ZH.md)。

## 4. 可独立完成的最小入口

RSI 已有 `AgentdIntelligenceBootstrapV1`/`bootstrap_agentd_intelligence_v1`：部署宿主明确提供 provider、authority verifier、activated evaluation trust、policy pins、真实 learning sink 和 shared-terminal owner。它核对 agent/generation、同一个 Arc writer、verifier trust digest 和 activated distribution，再原子写四个配置槽。

可以仅移植 `intelligence_bootstrap.rs`、`config.rs` 的私有安装方法和 `lib.rs` 导出，并沿真实 Fleet、Memory、ledger/witness、artifact owner 和现有签名 runner 夹具做配置回归。它不需要新依赖、Cell V3、wire 修改或默认 CLI 激活。失败必须保持既有配置与 writer ownership；安装成功不能调用 provider 或启动 runtime。

这个后继只关闭部分装配、相同值但不同 writer、错误 trust distribution 的配置缺口。它不实现具体 provider，不证明 production Ready、模型质量、训练收益、外部评价、物理执行或所有 blocker 闭合。

固定移植源：[RSI bootstrap](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/codex-rs/hepta-agentd/src/intelligence_bootstrap.rs)。robust 的 [CommittedRun](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/intelligence_run_binding.rs) 另依赖实际 CellStageV3/scopes/policy source，本次不复制 DTO 冒充该调用链已接通。

## 验证边界

本审计没有启动 Rust、训练或远端计算，也没有改变 provider、Ready 状态或权限。四 seed 冻结云任务仍只保留原 request 的已记录未知状态，没有重新投递。后继源码与待验证测试另记同目录实现说明；原生结果须以统一队列的精确 source SHA 和日志为准。
