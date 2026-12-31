# PR 8892：四项 CI 失败的只读诊断

2026-12-30。仓库 `TrillionniumFoundation/hepta-private-ci`；[PR 8892](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8892)；固定 head **`0b83b0fecd4ae4ccbb74af26e4e17f374f82fc48`**；Actions run **`52793099075`**。四个 check-run 均绑定该 head 并返回 `completed/failure`。本报告不代表以后更新的 head，未重跑 CI、修改仓库或门禁。

**三项已取得具体失败日志，直接失败路径均非本轮新增研究路径；cargo-deny 已确认失败步骤，但具体 stderr 尚未取得，不能称已闭合。** 本轮自己的 prior_stage_b 大文件门禁由 root 单独处理，不因本报告而被豁免。

## Head 与改动范围

PR 元数据及完整 changed-filenames 返回 **76 文件，全部位于 `research/wsp_weight_edit_20261230_9b72/`**。没有 `.github`、Cargo manifest/lock、deny 配置或下述失败旧路径的变更。

Windows WAL 显式 checkout head `0b83b0…`。Windows clippy 与 build-test 使用 merge `c885cdbdff3f22c8d0cc74d05ba25b45aaf83167`；build-test 日志显示将该 head 合入 `4a7ab4e339eb57cb34ab05e382aa68b0bb58290f`。查询时 PR base 已为 `82165fa95b6b703256419d9e8ec070bcde0c8c90`，不能混淆当前 base 与实际执行的 merge 基底。

## 逐项结果

| 作业 | 实际失败及执行范围 | 与本轮路径的关系 |
|---|---|---|
| [Windows WAL — 163418851091](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52793099075/job/163418851091) | checkout 创建旧研究树文件／目录时报 **Filename too long**，Git exit **128**。随后 `bad revision 'HEAD'` 是 checkout 未完成的级联；日志没有执行 WAL 测试。 | 直接错误位于旧 `ndu_portfolio_continuation_20261229` 中嵌入的 `science_repo/research/...`，不在 76 个变更文件内。 |
| [Windows clippy — 163418850873](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52793099075/job/163418850873) | checkout 同样因 **Filename too long** 退出 **128**。步骤元数据确认 Prepare Bazel CI 与 clippy build **skipped**；后续 `git_read_failed` 和 dirty-worktree 是失败 checkout 的后果。 | 错误在旧 `completion_ndu_control_v1/science_repo/...` 与 `compute_choice_prefix_fraction_v1/public_actual/basis_repo/...`。没有本轮 Rust/clippy 编译失败证据。 |
| [cargo-deny — 163418849615](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52793099075/job/163418849615) | Checkout、工具链、tracked RustSec advisory policy 均成功；第 7 步 **Run cargo-deny failure**，其后 clean-worktree 成功。具体 stderr **未取得**。 | 本 PR 无依赖／deny 配置变更，但不足以判断实际原因。不能猜测漏洞、许可证、网络或既有基线错误。 |
| [build-test — 163418849600](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52793099075/job/163418849600) | 第 21 步 Check formatting 失败。`just fmt-check` 调用 `buildifier -mode=check -lint=off`，下列五个既有文件被标记 `# reformat`，最后 Bazel/Starlark formatting exit **1**。Prettier skipped；clean-worktree 成功。 | 五个文件均非新增研究路径；实际失败是旧 JSON／日志被该格式命令选作输入后未通过，不能说成新模型或 Rust 单测失败。 |

Windows 共有的完整报错路径之一：

```text
research/ndu_portfolio_continuation_20261229/natural_inputs/completion_ndu_control_v1/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/completion_ndu_control_v1/native_evidence_v1/NATIVE_FINAL_GATE_RECEIPT.json
```

buildifier 实际标记的五个文件：

```text
research/hcsn_continuation_20261228/editing/native_bridge/build_1/BUILD.json
research/hcsn_continuation_20261228/editing/native_bridge/build_2/BUILD.json
research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/history/persistent_context_transport_source_v1/BUILD.stdout.log
research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/history/persistent_context_transport_source_v2/BUILD.stdout.log
tools/hcsn/reflected_normalized_bp_20261222/qualification/BUILD.json
```

以上仅确认实际失败路径不属于本 PR 改动，**没有运行 base 对照 CI，也没有声称 base 的相同作业已独立复现失败**。

## cargo-deny 证据缺口

目的工具 `github_fetch_workflow_job_logs` 对该 job 三次返回 `Transport closed`；其余三项日志读取成功。一次通用 GitHub GET 回退被工具以 `INVALID_ARGUMENT / endpoint not allowed` 拒绝，未绕过。check-run 的 annotations_count 为 0，summary/text 为空，无法从注释补齐。

因此具体依赖、规则、错误码与归因仍须同一 job 的可读取日志。连接错误是诊断日志获取失败，不能当作原 CI 的失败原因；本报告不重跑作业来替代缺失证据。

## 证据保留

同目录 `CI_OTHER_FAILURES_EVIDENCE.json` 保存固定 head/run/job IDs、76 文件清单、四项 check-run 状态、cargo-deny 步骤与读取失败记录、三份已读日志的精简原文和行号。上面的固定 job URL 可复核完整作业。architecture、contract checkout、codespell 与大文件门禁由 root 另行处理，本次未重复运行或修改。
