# PR8937 新提交 CI：有界只读快照

固定提交：`3b2d0c82b5ca7c85303dcf84e29bdf4e368a9795`。

2027-01-01 **14:01:01–14:01:02 UTC** 读取指定 7 个 run 及其全部当前可见 jobs；至 **14:02:11 UTC** 完成 CLA 附加说明入口的只读检查。此后停止查询，没有轮询终态。

## CLA：确有启动失败，具体原因尚未取得

原 run `53148199079` 为 `completed / startup_failure`，事件为 `pull_request_target`，attempt 1，head 精确等于上述提交。创建、开始和更新时间均为 `13:56:26Z`。jobs API 返回 `total_count=0, jobs=[]`。因此不能把这项状态写成 CLA 检查脚本已运行后断言失败。

workflow `336746110`（`.github/workflows/cla.yml`）的实际状态是 `active`。但原 run 指向的 check-suite `143762854299` 及其 check-runs 列表，均被 GitHub 连接器的 URL 允许列表以 `HTTPError 400 / INVALID_ARGUMENT` 拒绝。当前工具目录未提供单独的 check-run/annotation 读取接口。没有取得 annotation 或具体错误正文；这项工具端拒绝不等于 GitHub 上没有说明，也不能用来推断 CLA 的实际根因。

原 run 页面：https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53148199079

## 六条新 CI：实际已有排队 job，尚无执行证据

| Workflow | Run ID | 当前可见 job ID | 标签 |
|---|---:|---|---|
| Architecture convergence | 53148203745 | source-head `164581174597`；base-merge `164581174849` | ubuntu-24.04-arm |
| Typed YAML reconciliation | 53148203688 | `164581174168` | ubuntu-24.04 |
| HIA NDU bridge | 53148203739 | `164581174219` | ubuntu-24.04 |
| HIA native owners | 53148203705 | default `164581174330`；native `164581174517` | ubuntu-24.04 |
| v8-canary | 53148203714 | metadata `164581174450` | ubuntu-latest |
| blocking-ci | 53148203747 | scope `164581177461`；Codespell `164581177633`；blob size `164581177685` | 分别为 ubuntu-24.04-arm、ubuntu-latest、ubuntu-24.04 |

这 **6 个 run、10 个 job 全部为 queued**，结论均为空。10 个 job 的 `runner_id=0`、runner 名称为空、steps 为空，且全部绑定相同精确 head。没有观察到 in-progress、已完成步骤或新通过成绩。

部分 API 的 `started_at` 与创建时间相同，但同时仍给出 queued、runner 0 和空 steps；不能仅凭这一时间字段写成“已开始实际执行”。此快照也不能确定排队原因。

每个 jobs 请求使用 `per_page=100`，其 `total_count` 都等于返回的条数，已完整取得本截点的可见 job。工作流后续可能继续创建 DAG 节点，因此不能把当前 10 个 job 当作这些工作流最终全部门的数量。

## 原件与操作界限

`ORIGINAL_API_BUNDLE.json` 保留 17 次 GET 的完整请求 URL 与原工具响应：15 次成功、2 次连接器端拒绝。`SUMMARY.json` 提供逐 run/job 的机器可读摘要。本次 0 dispatch、0 rerun、0 cancel、0 源码/工作流修改、0 权限修改、0 ref 写入。结论是 **CLA 启动失败原因未明，六条新 CI 资格仍 pending**；未把此前 b38 成绩转移给新提交。
