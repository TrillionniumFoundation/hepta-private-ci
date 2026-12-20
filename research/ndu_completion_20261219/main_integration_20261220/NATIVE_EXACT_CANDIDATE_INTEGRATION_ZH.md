# Native 来源的同一候选完成：实际边界与最小接线

## 1. 结论与身份

第 2–8 节保留最初审阅、实施与测试设计时的范围；固定后继源码的实际运行结果见第 9 节。初始本地工具缺失和当时尚未执行的状态不会替代后来的原生回执。

本次只读审阅以 `60527c7f4e0527443b559866a4ae796894dd85f7` 的仓库为起点；该文档后继中的 Rust 基线为正在独立验证的 `33136ec68171a7a074135ac307884652deda8ee6`。本文后续列出的 native-candidate 新代码属于该基线之后的显式增量，不能继承旧固定源的测试结论。没有在这项审阅中运行模型、云任务、普通入口或权限服务。

仓库已经有实际 AppServer native 生成来源，可以把**同一条已成功结束的真实 native 输出**接入独立的内部候选 prepare/commit；现有普通 `RequestRecord` 候选接口不能直接充当该适配器。最小功能块是保留完整 native 来源，再让显式 opt-in 的宿主选择完成原候选。它不需要伪造普通请求、不可变模型 manifest、token 数或授权回执。

这项功能仍不等于普通入口的多模态 encoder、联合生成器、七 owner canonical composition 或实际费用模型已经装配完成。相关产品调用链的先前审阅见 [PRODUCT_CALL_CHAIN_AUDIT_ZH.md](PRODUCT_CALL_CHAIN_AUDIT_ZH.md)。

## 2. 现有来源与不能替换的事实

| 实际源码 | 已有事实 | 对新适配器的约束 |
| --- | --- | --- |
| [native_control.rs](../../../codex-rs/hepta-infer-core/src/native_control.rs) 的 `NativeRunRecord`、`NativeDispatch`、`NativeRunOutput` | 独立 native request/revision、完整派发来源、thread/turn/provider/model、实际输出 String、终态、可选 token 和 owner 观察均持久化 | 从同一 durable owner 读取完整原记录；调用者不能提交一个替代来源对象 |
| 同文件 `settle_native`、`apply_observation`、`NativeRunOutput::succeeded` | 精确来源匹配；未知执行保留占用；成功需要 terminal、Completed、Succeeded、无 stop_reason、ObservedReady 和 correlation digest | 只有 Released 且 `succeeded()` 的来源能进入新准备；历史未验证、失败、取消、未知结果不能升级成成功 |
| [durable_control.rs](../../../codex-rs/hepta-infer-core/src/durable_control.rs) 的 `submit` 与 native `reserve_native` | 普通与 native 请求 ID 不能互相占用；普通 `RequestRecord` 带 assignment/reservation/usage | 不以同一个 native ID 补造 ordinary source，不把 native 并发 slot 当 token 或付费 grant |
| [local_candidate_completion.rs](../../../codex-rs/hepta-infer-core/src/local_candidate_completion.rs) | V1 普通完成验证真实 Completed/Settle、principal、task semantic digest、模型 manifest、assignment/reservation、usage 与输出 | 保持这些校验原样；新来源使用独立模块与 journal prefix |
| [native_capture_journal.rs](../../../codex-rs/hepta-infer-core/src/native_capture_journal.rs) | Native 输出可进入独立 observer capture，capture 需要完整响应空间预留 | 新候选完成不能挤占既有 capture、ordinary candidate 或 neuron receipt 的恢复空间 |

Native 的 `model` 是服务侧字符串，`observed_output_tokens` 是实际可选观察；二者分别不能升级为不可变权重证明和 provider 账单。原记录中的 `ObservedReady` 仅证明对应检查时刻的 owner 状态，不是下一次动作的长期权限。claim-time authority epoch、revocation frontier、witness 和 terminal correlation 原样保留；新本地完成不产生新的外部 effect grant。

Native request 没有 ordinary request 的 `semantic_digest`。新 binding 中 task/profile/decision 的语义对应关系由拥有 generation session 的可信宿主验证；core 验证这份 binding 的格式、来源 principal/revision 和精确输出，再持久化整个绑定。不能声称 core 从 prompt 的摘要自动证明了任务正确性。

## 3. 当前 native generation 的具体分叉

