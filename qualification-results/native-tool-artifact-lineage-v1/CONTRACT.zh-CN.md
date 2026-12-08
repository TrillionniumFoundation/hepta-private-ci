# 完整 Tool Artifact 祖先与 Dataset 撤回

当前 PRETEST。未执行 Rust 测试、Python 或任何新的工具环境。旧 f63fbb3 工程 fixture 不含本模块，既有结果不能被改称已覆盖跨代撤回。

## 已定位的具体缺口

原 ArtifactRegistry::is_eligible 递归核 candidate/quarantine/revoke；但 V1 manifest 只有完整 V2 manifest 的 support digest，不携带 Dataset 列表。DatasetWithdrawalRegistry::admit_manifest 只核传入 manifest 的 source_dataset_digests。install_withdrawal_frontier 只安装同 scope 单调 prefix，不自动将祖先变成 Artifact revoke。因而仅叶子 admission + V1 eligibility 不等于完整祖先 Dataset 撤回检查。

## 这一阶段的具体接口

ToolArtifactLineageV1::from_manifests 接 typed AuthoredToolStateRootV1 和完整 root→terminal V2 manifests，固定 1..64 个连续代数、唯一 ID、单父链和 rollback 前代；同一个完整 typed Tool scope/runtime/device/objective/profile，创建时序不逆转。唯一 root 必须是原固定空 payload，不能把学习状态改成 DatasetIndependent。每个 derived node 恰好绑定一个真实 manifest 中的 Dataset digest，完整所有字段保留到 owner descriptor。数据构造自身不是当前权限。

check_current 只收实际 CurrentArtifactReplayEntry 和真实 LearningArtifactOwnerService；先通过 current_observation_for_owner 获取该 owner 的 signed CURRENT 和保护时钟，再逐个将完整 V2 manifest 对真实 withdrawal_registry.admit_manifest、实际 registry projection/support digest 和 lineage eligibility 校验。实际叶子 payload 长度/SHA也必须完全一致。不接受 caller bool/自声明撤回列表/时间或摘要替代 full manifest。

## 预冻结边界测试

一个纯结构测试拒绝漏祖先、乱序、分叉、改scope、假独立root。一个实际原生 owner 测试发布三个明确 authored 工程 carrier（不假称学习状态），先验证完整链可读，再用同 scope 的实际安装撤回接口撤回中间 node 的 Dataset。要求 V1叶子仍candidate、仅叶子Dataset admission仍可通过，而完整链拒绝；自重算替换祖先Dataset但support digest不符也必须拒绝。无Python学习、无工具任务、无科学样本。撤回notice的测试credential是显式fixture输入，不作为生产独立Dataset或Observer事实。

本阶段先封完整闭包本身；下一阶段将其接入 Dataset entry.check_current 和真实请求构造，使一次新的冻结不能绕过旧状态的祖先来源，完整链只在owner端保留，不进入child。实际 native Artifact/Memory 的 CURRENT、独立持久floor和后置结果保留职责继续由既有 owners 执行。
