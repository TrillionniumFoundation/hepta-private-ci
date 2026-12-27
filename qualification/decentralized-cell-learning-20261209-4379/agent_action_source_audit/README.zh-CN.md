# 外部 Agent 选择记录：原始来源、时序与权限

审计基线 `3ffe1e370c2759322f6598b1221e11e7521f4c8e`。下文路径相对该提交的 `codex-rs/`。`SOURCE_MAP.json` 记录 30 份原文件、引用范围、逐文件和逐段 SHA-256，以及六组文本检索结果。在含该提交的原仓库运行本目录的 `python3 freeze_source_map.py` 可复算。此处只读审计，不操作工具、不收集用户数据，不把检索范围外的仓库、分支、插件或独立部署推断成同一状态。

**结论：已存在能观察原始请求和动作的不同入口；本次没有找到把两者按单个物理生成尝试绑定、附有当前训练授权且支持未知行为概率的生产入口。** 一份本地工具调用收据可以支持“某工具曾被尝试”这个陈述，但不能独立证明选择来自哪个模型请求、模型看见哪些可选项、历史策略概率、是否获准二次使用，或工具是否真正达成目标。

## 来源分层

| 观察对象 | 真实来源与可得内容 | 不能据此主张 |
| --- | --- | --- |
| 整轮 App Server 输入输出 | `hepta-infer-worker-host/src/native_app_server.rs:590–665` 在发送前序列化 TurnStartParams，含 prompt、client_user_message_id、可选的不受信认知上下文，分别承诺正文和 user input。原生调用经 `native_run_control.rs:175–185` 先完成 durable settle，再显式发布给 owner。 | 它不是最终 HTTP 请求，不含每个模型步的完整历史、可选工具集合或逐条完整 token。 |
| 实际整轮本地捕获 | 同 crate `native_turn_capture.rs:38–88,175–279` 的 NativeObservedTurnV1 私有构造，保存上述正文、真实 TurnCompletedNotification 和累计 NativeRunOutput。校验 generation、request、thread/turn、model、payload、终态适配和 correlation。按请求重放须完全一致。 | 仅成功结果，最多 256 条、总容量至多 16 MiB、单条至多 2 MiB；超限可丢弃。数量和平均收益都受选择偏差影响。无 CLI 默认注册，authority 为 DENY_ALL，不授 Replay、训练或效果权限。 |
| Agentd 已签终态 | `hepta-agentd/src/native_terminal_capture_protocol.rs:42–62,121–157` 将 run/代次、handoff、context/envelope、operation、native payload、thread/turn、模型、请求、准入、correlation、output 的摘要或标识及可选统计关联到**既有** Decision、Replay 来源与作用域。 | 摘要不能恢复正文；此处没有新的教师标签，不能通过签 Outcome 追造旧 Decision。它与上行的完整正文 owner 是两个接口。 |
| 模型实际 HTTP 请求 | `codex-api/src/endpoint/responses.rs:125–147` 在 JSON 编码后、压缩和发送前触发可拒绝的 EncodedRequestBodyObserver。对应 `core/src/client.rs:1585–1600,2116–2121,2746–2751,2940–2950`，仅适用于已获 provider policy 准入的路径，启用时这一轮禁用 WebSocket。 | 回调参数只有正文；后续 terminal 回调提供完成 ID 或失败类别，不携带所有 ResponseItem、显式物理 attempt id 或训练授权。它不是一个可随时读取的历史库，也不能推及其他传输协议。 |
| Provider policy | `core/src/model_provider_policy/binding.rs:40–115` 的宿主持有本次 effective logical 与 wire semantic 的借用，并形成摘要。`ext/extension-api/src/contributors/model_provider_policy.rs:84–133` 区分物理 attempt_id 和可重试的 request_binding_id。 | 扩展只能取得规定摘要，明文不得穿过该 policy 接口。一个逻辑请求可能多次物理发送；完成通知也不证明工具已执行。 |
| 选择前可见集合 | `core/src/session/turn.rs:1681` 取 ToolRouter.model_visible_specs()；`core/src/tools/router.rs:103–115` 区分模型可见 specs 与已注册或延迟工具。实际呈现受请求构造、服务端能力和步骤影响。 | “模型看到”不等于“已获准执行”。工具搜索或参数生成不天然是有限分类；若降维，只能按版本化的动作类别映射监督，不得宣称覆盖完整响应空间。 |
| 生成的动作提议 | `core/src/client.rs:3161–3210` 在 OutputItemDone 事件到达时收集并转发原项，Completed 时才在 `model_provider_policy/response_terminal.rs:28–57` 承诺整批 items。`core/src/stream_events_utils.rs:289–327` 先建立 ToolCall、记录原项，再排队。 | Item 可能先于整段生成完成就进入下游。若最终取消/部分失败，不能将其重写成完整成功。原项应按 provider attempt、顺序、类型与原始 call_id 联系；终态时间不是选择时间。 |
| 具体调用与执行 | `core/src/tools/router.rs:149–200` 显式处理 FunctionCall、自定义调用、带 call_id 的 client 侧 ToolSearch；其他项不当然是本地工具指令。`tools/parallel.rs:148–192` 生成新的 ToolDispatchAttemptId；`tools/lifecycle.rs:414–451,484–521` 将其传给准入、授权和终态。 | 该 ID 不等于模型生成 attempt。并发、重试、嵌套 CodeMode 和非模型产生的直接调用不能只靠 thread/turn 或时间戳连接。一次提议也可能没有任何执行。 |
| 本地工具原收据 | `ext/hepta-governance/src/{binding,admission,authorization}.rs` 以 action/thread/turn/call、工具名、来源、payload 摘要承诺工具请求。原 policy 阶段记录 NotEvaluated；两阶段分别绑定，不能假定两个 payload 相同。 | 参数摘要不是模型请求正文；准入、授权、提议、已执行和目标达成须分开。原 NotEvaluated 不产生训练准入。 |
| 最后一条工具观察 | 同 crate `terminal_observation.rs:1–108,114–223` 仅在原 attempt 拥有、首次插入且原收据回读一致时，记录 attempt、工具名、receipt 与 seq、host_accepted、HandlerOutcome 及结果投影。 | 只读单槽；新收据可覆盖旧记录，无保留的结果正文。NoMaterial、Unsupported、Oversize 各有独立意义；Observed 只是有界投影摘要。authority 显式 DenyAll。 |

