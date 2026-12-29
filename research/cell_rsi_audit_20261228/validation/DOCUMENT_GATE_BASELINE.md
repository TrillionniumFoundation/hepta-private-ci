# 文档 gate 的冻结主线基线冲突

研究日期：2026-12-28（America/New_York）。状态：**未闭合；文档 gate 仍失败**。机器可读来源与执行细节见 [DOCUMENT_GATE_BASELINE.json](DOCUMENT_GATE_BASELINE.json)。本记录不赋予执行、采用或发布权限。

## 结论与独立性

冻结主线 `6f9c1d5adba582098378573a56cee66a112c15ec` 已同时包含禁止的文件路径、明确禁止该路径的 canonical 规则，以及依赖原路径和原字节的研究证据链。新加入的 readiness Rust 修复没有产生这个冲突，也没有修改其规则、验证器或历史证据。Rust 测试通过不能替代文档 gate 通过；本记录没有重新运行 Rust。

唯一命中是 `research/hcsn_continuation_20261228/editing/results/pocket4_v1/QUALIFICATION_STATUS.json`。它有 732 bytes，SHA-256 为 `341dab5a675954d781987cc0b559a0bf7fdef1184a4ea801dfef487a98337a99`。内容是 H process 完成状态，包含退出码、输出完整性与持久性字段；没有开发计划内容。类型识别只说明其结构，既不认证执行真伪，也不授权豁免命名规则。

## 可复核的失败

从冻结 commit 读取 `DOCUMENT_SYSTEM.json`，用 `git ls-tree -r --name-only -z` 读取其 22,563 条 tracked paths，再调用与冻结版本逐字节相同的 `verify_legacy`，在首个 forbidden-path 断言得到如下失败。此步骤是冻结输入上的精确规则复现，**不是声称重新运行了整个历史 checkout 的全部 gate**。

```text
FAIL_HEPTA_DEVELOPMENT_DOCS_V8: legacy paths [('research/hcsn_continuation_20261228/editing/results/pocket4_v1/QUALIFICATION_STATUS.json', 'versioned-development-plan')]
```

当前工作树实际运行 `python3 scripts/hepta-docs.py verify --profile development` 也以 exit 1 返回相同错误；完整 stdout/stderr 在 JSON 中。已有 `document_gate.log` 的身份亦已记录。因原始 main 的必要输入已直接触发相同失败，可确认这是主线既有的 gate blocker。

## 规则原意

`docs/DEVELOPMENT.md` 第 2 节、第 84 行要求使用稳定路径，并禁止历史计划、status snapshots 等，指定 Git history 与 immutable content-addressed **external** evidence 保留来源。`docs/governance/DOCUMENT_SYSTEM.json::forbiddenLegacyPathRules` 把 `QUALIFICATION_STATUS` 明确列入 `versioned-development-plan` 路径正则。

`scripts/hepta-docs.py::verify_legacy` 与 `inventory` 都按路径执行规则，唯一现有例外是已登记的 `canonicalPaths`。`preservePolicy` 保护代码消费的资料，但未规定受保护资料因此获得禁止命名的例外。`docs/evidence/INDEX.json::externalReceiptPolicy` 也没有 raw process receipt 的路径豁免。

因此，新增 shape/location 分类分支即使很严格，也会改变当前规则的实际适用范围。本次不做这种修改，不加 allowlist，也不修改 canonicalPaths 来取得通过。

## 291 条路径的来源链

旧发布 manifest 包含 290 个成员，连同 manifest 自身共 291 条路径。复核时 290 个成员的大小与 SHA-256 全部符合原 manifest，且下表中的文件与冻结 main 完全相同。

`research/hcsn_continuation_20261228/editing/native_bridge/verify_native_collection.py::verify` 在 `prior_manifest_identity` 固定旧 manifest 的摘要，在 `prior_published_files_unchanged` 校验所有成员。因此直接重命名 receipt、修改旧报告链接，或重新生成旧 manifest，都会改变已有来源链。旧 `RESULT_ZH.md` 第 21 行直接链接该 receipt。

| 原路径 | Bytes | SHA-256 |
| --- | ---: | --- |
| `docs/DEVELOPMENT.md` | 52624 | `3b137e599223536c5e3a3f51596711752e45d14460c6015a1866f8c7e5d40255` |
| `docs/governance/DOCUMENT_SYSTEM.json` | 25383 | `d32339d469ad1f544b4acbb5e883c4c46303298ea2be9a5328246c37bd526f25` |
| `docs/evidence/INDEX.json` | 5556 | `d88165411d8079170a817ece6c3c3df4c7d80844963d1f966ad71c7eb5d2e648` |
| `scripts/hepta-docs.py` | 78882 | `63adeefe7231e970b21b8d6a3014986fcb8cf16f1741f4a36b9dd4717196e33d` |
| `research/hcsn_continuation_20261228/editing/PUBLICATION_MANIFEST.json` | 65772 | `08fe5268eb3a909a6aa6d03e646eabb8612a34fdcc98f1e6144de15ab03e91db` |
| `research/hcsn_continuation_20261228/editing/RESULT_ZH.md` | 7781 | `de35d92ce42de8cc090d4b028ae2a5ed1bba495cbaea344aff5d784a136ef683` |
| `research/hcsn_continuation_20261228/editing/native_bridge/verify_native_collection.py` | 7431 | `5ada816628c25115fa228ca8f46c38a448b3bdb5239210c387bad04da07f5801` |
| `research/hcsn_continuation_20261228/editing/results/pocket4_v1/QUALIFICATION_STATUS.json` | 732 | `341dab5a675954d781987cc0b559a0bf7fdef1184a4ea801dfef487a98337a99` |

这些 291 条路径不是所有后续验证依赖的完整集合。合规迁移还须收集 native bridge 的来源和所有传递依赖，不能仅打包这个 receipt。

## 合规迁移方案，尚未执行

1. 冻结完整来源闭包，至少包含 290 个原成员、原 manifest、消费它们的 native bridge 验证器及其源/证据依赖。保留原路径、大小、hash、全部原字节和历史 Git 身份。
2. 生成确定性 archive，使用获授权的私有证据所有者保存到不可变、内容寻址的外部存储。独立读回后核验 archive 与每个原成员。只有本地压缩包、未核验上传或可变 URL 都不能算完成。
3. 更新**上层证据定位、物化和验证规范**，显式绑定冻结 commit、外部对象 digest、原 manifest digest 与成员身份。原始记录和公开投影要分开；来源认证与结构分类要分开。历史验证器原字节仍留在闭包里，不重写旧执行结论。
4. 当前消费者按新规范将已钉住的闭包物化到临时验证工作区；archive 内仍保留原 291 路径。外部读回与消费者验证成功后，才可退役当前受禁止路径上的副本，并更新当前引用。旧字节保留在 Git 和外部不可变对象中。
5. 对实际迁移候选运行原 forbidden-path 规则、新定位/物化验证、原成员身份核验及需要的 qualification gates。发布绑定该候选的新结果，并保留本基线失败记录。所有条件满足之前，blocker 保持未闭合。

本方案不要求放宽禁止路径规则；它要求把既有证据安置到规则规定的位置，并使上层消费者显式认识新的定位方式。尚未创建外部对象、修改消费者或取得任何迁移后的通过回执。
