# GOV-02：原始执行回执与历史开发文稿的分类边界

日期：2026-12-29。范围：文档治理规则、保存的 JSON、实际消费者与冻结清单的只读诊断；本次唯一写入是本诊断文件。

首次诊断读取的 HEAD 为 `4da9b93f48fae5ded3c5ff7b4f44aa4b63fca3a5`。本文件在恢复后的根仓库 HEAD `c45529d036ed800051288011535f3da3fa7ae3e2` 上成文，并重新读取引用规则、复核下列原始字节摘要。这两个值是读取时的源码观察，不是包含本文件的新提交身份，也不是执行资格证明。

## 1. 结论与尚未闭合的门

**已核验证据支持把 GOV-02 诊断为 legacy 路径规则对原始机器执行回执的语义误分类；不能仅凭这一命名命中，认定研究结果重新引入了历史开发计划或治理 status 文稿。** 对象是一个明确 job 的保存终态，具有实际字段消费者和冻结清单，而不是另一份当前开发状态权威。

**现行机器规则的拒绝同时是真实的。** 目标不在 `canonicalPaths`，其名称命中 `versioned-development-plan`。本诊断不构成规则豁免、gate 通过、当前候选资格或发布证明。未修改分类器或布局，也未重跑完整 gate，因此 GOV-02 尚未闭合。[S1][S2][S3]

需要修正此前“只剩迁移一条路”的假设：可以先按原规范的对象边界修复通用分类语义，并保留现有证据字节与路径；若治理规则最终明确要求连这类原始回执的文件名也无条件禁止，则仍可采用保留旧证据身份的版本化迁移。两条路径都需正常评审和针对性验证，不能只为获得绿灯增加单路径白名单。

## 2. 当前命中的精确规则

目标路径为：

```text
research/hcsn_continuation_20261228/editing/results/pocket4_v1/QUALIFICATION_STATUS.json
```

`DOCUMENT_SYSTEM.json` 的 `versioned-development-plan` 规则为：[S2]

```regex
(^|/)[^/]*(?:DEVELOPMENT_PLAN|MASTER_PLAN|IMPLEMENTATION_PLAN|UPGRADE_PLAN|ROADMAP|CURRENT_TRUTH|GAP_LEDGER|QUALIFICATION_STATUS)(?:_[^/]*)?\.(?:md|json|ya?ml)$
```

`scripts/hepta-docs.py::verify_legacy()` 对非 canonical 路径使用大小写不敏感的正则匹配；此步骤不读取对象内容，也不依据 `preservePolicy` 判断对象类别。该规则没有限定文档目录，也不要求文件名真的携带版本号。`inventory()` 独立重复了同一命名判定。因此，通用分类修复必须同时保持这两个入口的一致性。[S3]

实际对照如下。两个 JSON 的顶层字段集合完全相同，但名称不同导致路径分类不同：[S4][S5]

| 对象 | 实际内容类别 | canonical | 命中的禁止路径规则 |
|---|---|---|---|
| `QUALIFICATION_STATUS.json` | 原生 job 的保存终态回执 | 否 | `versioned-development-plan` |
| `PACKAGING_STATUS.json` | 原生 job 的保存终态回执 | 否 | 无 |

这项对照证明当前判定使用命名词表；它本身不是另一种命名的自动合规证明。

### 恢复后补齐的引用规则核查

此前环境离线导致未读完的 `forbiddenLegacyReferenceRules` 已补读。该数组只有 `legacy-tree-reference` 和 `legacy-live-shell-reference` 两项，分别针对退役文档树和旧 live-shell 文档引用。按当前规则使用 `re.I` 匹配上述完整目标逻辑路径，结果为空。[S2]

因此，**保留这个目标逻辑路径字符串本身，不会触发当前这两条禁止引用规则**。这解除的是一个具体的迁移阻碍疑点，不等于整个新迁移文件或新布局已经通过全部治理验证。为避免诊断文稿自身引入被禁止的旧引用，本文件只记录规则 ID；原正则可在其唯一允许的 registry 来源中核查。

## 3. 原始对象及冻结身份

### 3.1 非敏感的执行回执内容

目标 JSON 保存以下字段；与相邻 `QUALIFICATION_JOB.json` 的 `job.id` 一致，后者记录 host 为 `pocket4`、`launch.ok=true`。[S4][S6]

```json
{
  "job_id": "1a2bea96b12-49c7-d531",
  "state": "succeeded",
  "exit_code": 0,
  "output_complete": true,
  "output_durable": true,
  "terminal_publication_confirmed": true
}
```

原对象还保存观测时间、日志长度、同步、截断、错误及超时等字段。它没有路线图、当前主线指针、开发阶段计划或全局 readiness 宣言。本报告省略无关字段，不重写原 JSON，也不公布 nonce、凭据或个人主目录。

