# Reserved Decision V3 到 Memory / ModelUpdate Cell fit 的集成资格报告

## 结论与当前验证状态

本次集成把原先分叉的 Reserved Decision V3 writer 与 Memory source → typed rows → ModelUpdate → Cell fit 实现接到同一候选源码中。新增路径保留原始 reservation / Decision 身份，支持独立 Observer 的显式 V3 outcome、Evaluator 签名的数据集冻结、原始 Generator 对完整数值行的 Replay relation，以及原有 Memory 与 ModelUpdate owner 控制下的训练入口。另修复了一个实际权限缺陷：已激活的 trust distribution 到期后，原 verifier 仍可能接受有效期更长的 leaf 凭据所签发的新证据。

**隔离 native 候选共执行 221 项测试，全部通过：Ledger + Bellman 201 项，Agentd 五个 integration targets 共 20 项。两项既有性能 profile 默认忽略，不计入通过数。** 最终 scoped `just fix` 与 `just fmt` 均退出 0，完整日志、失败候选、受测源码和最终差异已经封存。

当前交付是公开的 owner 组合 API、真实 Memory / Ledger / ModelUpdate 持久化组件与原始 fit 的联合测试，以及相应的拒绝条件。新 API 的仓库内实际调用仍位于 tests/support；现有 daemon 请求入口没有自动进入这条 reserved 训练路径。测试使用人工构造的数值行和明确的测试密钥，当前结论不包含生产 owner 签发接线、物理 worker 完成、独立用户的训练增益、真实任务效用或 foundation model 涌现。

| 最终资格项 | 当前状态 | 最终证据定位 |
| --- | --- | --- |
| Ledger + Bellman 隔离 native 测试 | **201 passed；1 default ignored** | 归档 `gate-ledger/result.json`、`gate-ledger/stderr` |
| 默认忽略项 | 既有 `production_growth_tests.rs` 中的 target-host signed writer growth curve | 本轮未执行；不计入通过数 |
| Agentd 编译与测试 | **20 passed；1 default ignored** | 归档 `gate-agentd/result.json`、`gate-agentd/stderr` |
| `reserved_decision_memory_replay` / `reserved_legacy_terminal` | 五项 reserved Replay 与一项 legacy refusal 均实际通过 | 同一 Agentd 原生日志中的六项实际运行 |
| 规定范围的 `just fix` | **exit 0**，有保留的 lint warnings | 归档 `gate-fix/`；三处无关修改已恢复，候选只保留测试中的冗余 clone 删除 |
| 最终 `just fmt` 与格式差异审阅 | **exit 0，source_unchanged=true** | 归档 `gate-fmt/`、[tested-to-final.json](tested-to-final.json) |
| 最终代码 commit | [`e72a1dcd228625a058f6a1ce191d9a309e413043`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e72a1dcd228625a058f6a1ce191d9a309e413043) | 各阶段发布 tree 与本地开发 tree 逐一相等，见 [publication-map.json](publication-map.json) |
| 原生源码身份 | base `8663927d75e653dd1c329a25e9eed623b1a04b67` + 62 个精确文件；最终 overlay tree `66d434d1c99fe331b625d747b09ff3640eb57bcc` | [final-source-manifest.json](final-source-manifest.json)；最终生产文件与受测文件逐字节相同 |
| 完整证据 | 32 个成员，850,050 bytes；SHA-256 `01bc6214896c64c2dc9027d87a7b206ba9bc325c12f9d042595a0668c74c5e9b` | [native-qualification.zip](native-qualification.zip)、[qualification.json](qualification.json) |

受测源码是归档中的 `ready-source.json.gz`。最终版本唯一的受测后差异是一个测试中将 `LearningLedger::from_snapshot(snapshot.clone())` 改成 `LearningLedger::from_snapshot(snapshot)`；断言、测试输入与所有生产文件均未改变。遵循仓库 AGENTS.md，最终 fix/fmt 后没有重跑测试，因此不把最终测试文件说成逐字节原样再次运行过。下面的组件版本不替代这个限定。

## 1. 固定输入与组合关系

