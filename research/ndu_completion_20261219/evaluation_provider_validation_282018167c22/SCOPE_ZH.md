# 七 owner 与原候选生产接线增量审阅

## 结论与本轮变更

本轮选择并实现了一个实际的时序接口缺口：在七 owner 流程真正完成候选选择、生成 ContextCompiled 前驱摘要后，才向宿主配置的 evaluator client 请求该次运行的签名评估。此前入口仅接收预先构造的签名，而签名的绑定又要求包含实际上下文摘要。新实现保留原独立信任与签名验证，允许在 EvaluationAdmitted 阶段取得真实绑定后进行一次延迟取证。

六个格式化文件已由 root 发布到 [d987d5f61520cf0c8b075c5b0c5cb02c3016bf5a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d987d5f61520cf0c8b075c5b0c5cb02c3016bf5a)。这项发布提供可接入的生产接口和回归测试，并不表示某个实际 evaluator 服务已经安装、产生了真实评估，或 PR 已合入 main。

## 固定版本与审阅范围

| 对象 | 本次固定身份 | 范围 |
|---|---|---|
| PR 原比较点 | `0a4fd6a33f0fdcb7301765851fd79b1c40e3ea75` | 上轮研究 head |
| PR 审阅点 | `ff0e5fa370c4b22dd374ea56ee904e658d8d8f58` | 新增 5 提交、23 文件，均在 `research/ndu_portfolio_risk_20261221` |
| main 原比较点 | `e487315222cf4c4400308b0c27ab33eb4a667676` | 上次固定生产快照 |
| main 本次读到 | `f3f73e2a24371ddea2d72e50733649bb4c50d298` | 精确根 tree 和相关 Rust 子树核对 |
| 本地验证基线 | `2bc9037ac0111337f283b1df22600023d3ea4415` | 使用 ROG 已有对象建立隔离 checkout |
| PR 与验证基线共同 Rust tree | `13d0bad8184232c42641d935b39486faedc3ce8b` | 完整 `codex-rs` 对象一致；构建配置、锁文件、AGENTS 与 scripts 亦核对一致 |

PR 上述五个提交没有修改生产 Rust。main 增量较大，GitHub compare 的返回仅含 250 条提交、300 个文件，不能视为完整 535 提交的逐文件语义审阅。本轮另外核对了精确根 tree 的 56 个条目：变化限于 `codex-rs`、`research`、`tools`。在 `codex-rs` 的 166 个直接条目中，仅 `hepta-plasticity` 子树变化；agentd、infer-core、worker-host、intelligence、ndu 这些本轮相关实现子树未相对 e487 改变。本结论来自对象比较，不扩大为所有新增研究文稿或工具的语义覆盖。

PR ff0 与旧 ROG 2bc 的完整 Rust tree 相同，因此本轮使用旧对象建立独立 checkout，再覆盖六个精确候选文件。没有检出或复写共享的脏工作区，也没有为取研究历史执行全仓 fetch。

原始工具回包保存在本次工作区 `production_owner_gap_audit_v1_282018167c22/metadata/` 下的 `MAIN_ROOTS.json`、`BRANCH_DELTA.json`、`PRODUCTION_ROOT_COMPARISON.json`、`OLD_ROG_FIXED_ROOT.json`；它们不在本公开结果目录内。本目录发布源码绑定、实际终态投影与完整构建和测试日志。首次本地旧对象查询缺失的 exit 128 记录仍保留；之后采用已保存的固定 GitHub tree 和 ROG 已有对象完成比较。

## 已有七 owner 路径实际做什么

[固定 OwnerInputs 与 ports 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff0e5fa370c4b22dd374ea56ee904e658d8d8f58/codex-rs/hepta-agentd/src/intelligence_product.rs) 已有真实函数调用和相邻阶段摘要核验，不只是结构体名称。其输入来源仍有明确宿主接线责任：

| Owner | 已有实际调用与绑定 | 仍需实际生产来源 |
|---|---|---|
| objective.compiler | `admit_and_compile_objective_v1`，核验目标语义摘要及不授予执行权 | 认证输入封装、profile/context 由宿主提供；不能用任意 wire DTO 替代 |
| utility.ndu | `evaluate_candidates_with_policy`，检查候选覆盖、generation、目标与不可行候选 | 每个贡献值及风险/费用估计的实际采集、校准、时间与版本来源 |
| neuron.runtime | `sparse_tick`，tick 的目标摘要和 NDU 前驱摘要须匹配 | 真实 encoder 到 tick/checkpoint 的提供者；调用 sparse tick 本身不等于全模态生成器已接通 |
| prompt.optimizer | `optimize`，校验目标摘要与权限姿态 | 宿主提供的优化请求、素材及其真实质量证据 |
| intuition.policy | `decide_calibrated_v2`，选择必须属于 NDU 可行集合且 propensity 为正 | 校准、OOD 与候选分配材料的来源及实际有效性 |
| context.compiler | `compile`，核验 objective 和 run snapshot | 真实上下文材料到 CompilationRequest 的装配和最终使用时有效性 |
| learning.eval | 原签名评估验证器检查运行、候选、上下文、owner 与独立信任 | 新增延迟提供者接口后，仍需具体服务实现和生产配置；本轮测试使用固定 fixture |