原生 DTO 的结构、配对 job、消费者及摘要绑定支持“保存的执行证据”这一分类；摘要一致性并不独立认证任务真实性，也不把历史执行结果变成当前候选的资格。

### 3.2 已复核的字节身份

下表路径均相对于仓库根目录；恢复后重新读取所得长度和 SHA-256 与首次诊断一致。

| 对象路径 | 字节数 | SHA-256 |
|---|---:|---|
| `research/hcsn_continuation_20261228/editing/results/pocket4_v1/QUALIFICATION_STATUS.json` | 732 | `341dab5a675954d781987cc0b559a0bf7fdef1184a4ea801dfef487a98337a99` |
| `research/hcsn_continuation_20261228/editing/PUBLICATION_MANIFEST.json` | 65772 | `08fe5268eb3a909a6aa6d03e646eabb8612a34fdcc98f1e6144de15ab03e91db` |
| `tools/hcsn/editing_continuation_20261228/verify_collection.py` | 7467 | `07200282ce358235f79161d78caf7ae22fc73d2f23031545543407c18e2e18f2` |
| `research/hcsn_continuation_20261228/editing/native_bridge/verify_native_collection.py` | 7431 | `5ada816628c25115fa228ca8f46c38a448b3bdb5239210c387bad04da07f5801` |
| `research/hcsn_continuation_20261228/editing/results/pocket4_v1/evidence_0p1b.zip` | 2070636 | `25d414b09849be93d70095cdbd250622b50f226ab75549aa85e15f999f87e880` |
| `research/hcsn_continuation_20261228/editing/results/pocket4_v1/PACKAGING_STATUS.json` | 730 | `dca1edb9fe32738b631a7ac7394916d3cc80051403a703898110c6ff58238c12` |
| `tools/hcsn/editing_continuation_20261228/native_bridge/PROTOCOL.json` | 4686 | `898e2b2536e719e4206ba68a8508e509175b7983da6fcf681ceae5733c5b6c85` |

原 editing publication 的 schema 是 `hepta.hcsn.editing-continuation.publication.v1`，含 290 项、合计 5742229 字节；其中目标条目的原路径、732 字节及摘要与实际文件一致。Native bridge publication 的 schema 是 `hepta.hcsn.native-event-publication.v1`，含 82 项、合计 2785855 字节，并登记上述旧 manifest 摘要作为 `prior_publication_manifest_sha256`。[S7][S10]

两份 publication 的 `baseline_commit` 均为 `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`。该字段是它们自述的基线；不能未经核查便将它当成完整证据快照的存储提交或当前执行源码身份。

### 3.3 实际消费和固定关系

| 层次 | 已读实现与边界 |
|---|---|
| 原 collection verifier | `verify_collection.py::verify()` 按固定路径读取目标，检查 `state == succeeded`、`exit_code == 0`、`output_complete` 和 `output_durable`，并将 `job_id` 放入结果。它还检查 ZIP、分块、原始日志、源码及保存的数组。[S8] |
| 原 publication | 固定 290 个条目的原路径、长度及摘要，包括目标 JSON 和原 verifier。[S7] |
| Native bridge collection verifier | `verify_native_collection.py::verify()` 固定整份旧 manifest 的上述 SHA-256，再逐项检查其 290 个原路径上的长度和摘要。[S9] |
| Native bridge publication | 登记旧 manifest 摘要，并固定 native collection verifier 自身的字节身份。[S10] |

必须精确区分位置：**整份旧 manifest 的硬 pin 在 research 目录的 `verify_native_collection.py`，不在 `tools/.../native_bridge/PROTOCOL.json`。** 后者的 `frozen_inputs` 固定 ZIP、数组及 checkpoint 等输入；`produce.py` 还调用原 collection verifier，所以原路径消费依然真实存在。[S9][S11][S12]

原 collection verifier 没有自行核对目标相对于 publication manifest 的摘要，也没有在该函数内比较 `QUALIFICATION_JOB.json` 的 job ID；摘要清单和本次配对检查是另外的证据，不能归功于该函数。目标 JSON 也不在已有 61 文件 ZIP 的成员清单中；仅保留该 ZIP 不足以保留这份外层回执。[S8][S13]

已有 `COLLECTION_VERIFICATION.json` 是保存的历史验证记录，其中记录的 `native_job_id` 与上述 job 相同，`verifier_sha256` 与原 verifier 身份一致。本次未重新执行它，不将其中的历史 `passed` 当成本次 gate 或当前候选通过。[S14]

## 4. 原规范的边界与审计判断