| 输入 | 固定 Git commit | 已存在的能力 |
| --- | --- | --- |
| Memory source / strict ModelUpdate fit | [`e5c150831ed8e6005054fa9623fa45dd91c7bb47`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e5c150831ed8e6005054fa9623fa45dd91c7bb47) | 真实 Memory source consumer、完整 typed rows、原始 source-set journal、ModelUpdate owner 与实际 Cell fit |
| Reserved Decision V3 writer | [`4249610f3fd0c564c857e53bde4ba0ab023b8039`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4249610f3fd0c564c857e53bde4ba0ab023b8039) | 原始 input reservation、独立 V3 Decision event、完整祖先身份、当前 Generator 认证与原始 durable writer |
| 两者共同祖先 | [`61361a05ab7e5f57e301d2472ac258a83ff66c62`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/61361a05ab7e5f57e301d2472ac258a83ff66c62) | 两条实现线的真实分叉点 |

发布的双父组合提交为 `baee8740642e9bd8ed7460dfb68ff67030e47e79`，保留上表两条真实输入历史。分阶段实现提交如下；最终原生源码身份以本报告首表为准。

| 组件 | 已提交版本 |
| --- | --- |
| 显式 reserved outcome / tag12 | `442282741aa1e19c1f6c8f53fab32a80ff465997` |
| Reservation-aware dataset 与原 owner 读取 | `994786343d966b5c05af1174117e1b92f47e9d2e` |
| 旧 terminal Cell profile 拒绝 reserved source | `e533a6b67ab4f0ce51b9e541c080109750a71fa4` |
| Activated trust lifetime 保留与 evaluator-token owner API | `bf73e3d646927281daf56c15e4fe2aedcdd97608` |
| Agentd reserved Memory / ModelUpdate 组合 | `c68eb7bb528f744bc6625bc5cc8e88399e3f199c` |
| Agentd 实际 owner 与时钟回归 | `16b3e665f2c4d6601548dad7d55c23f767032e72` |

输入分支各自既有的资格报告仍只证明各自受测源码。本次组合后的通过数与源码身份单独封存，不能将两个历史分支的测试数相加充当联合集成结果。

## 2. 原始断点与本次处理

| 原始断点 | 本次处理 | 结果边界 |
| --- | --- | --- |
| 已有 writer 能写 V3 Decision，但旧 outcome 路径拒绝 V3 | 新增独立 `AuthenticatedReservedOutcomeV3`、Observer 签名域和 durable tag12 | 认证 Observer 对原始 Decision 的结果声明；物理执行仍需另外证明 |
| 旧 dataset projection 拒绝 V3 | 新增完整 reservation-aware projection、Evaluator 冻结签名与原 owner 重验证 | 保留原始事件与祖先，不构造替代 V2 事件 |
| 原始 Memory fit 缺少 V3 Ledger → Replay source 的显式关系 | 新增原 Generator 签名 relation，绑定完整 typed-row bytes 与原始 V3 祖先，并在原 Memory callback 内消费 | 形成可验证的声明关系；标签的真实性和提取算法正确性仍需独立证据 |
| 旧 Bellman consumer 对未知事件静默跳过 | 显式拒绝 reservation、V3 Decision、tag12 outcome | 避免混合数据仅训练 V2 子集却沿用完整数据集身份 |
| 激活后的 verifier 丢失上级 trust 有效期 | 将 root / distribution 窗口保留到 verifier 和 verified token，并在后续使用时检查 | leaf 有效期不能绕过已经到期的激活窗口 |
| 耗时投影与签名检查可能跨过权限到期点 | 使用 host `AuthorityClock` 的当前毫秒时间，并在昂贵工作后复核 opaque token | 每个消费边界重新检查；时钟回退拒绝 |
| 同一数据集为多个 Memory policy shard 重复回放历史 | 在一次检查内，以同一实际 owner / receipt 借用去重，并缓存已验证时间窗口 | 减少重复工作；单次完整历史 prefix 回放的成本仍存在 |

## 3. 实际数据与权限路径

