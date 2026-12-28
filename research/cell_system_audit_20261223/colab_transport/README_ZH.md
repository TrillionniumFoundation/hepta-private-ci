# 持久 MEM transport 的实际 Colab CPU 复核

2026-12-23，使用 ROG 已安装的 HeptaRuntime `hepta-compute` 路由，以固定 request ID `cell-fcf2-persistent-20261223-v1` 完成 plan、execute、collect。云端实际运行成功，四个声明产物与 stdout/stderr 已下载并按大小与 SHA-256 逐字节核对；本任务创建的 runtime 已释放，终态为 `COLLECTED`，`compute_succeeded=true`。

本次 CPU 运行使用相邻 `persistent_frame_validation/cloud-payload.tar.gz` 的固定内容，无 pip 依赖。真实执行 3 组语义故障测试、22 次 native 调用，覆盖宽度 1/5/64、WRITE/HOLD/READ/RESET、非法 occupied/stale 请求，以及真实 native 返回后篡改值的拒绝。结果 PASS；Python 3.13.18，Linux x86-64。

`cloud_task.py` 为实际提交的完整 source；`RESULT.json`、`TRACE.json`、`UNITTEST.txt`、`CLOUD_EXECUTION.json` 与两个日志均为云端保留字节。`FILES.json` 固定它们的大小和内容身份。`ROUTER_RECEIPT.json` 是保留响应的公开投影，去除了账号身份、机器路径和云端寻址；完整回执另存审计证据。

云端未重新编译 HIA、未执行完整 SQLite owner 资格、未训练模型，不能据此推断学习收益或 RSI。实际 HIA 重编译与四进程 owner 验证分别见相邻持久帧修复目录。此小任务的有限执行时长也不代表完成了持续 20 小时研究。
