# 固定 main：原生推理与终端学习消费者全文审阅（第三批）

## 1. 结论与覆盖

本批确认了真实的 hosted App Server 文本推理路径，以及显式接入的终端观察、独立 Observer、原学习 owner、持久化数据集与只读预测接口。这些实现已超出单纯导出类型；普通 CLI、可选学习接口、测试消费者仍有不同的启用条件和证据范围。

固定源码为 `bbe2f802c42748a3fbc53ad04937058f0dc459d9`，完整树为 `620a80deab45f92a0787461bcfd299b4ef337e26`。本批新增 **27 个全文文件：19 个实现、5 个测试/支持文件、3 个 Cargo 配置；7,821 行、303,200 字节**。旧 94、Neuron 37、plasticity/worker 28 文件均按既有覆盖继承，没有重计。本轮累计 **186 个不同路径的全文文件**；这只是静态全文覆盖数量，不能称全仓功能通过。

本批 146 项纯数据检查只验证完整原字、Git 身份、行数及覆盖账算术，没有执行这些 Rust 文件、测试、模型、AST、求解器、H 作业或 CI，也没有改 Git ref。原 50/50 Neuron 实现覆盖仍成立，**其另外 51 个测试/支持文件和 4 个 example 仍未全文读**。

目前未发现本批可确证、需要新补丁的语义错误。可以确证的目标缺口是：本批真实物理终端记录不会自动产生四模态原 payload、质量评分协议、完整 chance law、32 条原 floor 或 shared-NN 参数更新。独立用途价值与后续使用授权有实际接口，但必须由现有 owner/Observer 提供；摘要相等不能补出这些未观察事实。

## 2. 真实调用链及默认条件

### 2.1 普通 worker CLI

`src/bin/hepta-infer-worker.rs` → `native_cli::parse` → `AppServerModelDriver::new` + 显式 final-use authorizer → `DurableInferenceControl` → `run` 或 `run_intelligence` → `run_bound` → `run_once` → 实际 `TurnStart` → 观测事件 → 原 durable settlement。

入口 pin 为 `e1722f4f219ef60c0672159508239531c106be58`，参数解析为 `c8d43e5469dacbe094a7ef40f7d0c2132dfe4586`，durable caller 为 `3fa347b310b5f00655d8ae0f0d83679763de0732`，provider 实现为 `9879a974af05c094450fe4fe3c02335035fd23b1`。

该 CLI 要求明确的 `native-app-server` profile、Agentd socket/agent/generation/model/journal 以及独立 final-use 配置。stdin 有界；intelligence 四个绑定字段必须成组，未支持的 context-query 组合直接拒绝。这里没有自动构造学习 Observer、Replay source 或原 Decision，也没有调用 `run_intelligence_with_learning` / `run_intelligence_with_durable_learning`。这是本入口全文可见的事实，不是对全仓所有外部嵌入者作不存在证明。

Cargo 中 Agentd 的默认 `production-cognitive-write` 属于该 crate 的产品配置；worker 默认显式转发它，Agentd 自身对 worker-host 的 dev dependency 则关闭默认 feature。默认 feature 不会自动构造上述学习 owner。三个 Cargo 原件列于末表。

### 2.2 provider 的实际语义

`native_app_server.rs::run_once` 向真实 App Server 发送 `TurnStartParams`；本文件构造的是 Text input，附加的当前 context 作为 Untrusted 文本上下文处理。它没有运行 Q24 shared stem，也没有加载本轮 Python F32 多模态 generator 的本地权重。

物理发送前实际核对 Agentd 当前 readiness/ingress、精确 intelligence revision/context/envelope、最终使用授权和 durable dispatch。wall deadline 与 monotonic 剩余量取较小者，不能因墙钟回拨延长本地请求预算。发送进入后丢失原 pre-effect token；不确定回执走原 connection/turn 的 reconcile，不重复 `TurnStart`。

物理 terminal、owner 有效性、intelligence publication 分别处理：精确 correlation 才记 terminal；owner 一旦 Lost 保持降级；取消/超时后中断 ACK 不是模型终态。输出文本累计有界；token usage 只能取实际 provider 通知，负数或回退被拒绝，未知保留 `None`。恢复读到 terminal 不会凭空补出 turn-local token 使用量。

`runtime_codex_attempt.rs` 的状态类型有明确的 effect-entry 边界，且全文包括其 inline tests；它自身不做网络、持久化或授权。已读具体 caller 使用的是上述真实 durable/final-use 操作，不能将该 I/O-free 类型的存在当成额外执行保证。

### 2.3 本地原字观察

