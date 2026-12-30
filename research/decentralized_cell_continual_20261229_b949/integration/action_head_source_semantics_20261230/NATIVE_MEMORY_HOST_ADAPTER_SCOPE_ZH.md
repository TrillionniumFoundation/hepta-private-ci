# Native capture → Memory Replay：宿主与最小适配范围

## 核对结果

固定源码：`b05b25b1fd5481637bcc5d2122c0f88c82228bd7`。本文继承同目录 `SOURCE_AND_SEMANTIC_AUDIT_ZH.md` 的来源与语义结论；只补充依赖装配和一个可实现的适配方案。当前分支只有审计文档，没有新增适配器、Cargo 依赖、Replay 许可或生产默认行为。

已逐个取回根 workspace 明列的 **190 / 190** 个成员 `Cargo.toml`，逐节检查普通、开发、构建、target 及工作区依赖中的 worker 包名、crate 名和目录路径。完整路径与 blob 保存在 `WORKSPACE_MANIFEST_INVENTORY.json`。首次读取 `codex-client/Cargo.toml` 的工具返回 UNKNOWN，第二次成功；它不再是缺失项，也不是测试通过记录。

**本固定 workspace 没有一个生产 crate 同时直接依赖 worker 与 Memory。** 已有共同宿主位于 Agentd 集成测试。对仓库外宿主或未列入这个 workspace 的项目不作不存在声明。

| 位置 | 真实依赖或职责 | 可否作为现成生产共同宿主 |
| --- | --- | --- |
| `hepta-infer-worker-host/Cargo.toml` | 普通依赖 Agentd；没有直接 Memory 依赖 | 否 |
| `hepta-agentd/Cargo.toml` | 普通依赖 Memory；worker 只在 `dev-dependencies` | 否 |
| `hepta-agentd/tests/support/native_capture_driver_host.rs` | 同时使用真实 Fleet、Memory、Agentd 和 worker 公共入口 | 仅集成测试宿主 |
| `hepta-infer-worker-host/src/bin/hepta-infer-worker.rs` | 正常组装 FinalUse authorizer、driver、durable control 并执行一次请求 | 没有安装 observation owner，也没有 Memory save / Replay 配置 |
| `hepta-agentd/src/shared_terminal_cell.rs` | `AgentdSharedReplayHostV1` 持有独立 source Store、consumer、Replay purpose，服务已有 terminal-cell 路径 | 没有 Native observation 类型，不能直接保存该能力 |

既有普通依赖方向是 `worker → Agentd → Memory`。把 worker 改成 Agentd 的普通依赖会形成环。将两种 owner 塞进同一个字段、把测试模块提升为生产入口，或通过 JSON 重建 Native observation，均不能作为本缺口的修复。

## 两个 owner 已经提供什么

### Native 观察 owner

`NativeObservedTurnV1` 的字段与构造器不公开，没有反序列化构造入口。真实 driver 的 live 路径在原 durable settlement 成功之后，才调用私有 `publish`。该路径核对实际 request、完整 terminal、完整 accumulated output、模型、generation、thread / turn、终态关联摘要及成功状态。

`NativeTurnObservationOwnerV1::get/take` 返回进程内已有能力的 clone。它证明这条保存的观察来自该路径；它不提供训练同意、MCP 身份、教师正确性、奖励、独立评价或持续有效的 Replay 许可。原始 capture 单条最大 2 MiB、总量最大 16 MiB，不能据此假定所有 Memory 文档适配都接受相同大小。

### Memory 许可 owner

`CognitiveStore::read_shared_experience` 与 `revalidate_shared_experience` 对真实 Store 的当前状态进行检查，返回私有字段的 `SharedExperienceUseV1`。Replay 与 Recall 分开，Replay 明确绑定 parameter scope 和 artifact consumer。保存来源或 Memory revision 本身不创建 grant。

现有 `AgentdObservedObjectiveInputV1::save_for_replay` 已提供可复用的模式：先完成有界序列化，再由真实 source owner 创建 source 和 Memory；opaque wrapper 同时保留原始观察能力及精确 Memory revision；后来读取时重新检查真实 Replay owner。该实现保存的是 Objective 输入，不能将它改名后声称已保存 Native 执行轨迹。

`AgentdSharedReplayHostV1` 的 source read / revalidation 是现有 terminal-cell 的内部接口。它不暴露任意 Native document 保存，也不拥有 `NativeObservedTurnV1`。单纯改这些方法可见性仍不能给 worker 增加一个有来源能力的 Memory 适配器。

## 推荐的最小后继：需要明确的小范围依赖变更

本次尚未获准改变依赖，因此没有实施以下接口。若允许后继扩大到一个现有内部依赖，最短直接路径是在 **worker** 新增窄适配模块，并直接依赖已有 `codex-hepta-memory`。这不会引入新的第三方 crate；但仍属于真实 Cargo 依赖变更，需按仓库规则更新并验证 Cargo / Bazel 元数据，不能以“已是传递依赖”为由隐去。

该新边只把既有普通路径 `worker → Agentd → Memory` 缩短成直接边；在原普通依赖图可解析的前提下，它不新增可达关系。它不需要 Agentd 反向依赖 worker，也不需要新建一个生产 crate。

建议生产改动范围：

- `hepta-infer-worker-host/Cargo.toml`：一个现有内部 Memory 依赖；由正式工具核对所需 lock / Bazel 更新。
- `hepta-infer-worker-host/src/native_turn_replay.rs`：新增有界序列化、真实 source owner 保存、精确 Replay admission 与每次读取重验。
- `hepta-infer-worker-host/src/native_app_server.rs`：仅注册模块并导出新 opaque 类型，不改变默认 driver 或 CLI。
- 独立测试与 support 文件；生产实现不包含测试时钟、伪观察构造器或 grant 发行器。

