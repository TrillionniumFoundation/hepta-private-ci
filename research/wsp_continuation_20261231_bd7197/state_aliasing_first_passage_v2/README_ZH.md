# 状态信息缺失与单步 NDU：已审解析下界

[主命题](PROPOSITION_ZH.md)与[单步 NDU 扩展](NDU_SINGLE_STEP_EXTENSION_ZH.md)分别证明 expected-action Q gap 与真实随机支付的 NDU regret，下游输入相同而最佳动作相反时，任意下游权重搜索仍有正下界。修订独审通过，原 v1 实际审查文本、额外 LF 身份及三项澄清保留。

在已知四相位首达反例中，两种历史属于同一生成律：初始观察 C 后令相位 X0=C，压缩状态丢弃 C。首达概率差为 u exp(-u)。风险中性平均 regret 的精确值是 u exp(-u)/4；当前有限 beta、正 Delta 的单步 NDU 通过支付方差另证正下界，未把非线性 NDU 当线性混合。H 逆映射的 gap 界使用导数上界。

这些结果说明状态恢复应先于下游调参。它们允许上游 encoder/core 编辑改变信息前提，并不认定实际 Pocket 已发生此碰撞，也不证明一般多期全局 NDU 的最优策略。此包是解析证明与独审，没有新的模型、梯度、RNG 或市场执行。

- 当前正文及 REVIEW_HISTORY.json 是 Root 的 v2 原字。
- independent_review_v1 保留审查员实际观察到的 v1（各多一个 LF）。history/v1_canonical 保留 Root 当时 canonical 原字。
- independent_review_v2 保留本次增量独审及其观察文本；复制是审查身份保全，Git 相同 blob 共用存储。