[native_generation.rs](../../../codex-rs/hepta-infer-worker-host/src/native_generation.rs) 中现有 V1 `AppServerModelDriver::run_generation` 对 Refine **和** Emit 都调用真实 `self.run`。Emit 是一次新生成，随后才验证投影状态与封存输出；它并不是提交上一次 Refine 的原字节。

[native_generation_profile.rs](../../../codex-rs/hepta-infer-worker-host/src/native_generation_profile.rs) 使用至多八个固定 JSON 字符串字段、至多 256 个状态和 16 KiB 输出上界。投影检查的是字段结构与长度；初态和转移/收益/费用来自显式 profile，不是学习型 encoder 或语义质量校准。合法 profile 至少有一个必需字段，初态不能凭空作为完成候选。

因此 opt-in 必须为“完成已有候选”指定与旧“再次生成”不同且明确的行为。宿主需保存最后一次真实来源 ID/revision 与原输出，先验证当前 Emit 决策、候选投影、任务/profile/session/version/摘要，再调用新 core port；不能在旧 profile 的费用/转移解释不变时悄悄换动作含义，也不能把费用改成零来制造最优性。

## 4. 最小 core 接口与生命周期

新增模块路径为 `codex_hepta_infer_core::durable_control::native_candidate`。所有 digest 沿用既有 64 字符小写十六进制 String 边界；没有引入替代身份或权限类型。

| 类型/方法 | 内容 |
| --- | --- |
| `NativeCandidateBindingV1` | run_id、principal_id、session_id、decision_version、decision_digest、task_digest、profile_digest、source_request_id、source_revision、output_digest |
| `NativeCandidateRecordV1` | binding、owner 自行复制的完整 `NativeRunRecord` source、preparation_digest、原 output_bytes、Prepared/Committed phase |
| `prepare_native_candidate(binding, output_bytes)` | 返回 `Result<NativeCandidateRecordV1, Error>`；只接受同 owner 当前精确成功来源，不调用模型 |
| `commit_native_candidate(run_id, preparation_digest)` | 返回同类型；未提交准备必须仍匹配当前来源，写入独立 Commit 后才返回 Committed |
| `native_candidate(run_id)` | 返回 `Option<&NativeCandidateRecordV1>`，用于恢复查询；不派发模型 |

来源复制和 preparation digest 包含完整派发/观察快照与实际 bytes。`observed_output_tokens=None` 保持 None；本地完成没有新生成 token、付费金额、普通 reservation、模型权重或 encoder 身份字段。候选最大 16 KiB，准备和提交使用原 owner 文件、独占锁及写入失败后不可继续写的机制。

准备成功后精确重复请求返回原记录；不同绑定或输出拒绝。Commit 的来源快照必须仍等于 durable native map 的当前记录；例如准备后补充 usage 导致 revision 变化，旧准备不能继续封存。已经 Committed 的相同 preparation digest 可以幂等回读历史 receipt，不把后来的来源信息重新写进旧 receipt。过期的 Prepared 保留为未完成事实及其容量预留，不伪装成撤销、成功或新授权。

恢复顺序为先 replay 原 native 来源，再 replay 独立候选 Prepare/Commit；每个事件依赖它在 journal 中的真实前序。无 source、非成功 source、错误 bytes/digest、重复冲突或提交时源快照改变均拒绝。普通 V1 journal 的来源检查和 schema 不变。

追加预算需要同时包含 capture response、ordinary candidate commit、neuron receipt 和 native candidate commit 四项。每个 writer 传入自己的**下一状态**预留以及其他三类当前预留；open 结束检查四项总预算；native dispatch、capture Begin 和两种 candidate Prepare 的额外派发/终态 headroom 不能遗漏新类别。

## 5. 宿主可执行输入与权限边界

实际 native 运行仍需要原 AppServer/Agentd 服务、选定真实模型、当前 worker generation/owner 状态、独立 final-use authorizer 及其实际配置、durable journal、任务和显式 opt-in profile。新候选 port 不负责取得或伪造这些条件。任何实际新派发仍须遵守当前 owner/health/generation 和 final-use 合同；历史 ObservedReady 不可充当未来派发的 grant。纯本地 seal/readback 不增加模型派发、外部发布或新 effect，也不另造 final-use approval。

core 函数只写内部候选状态，不发布给外部系统、不重新执行 provider、不签发 effect 权限。worker-host 接线及其恢复/失败处理必须单独审阅。现有 CLI 对 output-generation profile 与 canonical intelligence/context 组合的限制仍有每步绑定依据，不由本增量删除。

