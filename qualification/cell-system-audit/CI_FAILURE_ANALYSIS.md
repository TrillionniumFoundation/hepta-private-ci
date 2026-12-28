# 固定主线 CI 根失败审查

固定对象：`7f467abbd6d64bf4c939010d2f0863499f3fd09c`。本报告读取该 commit 的既有 GitHub Actions 日志与 Git blobs，覆盖指定的五个 job，并沿 Windows Bazel aggregate 继续读取两个取消 shard。**全局 CI 仍为 failure；本次审查闭合的执行失败数量为 0。** 结果可用于确定下一步修复范围，不能充当后续分支的资格证明。

没有触发 workflow、重跑 job、编译 Rust、运行 Rust 测试、新增学习实验或修改产品源码。本次只新增本报告及 `CI_FAILURE_ANALYSIS.json`；此前交付的 `STATUS_AND_CI_REVIEW.md/.json` 保持冻结。

## 1. 结论与证据范围

| 指定 job | 已观察到的直接原因 | 归因与未闭合项 |
|---|---|---|
| [cargo-deny 152144809555](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742336/job/152144809555) | `Run cargo-deny` 步骤失败；前置 tracked RustSec policy 成功 | 具体 dependency、规则或服务错误未知。日志工具连续三次返回 `Transport closed`，没有生成虚构的日志 SHA |
| [Windows argument lint 152144662381](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742505/job/152144662381) | 276 次有效 lint 诊断，去重为 163 个位置，覆盖 62 个源码文件 | 已证实源码 lint 问题。固定 workflow 对此 job 设置 `continue-on-error: true`，因此它不能单独解释全局 workflow 失败 |
| [Linux ARM archive 152144662298](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742505/job/152144662298) | runner 收到 shutdown signal，进程退出 143 | 终止行为已证实，发起者未知；运行 13 分 58 秒，不能归为该 job 的 60 分钟预算到期 |
| [Linux x86 remote shard 152157755973](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742505/job/152157755973) | 5,284 tests run，5,275 passed，9 failed，15,612 skipped；退出 100 | 存在真实测试失败。两个 MCP hook 用例共享有源码支持的 fixture/环境边界错误，其余失败逐项保留已知症状和未确认根因 |
| [Windows Bazel aggregate 152176839622](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742336/job/152176839622) | 下游 shard 汇总结果为 `cancelled`，aggregate 退出 1 | 它自身不执行 Bazel 测试；两个真实 shard 的缓存错误、取消时间与未完成进度见下文，不能重复计为新根失败 |

完整 95 checks 计数仍为 **46 success、24 failure、19 cancelled、6 skipped**。本报告指定五个 failure check 以外，仍有 19 条 failure check 没有逐项诊断；其中包含后继 aggregate，也可能包含独立失败，不能把 19 解释成独立根因数量。完整清单与原始 check metadata 在 JSON 和前一份状态报告中保留。四个 Hepta scoped shard 的既有成功结果不改变这些全局失败。[固定 commit 的 checks](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7f467abbd6d64bf4c939010d2f0863499f3fd09c/checks)

## 2. Windows lint：源码问题成立，执行门禁范围也必须准确

日志中有 **274 次 `uncommented_anonymous_literal_argument`**，按类型、路径、行、列及参数名去重后为 **161 处**。另有 **2 处 `argument_comment_mismatch`**：`codex-rs/app-server/src/external_agent_migration/session_importer.rs` 的 527、528 行使用 `/*nsecs*/`，解析出的参数名为 `nanoseconds`。合计 276 次有效诊断、163 处唯一位置、62 个源码文件。31 条“aborting due to previous errors”属于编译摘要，未重复计为缺陷。

全部 163 个位置已对照固定 Git blob 的源码行。153 个匿名参数位置可以直接匹配诊断打印的源码片段；8 个位置需要去除 rustc 为显示宽度添加的行首省略号后匹配。两个 mismatch 位置也直接匹配。JSON 保留 occurrence 列表、去重明细、原始日志片段、固定源码行、Git blob 与 SHA-256；没有仅凭关键词数量把重复编译当成新增缺陷。

典型实例包括 `Timestamp::from_timestamp(seconds, 0)` 的 `nanoseconds` 参数、automation 生命周期调用中的 `None` 参数、agentd 的版本号/代际参数和 worker-host 的布尔参数。修复范围应是对应调用点的准确参数注释或适合该 API 的显式类型。实际 lint 规则来自仓库自己的 [argument-comment-lint 定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/tools/argument-comment-lint/README.md)。

