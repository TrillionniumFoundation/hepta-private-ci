# A3 来源接纳边界

## 来源对象与顺序

with_admitted_scalar_credit_v1 接收真实 CellParameterBundleOwnerV1、真实 LearningArtifactOwnerService、保留的 ValidatedArtifactManifestV2，以及由真实 load_pinned_candidate 才能创建的 LoadedPinnedCandidate 所包装的 RevalidatingCandidate。不接收替代 bundle owner 的自造 trait，也不靠裸 base_bundle_digest 声明来源。

当前 bundle 从 owner.current() 取得，其记录先前已被原 owner 的 append/publish 检查并收存。共享借用使本次消费期间无法通过同一 Rust owner 修改它。其 scope/cell/generation 必须和请求 scope、保留 manifest 一致，类型须为 Policy，schema 须为本 profile 的 HEPTACH1 描述摘要。

保留的 V2 manifest 经当前 withdrawal_registry.admit_manifest(now) 重新核对时间与来源约束，完整规范值与摘要必须不变。bundle.head 的 artifact ID、bytes digest、V2 manifest digest、compatibility、size，以及 head component compatibility，都与该 manifest 比较。LoadedPinnedCandidate 的整个 stable registry manifest 与原产品 V2→stable projection 逐字段一致。

同一真实 service 读取 CURRENT，再调用 revalidate_current_registry_view(view, now)，随后用现有 RevalidatingCandidate.with_current_result 检查同一 storage binding、历史前缀、完整 pin 和当前 eligibility。CURRENT 获取失败时保留原 owner 错误，并通过现有 API 关闭原缓存。没有修改或研究签名算法，也没有自建验证规则替换产品流程。

## 实际 payload 解释

只在 revalidation 闭包内，实际 loaded bytes 才进入 A1 decode_head_v1。它核 payload pin、HEPTACH1 magic/version、长度/维度/参数范围、无尾随字节和 semantic digest，并通过原 CellHeadV1::new 构造产品对象。得到的 cell/generation 再与当前 bundle 比较。

A2 source_payload 和 source_pin 来自这同一份 loaded bytes；base_bundle_digest 来自这同一份 owner record。contract.model_digest 由 A2 与真实 head.head_digest 比较，它不是 payload digest。profile 和 dataset identity 继续使用原 A2 合同。本 head schema 是 A1 研究编码标识，不声称兼容 CellHeadArtifactV1 的另一种封装或已部署 inference reader。

## 三种 frontier 不混用

AdmittedHeadSourceReceiptV1 分别记录 bundle_owner_head（bundle owner CAS head）、registry_receipt（artifact binding/head/file/records/encoded_bytes）和 declared_cell_source_frontier（调用者提供、A3 不认证的 CellPartitionOwner frontier）。scope、V2 manifest digest、payload digest、semantic head digest、encoder digest、generation 也分开保留。receipt 只是信息记录，authority 永远 DENY_ALL，不是可复用接纳或激活凭证。

## 生命周期和持久化

闭包只允许有界、同步、本地候选计算，不应保留 authority 或派发外部 effects。共享借用只约束这两个 Rust owner 对象。现有 RevalidatingCandidate 不提供全局锁；host 仍须使用真实时钟，在实际 effect 边界串行化 CURRENT 发布与使用。本函数不是跨进程或跨 owner 的 current-to-adoption 原子事务。

同一闭包内，原 A2 port 的完全相同请求返回同一 attempt，不重算。再次调用 A3 创建新的内存 port，不是 durable attempt resume。原 CellHeadTrainingJournalV1 / CellHeadSourceSetTrainingJournalV1 的 permit/run 绑定 ridge learner、原 dataset/attempt/artifact 类型，因此不能直接接收 temporal-credit port。没有复制 journal、添加同名 owner 或推断未知提交结果。

ArtifactService reopen 只证明正常工件发布 ACK 与文件来源可恢复。bundle owner 仍在内存，A2 attempt 不随之恢复。readback 和来源绑定成功都不表示学习候选已发布、已被选择或 runtime topology 已改变。

## 结论边界

受控测试证明 source association 与接线可工作，并真正调用既有 temporal-credit 算术及真实 head 构造/前向。它不证明真实用户数据已接纳、credit 是任务损失梯度、泛化收益、其他细胞塑性或 RSI。

shared_base 和 adapter 虽在测试中由产品 owner 发布，本切片只为 head 建立完整解释关联；encoder_digest 是 head 已绑定的 semantic 字段，尚未验证对应实际生产 shared-base payload。训练 rows、观察 producer、CellPartitionOwner 前沿及跨 owner 组合仍开放。A3 测试直接调用 port.propose；A2 外层 owner 两项既有测试不能合并描述成整条链已通过部署入口。

A3 文件读取、V2 validation、CURRENT acquisition/validation 与解码的成本不包含在 A2 内部计时/内存界限内，产品集成层须另设总预算。本切片不提供硬实时或完整系统性能保证。
