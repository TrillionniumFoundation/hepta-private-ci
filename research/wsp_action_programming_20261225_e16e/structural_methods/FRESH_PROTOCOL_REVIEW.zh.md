# Fresh512 冻结协议：首次只读审阅

审阅日期：2026-12-25 UTC。协议身份为 SHA256 `b7d4d7ca45924874ff16b41de89e23e9503da9b103323a250acab1ef929779d5`。本次读取时 `fresh_evaluation` 尚无 Python 主脚本，因此以下是协议与推断合同审阅，不是执行代码已经验收的结论。没有新 entropy、抽样、Actor 调用、训练或 sweep。

## 1. 96 的含义与必须明确的报告域

12 个编辑标签（6 raw endpoint、6 maximum_NDU ray）×2 laws×2 baselines×2 标量指标（mean 上升、calls 下降），是 **96 个单侧比较**。teacher 作为描述性 reference 不加入这 96 项；同一参数出现多次仍按预定标签计数是保守处理。

96 成立的前提是只有一个正式总体目标，例如协议的等权 IID/OOD pooled mixture。它不同时涵盖多个报告域：

| 同时承诺的总体目标 | 单侧标量比较数 |
|---|---:|
| pooled mixture 一个目标 | 96 |
| IID 与 OOD 两个目标 | 192 |
| pooled、IID、OOD 三个目标 | 288 |

若每个目标又报告双侧保证，相应单侧尾事件数量还要乘二。若增加 ray-versus-raw 的 6 个配对比较，在每个 law 与 mean/calls 上另有 24 个单侧事件；不能默默装入原 96 项。

当前协议第37行 `domain_stratified=true` 与第39行 Hoeffding 描述没有唯一指定上述哪一行。建议在首次 entropy 前，用固定补充说明或实现清单明确：总体界只对 pooled，分域结果仅为描述；或者明示跨域总 alpha 的分配。无需改动任何已抽样结果来处理这一点。

## 2. 有界 paired difference 的正确对象

每个新世界给出精确 PMF 下的某个固定策略指标；对每个编辑/基线/law 组合，先形成世界级的 paired difference。可以令 mean 差为 edited−baseline、calls 改善为 baseline−edited，统一将正值解释为改善。

若域 d 的样本数为 n_d、混合权重为 p_d、差值区间宽度为 L_d，独立分域抽样的等权估计量满足单侧 Hoeffding 半径

\[
h=\sqrt{\frac{\log(M/\alpha)}{2}\sum_d\frac{p_d^2L_d^2}{n_d}},\qquad
\mu_{\rm mix}\ge\widehat\mu_{\rm mix}-h.
\]

当两个域各256例、各占1/2、宽度同为 L 时，半径为 \(L\sqrt{\log(M/\alpha)/(2\cdot512)}\)。不同标签、baselines 和 laws 之间无需独立才能使用 union bound；需要独立的是世界抽样及其已冻结的评价函数。

区间宽度必须来自整个声明的生成器支持，不能用这512例观察到的最大最小差代替。若单策略指标位于 [a,b]，最一般的 paired difference 位于 [a−b,b−a]，宽度为 2(b−a)。若使用更紧界，需要额外的共同轨迹或结构证明。原有限177例的支持范围不能不加证明地套给 fresh OOD。

mean/calls 的总体界不能单独转化为 J 的总体提升声明，因为 J 还含 CVaR。协议已将经验 pooled CVaR 保留为样本量，这个限制应延伸到最终表述。

## 3. 抽样与冻结顺序

协议第9行已把目标明确为各原 proposal distribution 在固定历史排除集外的条件分布；历史集合6480项、207360字节与32字节签名数一致。本审阅没有重复扫描历史原始材料。

第12行保留同批重复样本很重要：接受后的 peer 不再加入排除集，避免把预定条件 IID 变成逐步改变的拒绝分布。实现需要用抽样序号保留重复世界的两次观测权重，不能按 signature 去重后重新加权。

唯一 entropy tape 的配置是2域×4096 slots×16 bytes=131072 bytes。固定接受数256/域、固定排除、固定 slot 上限与失败不重抽是相容的。若 tape 或资源不足，保留失败；不能看到结果后补世界或换 tape。

在 entropy 前，最终 source/parameter manifest 还需绑定实际字节身份：6 raw、6 ray 的 frozen F64 参数，base Actor、固定 eta teacher 程序、接口/资格 helper、主脚本与所有执行依赖。标签名称和 `frozen_before_new_entropy=true` 本身不能代替这份内容身份清单。协议已提供多个基础 source pins；其余应由即将完成的主脚本在 entropy 前记录与断言。

## 4. 评价与 bootstrap 的边界

所有 public worlds 先落盘、随后全部 graphs、再运行 Actor，有助于把抽样与策略输出分离。行动必须只根据允许的 learned 观测形成；同一 frozen action policy 再用 independent law 评价。fixed-eta teacher 也应采用协议规定的 learned-law 策略，不在 independent 分支另求一个更优 teacher 后仍混作同一标签。

4000 次 stratified paired bootstrap 应在每次 replicate 中于各域内重采样世界索引，并对同一比较的编辑与基线使用相同索引；如果输出跨标签的配对分析，同一 replicate 应复用同一组世界索引。它提供的是近似、逐项 descriptive percentile 区间，不应与 Hoeffding 的 simultaneous family 保证混为一谈。

冻结15标签后不依据 fresh 指标重选参数，允许同时展示 raw 与 ray、两种 laws、pooled 与分域结果。展示范围可以大于正式总体推断范围，但表头必须说明。

## 5. Matched Adam wrapper 的附加只读检查

另读到 `ndu_ray_search/matched_control.py`，SHA256 `c4525f09324b30e50b31a41d23055bbdb191fcbcfc4bbe831bfd0a1275d1b7bb`；对应协议 SHA256 `01d6dcab334578379a83013e390784b71f7491a9a8f6bb52275cbf138b395aec`。

其 search 分支在第40行直接复用已审阅的 `sweep`，第45行使用同样的精确 rational 乘积到 F64 的冻结方法；它没有引入新的拟合步骤。该协议明确控制是在已观察 direct-ray 结果后设计，且端点先前各有4096步 surrogate 梯度。这支持配对开发控制的表述，不支持声称 Adam 从未训练或作新 holdout。

本条未审阅 `evaluate.py` 的执行实现，也没有核对 matched run 的最终 INTENT/结果身份；三条 direct ray 的已完成审阅见 `RAY_SEARCH_REVIEW.zh.md`。不能将 wrapper 的简单复用检查当作 fresh 完整代码审计。
