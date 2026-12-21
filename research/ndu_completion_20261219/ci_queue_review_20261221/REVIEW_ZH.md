# PR 8660 与 main 的 CI 队列：有界只读快照

## 当前可确认的结论

2026-12-21 **08:04–08:07 UTC** 的本次读取中，指定的两条历史 blocking-ci run 都已经是 `completed/cancelled`，不能继续描述为“当前 queued”。当前 main 仍固定于 `7e6060e2290d126527565933ba74a50836990ed0`，它的 blocking-ci push run `50725735398` 则仍为 `queued`。返回资料没有给出原排队原因或两次取消的发起者；这些原因保持 **unknown**。

只读范围共 13 次成功的 GitHub GET，另有两次精确 check-run 详情读取被工具拒绝、未获得细节且未重试；一次 GitHub 官方并发文档读取。没有触发、重跑、取消任何 job/run，没有改 workflow、分支、保护配置或门禁。没有读取组织额度、账户、secret 或凭据。没有持续轮询。

## 1. 两个指定历史 run

| 固定 head / run | API 创建时间 UTC | API 更新时间 UTC | 当前终态 | jobs |
| --- | --- | --- | --- | --- |
| `4da4cf3115b98b16cbc39e8b9f8ee958f2f161a6` / [50755024842](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50755024842) | 07:53:08 | 08:01:31 | completed / cancelled，attempt 1 | 13：6 cancelled，7 skipped |
| `ebf2909c20e1face3139fe089a23fd8bff0efd12` / [50749378360](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50749378360) | 07:13:34 | 07:18:45 | completed / cancelled，attempt 1 | 13：6 cancelled，7 skipped |

两条 run 的每个 job 都返回空 `steps`。最初三个可调度 job（scope、Codespell、Blob size policy）的 runner ID 为 0、runner name 为空，其余 job 对应字段为 null。由此只能说**这些响应没有记录实际 runner 分配或执行步骤**，不能从 `started_at` 字段直接认定命令已启动。取消时形成的若干 job 甚至有 `completed_at` 早于 `created_at/started_at` 一秒的字面记录；原件完整保留，不把这种时间字段当成执行时长。

`CI required` 在两条 run 中均为 cancelled，不能视为通过。下游 skipped 也不能倒推 scope 已成功判定这些检查不适用，因为 scope 自身已取消、没有步骤或输出证据。

run 的 `head_sha` 是上述固定身份。返回 `pull_requests[].head.sha` 已反映之后的 PR 状态，不应拿这个可变化嵌套字段替换历史 run 的 `head_sha`。两个 run 分别记录 reusable workflow 来自 merge `e0136bfd...` 与 `ae9d655b...`；这与源码显式 checkout PR head 的运行意图是不同层次的身份。

## 2. 配置明确允许的排队/取消条件

两份固定 PR head 的 blocking-ci 文件字节相同；`4da4` 对应 merge `e0136bfd...` 的 orchestrator、Codespell 和 Blob 文件也逐字节匹配。旧 `ae9d655b...` 的三个 blob 在禁止 lazy fetch 的本地读取中不可得，此缺口保留在 `WORKFLOW_IDENTITIES.json`，没有假称核对了该 merge 的原件。

blocking-ci 触发于 `pull_request` 和 `push.branches=[main]`，没有 workflow 级路径筛选。并发键为：

```yaml
group: blocking-ci-${{ github.event.pull_request.head.ref || github.ref_name }}
cancel-in-progress: true
```

因此同一 PR 源分支的这些运行使用相同组，main 的组则是 `blocking-ci-main`。依照 [GitHub 官方并发规则](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)，默认同组待执行运行可被新运行替代，`cancel-in-progress: true` 还允许取消同组正在进行的运行。这是**源码明确配置的取消条件**，不是本次两条 run 实际取消原因的直接回执。

尤其不能说 4da4 的这个 run 直接取消了 ebf 的 run：ebf 在 07:18 已取消，而 4da4 的指定 run 到 07:53 才创建。是否另有同组更新或人工取消，本次未扩大查询，保持 unknown。两个 run 的 `actor` 或 `triggering_actor` 也不是取消操作者字段。

四个已查询 workflow 的启用状态均为 `active`：blocking-ci、Codespell、blob-size-policy、Hepta architecture convergence。前三个立即可调度 job 的 runner 标签分别为 `ubuntu-24.04-arm`、`ubuntu-latest`、`ubuntu-24.04`，与 jobs API 相符。scope 之后的 native/full-repo/lightweight 检查受 `needs: scope` 及输出条件控制；`CI required` 依赖整组检查，条件为 `!cancelled()`，运行于 `ubuntu-24.04-arm`。

这组数据不能区分组织并发容量、账单/额度、GitHub 调度、runner 供给或其他服务端条件。没有查询这些账户范围，也没有为任何一项填入原因。

## 3. main 的 required gate 证据范围

[main 分支响应](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/branches/main) 返回 `protected=true`，所附 required-status 配置列出 `CI required` 与 `Architecture required`，两项 app ID 均为 15368，`enforcement_level=non_admins`。这是本次可见配置投影；未据此推断全部组织 ruleset 或其他未返回规则。

固定 main 的 37 个 check-runs 中，27 queued、2 success、4 failure、1 cancelled、3 skipped；另一个 commit-status API 返回 pending，但 legacy statuses 为空（total_count=0）。这些是不同 API 的表面，空 legacy statuses 不等于没有 Actions checks。

main 的 [blocking-ci run 50725735398](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50725735398) 为 push、attempt 1、queued，其三个已创建 jobs 全 queued、steps 为空、runner ID 为 0。因 scope 尚无成功证据，当前没有 `CI required` 成功结论。main 的四个 failure 属于 postmerge Rust/macOS 检查；这里只保留返回结论，没有读取日志或推断失败原因。

固定源码中的 architecture workflow 触发为 `pull_request` 和 `workflow_dispatch`，**没有 push 触发**。它有独立同分支并发组和 `cancel-in-progress: true`；PR 设置 source-head/base-merge 两个 qualification lane，`Architecture required` 等待 qualification，且要求结果 success。因此 main 的这次 push 没有 Architecture check，不能单独解释成该 workflow 被停用，也不构成这个精确 main SHA 的 Architecture 成功证据。当前 main check-runs 响应中，两项 required 名称均没有成功记录。

两份 PR head 与 main 的 blocking-ci 调度/并发字段一致；文件差异只有 scoped native 命令新增显式 `--timeout-seconds` 参数。scope/其他初始 job 尚无运行步骤时，这个下游命令差异不能解释前置排队。

既有固定 `2bc9037...` 的本地原生包门禁结果仍属于那次源码与工具链；它们不能替代此处 GitHub 的两个 required checks，也不能自动移植为 `7e6060e2...` 的全仓通过。本文没有建议取消、降低或绕过任何门禁。

## 4. 保存的证据

`raw/` 保存 13 份未经投影删改的 API JSON 和对应 URL/读取时间回执；`REQUESTS.json` 记录有界读取与两项详情缺口。`workflows/` 保存 15 份可取得的固定 Git 文件，`WORKFLOW_IDENTITIES.json` 记录身份、调度字段与三个本地读取失败。`SUMMARY.json` 是从这些原件独立聚合的紧凑状态，`MANIFEST.json` 为完整目录字节清单。上述静态/API 快照只说明各自读取时点，不保证之后状态不变。
