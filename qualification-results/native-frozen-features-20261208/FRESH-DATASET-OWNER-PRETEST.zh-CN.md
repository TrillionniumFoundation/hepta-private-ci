# 新读出来源阶段二：实际 Dataset 与 live Replay（PRETEST）

本阶段源码尚未运行 Rust gate、模型、软件任务或训练。不得把源码接线报告成已闭合。

`RegisteredSoftwareOutcomeOwnerV1::prepare_fresh_dataset` 只从其实际 CurrentCut Memory 回读指定原 revision 的完整正文，并从同一实际学习 writer 冻结原生 Dataset V3。Evaluator 签的是该 writer 当前 snapshot 的原始 payload。每个训练行必须逐项覆盖原生 Dataset 内一条 Decision 和一条 Outcome；多行不能重复使用事件，也不能留未解释的其他事件。

Decision 必须是真实固定收集策略的完整 left/right/abstain 集合、实际 left 选择、原 μ=1、原 plan digest、绑定完整 features source 的 support。原签名 Outcome 必须在同一 writer 有精确原始 WitnessAcknowledged 回执（sequence/event/chain/ledger binding 全部匹配）。Generator、Observer、Evaluator 的主体、controller、凭据链和签名 key 均分离。这里是应用权限角色分离，不声称 OS 隔离或科学独立样本。

原 Observer 使用独立 `VerifiedRecordedObserverV1`：在原 issued_at 验完整原签名，同时核当前原角色、根/信任/凭据与 scheduled revocation。短原签名 TTL 不是永久存储寿命，也不授新 effect 或签名权。新 freeze Evaluator 本阶段仍要求其原有效窗口在实际使用时保持有效，不新增冷恢复或 TTL 放宽。

`with_live` 必须进入实际 owner 的 Memory Replay 锁作用域，匹配原 Memory 全记录和 owner 实际读取的 citation 元数据 commitment。只缓存已验证的不可变正文解析和原签名事实；每次实际使用、结束前仍取真实受保护时钟，检查当前 Memory/Replay、原生 Dataset correction/revocation 和实际签名 owner。回调结果与两个 postcheck 分开保留；失效不证明计算未发生，禁止 blind retry。

此接口没有 ModelUpdate 权限。后续参数改变必须在另外真实的 ModelUpdate 事务中执行。目标只限 DEV 软件有限套件失败，科学独立 N=0、无泛化/校准/采用声明。
