# R3 原始交付恢复状态（2026-12-20）

原工作区恢复后，已重新读取原 R3 公开交付的 **16 个文件、96,248 字节**，逐文件验证大小和 SHA256 与原 PUBLIC_MANIFEST 一致。公开 ZIP 的全部成员与这些原文件逐字相同，7 个 source 文件还与原冻结 SOURCE_MANIFEST 绑定一致。这里交付的是原公开文件字节，不是离线后的重写版本。

## 最新交付入口

- [原始研究报告](original_public/RESEARCH_REPORT_AND_PROOF_ZH.md)
- [原始解析射线证明](original_public/ANALYTIC_FEASIBLE_RAY_PROOF_ZH.md)
- [原始聚合结果](original_public/AGGREGATE_RESULT_PUBLIC.json)
- [原始算法源码](original_public/source/analytic_feasible_ray.py)
- [原始执行驱动](original_public/source/run_reference_ray.py)
- [原始公开清单](original_public/PUBLIC_MANIFEST.json)
- [公开范围与复现说明](original_public/PUBLIC_SCOPE_AND_REPRODUCTION_ZH.md)
- [机器可读交付状态](DELIVERY_STATUS.json)

## 私有完整证据已经保存

完整私有证据包 Hepta_Joint196_Analytic_Ray_20261220_R3_Private_Evidence.zip 已成功保存到用户 Library。已读取成功保存回执并核对文件名与大小，恢复后的本地原件 SHA256 也与离线前记录一致；交付负责人另完成 ZIP 完整性核对。

- 字节数：23,396,976。
- SHA256：36b37500c7bd5ac54b82895366613cc4b5afe485d5cd16dc7abad9941d5cd51f。
- 私有原始矩阵、状态、权重、方向和完整逐状态输出仅供授权用户访问。本公开页面不披露私有位置或用户 Library 标识。

原公开 ZIP 为 41,275 字节，SHA256 为 4a4dbcb48009be072ef552ff391a28eabc4f4fde6763a6e13511e431b8afd51c。

## 保留离线保全历史

[离线结果重述目录](../wsp_joint196_r3_offline_restatement_20261220)及提交 [1a9156be](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1a9156be9702ce727269621193520923adfea898)继续保留。它们描述当时原文件不可访问、Library 上传失败的真实状态；本交付记录恢复后的新状态，不改写当时事实。

这次只做原文件读取、身份核对及交付，没有重新运行求解器、Actor、DAG 或训练。科学结论未改变：头部改动范数降低 0.0677358117%，全网络改动范数降低 0.00298843648%；reference 动作及全部 26,904 个状态-law 价值相同，新增 NDU 收益为 0。最优性、独立 OOS、当前 Pocket4 模型对应及等总成本训练对比仍不由该实验关闭。
