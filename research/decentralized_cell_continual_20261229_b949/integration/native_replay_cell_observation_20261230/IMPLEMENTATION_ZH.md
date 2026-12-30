# Native Replay → 当前 Cell head 的候选更新接线

## 固定范围与状态

代码基底为 `37d9dfa6d032a1a324ead3c2e4ffa88ef61af3b4`；完整源码固定在 `2f8a1736ebfe3b6e5a06443e437024a9c60ceec7`，tree `17c121e2c76c3d0213848c0bd9de9df425e92ff5`，独立分支 `feature/native-replay-cell-observation-20261230-b949`。本目录后继只补文档，源码身份以上述提交与下表 blob 为准。

已完成的是显式宿主入口：原 Native observation 的 opaque Replay、原 durable record、一次真实 SharedEncoder owner 调用和严格 trajectory parser，接入真实 artifact/bundle/semantic/current-head owners 与既有 writable Cell owner 的 ridge candidate 生成。没有更换旧 parser/契约、重贴 generation、安装默认 CLI、授予用户数据许可、发布或采用新权重。

**Rust 编译、该 integration target、just fix/fmt：NOT_RUN。** 源码逐文件远端读回只证明发布内容一致；这里没有新增模型质量实验、训练优势、独立评价或收益结论。原四种子云请求保持原身份，不重新 execute；它的运行状态属于独立科学证据，不能以本接口测试替代。

独立静态审查发现原 `CellParameterBundleOwnerV1::current()` 返回 Option，而初版两处误按 Result 使用：生产 host 的 map_err 与 fixture 的 Option `?`。已按原 API 修正为明确的 empty-bundle 错误；原 owner 返回类型和拒绝条件未变。这是源码类型缺口修复，不是原生编译通过记录。

## 实际数据和权限链

| 阶段 | 具体入口和真实对象 | 本步保证 |
|---|---|---|
| 原捕获与 Replay | `NativeObservedTurnV1` → `NativeStoredTurnV1` → `NativeReplayTurnV1` | 实际 Source/Memory 写入、明确 Replay consumer/workspace/purpose、原 revision；DTO 不恢复原 observed capability |
| 本次请求到特征 | `NativeReplayTurnV1::observe_cell_head` | 原 opaque capture 与实际 DurableInferenceControl record 逐字段相等；真实请求输入、当前 Encoder owner generation、batch request_id/input_digest 一致 |
| 当前参数语义 | `CellHeadObservationHostV1::current_contract` / `declaration` | 使用实际 CURRENT/full V2、bundle 三部件、head/prior、独立 selector 及明确有序 action row |
| 数值候选 | `NativeReplayCellObservationV1::propose` → host → 原 `propose_cell_update` | 原 writable-owner、scope/definition/frontier、role/mask/budget 检查；实际 ridge port 产生完整 retained candidate |
| 完成后读回 | Source owner + current semantic/head + Cell snapshot | 失败仍返回失败；保留已发生 Encoder/solver 工作，候选无效果权限 |
| 后续发布与采用 | 仍需原 publication/adoption/final-use owners | 本入口不自动执行这些步骤，不把 artifact selection 或 source Replay 变成新权限 |

Native 记录还显式要求 `record.request.payload_digest == binding.source_admission_digest.to_string()` 与 `dispatch.model_provider == output.model_provider`。前者与原 Native reconcile 的 source-admission invariant 一致；后者保留原 settle 的 provider invariant，并在 observation join 中复验。相同 request ID 的不同来源记录和异值 provider 不能替代原捕获。

输入 profile 是独立版本的完整 TurnStartParams UTF-8 序列化：每个 byte 转为精确 Q24 byte/256，最大 4096 bytes；超界拒绝，无截断。terminal label 只经原严格 trajectory parser 成为 one-hot target，不进入特征输入。这是有界字节输送语义，**不是自然语言 tokenizer 或已加载 foundation model**。实际生产 backend 必须明确接受它并保留原模型/权重/权限绑定；任意 SharedEncoderDriver 和非零 encoder digest 不能证明其已执行被声明的权重。

真实 Encoder owner 生成的不可变 batch 必须匹配当前 encoder digest/generation。请求和 batch 身份都在本次调用构建并复验，不接受调用方重贴 generation。source occurrence 的 namespace 使用原 source owner 和 teacher worker generation；目标 head 升代不改变该原 occurrence。这里是当前 head 的单代 fresh-anchor 路径，不是 fixed-anchor campaign；旧统计不能贴上新契约继续训练。

