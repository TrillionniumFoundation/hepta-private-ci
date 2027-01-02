# Colab 原始执行与只读核对记录

本目录保存 Machine32 的唯一 Colab 执行请求及完整原始响应。请求标识为 `ndu-r399-machine-mix-282018-colab-qiqian-v1`，原始 H 作业为 `rog/1a2d3f9b4fd-5600-3331`。外层进程退出码 0，仅表示控制程序返回；路由器明确返回 `RECONCILIATION_REQUIRED`，不能作为 32 次模型 forward 已完成的证据。

完整原始包含 48 份请求/响应对象和 4 份按原始字节重组的 stdout。包身份：281864 bytes，SHA-256 `08bd291c7669172c6edf3e9701511e15c742c40d7c612e9978e27f600368c4a9`。原始 JSON 文本保留，未通过浮点解析重写纳秒整数。

## 已观察到的状态

- 唯一 execute 的 stdout 为 17394 bytes，SHA-256 `a559858b29bf5556942c79ddd0d11e5610af423398eea70caae6db5ec2078874`；allocate、bind、submit_local 有确认，run 仍为 UNKNOWN，错误类型为 OSError。
- 第一次只读 inspect 在原执行持锁期间返回 `ACCOUNT_OR_REQUEST_BUSY`。第二次 inspect 的完整 stdout 为 17472 bytes，SHA-256 `951402c390a30406aafd2b76b5aa0770395e5bb2e1b77256277062f66beefbc9`，仍未确认远端结束。
- 唯一 collect 的完整 stdout 为 17608 bytes，SHA-256 `7587f402ddb41941cb0b12f62a841eacd9162cceecfe259296a33b490338dbd3`，返回 `REMOTE_COMPLETION_UNCONFIRMED`。
- 已分配的 adapter job 为 `672ee637-b169-44e6-996f-f9704914b686`；provider key 为 `hc-ea16805e83c5f01d1f9256abe060da8ae7690de9`。保留其归属并继续只读核对。

## 当前结论与后续观察

该包证明原始请求、控制程序返回以及只读核对链；它不包含已验收的 Machine32 科学结果。另行读取的阶段日志把异常定位到输入归档读回校验；完整阶段证据及正常 `stage-inspect` 的观察结果将作为独立原始记录接入。此处不据日志缺项推定云端进程已经停止。

继续采用已安装适配器的正常只读观察路径；不重放 execute、run 或 submit，不并发启动 ROG 替代实验，也不调用只适用于其他失败阶段的收尾入口。科学结果、运行结束和资源收尾分别以各自原始证据判定。