## 6. 为什么普通 ModelDriver/canonical 路径不能直接充当现成来源

### 6.1 `GatedHeadCpuDriverV2::run` 的 FeatureContract

[model_worker_gated.rs](../../../codex-rs/hepta-infer-worker-host/src/model_worker_gated.rs) 中实际非测试 `ModelDriver` 实现的普通 `run` 无条件返回 `Error::FeatureContract`。它支持另一个 `NeuronFeatureDriver` feature 运算边界，不是生产文本生成 provider。SequenceReader provider/host 也在 feature 范围内；`run_existing` 需要已有 Assigned 普通请求，并不负责生成路径的 submit/reserve/assign/token settlement。

因此不能把已实现的 CPU head/SequenceReader 或测试 LinearDriver 写成通用 native 生成已启动。新适配器复用的是上文真实 native AppServer 路径，未填造这个普通 ModelDriver 缺口。

### 6.2 Canonical invocation provider 的真实输入

[intelligence_ingress.rs](../../../codex-rs/hepta-agentd/src/intelligence_ingress.rs) 提供 `AgentdIntelligenceInvocationProviderV1::build(identity, RunStartRecordV1)` 注入口；[config.rs](../../../codex-rs/hepta-agentd/src/config.rs) 和 [state.rs](../../../codex-rs/hepta-agentd/src/state.rs) 需要同时装配 provider 与 runner，并复核 durable run 与当前 fence。本仓库本次检索未找到非测试 concrete invocation provider，不能把 setter 的存在写成已安装。

实际 build 需要原 objective source/profile/context、utility contribution/profile/scalarization/policy、sparse config/tick/checkpoint、prompt request、calibrated intuition request、context compilation request，以及当前 evaluator 信任下签发且绑定实际 predecessor/candidate 的 evaluation。`RunStartRecordV1` 的 canonical objective bytes 与授权/入场/快照信息并不包含这全部七组输入；canonical objective projection 也不能逆推出原 `ObjectiveSourceEnvelopeV1` 的 provenance/locale/trust/observed_at 等字段。

下一步若实施普通 provider，须有真实 owner artifact store 和独立评价材料来源，保留同一次 owner 生命周期与前序摘要。不能用测试签名、预设回执或任意填充结构替代缺失来源。这是与本次 native exact-candidate 适配不同的功能块。

## 7. 实施与验证状态

第 4 节 core 增量已经写入当前工作树，公开接口按上述类型固定。新增 `native_candidate_completion.rs` 和独立 `native_candidate_completion_tests.rs`；`durable_control.rs` 挂载模块、恢复状态和第四项容量预留；`native_control.rs`、`native_capture_journal.rs`、`local_candidate_completion.rs`、`neuron_feature_journal.rs` 仅在既有追加/预留路径计入新项。普通 V1 的来源检查没有修改。

既有 `journal_reservation_merge_tests.rs` 扩为四类混合记录：恢复后分别完成四类，要求只释放各自预留；接近总容量时拒绝挤占任一预留，但各终态仍能消耗自己的预留。新增三个独立测试覆盖真实 core 生命周期 fixture 的精确字节/None token/prepare-reopen-commit、错误来源及输出拒绝、source revision 更新后 live commit 与 journal replay 都拒绝；已提交历史 receipt 在后续 usage 更新后保持幂等。fixture 是明确的本地数据，不构成线上 provider/authority 证据。

core 侧使用各自明确命名的普通/native 候选 namespace；新模块不改变普通记录 schema，也不把两个完成接口互相转换。core 增量已发布于 `1161e21b71a45a087bb614cb9414fc4da6c1772a`。worker-host 的 opt-in profile/CLI/decision 接线也已写入，主代理与另一协作者完成独立静态审阅；运行结论仍须等待新固定源码的原生 gate。

本地 `just fmt` 实际返回 exit 127：环境没有 `just`。已做逐调用点静态容量核对和人工格式审阅；`git diff --check` 与本文 11 个本地相对链接检查通过。没有运行 Cargo、模型或远端任务。新增 Rust/回归在统一固定源码和原生 gate 前不声称编译或运行通过；旧 331 固定源的测试结论不覆盖这项新源码。根报告、Git 发布和后续原生结果由主代理统一处理。

