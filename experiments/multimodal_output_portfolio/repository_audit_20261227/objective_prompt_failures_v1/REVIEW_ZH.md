# Objective/Prompt 第三轮失败：静态归因与最小修复边界

## 结论

目前证据支持两个准备层修复和一个已在最新候选中修好的夹具错误：短任务专属 TMPDIR、预先构建真实 `codex-cli`，以及保持原 deadline 但令 expired fixture 的 `observed_at` 严格早于它。**不能据此认定 35 项都会通过。** 唯一 mock 零请求失败仍缺第一返回错误；没有证据把它归为网络、缺 CLI 或 canonical API 回归。[1][2][3]

本次不修改生产 agentd 或冻结候选，不增加新的候选行为补丁。最新 `3bbfb27ed261…` 已含需要的两行 fixture 修正，再制作同一修复会混淆版本。这里保留原 patch、解析反例、调用链约束，以及未来恢复原始 JUnit 的只读小工具。所有 Rust 内容只读，未编译/测试/运行。

## 1. 实际读到了什么

失败版本为 `c8f88207ae0a…`，原 job `1a2b7afeaf5-d253-3df2e`；保存观测为标准 test exit 100、outer exit 1，331 selected、296 pass、35 fail，另有 6 个默认 ignored，不在 331 条 JUnit 中。已取得固定 `60366fd8` 的 `C8_OBSERVED_FAILURE_CAPTURE.json` 原字，6,795 B，SHA `e3d6caf655da081d73686bd302ce0c8ff5187af8f9b41911b99a481b977095b7`，Git blob 也重算相符。[1]

这份原件含五个非 SUN_LEN 的完整保存错误片段，以及 30 个 SUN_LEN 的汇总。它不是完整原始 stdout/stderr/JUnit。真正第三轮 JUnit 为 137,949 B / `a27bfd8c98aeab7b561c8e62cdbefd589758a14e26097b2d4bb2580b102a2924`，两个失败档案为 57,709 B / `3dd3e6b1…` 和 85,651 B / `4027506b…`，目前仍在离线 ROG，未在本片读取。[2]

完整 75,606 B 的最新 patch、两行 fixture patch、来源绑定和 GitHub gate guidance 均已读。17 个 patch 文件段全部审读；其中 7 个新增文件可由完整 add hunk 精确提取，长度/SHA256/Git blob 与 `RUNTIMEFIX_SOURCE_IDENTITY.json` 七项全同。余下 10 个修改文件仅有实际 patch 上下文，没有把它们称为已恢复完整 workspace。[3][4]

## 2. 35 个失败的分层归类

| 数量 | 保存错误 | 当前能确定的层次 | 最小处理 | 尚不能确定 |
| ---: | --- | --- | --- | --- |
| 30 | `SUN_LEN` | 保存汇总指向 Unix socket 路径限制，测试准备阶段阻断 | 使用既定短、专属 TMPDIR；保留实际路径与原测试 | 未逐例读 30 个栈/路径，不能保证全部同一根因或后续语义都通过 |
| 3 | `Cargo binary was not found: codex` | 真实 CLI 构建产物缺失 | 同 workspace/locked/profile/target 先构建真实 `codex-cli --bin codex` | 缺产物之后的 driver/owner 语义尚未被这些失败验证 |
| 1 | `InvalidSnapshot("admission")` | expired fixture 在 WAL append 阶段就被拒，未到预期 deadline guard | 使用 3bb 已含的 observed_at 两行修正 | 新版仍需标准 Rust 实跑，静态修正不是失败已通过 |
| 1 | mock expected 1 / received 0 | 请求未到指定 mock；原始第一错误未知 | 先保全 caller 的早期 Result/阶段，再审目标 test 和调用链 | 不能归因于上述三类，也不能直接判定生产语义回归 |

三个 CLI 失败的精确名字是 `actual_driver_captures_censored_evidence_and_recovers_cancelled_reply`、`actual_driver_journals_before_observer_and_cold_recovery_never_resubmits_or_appends`、`cold_history_preserves_outcome_ack_without_claiming_relation_admission`。它们给出的同一真实 fallback 为原 target 下 `dev-small/codex`。既定修复命令来自冻结 gate guidance：在 `source/codex-rs` 下用同一个绝对 `CARGO_TARGET_DIR` 执行 `cargo build --locked --profile dev-small -p codex-cli --bin codex`。不造 shim，不设置虚假 `CARGO_BIN_EXE_codex`，不改锁文件。[1][5]