`native_turn_capture.rs::NativeTurnObservationOwnerV1` 是显式附加的进程内 owner。实际 live 成功调用完成 durable settlement 后，才保留：
- 原 `TurnStartParams` 序列化 payload，包括已附加上下文；它不是完整 JSON-RPC frame。
- 同一连接观察到的 typed TurnCompleted notification。
- 含累计实际输出文本的 settled `NativeRunOutput`。

这些原字有 count/serialized-payload capacity；容量不足只拒绝 capture，不改物理模型结果。记录私有构造，外部反序列化旧 journal 不能制造新的 live observation。其姿态为 DENY_ALL，且明确不声明完整 token/tool 轨迹、provider 权重 pin、教师正确性、训练同意或新使用权限。普通 CLI 本身没有附加该 owner。pin：`a09659a2811107415306935ea6bb054d839289a2`。

## 3. 从物理终端到学习 owner

### 3.1 可选 capture 入口是真实现

`run_intelligence_with_learning` 和 `run_intelligence_with_durable_learning` 均先调用原真实 `run_intelligence`，再将返回的精确 durable observation 交学习 capture。配置要求既有 SharedTerminal runtime、source policy、原签名 Decision 和独立 Observer。它们不从“完成”推断收益，也不偷偷建立新的 trust root。

`capture_observation` 校对 request/dispatch/turn/model/provider/owner/generation 和已保存 output 全值，生成 `NativeTerminalObservationV1`。其字段包括原 request/source-admission/correlation/output 摘要、运行身份、物理状态、边界状态及可选 token 数。它不是完整四模态媒体记录，也没有把 token 数映射成已结算费用。

非 durable 可选入口保留 ACK、KnownCommit、Unknown 的完整 intent；durable 入口更进一步，在 Observer Submit 前同步原请求，在 Commit 前同步完整原响应。冷恢复只 Query 原 attempt、查询 exact historical Outcome，不重复模型、Observer Submit 或 learning append。旧 Outcome receipt 只证明原 Outcome 的历史写入事实，不升级成 capture relation 已认证或当前使用资格。

### 3.2 原 owner 的实际验证

`hepta-agentd/src/native_terminal_capture.rs` 调用现有 Memory Replay source 和唯一 LedgerWriter：
1. 当前 Agentd admission 与 run owner 绑定；
2. 原 Decision 必须存在且 witness acknowledged，并仍为 active binding；
3. 当前 source 与原 Decision support 保留为不同字段；
4. Commit 时在同一 live trust 下认证 Outcome 与关系证据，检查同一 Observer/controller；
5. 原 append 后再次读 source；若此后 admission 改变，已发生的 durable append 仍作为已知 recovery 返回。

这是有明确 before/after 的 currentness 检查，不是跨 Memory/ledger 的原子锁。签名字节、摘要或 public claim 自身不会建立当前权限。源码 pin：`ddb47127755547b6f964e838f5a37ce503bf690a`；规范 pin：`1ba49ba3a0a7cf900d2cd43cdfd460a2e131b3e4`。

`native_terminal_capture_wire.rs` 保留 Q32 raw、时间戳、Pending/Censored/Terminal 与原签名字节；canonical decoder 有界并要求重编码逐字相同。这里是 shape/identity 校验，真实认证仍由 owner 完成。没有做密码分析、签名攻击或负例运行。

### 3.3 数据集、训练和预测范围

`shared_terminal_source_binding.rs::verify_decision_replay_bindings_v1` 要求完整冻结数据集中的每个 authenticated Decision 恰有一个原 Generator 签名的 Replay 关系，逐原 record 集合和 source 绑定验证。它不会将原 Decision support 改写成新 source support，也不会由关系摘要授予 source access。

`shared_terminal_runtime_protocol.rs` 的进程内队列确实接收 Freeze / Train / TrainBound / Publish / Load / Predict，模型引用是 owner-local opaque handle。旧已读 `shared_terminal_runtime.rs` / `shared_terminal_cell.rs` / `shared_terminal_bound_training.rs` 的训练路由继续沿原覆盖继承；本批补齐其协议、关系和 publication 消费者，没有重读或重新执行。

`shared_terminal_publication.rs` 用实际编码的 terminal-tabular payload 校对完整 V2 manifest、dataset/objective/profile/lineage、durable artifact owner 与 current registry。load 后每次 predict 再核当前身份；不确定 currentness 不保留一个可继续使用的缓存。返回的是只读预测，selection/FinalUse 仍由独立产品 caller 负责。

`shared_terminal_clock.rs` 明确区分固定库时钟与 NativeMilliseconds。异步 I/O 后原 owner 重新采样 native clock；这些 clock/epoch/generation 字段不能彼此替代，也不能当作已测总费用。

## 4. 测试消费者与未验证边界

本批全文读了三个集成测试及两个必要支持文件。它们通过公开 `AgentdConfig::run`、SharedTerminal bootstrap、真实 source-built Codex binary 和本地 mock provider 调用可选 capture，不能归类为只有类型声明或不可调用的 shadow。