## 8. 已写入的 V2 宿主行为

`NativeGenerationProfileV2` 使用显式 `schema_version: 2` 和 `completion_mode: "seal_observed_native_candidate"`，内含完整 V1 结构配置。整个 envelope 的摘要在首次 Refine 之前进入实际 prompt 和最终 decision binding；业务 request ID 与 decision version 继续决定稳定请求 key。模式、任务或 utility 参数变化不能通过换 key 隐藏成新业务调用。V1 的 `run_generation` 函数体保持原样，CLI 按明确 schema 分派。

新 `run_generation_exact_candidate` 对 Refine 使用原 `self.run`，保存成功来源和控制器的 after-snapshot。Emit 再次核对候选投影、原字节、session/version、principal/generation/model、当前来源及决定摘要，执行同一 owner 的 prepare/commit。其 `execution` 为 null，独立 `completion` 字段保留真实原来源和 Prepared/Committed phase；没有额外 provider 执行、token 消耗或新外部交付权限。

Committed 回读在验证此次重建 binding 后保留历史 source/revision；后来的 usage 更新只出现在最新 Refine 观察中，不能改写历史 receipt。Prepared 来源改变则拒绝，继续保留未完成状态和预留。commit 尝试后的错误保守报告 Indeterminate；这一分类不表示每一种错误都已证明存在持久化不确定性。

现有 CLI 回归的执行与重开矩阵为九个 generation 命令场景，另有一个超限 profile 的拒绝命令，共十个 worker 子进程。设计要求三次 mocked-provider/final-use 调用（V1 两次、V2 一次）：包括重开、Emit 无执行、commit 后受控 usage 更新、双向模式混用，以及 utility-only/task 变化时日志和 provider 调用数不增加。该矩阵后来已在固定 054cc 的实际运行中通过，范围见第 9 节；mock provider 的功能回归仍不能计为线上模型质量或生产权限服务验证。

## 9. 固定 054cc 的实际验证与后继修复

功能源码为 `054cc78a4c32295b627f464f465b5c44ebefd54d`，tree 为 `f060280a92bba94f7b4be2ef5ddb76e6cba2e198`。前序独立 48964 检出已实际完成三包 `just fix` 和前后 scoped `just fmt`；产生的四处机械排版已成为 054cc。随后 helper 正常构建一次返回 0；493 项输入和 helper 在 gate 前后保持一致。没有以静态阅读或 Clippy 的 test target 检查替代 Rust 测试。

| 实际执行范围 | 结果与含义 |
| --- | --- |
| 三个新增 native-candidate core 用例 | 全部 PASS；覆盖原字节与未知 usage、准备/提交/重开、错误来源拒绝、来源更新对 live/replay 的限制及已提交历史回读 |
| CLI 主组合 | PASS，13.787 秒；九个 generation 场景加一个容量拒绝命令，确实走完三次 mock provider/final-use、V2 Emit null execution 和各冲突/日志断言 |
| CLI help、缺失 profile schema | 两项均 PASS |
| 两包整个 gate | 329 项运行：325 PASS、2 FAIL、2 TIMEOUT，另 1 skipped；不能记为整包通过 |
| 四类 journal 组合两例 | 在共同 fixture 的 native dispatch 前置条件 FAIL，尚未到达组合断言；后继 17949 补五项来源字段，修后结果另记 |
| 两个既有容量边界用例 | core pending receipt 和 host full metrics WAL 分别在 60.009/60.019 秒 TIMEOUT；没有内部阶段数据，根因未定 |

两项组合失败均为 `InvalidIdentity("native codex extended dispatch binding")`：fixture 已含 witness/frontier，却遗漏同组 admission/home digest、connection、session、deadline。`17949d41a1f1fe599bc1b4571c43574309f7a50a` 仅补齐这些测试输入；生产校验、所有原断言、工作量与时间限制未改。原 054cc 失败保留，不用后继结果重分类。

证据入口：[准备](native_gate_20261220/native_v2_preparation_20261220/REPORT_ZH.md)、[helper](native_gate_20261220/native_v2_helper_20261220/REPORT_ZH.md)、[静态门](native_gate_20261220/native_v2_static_review_20261220/REPORT_ZH.md)、[两包完整结果](native_gate_20261220/native_v2_infer_20261220/REPORT_ZH.md)。普通 canonical provider 的真实七组 owner 输入、encoder 和全程实际费用装配仍需独立完成。
