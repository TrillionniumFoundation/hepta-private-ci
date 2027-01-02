# 封稿前固定增量：语音权重候选与 receipt 信息时钟

本次只读核对并行提交 ced150c0、c1a79e58 与 03695343，没有新模型运行、权重修改或实验。这些增量保留为各自固定版本的成果，不并入本轮助手直接填写权重的计数。

## 解析语音最后层：冻结候选

[c1a79e58 协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c1a79e58f837f211ab0cdb3fd33ae38228bb5fa1/research/ndu_portfolio_continuation_20261229/analytic_speech_readout_20270101/PROTOCOL_AND_DERIVATION_ZH.md)冻结原 encoder、HCSN 主干和第一读出层，用训练集 hidden/PCM 对最后 4096×64 权重及4096个bias做带有效长度的ridge拟合，共266240系数。四个正ridge系数对应候选，加原层和静音层；train/validation真实PCM双门之后按validation的既有128原子mixture NDU选择，test前封存选择，实际写入后重新检查完整前向，失败精确回滚。

标准化折回原层，不增加输入通道。无BP不等于无数据拟合；这一候选的知识来源仍是已有训练权重和样本。[SOURCE_FREEZE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c1a79e58f837f211ab0cdb3fd33ae38228bb5fa1/research/ndu_portfolio_continuation_20261229/analytic_speech_readout_20270101/SOURCE_FREEZE.json)锁定33原源+3新源，静态数学审阅通过；指定提交没有真实语音RESULT，不能登记为语音已优于静音、可懂语音或共同语义已完成。

## 允许观察的信息时钟

[原推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ced150c0a4682253541e6557a59d66e485e83534/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/theory/PENDING_RECEIPT_INFORMATION_CLOCK_ZH.md)以权威receipt何时对指定observer可见为信息边界。pending消元保留同一联合律的survival条件概率、每层原H逆/Phi递归、费用结算位置和receipt后继续值；它不是把时长先折扣后做一次风险聚合。

两槽反例的原递归值为−sqrt(17)/32；折扣后单次风险聚合为(4−sqrt(65))/32，已改变目标。把相同终值留到最后一槽揭示，则为−(2+sqrt(5))/32。因而比较编辑收益时，还要保持相同observer、信息揭示时点和风险时钟。恢复后若deadline或费用改变，原继续值保持命题的条件也会改变。

当前同步PaidQuery没有中途外部观察，数据库中的事务pending不能直接解释成已校准的物理存活证据。神经元model-time、物理年龄、机械作用钟和observer信息时钟必须显式绑定，不可互相替代。

## 已执行的有限数值结果

[03695343 数值报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0369534397f61a0997ebd2a292b5a264c43863ee/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/theory/PENDING_NUMERIC_READOUT_ZH.md)与[原RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0369534397f61a0997ebd2a292b5a264c43863ee/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/theory/PENDING_NUMERIC_RESULT.json)记录8个固定案例首次通过，80位Decimal中完整observer树与pending消元根值逐案相同；最大全部标量残差6.99E−78，固定阈值1E−55。实际科学调用一次，exit0，无重试，源码前后身份相同。

两条路径共享Phi/H标量算术；没有向外舍入区间保证。neural/native/owner调用均为0，没有异步生产执行或自然条件律验证。它闭合有限信息结构与费用位置的一致性，不替代真实语音、开放多模态质量或设备任务。

以上增量继续支持双状态共享主干、任务所需持久状态、局部联合后验与既有owner的路线；共同语义、异步真实观察和持续自主编辑净收益仍需各自的证据。