[固定 invocation 接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff0e5fa370c4b22dd374ea56ee904e658d8d8f58/codex-rs/hepta-agentd/src/intelligence_ingress.rs) 的 `AgentdIntelligenceInvocationProviderV1::build` 是宿主同步接口，返回完整 OwnerInputs。一次受限、固定 2bc 的 `git grep` 覆盖 agentd/src 与 worker-host/src：匹配到的 trait 实现是 `objective_handoff_tests.rs` 中两个 fixture，另有 config/state/trait/export 引用。这个搜索不证明仓库外或其他 crate 绝无实现，也不能据此宣称任意部署均未配置 provider。

[固定 state 接线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff0e5fa370c4b22dd374ea56ee904e658d8d8f58/codex-rs/hepta-agentd/src/state.rs) 将 invocation 与 runner 作为宿主配置项；两者都具备后才走 canonical 路径。实际 `provider.build` 位于 runner 的内部计时窗口之前。新 evaluator 延迟接口并未替调用方解决该上游输入准备阶段的期限和费用核算。

[已有认知材料接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff0e5fa370c4b22dd374ea56ee904e658d8d8f58/codex-rs/hepta-agentd/src/cognitive_context_material.rs) 已绑定一次实际读取与原始 lease，并在最终使用时重验。它不能从 wire 重建、续租或转化为执行授权。本轮没有重复实现这项已有能力，也不把存在该接口视为所有 owner 的真实材料已装配。

## 延迟 evaluator 的边界与兼容性

[新增 provider 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d987d5f61520cf0c8b075c5b0c5cb02c3016bf5a/codex-rs/hepta-agentd/src/intelligence_evaluation_provider.rs) 在实际 Eval 阶段构造 binding。私有 source 通过 `take` 消费，回调只调用一次；预提供签名与 provider 同时出现时，在 worker 启动前拒绝。宿主必须先配置已有 activated trust 才能安装 provider。

`AgentdIntelligenceOwnerInputsV1` 没有增加字段，因此原结构体字面量调用方保持兼容。原预签名路径也保留。新增对象不是请求或 wire 字段，不能自行安装 signer、信任或执行权。

[原签名验证源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d987d5f61520cf0c8b075c5b0c5cb02c3016bf5a/codex-rs/hepta-agentd/src/intelligence_evaluation.rs) 未修改。提供者返回的材料仍经过相同验证；获取材料成功不意味着准入。

新的绝对期限取当前 stage 预算与原 overall deadline 的较早者，并在取证之前、取证之后、原验证之后检查。现有 runner 的 worker permit 仍由实际 worker 持有，避免超时 future 提前释放槽位。任意阻塞实现无法被同步 Rust 回调强制抢占；provider 必须自己遵守传入的 deadline。超时或取消后的结果不会经已经丢弃的接收路径发布，但阻塞计算可能继续占用该有界 worker 槽位。

还有一个刻意保留的接口条件：`EvaluationRequest.candidate_id` 必须先与真实 selected candidate 相同，之后才调用 provider。新接口解决实际 context/receipt 可用之后的取证时序，不自动消除旧输入装配中预声明候选的责任；它也没有动态替换 neuron tick 的 NDU 前驱摘要或其他预构造 stage 输入。

## 原候选 prepare/commit 已有实现

[原候选完成路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff0e5fa370c4b22dd374ea56ee904e658d8d8f58/codex-rs/hepta-infer-worker-host/src/native_generation_exact_candidate.rs) 已包含实际 durable `prepare_native_candidate` 与 `commit_native_candidate`。Emit 使用已有候选的原始输出 bytes、source request、revision 和 digest；不会再请求一次模型生成来冒充此前候选。已有 committed record 的 binding/bytes 必须一致，Prepared 本身不代表成功；commit 期间无法确认的 I/O 会保留 Indeterminate。

因此，本轮没有把“增加 prepare/commit”作为重复开发目标。仍需做的是将真实生产 owner 证据、模型输出候选、最终用途与完整费用使用同一个运行身份连通，并取得实际生产执行验证。

