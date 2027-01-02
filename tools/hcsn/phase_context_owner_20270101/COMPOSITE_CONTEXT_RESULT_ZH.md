# 双 cell 证据门控与 context owner 桥接：已完成结果

新的独立 bridge 已完成实际冷读与原历史重放，**16 项检查全部通过**。已冻结的原 owner 与验证代码未修改。此结果是 Python 复合预测器接入 context 状态归属层，不是 Rust HeptaCell 原生接入，也不是将两个 cell 合成一个 25-F32 权重工件。

## 固定身份

| 对象 | SHA256 / identity |
|---|---|
| 修复后的 gate 源 | `bac9dc207b78f826de43e12bfe8b7d768095908bb3def25b8ac28d2a8034743f` |
| 有序父+候选、中性先验的 gate_id / composite 工件 SHA | `5837a9369c42b9e0a243423a511df8942189a73a1596a5f223c9f05ba2ca10c1` |
| bridge 源 | `47c8a7a976999a699eb417731b49427326fc858d03cec1ee2cd9aa133b0dee1f` |
| bridge 验证程序 | `988d13091abc35026aa1ee1d3e873015cb63a978a39c2b51dbf959a83a00d9ff` |
| 原 context owner 源，保持不变 | `89d9df5debb42fa1f78a75f0ec5b1b1b531a00dfdd77831482cc5d86f118b51e` |
| 新冻结协议 | `c716b06edbb18e026f605ab589f8e2383302c675deaaaba3d7fa4d7de03c99fb` |

协议在 `composite_frozen_v2/COMPOSITE_CONTEXT_PROTOCOL.json`；完整结果在 `composite_results_v2/COMPOSITE_CONTEXT_RESULT.json`。旧 v1 composite 协议保留，已标记为未执行任何 observe/forecast 即被替代。

## 实际执行与边界

两个明确提供的 caller contexts 都绑定同一份 composite predictor。每一段历史都在两个 context 中运行，gate 对潜在 cell 的权重只来自两份真实原模型返回的 evidence，先验固定为 `(0.5, 0.5)`。预测输入不含 law、group、来源或终标签；没有通过 caller context 选定“正确模型”。

共使用原有 12 段历史，形成 24 次 context 流重放。owner 内成功调用 gate.observe **568 次**，每次同时推进两个原 C4 状态，即 **1136 次 component 状态推进**；终点 gate.forecast **24 次**。每次 evidence 与完整 gate checkpoint 都和独立直接调用同一个冻结 gate 的结果完全一致；24 个完整预测对象也相等。这里验证的是包裹层等价，独立数学正确性另见 gate 的 8×8 blockdiag 控制试验。直接参考分支同样运行，因此实际两分支总计 1136 次 gate 更新、2272 次 component 更新、48 次 gate forecast、96 次 component forecast 和 96 次 component initial。结果 JSON 中 `component_state_advances` 的 1136 是 owner 分支计数，不能当作整个验证程序的总量。

检查覆盖：同一复合身份下的跨 context token 拒绝；另一个 context 状态不被更新污染；forecast 不变更保存状态；延迟相同 operation 重试不重复调用 gate；有序两工件颠倒、单模型工件冒充 composite、错误源码、修改 prior、要求以外部 context 充当潜在 cell 标签均拒绝。两份 F32 原工件及原 `NoUpdate` 文件保持逐字不变。

原 owner 的兼容 token 字段名 `model_id` 在这个明确的桥接类中承载 composite `gate_id`，结果另有 `identity_kind` 和 `legacy_token_model_id_semantics` 明示其语义。不能把这个字段展示成某一个单模型的权重 identity。

门控 v1 的 checkpoint 审查曾发现：仅改后验 log weights 而保持零历史也能通过 restore。修复版校验 prior、累计 likelihood、mixture likelihood 与后验的内部一致性，并保留 cursor=0、时间已推进的合法 missing interval。该代数检查仍不认证历史来源；本 owner 没有任意外部 checkpoint 导入入口，继续由 context/epoch/stream/revision 约束状态归属。

新增独立任务样本为 **0**。没有读取终标签调 prior，没有产生新的 NLL/保持结论，没有改变原单 context `NoUpdate`。未知任务的质量、模型族外泛化、真实三传感器原生 owner/journal 接入仍须分别验收。