## Cell owner 等待后的到期边界

host 的来源检查与实际 Cell owner 同步 I/O 之间会有等待。仅在等待前检查许可，会让刚刚到期的 Replay 进入求解。新增内部 `SourceWindowPort` 在原 `propose_cell_update` 完成 writable-owner 和 snapshot 检查后、调用真实 ridge port 或 exact retained readback 之前，用重新读取的真实 Unix 时间调用同一个 `SharedExperienceUseV1::revalidate_time_window`。

该检查不会生成新许可或替代异步 source policy/revision 复验。原 source owner 仍在工作前后读回；完成后还重新验证 current semantic/head 和实际 Cell scope/definition/frontier/writer epoch。没有跨 Source、artifact 与 Cell owner 的全局锁；发布/采用/最终效果仍必须在其实际 owner 边界重验。同步求解已发生的工作不能撤销，失败的成本不能清零。

exact candidate 缓存只属于此进程内 host，最多一项。同 proposal ID 的完整 request、declaration 和 statistics 必须一致，原 owner fences 每次仍执行；changed frontier 不因缓存而放行。它不构成 durable source-exposure、跨主机去重或训练收益账本。

## 工作量与错误

Encoder 后任何失败都带 `NativeCellEncoderAttemptV1`：一次 owner 调用计数、实际 elapsed micros 和完整原请求 bytes。它不是 GPU kernel 数、provider 账单或整个训练工作的成本。进入 ridge port 后的 solver 成本沿用原 `CellHeadUpdateAttemptCostV1`；在最后 source-window gate 被拒绝而未进入求解时，该 solver cost 为 None，而前面的 Encoder 成本继续存在。

dataset_bytes 是原 Memory document 的 exact content bytes，不计入模型权重、特征/Gram buffers 或整进程 RSS。opaque observation 与 proposal 明确返回 `AuthorityPosture::DENY_ALL`；publication lineage、feature/trajectory 数据和数字摘要不代替来源授权、语义正确性、独立评价或采用许可。

## 待执行的真实回归

新增 target `native_replay_cell_head`，一个测试函数 `actual_native_replay_reaches_current_head_and_writable_cell_update_owner`，复用实际 `native_capture_driver_host`、真实 source-built Codex CLI / App Server / Agentd、DurableInferenceControl、Memory Source/Replay、artifact CURRENT/selection/bundle 和 CellPartitionOwner。response provider、数值权重/组件、签名密钥和 byte-mean driver 是明确测试夹具，不能宣称 production model 已装配。

同一集成函数覆盖以下不同路径；这不是已通过的测试计数：

- 两次实际 Native 请求：有界原始请求和完整超过 4096 bytes 的请求；检查确实只发送两次 provider 调用，超界输入在 Encoder 前拒绝。
- 原请求完整 Q24 input、request_id/input_digest/generation 与 actual SharedEncoder batch 一致；负例包括异源同 ID 的真实 journal、原 settle 拒绝的 provider/output 不一致，以及一致但属于另一 provider 的记录。
- 错 consumer/workspace、Replay parameter scope、旧 Encoder generation 均在 driver 前拒绝；真正 driver 拒绝和未知 label 留存已发生 Encoder 成本。
- 当前 artifact/semantic/完整 bundle 和实际 Cell definition/state owner 到原 ridge 的合法候选，generation 正常升代；action row 明确绑定，fixture 故意交换 activation_index，避免混为 row。
- 相同完整 proposal 重取为零次新求解，完整 receipt 相等；异值 dataset bytes、同 ID 改预算、真实 source frontier 改变均拒绝。
- 实际来源撤回和短时间到期拒绝旧 cap；source-window support 委托真实 Cell owner，仅在第二次 snapshot 等待真实 expiry，验证两次 snapshot、一次 Encoder owner 调用、零次进入 solver。没有伪造时间、Ready 或批准凭证。
- 更新不增加 artifact registry，不修改实际 Cell state；后续 publication/adoption 保持显式独立。

复用统一资格环境的真实 CLI 前置及既有 V8/工具链 pins后，最窄新命令为：

```sh
just test -p codex-hepta-agentd --test native_replay_cell_head
```

