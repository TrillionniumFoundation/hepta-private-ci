# Batch18 窄回归验收建议（全部未执行）

## F18-01：borrowed slot与生产grant

ROOT已指派修复owner，本批不提供第二份patch。沿既有正常fake process fixture、当前registry/release/generation和资格合同验证：

- 外部preflight wrapper与内部borrowed-slot helper在同一状态下给出相同判定。
- 完整合法grant可越过原UnknownAgent，Prepared/Queued与control revision恰一次推进；queued不等于child已退出或升级完成。
- target不变、pending transition、当前generation不符、撤销/资格失效等仍在effect前拒绝。
- 返回后slot恢复到map，其他agent不受影响；构建feature门及pinned verifier不变。

只对新helper单测而绕开with_slot实际consumer，不足以验收本问题。固定supervisor_tests.rs Git6481483e862819f576c7d59e59d64ecc01d46b9c来自已固定完整Git树；本批未读其语义，下一批才计覆盖。

## F18-02：准入后持久化错误

这是修通F18-01后才可达的后续静态风险；原固定路径未做故障重放。后续用本地受控普通持久化返回值fixture区分effect前资格拒绝与Queued/terminal写失败：

- 一旦effect可能排入，保留原grant/intent/transaction身份，并返回indeterminate或recovery-required。
- 状态可查询与可以重发分开；不得隐式重执行。
- 资格、lease、generation、revocation与UNKNOWN边界保持原样。
- client的generic Invalid不能被上层当无效果；若采用结构化错误须明确兼容。

字段映射单测不能替代具体effect boundary验证。是否与首项合并由ROOT决定，不提供远端故障触发流程。

## F18-03：roster分页与响应预算

固定256status的键/JSON结构下界142336B大于65536，已无需服务请求复现。

- 保留完整状态与fence字段、原frame限额，明确按字节分页、continuation和schema兼容。
- 普通序列化/分页测试计入envelope、UTF-8及换行，验证每页有界且能列全合法roster，无重复遗漏。
- 状态变化时cursor/snapshot与每个agent fence关系需明确，不能向deny_unknown_fields旧客户端悄加字段。
- 仅调小limit而无续页不算全量可用；取消/提高frame门不属于本建议。

## Encoder/训练/样本

保留已有fresh Q24 projection、实际数值head加载与sequence mask/坐标合同；后续验收需独立覆盖raw模态→rows producer、loss/gradient/参数更新、checkpoint重新加载forward一致、heldout分离，以及native capture满/replay情况下的真实训练consumer计数。默认/固定resource fixture不是实际CPU/memory/latency测量。本批无训练实验。

## F17-01资源补证据

保持当前lease/manifest、撤销、不可变payload、外键与全部历史语义；若改bounded读取，需用同owner正常历史增长数据集，在一致快照下验收reopen工作集。单件64MiB候选构建、freshDB小payload或累计VmHWM不替代此验证。

## 实际仓库gate

ROOT已读AGENTS要求Rust测试用just test，格式化用just fmt。若Cargo dependencies变动，要repo root执行just bazel-lock-update并包含MODULE.bazel.lock。这里不猜recipe参数，不执行项目测试；ROOT在隔离副本检查实际recipe并保留正常回执。静态提案不计生产修复成功。
