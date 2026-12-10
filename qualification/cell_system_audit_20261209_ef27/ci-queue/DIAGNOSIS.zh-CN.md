# PR #8290 / #8292 的 GitHub Actions 排队诊断

观察窗口：**2026-12-09 08:18:49–08:21:50 America/New_York**，即 13:18:49–13:21:50 UTC。下述状态是该窗口的快照。全部 GitHub 操作只读；没有 dispatch、rerun、取消 run、改标签、取消草稿、改变 workflow、保护规则或权限。

## 结论

**两个 PR 的验证已被正常创建，当前停在尚未分配 runner 的初始 jobs；这是覆盖 main、其它分支和三个 runner 标签的广泛排队现象。现有公开读取不足以判定背后的调度原因。**

不能进一步写成“整个仓库持续停摆”：同仓库已有真实 runner jobs 在本日上午启动，并在 12:40:32 UTC 完成。也不能把问题归因于当前代码编译、draft、两个 PR 互相抢同一 concurrency group、单独 ARM 标签、外部配额或 GitHub 全站故障。以下分别给出证据和限制。

## 1. 两个 PR 的实际身份

| PR | Head | Base | 当前元数据 |
|---|---|---|---|
| [#8290](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8290) | 58ec7b367fbbe5fc558da32865f6f5f41cba0c48 | main @ 7b19b2269f57776d464d0f5364dd601a2765ba2b | open、draft=true、labels=[]、mergeable=true、mergeable_state=blocked |
| [#8292](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8292) | 813f003360a43273308903438e70c10a6926978b | research/cell-audit-integration-20261208-043f @ 3ade4c445f1994baae54ef4988320e32a5e3a98a | open、draft=true、labels=[]、mergeable=true、mergeable_state=unstable |

**#8292 的 base 是 research 分支，不能将 #8290 的 main required-context 配置自动套给它。** 本报告只判断实际 Actions 队列，没有对 #8292 未读取的保护配置作断言。

六条指定 run 的独立 GET 均确认了登记 head、pull_request 事件、attempt=1、status=queued、conclusion=null：

| PR | Workflow | Run | 创建时间 UTC | 已实例化 jobs |
|---|---|---|---|---:|
| 8290 | Architecture | [48296408663](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/48296408663) | 11:56:06 | 2 |
| 8290 | blocking-ci | [48296409009](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/48296409009) | 11:56:07 | 3 |
| 8290 | v8-canary | [48296408800](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/48296408800) | 11:56:06 | 1 |
| 8292 | blocking-ci | [48303719143](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/48303719143) | 12:38:41 | 3 |
| 8292 | Architecture | [48303719093](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/48303719093) | 12:38:41 | 2 |
| 8292 | v8-canary | [48303718944](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/48303718944) | 12:38:41 | 1 |

六个 run 的 12 个初始 jobs 全部是 queued、runner_id=0、runner_name=""、runner_group_id=0、steps=[]、completed_at=null。它们的实际 labels 为：

| 初始 job | 实际 labels | 每个 PR 的数量 |
|---|---|---:|
| Architecture source-head / base-merge | ubuntu-24.04-arm | 2 |
| Select blocking CI scope / Blob size policy | ubuntu-24.04 | 2 |
| Codespell / v8 metadata | ubuntu-latest | 2 |

这说明本轮候选尚无 runner 步骤、编译结果或断言结果可评估。jobs API 在 queued 状态也填入了等于 created_at 的 started_at；**不能仅凭这个字段声称已开始执行**。实际 runner 分配和 step 记录才区分了上述排队 jobs 与下文确已执行的历史 jobs。

三个 workflow 元数据的 state 均为 active。草稿和空 labels 与已经创建的 run/job 同时存在，不是本轮触发缺失的解释。

## 2. 队列覆盖范围

官方 repository runs API 的状态过滤在本窗口返回：

| 过滤条件 | total_count | 含义 |
|---|---:|---|
| status=queued | 667 | API 返回的 queued workflow run 数；不是 job 数 |
| status=pending | 32 | API 返回的 pending run 数 |
| status=in_progress | 0 | 本次查询快照没有 in_progress run |
| status=success | 2500 | 只用于选取历史成功样本；不把该数当作整个历史的完整成功计数 |

主干 [blocking run 48277594049](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/48277594049) 由 main @ 7b19b2269f57776d464d0f5364dd601a2765ba2b 的 push 在 10:06:00 UTC 创建；其 scope、blob-size、codespell 三个初始 jobs 同样 queued、runner_id=0、steps=[]。同一 push 的 postmerge-ci 与动态 CodeQL 也在近期列表中显示 queued。

其它分支例子：[PR #8287 对应 Architecture run 48308812782](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/48308812782)，head=f95c3c6e2b9f3f4dc49b6cfeb4bcbe3f390d62d1，其两个 ARM jobs 同样未分配 runner；对应 blocking-ci 与 v8 run 也 queued。

因此，现象不局限于 8290、8292 或它们的改动。另抽查一条 pending run 48308609888，其 jobs 列表为空；这与本次六条 queued run 已有初始 jobs 的阶段不同，不能把所有 pending 与 queued 的内部原因强行合并。

上述过滤和样本并不构成所有时间、所有 jobs 的持续监控。特别是 in_progress=0 不能推出“从某时刻开始全部执行永远停止”。

## 3. 历史实际吞吐：严重长队列，但此前仍有执行

为防止把“按创建时间最新的成功 run”误当成“最近完成的 run”，本次把 success 样本扩大到 25 条，再核对具体 jobs：

| Run / job | 标签 | job 创建到实际启动 | 实际启动—完成 UTC | 判断 |
|---|---|---:|---|---|
| 48135771564 / Architecture base-merge | ubuntu-24.04-arm | 4h 12m 51s | 12-08 23:07:20—23:07:56 | 等待远长于执行 |
| 48135771564 / Architecture source-head | ubuntu-24.04-arm | 4h 23m 54s | 12-08 23:18:23—23:39:02 | 已真实执行 |
| 48135771564 / Architecture required | ubuntu-24.04-arm | 6h 27m 32s | 12-09 06:06:35—06:06:37 | 两秒聚合 job 也长时间等待 |
| 48047501569 / Architecture required | ubuntu-24.04 | 23h 17m 40s | 12-09 11:19:36—11:19:39 | x86 标签同样有长队列 |
| 48044293819 / v8 metadata | ubuntu-latest | 23h 35m 29s | 12-09 10:29:00—10:33:29 | 初始 metadata 实际成功；其后两个 build skipped |
| 48054049043 / CodeQL Analyze rust | ubuntu-latest | 22h 36m 44s | 12-09 10:29:43—12:40:32 | 有真实 runner、11 个 steps、success |

这些记录带非零 runner_id、实际 runner 名称和成功 step 记录。CodeQL 的其它语言 jobs 也在 11:26–11:49 UTC 期间执行。它们是“同仓库此前仍有吞吐”的直接证据；不把 CodeQL 或 v8 的成功代替当前 PR 的必需验证。

对 v8 示例只确认 metadata 执行成功，明确保留其两个后继 build skipped 的事实。对 Architecture 也不把聚合 job 成功冒充一次重新运行的完整 native suite。

原始时间及秒数计算保存在 HISTORICAL_JOB_DELAYS.json；没有从 created_at 到 updated_at 的总差值猜测编译耗时。

## 4. Concurrency 和 runner 配置不能解释成两个 PR 相互阻塞

本次从本地已存在的精确 Git 对象保存了两个 head 与 main 7b19 的 workflow 源码和 Git blob / SHA-256。与当前初始 jobs 相关的代码为：

| Workflow | 顶层 concurrency group | cancel-in-progress |
|---|---|---|
| blocking-ci | blocking-ci- + pull_request.head.ref（非 PR 时 ref_name） | true |
| Architecture | hepta-architecture-convergence- + 同上分支标识 | true |
| v8-canary | workflow 名 + :: + 同上分支标识 | 非 main 时 true |

两个实际 head branch 分别为：

- fix/cell-split-journal-durability-20261209-ef27
- test/cell-population-contracts-20261209-ef27

它们与 main 都得到不同的分组字符串；三个 workflow 的前缀也不同。所以**这些已读取表达式不会让 8290 和 8292 彼此串行等待**。这不是组织级调度配置或其它未观察内部限制的完整排除证明。

初始 architecture、scope、blob-size、codespell、v8 metadata 没有为本次排队设置 deployment environment 等待。v8 后续 build 的 environment 配置在 metadata 下游，不能用来解释尚未执行的 metadata。当前三个已使用的 hosted runner 标签均在实际历史成功 jobs 中出现；不能只凭 queued 宣称标签不存在或必然是 ARM 单点故障。

#8292 的 Architecture 源码相对 main 有人口契约测试步骤变化，但上述 concurrency 与初始 runs-on 没有变化。blocking-ci、v8、codespell、blob-size-policy 在三个快照中的原字节一致。没有为此修改任何 runner 或 workflow。

## 5. 官方平台状态与可见性边界

[GitHub Status 官方 summary](https://www.githubstatus.com/api/v2/summary.json) 的页面更新时间为 2026-12-09T12:14:27.751Z，返回 Actions=operational、incidents=[]、All Systems Operational。官方历史页把 12 月 7 日的 Actions 事故标为已解决；不能将那次事故直接当成本轮根因。

平台公共状态页无活动事故，也**不能排除一个仓库、组织、区域或调度队列的局部问题**。本次没有获得能把队列绑定到某个具体内部原因的诊断消息。

以下读取受到连接器能力限制：

- actions/runners 集合：工具返回 400 INVALID_ARGUMENT，说明该 URL 不在此连接器允许读取的 endpoint 中；不是一份“没有 runner”的响应，也不是 GitHub 返回的管理员权限结论。
- actions/workflows/<file>/runs 三次读取：同样被连接器 URL 白名单拒绝。因此使用已允许的 repository runs 集合、指定 run 及 jobs 的实际响应完成比较，没有绕过权限。
- 未读取账户账单、组织配额或平台内部 runner pool。**根因不能据此推断为额度耗尽、封禁、某个并发上限或某项服务停机。**

所有四次被拒绝的原响应也已保留。当前证据足以定位“尚未启动 runner 步骤的跨分支长队列”，不足以断定调度服务内部为什么没有分配。

## 6. 最小正确继续动作与未闭合项

继续跟踪上述**已经存在且身份正确**的六条 run，优先两个 PR 的 blocking-ci 与 Architecture。当 job 从 queued 转移、获得 runner 并产生 steps 后，再读取原日志判断执行结果。按精确 head/base 归档最终结果，尤其不要把 #8292 的 research base 混成 main。

当前没有证据支持通过重复 dispatch/rerun、改 draft、取消别人的 run、改 runner labels 或放宽 gate 来修复本问题。本次没有实施这些动作。可继续完成已授权的独立工程和研究工作，但其通过状态不替代这六条 Actions run 的正式结论。

**仍开放的 blocker：本次 PR 正式 CI 尚未产生执行与终态证据。** 已闭合的是触发、精确身份、初始 runner 标签、分组配置、跨分支影响范围、历史真实吞吐和公开可见性边界。具体排队根因保持“不可判定”。

## 7. 原件与复核

目录包含 43 次官方 GitHub 只读工具响应（39 次成功、4 次 endpoint 拒绝）、官方 Status 搜索/读取结果、15 份精确 Git workflow 源码、源码清单、机器汇总和历史 job 延迟计算。所有响应保留原 tool envelope 与其 API content，没有只保存本报告的摘录。

早期 normalized fetch_commit_workflow_runs 对 8290 返回的列表漏了本次已知 blocking run；本报告的六 run 结论来自各 run 的独立原始 GET 和 jobs GET，而没有把那份列表当作完整性保证。这是数据获取层的覆盖边界，不解释为 blocking run 被删除或未触发。

