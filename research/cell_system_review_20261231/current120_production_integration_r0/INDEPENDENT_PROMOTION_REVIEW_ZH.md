# Current120 原字节生产晋升审查 R0

## 结论

同意将已冻结的 120 份源码逐字晋升生产路径。以根端已核实的当前工程基树仍等于固定 da321 基树为前提，本次没有发现必须补跑的具体测试或必须修改的源差分。接受范围是这些原字节的源代码合并；合并仍须绑定实际最新 parent，以非强制 CAS 发布并保持所有未列路径不变。

这项意见不代表源码已经进入生产路径，也不代表部署运行中的服务。既有失败和分阶段测试范围必须保留；后继 Gaussian 43/49 候选的资格不能由本次晋升推出。

## 原源码身份

- 固定基线：`da321d218b4bb5444322873aa05080b9a8cb50c5`。
- 固定 codex-rs 树：`bc6bfdf1f5be91ebd688dc77a025228402d74afb`。
- 原 SOURCE_CAPSULE：1,763,815 B，SHA256 `b1864a256d3bbf390c23c4ff63e9a24b9290c88b7b2377d0ef4cece12866bf88`。
- 原公开逐项清单：Git blob `1483966e3085be9e8dfceb83b3dffb23a4866d37`。
- 来自实际 Current140 R3 的末态源码 SHA256：`6fcdb4f1803e6f08060bbb9690b39260ebb442bf940c35e8d0e5c43108df448c`。

本次只读机械复核重新计算了 120 份完整内容的字节数、SHA256、Git blob 和模式，并逐项与原公开清单核对；45 个修改的原父身份与 75 个新增的空原父均相等。没有修改候选源码或执行构建、测试、HIA、模型。

| crate | 文件数 |
| --- | ---: |
| hepta-agent-protocol | 3 |
| hepta-agentd | 66 |
| hepta-infer-core | 19 |
| hepta-infer-worker-host | 11 |
| hepta-learning-artifacts | 16 |
| hepta-learning-ledger | 5 |
| 合计 | 120 |

这 120 份没有 Neuron、Cargo 依赖文件或锁文件变更。根端另行核实：当前 main 的 codex-rs、hia、锁、构建脚本和工程配置与固定基线相同，45 原父相等，75 新路径仍缺失；根目录增量位于不改变本工程输入的研究及相关工具路径。本审查没有用截断的 compare 文件列表代替该全树核对。

## 分层实际资格

| 层次 | 实际范围 | 保留的限制 |
| --- | --- | --- |
| Current134 R1 | 原 2,395 项中 2,383 PASS、12 环境失败 | 原 gate 仍为失败 |
| Current134 R2 | 同源、准备原仓库要求的真实输入后，仅原 12 项全部 PASS | 没有重跑原 2,383 项 |
| Current140 R3 | 14 个库测试全部 PASS，包括 11 个 retained/refusal 用例及 3 个 startup 用例；完整 physical target 的 1 项 PASS | 原 R0/R1/R2 失败保留；本层改动是相应 cfg(test) 错误传播及实际格式化，不升级为全库重跑 |
| Current120 GitHub R1 | 在当前依赖基线上，13 条原命令全部返回 0；完整 metadata、原 fmt check、Agentd/Neuron Clippy、同源 Codex 构建、192 HIA 模块和 2 平台正式构建；4 个 Neuron 用例和 1 个 physical 用例全部 PASS | 原结果明确 `old_2395_reexecuted=false`，不能称新的 2,395 项全绿 |

本次直接读取 Current140 R3 原 RESULT、14/1 验收记录和 Current120 原 RESULT/协议/13 条命令。134 的数字来自 R3 原连续记录及该线保管者确认；本次没有重新执行或重读全部 134 原测试过程。3c3 到 da321 的 37 项依赖变化已有单独审查，随后由 Current120 R1 的上述当前基线门补齐组合资格。

此前独立全源保存件复核已 actual exit 0：原 56,418 行基线加上这 120 份覆盖得 56,493 行预期源，全部 10 份实际 source guard 摘要一致，为 `16f39fdb809b35bd8b79a3362b9e81d0d3638fd27a978080fa93e71388f8a555`。其源码、结果 Git 分别为 `06fd609c49dc2e9e018b785da40bab23b20b6418`、`2f29a23009fc006e361a4f4619fef9f9f503e428`。这说明原 CI 的全源身份守卫一致；不声称保存件复核重新读取了原工作机的全部 checkout。

## 具体集成边界

本次对完整路径集合实际求交：

- Current120 与 Gaussian 43 源：空集。
- Current120 与 Gaussian 49 源：空集。

120 中的 11 个 worker-host 文件属于原 app-server/retrieval/run-control 路径，不是 Gaussian worker 文件。不能以同 crate 为由声称存在 11 处文本冲突；也不能以无文本冲突为由宣称后继 Gaussian 的组合执行已经通过。后继候选仍应绑定晋升后的完整生产基树，保留本 120 份原字节。

## 发布和能力口径

剩余发布条件是最新 parent 与原工程树的准确核对、120 原字节写入、未列路径守卫、CAS 和提交后完整读回。它们属于本次生产晋升操作，不是新增数值或模型实验。本审查未识别出需要为本次原字节晋升额外增加的测试名。

正向 Gaussian 模型采用、业务 owner 授权、故障成本闭合及后继 43/49 源资格仍按各自范围处理。原单位级 MemoryPeak/CPUUsageNSec 未提供实际值，保持未知；日志字节数不是后代峰值 RSS。本报告不作整体 RSI 或未来部署收益通过声明。
