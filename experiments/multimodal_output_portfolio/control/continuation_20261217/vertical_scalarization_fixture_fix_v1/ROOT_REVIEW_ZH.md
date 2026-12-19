# ROOT 接纳 vertical 成功配置修复

实际四 crate run `50466428852` 的两个失败用例都在 NDU 完整 scalarization 校验处失败。该配置只有一条 quality 轴，但测试的 baseline_weight 为 1/2；Objective 对单轴权重范围的接纳不等于 NDU 的完整组合权重契约。生产拒绝是正确行为。

本提交仅改 `vertical_tests.rs`：成功 fixture 使用 ONE；保留原七个测试正文；新增 ZERO 与 half 的真实 facade 拒绝回归，并重建 profile/current objective digest，确保负例确实在 NDU 的总和门被拒绝。源码是 `d5dd7470e3689bf252775fcb36abf93d73ae3e9e`，+31/−1；无生产逻辑、Cargo、预算或权重自动归一变更。

ROOT 全文读新 531 行、合同及精确 delta，并把当前分支完整前像按唯一替换加 append 重建为同一后像。独立 peer `055dbc5699d574737eae3eb3007b4e7be8d521e9` 完整审阅源与真实 Objective/NDU 传递关系。当前属于已应用、未编译测试状态；原失败运行保持 failure。

下一次正常 whole 四 crate 工程门必须固定本提交后的源，纳入 SharedFeature 三个新增回归、原两个失败叶和新拒绝叶。还须将原 required JUnit classname 修正为实际完整 `codex-hepta-agentd::native_terminal_capture_durable_history`，不采用后缀匹配。保留旧 7 skipped 的记录、原时间和资源门，以及 tests→scoped fix→fmt 的顺序。