建议接口形状如下，名称仍待实施审查：

| 接口 | 必需输入 | 输出及边界 |
| --- | --- | --- |
| `NativeObservedTurnV1::save_for_replay` | 原始 opaque observation、真实 `CognitiveStore`、匹配的 source-owner `CognitiveAccess`、save time | `NativeStoredTurnV1`，私有保存原始能力与精确 Memory revision |
| `NativeStoredTurnV1::admit_replay` | 同一个实际 source Store、实际 consumer、已有 policy id、明确 Replay purpose | `NativeReplayTurnV1`，私有保存原始能力和真实 `SharedExperienceUseV1` |
| `NativeReplayTurnV1::read_observation` | 实际 source Store | 每次重验后返回原观察；不重新授权原 run，也不授权后续训练、发布或 FinalUse |

Native 模块应持有观察能力；Memory 继续独立决定当前访问许可。上述 wrapper 同时需要两者，任何一方的普通摘要或可反序列化 DTO 都不能替代另一方。

## 必须保留的精确绑定

保存文档至少包含 profile、owner、generation、原始 operation binding，以及原始 request、terminal、output 的完整字节和原观察摘要；使用独立的新域摘要。不能把同一段文本、另一次成功 run、另一个 generation 或同值但不同 Memory revision 视作相同来源。

序列化必须在任何持久写入前完成并受明确上界约束。可沿用 Objective adapter 的 **本地 64 KiB 导出 profile** 作为起点；它不是 Memory 全局容量结论。超过上界应返回拒绝并保持原 model result，不可截断请求、terminal 或 output 来获得“成功”。如果后继采用不同上界，必须显式命名 profile 并单独评估成本。

保存检查 owner agent 与真实 Store 所有者一致，且使用适合 AgentPrivate 的 source-owner access。consumer admission 必须验证 Replay purpose、consumer / workspace、policy、精确 Memory revision 与完整内容；然后调用真实 source owner 的 revalidation。保留原 source support 与新 Replay use binding，不把两者合并成一个可任意填写的 digest。

source append 和 remember Memory 是现有 API 中的两个持久步骤。第二步失败时不能声称“完全没有写入”；应保留真实失败，且不得返回可消费的 Stored / Replay 能力。它也不能为已经存在的外部 grant 静默更换 Memory revision。

每次消费都必须重新检查当前 Replay owner。已经交给接收者的字节不能撤回；返回一个历史观察 clone 不是永续使用许可。下游训练边界仍要验证 Cell / 参数 scope、实际 source binding 和独立评价要求；本适配器不负责也不声称原子锁住整个后续训练过程。

## 不改依赖时可做的范围

当前约束下，可以在既有 Agentd 集成测试宿主验证“两种 owner 的真实组合模式”，但这仍然是测试代码，不能关闭生产 typed adapter 缺口。

另一种设计是先在 Agentd 新建公开的有界 Memory document facade，再由 worker 保留原始 Native 能力并包装 facade 产生的 source receipt。它可以沿现有 worker → Agentd 依赖而不增加 Cargo 边，但至少增加两个公共层次；普通 document facade 不能声称 native provenance，外部实现的 trait 也不能铸造 `NativeObservedTurnV1`。目前没有现成的这种 facade，不应把它包装成零成本接线或放宽现有 terminal host。与直接依赖相比，该方案需要更大的公共 API 审查，因此未作为推荐最小实现。

无论采用哪条路径，普通 CLI 的 owner 安装与明确 save 行为仍需后续独立配置。不能仅因为库适配器可调用，就声称所有用户请求自动参与训练。

## 必要验证与证据边界

后继应复用实际 driver / durable control、真实临时 Memory Store 与现有授权 API，验证：

1. 实际成功终态经过原 publish 路径后，完整 observation 可以由明确 owner 保存；已有合法 Replay grant 可读取完全相等的原始绑定和字节。
2. 没有 grant、只有 Recall、错误 parameter scope / consumer / workspace / owner、错误 Memory revision 或内容，均不能 admission。
3. 许可撤回或过期后后续读取失败；不能只比较缓存的非零摘要。
4. 过大文档在任何持久写入前拒绝；source append 后下一步失败按真实部分写入语义记录。
5. 不成功、取消、未确定或仅 journal reconciliation 的路径不能创建新的 Native observation 能力；既有 live-path 拒绝行为保持。
6. 已保存 / 已读取的观察不自动成为 Decision source relation、Cell 更新授权、独立评价、artifact adoption 或 FinalUse。

集成夹具可以使用真实 IPC、数据库与 owner API，同时仍使用受控响应服务器；它证明边界和接线，不证明真实商业模型质量、训练效果、生产运行已部署或 proof-of-useful-work 收益。测试应放在独立 support / tests 文件，沿唯一原生队列执行；本次只读审计没有执行这些测试。

## 关键固定源码

- [worker Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-infer-worker-host/Cargo.toml)
- [Agentd Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-agentd/Cargo.toml)
- [Native observation owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs)
- [真实 driver 与显式 observation 安装入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-infer-worker-host/src/native_app_server.rs)
- [Objective Replay 模式](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-agentd/src/objective_input_replay.rs)
- [现有 terminal Replay host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-agentd/src/shared_terminal_cell.rs)
- [Memory 当前许可](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-memory/src/shared_experience.rs)
- [既有集成测试宿主](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-agentd/tests/support/native_capture_driver_host.rs)