`DEVELOPMENT.md` 的 canonical document system / historical cleanup 章节禁止历史开发计划、状态快照、当前计划指针等历史文稿，同时明确保护 code-consumed APIs、schemas、policies、migrations、tests 和 implementation contracts。对应 registry 的 authority scope 是 `documentation_governance_cleanup_and_shape_source`，并声明：[S1][S2]

```text
implementationContractsPreserved = true
codeConsumedSchemasMigrationsPoliciesTestsPreserved = true
ordinaryProductDocsPreserved = true
deletedPathMustNotBeCodeConsumed = true
```

据此，本诊断将具体 job 的冻结观测与另一套当前开发状态权威区分：目标是前者。命名规则没有表达这一语义区别，因而有充分依据进行通用分类修复；这是一项规范与实现一致性的审计判断，不是现行 regex 已经包含的例外。

不能扩张为以下豁免：

- **有代码引用就一律合法。** 真正的历史计划即使被代码读取，仍可能需要迁移消费者；不能通过新增一个引用来合法化旧文稿。
- **有摘要就一律是受保护证据。** 摘要只能绑定字节；一个历史计划也可以被哈希。
- **整个研究目录都被允许。** 原文明确使用 Git history 和 immutable content-addressed external evidence 保存来源；这不自动豁免任意树内文件。
- **evidence 分支类别等于路径白名单。** 分支规范允许不可变证据及清单，并禁止将其静默转作实现基线；它没有覆盖所有树内命名规则。[S15]

原 143 项清理约束、已退役路径、真正的历史治理文稿及消费者安全要求应继续保留。现有清理实现本身也区分原路径身份与通用运行时文件名，而不是把历史树里的任意通用 basename 都变成全局禁词。[S2][S3]

## 5. 通用分类修复应满足什么条件

建议将命名命中与对象语义判断分开，且让 `verify_legacy()` 和 `inventory()` 共享同一判定。可审查的组合依据是：

1. 内容符合已知执行回执契约，描述明确 job、事件或观测时点；不是当前计划、路线图或另设的治理权威。
2. 存在真实的生产与消费关系，消费者实际解释字段；仅有文本引用不够。
3. 原字节由冻结清单绑定，并能与相应 job、日志或其他原证据关联；不能只依赖自称 evidence 的标签。
4. 不混入可编辑的当前计划或全局状态汇总；缺少可靠分类依据时，不自动进入受保护类别。
5. 原明确退役路径和实际历史文稿的限制继续生效。

**分类和执行成功应分开。** 失败、超时或输出不完整的回执同样可能是原始机器证据；它们是否足以支持某项资格，另由证据完整性与资格检查决定。不能只豁免成功回执，也不能为迎合分类而修改原 JSON、追加字段或重序列化。

此方案不是在 `canonicalPaths` 中加入目标，不是放行整个研究目录，也不是简单删除一个关键词。需要审查对象类别、既有契约及双入口行为，再以回归覆盖证明没有放过真正的历史文稿。

### 已有测试与缺口

已读的 `scripts/test_hepta_document_inventory.py` 有 8 个测试，调用的是 `verify_document_inventory()`，覆盖注册扩展、必需项、列表形状、重复、缺失、非规范路径、symlink 逃逸及实际 registry。它们不覆盖原始回执与历史开发文稿的分类。[S16]

`hepta-docs.py self-test` 的 `deleted_json_basename_boundary` 只检查旧 JSON 引用的词法边界。CI 已接入 self-test、`test_hepta_*.py` discovery、`inventory-legacy` 及文档验证；这些接线本身不补足缺失的语义用例。[S3][S17]

未来修复所需的回归至少包括：相同回执的名称变化不改变对象类别；成功与失败回执同类；历史计划即使包装成 JSON、附摘要或添加引用仍拒绝；原退役路径约束不被绕过；两种入口的分类一致。这里仅列出未实现的验收需求，没有新增或运行测试。

## 6. 若坚持字面文件名禁令：保持原证据身份的最小迁移

改名不改变 JSON 内容摘要；改变的是路径身份和读取方式。真正不可采用的是覆盖旧清单、改旧 pin，再把新布局称作同一份旧资格记录。

| 身份维度 | 必须保留 | 新布局中允许新建 |
|---|---|---|
| 原回执 | 732 字节、原 SHA-256、原 job 身份 | 中性命名或按摘要寻址的物理存储位置 |
| 旧 publication | 原始 manifest 字节、原摘要、原逻辑路径及全部条目 | 指向它的版本化解析映射或新 manifest |
| 原 verifier 与记录 | 原源码字节、原验证结果、各自版本身份 | 明确区分版本的新读取入口与迁移核验结果 |
| 当前资格 | 不继承旧候选的通过结论 | 对当前候选另行取得所需证据 |

最小技术步骤如下；本次未实施：