```mermaid
flowchart TD
    R["原始 input reservation"] --> D["Reserved Decision V3"]
    D --> O["独立 Observer 的 tag12 outcome"]
    R --> S["原 owner 的 Evaluator 签名数据集"]
    D --> S
    O --> S
    M["真实 Memory policy shards"] --> T["完整 typed rows 解码与比对"]
    S --> B["原 Generator 的完整 Replay relation"]
    T --> B
    B --> A["原 Memory source-use 与 ModelUpdate lease"]
    A --> F["原 Cell fit 与 durable attempt journal"]
```

这条路径中的 reservation、Decision、outcome、Memory policy 和 ModelUpdate lease 由不同的既有类型与 owner 管理。新增 adapter 在原有消费入口内连接它们；没有创建新的部署、选择或效果权限。Agentd 正向测试要求训练返回 `Candidate`，并保持 `AuthorityPosture::DENY_ALL`。[源码：bridge](../../codex-rs/hepta-agentd/src/cell_head_reserved_memory_source.rs)、[原始 Memory entry](../../codex-rs/hepta-agentd/src/cell_head_memory_source.rs)、[联合测试](../../codex-rs/hepta-agentd/tests/reserved_decision_memory_replay.rs)。

### 3.1 Outcome 绑定完整原始 Decision 身份

`ReservedOutcomeBindingV1` 包含原始 Decision 的 record ID、sequence、event digest 和 chain digest。原始外层 V3 event 又承诺 reservation、输入、输出声明与 trust 字段，因此绑定对象是实际 V3 历史，而不是把其内部 Decision 结构重新编码成 V2 后得到的另一个事件。

`append_reserved_outcome_v3` 重新验证当前 Observer 的角色、签名、时间与 principal，核对实际 owner 中的原始 Decision，执行 Observer / Generator 独立性检查，再通过原始 durable commit 追加。旧 V2 outcome 签名无法通过独立 V3 domain；旧 `append_outcome` 对 V3 仍然拒绝。[源码：类型](../../codex-rs/hepta-learning-ledger/src/reserved_outcome.rs)、[writer](../../codex-rs/hepta-learning-ledger/src/reserved_outcome_writer.rs)、[core](../../codex-rs/hepta-learning-ledger/src/reserved_outcome_core.rs)。

Pending、censored、terminal 和 correction predecessor 延续原有语义。原始 reservation 撤回会沿依赖关系使 V3 Decision 与其 outcome 失活；旧 correction head 不能被重新用作有效当前结果。独立 tag12 codec 对嵌套内容先检查必须为 outcome tag4，再调用共享 decoder，避免递归嵌套事件绕过有界解码。[源码：codec](../../codex-rs/hepta-learning-ledger/src/reserved_outcome_codec.rs)、[回归测试](../../codex-rs/hepta-learning-ledger/src/reserved_outcome_writer_tests.rs)。

### 3.2 Dataset 保留祖先、完整集合和当前活性

`ReservedDatasetSnapshotReceiptV1` 保留原始 Evaluator freeze evidence。投影选择同一 objective 下全部 active V2 / V3 Decision，加入每个 V3 Decision 的原始 reservation、当前 outcome head，以及对应既有 credit 事实；pending 和 censored 计数分别保留。它没有新增 V3 credit 写入能力。

Evaluator 的签名内容包含 snapshot ID、objective、独立 profile 下的 inclusion policy、冻结 ledger head / frontier、outcome watermark、correction / revocation cuts、完整 source digest 集合及 outcome 计数。重新计算公开 receipt hash 无法替代该签名。[源码：投影](../../codex-rs/hepta-learning-ledger/src/reserved_dataset_projection.rs)、[签名与 owner API](../../codex-rs/hepta-learning-ledger/src/reserved_dataset.rs)。

消费时，实际 `LedgerWriter` 依次执行：

1. 要求原始 witness 与 ledger 当前 head 对齐。
2. 在自身 backend 中定位 receipt 对应的冻结 prefix 和准确 head。
3. 在复制、回放历史之前，验证有界签名字段及原始 Evaluator evidence。
4. 从实际历史 prefix 重建完整投影，要求与 receipt 精确相等。
5. 要求所有冻结 sources 在当前 owner 中仍然 active，并核对原始 reservation 的 ledger binding。

因此，无关的后续 append 可以存在；涉及冻结来源的 correction、withdrawal 或缺失来源会被拒绝。该检查接受实际历史中仍有效的原始非最新 reservation，不以“必须是最新事件”取代准确的祖先身份。[回归测试](../../codex-rs/hepta-learning-ledger/src/reserved_dataset_tests.rs)。

