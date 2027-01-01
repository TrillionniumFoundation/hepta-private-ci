# session/turn.rs 全文语义审阅

固定 canonical 基线 85f378d4738b655294ff3b31647a2817ba87232c；本文件原件 cc1997a810846dd6c7607685f437e53210dc7576，132668 bytes，3354 行含尾部 test module 声明。全文连续读到 EOF，不把仅有索引、当前版本身份或 supporting file 计作新 canonical 信用。原件同时与研究 ac529509038f974c558436384f17e9c2ec80e237 和 main fa4b030e0c4b46272140bdfe12559604f1ac183c 的本路径全文相等。

## 1. 恢复权限与真正的派发边界（149–326、506–617、1760–1915、2824–2849）

文件主动限定本地恢复门：它不是 provider acceptance/output exactly-once。SessionTurnRecoveryRequestCheckpoint 绑定 Session、turn ID、authority、持久化失败代数、replay 与 RecoveryDispatchArm；预期 fingerprint 不符或 detached 会关闭 arm 并拒绝。缺少可用 replay 的新 turn 可以禁用恢复后继续普通派发，而恢复请求缺少 replay 会 Fatal。该区别不能改写成所有请求都要求 replay。

run_turn 给每代采样建立 arm；try_run_sampling_request 在实际 provider stream.next 返回首个成功 outer event 后调用 gate_first_provider_output，之后才做本地模型可见内容、工具 future 和产品效果。Created 也属于该 outer event。transport mapper 的 policy evidence、tracing、诊断在此合同之外。错误/EOF 与未来未知 provider 效果不能从本地门倒推成未执行。

turn_recovery_replay_for_checkpoint 保存 turn-context 身份、history boundary、responses metadata 与环境选择；环境只能是非空、没有 starting 状态的 FromThread selections，不能把 owner 或 pending environment 冒成可重放前件。这里仅核来源/功能正确性，没有密码学弱点研究。

## 2. run_turn 的输入、历史和后继状态（327–855）

入口先看 TurnStartGate。开启恢复时，新输入与 effectful hook 之前撤销旧 Ready；Recovery origin 不重跑新 turn 的 pre-compaction、hook/injection 路径。普通 origin 依序做预采样压缩、required MCP 捕获、context/world-state 更新、技能/插件注入和 TurnStart hook。compaction 的 TurnAborted、ToolCollision 与其余错误有不同生命周期处理：其余错误先发 lifecycle/error 事件再返回 Ok(None)，不能仅见 Ok(None) 就宣称面向用户成功。

采样循环保存第一份 StepContext，后续重新捕获输入及工具快照；新 context-window 请求或达到模型阈值会在仍需 follow-up 时 rollover。模型要求继续与 pending input 是不同来源；stop hook 的带 prompt 阻断可追加输入继续，无 prompt 的阻断被 warning 明示忽略。模型实际请求仍通过 run_sampling_request_future/ModelClientSession，而不是这一模块内部的 neural encoder。

## 3. 输入/hook/技能与 caller 限界（856–1241）

turn_diff_display_roots 从实际环境 cwd 推导 display roots；相对 cwd feature 与最近 .git 祖先模式分开，查找错误采用既有 Ignore 策略。run_hooks_and_record_inputs 对每个 TurnInput 独立检查、记录或拒绝；即使一个持久化返回错误也继续保留后续已 drain 的输入，最终以布尔值让 turn 停止。没有在本次把该布尔聚合擅自改成新的 typed-error 缺陷，因为 hook/persistence callee 的完整用户错误语义不由这一文件单独决定。

required_mcp_servers_for_user_input 明确对 guardian reviewer 不把不可信 transcript 中的 mention 当作 live authorization；其余路径组合明确 mcp://、plugin 声明、connector snapshot 与技能依赖。build_skills_and_plugins 读取真实 MCP snapshot，应用 app policy，处理安装/host skill prompts、plugin/extension input items，并记录调用事实。不能把这些有类型的输入枚举称为自然媒体的字节编码或 NDU 质量训练证明。

## 4. Extension 与 telemetry 不等于 NDU 费用模型（1182–1337）

build_extension_turn_input_items 向每个已注册 contributor 传真实 user_input 和环境 snapshot，并对 contribute future 使用取消包装；产生的是 ResponseItems。track_turn_resolved_config 记录模型、权限、协作模式和用户图像数量等事实，图像数量只是 Image/LocalImage 计数。

