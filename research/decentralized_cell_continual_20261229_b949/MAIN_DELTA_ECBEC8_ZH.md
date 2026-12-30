# main 增量：真实条件律约束的 NDU 训练

截至 2026-12-30 17:25 America/New_York，Hepta main 从 fc44989916a2832869db235845924ad403825b2d 前进到 ecbec8d2b56780f706d6e0d5b44fc528086f6700。完整 compare 为 3 个提交、6 个新增研究文件；没有 Rust、HIA、Cargo 或 Bazel 改动。Chain main 仍为 660e56ddb933c9a30740599d86ea932d07dc6f5e，PR1120 仍为 8ec1f0edb1258f0a66386e58aba0ddc1a3df585c，mergeable_state=unstable。

这六个原件作为独立子目录按原 blob 收入当前研究分支，保留 V1 及独立审阅，不把本次路径同步称作全 main 合并。正文 V2 和独立审阅已全文复核；没有执行这些理论的数值或模型实验。

## 对原目标最重要的新增结论

实际生成器的条件律 P、预测器 Q 与执行策略是不同对象。只让 Q 预测得更乐观可以提高预测 NDU，而真实生成质量完全不变。已发表在 main 的反例还证明，有限权重的正确对数损失也不能自动排除这种联合目标偏移。因此权重编辑要以实际新生成器的独立输出评价，而非编辑后预测器自己的乐观值确认收益。

V2 明确了完整分析过滤族与控制器可见信息的区别。未揭示标签可以属于数学信息流，却不能被控制器读取；反复使用同一未揭示随机量不满足独立/固定条件律假设。未决结果按所有补全保留。Q 位于半径 epsilon 的置信集合，一般只给出 min(1,2epsilon+未决质量) 的真实误差保证，不能减成单个 epsilon。

根值采用完整反馈策略和已声明动作行；在共同覆盖事件上 L_new > U_old 才足以确认真实严格改善。预测终端需先进入共同值域，内部 clip 不能补救盒外叶值。V1 的两项前提阻断、准确反例和 V2 的 16 项纸面修订检查均完整保留。

## 与本分支直接值界实验的接口

两者均使用风险算子的有界值单调性及逆映射 Lipschitz 常数。main V2 定义的是显式 clip 的目标，允许其声明范围内的非负费用；本分支 P256 固定 profile 使用原逆函数有效域、费用至多 1/32 和实际有限 child 律。不能因符号相似就把不同目标的数值记录混用。

本分支 run 52851541509 仍绑定早于此次路径同步的精确 9577aed9ef916eb8651dd1f348337694da48c491。新增理论文件不会改变该已排队候选或参考。自然总体条件律、未知费用、真实语义评价和生成器本身的进步仍须实际建立；理论阅读没有产生新模型成绩。

## 原件

[完整 V2](../ndu_portfolio_continuation_20261229/theory_drafts_v1/law_constrained_ndu_training_v2/LAW_CONSTRAINED_NDU_TRAINING_V2_ZH.md)，[独立审阅](../ndu_portfolio_continuation_20261229/theory_drafts_v1/law_constrained_ndu_training_v2/INDEPENDENT_MATHEMATICAL_REVIEW_V2.json)。原 source compare、六文件完整路径与 blob 另存 MAIN_DELTA_ECBEC8.json。
