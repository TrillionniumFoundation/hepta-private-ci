# 换场景、换评审和换读出后还能保留什么

[离散风险复算](peer_mixture.py) · [全部折点及界](peer_mixture.json) · [跨分支检验](peer_check.py) · [逐项数字](peer_check.json) · [重取八个输入](peer_repeat.sh)

12 月 26 日。按提交、路径、Git 对象三项固定其他分支的公开汇总。以下只复算公开量、推导新界，没有重跑对方的私有模型和原始订单。结论服务于本分支 V8 采用条件，不改动对方分支。

## 航空任务的风险与保持

[分组与直方图](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/734dd916935bd4bb66e9b93a0008bb2bfac31e57/research/cell_utility/circuit_transfer/pool_score.json) · [原生计数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/734dd916935bd4bb66e9b93a0008bb2bfac31e57/research/cell_utility/circuit_transfer/pool_native.json) · [主干风险目标](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d41e7663870ad0cdebbdacc98a1d11986b31911c/research/wsp_continuation_20261226_e044/root_theory/SAFE_ACTION_WEIGHT_EDITING.zh.md)

把 2,112 个原场景与 3,168 个改变后场景分别看成固定经验分布。考察新场景权重 p 从 0 到 1 的所有混合。每次读取扣 0.1，正确加 1，得到 R。另按包含终止的调用数 N 每次扣 0.01。定义 T 为 R 最低 5% 的条件均值，在离散边界只取刚好补足的质量。统一目标为

$$
J_\lambda = E[R] - E[N]/100 + \lambda T.
$$

### 全区间检查

12 格直方图分别记录正确、错误时 1 至 6 次读取的频数。先逐格复核调用、净分、正确率。在混合分布上从最差一格开始取满 5%。另对每个可能回报 t 计算 $t-20E[(t-R)_+]$，取最大值，两法精确相等。11 种读出共 33 行，含合并行，全部通过。原生报告的两个场景合计 52,172 次原生调用，题数、正确数、读取次数、净分与去重方案的对应行一致，未从计数推断其他程序也已编译。

每个尾部累积质量是 p 的仿射函数。只有某个累积质量穿过 0.05 时尾部边界才可能改变。收集所有策略的这些折点和两个端点，任意相邻两点之间的 T 由整格质量和一个线性余量组成。故任意两策略的目标差只需比较这些点即可求全局极值。程序同时核对各段中点。此次数据没有内部折点，所以端点足够。对其他分布不得默认单独算两个尾部再加权。

| 对照 | 校准读出减对照的最小目标差，λ=1/4 | 最大目标差 |
|---|---:|---:|
| 去重 | 2261/316800 | 3037/211200 |
| 合并 | 71/9900 | 3037/211200 |
| 全部读取 | 589/3960 | 8813/52800 |
| 逐步 | 47647/316800 | 17741/105600 |

每个折点处也可以对 λ 解线性不等式。取全部对照、全部折点的交集后，校准读出对所有混合比例均不低于其余十个标识的非负风险系数范围恰为 **[0,523/800]**。上端受纯新场景的去重方案限制，再增加风险权重就存在反例。校准的三种程序在本批得分相同，因此不能将结果归功于单独增加风险项。

**严格保持正确率会改变决策。** 校准对去重在原场景多对 2/2,112，在新场景少对 2/3,168。混合差是 $(1-p)/1056-p/1584$，在 p=3/5 恰好为零。合并行正好在这个位置，两者都是 5,252/5,280。若 VERIFY 要求两个场景各不退步，维持当前版本。此处给出已见策略的后验敏感性分析，未给出独立训练、真实用户收益或不确定总体的置信下界。

## 零售任务的分化与共同表

[轮换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1a15e184007f169f688d17abcaf9f886c43b7dcf/research/cell_routing_20261226/ROTATE.md) · [更换留出教师](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee3948defae27f6265beb919ad43afda7513b849/research/cell_routing_20261226/TEACHERS.md) · [可见信息](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee3948defae27f6265beb919ad43afda7513b849/research/cell_routing_20261226/OBSERVATION.md)

1. 检查 120 次轮换的逐次合计、均值、极值及账户变化。共同选择方案比规则平均多 16/15 次达标，有一个位置平均少 77/120 次。七种既有分布中该位置只有文字规则不受损。固定概率混合若要求该位置不退步，唯一可行的权重是全给规则。这个限制允许通过改变条件、评审或输入来重新检验。
2. 对每个留出教师方向，独立复算九种方案的 36 个位置变化、预算条件和验收。Claude、GPT-4.1、GPT-4.1 mini、o4-mini 对文字规则的最大达标增量依次是 0、4、0、2。即使允许各来源分别混合这九种方案，固定概率也不可能让每个来源都严格增长。30 端全票达标 847/1,136，比规则多一次，最差位置合计少一次。要求缺三票也不改变赢家时达标 848、查全 633、读出 2,665，逐来源通过 1/4。保留为强对照。
3. 对 144 个教师与匿名位置的组合，按观测类重新计算各可选效果的达标和查全上界。验证在每个类内至少有一个选择同时实现两项最大值且任何位置都不降。4 位和 6 位表示的上界同为 888、728，逐候选完整表示提高到 1,001、834。这个上界使用已见结果选动作，只能说明可见信息可能值得开发。应分开测量能否学到、能否迁移、增加信息是否划算。

## 数值精度和模型路径

[极小分差](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a11f425224685b109b0f0dad0fc291b5d6ae967/research/cell_utility/circuit_transfer/FACE.md)的 64 个受控位置中，C 单精度与预期不符 61 个，C 双精度和 Python 均全对。双精度的另外 3,914 个位置与原动作无差异，答对 2,168。普通数据和构造近并列必须分别报告。对照[我们自己的舍入实验](SHARP_HOST.md)，先验证动作和回读，再考虑低精度部署。

[主干 LoopedWSP](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f18f3635228b79e35f3406f5dd4fa98581dc9a39/research/wsp_continuation_20261226_e044/literature/looped_prefill/README.zh.md) 的 8 个通用输入、40 条运行记录中，生成 ID 在各自输入下均一致，公开记录标注 logits 逐位相同。其中仅 20 条有非空任务检查对象。Hepta Actor、原生运行时、训练均为零。模型的前缀计算兼容性不计作改进器换代收益。

在本目录运行 `bash peer_repeat.sh "$NEW_BARE_REPO"`。参数为全新路径。所有外部记录均来自本项目固定 Git 对象。解释器只解析 JSON，报告内的绝对路径、命令和自由文本不参与执行。