同时，fixture 明确：
- provider 是本地 SSE mock，固定文本，不是真实用户 usefulness 观察；
- Replay source、原 Decision、policy/trust、context/envelope 都由测试显式提供；
- Observer 返回 Censored，`value=None`、`observed_at=None`，没有把物理成功变成正效用；
- durable 测试关闭/重开 caller journal 和 Observer endpoint，不等于整个 daemon 重启；
- historical 测试刻意区分 Outcome ACK 与 relation admission。

本批没有执行这些测试，不能把断言源码称运行通过。其余 endpoint/effect/owners fixture 依赖尚未在本批全文覆盖；本批结论只依赖已读原字所显示的构造和调用，不补认整套 fixture 实测。

GitHub 搜索只作发现 caller 的辅助。本次返回的索引 revision 是 `a7c6c37848ffaddba8f4addd808c4a97945b3975`，不是本审阅固定 main；找到的路径随后均按 bbe2 读取。空结果不用于“全仓无 production caller”的证明。

## 5. 原目标的真实边界与下一处审阅

| 状态 | 已有事实 | 仍不能由该事实推出 |
|---|---|---|
| 已实现的物理调用 | 原 CLI → hosted Text TurnStart → 精确终态/owner/持久化 | 本地 encoder 权重、四模态输出、完整条件 law |
| 已实现的 capture | live 原 payload/terminal/output，或原请求/Observer 响应 journal | 教师正确性、训练授权、当前 source grant、32-floor 向量 |
| 已实现的 learning-owner 接口 | 原 Decision + 当前 Replay + 独立签名 Outcome/关系 | 未发生 chance 分支及其概率、每模态真实质量与未知费用为零 |
| 已实现的 terminal publication | 数据集导出的表格 payload、manifest、当前 registry、只读预测 | 自动采纳参数、共享 NN 的数值实现或一般 BSDE kernel |
| 待闭合的集成 | 本批测试有显式可信 host composition，普通 CLI 未自动调用学习 wrapper | 不能以搜索空结果声称其他进程内产品消费者不存在 |

最有价值的下一处是继续追真实 model/composition/microbatch 调用者及最终 utility/selection 消费者，核定哪一个现有 owner 生产 original input/output、settled cost、prospective quote、quality profile 和 conditional law。当前缺失的原始字段必须由实际执行/评分入口生产；不能从已存摘要或 terminal Completed 重建。若要工程接线，应沿已经存在的 capture 与 owner 接口保留未知、时钟和使用目的，而不是把该包的终端摘要直接填成完整多模态组合输入。

本批没有准备或应用新的产品补丁。已在研究分支存在的 coordinate narrow projection 修复继续归为固定 main/研究分支整合差距，不在本批重复报告成新未修 bug。

## 6. 精确文件账

