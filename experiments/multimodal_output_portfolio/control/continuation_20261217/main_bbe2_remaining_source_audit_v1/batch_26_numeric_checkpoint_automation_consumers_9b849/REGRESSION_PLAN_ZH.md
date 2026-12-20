# Batch26 正常功能回归计划

以下全为待实现/待执行的验证需求，没有已运行测试、故障注入或 exploit 复现。ROOT 是唯一实际 gate 调度者。固定源/行证据见 SOURCE_IDENTITIES.json、SOURCE_READ_NOTES.json。

| 目标 | 最小正常功能验证 | 不应由结果外推 |
|---|---|---|
| F26-01 构造责任 | 通过可控的内部 reader 创建入口，使普通 setup 返回错误，验证 child 的清理 owner 在早退路径仍被调用，原错误被保留 | 不把发出终止请求当成已观测退出 |
| F26-01 完成关闭 | 用内部受控 channel/reader 的有限生命周期验证先断开 receiver 后观察 reader 完成；对 child 完成另做真实普通启动/关闭 gate | 不声称远端页面 effect terminal 或不存在 |
| 原 Browser 协议兼容 | 保留已有三个 ChannelTransport 功能回归，确认 read/effect 路由、精确 binding、authority release boundary 未变 | 模拟通道通过不代表具体 child 生命周期通过 |
| 固定数值 qualification | 未来实际运行原冻结模型和 CSV 对应的窄测试，记录原输入身份、测试版本和真正执行结果 | 不把固定线性模型/metrics 提升为多模态 encoder 训练 |
| neuron 状态/投影 | 保留原 sparse/Q24/Q32、checkpoint DTO、partition 及普通 cold-reopen 断言 | 不把 recurrent state 分片等同 learned parameter weights 载入 |
| TaskFlow 关闭与恢复 | 通过当前 generation、原 identity 与正常持久结果验证已知 admitted、unknown 和明确 terminal 三类路径 | 不把 timeout/Missing/child stop 当成无外部效果证明 |

Rust gate 必须使用仓库的 just fmt、相应 crate 的 just clippy 和 just test 路径；先查当前 Cargo package 名与现有 gate 选项，不能把未运行命令写成通过。根 AGENTS Git faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 的第 64–70 行给出 Rust gate 约定。F25 的 codex-hepta-types package 名不能自动套到 Browser crate。

本批不提供对外目标、并发施压、恶意消息序列或绕过资格的输入。源审中的条件等待问题只用来指导资源 owner 的正常功能修复。没有修改任何原测试以放宽 admission、revocation、lease、UNKNOWN 或资源门槛。