1. **固定旧证据闭包。** 在可寻址 Git 对象或不可变外部证据中保留原回执、旧 publication、旧 verifier、相关源码及 native bridge 依赖。应固定真正包含所需字节的对象或快照，不能仅凭 `baseline_commit` 字段假定完整旧树已经存在。
2. **改变物理位置而保留逻辑身份。** 新映射绑定旧 manifest 摘要、旧逻辑路径、新位置、长度和原内容摘要；旧 manifest 本身不改。恢复后的检查已确认该目标逻辑路径字符串不触发当前两条禁止引用规则。
3. **提供明确的新版本读取边界。** 两个旧 verifier 都根据自身位置推导根目录并读取原路径，不能假装原函数已经支持新布局。可用显式 evidence root / 解析层，或在活动源码树之外按原布局物化被固定的旧证据与源码，再调用原 verifier。当前消费者必须明确选择版本，不将新布局或当前源码冒充旧快照。
4. **另存迁移验证结果。** 核对旧逻辑条目仍解析到同一批字节和源码身份；涉及 native bridge 时继续保留其固定关系。新结果仅证明保存字节及解析关系，不覆盖旧执行回执，也不继承或升级旧资格。

这条路线可以只检查保存的字节、清单与解析关系，不需要重跑模型、训练或重新制造原 job。它比通用分类修复涉及更多消费者和布局工作，因此不应在尚未判定真实对象类别前，被当成唯一方案。

## 7. 完成范围与剩余事项

本诊断已完成原规则、原始对象、冻结身份、实际消费链、现有测试覆盖及条件性迁移路径的核对。恢复后补齐了此前被离线阻断的引用规则检查，且原始摘要未变化。

本次只新增本文件；未修改脚本、规则、manifest、原回执、README、BLOCKERS 或其他仓库，也未启动 collector、完整 gate、测试、模型或云资源。本诊断不含完整个人主目录、凭据或 nonce。

**剩余事项是选择并评审通用分类修复或版本化迁移，然后验证所选方案。当前没有实现或 gate 通过证据，GOV-02 仍保持未闭合。**

## 来源

- [S1 — 全局开发规范：canonical document system 与 historical cleanup][S1]
- [S2 — 文档系统 registry：路径规则、引用规则、preservePolicy 与原清理身份][S2]
- [S3 — 文档 verifier：verify_legacy、inventory、verify_cleanup_base 与 self-test][S3]
- [S4 — 原始 qualification 状态回执][S4]
- [S5 — 同型 packaging 状态回执][S5]
- [S6 — 对应 qualification job 启动记录][S6]
- [S7 — 原 editing publication manifest][S7]
- [S8 — 原 collection verifier][S8]
- [S9 — Native bridge collection verifier][S9]
- [S10 — Native bridge publication manifest][S10]
- [S11 — Native bridge protocol][S11]
- [S12 — Native bridge producer][S12]
- [S13 — 原 ZIP evidence index][S13]
- [S14 — 保存的原 collection verification 结果][S14]
- [S15 — 源码基线与分支类别规范][S15]
- [S16 — Canonical document inventory 现有测试][S16]
- [S17 — 开发文档 CI 接线][S17]

[S1]: ../../../docs/DEVELOPMENT.md
[S2]: ../../../docs/governance/DOCUMENT_SYSTEM.json
[S3]: ../../../scripts/hepta-docs.py
[S4]: ../../../research/hcsn_continuation_20261228/editing/results/pocket4_v1/QUALIFICATION_STATUS.json
[S5]: ../../../research/hcsn_continuation_20261228/editing/results/pocket4_v1/PACKAGING_STATUS.json
[S6]: ../../../research/hcsn_continuation_20261228/editing/results/pocket4_v1/QUALIFICATION_JOB.json
[S7]: ../../../research/hcsn_continuation_20261228/editing/PUBLICATION_MANIFEST.json
[S8]: ../../../tools/hcsn/editing_continuation_20261228/verify_collection.py
[S9]: ../../../research/hcsn_continuation_20261228/editing/native_bridge/verify_native_collection.py
[S10]: ../../../research/hcsn_continuation_20261228/editing/native_bridge/PUBLICATION_MANIFEST.json
[S11]: ../../../tools/hcsn/editing_continuation_20261228/native_bridge/PROTOCOL.json
[S12]: ../../../tools/hcsn/editing_continuation_20261228/native_bridge/produce.py
[S13]: ../../../research/hcsn_continuation_20261228/editing/results/pocket4_v1/EVIDENCE_INDEX.json
[S14]: ../../../research/hcsn_continuation_20261228/editing/results/COLLECTION_VERIFICATION.json
[S15]: ../../../docs/readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md
[S16]: ../../../scripts/test_hepta_document_inventory.py
[S17]: ../../../.github/workflows/hepta-development-docs.yml
