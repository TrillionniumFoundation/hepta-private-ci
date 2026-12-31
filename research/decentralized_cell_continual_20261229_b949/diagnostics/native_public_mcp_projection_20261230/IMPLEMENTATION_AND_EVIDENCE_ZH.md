# Native 公开 MCP 通知投影：冻结实现与适用边界

## 状态和源身份

状态为 **UNPUBLISHED_SOURCE_ONLY**。基底是 `a9d1cc37978fd6b38c943aa351f830ae3586c2b8`，11 个 Rust 源文件已在独立本地目录逐字节冻结。精确 path、base blob、当前 SHA-256 和 byte count 见 SOURCE_SCOPE.json/SOURCE_BYTES.json。未改 root/main/Chain 源，也未触发新资格队列。

GitHub 实际 403 期间停止读写，没有换账号或发布通道。额度恢复后由 root 统一组合和发布，当前目录不含已发布 commit 的主张。provider 已独立读完所有生产差量和测试，实际重算 11/11 source bytes 与 5/5 API blob；未发现其他确定阻塞。独立审查不是编译证据。

## 旧路径确实缺什么

原 Native driver 真实观察通知，但旧 observe_event 只累计最终文字、token 使用及终态。原 NativeObservedTurnV1 保存请求、typed TurnCompleted 和 durably settled NativeRunOutput，没有中间 MCP 参数、结果、关联及并发接收顺序。

固定源 bespoke_event_handling.rs:1314–1328 的普通终态发送只包含最后 AgentMessage Summary 或空 NotLoaded。协议 Turn 本身可表达 Full；旧 capture 始终完整序列化它。这既不能恢复缺失轨迹，也不是已经观察到终态 MCP 泄漏的证据。

原 adapter 的 adapt_observed_event 在非终态返回 None 之前检查私有 connection/version/Codex home。新投影调用同一原验证。详细 API blob 已固定，完整本地只读缓存位于 audit 的 pinned-api-a9；没有用自报 trace DTO 或 caller boolean 替代真实连接事件。

## 本改动实际接入

显式 `NativeTurnObservationOwnerV1::with_public_mcp_projection(capacity)` 开启“授权的公开 MCP 通知投影”；默认 None 不变。该模式只选择本地收集，不授予工具执行、内容保存/共享、Replay、训练或采用许可。

原 driver 在真实 turn binding 后创建私有 pending，并在原 next_observed_event 读取点传递 opaque event。主读取及中断宽限读取共享一个 pending。只选择同 thread/turn 的 MCP ItemStarted、ItemCompleted 和 McpToolCallProgress，绑定原 request digest 与 turn。每个 call ID 对应固定 server/tool/arguments 身份；ordinal 是实际公开通知接收顺序。

原 durable settlement 成功之后才由原 owner 发布观察。任何投影完整性错误拒绝整个观察，不降级成没有 MCP 的旧捕获。失败/cancelled run 不发布成功观察，取消也不承诺回滚已发出的工具副作用。

## 精确内容边界

| 位置 | 实际行为 |
| --- | --- |
| typed result 顶层 _meta | 不序列化 |
| 每个 content object 根 _meta | 借用 SerializeMap 显式过滤 |
| appContext/mcpAppResourceUri/pluginId/readOnlyHint | 不投影 |
| typed error | 只保留 message；固定协议没有 data |
| arguments、structuredContent | 业务 JSON 原样保留，包括业务同名 _meta |
| content 内部业务对象、普通文本、progress/error message | 不递归过滤，不承诺普遍秘密识别 |
| reasoning/rawResponseItem/elicitation 等其他通知 | 不选择进 MCP 投影 |
| transport auth header/config/request _meta | 本投影没有读取这些位置 |
| 原请求/终态/输出三份 payload | 原字节、原内容准入，不声称整份 Memory 脱敏 |

Header 使用 excluded_result_fields、excluded_content_block_fields、excluded_item_fields 和 selected_notification_kinds，删除了原草稿过宽的笼统 excluded 保证。测试同时写入被删除的两类协议 metadata 和保留的业务 _meta 正例。

公开参数和结果可能含敏感文字。它们仍必须经过原 Source/Memory owner 的内容准入；readOnlyHint、哈希或工具成功均不是保存、共享或训练许可。原准入错误直接返回，不降级为允许。