| 固定 main 路径 | Git blob | 行数 | 字节 |
|---|---|---:|---:|
| [codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs) | `e1722f4f219ef60c0672159508239531c106be58` | 98 | 4046 |
| [codex-rs/hepta-infer-worker-host/src/native_cli.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-infer-worker-host/src/native_cli.rs) | `c8d43e5469dacbe094a7ef40f7d0c2132dfe4586` | 130 | 5076 |
| [codex-rs/hepta-infer-worker-host/src/native_run_control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-infer-worker-host/src/native_run_control.rs) | `3fa347b310b5f00655d8ae0f0d83679763de0732` | 239 | 8723 |
| [codex-rs/hepta-infer-worker-host/src/native_app_server.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-infer-worker-host/src/native_app_server.rs) | `9879a974af05c094450fe4fe3c02335035fd23b1` | 1593 | 67440 |
| [codex-rs/hepta-infer-worker-host/src/runtime_codex_attempt.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-infer-worker-host/src/runtime_codex_attempt.rs) | `c0d2b1a1e5c2d81166e56bbe9d23d0f91e90bfd5` | 351 | 10926 |
| [codex-rs/hepta-infer-worker-host/src/native_terminal_learning.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-infer-worker-host/src/native_terminal_learning.rs) | `01f5f2095c414e8f56b011d017ba0af92b96394b` | 369 | 15134 |
| [codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs) | `53336447ef0547710f0dcde66e888f95e2b49f1e` | 513 | 21167 |
| [codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs) | `a09659a2811107415306935ea6bb054d839289a2` | 300 | 11046 |
| [codex-rs/hepta-infer-worker-host/src/native_terminal_observer_transport.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-infer-worker-host/src/native_terminal_observer_transport.rs) | `df8ca60a751af7112044f2049ff8a23a9eb11884` | 227 | 8608 |
| [codex-rs/hepta-infer-worker-host/src/native_terminal_observer_wire.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-infer-worker-host/src/native_terminal_observer_wire.rs) | `fca0482148b41d9d6ed9d580578c7b12312b55d3` | 127 | 5489 |
| [codex-rs/hepta-agentd/src/native_terminal_capture.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/src/native_terminal_capture.rs) | `ddb47127755547b6f964e838f5a37ce503bf690a` | 226 | 9475 |
| [codex-rs/hepta-agentd/src/native_terminal_capture_protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/src/native_terminal_capture_protocol.rs) | `1ba49ba3a0a7cf900d2cd43cdfd460a2e131b3e4` | 325 | 11574 |
| [codex-rs/hepta-agentd/src/native_terminal_capture_wire.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/src/native_terminal_capture_wire.rs) | `cf976e4c33659f5b0ebee9b3abb7202baa2736b8` | 388 | 14939 |
| [codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs) | `3ba1e4ceaf696293b124931baeb001e7accae34e` | 287 | 11636 |
| [codex-rs/hepta-agentd/src/shared_terminal_runtime_protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/src/shared_terminal_runtime_protocol.rs) | `e0c0e264320d166ecc1d90fba2ab394e95baa24c` | 262 | 9801 |
| [codex-rs/hepta-agentd/src/shared_terminal_publication.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/src/shared_terminal_publication.rs) | `4874812018a376e582a6644accd0a3924ccd7c43` | 261 | 10136 |
| [codex-rs/hepta-inferd/src/lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-inferd/src/lib.rs) | `a149b745e7eb2d40c93fe312ea95070c119ddb7b` | 119 | 3555 |
| [codex-rs/hepta-agentd/src/shared_terminal_clock.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/src/shared_terminal_clock.rs) | `248ae352a5738d5091c80ff4e6b3a9d1243310a1` | 19 | 649 |
| [codex-rs/hepta-infer-core/src/native_capture_journal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-infer-core/src/native_capture_journal.rs) | `92a50ff703961ec3f454c9351d5bc96109d63929` | 404 | 14755 |
| [codex-rs/hepta-agentd/tests/native_terminal_capture_driver.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/tests/native_terminal_capture_driver.rs) | `075e1fccc8f57b58cc6e1279f2f0fbe752cb5e4e` | 315 | 11131 |
| [codex-rs/hepta-agentd/tests/native_terminal_capture_durable_driver.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/tests/native_terminal_capture_durable_driver.rs) | `75046549cfaf19475dcca8740bdde83433fca52b` | 280 | 10269 |
| [codex-rs/hepta-agentd/tests/native_terminal_capture_durable_history.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/tests/native_terminal_capture_durable_history.rs) | `0422f822665e95a08b9eee1e2e170cedfda8edec` | 181 | 7069 |
| [codex-rs/hepta-agentd/tests/support/native_capture_driver_host.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/tests/support/native_capture_driver_host.rs) | `f4e4ebdf30e5df9b0a806e483aceac5b86475e78` | 469 | 18430 |
| [codex-rs/hepta-agentd/tests/support/native_capture_observer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/tests/support/native_capture_observer.rs) | `4a9163cae3069816ebaf548a58ad0d383eef7e6a` | 145 | 5286 |
| [codex-rs/hepta-agentd/Cargo.toml](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-agentd/Cargo.toml) | `75b207828f8d29d9eab70aed62ece44ddbf05337` | 126 | 4856 |
| [codex-rs/hepta-infer-worker-host/Cargo.toml](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-infer-worker-host/Cargo.toml) | `758c2aed704a8a71b5f4514a010d0deb5add0790` | 50 | 1694 |
| [codex-rs/hepta-inferd/Cargo.toml](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe2f802c42748a3fbc53ad04937058f0dc459d9/codex-rs/hepta-inferd/Cargo.toml) | `4b7d6a9e0a775e3da69a873d3d92ff643662731a` | 17 | 290 |

## 7. 剩余覆盖

经固定完整 inventory 重算：
- 全仓仍有 4,120 个 implementation candidates、2,037 个 test/support、57 个 example、64 个 workflow 未在本账全文覆盖。
- 49 个 Hepta crate 范围内仍有 734 个 implementation、585 个 test/support、24 个 example。
- 当前优先 16 crate 范围内仍有 239 个 implementation、274 个 test/support、9 个 example。
- generated/vendor/archive/data 不计入自研实现全文数；目录清点不能替代语义审阅。

文件级全部身份、各目录余量和逐文件语义说明在 SOURCE_MANIFEST.json / READ_LEDGER.json；原树与分类仍引用 inventory DELIVERY `6d00add70beef7a0e2258eb89669409d20d9a34e`。本交付只是固定源静态审阅，不覆盖之后 main 漂移或新的研究分支字节。