所有仓库原生测试经 `just test` 入口，不直接使用 cargo test。本文件先前的直接 cargo 建议已更正，未按其执行。运行目录是 `codex-rs`；`HEPTA_COGNITIVE_TEST_CODEX_EXE` 若被设置，必须指向同一固定源码构建的真实 CLI，不能用回显脚本代替。fixture 原有短 socket 路径规则不变。本次没有创建队列或重复投递 e468 Mac 原请求。

必要测试完成后再按仓库 AGENTS 执行涉及 crate 的最终 just fix/fmt；最终 fix/fmt 后不再重跑测试。若它们改变源码字节，分别保存受测 SHA 与格式化后 SHA，不把未执行的最终字节记成已测。测试支持均独立文件；宏使用当前 Agentd 直接依赖中可用的 `std::assert_eq!`，没有为风格加入依赖。

## 源码清单

本后继 15 个 Rust 文件；相对基底另有本目录文档。没有 Cargo/Bazel/第三方依赖变化，worker → Memory 依赖是已在 e468 单独批准/合入的既有边。

| 路径（codex-rs 下） | 固定 blob |
|---|---|
| `hepta-agentd/src/cell_head_observation_gate.rs` | `512cf02ba85f5bcb88fb79a863b0ef242627908e` |
| `hepta-agentd/src/cell_head_observation_host.rs` | `0a70e836b9ec9db493a320379a4e2aaa69662a20` |
| `hepta-agentd/src/cell_head_observation_types.rs` | `e7341392ec7aa059c9a5cc70ea5985479890d134` |
| `hepta-agentd/src/cell_head_semantic_owner.rs` | `7e57ffcea2e74b380393f212ced44a8355eb6083` |
| `hepta-agentd/src/lib.rs` | `90a23464d2b32e81e6deb8227a5ecb9f1c398d33` |
| `hepta-agentd/tests/native_replay_cell_head.rs` | `526c0a09009e225061d15e01aec93913b26e3b05` |
| `hepta-agentd/tests/support/native_cell_artifact_fixture.rs` | `0540b35e2813a55914eee54b21c1bc5491166880` |
| `hepta-agentd/tests/support/native_cell_observation_checks.rs` | `f7cf2415d7bca777e5369385890540c02dd9702a` |
| `hepta-agentd/tests/support/native_cell_owner_fixture.rs` | `6f8e4ed8314e52dbb5b1d45ab4d49bd8926f922d` |
| `hepta-agentd/tests/support/native_cell_source_window.rs` | `851c1d9007db600015e206eab0f0050df6c288f5` |
| `hepta-infer-worker-host/src/native_app_server.rs` | `28c4230cb704eb12b1896dc793572d1204d41a49` |
| `hepta-infer-worker-host/src/native_cell_head_proposal.rs` | `58012a378ba6e7185b0f21694ea3ab95835d7bc9` |
| `hepta-infer-worker-host/src/native_cell_observation_binding.rs` | `189e3b103ffb84699e3c32d12eb2134c5cbbb457` |
| `hepta-infer-worker-host/src/native_cell_observation_error.rs` | `b3ad905e393ed96bcb64b1a559dfe8fb00beeeaf` |
| `hepta-infer-worker-host/src/native_cell_observation.rs` | `c94a06f4ca952f42881df8db7192fe185d4c7faf` |

## 仍未闭合的实际生产要求

现有普通 ObjectiveStart 七 owner 运行链仍是 Sparse neural 与 calibrated intuition；本次给出了可由显式宿主装配的实际接口，没有将它自动安装。生产端还需要一个实际 selected backend，把被允许的 shared_base/adapter 权重 bytes 和 execution identity 与 `head.encoder_digest` 绑定，并明确支持该请求 profile 或另行定义受审查 tokenizer/profile；不允许给任意 driver 贴摘要。

新权重还需要独立 qualification、原 publication owner 的真实 ACK/冷载、active-head adoption 与下一次 FinalUse/lease/generation/journal 路径。本次已有 action/context selected-evaluation 不能充当新参数资格。本分支也不解决长期跨用户来源去重、增益归因、proof-of-useful-work、全 MCP 中间轨迹捕获或自发 foundation model 的科学要求。它关闭明确的来源到候选接口边界，保留这些可逐项核验的后续工作。