run_pre_sampling_compact、previous-model/hash 判定以及 run_auto_compact（1338–1619）维护现有 window/body-after-prefix 语义，按 provider RemoteCompactionSupport 与 feature 选择 remote-v2、remote-v1 或 local；HeptaTurnRecovery 拒绝 pre-turn auto-compaction，但不笼统拒绝 mid-turn/standalone。TokenBudget compact 是独立分支。这里看到的是 token/accounting/window 与运行事实，不能将其换算成已标定物理费用或 NDU 控制最优性。

## 5. 真实 Prompt/工具/模型请求（1621–2053、2654–2855）

prepare_sampling_request_input_future 通过 clone_history().for_prompt(input_modalities) 形成实际输入。build_prompt 使用 ToolRouter.model_visible_specs、并行工具设置、base instructions、output schema；guardian reviewer 对 strict tools 有特定配置。

run_sampling_request 在相同请求循环内使用 ToolCallRuntime、code-mode worker、已执行工具附着/截断规则；首轮 input 与重试从历史重建分开，ContextWindowExceeded 和 UsageLimitReached 分别更新状态且直接返回，只有 is_retryable 才进入已有 ResponsesStreamRetryState。没有另写 retry、费用或权限策略。

built_tools 内部在 MCP/tool planning 前有 hepta_model_only_tool_router 的早退，但 prepare_tool_recommendations 是另一个可调用的预备函数；本文件没有证明该早退覆盖所有上游 discovery。try_run_sampling_request 向 stream_with_policy_future 传 ModelProviderPolicyContext（registry、session/thread/turn stores、thread/turn IDs、request kind、cwd），并在建立 stream 与 stream.next 两处接 cancellation token。该接口是真实扩展接点，尚不能据此声称自然媒体已进入某个具体 NDU encoder。

## 6. 输出 parser、plan 和 realtime 转发（2055–2610）

AssistantMessageStreamParsers 按 item ID 缓存 parser，finish_item 会 remove，response 完成会 drain_finished。PlanModeStreamState 延迟普通消息 start，先缓存 leading whitespace；只在得到非 plan 文本后发普通消息。完成内容还经过 TurnItemContributor，并用 finalized facts 确定 last_agent_message。已完成/已开始标志避免同一 plan 的重复完成。

realtime_text_for_event 只转发 AgentMessage、完成的 AgentMessage item，以及需要用户输入/审批的固定说明加请求 JSON。ImageGeneration、RealtimeConversation 通知、token count、reasoning、tool begin/end 等走 None。因而这条 text mirror 不能充当 image/audio/video 输出质量或神经状态的同义桥。它也没有改变真实 media notification 的其他消费入口。

## 7. 工具 futures、完成和预算（2612–2637、2786–3338）

handle_output_item_done 返回的 tool futures 被放入 FuturesOrdered；响应结束、错误或取消退出 loop 后会 flush parser 并 drain_in_flight，再发 token count、检查 cancellation、发 turn diff。不能把 FuturesOrdered 中尚未 poll 的 future 单独理解成任务已执行完毕。drain 的 Err 调用 error_or_panic 并继续，本次只记录该真实行为，没有在未读全部 ToolCallRuntime 结果转换前新立 typed-error 漏失结论。

Completed 分支先 flush_assistant_text_segments_all.await 和 send_event(RawResponseCompleted).await，再 record_token_usage_info.await。后者又先等待 Session.state，再同步扣 rollout budget。这产生本包另列的真实取消会计窗口，见 P1_COMPLETED_ACCOUNTING.md。该结论限定 shared Session RolloutBudget，不声称 provider 账单、所有 token telemetry 或完整 NDU cost 都会丢失。

Completed 后已有预算结果错误会阻断 follow-up；正常 end_turn=false 要求后继。最后的 cancellation 检查可能优先返回 TurnAborted，这是既有语义，不能在预算修复中顺手改变。

## 8. 现有测试与未执行范围

本文件仅声明 turn_tests.rs。本次额外全文读取其 244 行现有四项源码（pre-turn recovery gate、environment admission、trace sink filter、contributed plan text），全部仍 UNRUN，而且该文件已不在 remaining1922，不加新信用。session/tests.rs 仅取作后续候选 fixture 库，未全文语义读完，完全不计数。6 个 caller/support 原件按 READ_SCOPE.json 的真实区段区分全文/局部；current identity 同字不等于对 current-main 重新全仓审计。

本次新增 canonical 仅上述 turn.rs 1 件。Rust/H/model/provider/普通 ref 写入均0。