### 3.3 Replay relation 承诺完整 typed-row 内容

`typed_rows_digest` 对 `CellHeadSourceRowsViewV1::to_payload_bytes` 返回的完整规范 payload 取摘要。该 payload 包含目标 artifact / action binding / head scope / encoder、generation、context 来源描述，以及各行的 training / retention 类型、row / source / context / input / feature 身份、Q24 feature values 和 Q24 targets。只保持 row ID 与 context ID、替换实际数值内容，也会改变该承诺。[源码：typed rows](../../codex-rs/hepta-neuron/src/cell_head_source_rows.rs)。

每条 relation 另外绑定：

- 原始外层 V3 Decision digest、sequence、chain digest 与 record ID；
- 完整 reservation binding，包括原始 reservation 身份、input context、canonical envelope / trace 和 prepared policy digest；
- 原始 Generator 的 principal、controller、credential、signing key、scope、authority epoch，以及原始 Decision 的 trust distribution / generation；
- 当前 Memory source owner、policy ID / revision / support digest、consumer、workspace、parameter scope 与 artifact consumer。

签名使用独立 reserved Replay domain。对每个待消费的 Memory policy shard，数据集中的每个 V3 Decision 都必须有恰好一份原始 Generator relation；缺失、重复、旧 domain、错误祖先和重新签名的错误来源声明均被拒绝。验证从实际 owner 的完整数据集读取开始，不能由调用方传入一份重新哈希的任意 snapshot 替代。[源码：relation 与 owner view](../../codex-rs/hepta-agentd/src/reserved_terminal_source_binding.rs)。

在原 Memory consumer 内，bridge 从实际 policy shard bytes 解码数据，再与实际 learner 的 selected rows 完整比对。原有 binder 继续负责完整 policy groups、重复拒绝、row coverage、目标 scope 和 source-use 约束。relation 集合身份进入 source grant frontier 与 authorization，因此 preview 后替换 Ledger dataset 或签名集合会改变训练所绑定的来源身份。[源码：bridge](../../codex-rs/hepta-agentd/src/cell_head_reserved_memory_source.rs)、[原 binder](../../codex-rs/hepta-agentd/src/cell_head_memory_source_binding.rs)。

这里的签名承诺建立了“原 Generator 对这些准确数值行及祖先作过声明”的事实。数值行是否由真实 provider trace 正确提取、目标是否真实、是否产生外部效用，仍需要额外证据。

## 4. 时间与 activated trust 缺陷

### 4.1 缺陷可以与 leaf 签名错误区分

原实现只在 `activate_learning_trust` 调用时检查 root / distribution 窗口。返回的 activated object 所暴露 verifier 保留 signer 列表、leaf 凭据和 evidence 的窗口，却丢失上级 distribution expiry。

本次回归构造如下条件：激活时间 `50`，distribution 到期时间 `90`，leaf 到期时间 `100`；Generator 在 `95` 签发一份真实签名的新 evidence，其到期时间为 `100`。单独的 bare leaf verifier 能在 `95` 验证它，明确排除错误密钥、错误签名或 leaf 已到期等原因。生产 activated verifier 必须因 distribution 已到期拒绝它。真实 `LedgerWriter` 回归进一步检查 fresh append 被拒绝且 snapshot / witness 不变。[测试：窗口](../../codex-rs/hepta-learning-ledger/src/trust_lifetime_tests.rs)、[测试：实际 writer](../../codex-rs/hepta-learning-ledger/src/trust_lifetime_writer_tests.rs)。

### 4.2 修复保留原始上级窗口

`LearningEvidenceVerifierV1` 现在保留经 root 验证的 effective time、expiry 与已知的 root `revoked_at`。生产 activation 是附加该窗口的唯一调用位置。每次签名 admission 都检查它；`VerifiedLearningEvidenceV1` 也保留其原始 activation window。