SUN_LEN 不需要修改 canonical 身份检查。既定 `/tmp/h222d-obj4` 是短路径准备方案，不能从其名字直接推断未来所有 socket 都合规；下一实际仍应记录产生的路径字节。此处没有绕过 sandbox、修改全局网络设置或降低原 authority 门。

## 3. 可以静态确认的 fixture 修复

失败测试为 `state::isolation_tests::current_durable_run_start_requires_live_owner_trust`。保存栈明确在 C8 的 `state_isolation_tests.rs:631` 执行 `append expired durable record` 时出现 admission 拒绝。因此它没有验证到最终想测的 `durable objective deadline has expired` 分支。[1]

新 patch 保持 `deadline_unix_micros = now_ms * 1000`，只在它前面写入：`observed_at_unix_micros = (now_ms - 1) * 1000`，减法用 checked_sub。对实际正的 host 毫秒时间且乘法在 u64 内时，有 `observed_at < deadline`；而运行时 deadline guard 仍计算 `deadline_ms = deadline_unix_micros / 1000 = now_ms`，于是 `deadline_ms <= now_ms` 仍拒绝。它修的是“合法但已过期的保存 record”这一夹具构造顺序，没有延后 deadline，也没有删掉 WAL/AuthBus 或断言。[3][4]

本片没有取得 WAL 全部实现，所以该算术只解释这项明确的时间关系，不能替整条 admission 不变量作完整证明。不能把“append 预期能越过此错误”写成“live owner trust 已测试通过”。原两行 patch 已原字保存，没有在冻结文件上再次修改。

## 4. Mock 零请求仍未归因

失败名字是 `runtime_codex_product_caller_commits_one_authorized_terminal_turn`。保存片段只显示 wiremock 在校验时发现零匹配请求，未显示最早的 caller 错误。本机没有完整 test/caller 原文，后续 GitHub 获取因 rate limit 停止，ROG 不能读取。[1][6]

因此不制作猜测性修补，也不把 `.expect(1)` 改为允许零。后续最小诊断应保留：caller 的返回 Result、真实 child status/stderr、已到达的最后阶段、是否进入 physical provider、mock 实际收到的请求列表。应在 teardown 之前记录这些值，避免最后的 mock 失败成为唯一可见错误；保持原预期请求数和成功断言。只有在确切原调用链显示表示/参数错误时才给下一份新候选 diff。

## 5. 与 NDU 全局目标真正相关的 API 接线

新候选已经补上一个实质的借用式入口：`AgentdIntelligenceInvocationProviderV1::build(identity, record, objective)`。`objective` 由真实 ObjectiveRuntime 在 publication/readback 后构造，持有原 envelope、profile、context、published record 及同一个 Prompt owner；provider 返回后又严格检查三份 objective 输入未替换。新测试中的 observer 主动返回 NOT_READY，不能把“看到了真实 publication”当七 owner 已就绪。[4]

这个接口能承载未来 NDU 的全局目标绑定，但目前没有把研究里的 C0/CE 数值、400-state 或硬输出分数转成生产 canonical 目标的实现。必须保留这些区别：

- `objective_digest`、`objective_function_v1_digest`、完整 semantic bytes 与 admission/profile/revision 是原目标语义绑定；不能用一个保存 F64 utility 或其摘要代替。
- `RunSnapshot` 的 generation/fence/currentness 是执行身份，不是研究的连续状态向量。模型、状态、费用、horizon 和 terminal 定义仍需真实 owner 来源及显式映射。
- Prompt enumeration 使用同一真实 registry、实际候选 payload/model tuple，并核当前 snapshot 与时效；它返回候选且保持 DENY_ALL，不产生选中/采用/FinalUse 权限，也不生成未经校准的收益值。
- 生产 runtime 的微秒/毫秒期限与研究模型中固定 h 是不同量。当前 floor 检查是保守期限处理，不应据此量化研究 h 或更改 NDU 数学定义。

两处费用与资源边界可直接从本候选源码看出，但**不是已查明的 35 失败原因**：

