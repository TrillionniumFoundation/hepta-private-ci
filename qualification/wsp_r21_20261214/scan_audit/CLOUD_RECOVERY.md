# 原 SCAN 分片恢复：初次身份查询的历史记录

此文件保存恢复初期的观察，不能作为当前作业状态。随后已经找回原请求身份，第6片原产物已确认存在，第7片的新请求已完成并正式收集；最新完整状态见 [cloud_recovery_followup.json](cloud_recovery_followup.json) 和 [README](README.md)。下面的“本轮”均指这次初始查询，当时没有提交新训练；后续的一次新Colab训练已另行记录。

本轮通过正式 HeptaRuntime 主机、进程和文件接口做只读发现，没有提交新的 Colab/Kaggle SCAN 任务，没有读取 final。已知缺片仍为 6、7；短标签 `d174d20f`、`f9b56c50` 是源码摘要前缀，不能充当完整 request ID。

[cloud_recovery.json](cloud_recovery.json) 保留经过投影和脱敏的实际观测。`main` 和 `pocket4` 的默认 router SQLite 以只读方式打开，均为零条任务。`main` 的 12 月 7 日 route intent 指向 `rog` 上的正式 `hepta-compute` 可执行文件；这是历史路由证据，不能证明今天的原 SCAN 账本就在那里。

对 `rog` 发出的只读账本查询 helper 状态为 `launch_unknown`；后续正式健康检查报告 `reachable=false`、`authenticated=false`、`status=ssh_failed`。`ai395` 的查询 helper 也没有可用的远端任务目录，未自动重提。文档中的这些 helper job ID 都不是 SCAN 原始请求 ID。

因此，本轮没有取得原任务完整 ID，不能执行有依据的 inspect/collect，也不能把“没有查到”改写成“原作业不存在”或“原作业失败”。最后一个进程列表查询的本地等待已取消；这不等于确认远端查询被终止。后续没有再探测 `rog`，没有绕过主机认证或连接策略。

恢复条件是从原来的正式账本取得完整 request ID，再对同一个原任务 inspect、collect，并让 [verify_continuation.py](verify_continuation.py) 验证源码、候选和 64 个检查点是否完整。缺片未补齐前，现有 48 个检查点的结果不能授权 final 选择。
