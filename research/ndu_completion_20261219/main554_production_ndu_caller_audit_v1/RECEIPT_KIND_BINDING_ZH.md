# 第五绑定审计：先确定收据类型，再核等值

固定仓库与版本：TrillionniumFoundation/hepta-private-ci @ 554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1。
SOURCE_ONLY；本次没有候选、Rust、H、CI、模型、签名实验或普通 ref 修改。原四项 owner 身份绑定候选 090141bb04f3d45867300d3ab6dec351013e180a 保持原字。本文件没有新增“第五项已修复”声明。

## 1. 直接回答

**目前不能证明 qualification.candidate_artifact_receipt_digest 按旧生产合同应等于 self.materialization.receipt_digest。也不能反向断言它一定是某个 CellParameterBundle 或 generic role receipt。** 已读固定源码将它定义成外部 qualification owner 提供的裸 Digest32，缺少 receipt kind、typed body 与外部生产者到该字段的转换合同。[R08 全文；R09 全文]

存在一个已经实现且语义明确的 generic role harness：它的 artifact_receipt_digest 是 RoleQualificationArtifactReceiptV1::content_digest。这个类型和输出 RoleQualificationReceiptV1 都不同于 PlasticityCandidateQualificationReceiptV1。不能把该 harness 当成 Plasticity 字段的已证生产者，也不能把这两种收据按名字视为同一种。[S41:35–100,303–380；S42:73–147,202–270]

因此，应补的是明确的 typed producer/consumer 桥接，不是在旧入口上无声添加跨 domain 等式。

## 2. 实际生产者和消费者逐项对照

| 原件与位置 | 源码明确做了什么 | 本次能够判定的语义 |
|---|---|---|
| R08 plasticity_receipt.rs:1–36 | 外部 owner supplied 数据类型；field21 为 Digest32 | 没有 kind、constructor 或 materialization 域声明 |
| R09 plasticity_receipt_verification.rs:32–86 | 重算 qualification digest、核代次、旧 snapshot 与 rollback、DENY_ALL | 69 行将原摘要纳入编码；不解引用、不认证 evaluator、不做物化收据等值 |
| R02 plasticity_owner.rs:403–428 | 真实消费 qualification；核 candidate/snapshot/evaluator，并在415行要求该字段非零 | 原字段不是当前 materialization 的已验证引用 |
| S42 role_qualification.rs:76–108 | 调 owner.reload_artifact/step/fault 后生成 RoleQualificationReceiptV1 | 96 行明确用 components.artifact.content_digest |
| S42:114–147 | 带 typed independent evaluator 的并行资格入口 | 135 行仍用同一 artifact content digest；不是 Plasticity receipt 构造器 |
| S41 qualification_records.rs:35–100 | RoleQualificationArtifactReceiptV1 与 digest 定义 | 包含 cell/gen/role/definition、artifact、CAS/registry/state/reload、origin |
| R04 plasticity_owner_receipts.rs:3–73 | PlasticityCandidateMaterializationReceiptV1 与 content_digest/validate | 绑定 operation、candidate、真实 predecessor、registry heads、manifest/artifact/write、size/phase |
| S44 cell_parameter_bundle.rs:314–324 | CellParameterBundleReceiptV1 | 有 bundle/head/sequence/operation 等；没有一个名为 receipt_digest 的字段 |
| S43 cell_role_split_admission.rs:29–47 | 旧 split admission 也有裸 candidate_artifact_receipt_digest | 声明来自外部 owner；显式不声称 durable publication，仍不能确定具体 receipt kind |

generic role 的 artifact 域精确为 hepta.cell-role.qualification.artifact-receipt.v1；materialization 使用其 owner schema 和完全不同的字段序列。哈希同为 Digest32 不是跨域语义可互换的证据。这里仅审既有编码和类型正确性，没有分析或尝试破解哈希。

## 3. 测试不能替代旧生产合同

固定 main554 的 R03:108–130 是 forged qualification 拒绝 fixture；116行采用 digest("artifact-receipt")，本身不能证明这个任意值曾被合法接纳。新四绑定候选的 after/plasticity_owner_tests.rs:389–413 将它填为 owner.materialization().receipt_digest；这是新正例的明确选择，而不是发现了旧实现的生产者合同。

本包附支持原文 support/owner-v2/after/plasticity_owner_tests.rs，其来源仅是原 090141… packet，不冒称 main554 已包含它。原测试和四项修复不改，不执行。

## 4. 最窄可实施方案：显式 materialization-bound 后继入口

可以先只支持一个明确 receipt kind，不做自动猜测或跨类型兼容。建议在 hepta-learning-artifacts 的 PlasticityCandidateOwnerV1 增加一个名字清楚的后继入口，例如 retain_evaluated_materialization_bound_v2；它保留现有参数 registry、qualification、decision，并在 doc/API schema 中明确 qualification 字段在此入口必须指向当前 owner 的 MaterializationReceipt。

