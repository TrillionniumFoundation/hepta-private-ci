# 编码请求观察器的实际安装者：补充只读核对

本补充固定在 `6ad1febc0f6c619de5faa1c130caeec5300cc27f`，供正在进行的 Ordinary MCP V2 资格判断使用。不是移动 main 的最新接线声明，也没有读取任何真实用户轨迹或模型隐藏内容。

## 新发现

原 9045 B source audit 找到的 `EncodedRequestBodyObserver` 是已有的抽象接口及 transport 接缝。进一步对这个固定检出的全部 `codex-rs/**/*.rs` 执行符号搜索，只出现 4 个文件：core 的字段/设置/清除/使用位置、codex-api 的 trait、公开 re-export、Responses 编码发送路径。没有搜到该固定目录范围内的具体 trait 实现，或 `set_encoded_request_body_observer` 的实际安装调用者。四个命中文件的工作区字节均与该 Git HEAD blob 相符。

因此不能把“已有可复用接口”写成“普通 AppServer client 已有一个安装完成的输入消费观察 owner”。静态符号搜索不排除外部嵌入程序或生成代码提供实现，也不证明后来的 main 未新增接线；本结论只覆盖原查询范围。

## 准确源位置与权限含义

| 固定源位置 | 核对事实 | 可支持的结论 |
| --- | --- | --- |
| `codex-rs/core/src/client.rs:347,694` | 可选 observer 字段，初始化为 None | 默认不安装该观察器 |
| 同文件 `1585–1599` | 公共 setter/clear；注释称 host-owned final-use observer，并明确安装会禁用该 turn 的 WebSocket 请求发送 | 是嵌入端的行为改变接口，不是普通远端 client 的默认权限 |
| 同文件 `2116,2749,2945` | observer 参与原 provider-attempt、HTTP 与传输选择约束 | 不能把安装当作完全透明、无成本的日志开关 |
| `codex-rs/codex-api/src/encoded_body_observer.rs` | 接口接收 canonical 编码 JSON bytes，另有 Completed/Rejected/Indeterminate/Abandoned 通知 | 是关联原请求/terminal 的接缝；不自动提供授权、逐动作可见状态或未观测决策的信息 |
| `codex-rs/codex-api/src/endpoint/responses.rs:115–135` | 在编码后、发送前 await observer；返回 Err 会拒绝该请求 | 新实现会进入请求失败路径，必须有独立的 owner、容量、取消和传输资格 |
| `codex-rs/core/src/session/turn.rs`（此前已核） | response→tool-call-ID 的 analytics fact 有 256 项上限，原公开完成事件不携带完整输入绑定 | 现成内部响应分组位置可复用，但不能当无截断的公开训练账本 |

主源链接：
- [固定 core client](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ad1febc0f6c619de5faa1c130caeec5300cc27f/codex-rs/core/src/client.rs)，Git blob `9589153ebe0e289f109b78e8b7dac82f0adbfafe`。
- [固定 Responses 发送路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ad1febc0f6c619de5faa1c130caeec5300cc27f/codex-rs/codex-api/src/endpoint/responses.rs)，Git blob `187a64676968e80ed7ff40a9b6d8b8b4ba31f232`。
- 原完整查询和四个文件身份在 `INSTALLER_MAP.json`，SHA256 `9a93a0a8e692bf11556fc032f24743bc58806e5546d1056885434f877b11d663`。

## 对下一最小切片的约束

Ordinary MCP V2 只借用现有普通 client 的原事件流，保持 DENY_ALL；此次运行中不会安装上述观察器或改动 core/provider。公开 client 的 transport 来源和初始 turn/start 请求绑定，不升级为 server 内部 ModelClientSession 的控制权。

客户端可以先有界记录同一来源的 event ordinal 与不可回写的可见前缀，这只能证明交付顺序。决策 cohort 的输入边界没有独立源时，必须显式 Unknown；不能按先送达的工具 reply 回写同批调用的共同输入，也不能把回合完成状态变成 reward。

将来需要更强输入关联时，应先由实际拥有模型请求的现有合法 owner 提供受权、带上限的可见输入投影和 attempt/response 关联。接口接收完整编码 body 这一事实，不是新 observer 读取或保存隐藏推理、全部上下文或敏感输出的许可。本任务不安装它，也不读取那些内容。即使能核对有限可见投影确实进入请求，仍不自动证明记录历史满足模仿界所要求的共同受控环境核；未记录信息可能影响教师动作及成本。

本补充执行 0 Rust 测试，未修改七个冻结 V2 源文件。正在运行的 P4 原生资格与此补充独立，最终结果按原 job 回执报告。