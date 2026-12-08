# Gen3 sole-owner 发布、实际 ACK 与独立 floor

状态：PRETEST；未发起本路径任何 Artifact 发布。

新增封闭 `publish_continued_readout_v2`，由已实际准入的累计来源打开一次真实 Memory Replay 范围，再短借同一个 `RefCell<ResearchReadoutArtifactOwnerV1>`。产品入口仅接实际构造的 gen3 material；full parent 检查还核真实 owner 指针，不能换成另一 registry。旧 ROOT/TRAINED 软件 wire 和 Tool factory 不改。

写入前保持原协议：全 parent manifest / 当前撤回、原 issuer / objective / root、exact generation-2 registry；构造独立 gen3 full manifest，实际 admission 和 staged register 给出下一 signed CURRENT；create-only 保存 manifest、原训练 proof 和 publication intent，CAS 原独立 floor 为 pending。任何这一步不确定都不能重新初始化或重派。

真正 `LearningArtifactOwnerService.publish` 之前再次核 actual pending / predecessor /完整源，随后在同一实际 learning writer 与两 native source cut 下得到 final source gate。此时已完成 Namespace/Artifact/floor I/O，不在持 writer 锁内调用 `namespace.current`。最后只进行原 parent/new manifest/signed-head 窗口比较，再直接调用实际 Artifact service，保留真实返回。

原 ACK 立即归档；只有原返回、原 admission、原 signed head 完全一致才清 pending 并 CAS 独立 floor。后续 Artifact/current/全部 parent/来源后置检查均分别保存。最外层 Replay 返回的 Dataset 与 Memory postcheck 由 wrapper 强制保留，并追加独立原始 sidecar；`checked` 不会忽略它们。任何后置失败不丢 ACK，也不授权再次发布。

此路径仍是 registry publication，明确 `NO_ADOPTION`。后续 gen3 冷回读需要从独立 retained floor 打开真实 CURRENT、原 full manifest 和完整 payload；数值使用、正式 Selector、activation 与收益资格不由本次发布产生。
