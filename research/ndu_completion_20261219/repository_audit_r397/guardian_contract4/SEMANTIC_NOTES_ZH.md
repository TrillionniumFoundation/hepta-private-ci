# Guardian contract4：完整源码审阅与精确余集

状态：**SOURCE_ONLY，待 Root 接合，Rust/H/model/普通 ref 均 0。**

本批以固定 `85f378d4738b655294ff3b31647a2817ba87232c` 的 3898 canonical 清单为口径，从 Root 已接纳的 2019/3898、remaining 1879 接续。完整读四件 73,727 B、2,005 行：approval_request（516）、metrics（425）、mod（238）、prompt（826）。连续范围和 EOF 在 FULL_READ_LEDGER 中逐项保存；每件有独立语义笔记。

父完整剩集 blob `99796136eb06c9b50a4cdcca9c294dd2d49e7764`，322000 B / f930dcbfc64892a2cf35621569a05a42a3230e2e8615e30102740bb13a448af1。本批四行保留 path/sha/size/cargo_package_root 原字段；按原数组顺序精确过滤后的 remaining 1875 为 `a1f765ed8a8ee0e46d5b5dcd9113daa7200da83d`，321405 B / 6c0b995bc2e64d961bd8717f31ba21c70ada89e64694efce6f00072ff0811a3c，已 create_blob 后完整 fetch 相等。包内仅保存父指针与四行 delta，不重复整份父数组；完整后继数组为独立不可变 blob。**Root 接纳之前正式计数仍是 2019，不自行加成 2023。**

另读取研究分支 ref 原回执，固定为 `ca02a655b5572c25fc1760cdded649d672a68d48`，四件 fresh fetch 的完整字节/OID 均同 baseline。这个身份核对不产生新语义信用，也不称 current main 全仓覆盖。

## 实质结论

- action JSON 保留各具体请求的数据，UI/analytics 投影不是完整请求身份。逐字符串 cap、对象排序与递归不会在大分配前形成整体 action 上限；上游输入门未闭合，未据此虚报新 P1。
- metrics 由真实 review result 发出，区分 decision/terminal/failure；七类 token 是观测字段，不是资金/预算/NDU 扣账。一个 inline 成功 fixture 定义全文已读，仍 UNRUN。
- circuit breaker 的单 turn 最近窗口为 50，且真实 task 启动/完成/中断均有 clear_turn。补读这些入口反驳“map 从不清理”；不宣称清理与所有迟到回调已原子化。
- prompt 的 full/delta version/count 条件、双文本预算、非 user 最近 40 项、UTF-8 边界、宽容 assessment parser 已逐分支读。whole history 预渲染、root authorization 全量 render 与最终输出 cap 的区别明确保留。
- 没有把这四份 reviewer/telemetry 代码当作完整 NDU encoder/law/费用实现。之前 Guardian spawn→register 取消窗口的独立最小修复为 `149298f8388ca61baacb1a30a6497affa057ccad`；该候选未混入本批 canonical 源，也未运行。

支持 tasks/mod.rs 全文保存供复核，但本轮只阅读三个清理块；review.rs 复用已接受包原件并精确重读调用范围。支持信用为 0。所有发现是源码结论，不是生产事故复现；没有新建测试、执行外部服务或修改普通 refs。

# Guardian approval-request 表达与截断：完整源码审阅

## 固定来源与实际范围

路径：`codex-rs/core/src/guardian/approval_request.rs`。固定 canonical 基点 `85f378d4738b655294ff3b31647a2817ba87232c`，Git blob `0e8a4c05973ad5e09695875969da336af9a7d3d1`，16,724 B，SHA256 `a31250ea43c3dc3fa083442e5436f8e0c64c255212dfe968226b04817f75019d`。实际逐字读完 1–240、241–516，至 EOF；只有此整文件提出 1 条新 canonical 信用。固定研究提交 `ca02a655b5572c25fc1760cdded649d672a68d48` 再取全文，字节和 Git OID 均相同；这不是最新 main 全仓审计。

## 输入、表示与真实用途

