# 公开 push 工作流的预测前历史

历史截止为 **2026-12-29 08:00:00 UTC，不含该时刻**。先固定 32 个公开仓库及当时的默认分支。每仓查询 24 个不同提交，共 768 条提交身份，查询均完整。筛选后取得 2,282 条符合条件的历史运行，涉及 148 条候选工作流。按事先固定的唯一选择规则，26 个仓库各入选一条流，合计 **530 条不同运行**，每流 10–24 条。最终历史中最晚创建时刻为 07:53:34 UTC，最晚更新时间为 07:55:45 UTC。

另外六仓未达到至少八个符合条件的提交。NixOS/nixpkgs、kubernetes/kubernetes 各为零，apache/spark 最多 1 个，llvm/llvm-project 最多 2 个，godotengine/godot 最多 3 个，rust-lang/rust 最多 5 个。所有数字都限于固定查询窗口。零条不代表该项目没有持续集成。

## 来源与复核

- [固定设计](history_design.json) 与 [抽取协议](HISTORY_PROTOCOL_ZH.md) 在历史请求前由 [本地摘要](HISTORY_FREEZE.sha256) 锁定。仓库名单取自已有公开研究，使用历史数据时与旧研究可能重合。前瞻性仅适用于另行提交预报之后、正式起算时刻起新创建的待核实事件。
- GitHub 的按提交查询工作流专用接口没有返回分支和日期。本次改用同一连接器的只读公共 REST 接口。逐仓请求 `GET /repos/{repo}/commits?sha={branch}&until=2026-12-29T08:00:00Z&per_page=24&page=1`，仅保留 SHA。逐 SHA 请求 `GET /repos/{repo}/actions/runs?event=push&head_sha={sha}&per_page=100&page=1`，核对 total_count 和返回行数，按冻结协议筛查。全部正式查询首轮完整。没有请求日志、任务步骤、代码、附件或触发任何工作流。
- [来源清单](history_sources.json)保存冻结 SHA、候选工作流编号、有效提交数、末次创建时间和逐流摘要。摘要是去重排序后的事件数组经键排序、无多余空格 JSON 编码后的 SHA-256。[历史事件](history.json)仅含入选记录。`run_id` 为全局运行标识，浏览地址为 `https://github.com/{repo}/actions/runs/{run_id}`。在每个入选流中另取最新一条记录，改用 `GET /repos/{repo}/actions/runs/{run_id}` 复核仓库内运行号、工作流、分支、事件、提交、尝试号、创建和更新时间、完成状态与结论，26/26 一致。这是同一平台的交叉查证。
- 运行 `python -B history.py` 和 `python -B -m unittest -v test_history.py` 可在本地核查选择规则、去重、时间约束、身份与边界测试。本次已执行这两项。可选的 `python -B history.py --recheck python/cpython` 使用 GitHub CLI 的只读 GET 请求，重查固定历史窗口及原 24 个 SHA。此次采集走连接器，未另跑 CLI 网络模式。若后来发生重跑、删除、仓库改名或分支改写，需报告复核差异。不可据此覆盖原历史快照。

运行按创建时间排列，但同一时刻的并发事件可能异步完成。所有入选历史在统一的预测截止点前完成。这一排列不能直接用于断言较早的每次运行创建时已知其全部先前结果。未来评分必须先锁定预测和起算点，避免用旧运行在起算后的完成结果充当新事件。每个仓库只贡献一个首个可核实新结果，资料缺失或仍在等待的仓库须单列。