原 MCP driver 对结果作公开截断并可重写实际 transport 参数。此模式只保存指定公开通知投影，不冒称上游服务器完整 JSON-RPC、完整未截断内容或实际重写参数。它不收集模型私有推理。

## 完整性、存储与权限

投影最多 256 events、64 calls、64 KiB；每个身份分量有长度界，arguments 身份序列化也通过同一有界 writer。Repeated start/end、结束先于开始、参数改变、已结束 progress、缺少结束均拒绝。第一个错误后停止积累，原 owner 保留静态拒绝原因和 request ID。

这是每活动 pending 的界，不是整个进程/RSS/所有并发 owner/外部 Arc clone 的上界。小于实际 header 大小的合法 byte 配置会真实 Capacity 拒绝。原 retained owner、每观察 2 MiB 与 Memory 64 KiB 界保持；新 payload 计入预算，JSON 数字数组膨胀仍由最终 bounded writer 拒绝。

None 保留原观察 digest 分支及 memory.v1，optional field 不序列化。Some 使用显式 memory.public-mcp.v2，把投影加入完整内容与观察身份；旧三份 payload 不改。保存仍调用原 CognitiveStore append_source/remember_memory；Source ACK 后 Memory 失败仍保留原部分写入错误。

Replay 仍要求真实 owner 的精确 purpose/revision、完整 Memory 相等与每次源重验。撤回、到期、revision 变化须拒绝新读取，已导出的 bytes 无法远程收回。没有从 wire 或保存的 JSON 重新制造 opaque observation。所有新观察/投影的 authority 为 DENY_ALL。

## 已写测试，均未执行

Worker lib 过滤 `native_app_server::tests::capture_tests::mcp_projection_tests::`，4 tests：并发顺序及失败；重复/乱序/改变/缺失；实际 binding helper 与三类容量；原 capture owner 的完整/缺失/取消及旧 payload 兼容。事件使用原 test-support factory，明确属于合成事件控制。

Agentd target `native_public_mcp_projection`，1 test：
`actual_native_mcp_public_projection_replays_exact_observations_and_refuses_cancelled_use`。

待跑组合使用原 Native DriverHost、真实 manager、受控 HTTP MCP server、实际整数加法及原 Source/Memory/Replay。模型 Responses SSE 是明确 fixture。三条并发工具调用包含失败，第四条实际 server 已收到后取消。server callId/arguments 必须与公开 events 相符，快调用先完成，durable retry 不得重发工具。

同一测试复用原权限控制：错误 owner/workspace/purpose、相同正文的 caller copy、真实到期、撤回、revision 变化。实际 HTTP interoperability、manager governance 和并发仍待原生执行；不能关闭原权限检查来使测试通过。

## 实际执行证据和未闭合项

已实际完成：11/11 source byte 等同、6/6 base Git blob、5/5 缓存 API blob、无 whitespace 诊断的 no-index diff。no-index 返回 1 表示树不同，不是 Rust 编译通过。

首次 AddFile 多写 EOF 换行造成 byte check 失败、whitespace check 报错；原失败 JSON/文本随本目录保留。之后只修正 expected+newline，并重新核对。另一次 apply_patch 在 dispatch 后因同路径重复操作被拒绝，未修改文件；随后用普通 Update File 成功。这些工具层失败未当作科学实验。

仍是 **0 Rust AST / 0 build / 0 Rust tests / 0 本轮 MCP 调用 / 0 本轮 CI 派发**。下一次原生资格由 root/provider 在新固定源执行，既有 3ace round9 不改动。

该实现没有把中间 MCP 投影自动变成 Cell 训练行，没有凭工具成功产生任务收益、teacher truth、reward 或 adoption。中间轨迹到受授权特征/标签的 adapter、其他 agent 接入、原始 wire 完整性和训练任务可用性继续明确未闭合。Native observed/Replay 权限不能被新接口换成一个公共 trace constructor。

## 合并及资格

先提交生产和旧 Pending fixture 字段，再提交测试及支撑模块，再提交记录；各代码阶段保持小于 500 changed lines。辅助模块位于 src sibling 或 tests/support，避免 Cargo 自动发现独立 super 模块。rep 同时新增 native_app_server exports 时，只合并两者小差量。

新 Worker 子模块的四测试须至少被一个真实执行 filter 命中；新 Agentd integration target 须显式加入既有 Native 实测 stage。继续原 capture/Replay target，保持项目 just test → fix/fmt 顺序。不得用仅编译、零测试或当前其他队列成功回填本投影资格。
