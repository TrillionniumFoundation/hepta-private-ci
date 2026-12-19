# ROOT：旧门原件与本次恢复边界

Prompt run50406283311 与 Rollover run50410430082 的原 ZIP 已各一次普通下载并完整本地 CRC 接收。下载 job 为 1a28c0ce9fc-774e-6eb1、1a28c0cffa5-774e-6eb5；接收 job 为 1a28c1a4bf9-774e-6f9d、1a28c1a5ba9-774e-6fa0。四份正常终态均 succeeded／exit0；本提交重新取得同作业的完整状态与 stdout，未重新下载或执行接收器。

ROOT 完整取得两份 64,684 B stderr，分别只有一个 E0277 诊断，并核了独立 command JSON：两门的 cargo test --no-run 返回101；fix/fmt未启动。ROOT 另读取固定源码 d0a2a558ca394fd94a5f5cbedc6c87ee8b206dc4 的相关实现，确认 workspace_binding_digest(...).as_str() 已存在。本提交保全真实失败原因，不再重复补丁，不将旧失败改写成通过。

审阅者的完整 RECEPTION／artifact manifest／execution receipt／stderr／command 原件共10份及交叉核对均纳入本提交。原 ZIP 全字仍在实际 Mac 路径，RECEPTION 内 ZIP Git ID 是计算身份；此提交未上传两份 ZIP 正文本身。

接收器源码全部93行均已ROOT读过，九处固定身份差分与 PROCESS 内源码、实际 canonical/version 一致。Mac 首次请求因不支持 CPUQuota100 被拒绝且未分配作业；随后仅去掉该不支持字段并改新 key，源码 RLIMIT_CPU(10,12)、FSIZE64MiB、alarm60 与正常外层60s保持。候选 PROCESS 文件保留最初提案，不冒充最终正常请求；没有 Mac 物理内存约束声明。

执行中的会话环境切换清空了 ROOT 临时工具缓存，已提交Git与实际远端输出未受影响。未将本地 exec-server 仍不可用当作计算完成，也未重跑已完成实验；上述四份状态／日志使用原作业身份重新读取。初次 START 原始工具字符串未在本提交中重建，作业与请求摘要的已见事实保留在接收器及审阅文档，不伪造缺失原文。

旧 Neuron/NDU 联合门与新的 Neuron/NDU/Agentd 三门检查属于不同固定源码，旧门修复定位不代表新三门已通过。自然模型、encoder 训练与新 HIA 核仍按各自实际原件验收。
