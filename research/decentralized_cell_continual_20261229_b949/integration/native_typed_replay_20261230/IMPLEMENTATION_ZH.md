# Native typed Replay：实现与待验证边界

## 固定基准与分阶段提交

基于 `faf4a2c7230e7c7a120e1cff7d92eff14751792d`，分支 `feature/native-typed-replay-20261230-b949`。

第一阶段 `2271668bc7bfaf88bceb4248b433375357fb01d0` 提交生产桥接、最小公共导出与内部依赖变化；第二阶段 `9f70d58d7be6f73cbb51f3a2e49f808f44f8b187` 提交独立的真实 driver / Memory 集成回归。后继补充关闭实际 Store 后的写入拒绝检查以及本文与范围清单。每一阶段均独立持久化，未修改正在受测的 checkout。

生产模块 `native_turn_replay.rs` 为 377 行，不含测试辅助函数。普通 driver 的采集构造、终态判断与 durable settlement 顺序保持原有实现。Native CLI 没有新增自动安装、保存或训练行为。

## 两种独立能力

| 类型或操作 | 实际约束 |
| --- | --- |
| `NativeObservedTurnV1` | 仍只能由原 live driver 的私有捕获路径创建；journal DTO、文档或序列化 output 无法构造 |
| `save_for_replay` | 明确 source-owner 保存，检查真实 Store owner、owner access 与 AgentPrivate 上下文；不创建 Replay grant |
| `NativeStoredTurnV1` | 私有保存原 Native 观察能力和精确 `MemoryRevisionRecord`；没有反序列化入口 |
| `admit_replay` | 使用既有 policy id 与独立 Replay purpose，实际读取并复验 source Store；精确绑定 consumer、workspace、parameter scope、Memory identity / revision / 完整内容 |
| `NativeReplayTurnV1` | 私有保存原始能力与 owner 产生的 `SharedExperienceUseV1`；clone 是快照，不是永久许可 |
| `read_observation` | 每次读取前调用真实 `revalidate_shared_experience`，拒绝撤回、到期、替换或错误 source Store |

source-owner access 与 consumer context 仍属于现有受信宿主的授权入口，本模块不为任意远端调用者认证一个自报 agent id。所有新能力都返回 `AuthorityPosture::DENY_ALL`，不赋予训练、发布、adoption、签名或 FinalUse 权利。

`source_use()` 只提供已存在的 opaque Memory receipt 引用，便于下游继续维持真实 source-owner 校验；它不替代当前重验。新 binding digest 使用 `hepta.native.replay-turn.v1` 域，绑定原观察摘要、精确 source support 与 policy id / revision。

## 完整原始绑定与容量

文档 profile 为 `hepta.native.observed-turn-memory.v1`，保留：

- 原 owner、spawn generation 与 observation digest；
- 完整 `CodexOperationIntent`：operation / thread / method、payload、lease、deadline；
- 完整 `AppServerRequestBinding`：source admission、agent generation、session、client user message、user input、protocol、App Server version、Codex home、connection；
- 原 request、实际 terminal 和完整 durably settled output 的逐字节内容。

两个 binding 类型采用穷尽字段解构。未来新增字段会要求此 serializer 显式处理；没有用一个 digest 代替未保存的原字段。新类型均不提供从这些文档重建 Native provenance 的入口。

当前 `hepta-memory/src/cognitive_model.rs` 的 Memory 文档上界为 64 KiB。本模块先完成相同上界的有界序列化，再进入任何持久写入。超过上界返回 `MemoryBound`，不截断原 request、terminal 或 output。原 Native capture 更大的单条 2 MiB / 总量 16 MiB 上界不等于 Memory 可接受相同大小。

Memory 的 Verified 状态在这里表示明确保存的观察记录，不能解读为教师内容正确、任务奖励已验证或独立 evaluator 已认可。

## 写入失败的真实语义

source append 与 Memory create 是两个独立的实际持久步骤：

1. source 调用返回成功后，保存其精确 `SourceRevisionId`。
2. 后续 Memory 调用未返回成功时，`NativeTurnReplayErrorV1::SourceAcknowledged` 保留该回执和原 `CognitiveStoreError`。
3. 此状态不返回 Stored / Replay 能力，也不声称未知或失败的 Memory 提交一定没有写入；调用方需要按实际 Store 状态处理。
4. source 调用本身未返回 ACK 时保留原 Store 错误。`acknowledged_source() == None` 只说明本次调用没有收到该 ACK，不否认先前存在的持久行。
5. 保存维持 create-only：同一 key 的既有 Memory 不会被静默改写为新观察，重复保存也不会自动续期或创建 grant。

当前读取只检查读取边界的真实 owner 状态。已经导出的观察 clone 与字节无法撤回；历史观察也不会重新授权原始 run。后续训练或权重使用仍须检查自身 Cell / 参数 scope、来源、独立评价与当前权限。