1. `state.rs` patch 中同步 `provider.build` 在 runner 的 `owner_timeout` 区域之前执行。一个 provider 即使最后超时被拒，也可能已经花掉超过后续 request budget 的准备时间。下一版必须显式计入/限制这段工作，不能把其成本算零。另有已记录、尚未取得原字的 budget-v3 候选，本片不重造或假称它已解决。
2. owner worker 的超时调用 `abort` 只停止等待，不能由此保证已经开始的 `spawn_blocking` 同步工作被强制终止。真正的总工作上界需要合作式预算或独立有界 worker，以及实际返回/未返回的记录。[3][4]

另一个需补读的状态边界是成功 `start_run` 后、`attach_context` 前又检查时钟。若此时过期，源片段会返回错误；旧 run owner 的 mutation/rollback/reconciliation 全文未取得，因此本片只列出需要核实的部分准入语义，不臆造 abort API，也不把它判为已证实回归。[4，patch 1751–1766 行]

## 6. 下一次标准 gate 的最小范围

保持真实 `9f1ae428…` baseline、`3bb…` patch 和全部 17 文件身份；工作流控制提交与测试 baseline-plus-patch 分开绑定。先准备真正 CLI 与短专属 TMPDIR，再执行原标准 `just test -p codex-hepta-agentd --locked --retries 0 --cargo-profile dev-small`，不删失败测试、不改特性/依赖/鉴权。所有失败也保存完整两流与新 JUnit；九个 required test 应逐项核真实、非 skipped、非 failed 的结果。最后只有成功才按原 fix/fmt/diff gate，且格式化必须确实覆盖 changed files。[3][5]

这些是未来门的要求，不是本片可执行授权。`inspect_original_junit.py` 是 4 KB 的独立只读恢复工具，只接受精确长度/SHA 的旧 JUnit，保存原字后枚举完整 testcase 和错误片段；只做了 AST 检查，没有执行，也没有访问缺失的文件。它不编译、不启动测试、不读模型/目标、不联网。

## 7. dc1581e 的现有 Actions

一次正式 GET 返回该完整 commit `dc1581e998377b6956862fd5da9e3ab6b296644c` 的四项：`blocking-ci`、`v8-canary`、`Hepta architecture convergence`、`PR #8806`。当次全部 `queued`，conclusion 为 null；classic status 为 pending 且没有 status 项。没有已有完成结论，不启动/重跑/轮询 workflow。即使这些 workflow 后续成功，也要核它们是否实际应用并测试这份未激活候选，不能仅按研究分支 head 相同就追认 3bb。[7]

随后读取 `RETAINED_H_TOOL_RESPONSES.json` 收到 GitHub 403 rate limit。完整原错误已保存，request ID `E3BF:B532C:5284F33:EF85F2A:6B312125`，错误正文服务器时间 `2026-12-27 14:31:16 UTC`；响应没有暴露 reset/retry-after 信息，未另请求 rate_limit。根明确要求停止 API 后没有追加探测。[6]

一次本地 Git 对象只读查找未返回内容即中止；之后显式 `--no-lazy-fetch` 的三个固定对象查询均返回本地不可得。没有用另一通道重试 GitHub，没有 H/远端或云 START，也没有生产源或 ref 写命令。

## 原件索引

[1] `originals/C8_OBSERVED_FAILURE_CAPTURE.json`、`failure_fragments/`、`FAILURE_CLASSIFICATION.json`。

[2] `retained/THIRD_GATE_OBSERVATIONS.json`：原第三轮工作/返回与尚缺档案 pins；不是本片重读原 JUnit。

[3] `retained/SOURCE_TEST_BINDING.json`、`RUNTIMEFIX_SOURCE_IDENTITY.json`、`expired-admission-fixture-v1.patch`。

[4] `retained/patch-runtimefix-3bbfb27ed261.patch`、`added_sources/`、`ADDED_SOURCE_EXTRACTION.json`、`NDU_OBJECTIVE_INTERFACE_REQUIREMENTS.json`。报告中的 patch 行号指保存 patch 文件行号；七个新增文件另有原源码行号。

[5] `retained/GITHUB_GATE_GUIDANCE.md`、`NEXT_GATE_REQUIREMENTS.json`。

[6] `tools/RETAINED_H_TOOL_RESPONSES.tool.json`、`access/GITHUB_403.original.txt`、`ACCESS_LIMITS.json`。

[7] `originals/actions_runs.json`、`originals/commit_status.json`、`ACTIONS_OBSERVATION.json`；四个 run 的固定 URL 在该观察中。