缓存 token 重验证时，先检查 token 原始窗口，再检查传入的当前 verifier。因此，换成 bare verifier 或具有相同 signer digest、较长有效期的后继 verifier，不能给已经产生的旧 token 续期。两种 actor-separation helper 同样检查 token 中的原始窗口。已知的未来 root revocation 在 verifier clone 后仍有效。[源码：verifier / token](../../codex-rs/hepta-learning-ledger/src/signed_evidence.rs)、[源码：activation](../../codex-rs/hepta-learning-ledger/src/trust_distribution.rs)。

Signer-list trust digest、signed-evidence canonical bytes 和历史 durable event 编码保持原有格式；本次增加的是运行时保留与执行原已认证的窗口。之后才由外部发布的 root 撤销仍需 host 的 authority 更新或 owner 退出机制送达；本实现没有外部撤销预言机。

### 4.3 Host authority 毫秒时钟与 Memory 秒时钟

现有 Agentd terminal runtime 明确规定：signed Ledger / artifact lifetime 使用 native Unix **毫秒**；Memory grants 保留其独立的 **秒**时钟。新 `CellHeadReservedMemoryRequestV1` 要求 host 提供 `AuthorityClock`，在每个检查边界调用 `now_unix_ms()`，并拒绝一次请求内时间倒退。它没有将 Ledger 权限时间按 Memory 秒单位计算。[现有时钟约定](../../codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)、[新入口](../../codex-rs/hepta-agentd/src/cell_head_reserved_memory_source.rs)。

Agentd 时间回归在实际 locked consumer 内将明确的测试 authority clock 从 `89` 推进到 `91`，要求越过 `90` 的权限到期点后拒绝继续消费，同时 Memory 自己的 grant 仍保持有效。另一个分支要求当前时间 `50` 不能提前接受 issued-at `51` 的重新签名 relation。这些测试使用可控时钟，不靠长时间 sleep 制造结论；其 native 执行已通过。[联合测试](../../codex-rs/hepta-agentd/tests/reserved_decision_memory_replay.rs)。

`AuthorityClock` 是受信 host 的时间接口。请求内拒绝回退不构成跨请求持久单调性、跨主机同步或抗篡改时钟证明；本测试验证的是指定消费检查点对越过有效期的拒绝，没有声称中断正在执行的数值 fit。

## 5. 同一 owner 借用内去重与耗时后复核

完整数据集重验证包含历史 prefix 回放。对同一数据集的多个 Memory policy shard 都各自重放，会放大成本。本次 `ReservedDecisionReplayViewV1` 在一次 `relation_set` 检查内，仅对**同一个实际 `LedgerWriter` 引用和同一个 receipt 引用**复用已经重建的 view；去重条件包括对象身份，没有使用全局 public-digest cache。

`read_reserved_dataset_records_with_authority_v1` 返回借用的 canonical records 与原始 Evaluator 签名生成的 opaque verified token。返回之前已经完成完整 owner projection、来源活性、witness 和 reservation binding 检查。Generator 每个 payload / signature 仍分别验证；只有同一不可变 trust 下、同一 principal 的相同 issued-at / expires-at 窗口才合并到轻量时间缓存。

历史回放、row decode 与密码学检查完成后，bridge 再读一次 host authority time，通过 `verify_windows_at` 重检 activated root / distribution、Evaluator token 和所有已认证 Generator 窗口。该重检不重新签名、不延长窗口，也不以公开 principal 字段重建认证证明。下一个 source / model / fit 边界会建立新的 owner view；本次去重不会把旧边界的当前性证明长期复用。[源码：view](../../codex-rs/hepta-agentd/src/reserved_terminal_source_binding.rs)、[源码：bridge](../../codex-rs/hepta-agentd/src/cell_head_reserved_memory_source.rs)。

规模边界仍然存在：单次原 owner 历史 prefix 回放的成本随历史增长，selected source 上限不等于历史长度上限。当前有界 source / relation / payload 检查与 Memory elapsed budget 继续生效。本轮没有测出生产规模吞吐曲线；那个默认忽略的 host-growth benchmark 也没有被计为已通过性能验证。

Elapsed budget 在检查点执行，不抢占正在运行的同步历史回放、密码学验证或 fit；这些工作期间仍持有原 Memory owner 锁。已完成的 callback 结果与 source postcheck 分别保留，后置失败不等于工作未发生，也不意味着参数已经回滚。

