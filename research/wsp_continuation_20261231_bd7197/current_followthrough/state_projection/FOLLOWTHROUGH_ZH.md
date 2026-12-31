# State Projection：主线已有执行结果的后续核验

本轮发现 `hepta-private-ci` 当前读取的 main `ec32807cbe5e5410f1e1dade0e5117c2612612c4` 已包含原冻结 12-case 面板的正式 Colab CPU 结果。**该面板已经执行且通过原门，本轮没有重复科学运行、云端提交或模型训练。** 旧研究报告仍对应其先前固定的主线阅读范围；本文件是独立的最新进展补充，不修改已发布的 43 个文件。

## 已闭合的执行项

科学源码固定于 `d2c678e6e66b398bc44331cd86955f18296f04b5`，原科学执行 ID 为 `39e09d0b-3110-48c6-9fef-762fe7f511f4`，原请求为 `hcsn-state-projection-d2c678-20261230-v1`。主线保存了原始科学 JSON、最终执行收据、云包装收据、owner 执行与收集记录、完整 22,313,323 字节归档及独立保存数据复核。

| 固定项 | 核验结果 |
| --- | --- |
| 面板 | 3 个漂移 × 2 个网格 × 2 个初态 = 12 例；6 个共享模型 |
| 检查时刻 | 每例 1/5、3/5、6/5，共 36 点 |
| 粗格门 | 1/50；最大所选严格界 0.008339318258066528 |
| 细格门 | 1/100；最大所选严格界 0.005239891348347053 |
| 通过状态 | 科学、最终子进程收据与外包装 acceptance 均为 true |
| 科学阶段 | 87.316726802 秒，原门 180 秒 |
| 子进程内部总计 | 97.421136560 秒，原监督门 240 秒 |
| 外包装总计 | 98.530105185 秒 |
| 最终子进程峰值 RSS | 373,698,560 字节 |
| 实际资源限制 | 单 CPU affinity；NumPy 导入前安装 1 GiB RLIMIT_AS 软/硬限 |
| Gaussian 请求 | 209,088 / 400,000；预算前置拒绝 0 |
| owner | 原请求 REMOTE_TERMINAL → COLLECTED，release confirmed；提交次数 1 |

数值结论来自原始 `SCIENCE_RESULTS.json`，没有以静态检查代替科学执行。该原文件共 3,136,849 字节，SHA256 为 `48c3b531b77393a270edbf1df0acd2310c78406b69dbea4a0b6690d0ff7e88d8`。

## 本轮额外核验了什么

`audit_existing_results.py` 仅用 Python 标准库读取保存的 JSON 和源码字节，未导入或调用科学原语。它核对八个科学源码/依赖与原清单的 SHA256、已保留发表文件的 SHA256/Git blob、三个执行收据的嵌套身份、单次提交和资源释放，以及完整 12 例覆盖。

对 36 个检查点重新进行精确 Fraction 算术：从保存的参考区间和 F64 数值复算参考误差，从精确存储链累计量复算浮点误差，复算分项界、总缺陷界、两者取小值以及原始阈值比较。另核对 432 个已保存步骤的累计量、后向量与前后向差的算术关系和包围；核对 322,410 个已记账请求的总量及 Gaussian 分项计数。全部一致，完整新核验记录在 `AUDIT_RESULT.json`。

这属于保存数据的独立算术复核，没有重新计算连续过程、构建矩阵或启动另一个科学面板；也没有声称本轮独立重建了全部 NPZ 数组和精确状态历史。主线原有 `SAVED_ARITHMETIC_REVIEW.json` 另记录了完整归档与六个矩阵的验证，本轮保留其身份并明确区分两次复核的范围。

## 哪些科学问题仍未闭合

**36/36 个检查点都依靠事前允许的总节点缺陷界通过；保守分项界单独通过数是 0/36。** 总缺陷界使用固定过程在所有相关节点和时刻的真实参考表。科学阶段约 70.26 秒用于参考表、12.53 秒用于活动矩阵构建；不能用约 0.00856 秒的纯 F64 前向时间代表完整成本。

因此本次闭合的是指定参数、节点初态、两网格和有限时刻累计事件期望的误差与执行预算。它没有证明廉价通用在线先验界，也没有覆盖瞬时通量、参数敏感度、移动边界、一般初始分布量化、持续输入或反馈。两级网格不能证明一般收敛阶或逐点单调改善。

本面板为可保存的分布状态提供限定资格，尚未建立该状态与 Pocket4 Laya 或真实 HCSN checkpoint 张量的因果语义映射；不产生端到端任务收益、直接权重修复或模型质量优于训练的新增证据。后续不应为这个已通过的固定面板重复投算力；需要另行预先声明其开放问题的合同。

## 固定来源

- [原协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/state_projection_20261230_r3/PROTOCOL_ZH.md)
- [原结果说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/state_projection_20261230_r3/RESULTS_ZH.md)
- [完整原始科学 JSON](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/state_projection_20261230_r3/results/SCIENCE_RESULTS.json)
- [最终执行收据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/state_projection_20261230_r3/results/EXECUTION_RECEIPT.json)
- [原云端来源与 owner 生命周期](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/state_projection_20261230_r3/results/PROVENANCE.json)
- [原保存数据复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/state_projection_20261230_r3/results/SAVED_ARITHMETIC_REVIEW.json)

所有新材料位于独立 `state_projection_followthrough` 目录。没有访问 Pocket4、改变模型或采集状态，也没有修改 GitHub main。
