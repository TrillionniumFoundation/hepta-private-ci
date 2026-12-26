# 2026-12-26 09:46 UTC 两仓增量审计与混合风险复核

[上次](UPDATE24.md) · [主线变更](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/113d455d8a9c2365f1a107788b589d474d428015) · [目录重建](main25.json) · [标准库复算](wsp25_review.py) · [测试](test_wsp25_review.py) · [向外舍入的区间](wsp25_review.json)

主线本次增加 67 个文件，改 2 个，全部位于 research。根树 b6577ebf39372c98856edcfe44e5e455133b1b80，非目录路径 20,211，Rust 研究投影的三个库未变。发布清单 68 项与 Git 对象逐项匹配。Chain 的 main 仍为 660e56ddb933c9a30740599d86ea932d07dc6f5e。

### 对原目标的更新

上游[完整 Actor](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/research/wsp_continuation_20261225_3b67/e6_full_actor_bias_local_event_v2/public_actual_q1/RESULTS.zh.md)把三偏置候选真正置入 48×85、4×48 的模型。第 24 节留下的数值对应问题已有实测。128 个训练世界的 1,386 个正占用状态，父模型与候选合计 2,772 次预测，11,088 个输出字均通过上游逐字核对。独立复算核对了计数、状态、动作与跨版本 32 字节候选身份。没有取得原始权重或在这里重跑 Actor。

[首次留出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/research/wsp_continuation_20261225_3b67/e6_fresh_holdout_prepare_v1/actual_public_v1/RESULTS.zh.md)报告生成 1,024 对 IID/OOD 世界、8,192 个条件分布和 25,384 次前向。公开材料足以独立复算 12 个经验目标及 24 个差值的有理数包络、两两混合的非线性项、6 个同时下界的加权目标与全部 24 个下界的显示值。3,030 个原始坐标及其矩没有在这里重建。两个混合主判据均未通过，六组下界各自只有调用次数的改善为正。不能把执行成功作为模型质量通过。

### 简单平均会夸大候选收益

损失分布的 CVaR 取各阈值下“阈值加超额损失期望除以尾部概率”的最小值。每个固定阈值对混合权重是线性的。两组共用一个阈值的最小值，至少等于两组各用自己的最优阈值再平均。于是定义 g 为混合 CVaR 减去两个子组 CVaR 的平均，g ≥ 0。平均回报和调用次数在等权混合下线性。目标为回报减去 1/4 的风险和 1/100 的调用数，因此

**子组目标改善的均值 − 混合目标改善 = (候选 g − 原模型 g) / 4。**

两个 g 之差并无固定符号。本次候选混合损失更大。先对每一组原始区间做分数运算，最终结果向外舍入到 10⁻¹²。下表为显示近似。

| 核 | 原模型 g | 候选 g | 简单平均改善 | 混合改善 | 高估量 |
|---|---:|---:|---:|---:|---:|
| learned | 0.001517 | 0.021748 | 0.014778 | 0.009720 | 0.005058 |
| independent | 0.001862 | 0.023465 | 0.014223 | 0.008822 | 0.005401 |

保持风险权重 1/4，IID 两核经验改善为正分别要求调用单价超过约 0.01001407、0.01006497，原单价 0.01 未满足。混合 independent 核阈值约 0.00056115。改价无法改变所有六组平均回报下降的事实。这里仅诊断固定数据，未调整先前标准或再次选择候选。

[事后训练诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/research/wsp_continuation_20261225_3b67/e6_shared_bias_train_pareto_diagnostic_v1/RESULTS.zh.md)的 887 条分类中有 885 条可行，69 条目标提高，只有 2 条平均回报不降，其中仅第 1 区间同时满足各分量不退化且目标严格提高。与第 24 节原点精确相减，目标提升约 0.0000746475，风险差为零。这里核验全部分类的逻辑、计数和已给定的精确点，缺少逐点原始度量，不能独立重建整条曲线。受测第 160 区间候选没有被替换。

### 其他研究分支

[Hepta 并行方案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/38718f6c69e50a28db12ec0c103e85b83c9d38a5/research/cell_utility/generation/lexical/repair/handoff/cell/sdk/filter/PLAN.md)登记了 6 个本地筛选与撤源后服务比较。它们的许可和成本假设需要分别验证。[Chain 上游增量](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ea0036da5e1a9915b61c62660960375d258d6205/qualification/trajectory-useful-learning/public_fit_next.md)报告 429 个分支、427 个提交和 225 棵 crates 树。路径与对象增加 15 对至 295,793，合资格材料未增加，仍至多 31/60。后者引用并行分支的清点，尚未在这里重建 429 分支全表。

### 重算范围

WS、OLDWS 分别指向最新审计提交和第 24 节提交的 research/wsp_continuation_20261225_3b67 目录。前者需要 MILESTONE_25_PUBLICATION.json 以及程序所列六份数据文件，后者按 [第 24 节](UPDATE24.md) 取清单和公开选择结果。

~~~sh
python3 -B -m unittest test_wsp25_review
python3 -B wsp25_review.py "$WS" "$OLDWS" | cmp - wsp25_review.json
~~~
