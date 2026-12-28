# Q56 selector V2 / V3 原始 compile-verify 记录

V2 的六阶段原输出保留 candidate 的 E_HIA_CFG / unknown trap code 拒绝。其后续 Core 验证、发射和 native 验证未派发。

V3 将该 trap 标签修正为公开支持的 bounds 后，完成全部九阶段。所有原作业 H0/full/durable，领域状态 completed；真实必需 claim 分别为 core_admission=proved、encoding_check=proved、lowering_refinement=unsupported，整体 required claim 仍未全过。

Root 已完整回读 V3 包并重做 574 项纯身份、原始字节、日志完整性与冻结 binder 接合。该复核没有执行编译器、solver、候选机器码或数值参考。原 ELF 身份为 457f082c07cc11a458e050f9f4842b3c1553441fbb5a265d70a38be4b8f0cb65；原 Core、规范 Core 和 ELF 分别记录，不互换身份。

encoding_check 的范围是同一已识别实现的完整重新发射/链接一致性。unsupported 的 lowering 原输出及所有假设完整保留；其后定点源码诊断另行记录。本包未授予 evaluate、native invocation 或 adopt，三项实际调用均为0。

## 完整原件恢复

MANIFEST.json 给原完整 bundle 的 bytes/SHA256 和有序片段。读取每个 archive JSON 的 content，按 index 直接连接，不添加换行，即恢复原 bundle 的全部 UTF-8 字节；逐片及整包 hash 必须均匹配。分片仅为满足普通仓库文件大小约束，原 JSON 没有重序列化或删字段，宽整数原文保留。

V2 原包 dab6739f09a4a7f222621aee2f1879d7bfa1111a；V3 原包 ea2022a59df82fabda0699fc73cc07f3a1f36905。V3 Root 复核记录在 ROOT_V3_IDENTITY_REVIEW.json。
