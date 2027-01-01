# 七臂过滤器 v2 最小差分闭合

完整读回 v1→v2 差分及修改后的阶段段落；静态核全部16源pin，只有filter_pipeline.py和prepare_protocol.py改变，其余14源原字未变。协议16,404 B，SHA256 `2545819599e325ac68fb4ea6dad13d989a021b20a449658a9b1cccbb5d672235`。

原指问题已闭合：候选先由Writer封存，再在own/risk/PMF路径仍未加入allowed时逐件执行原1239次完整bytes/SHA读回，缓存538,888 B；明确核177×7缓存轴及531评价路径仍关闭，然后才开放评价。评价只消费缓存的候选字节并逐状态重核原joint gate，未新增读次数、世界、策略、PMF、模型或预算。原seal两次读回与3390总读调用保持。

hinge质量字段已机械更名为increase_forbidden，与原数学delta≤0一致；未加强为严格负。其余候选规则、全部16来源、合成参照、固定eta、失败保留和资源合同不变。未发现新执行前阻断；与v1完整独审一并解释，不能将此静审当作合成资格或收益通过。

范围：只读源、AST和冻结metadata；0目标模块导入，0合成执行，0真实payload读取，0provider。
