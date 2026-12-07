# x230 实际 Hepta 入口的只读盘点

基于四个独立、稳定 idempotency key 的 operator 元数据作业。未读取环境变量值、完整进程 argv、凭据或用户 turn；未启动、重启或改变产品服务。该盘点不构成训练准入或 useful-work 证据。

## 已观察事实

- PATH 与常用 bin 路径仅发现 `/usr/bin/codex` 指向全局 `@openai/codex` 0.131.0 的 JS launcher。未观察到运行中的 Hepta Agentd／AppServer／native worker；两个匹配 Python 进程均为 operator terminal owner。
- `~/.codex` 仅有 `tmp`。所检查标准 Hepta/Codex 配置路径没有对应产品配置文件。
- 源码 `/home/qian/workspace/hepta-private-ci-kg-converge` 的 HEAD 为 `1b8779893207d3358362c493cbb8c637ecb7bf98`、tree 为 `66ade45362269afe60ec62390df4e004a77a6672`，已跟踪文件无修改。其 CLI bin 名为 `codex`／`hepta`，daemon bin 名为 `codex-hepta-agentd`；常规 target 目录不存在，也没有配置 build target-dir。
- `heptabao-product-current` 指向历史实验归档；另一个 ACL 指针目标缺失。它们不能被当成现役 Agent 启动配置。
- 观察到的 Unix sockets 属于 operator terminal 或 paper qualification，不能被当成生产学习 LedgerWriter、FinalUse issuer 或 Observer。
- 主机当次报告 4 个 logical CPU、7,824,912 kB 总内存、4,863,844 kB 可用内存、96,328,908,800 bytes 可用 home 文件系统空间。这些是当次读数。

## 作业与证据边界

前 3 个作业有成功退出码 0 和完整日志读回。第 4 个作业的 stdout 全部 7,481 bytes 已读回、stderr 为空，但后续原 job status 查询遇到 SSH 断开，因此其终态保留 unknown。没有用新 key 重启原作业，也没有依据其它主机的成功推断该作业已结束。

所有结论限于 probe.py 明示的路径、进程匹配与服务查询范围；“未观察到”不等于证明全机不存在安装或 authority。生产授权是否可用，须由后续隔离部署的原 owner 验证。

公开到本私有代码仓库的文件只含与当前任务相关的摘要、probe 源码及清理后的 launch/status。完整原始元数据留在本地；MANIFEST.json 给出逐 stdout 的原始字节数与 SHA256。未归档真实会话 payload。