## 为什么已有 selected_candidate_id 不能替代外部动作

- `hepta-agentd/src/intuition_policy.rs:686–768` 只接已认证策略的 Selected，从真实分布查出该项正概率。原 `hepta-learning-ledger/src/production.rs:74–93` 的 ProductionDecisionV2 持有非可选 ProbabilityQ32；`ledger.rs:369–384,468–482` 拒绝候选集合外动作与零概率。未知值不能伪装成 0、1、均匀概率或事后估计。
- `hepta-agentd/src/intelligence_evaluation.rs:23–55,95–145` 的候选与 use_attestation 证明评估用途和独立选择资格。它不证明原 Generator 发出过这条动作。`hepta-control-plane/src/planner.rs:920–933` 的 chosen_candidate_id 来自 advisory_candidate_id，不是第三方模型的物理选择。
- 直接行为克隆可对已授权、动作前的 x 与经证实的提议 a 最小化 −log π(a|x)，不需要教师概率。该目标只描述观察分布。没有真实行为概率、覆盖条件和奖励，不能由此推导重要性采样、反事实收益或链上贡献。

## 最小可接的下一段

1. **独立授权和输入。** 由真实宿主在发出请求前，按当前许可保存版本化、最小化的语义输入与模型可见选项。原正文只在许可覆盖的拥有方处理；若敏感部分必须删除，应给投影单独的摘要，不能说投影等于原始正文。
2. **物理选择身份。** 将调用前 witness、provider attempt、逻辑重试键、模型及响应项次序和原始 call_id 由同一宿主绑定。收齐 terminal 时验证整批 items 的原始承诺，明确完整、部分和未知。没有可靠来源时不把任意 JSON 认作选择凭据。
3. **多对多的原始关系。** 原始提议与后续零到多次 dispatch 保留独立映射；嵌套动作另记父子。只用动作前输入训练，提议作标签，工具终态作独立观察，禁止把结果、后续修正或下一轮上下文回填到输入。重放不能重新触发外部效果。
4. **消费时再次核权。** 作用域、消费者、当前许可、撤销、修正和去重键要进入单独的 observation/BC 合同。未知行为概率保持未知。若按成功结算才有样本，单列捕获覆盖率与失败/超限计数；未观察的分母不补零。

本次固定检索中，`with_observation_owner(` 命中定义和两处测试；`install_with_terminal_observations_v1` 命中定义、导出和测试；`set_encoded_request_body_observer(` 命中定义。未在该次检索中见生产注册，不等于证明其他版本、外部 crate 或动态部署不存在实现。
