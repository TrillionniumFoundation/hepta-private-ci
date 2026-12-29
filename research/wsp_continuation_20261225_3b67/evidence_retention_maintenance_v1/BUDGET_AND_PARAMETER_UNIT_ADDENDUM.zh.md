# 独立文字增补：159 F64 字与继承风险预算

本增补对应 main `d6fe5ded0b7c7e4f018f4d1b359e344b790a3783` 的 `law_mixture_robustness/DERIVATION.zh.md`。原推导、原 Fraction、已保存结果和独审原件全部保留；本文件不替换原文，不运行 PMF、模型、优化或资格。文件级身份见 `WORDING_SOURCE_PINS.json`。

## 1. 参数单位

原首段写“159 字节”，该单位不正确。实际合同是 **159 个 F64LE 字，即 1,272 bytes**。同一提交的 `joint_source_bundle/reference/codec.py` 对参数/特征/父分数的长度严格检查为 `(1272, 424, 48)`，并报告 `159/53/6 F64LE words`。

因此应读作“不会修改原 K、159 个 F64 参数字及 continuation”。代码没有把 159 bytes 当成完整参数载入，本增补不改变参数字节、模型身份或执行账本。也不把根硬币的随机策略证明扩张成这 159 个参数的全局实现性证明。

## 2. 风险预算不是某个单一 F64 的精确值

保留预算原分数：

\[
B=\frac{75660473739824333}{72057594037927936}.
\]

分母是 \(2^{56}\)，分子是奇数，而且 \(1<B<2\)。该区间中 binary64 可表示数的步长为 \(2^{-52}\)。若 B 是一个 binary64 的精确实数值，其约分后分母至多为 \(2^{52}\)，与这里奇数分子/\(2^{56}\) 矛盾。因此原文“原始 F64 值对应的精确分数”不能理解为 `Fraction.from_float` 或 `as_integer_ratio` 作用于一个预算 F64 的结果。

## 3. 能由原源码直接确认的来源

原 `root_coin_math/SOURCE.py` 的 `q64(record, endpoint)` 定义为 `Fraction(record['Q64'][endpoint], 1 << 64)`。资格入口读取保存的 E6 记录，先要求其 CVaR 的两个 Q64 端点相等，再令 `cap = q64(parent['CVaR'], 0)`，最后要求 cap 与协议 `baseline_CVaR` 字符串的 Fraction 完全相等。

同一提交的 `root_coin_math/PROTOCOL.public.json` 保存上述完整预算字符串，并把口径明确写为继承的精确 CVaR/调用预算。这条可见来源链支持的准确措辞是：**“从已保存 E6 风险记录中两个相等的 Q64 端点继承的精确有理预算”**。Q64 网格可以表达分母为 \(2^{56}\) 的这个数，故它与源码合同没有冲突。

这里没有进一步声称已经重新加载更早私有 PMF 并核定其每个生成步骤，也没有把预算改成 `21/20` 或四舍五入后的 F64。共同阈值下整回合 law 混合的推导继续使用原精确 Fraction；本增补只纠正来源文字，不改变其代数结论和既有结果。

## 4. 审读范围修正

首次独审检查了混合公式、风险不等式方向和公开结果身份，但未指出“单一 F64”的精确来源措辞问题。后续独立数学审读给出二进制网格反证，本轮再按不可变提交只读核定上述 Q64 来源。原审读文件和原 ZIP 均不覆盖，新增本文件保留这次范围修正。没有据此宣称全局 NDU、全模型训练最优性或生产故障已解决。

## 固定来源

所有链接指向同一不可变提交：

- [law mixture 原推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/law_mixture_robustness/DERIVATION.zh.md)。
- [实际参数 codec](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/joint_source_bundle/reference/codec.py)。
- [Q64 预算来源代码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/root_coin_math/SOURCE.py)。
- [原预算公开协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/root_coin_math/PROTOCOL.public.json)。