## 6. 旧 profile 拒绝与混合数据语义

Ledger 的 reserved dataset projection 支持完整、确定的 V2 / V3 混合来源；新的 Agentd reserved Replay relation profile **要求其中所有 Decision 都是 V3**。混合 V2 Decision 会被显式拒绝，后续若支持混合 Replay，需为各 profile 定义完整 source relation，不能隐式跳过部分行。

旧 V1 Decision Replay relation 对 V3 Decision 和 tag12 outcome 保持显式拒绝。旧 terminal Bellman profile 也拒绝 reservation、V3 Decision 和 tag12 outcome。此前旧 Bellman loop 的未知事件分支会跳过这些事实，从而可能对混合数据仅训练 V2 部分，却继续携带完整 dataset identity；本次 guard 关闭该部分消费路径。[源码：旧 relation](../../codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs)、[源码：旧 terminal profile](../../codex-rs/hepta-bellman-operator/src/owner_terminal.rs)。

专用回归同时保留纯 V2 的正向 freeze / fit，拒绝真实的 7-source 混合 reserved dataset，并逐一拒绝只保留 reservation、V3 Decision 或 tag12 outcome 中一个的自洽 partial envelope，最后检查 owner snapshot / witness 没有改变。该回归位于 Agentd 测试目标，native 执行已通过。[测试](../../codex-rs/hepta-agentd/tests/reserved_legacy_terminal.rs)。

## 7. 验证覆盖与原生证据

| 测试源码 / 范围 | 关键检查 | 当前结果归属 |
| --- | --- | --- |
| `reserved_outcome_writer_tests.rs` | 原始非最新祖先、旧 signature domain 拒绝、重新签名的错误身份、correction / withdrawal、冷恢复与 idempotent replay、嵌套 codec 拒绝 | Ledger + Bellman 的已执行集合中 |
| `reserved_dataset_tests.rs` | 混合完整投影、重哈希 omission / head / cut / policy 伪造、无关 append、correction / withdrawal、Evaluator 角色 / expiry / revocation、witness lag | Ledger + Bellman 的已执行集合中 |
| `trust_lifetime_tests.rs` / `trust_lifetime_writer_tests.rs` | fresh signature 越过 distribution expiry、scheduled root revocation、opaque token 原始窗口、实际 writer 无写入拒绝 | Ledger + Bellman 的已执行集合中 |
| `reserved_decision_memory_replay.rs` | 原始 ancestry → live Memory → ModelUpdate → actual fit；冷 journal / 再次 admission；完整 row / policy / workspace / controller / ancestor 替换；旧签名域；source renewal / outcome correction；消费期间到期 | **已实际通过** |
| `reserved_legacy_terminal.rs` | 纯 V2 正向、混合与三个 partial reserved source 负向、无 owner mutation | **已实际通过** |

这里的测试函数数量、循环中的攻击变体数量与 native runner 的 passed 数不是同一计量单位。最终通过数以封存 runner 日志为准。

第一份隔离 native 编译候选曾因 Agentd 测试导入未声明的 `pretty_assertions` 而退出 `101`。修正使用该 crate 已有的标准 `assert_eq!`，没有增加依赖或改写锁文件。该失败候选与完整失败日志已保留在归档的 `source-packet.json.gz`、`gate-check-v1/`；通过结果属于后续确切源码候选。

执行环境为隔离的 Linux x86_64 源码、Rust 1.96.0、两个 build jobs、offline/locked 依赖；借用既有编译 cache 时持有原 cache owner 的排他锁。缓存不是旧源码资格的替代。原始命令与文件哈希见每个 gate 的 `started.json` / `result.json`，完整 stdout/stderr 同时保留。[run_native.py](run_native.py) 与 [seal_native.py](seal_native.py) 保存实际执行和封存逻辑；[verify_evidence.py](verify_evidence.py) 可离线核验归档、日志、源码以及受测后差异。

实际测试命令在 `codex-rs` 执行：

