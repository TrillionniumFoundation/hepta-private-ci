# R378 HMI 输出超限：根审阅与接合

固定基线 85f378d4738b655294ff3b31647a2817ba87232c。当前分支的两个原文件与独立审计包逐字相等。

## 已审阅行为

根已全文审读 hmi.rs、hmi_requests.rs、修改后的 hmi_events.rs、包含原四个用例及新两个用例的完整 hmi_tests.rs，并结合此前全文审阅的 JSONL writer/control 路径核对。超限先 fencing，Unknown presentation 被原 permits_output 拒绝；两个调用分支现在设置 ended，下一次 next 直接返回 None，进入原 disconnected / requiresReconciliation 控制路径。terminal 内容与 snapshot 保持原有语义；未声称 stdout 或 transport 必定可用。

## 精确改动与回归

生产 diff 恰为两个 self.ended = true。原测试文件为候选完整前缀；新增两个独立测试共用现有 loopback 协议与一个测试 helper。peer 保持连接，合法文本先保存；再分别发送 257 字节 item ID 的 delta/completed，核对 Unknown、旧文本、fencing、snapshot，最后单次 poll next 必须 Ready(Ok(None))。这能区分旧代码等待与新代码结束，不依靠 peer 关闭获得假通过。

40 个完整成员的 bytes/SHA256、两个当前分支原件、生产精确替换、测试原前缀和完整 diff 共 45 项根字节接合均相等。全部原件与依赖包随本提交保留。

## 验收状态

本次关闭源码与有区分力回归准备；正常 Rust 1.96.0 编译和 just test -p codex-hepta-codex-adapter 尚待实际结果。必要 lint/fmt 通过现有入口执行，按仓库要求不在 fix/fmt 后重复测试。SOURCE_ONLY 不记作实际行为通过。
