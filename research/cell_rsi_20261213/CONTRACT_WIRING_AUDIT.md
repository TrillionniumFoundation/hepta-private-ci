# Cell role 契约接线与 objective 语义审计

## 结论

审计固定于主线提交 **`e76b324a27d8fdb4a3aeddbf2794123c860c48d5`**，覆盖该 Git tree 下整个 `codex-rs`：10,329 个受 Git 跟踪文件，其中 6,542 个 Rust 文件。搜索直接读取固定提交，未依赖当前工作分支，也未限定此前审阅的六个模块。

1. **`CellDefinitionV2` 尚未成为这个提交中任何生产执行 owner 的输入。** 全 `codex-rs` 只有五处该标识符：结构体定义、实现块、两个 `#[cfg(test)]` 内构造，以及 crate 导出。`CellRoleV1` 的直接引用和实际非测试用途均停留在 `hepta-types` 的描述、度量、迁移与 split 验证层；没有发现连接到执行、推理、发布或状态写入 owner 的调用边。
2. **当前 V2 的有效数据域允许外层与 capability profile 的 `objective_digest` 不同。** 两者都要求非零，并且分别参与内容摘要。成功路径 golden fixture 明确使用 `digest(7)` 与 `digest(14)`，而不是把不同值留在未经验证的测试对象中：测试调用了会先执行 `validate()` 的 `definition.content_digest()`，并固定期望摘要。[源码：定义、校验与摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role.rs#L253)；[成功路径 fixture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role.rs#L510)。
3. **没有找到要求这两个字段必须相等的规范、生产消费者或历史恢复说明。** 因此，不能把缺少 equality 判定定性为已经证实的校验 bug，也不能直接加判断并更新 golden 当成无兼容性影响的修复。能够确认的是：两个引用在编码中独立绑定，差异在本版本被兼容性测试接受；它们究竟表示同一目标的重复引用、角色级目标与实例级目标，还是需要兼容映射的两个目标，当前字段文档没有定义。
4. **真实缺口是业务语义未明确，以及描述契约尚未连接执行 owner。** 这与此次恢复的明确范围一致：相关 PR 保留历史只读格式及摘要，不恢复旧 runtime 或 writer。这是继续接入前必须补齐的设计工作，不能当作已运行七类分化细胞的证明。[PR #8541](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8541)；[PR #8542](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8542)；[PR #8543](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8543)。

上述审计阶段进行了源代码、文档、GitHub 历史元数据与调用关系审阅，未执行新的科学诊断或 Rust 行为测试。下方记录随后落实的字段文档澄清。

## 1. 审计覆盖与可复核证据

完整搜索得到 `CellRoleV1|CellDefinitionV2` **88 个匹配行、12 个文件**。这是词法引用数，绝不是 88 个调用者或 12 个生产消费者。除定义文件内的测试外，另有四个纯测试文件；所有命中都属于 `codex-rs/hepta-types`。

另从 `hepta-types/src/lib.rs` 自动提取 `cell_role`、`cell_role_gates`、`cell_role_split_admission`、`cell_role_split_metrics`、`cell_split_proposal` 的公开导出，搜索整个 `codex-rs` 的 crate 外使用。唯一外部命中族是 `hepta-plasticity` 自己定义的同名 `CellSplitProposalSignalV1`，不是对 `hepta-types` 角色契约的引用，详见第 3 节。

结果保存于同级目录 `contract-audit-evidence/`：

- `SEARCH_MANIFEST.json`：固定 SHA、全目录文件数量、每个命中的精确行号、V2 的五处引用，以及所读源码 SHA-256。
- `direct-symbol-references.txt`：固定 tree 的完整直接引用结果。
- `related-export-references-outside-types.txt`：相关导出在 `hepta-types` 之外的完整搜索结果。
- 原始源码按上方固定 GitHub 提交与路径读取；该目录不重复收录主线已存在的源码。

主要搜索命令如下；最后一条若返回 exit 1 表示没有匹配。

```sh
git ls-tree -r --name-only e76b324a27d8fdb4a3aeddbf2794123c860c48d5 -- codex-rs
git grep -n -w -E 'CellRoleV1|CellDefinitionV2' e76b324a27d8fdb4a3aeddbf2794123c860c48d5 -- codex-rs
git grep -n -E 'CellDefinitionV2|capability_profile|cell-definition-v2|cell-capability-profile-v1' e76b324a27d8fdb4a3aeddbf2794123c860c48d5 -- codex-rs ':!codex-rs/hepta-types'
```

本地 clone 是 shallow repository，不能用其单条 `git log` 结果推断原始设计历史；相关恢复意图另通过 GitHub 的固定提交文件历史和 PR 元数据核对。

## 2. 实际消费者：库内契约逻辑与生产执行分别列明

以下路径均相对于仓库根目录，行号均属于固定提交。

| 精确路径与位置 | 非测试用途 | 消费者类别与边界 |
|---|---|---|
| `codex-rs/hepta-types/src/cell_role.rs:26,40` | 11 个角色的枚举、稳定 tag 与字符串表示 | 契约定义。11 类为 Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication；并非已实例化的七种细胞 |
| `codex-rs/hepta-types/src/cell_role.rs:144,165,253,272,351` | capability profile、V2 definition、step receipt 的结构校验和内容摘要 | 库内纯描述逻辑；模块开头明确不改变既有 topology 或摘要，不是 runtime command |
| `codex-rs/hepta-types/src/cell_role_gates.rs:125,141` | `CellRoleTransitionV1` 绑定 parent/child role、definition digest 和 state transform；验证同角色或显式跨角色转换 | 迁移描述的结构校验；不解析 definition 对象，不执行迁移 |
| `codex-rs/hepta-types/src/cell_role_gates/metric_kind.rs:68,226` | `CellRoleMetricKindV1::role()` 与 `standard_for_role()` 将度量归属到角色，并提供完整角色度量目录 | 度量目录逻辑；没有采样器、训练器或执行 owner |
| `codex-rs/hepta-types/src/cell_role_gates/metric_receipts.rs:49,59,140,154` | role-specific profile 和 receipt；检查角色、单位、baseline、future window、profile digest 与所需度量集合 | 度量结构校验；源码明确不执行 acceptance policy，receipt 也没有 `accepted` 布尔标志 |
| `codex-rs/hepta-types/src/cell_role_split_admission.rs:34,58,110,166` | `RoleSplitAdmissionV1::admit/verify` 将旧 Plasticity split 与 evidence/profile/metrics 连接；172 行限制为 Plasticity | 历史兼容 admission receipt；不是发布、canary、route cutover、retention 或 rollback owner |
| `codex-rs/hepta-types/src/cell_role_split_metrics.rs:29,50,129,209` | 通用 role metric observation binding，及 `RoleSplitMetricAdmissionV1::admit`、receipt `verify` | 通用 split 证据绑定；仍不接收 `CellDefinitionV2`，不做 artifact 激活 |
| `codex-rs/hepta-types/src/cell_split_proposal.rs:25,131,193` | `CellSplitProposalPlannerV1::plan` 对 role/proposer/evaluator/window/threshold 做检查，并把给定 receipt 引用附到 `CellSplitV1` template | 纯 proposal 规划；未发现其他 crate 对这个 planner 的调用 |
| `codex-rs/hepta-types/src/lib.rs:40–69,90–95` | 上述类型和方法所在模块的公开导出 | 导出不是调用，也不是生产运行证明 |

对应源码入口：[cell_role](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role.rs)；[role gates](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role_gates.rs)；[metric kind](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role_gates/metric_kind.rs)；[metric receipts](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role_gates/metric_receipts.rs)；[legacy admission](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role_split_admission.rs)；[generic metric admission](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role_split_metrics.rs)；[proposal planner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_split_proposal.rs)；[exports](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/lib.rs)。

### V2 的五处引用逐一分类

| 位置 | 内容 | 是否生产消费者 |
|---|---|---|
| `hepta-types/src/cell_role.rs:255` | `pub struct CellDefinitionV2` | 否，定义 |
| `hepta-types/src/cell_role.rs:272` | `impl CellDefinitionV2` | 否，契约方法实现 |
| `hepta-types/src/cell_role.rs:534` | golden fixture 构造 | 否，`#[cfg(test)]` |
| `hepta-types/src/cell_role.rs:567` | role/owner drift 测试构造 | 否，`#[cfg(test)]` |
| `hepta-types/src/lib.rs:41` | `pub use` | 否，导出 |

纯测试引用还位于 `cell_role_gates/tests.rs`、`cell_role_split_admission_tests.rs`、`cell_role_split_metrics_tests.rs`、`cell_split_proposal_tests.rs`。这些构造不能计为正在运行的 cells 或 owner 接线。

## 3. 一个必须排除的同名误判

`codex-rs/hepta-types/src/cell_split_proposal.rs:25` 与 `codex-rs/hepta-plasticity/src/cell_split.rs:101` 都声明了 **`CellSplitProposalSignalV1`**，但它们是不同 crate 的不同类型。

前者含 `role: CellRoleV1`、future window、telemetry 和 role governance。后者含 `operation: CellSplitOperationV1`、generation、预算、risk、rollback、guardrails；其 16–19 行仅从 `hepta-types` 导入 AuthorityPosture、Digest32、Generation、StableId，没有导入该 role signal。`hepta-plasticity/src/cell_split_codec.rs` 的 `use super::CellSplitProposalSignalV1` 指向后者；`hepta-plasticity/src/lib.rs:38` 也导出后者。[Plasticity 本地定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-plasticity/src/cell_split.rs#L96)；[本地 codec](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-plasticity/src/cell_split_codec.rs#L1)。

因此，相关导出搜索的 11 个 crate 外匹配行不能作为 `CellRoleV1` 已进入 Plasticity owner 的证据。

## 4. 完整调用边界及缺失的接线

### 已存在的 V2 摘要调用

`CellDefinitionV2::content_digest()`（309 行）先调用自身 `validate()`；后者调用 `capability_profile.validate()` 并检查四项重复绑定。随后 `content_digest()` 调用 `capability_digest()`，它进一步调用 profile 的 `content_digest()`。profile 自身的摘要函数也会执行 profile 校验。最终 definition 的摘要同时绑定 profile 的完整摘要和外层 objective 引用。

`capability_digest()`（305 行）仅计算 capability profile 的摘要，**不**调用外层 definition 的 `validate()`。这是其当前 helper 范围，不能把拿到一个 capability digest 解释为整个 definition 已通过校验。[调用实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role.rs#L272)。

### 已存在的执行路径使用 V1

`codex-rs/hepta-neuron/src/cell_types.rs:50` 的 `CellDefinitionV1` 包含 bundle、state schema、runtime config、native config、候选集和资源限制。它没有嵌入 `CellDefinitionV2` 或 `CellRoleV1`。执行 owner 的 `CellPartitionOwnerV1::admit`（`cell_owner.rs:41`）接收 V1；`prepare_cell_step`（`cell.rs:20`）和 `enter_cell_step`（155 行）也接收 V1。[V1 定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_types.rs#L47)；[owner admission](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_owner.rs#L41)；[prepare/enter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell.rs#L20)。

这一路径的 objective 来自 `CellStepInputV1.objective_digest`（`cell_types.rs:67`）：prepare 检查其非零，并传给 sparse frontier 验证；operation digest 也绑定该输入 objective。它没有读取 V2 的任一 objective 字段。[输入与 frontier](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell.rs#L73)；[operation 摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_binding.rs#L127)。这证明有实际 V1 执行机制，不能反推 V2 已接入。

### 尚未发现的连接

| 需要区分的连接 | 固定 tree 中的实际情况 |
|---|---|
| V2 definition → V1 execution definition/owner admission | 没有发现转换器、构造调用或执行 owner 入参接收 V2 |
| V2 objective / capability objective → 当前 step input objective | 没有发现解析与兼容检查调用；三者分别存在于不同契约 |
| V2 capability `evaluation_profile_digest` → 实际 role metric profile | profile digest 字段被绑定，但没有发现由 V2 到 metric profile 对象的 resolver/validator |
| V2 objective → role metric profile objective | `CellRoleMetricProfileV1` 另含 objective；其校验只接收自身/receipt，不接收 V2 |
| Role transition 的 parent/child definition digests → definition 对象 | transition 检查引用非零并绑定摘要，不解析对应 V2 对象 |
| Role split admission receipt → artifact/route/state owner | 契约源码与恢复 PR 都将这些操作明确留在外部 owner；当前没有该族契约的 crate 外调用 |

这些缺边说明当前实现层级，不等于主线已经错误地绕过了某个正在使用的 V2 activation gate。V2 模块本身的声明就是描述记录，而非 runtime command。[模块范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role.rs#L1)；[metric receipt 的职责](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role_gates/metric_receipts.rs#L132)。

## 5. 双 objective：哪些事实已经成立，哪些没有

### 当前校验规则

| 跨层字段 | V2 是否要求与 capability profile 相同 | 位置 |
|---|---|---|
| `role` | 是 | `cell_role.rs:287` |
| `state_schema_digest` | 是 | 290 行 |
| `owner_module` | 是 | 293 行 |
| `fallback_role` | 是 | 296 行 |
| `objective_digest` | 否；只分别要求非零 | profile 174 行、definition 280 行 |

profile objective 在 profile 摘要的 238 行编码。definition 在 325 行绑定 profile 摘要，在 339 行再编码自身 objective。因此，两处字段并非某一处被漏掉、覆盖或无法影响内容身份；**没有 equality 与没有完整性绑定是不同问题**。[profile 编码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role.rs#L190)；[definition 编码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_role.rs#L309)。

### Golden fixture 的证据分量

fixture helper 的 `digest(value)` 是 `Digest32::of_bytes(&[value])`，所以“7 与 14”指两个单字节输入分别得到的摘要，不是字段直接保存整数 7 和 14。

成功 fixture 中 profile 使用 `digest(7)`，definition 使用 `digest(14)`。它分别固定 profile 摘要 `83d1f394b0996fdf07de9d7a1e141f8f1f489b8a0bb58a73ebaa9396c581e5ab` 与 definition 摘要 `0d16969ec7f6d655496f68bedfdd2bd9c6f71b8dee66001407dff261ac0a829d`。这是现有兼容性契约接受不同值的直接证据，不是生产运行证据，也不能单靠它推导业务上为何需要两套目标。

当前主线恢复此文件的提交是 [`1731c85578812bc996823762b7b01bd2ab2a948c`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1731c85578812bc996823762b7b01bd2ab2a948c)。其说明及 PR #8541 强调保留历史 V1/V2 schema、role tags、identity bindings 和 digest vectors，不引入执行 hook。#8542 与 #8543 继续明确保留只读格式、不恢复 owner 执行。这支持“本轮有意保持历史有效数据域”的判断，**不支持凭空命名两个 objective 的业务关系**。

### 可作出的判定

- **确定：** 当前结构与摘要 API 将两者作为分别绑定的非零引用，并允许不同值；该有效状态被成功路径 golden 固定。
- **确定：** 没有当前生产消费者要求它们相等；相应语义 join 尚未实现。
- **未证实：** 两者必须相等、而实现漏了必要检查。
- **同样未证实：** 两者必然分别是“通用角色目标”和“实例任务目标”。这是可选设计解释，不是现有文档事实。

因此，本审计分类为 **“objective 业务关系未指定；执行接线未完成；不能确认为 equality-validation bug”**。这项审计收敛了先前疑点，但没有把未完成的 owner 集成标记为完成。

## 6. 最小处理建议与兼容性影响

### 现在可以做的最小工作

保留现有 V2 编码与 `validate()` 行为。先在两个字段和方法的文档中准确写明当前事实：objective 引用分别属于哪一个记录的摘要；当前结构校验不要求 equality；结构验证不等于 objective 语义兼容或 execution admission。这种说明不需要虚构新业务语义。

随后由目标与执行契约的 owner 选择并明确一种规则：同一目标、不同目标但有显式兼容映射，或真正独立的作用域。该选择需要说明 metric profile、step input 和 split child 的 task objective 应与哪一层对应。`CellChildV1.task_objective_digest` 本身又属于 topology/data/router 引用，不能因为字段名称相近就要求全系统所有 objective 一律相等。[split child 与 route partition 的语义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-types/src/cell_split.rs#L194)。

### 如果最终规范要求相等

最小实现可以是**新增、明确版本化的执行绑定校验**：在实际 owner admission 边界同时取得 definition、capability/metric profile 和目标引用，再执行 equality 或兼容性规则；保留旧 V2 描述记录的读取与摘要能力。这样可以让新执行路径采用严格规则，同时不悄悄使历史记录失去可计算摘要的能力。

直接在既有 `CellDefinitionV2::validate()` 中加入 equality 不是纯无害补丁。由于 `content_digest()` 首先调用它，已有非相等但合法的 V2 记录会由“可计算摘要”变成错误，当前 golden 也会失败。即使 canonical 字节布局没有变化，有效数据域与 replay 行为仍然变了。若选择这种破坏兼容性的方案，应明确版本迁移策略，并新增针对真实绑定行为的验证；不能只把测试中的 14 改成 7 来隐藏语义变化。

### 如果最终规范允许不同

需要给出可执行的作用域或兼容规则，并在未来 owner/evaluator 接线处验证。仅仅“两个字段都非零且都入哈希”仍不证明目标与任务、奖励、度量、参数 bundle 或执行输入相容。新验收应覆盖该真实连接，而不是继续增加没有 owner 调用的描述类型数量。

本轮没有提交上述行为变化。主线当前没有证据足以把双 objective 差异作为已确认 bug 修复；可以独立推进的工作是文档澄清和后续 owner binding 的明确设计。

## 7. 结论的适用范围

这里的“没有消费者”限定为固定提交中受 Git 跟踪的 `codex-rs` 源码及所检查的相关公开契约引用，不声称其他分支、外部仓库、未跟踪生成代码或已部署二进制都不存在使用。审计同时读取了当前仓库中命中的设计文档；它们描述 typed cell、固定目标和执行 staging，但没有规定本题两个字段的相等关系。

本轮没有重新执行 PR 声称的历史测试，也没有把源码中的测试断言等同于现场运行结果。执行 runtime 中已有的 V1 机制、只读 V2 角色契约、七种研究细胞责任与真正的七细胞生产系统必须分别陈述。

## 8. 本轮落实的文档澄清

在 `codex-rs/hepta-types/src/cell_role.rs` 中新增 11 行 Rust doc comments：说明两处 objective 各自由所属记录提交，当前结构校验不建立它们与 metric/step 的业务兼容；说明 V2 的历史有效域允许不同 objective；说明 `capability_digest()` 只验证和哈希 profile。没有改变字段、编码、验证分支或 golden。已运行要求的 `just fmt` 并审查 diff；此项纯文档澄清不需要新增或重跑行为测试。实际 execution-binding 仍未实现。