## 完整成本事件账本仍未闭合

现有 canonical receipt 保存 stage、producer、snapshot/predecessor/output 摘要、decision 和 DENY_ALL 权限；`within_budget` 用实际时钟拒绝超时，但成功 receipt 未保存每阶段实际耗时数值。超时门不是完整费用事件账本。

现有 native generation step 明确叫 `modeled_cost_units` 和 `modeled_value`。真实 [AppServer 事件读取](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff0e5fa370c4b22dd374ea56ee904e658d8d8f58/codex-rs/hepta-infer-worker-host/src/native_app_server.rs) 已记录 provider 累计输出 token，拒绝负值及倒退；未观测到 usage 时仍保留未知。该证据不能推导前端输入、encoder、反复候选、控制器、排队、失败请求、FFI、commit 或冷启动成本均已计入。

后续可实施接口应明确事件单位和边界：request/run/attempt 身份、物理开始/结束、观测与模型估计分别表示、未知费用保持未知、收费发生于 STOP 前后的规则、最终使用及失败收尾归属。当前补丁只加入取证时序，不填造这些尚未实际观测的字段。

## 实际验证与仍开放的集成范围

- 实际 `just fmt` 已退出 0，六个候选文件逐字节从 ROG 回收，格式化产生的变化有原版本备份。不是空 changed-only 范围。
- 新回归测试覆盖真实上下文改变后延迟签名的准入、一次调用/完整 binding、错误上下文/不可用/迟返拒绝、信任缺失、双来源冲突、重复配置，以及上游 NDU 不可行时不调用 provider。
- 原包级命令为 `just test --locked -p codex-hepta-agentd --test-threads 1 --retries 0`。1/0 是显式控制，和原 2bc 包级 gate argv 完全相同；不把它们称作 nextest 默认。
- 首次实际 gate job `1a2a05a9648-d253-dd40` 权威 failed/101，0 tests started。隔离稀疏 checkout 遗漏固定的 `docs/modules/MODULES.json`，导致 hepta-fleet 的 compile-time include 失败。完整 103 B stdout 与 75,020 B stderr 保留。
- 仅从相同 docs tree 的既有 Git 对象恢复该 60,117 B 文件；六个候选前后 hash 一致。第二次 gate `1a2a06339e3-d253-de7f` 实际 failed/100：336 项中 333 通过、3 失败、6 skipped。新增四项全部通过；三个原 native capture 用例因隔离 target 缺少 codex helper 失败。该失败及完整日志保留。
- 使用既有原 gate 的 `cargo build --locked -p codex-cli --bin codex` 构建 helper，job `1a2a06a3b3a-d253-df56` 实际 succeeded/0。未改变六个源文件；仅补齐既有测试的可执行依赖。
- 第三次同包同 argv 的 job `1a2a0711446-d253-dffe` 实际 succeeded/0：336 项全部通过、6 skipped；新增四项及上述三个旧用例均通过。nextest 的 111.226 s 只对应其执行阶段，不作为所有构建、工具或产品端到端时延。
- 随后的 `just fix --locked -p codex-hepta-agentd`（既有 recipe 为 cargo clippy --fix --tests --allow-dirty）job `1a2a075ab85-d253-e05e` 实际 succeeded/0。六源 SHA 及整个 agentd tracked diff 前后相同，既有警告全部留在日志；未在 fix 后重跑测试。
- 五次执行均取得真实终态及完整 durable 双流。`ACTUAL_EXECUTION_RECEIPTS.json` 是去除私有控制字段的投影，不冒充原工具回包；十个 gzip 保留所有日志原字节和构建路径，不含工具 nonce/连接参数，原工具回包另行私有保存。
- 首次候选验证开始于 d987 发布之前，第二次是在发布之后。时序分别保留。
- 本地包级验证不等于 GitHub required checks 通过、main 合并、真实模型或 evaluator 服务已联通。

本轮没有修改任何签名验证算法、信任配置、依赖锁文件或认证强度；也没有运行新的训练、全模态生成或性能实验。


## 后继独立 P0 工作

发现 invocation provider 的同步 build 原位于 runner 截止时间与 worker slot 之外。独立候选正在把 build 放入原 blocking worker 池，并以首次入口的 monotonic 截止和原 admission/signature 到期约束 build、prepare 与 run；保留原 wire total 与七阶段配额，不将它们重新签发或缩放。该后继候选尚未格式化或编译，不属于上面的 d987 通过结果。candidate_id 的预声明与实际动态选择必须继续相等；具体生产 evaluator client、七 owner 的真实输入和完整费用事件账本仍需各自集成证据。
