# 固定原始 anchor 的累积输入状态：已验证源码与完整证据

日期：2026-12-21（America/New_York）。这次修改把 §9B 的累积输入状态、精确 checkpoint 和真实 owner 再校验接入生产库。完整实现说明在 [package/README.md](package/README.md)，其中“尚未由 root 发布”是原始封存时的状态；本目录随实际源码一起提交。

## 实际行为

`FixedAnchorRidgeStateV1` 保留原 g1 正则 anchor，同时绑定真实 published g2 父模型及原始 Decision 成员。追加只累积新增唯一成员的精确 i128 Gram/RHS，并要求结果与通过当前真实 owners 重建全部成员得到的结果一致。重复 wrapper 不新增样本，不同 Decision 即使数值相同仍保留为不同成员。

checkpoint 包含有界、规范编码的身份和数值声明。恢复要求外部保存的预期摘要及长度一致，并从真实 owners 重新建立来源和成员，再对完整编码逐字节核对。已有非空暂存文件不会被覆盖；来源撤回、修正、成员冲突或 owner 不匹配会拒绝继续使用。

独立审阅找到并修复了一处真实作用域问题：不能把已有累积状态迁移到另一份 Ledger，即使两份 Ledger 的事实、收据和数值矩相同。现在在异步 owner 操作前就核对旧成员在当前父级 owner 域下的身份；不匹配时关闭该状态和父消费者。修复前源码、审阅意见、修复后负例均保留在完整包中。

## 验证结果与精确范围

| 门槛 | 实际结果 | 范围 |
| --- | --- | --- |
| 正常 `just test`，`decision_replay_binding` | 44 passed，2 个既有 ignored | 包含 7 个新增 §9B 真实 owner 集成用例 |
| 正常 `just test`，codec 单元过滤 | 2 passed，267 filtered | 精确 i128 大数/负数矩，以及截断、超界和非空暂存文件拒绝 |
| scoped `just fix` | exit 0 | 产生的两处无关 PoisonError 风格修改已恢复，恢复记录保留 |
| scoped `just fmt` | exit 0 | 最终 7 个变更源码中，4 个只有机械格式变化 |
| root 独立检查 | 通过 | 13,594 个实际源路径、10,465 个 code 条目及 6 个辅助入口的身份；7 文件精确格式重放；补丁与最终源码树一致 |
| root 原始日志核对 | 通过 | 逐条读取 44 + 2 PASS 名称及 7 + 2 新增用例，不把 ignored、filtered 或子进程重复计为新通过 |
| root 完整归档核对 | 通过 | 198 个归档常规文件，197 个 manifest 成员加 manifest；归档与展开目录逐字节相同 |

44 个集成测试墙钟 373.078842 秒；2 个 codec 测试墙钟 15.348844 秒。原始门槛对应尚未格式化的冻结候选；root 使用相同 rustfmt 二进制、配置与参数重放，确认最终源码仅有记录中的格式差异。fix/fmt 之后没有重复运行功能测试。

冷恢复用例重新打开真实 owner，但 §9B 的该用例在同一测试进程内执行。既有其他模块的独立进程恢复成功不能当成新的 §9B 独立进程验证。

## 可核查文件

- [完整实现报告](package/README.md)：代码路径、输入边界、失败条件、每个门槛及后续接口。
- [完整证据归档](FIXED_ANCHOR_STATE_9B_EVIDENCE_20261221.tar.gz)：2,703,885 字节，SHA-256 `6028d461eb465a5235daab8ee24b46d7245a962fb4101fa9c792859480c00b7e`。
- [原始包 manifest](package/MANIFEST.json)：SHA-256 `35bb887d5cf4c5b83e0430ddaa9016f9ca254aa7024454316e834e85a2e57e79`。
- [最终 7 文件清单](package/source_identity/FINAL_CHANGE_MANIFEST.json)与[完整源清单](package/source_identity/FINAL_SOURCE_MANIFEST.json)。
- [root 源码、补丁与格式映射检查](root/ROOT_INSTALLATION_CHECK.json)。
- [root 实际 PASS 用例清单](root/ROOT_FUNCTIONAL_CASES.json)。
- [root 归档逐字节检查](root/ROOT_ARCHIVE_CHECK.json)。
- [本次交付 manifest](ROOT_DELIVERY_MANIFEST.json)：记录所有交付路径的精确字节身份。

最终 code 子树为 `0c6ac7368da92e1b0d6964357a185526cdf1ad88`。原始全源快照树 `8a93482db2f40823ed85ddbdb7a16adedb122411` 包含其冻结时的辅助和文档文件；本次提交另含此前已发布研究文档，因此不能把该全源快照树误写成本次 Git 提交的整树。

## 仍需实现的下一接口

这次状态是待处理的训练输入，不是 g3 权重、模型安装或后代权限。它没有扩大 V1Replay 的授权范围。真正的 g3 训练和采用仍需显式后代目标授权、固定 g1 目标与实际已安装 g2 基线的区分、当前运行时 slot/epoch/CAS、g2 non-action 参数和阈值的保留，以及新的 g3 身份。

暂存文件写入与同步也没有实现目录同步/原子重命名的完整 owner、单调防回退状态或跨多个 owner 的原子 fence。来源撤回会阻止后续使用；它不等价于已安装模型的机器遗忘。
