# G4 路径界的概率域补充

独立复核指出，乘积界必须明确使用 `0≤η_t≤1`。现已在理论第2节写明；已有非负上界大于1时先取 `min(1,η_t)`，再代入乘积。

在此前历史匹配事件上，每步匹配概率至少 `1−η_t∈[0,1]`，逐次条件期望给出 `P(全程匹配)≥∏(1−η_t)`，因此原G4及随后求和界成立。只写“TV≤η_t”而不限制η，不能直接使用乘积。例如两步各取η=2，则右侧 `1−(1−2)^2=0`；不同的确定路径仍可有TV=1。

本修订没有更改 sampler、目标、检查器、实验设计或误差门，也没有重新执行科学实验。原702案例、7455检查及两项负例仍严格绑定源提交 `5a47e15b9a73f517aa242cd3f47b3aa2d928e83e` 与结果提交 `44277abe36ac4aeb5c48822488a983d8143f2fc5`。这些案例检查单步质量/TV/值/score，原报告已将G4作为条件推导，不计入702实验数量。

当前同目录 `SOURCE_FREEZE.json` 绑定修订后的三源，供后继显式运行使用；它不是旧执行的冻结。旧冻结保留在原执行的ADMISSION及固定提交中，原始本地 source 与 execution_v1 也未覆盖。

来源：[原理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a47e15b9a73f517aa242cd3f47b3aa2d928e83e/research/ndu_completion_20261219/grid_bias_20261222/THEORY_ZH.md)、[原实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/44277abe36ac4aeb5c48822488a983d8143f2fc5/research/ndu_completion_20261219/grid_bias_20261222/RESULTS_ZH.md)。
