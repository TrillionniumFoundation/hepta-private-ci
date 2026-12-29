# 有界 numeric worker：V4 实际接口验收

首次正常编译/接口作业 `1a2b5a3cfe9-d253-39489` 已成功。17 个真实 hepta-types 与进程/原件接口测试全部通过；其中打包域测试含 7 个保存原请求/返回的固定案例（2 个合法返回、5 个预期拒绝）。本轮没有执行科学 backend、模型、native 数值、C、FD、VJP 或目标读取。

## 已通过的实际边界

实际 NativeExecutionAdapter 接收原二进制 invocation，读取内容地址的完整 22 块及输入 bodies，派发固定 inspector 子进程，保存 stdout/stderr、完整返回目录和原件，再构造真实 RuntimeReceiptV1。另验证修改 body、合法哈希的 NaN、symlink、route/profile 换绑、重复 key、超时、过长 stream、零退出但缺结果，以及 MP1 TAIV / main Q24 的注册前拒绝。四个成功 inspector 操作不意味着其合成输入是合格模型输入。

强制 Emit 叶的原 log_policy 允许 -inf，且必须与原 policy 的零位置双向一致；NaN/+inf、掩码不配和普通 finite 数组的 -inf 均拒绝。没有修改、替换或归一任何原 F64 字。完整域 metadata 和配对 policy SHA 被保存。

## 编译与资源实际

固定 main 是 26eb2d635916be55600fdd1c47cc4d07d24e2805；完整真实 hepta-types、原 Cargo.lock 与 10 个缓存 crates 在隔离 workspace 离线编译，无 stub、安装、网络或 main/ref 修改。实际 Cargo build+test 13.440279513 秒；测试 harness 10.30 秒；子进程累计 user 10.053382 / system 0.84142 秒，峰值 212224 KiB。外层 normal 创建到终态时间戳差 16307ms；该差值不称无调度干扰的性能测量。没有最新 main 或全仓 CI 通过结论。

## 完整性与保留范围

本地独立保存并核验全部 226 冻结 source 身份、编译前后 source 清单、实际 normal/request/START/完整两流、Cargo 两组完整两流/请求/过程/解析锁、7 个域案例全部原件、实际过程/返回示例，以及完整 1235 原成员清单。983 项保存证据检查通过，之后另补读的 metadata/vendor 原件均与同一完整清单逐字匹配。

完整原归档在 ROG：4467626 B，SHA256 448f9ffef0c2f8b05f2f75d6d69adf4a2e85212c1c6e9ef1e00ee9907837b3e1，共 1236 成员，原正常作业已全 SHA/CRC/EOF 验证，本次又独立读取其 whole-file SHA。应 root 要求，本机保留紧凑完整源码/control 包；没有声称重新下载/展开全部零张量与测试二进制。早期下载前缀 786432 B 保留并明确 partial，不用于宣称完整 ZIP 验收。测试故意留下的 symlink 保存为 link text/lstat，未沿链接读取普通 original。

## 科学调度仍需的真实闭环

V4 的 source-only 数值路径已经接原 learned22 forward、native recursive NDU、一次 leaf extension/attach、一次全22块 VJP、唯一根/输入 pullback和全部 typed readback。现需独立宿主注册 profile、原 N2/owner/G/M 原字封装与一次明确授权的真实派发；由 root 启动。请求中 retained G/M 是连续诊断，固定 M 的 external CE 不返回总梯度；局部 anchor 每请求新定义，不可跨请求当同一个 FD 函数。输出没有训练采纳、实际 hard quality、产品 tariff、MP1/Q24 或线上路由注册的通过结论。
