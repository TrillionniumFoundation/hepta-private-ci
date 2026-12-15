# 固定 gap 概率律的 Fisher 证据包

本目录保存固定 `(N,U=b−V)` 端点概率律的推导、原保存样本的描述性后处理，以及指定紧域上的精确有理数包络。它不包含新模型执行或新训练。

- [主推导](GAP_FISHER_ENCODER_BOUND_ZH.md) 给出概率律扰动与有界效用联系、时间尺度零方向、drift Fisher 恒等式和当前主线 encoder/量化边界。
- [紧域补充](COMPACT_FISHER_ENVELOPE_ZH.md) 构造与经验矩阵无关的统一上界。物理域、参数单位、五坐标误差及 payoff 条件必须同时成立。
- [描述性复算](analysis/gap_fisher_analysis.json) 复用已保存的 196,608 条样本；新随机数、production kernel calls、模型 forward 和训练更新均为零。
- [精确有理数结果](analysis/compact_fisher_bound.json) 保存完整系数、Brownian 矩上界、pi 下界及向上取整 sqrt 比较；不是 F64 kernel 执行误差包围。
- [源绑定](source_bindings.json) 保存全部原始 Git blob、SHA256、主线代码与上游数据身份。发布者另外按原字节核对这些对象并解析 Python AST，没有重跑分析。

原分析使用的数据已在设计这项描述性后处理前被观察；它不是新的前瞻质量试验。原 3 个 NPZ 与 manifest 位于 [reset gap 原件](../../renewal/reset_gap_results/actual_v2/)，独立保存样本重放位于 [audit](../../renewal/reset_gap_results/audit/)。

`versions/` 保留最初的主证明以及尚未执行即被替代的有理数初稿。当前主证明只增加后续紧域补充的链接和准确结论，没有改写已经执行的描述性结果。旧稿中的当时开放项由后续补充逐项说明，不以覆盖旧字节抹除历史。

原函数源可能保留其执行时的本地输入默认路径；复核时应显式传入已经按 SHA 校验的原工件位置。不得把一个新的复核过程计成独立新样本或训练试验。
