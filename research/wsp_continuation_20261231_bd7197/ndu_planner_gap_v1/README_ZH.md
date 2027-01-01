# NDU planner 的界、停止与严格增益

本包保留原19文件及原freeze，并以 [修正正文](independent_review/reviewed/THEOREM_AND_STOPPING_RULE.r2.md) 为当前数学版本；[独立审查](independent_review/INDEPENDENT_SOURCE_REVIEW.json) 与 [Root复核](root_review/REVIEW_CORRECTED.json) 均绑定它。修正仅显式要求概率上界非负并在生存概率乘积前截到[0,1]，原正文没有被覆盖。

完整覆盖的外层半径、Bellman残差、参数可实现性、候选与全类payoff误差、cluster联合事件分别记账。优化gap与指定child严格改善单独判定，UNKNOWN不变成0。SUPPORT_ONLY只使用独立真实收益支持界。4096项/256bit输入不是任意运行时间或native u512资格。

有限24例runner正在准备，当前模块及24病例均未数值执行；数学源审不代表真实金融收益或生产采用。