```sh
just test -p codex-hepta-learning-ledger -p codex-hepta-bellman-operator --locked --offline --test-threads 2 --retries 0
just test -p codex-hepta-agentd --test decision_replay_binding --test cell_head_memory_source_owner --test reserved_decision_memory_replay --test reserved_legacy_terminal --test terminal_cell_owner --locked --offline --test-threads 2 --retries 0
just fix -p codex-hepta-learning-ledger -p codex-hepta-bellman-operator -p codex-hepta-agentd --locked --offline
just fmt --base HEAD
```

默认跳过的第二项是 `terminal_cell_owner::durable_owner_history_and_concurrent_training_profile`。两项忽略测试都属于既有显式性能 profile；本报告不将它们算作通过，也不将选定包/targets 的测试扩大为全 workspace 或跨平台 CI。最终 fix 的三处无关修改已恢复至原 HEAD，原内容与恢复记录保留在 `clippy-unrelated-restoration.json`。恢复脚本随后因发现候选测试仍有 clone 差异而触发人工审阅 guard；这是保留差异后进行核对的停止点，不是一个被隐藏的 native 测试失败。最终封存单独确认差异仅为上述一行。

## 8. 尚未由本次资格覆盖的目标

1. **真实 worker 完成与轨迹提取。** 本轮 fixture 中的输入、trace / envelope digest、数值特征和训练目标由测试构造。原始 worker / capture bridge 的完成、实际 provider 调用、输出质量与 typed-row 提取正确性仍需独立原生路径证据。
2. **远端可独立验证的 Observer 原始证据。** Durable authenticated Decision / outcome 保存 `authentication_digest`，没有保存完整原 Observer 签名字节。写入时的认证由原 owner / witness 保护；只导出 tag12 无法让远端 Byzantine verifier 复原该签名。PoUW 导出仍需原始签名与 capture / execution proofs，或明确声明并评估 owner-attestation 信任。
3. **V3 credit 与 unlearning 的完整下游路径。** 本次没有新增 V3 credit 分配、奖励结算、全链路撤回、物理删除或模型遗忘证明。当前撤回/更正检查使旧来源在后续读取和训练准入中失效；本次新增路径不会自动从已累积统计量中扣除该来源，也不会重算、删除或回退此前已持久化的候选参数。已学习参数的 unlearning 需要另外验证 dataset→statistics→artifact 依赖、撤回传播与数值重算或可证明 downdate。
4. **Agentd 混合 V2 / V3 Replay。** Ledger 能冻结混合完整数据，当前 Agentd reserved profile 仍拒绝其中的 V2 Decision；这一拒绝是实现边界。
5. **真实效用与独立多用户学习增益。** 多个 fixture owner、显式独立角色和签名正确性不自动建立独立经济主体、抗串谋性或外部任务增益。本轮没有给出外部 held-out 用户收益、反投毒、反复制 / 重放获利或 useful-work 定价结果。
6. **模型训练和 Circuit 涌现结论。** 这里复用原有 Cell learner 的实际 fit，解决来源和权限接线；本轮没有新的 BP 对照训练收益、全模型权重编辑优势、学习得到的 Circuit topology、组织结构或综合多模型能力的 foundation model 实证。
7. **生产规模与部署。** 同一检查内的去重降低重复验证，尚未证明大规模并发吞吐。生成的候选保持 `DENY_ALL`，选择、部署和效果执行需要各自既有 authority 路径。
8. **生产签发与 daemon 接线。** 新 API 的调用当前由集成测试驱动；实际 SourceSet ModelUpdate owner、受保护 frontier、精确 Memory policy 签发、原始 attempt journal 路由，以及 daemon/worker 请求入口仍需生产组合。既有其他操作的 authority 不能自动提升为这个训练操作的授权。人工 typed rows 也不能替代真实轨迹到目标/特征的版本化提取规则。

本次资格证明了准确的原始 V3 ancestry、真实 Memory 内容和原有 ModelUpdate 训练 owner 在同一组合 API 中对齐，并在相应边界拒绝不满足来源、身份、时间和 profile 的消费。其通过范围由首表中的受测源码和证据精确限定。

实际 daemon / worker 的七个剩余接口和全树调用检索见 [RUNTIME_INGRESS.zh-CN.md](RUNTIME_INGRESS.zh-CN.md)。该审计固定原发布 tree，后续报告提交不改变受测 Rust。
