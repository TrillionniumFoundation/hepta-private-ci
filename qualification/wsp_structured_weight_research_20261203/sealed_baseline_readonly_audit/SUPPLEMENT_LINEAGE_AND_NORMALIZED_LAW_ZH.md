# 原 sealed 审计补充：已恢复的评估封定谱系与归一化敏感性

本文件是独立补充，保留原 `REPORT_ZH.md`、`RESULT.json` 和审计执行身份不变。未新增训练、网络/RN 前向、求解器或 policy DP；这里只读已恢复的 metadata 和 root 已完成的独立价值桥结果。

## 已补回的谱系证据

在 `producer_semantics_20261202/original_v6_recovered/` 找到以下原文档：

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| SELECTION.json | 18,114 | `3c2391d5414c5b225b57ddb35e75f3b045fb797bda9af8c2ad4d2e8c3391e7c7` |
| STUDY_PROTOCOL.json | 42,717 | `26900c6de395865a71b11506c532ea7eac1c52478a74bf93d4ce1f03f81de6d4` |
| common/registries/fit_11/REGISTRY.json | 17,246 | `e7a823e76fa87d6c27afd0c84e60f90f2ce068ec4688d014e042fbb3c5458ad1` |
| jobs/fit_11_IID/artifacts/MANIFEST.json | 37,339 | `46824cff7e5dc753f450b824a6c7c58ccc7990fdd565ac25ca13541a9ec36c24` |

`SELECTION.json` 明确保存全部 11 个 raw head、13 个固定比较和完整模型身份，并声明 entropy 后不再选择候选。`STUDY_PROTOCOL.json` 固定 fit 11/23 的 IID/OOD strata、每 stratum 640 图，并记录 `new_training_or_optimization=false`。fit_11 registry 中 ORIGINAL/KEEP、ORIGINAL/SEALED_DIRECT、ORIGINAL/SEALED_BP_RAW_DESCRIPTIVE 的完整模型 SHA 与本次原 08 模型包一致。不能再把这批恢复物笼统说成“只有源码、没有选择 metadata”。

这些文件恢复的是**某次后续评估之前的候选封定与 registry**。该评估的主要角色是 ZERO_CHARGES/NATIVE_ROOT_BQ、ZERO_CHARGES/KEEP、ZERO_CHARGES/FULL196_BP128；原 cce6 的 sealed BP/DIRECT 属于另行保留的 raw 描述角色。不能将其他表示或 FULL196_BP128 的训练定义移植到这两份 cce6 模型。

该 worker manifest 的 optimizer_steps=0、parameter_writes=0，表示它是在评价已有模型。它不能证明这些已有模型最初如何训练、使用哪些训练行、如何选择 λ/步数，也不能把其 capture/评价费用当成先前训练费用。当前仍未恢复足以逐字连接 sealed BP 到某次实际梯度训练完整输入/轨迹/选择成本的证据。因此原审计关于“不能宣称严格同目标、同数据、同选择预算比较”的结论保留。

## 归一化 law 诊断的已完成结果

root 的独立 `probability_value_bridge_v1/actual_v1/RESULT.json` 为 143,670 B，SHA256 `fc731426a810c58be5fe935f0809f4e4e481cf0f67e1e6191bc8db668446442c`。它固定 4 个已有策略，对原加权 DAG 与每条合法 continuation 行精确归一化后的 law 各评价一次；128 次 exact policy DP、69,504 状态方程，全部 64 个历史原 law exact roots 重现。所有策略参数、动作、原图字节均不改变。

原 6,275 个 continuation 行中，1,587 行的存储概率质量不严格等于 1。最大 exact 质量误差显示值为 1.5240586570541836e-13；经 tick/拓扑和费用/终止界证明的统一六步价值误差上界为 1.542286193092241e-12。四策略的实际最大状态价值变化为 1.0915050877182666e-13。这远小于旧 DIRECT/BP 的主要收益差，但足以影响接近零的严格正/零分类。

一个具体变化是 ORIGINAL_SEALED_BP_RAW_DESCRIPTIVE 在 IID_006 上的原加权 law root 增益仅 1.2352618927735647e-15，归一化后 exact 为零。因此：

| 策略相对原 KEEP | 原 law 正/零/负 root | 归一化 law 正/零/负 root | 原/归一化负状态数 |
|---|---|---|---|
| sealed BP | 8 / 2 / 6 | 7 / 3 / 6 | 967 / 962 |
| sealed DIRECT | 4 / 2 / 10 | 4 / 2 / 10 | 611 / 611 |

ZERO_CHARGES/KEEP 的负状态数也保持 237；此次归一化没有新增负状态。上述结果引用的是已经完整保存的 root 执行，不是本补充新做的 DP。该执行总费用 1.128899 CPU s、1.121584 wall s；本补充不重复计成新的科学执行。

归一化 law 只是一项固定策略的敏感性诊断，不替换原目标，也不参与新的教师、超参数或模型选择。原 full/fixed-B oracle 的下一项同目标训练对照仍将绑定原存储 p 的精确有理解释，并将近零改善与实质收益清楚区分。

## 由此确定的新对照缺口

目前可证明旧 sealed 模型具有相同 Q147 参数支持、相同冻结 trunk/B、各自满足原半径，以及其在已见 16 图上的实际结果。尚不能从已有 metadata 补出同训练/选择成本。

新的预注册实验因此从原 cce6 明确重建相同 frozen H、相同 mask/权重、相同 λ 和原 R0 的严格凸目标，并比较真实球约束直接解与单条固定 PGD 轨迹；另外分开 full raw、fixed-B raw、fixed-B calibrated 三教师。新实验不能回溯改写旧 sealed DIRECT/BP 的身份、选择历史或结果。