## 新增真实集成回归

新增 Cargo integration target：`hepta-agentd/tests/native_turn_replay.rs`，包含一个组合回归：

`actual_native_capture_replay_preserves_source_and_permission_boundaries`

它复用现有 `native_capture_driver_host.rs`，启动实际 Agentd / App Server driver、真实 durable inference control、独立 Unix FinalUse fixture issuer 与真实 CognitiveStore。响应服务器和签名键是本地 qualification fixture；不伪造 production Ready，也不声称调用了商业模型。

三个明确批准的 fixture physical requests 分别产生普通观察、部分写入控制观察和 20,000 字符大输出。回归覆盖：

- live private publish 产生的实际观察，完整 document 字段和原始 payload 相等；durable control 的输出与 capture 完整 output 相等；
- 错 owner / workspace-owner access / source Store，以及缺 grant、仅 Recall、错误 consumer / workspace / parameter scope / artifact consumer；
- 相同内容但不同 Memory identity 不能替代保存能力；合法 grant 可读取，receipt 与 source support 保留精确值；
- 单独短期 grant 在真实 Unix 时钟到期后拒绝，未到期的独立 grant 仍可读取；等待上限为 4 秒，不注入测试时钟、不改 expiry；
- 真实 owner 撤回后拒绝；相同字节的新 Memory revision 和真正内容替换均拒绝旧 pin，即使新 revision 获得了合法新 grant；
- 移除 local capture 后，durably settled journal replay 返回原结果但不重新产生 observation，且不再请求物理模型；
- 预先存在的冲突 Memory 导致实际 source append 成功、Memory create 失败；独立只读 SQLite 连接确认新增 source 行、原 Memory 未改、没有新增 grant，并回读真实 source 文档；
- 同一 source 的不同 save time 在 immutable source 步骤冲突；关闭真实 Store pool 后写入返回 Unavailable；两者均保留原失败且不生成消费能力；
- 大观察已成功捕获，但 Memory export 超限；独立行数检查确认 source / Memory / policy 三类记录均未增加，原 capture 保持可读。

测试代码与辅助函数位于 3 个独立文件，没有改生产 capture 构造器、时间源或授权路径，也没有改现有公共 driver fixture。

这些是已提交的回归源码，**尚未执行**。不能将上面的覆盖设计写成通过结果或模型质量结论。

## 依赖与 Bazel 元数据门禁

仅增加仓库已有的 `codex-hepta-memory` 普通直接依赖，没有新第三方库、版本变更或 Agentd → worker 普通反向依赖。原路径已是 `worker → Agentd → Memory`，新边只缩短它。

`Cargo.lock` 仅在原 worker package 的 dependencies 数组增加一个 Memory 名称；Python TOML 对比确认包数量与其余 package 记录未变。这不是 Cargo resolution 的运行结果。

实际 Bazel 规则 `defs.bzl::codex_rust_crate` 通过 `src/**/*.rs` 和 `all_crate_deps()` 接入模块与 Cargo 依赖，通过 `tests/*.rs` / `tests/**` 发现集成测试和 support。因此无需手工创建重复 BUILD deps 或测试目标。既有 Agentd integration compile data 已包含共享 `native_terminal_owners_test_support.rs`。

`MODULE.bazel.lock` 的 crate facts 由生成器维护。**尚未运行** AGENTS 要求的 `just bazel-lock-update`，也没有手写生成器产物。已与唯一 Mac 队列协调：在当前受测任务完成、root 审查并冻结本后继之后执行；任何生成的 lock 差异必须一并提交，随后运行 `just bazel-lock-check`。如果生成器无差异，也需保存实际命令与无差异结果。

## 待执行命令与明确限制

在 root / provider 确定的唯一后继队列中，按仓库惯例完成：

- 格式化与 Cargo / Bazel 元数据更新、对应差异回读和新固定 SHA；
- `just test --locked -p codex-hepta-agentd --test native_turn_replay --test-threads=1`；
- 原 worker capture 拒绝回归：`just test --locked -p codex-hepta-infer-worker-host --lib native_app_server::tests::capture_tests --test-threads=1`；
- 如完整构建出现集成兼容错误，先修本桥接范围并记录真实失败，不扩展为模型质量实验。

本地仅完成静态源审查、TOML 范围检查、local Git blob 对比与 GitHub 完整内容回读。当前执行器没有 cargo、rustfmt 或 just；没有启动另一条原生队列。

本交付关闭的是一个明确的 typed 数据接口实现缺口。普通生产安装、action-head 语义 owner、真实 encoder / feature projection、独立评价和权重采用仍由各自 owner 决定；原四 seed 云任务也没有重投或替代。
