# 计算入口复核：SSH 可达不等于云算力已就绪

本次限定只读复核记录于 2026-12-18 06:32:51（America/New_York；11:32:51 UTC）。
完整脱敏记录见 [compute_refresh_20261218_v2.json](compute_refresh_20261218_v2.json)。
它没有启动成功的 Colab/Kaggle readiness 评估，也没有分配科学计算作业。

## 实际观察

主机健康检查确认 pocket4 和 main 的 SSH 可认证、可达；这项认证仅属于主机 SSH。

| 主机与操作 | 观察 | 可作出的判断 |
|---|---|---|
| main，绝对路径 `/usr/bin/which` 查询四个入口 | 已结束，退出码 1，完整 stdout 为 `/usr/bin/python3` | 此作业 PATH 只找到 Python；不能推断其他程序在主机上未安装 |
| pocket4，同类查询 | 已结束，退出码 1，状态记录 stdout 17 字节，但读取日志返回 INVALID_ARGUMENT | 没有读到实际路径，不能按字节数猜测输出 |
| rog，以命令名 `hepta-compute` 申请 evaluate | 启动前被拒绝：此运行时要求绝对可执行路径 | 没有启动 provider evaluate，也没有产生作业 ID |
| rog，以 `/usr/bin/which` 查询入口 | 返回 launch_unknown，唯一一次状态查询遇 SSH 连接关闭 | 终态未知；保留原作业身份，没有重启 |

## 资源结论

当前 Colab 与 Kaggle 的 ready/authenticated 均记录为 null。01:44 的六配置失败，
以及03:53的入口查询失败，继续作为各自时点的历史观察；本次主机可达不代表
provider 已恢复，也不证明 provider 全局不可用。

本次成功 provider 评估、资源分配、训练启动、凭据修改和解锁操作均为零。
入口探测的未知终态没有被解释为成功或失败。现有本地 FP64 环境继续承担已固定
协议的研究实验，历史 T4 结果仍保持独立标记。
