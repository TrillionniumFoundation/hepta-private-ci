# 评分实现中的固定比较映射

本说明在12次训练完成后、任何本轮 validation 生成或评分之前写定，具体化启动前协议要求的“完整期望与实际样本分别报告”。原29行 `PROTOCOL_ZH.md` 的字节与发布身份保持不变。

对 actor_only、generator_only、initial_dynamic 三个比较者，始终使用与 joint 相同的模式。static_T 有一个固定生成规律及其实际样本，映射如下：

| joint 指标 | static_T 比较指标 | 含义 |
|---|---|---|
| stochastic 完整期望 | fixed 完整期望 | 训练目标对应的随机控制规律与固定 T 规律 |
| greedy 完整期望 | fixed 完整期望 | 确定控制、随机文本生成规律与固定 T 规律 |
| actual 实际样本 | actual 实际样本 | 同种子配方、同输入上的两条实际生成路径 |

因此预定主比较共4个比较者×3种口径=12项，不根据结果选择模式。两种 static 身份的 fixed/actual 均保留完整表；四种 dynamic 身份的 stochastic/greedy/actual 也均保留。每种先在同输入上平均三个种子，再报告359个配对差值及每类结果。

实现分为 `score.py` 与 `score_stats.py`，两个文件都纳入最终源码 freeze。为此 `eval_common.py` 仅在 SOURCES 元组增加后者；A组原稿、原清单、原静态审核和 Git 发布 `9911a1ff4e69f7ea3a5d11be0c800c204fa6d73b` 保留，新增源码和这一行依赖变化另经C组审查。该拆分不修改质量定义、费用、种子、输入、参数或训练设置。
