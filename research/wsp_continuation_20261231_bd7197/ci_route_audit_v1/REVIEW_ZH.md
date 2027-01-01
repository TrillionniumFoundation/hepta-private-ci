# 离线时 CI 回退路径只读核查

记录时间：2026-12-31 23:52:22 UTC。工作流固定在 `ce800679007691fe0e30fcc3a5c36d68200af090`，没有触发任务或修改工作流。

## 结论

当前核查的既定路径不能执行这次独立、零科学计算的 guard 导入夹具。现有连接器能读取运行、日志和 artifact，也能下载已存在 artifact，但没有 workflow_dispatch 操作。仓库权限投影显示 admin、push、pull 等为真；这不等于连接器提供了新的 dispatch 能力，也不等于工作流内 GITHUB_TOKEN 的权限。未通过旧失败作业重跑、改触发器或其他 API 替代调用规避这一边界。

## 固定工作流

| 工作流 | 触发与权限 | 既定动作 | 对夹具的结论 |
|---|---|---|---|
| hcsn-numerics | main 固定路径 push 或 manual；contents: read | 安装固定 Torch/NumPy/SciPy 后运行已有 HCSN 数值资格程序；15 分钟；产物保留 30 天 | 没有自定义脚本输入；还会启动原科学资格，不能作为零科学夹具入口 |
| self-hosted-fleet-availability | manual；permissions: {}；main 和精确 runner 名强校验 | ROG/Pocket4/Mac 的固定只读系统快照，无 checkout；每个作业 10 分钟 | 没有运行夹具的接口或 artifact 上传步骤 |
| hepta-diagnostic-source-export | workflow_call 或 manual；contents: read | 固定源码快照、Rust/Bazel/SDK/格式诊断；精确 checkout；产物保留 1 天 | 没有任意 Python 夹具或命令输入；源码归档不表示夹具执行成功 |

同一固定 commit 的 workflow_dispatch 运行查询实际返回空列表。它只说明该查询没有找到该 commit 的手动运行，不证明 runner 在线或离线，也不推断其他 commit 没有运行。

README 描述既定 PR/main 分层策略，没有提供新的任意脚本入口。hcsn-numerics 的 NumPy 2.2.6 / SciPy 1.15.3 与本地 v5 的 NumPy 2.3.5 / SciPy 1.17.0 元数据也不同，不能将另一工作流结果冒认为本次冻结环境验证。

## 后续边界

恢复正常受支持的执行通道后，可先运行独立 stdlib 玩具夹具并保留真实产物。旧 v5 的严格 guard 失败与已通过的独立保存数值证据审查分别保留。当前不编辑 trigger、不重跑不相干旧 job、不向公开 artifact 传入 Pocket 私有 checkpoint、市场数据或凭据。

四份原字工作流镜像保存在 `pinned_sources/`，对应原 Git blob、精确路径和 URL 见 `CI_ROUTE_REVIEW.json`。这些源描述的是现有固定工作流，不是新建或已启动的自动化。
