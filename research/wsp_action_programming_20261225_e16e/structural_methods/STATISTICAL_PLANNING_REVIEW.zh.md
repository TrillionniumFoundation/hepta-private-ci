# Statistical planning：独立简审

## 结论

当前冻结版本的16项未来 mean/calls 规划公式、80-bit 有理计算和已报告整数 n 均通过独立复算。未发现改变当前规划数字的错误。只读取原512世界的保存 PMF 摘要和绑定文件，未生成世界、前向、PMF、训练或 bootstrap；本次独立复算 **0.344152994 CPU秒**。先前源阅读及通用 helper 边界示例另耗0.016338752 CPU秒。

此结论限于资源规划。pilot 的方差上界是对**已观察样本方差**的舍入包围，不能视作未来样本方差或 population variance 的置信上界。未来效应与方差都未知，n 不是 power 保证。原96项主比较保持不变，不作总体 CVaR/J 或分层同时保证。

## 公式与最小整数

固定两候选 × 两law × 两基线 × 两标量方向 =16项。alpha=1/20，`log(2×16/alpha)=log(640)<7`；独立精确重算从0至24阶的正项指数级数已大于640。

依照 [Maurer–Pontil 2009 Theorem11](https://arxiv.org/abs/0907.3740)，对独立但不必同分布的 bounded observations，适用的单项 empirical-Bernstein 半径可保守取

```
sqrt(14 * sample_variance / n) + 49 * range_width / (3 * (n - 1))
```

mean 配对差范围宽度8，calls 减少量宽度12。等数量的 IID/OOD 新世界对应固定等权 pooled target；候选之间共享同一世界的相关性不妨碍 union bound。不同世界的独立性仍需要未来生成协议保证。

原代码 `plan.py:22` 的 floor/ceil 包围是精确的。任取中心 c，有
`sum((x_i - sample_mean)^2) <= sum((x_i - c)^2)`。
各 x_i 在其有理区间内，再逐项取距 c 更远端点，因此 `plan.py:98` 的计算确实上界该512样本的无偏样本方差。它不是未来方差的推断结论。

独立 verifier 没有调用原搜索函数，而是检查每个报告 n 的多项式条件。置
`p=(n-1)*effect - 49*width/3`，严格通过等价于 `p>0` 且
`n*p^2 > 14*variance*(n-1)^2`。每项同时检查前一偶数失败。半径随 n>1 单调下降，因此这些检查证明当前48个 Bernstein 值的最小偶数性质；另外48个 Hoeffding 值也独立核对通过。

| 未来效应假设，方差保持 pilot 上界 | 最大 Bernstein n | 最大 Hoeffding n | 旧15标签流水线线性 CPU小时 |
| --- | ---: | ---: | ---: |
| 当前 pilot 效应 | 14,758 | 1,497,884 | 2.786623361557264 |
| 一半效应 | 33,668 | 5,991,534 | 6.357232371385687 |
| 四分之一效应 | 80,854 | 23,966,134 | 15.266949808602186 |

这些是旧15标签流程按348.035247325秒/512世界线性外推的 CPU量，不是新五标签、云实例墙钟或费用实测。

## 两处非阻断边界

1. **通用 helper 跳过 n=2。** `plan.py:35` 以4开始检查，`:48` 又允许4无前驱验证。直接调用 `first_even_count(lambda sample_count: sample_count >= 2)` 返回4，最小偶数实际是2。当前所有 Bernstein n 至少558，独立前驱检查全部通过，故当前报告数字不受影响。后续通用版本应先检查2，或明确函数仅搜索 n>=4。

2. **JSON 浮点展示不是严格有向界。** `plan.py:111`、`:112` 用普通 `float(...)` 保存 pilot 矩，可能向错误方向舍入。独立核对实际16行：10个 `pilot_mean_lower` 展示值高于精确下界，6个 `pilot_mean_upper` 展示值低于精确上界，6个 `pilot_variance_upper` 展示值低于精确方差上界。这不影响当前 n，因为搜索发生在精确 Fraction 上。结果中的这些 float 只能作为展示值，不能再作为严格统计界输入。新 verifier 输出每行的精确有理字符串，可作为单独派生证据；未重写原结果或伪称原结果已保存精确矩。

建议后续可携带版本明确将 float 字段标为 display，另保存精确有理数或有向舍入的外包围；这不是当前规划数字的更换。

## 冻结及未来执行边界

| 文件 | SHA-256 |
| --- | --- |
| 原 plan.py | cb89cf3023fb149d86007648cad1e175681204a8527f71cd860ce7084e2a9bd1 |
| 原 PROTOCOL.json | e6e057c116c41a3cee1ea37fad92ad4b1b761f51a612570509d9afc5fb027bd6 |
| 原 RESULT.json | 1227860edd2742ecfbe61da6e14703ac0fce6f6ee149603daaa02f1014c1de56 |
| 独立 verifier | 95615bf3f65d550874178c1251053389807c38f76567298f5c8c300f563ccdc8 |

本审阅仅新增 `statistical_planning_review.py` 和 `STATISTICAL_PLANNING_REVIEW_RESULT.json` 等独立文件，未修改 planning 原文件。原结果各场景的最大 n 和 CPU外推精确复现。

未来16项族需要在新的独立样本前重新冻结候选参数、所有间接源码、生成器及其支持界、样本数/分层、历史排除、熵取得、失败保留和停止规则。不能根据逐步暴露的未来表现继续追加样本却仍套固定 n 界。固定 eta 给出 CVaR 的上界，不能直接用父策略的固定 eta 值作为其 CVaR 下界；当前 mean/calls 规划没有闭合这个独立尾风险门。

