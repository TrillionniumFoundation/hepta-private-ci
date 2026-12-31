# 外部采纳与后继请求：四个实际 owner 回归的待测源码

本阶段连接 `ae0885854e40994cc88211fe8679aad289150cb9` 的真实宿主/发布夹具，新增独立 Linux integration target `external_mcp_cell_adoption`。以下是固定源中的待执行断言；当前 Rust 执行数为 0，不把测试源码数量当作通过数量。

| 顶层 nextest 用例 | 源码中验证的具体行为 |
| --- | --- |
| actual_external_adoption_changes_second_original_request_and_preserves_history | 原始外部调用、双门控候选、真实发布/冷载、stale 拒绝、实际双 owner 采纳、第二次新 thread/request 与新代权重数值输出、错 request 拒绝、后续 frontier reset 后旧历史不重装 |
| actual_external_adopted_use_refuses_training_source_revocation | 先成功读取实际新 head，再单独撤回训练 Replay；下一来源仍有效，预测在 head-owner 调用前拒绝；独立 artifact withdrawal 后 current-use 拒绝，已采纳历史保留 |
| actual_external_adopted_use_refuses_next_source_revocation | 单独撤回第二次请求的 Replay，训练来源仍有效；其余状态与上一用例对称，避免双重撤回掩盖错误 |
| actual_external_next_source_for_other_scope_cannot_use_adopted_head | 第二次真实原始观察和两矩阵执行均成立，但真实 Replay 被授予另一 parameter scope；新接口应在 head-owner 调用前拒绝，实际 current owner 仍有效 |

第二次输入由同一 ordinary connection 发出真实新 thread/start 与 turn/start，使用不同 user-message/RPC 身份。监督工具标签没有进入输入。原始每字节 Q24 输入经过两份实际 selected payload，仍需原独立 FinalUse 与 worker WAL；独立 i128 标量表达式核对两矩阵与新 head 的实际定点截断。旧系数只作同一真实特征上的数值反事实，旧代 serving API 必须拒绝新代 batch；测试要求新旧数值 logits 确实不同。

每个顶层用例由 nextest 独立进程持有一个原 home override，不在同一测试内再装第二个 Agentd home。每次完整用例预期实际 HTTP MCP 调用 2 次、模型 Responses 请求 4 次；后续 head 读取和失败不能额外调用 teacher/MCP。这些计数来自真实 fixture 收到的请求，不是有用工作收益或任务质量指标。

四个用例都使用同一实际 Memory store 的两份不同 grant。因此，生产接口允许两个不同 owner 的参数形状没有在本组升级为跨运营商部署资格。错 owner、恰在两来源读取之间的并发撤回、采纳后读失败的实际时点、跨进程 bundle/state 恢复仍未由这四例覆盖；两来源先后重验也不等于联合原子撤回事务或返回瞬间的撤回保证。

实际资格需要同一冻结源的 CLI 与 `just test --locked -p codex-hepta-agentd --test external_mcp_cell_adoption --test-threads=1`。既有 `external_mcp_cell` target 共享新增 Pair fixture，后继也应回归；原 3c3 和 42ca 的资格分别绑定原固定源，不能沿用到本批。按仓库顺序完成相关 scoped tests 后再 `just fix`、最终 `just fmt`，不在修改后将旧结果作为新源通过记录。