1. 17–71 的 `GuardianApprovalRequest` 明确区分 ExecCommand、Unix Execve、ApplyPatch、NetworkAccess、McpToolCall、RequestPermissions。每种原始 action 数据和 ID/turn ID 都保留在其类型中。75–97 的 network trigger 与 MCP annotations 是附属上下文；annotations 的若干 Option<bool> 是提示，不在此文件获得执行权限。
2. 99–166 的借用序列化结构及 255–361 的 `guardian_approval_request_to_json` 形成给 reviewer 的 action JSON。Execve 的 program/argv 仍分别保留；network trigger 的 cwd 转为可读路径；MCP 的 server/tool/arguments、connector/account 信息和 annotations 都有显式字段。多数 action ID 没有进入该 JSON，RequestPermissions 的 turn_id 则有；该投影不能当作整个 request 的唯一身份或去重键。
3. 192–209 的 shell command 表示用于 assessment 展示；`shlex_join` 形成可读 command，Shell 与 UnifiedExec 的名称分别是 shell 与 exec_command。363–426 的 `guardian_assessment_action`、428–478 的 `guardian_reviewed_action` 分别形成 UI/分析投影，故意不携带全部 patch/MCP arguments。不能拿这些较短投影替代授权执行对象、完整 JSON 身份或费用账。
4. 480–505 的 target-item/turn-ID 选择有实际分支：NetworkAccess 没有 item ID，NetworkAccess 与 RequestPermissions 使用自身 turn ID，其他 action 使用调用侧 turn ID。507–516 的 `format_guardian_action_json` 先序列化，再截断，再 pretty-print，返回字符串及是否截断。

## 已确认边界与反证

212–247 的 `truncate_guardian_action_value` 对每个字符串调用 16,000-token 对应的截断器；数组遍历全部元素；对象先收集并按 key 排序，再递归处理 value。对象 key 本身没有在此截断；节点总数、深度、整个 JSON 字节数没有在此统一 cap。序列化、排序和递归均发生在最终文本产生之前。

因此这里的真实合同是“逐字符串缩短 reviewer 输入并明确报告 truncated”，不是“在输入大分配前拒绝整个 action”。这属于资源合同的范围限定；本批没有证明上游协议允许无限构造，也没有实际压力运行，不将其升级为已复现的内存事故或新 P1。另一方面，最终 assessment/analytics 缺少 arguments 并不证明授权执行丢参数：原 request enum 仍持有它们，prompt JSON 路径也显式读取。

本文件不实现 NDU law/score/递归目标，不从这些展示字段扣预算。Guardian 的真实执行/取消所有权由此前 lifecycle3 与独立 RAII 修复包处理，本批不重计其支持文件。

## 验证状态

全文 SOURCE_ONLY；没有编译、Rust 测试、provider、H 或普通 ref 写入。此文件没有本地 inline 测试；`guardian/tests.rs` 是另一个文件，本批未假称已读或已运行。

# Guardian metrics：来源、分类与预算边界

## 固定来源与实际范围

路径：`codex-rs/core/src/guardian/metrics.rs`。canonical 基点 `85f378d4738b655294ff3b31647a2817ba87232c`，Git blob `f648695a4da4339c0299d0dd08eb3a77685a1da7`，16,068 B，SHA256 `b127b65d5eff276a30209c7bf2920bfb81ebdca48da2f684af84d7fbb3a78a60`。实际读完 1–225、226–425 至 EOF，含完整 inline 测试。研究提交 `ca02a655b5572c25fc1760cdded649d672a68d48` 的全文相同。

## 实际数据路径

21–52 的 `emit_guardian_review_metrics` 接受已形成的 `GuardianReviewAnalyticsResult`、request source、reviewed action 和 completion latency。它每次发一个 review counter 与完成耗时；TTFT 和 token histograms 只有 Option 为 Some 时发出，不把缺失量伪写为零。支持源码 `guardian/review.rs` 222–241 的真实 `track_guardian_review` 调用它，并把同一结果交给 analytics client；latency 使用 completed_at 与 started_at 的饱和减法。

54–82 共七类 token：total、input、cached_input、cache_write_input、non_cached_input、output、reasoning_output。total/input/cache_write/output/reasoning 字段在本文件显式 max(0)；cached_input 和 non_cached_input 调用 TokenUsage 现有方法，不在本批冒称重新证明这两个方法的全部语义。每个 histogram 克隆同一基础标签并追加 token_type。

84–139 形成 13 个标签：decision、terminal_status、failure_reason、approval_request_source、action、session_kind、had_prior_review_context、reviewed_action_truncated、risk_level、user_authorization、outcome、guardian_model、guardian_reasoning_effort。模型和 reasoning 字符串走 sanitizer，缺失使用 none，optional bool 的未知值有独立表示。141–235 的 enum 映射将 Approved/Denied/Aborted、TimedOut/FailedClosed 和 Timeout/Cancelled/PromptBuild/Session/Parse 等原因分开；没有把超时直接记成批准。

## 测试定义及可主张范围

