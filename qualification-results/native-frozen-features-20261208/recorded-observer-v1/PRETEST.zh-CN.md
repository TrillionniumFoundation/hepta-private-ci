# 原 Observer 事实时窗与当前来源资格（PRETEST）

`VerifiedRecordedObserverV1` 是新增独立 opaque 类型，没有向现有 `VerifiedLearningEvidenceV1` 的转换。新 readout Dataset 将使用它：完整原签名/payload 在其原 issued_at 核验，签名字节不修改；然后同一个实际当前 verifier 核原/current root/distribution 时窗、完整 trust digest、principal/role/controller/key/scope/epoch、当前 credential 有效期和 scheduled revocation。旧 `verify` 和 `revalidate_current` 继续要求当前时刻位于原签名 TTL，所有旧 new-effect/admission 调用语义不变。

新类型只证明原 Observer 签名事实在当时有效且当前同 trust 的身份仍允许被读取。它本身不证明事件已执行/入账，也不授训练权限。具体新 Dataset 消费方还必须 exact 原 acknowledged Decision/Outcome、真实当前 Dataset correction/revocation cut、原 Memory/source/current-cut 与 Replay/ModelUpdate 分别通过。trust 轮换/撤销不回退旧 verifier，也不重签原事件。

本阶段没有运行测试。新增专门的人工时点密码合同测试覆盖：原 TTL 过期仍拒当前 verify；新 recorded 型保留原 bytes；未来 scheduled signer 撤回、root 撤回/过期、credential 过期、role/trust 改换、未来读取、改 issued_at 或 payload 均拒绝。它没有修改任何运行 protected clock。只改 learning-ledger 的小范围实现；下一门应先 `just test -p codex-hepta-learning-ledger --retries 0`，通过再 fix/fmt。本类型目前没有替换旧 source join，后续只接新 readout Dataset。