这是拟议 API 名，不是现有已实现符号。实现位置精确位于现有 retain_evaluated → validate_evaluation_binding 之间；旧 retain_evaluated 语义和原四绑定候选保持不变。新的检查应在任何 phase/registry/file mutation 前完成：

1. 从 self 的已存 materialization 取完整 typed receipt；要求存在、validate 成功，并与 self 的 operation、manifest、candidate、实际 predecessor 和 current registry facts 一致。不能让调用者传来的任意同形结构替代 self 的当前事实。
2. 要求 qualification.candidate_artifact_receipt_digest 精确等于这一 receipt 的 receipt_digest。等式只在这个显式新 kind/入口成立，不改旧裸字段的隐含解释。
3. 继续调用原四绑定和原 metric/decision 验证，不从 candidate generation 减一捏造 predecessor，不把 qualification.cell_id == decision.cell_id 说成 manifest 的 cell 认证。
4. 只在上述全部返回后走原 retain_evaluated 的 disposition 路径；留存该原 materialization 的全文与 digest，不能只记录布尔 passed。
5. 原 independent evaluator/observer 的认证、真实 qualification observation 和 CURRENT 权限仍由原 owner 合同负责。这一新入口只能强化“引用本次实际物化”的绑定，不能令无认证的 qualification 自动成为实测或授权。

生产者也必须选择这个新模式：由具备真实 owner 访问的独立 qualification adapter 读取完整物化 receipt，再构造外部 qualification。仅把一个 public Digest32 字段置为相等不是生产者认证；新入口调用方应显式保留 adapter/owner 身份与原操作回执，未具备这些事实时不得自动切换旧调用点。

## 5. 如果上游确实给的是 role/reload 或 bundle 收据

应使用另一明确 typed bridge，而不是把上游 digest 重写为 materialization digest 后丢掉原件。

- Role/reload：保留完整 RoleQualificationArtifactReceiptV1 及原 role qualification；核其实际 cell definition、generation、artifact bytes，以及原 CAS/registry/state/reload 事实的独立来源，再核 qualification 中摘要等于该 typed receipt 的 content_digest。CAS receipt、registry receipt 与 registry head/write receipt 的关系必须按各自生产合同建立，不能只因名字相似就直接等值。
- Parameter bundle：保留 CellParameterBundleReceiptV1、其实际 owner 的 snapshot/reopen/head 和组件 payload CAS；明确一个新版本的编码及引用语义。既有 bundle receipt 没有统一 receipt_digest，不能捏造一个字段填入旧 qualification。
- 未指定 kind 的外部 V1 摘要：保持 unclassified；不能以相同字节长度、非零或能重算 qualification hash 取得物理证明。

S41:15–17 还明确 TargetHostMeasurement 只是 origin 标签，独立 verifier 仍必须认证对应原收据；typed 结构自洽也不消除这条义务。

## 6. 有辨别力的后继回归设计，全部 UNRUN

A. 当前真实 materialization + 正确独立 qualification，在新明确入口保留原成功 disposition，registry/CAS/CURRENT 行为不扩大。
B. 同 candidate payload，但另一 operation/registry lineage 的完整物化 receipt：qualification 自洽仍须因不是 self 当前 receipt 被拒绝；拒绝前 owner phase、registry head、CAS 文件身份均不变。
C. 新 materialization 已替换或原 owner/head stale，而 qualification 仍引用旧 receipt：拒绝，不沿用旧 bytes 相同来通过。
D. 完整 generic role artifact receipt 的合法 content_digest 与 materialization receipt 混用：kind/入口不符拒绝，完整原 role 证据保留。
E. 无 materialization 的 Proposed 状态、缺 typed body、未知 kind：在 mutation 前拒绝；不能为了通过先创建文件。
F. 正确 materialization digest 但四项原 identity 任一错误、metric decision 不通过或 evaluator 非独立：原错误仍生效。
G. 原 predecessor generation 不是 candidate−1：仍读取实际 predecessor，不因这个新绑定改变代次语义。
H. 原 materialization 已持久写 payload，但 registry/CURRENT 发布未完成：准确报告该事实；不得因新绑定/retain 成功标成 activated。

这些测试应使用真实临时 registry/CAS owner 和原正常门；本包没有运行或宣称任何一个通过。

## 7. 检索范围和保留事项

完整固定原件、pin 与实际审读范围见 SOURCE_SCOPE.csv。默认 Git 搜索曾返回后继 7516ab…；这些原响应只作路径发现，空结果不构成固定 main554 全树没有任何外部 producer 的证明。本结论以已读公开类型合同、完整 verifier、实际 owner 消费者与真实 generic role producer 的类型区别为依据。

在生产者明确选择 receipt kind 之前，不提交盲等值第五修复。原四绑定继续其独立正常 Rust 验证路径；本包不更改其范围，也不把 qualification/decision 的 cell 一致当成 manifest 认证。