238–425 的 inline test 模块全部读完。内存 MetricsClient fixture 和 counter/histogram 提取 helper 接通真实 `emit_guardian_review_metrics`；339–424 的成功实例验证 13 标签、模型字符串清理、完成/TTFT 时长和七类 token 值。此为一个确定的测试定义，尚未执行；不能据此声称缺失字段、负数、并发 exporter 或外部 telemetry 已通过资格。

本文件处理观测，不是会计事务：没有 `codex_rollout_budget_units` 扣账，没有持久预算余额变更，也没有 provider 单价或 NDU 风险成本计算。吞掉或延迟某项观测与实际预算是否扣账是不同问题，不能把这些 histograms 当作完整费用来源。这里也未发现需要改计价、权限或重试的源码缺陷。

## 审计状态

SOURCE_ONLY，1 条新 canonical 全文信用待 Root 接合；支持 caller 0 信用。0 Rust/H/model/ref，测试定义不计 PASS。

# Guardian 模块、ReviewContext 与拒绝回路：完整源码审阅

## 固定来源与实际范围

路径：`codex-rs/core/src/guardian/mod.rs`。基点 `85f378d4738b655294ff3b31647a2817ba87232c`，Git blob `0486ccb063da8b3344295bcc1847ece13ef72971`，8,858 B，SHA256 `fd6128c7fec9db98b71e45c92eea1fe942de50355a483a174deac231c8203025`。实际连续读完 1–238 至 EOF。固定研究提交 `ca02a655b5572c25fc1760cdded649d672a68d48` 完全同字。

## 模块与上下文合同

14–51 组织 approval_request、metrics、prompt、review、review_session 等模块与可见性；该文件本身不 spawn reviewer。53–69 定义现有 90 秒 review deadline、普通/特殊模型的拒绝阈值、50 项近期窗口、两类总文本预算、单项文本预算、Node REPL/action 字符串预算和 recent limit。这里没有修改任何阈值。

77–114 的 `GuardianReviewContext` 保留 turn 与环境快照。`from_step` 使用真实 step environments；turn-only 路径用于后台网络审批、预热和可长于 tool 调用的 shell escalation，使用 turn environments。注释明确这些路径没有仍存活的 StepHandle，不能为了统一形状而杜撰一个 step 所有权。118–123 的 assessment 类型只定义风险、授权、outcome、rationale。

## 拒绝回路的精确状态变化

126–201 的 `GuardianRejectionCircuitBreaker` 以 turn_id 为 key。每次 denial 饱和累加 consecutive，向最多 50 项的 bool 环写 true，按 policy 检查连续/近期阈值。首次达到阈值把 interrupt_triggered 设为 true 并返回 InterruptTurn；同一 turn 后续不重复触发。non_denial 把 consecutive 清零并写 false，但不重置 interrupt_triggered，因此不是“批准一次即可无限反复中断”的回路。clear_turn 真正 remove 该 key。map 本身没有全局条目上限；单看这一点不足以判定正常 caller 泄漏。

已补真实 caller 反证，支持文件不加新信用：

- 固定 85f 的 `core/src/tasks/mod.rs` blob `49522d88b0b2e1592768835a07fffb6acf8d65f9`，本轮只读 2350–2405、3490–3555、4360–4410：启动处 2382–2386 清同 turn；正常完成发送并 flush 终态后 3523–3527 清；中断发送并 flush 后 4388–4392 清。保存其完整原字只为复核，不将 178,845 B 全文件冒称本批全语义阅读。
- 已接受的 `guardian/review.rs` 243–263 在同一 breaker mutex 下记录；denial 返回动作后 272–293 再核实际 active turn/turn state，295–323 用现有独立 abort task 保住生命周期。706–736 的 review 终态事件后仍会选择 denial/non_denial 分支。这些分离 await 的范围不能升级为“所有迟到回调与清理已线性化”；本批没有对晚到结果给出完整反例和修复，不新增该项 P1。

上述清理入口直接反驳“全局 HashMap 从来不删”的说法。是否存在跨终态的迟到回调残留需要另外绑定完整 owner/turn 身份交错，不由目录扫描或单个 map 代替证明。

## 资格与研究范围

204–238 仅 cfg(test) 重导出与外部 tests 模块声明，未读到的独立 tests.rs 不计本批信用。没有 NDU 训练目标、费用持久账或模型质量实验。SOURCE_ONLY；0 Rust/H/model/ref。

# Guardian prompt：完整输入路径、预算、解析与边界

## 固定来源和完整阅读