固定 [rust-ci-full workflow](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/.github/workflows/rust-ci-full.yml#L102-L111) 明确将这一 suite 标为 opt-in，并在 `argument_comment_lint_prebuilt` 设置 `continue-on-error: true`。因此，报告把它归为已证实的源码质量失败，同时保留它的非阻断配置。它不提供功能正确性证明，也不能作为“全局 CI 全部只是基础设施问题”的依据。

## 3. Linux x86 remote shard：九个失败分别意味着什么

该 job 的原始 nextest 汇总为 5,284 执行、5,275 通过、9 失败、15,612 跳过。九个失败在最终摘要中全部为 `TRY 2 FAIL`，已经历 CI 自身的第二次尝试。这里的 skipped 是原始 shard 执行摘要中的跳过数量，不应改写为 passed。[原 job 日志](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742505/job/152157755973)

固定 [platform workflow](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/.github/workflows/rust-ci-full-nextest-platform.yml#L337-L347) 启动 Docker remote test environment，随后以原有 hash partition 执行 nextest。日志实际记录了 `CODEX_TEST_ENVIRONMENT=docker` 与 remote exec-server 地址。`build_with_auto_env` 的[定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/core/tests/common/test_codex.rs#L503-L525)明确选择配置的 remote environment，这一事实是判断 fixture 路径和网络地址归属的依据。

| 失败用例（省略共同 suite 前缀） | 日志直接证明 | 源码支持的判断及限制 |
|---|---|---|
| `cyber_model_user_approval_never_offers_a_reusable_prefix` | 257 行最终命令输出断言失败 | 前面的 approval 选项断言已执行至此。测试命令为 `git version`，Docker setup 只显式安装 python3、zsh、bubblewrap；remote git 缺失是具体候选。实际工具输出没有打印，尚未确认原因，也没有证明 approval bypass |
| `executor_stop_hook_rejects_mismatched_environment` | exec-server 请求 `127.0.0.1:<port>/node-repl` 初始化失败 | host WireMock URL 被配置给 `environment_id=remote`；Docker 与 host 不共享 loopback。这是有源码和错误地址共同支持的 fixture 边界问题，预期环境拒绝断言尚未获得资格 |
| `executor_stop_hook_runs_after_attachment` | 同样的 node_repl initialize HTTP 错误 | 使用同一个 fixture，与上一行共享根因；是第二个失败用例，不应计作第二种已确认机制 |
| `disconnected_network_request_explains_failure_to_model::plain_http` | `No such file or directory (os error 2)` | 用例说明测试 controller-local proxy，却使用 `local(test.config.cwd)` 和 host `fs::write(test.config.cwd/disconnect-now)`；builder 的 config.cwd 来自 remote TestEnv。路径归属不一致是有根据的候选；日志未定位具体失败 syscall |
| `remote_guardian_network_decisions_are_scoped_to_each_request_and_environment` | 2609 行在网络批准请求之前收到 TurnComplete | 缺少具体失败 phase 和命令输出。fixture、执行路径和产品事件顺序尚未区分，不能宣称 Guardian 算法本身已被证明错误或无误 |
| `remote_exec_materializes_target_roots_before_sandbox_selection` | WireMock 期待两次请求，实际零次；服务器没有收到请求 | 失败发生在 mock 校验/析构处，可能覆盖更早的错误；没有获得目标权限行为本身的成功或失败结论 |
| `tool_start_is_not_called_when_pre_tool_hook_prevents_execution` | `update_plan` 的 lifecycle history 非空，300 行断言失败 | fixture 在 host 临时 home 写 Python hook，并使用 auto remote environment。日志缺少 hook stderr 和实际 placement；hook 未运行与事件顺序回归仍需区分 |
| `rejected_queue_messages_remain_durable_and_block_followups` | ENOENT，backtrace 指向该 queue 用例 | fixture 写 host hook，2527 行读取 host `queue_prompt_hook.log`。日志缺失是具体候选，但 trace 不足以确认这个 read 正是失败点，也不能直接判定 durable queue 回归 |
| `core_error_after_started_never_releases_ambiguous_dispatch` | 等待 `queue_blocking_prompt_hook.entered` 十秒到期，两次都失败 | marker 位于 host 路径；核心 ambiguous-dispatch 断言在 marker 等待之后。当前证据没有说明 hook 为何未让 marker 可见，单独延长十秒 timeout 缺少依据 |

两个 Stop hook 的具体连接关系可以在 [fixture 配置](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/core/tests/suite/hooks_executor.rs#L292-L317)、[remote environment 选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/core/tests/suite/rmcp_client.rs#L191-L199)与 [Docker setup](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/scripts/test-remote-env.sh#L55-L64)中交叉核验。其余每个用例的源码片段与错误原行已分别保存到 JSON。明确区分“日志观察”“源码支持的推断”和“未取得的因果证据”，防止把九项失败强行并为一种原因。

## 4. Windows Bazel：aggregate、缓存异常与预算证据

指定的 aggregate job 只有一项条件检查：`needs.test-windows-shard.result != success` 时退出 1。原日志显示该值为 `cancelled`；固定 [workflow 的 370–386 行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/.github/workflows/bazel.yml#L370-L386)与此吻合。

继续读取两个 cancelled shard 的完整日志后，得到下列事实：

| 子 job | GitHub 起止间隔 | 固定预算 | 取消前最后进度 | 缓存相关匹配日志行 |
|---|---:|---:|---|---:|
| [shard 1，152144810216](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742336/job/152144810216) | 60 分 15 秒 | 60 分钟 | `99 / 175 tests`，仍在编译 `core-unit-tests-bin` | 4,607 |
| [shard 2，152144810192](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742336/job/152144810192) | 60 分 18 秒 | 60 分钟 | `87 / 168 tests`，仍在执行 app-server 测试与其他 actions | 4,500 |

缓存日志反复出现 `Remote Cache: UNAVAILABLE` 及 BuildBuddy 服务错误。表中数字是匹配日志行数，包含重复信息和 stack lines，不能解释为独立 outage 次数。两条测试进度也不是最终通过数量。两个 job 最后均为 `The operation was canceled.`，没有完成最终测试汇总。

固定 [budget 配置](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/.github/workflows/bazel.yml#L236-L252)对 shard 1/2 保持 60 分钟，3/4 为 90 分钟，`fail-fast: false`。时间、配置与进行中的构建共同高度支持预算到期；缓存服务错误是直接观察到的贡献因素。具体 cancellation actor/annotation 未成功取得，因此 JSON 仍把“由预算触发取消”标为推断，没有冒充平台明确声明的原因。

shard 3/4 的 check metadata 为 success，本次未读取其完整日志，也未借此推断 shard 1/2 未完成的测试已通过。后续应先排查具体缓存可用性和冷构建耗时，再依据实际耗时调整资源或 job 预算；保留现有测试目标与每个测试的 deadline。

## 5. ARM 与 cargo-deny 的未决项

ARM archive 日志末尾先是普通编译 warning，然后报告 runner shutdown signal 和 exit 143。其 job 从 `2026-12-15T00:18:25Z` 至 `00:32:23Z`，共 838 秒；同一固定 workflow 的 archive 非 Windows 预算为 60 分钟。因此可确认 runner 终止，不能确认 OOM、编译错误、60 分钟超时、人为取消或服务商回收中的哪一种。需要这个 exact job 的 runner/cancellation metadata 才能继续归因。[ARM job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742505/job/152144662298)

cargo-deny 的 steps API 可用：checkout、toolchain、tracked RustSec advisory policy、clean worktree 都成功，失败位于 `Run cargo-deny`。日志专用工具三次传输关闭；通用 fetch 对未支持的 job/annotation endpoint 返回明确的 endpoint 限制，均留有原响应记录。固定 [cargo-deny workflow](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/.github/workflows/cargo-deny.yml#L24-L41)证明实际调用的 action 与 manifest，但不足以从配置反推某个 crate 或某条 advisory 是根因。记录保留 `log_sha256: null` 与明确的未知分类。

## 6. 证据身份与审查边界

以下 SHA-256 针对 GitHub connector 返回的**完整 decoded log 的 UTF-8 字节**，保留返回的 BOM 与 CRLF；它们不是 GitHub 压缩下载包的 digest。完整日志已读出并计算 hash；仓库 JSON 保留可定位的原行截取。写入 scratch 时核对 UTF-8 字节数、Unicode 字符数和 chunk 边界，未切断 surrogate pair。

| Job ID | UTF-8 bytes | SHA-256 |
|---|---:|---|
| 152144662298 | 398,286 | `eefe0d198a1433413eccb1dbc718217896135d02236dac5ff6cd23e178f8b120` |
| 152144662381 | 638,315 | `93fc29ddb881498e6853a3233a255f76ea1fc951bece9032ef7a771299474344` |
| 152144810192 | 7,807,438 | `6d2608d3c096a0bb22f8b2dc24347446626f51b3b1e334940b56d735301a9276` |
| 152144810216 | 8,017,699 | `8a3f29881fc0606f1a4277df3c69bf9610e6521ddad3e5ab3b7c2cdaf5c42a4f` |
| 152157755973 | 435,297 | `b67ef0ba5f6e11a5f0de45d8ec135554c05784d1a788017da9968a3239ebd192` |
| 152176839622 | 2,647 | `3bd71ac31f3113f947af673e1e2fec75999fdaae9519e03618d1d1f7aa8f2ea7` |

JSON 同时保存 76 个实际读取的固定源码文件的 Git blob、SHA-256 与规范 URL；source identity 始终来自 `7f467ab…`，不取当前工作树的后续改动。它还绑定前一份状态 JSON 的 SHA-256，保留原 95 checks 计数、所审 job metadata 和未逐项诊断的其余 failure checks。

本轮没有新的效能数据或运行资格。后续最有价值的工作是：让 controller/remote fixture 的网络与路径归属一致；为剩余断言保留实际工具输出与 hook stderr 以区分产品和 fixture 原因；取得 cargo-deny 与 runner 终止的缺失日志；针对已观察到的缓存和预算瓶颈安排有明确完成判据的验证。修复、执行及 exact-candidate 证据形成后，才能把相应失败记为闭合。

配套 `CI_FAILURE_ANALYSIS.json` SHA-256：`0ed04ee0e97dc304971c7f74be7feef9f15d94c9c1435f70bafa5ee102351ad3`。