路径：`codex-rs/core/src/guardian/prompt.rs`。canonical 基点 `85f378d4738b655294ff3b31647a2817ba87232c`，blob `c1ff54d213a3ffac42a2db4fa628b8466368c3eb`，32,077 B，SHA256 `21cefd2abb50d2355d1fb969293d71f57851379c21eef48986a5b8649cb921a2`。逐字阅读 1–165、166–350、351–580、581–826 至 EOF。固定研究提交 `ca02a655b5572c25fc1760cdded649d672a68d48` 全字相同。

## 构造与增量证据

41–93 定义 transcript entry、history-version/item-count cursor 及 full/delta mode。124–315 的构造先读取 session history，再读取 root user authorization；这是两个实际 await/snapshot，不是同一读事务。本批不将其宣称为原子统一状态。

delta 仅在旧 cursor 的 history version 匹配且 item_count 未超当前条数时使用，否则回到 full；full cursor 记录全部收集项的计数，不把省略后的文本条数当原 history 版本。175–209 的 prompt 标注 transcript/root authorization 等作为待审证据，不把证据中的文字提升为 developer policy。220–232 遍历并 render 全部 root authorization messages；这部分不经过本文件的 transcript message/tool budget。是否有上游数量/字节门需另查 source，不能由本文件声称已全局有界，也不能仅据此宣称已发生资源故障。

246–250 读取父模型 denied-read 信息；317–347 从 primary environment cwd 或 turn legacy cwd 和当前 permission profile 形成不可读路径说明。这是给 reviewer 的上下文，不是实际 sandbox enforcement。251–261 使用 Node REPL evidence snapshot_since，并保留 fragment sequence/输入条目；其上游证据容量本批未重新证明。NetworkAccess trigger 有独立聚焦分支；其余 justification/retry reason 使用 512-token 截断；planned action 文本与 reviewed_action_truncated 明确传入。

## Transcript 选择与预分配的区别

389–497 先遍历全部 entry，按单项上限渲染文本并计算近似 token，再建立选择位图和 user-index 列表。第一条 user anchor 被保留；最新 user 在预算允许时加入，其余 user 逆序按消息预算填充；recent 非 user 项逆序选择、分别受 tool/message 预算和 40 项 recent limit 控制。最终按原始时间顺序输出，并在省略时附 note。

40 是非 user 的 recent 选择限制，不是所有 entry 的总数量上限。消息/tool 各 10,000-token 等限制约束选出的 transcript 文本；history clone、所有 entry 的预渲染、索引/位图并未因此变成常数内存。这一实现范围应与上游输入合同分开记录，本批不添加任意 cap。

507–638 的 collector 明确过滤 context scaffold，只保留指定手工批准 developer 消息；assistant/user 可读文本、shell/web-search action、function/custom call 与输出按类型转换。call_id 到 name/namespace 的映射用于将输出分类为普通 Tool 或 NodeReplToolResult。call label 的短展示不是完整 callee 身份校验；重复 ID/namespace 的合法性不能由该展示映射单独证明。无文本输出有占位表示，未支持类型不作为消息硬造内容。

## Unicode 与 parser 的精确合同

640–700 的 `guardian_truncate_text` 使用 token-to-byte 估算，prefix/suffix 由 char_indices 边界切分，避免拆 UTF-8。一般分支将 marker 纳入字节预算；但当 max_bytes 小于等于 marker 长度时，直接返回整个 marker，因此不能对任意很小 token_cap 宣称最终字节严格不超过 cap。已读本批实际调用使用固定 512/1,000/2,000/6,000/16,000 等预算，不把未证实的极小 cap caller 构造成当前事故。算法仍扫描原字符串；输出有界不等于所有中间工作有界。

706–755 的结果 parser 首先尝试完整 JSON，失败后尝试首个左花括号至最后右花括号范围；没有输出或仍解析失败都返回错误。outcome 是必需字段；其他字段有明确缺省：allow/deny 对应默认风险、未知授权、空 rationale 的通用文本。762–785 的生成 schema 声明 additionalProperties=false，而本地 serde payload 未使用 deny_unknown_fields；因此不能把模型输出 schema 当成解析端严格拒绝未知 key 的证明。这是现有宽容解析范围，不是本批授权绕过结论。

789–826 把 outcome-only 合同与 include_str 的 policy/template 拼接，tenant policy 进入既定 placeholder。被 include 的两份 markdown 本批未新计全文信用；它们也不构成执行本审计的指令。此文件不实现 NDU joint law、score 梯度、风险费用扣账或输出质量实验。

## 状态

SOURCE_ONLY，完整 826 行含所有分支已读；没有编译、测试、model/provider、H、普通 ref。新增信用仅该 canonical 文件；此前 session/Guardian owner/caller 均零重复信用。对资源总量和迟到回调保留明确未证明边界，不报告未经运行验证的生产事故。
