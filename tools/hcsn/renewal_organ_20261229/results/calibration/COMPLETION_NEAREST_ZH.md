# 有限名册中缺失标签的整数最短距离

主仓从 [9acbef0c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9acbef0c7fe035da85d398b96eb98e8d5bed498c) 到 [31c959d1](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/31c959d1f5e25e6bd8399aba1e321dad7fbd489d) 增补[两件](completion_delta.json)。[作者附记](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31c959d1f5e25e6bd8399aba1e321dad7fbd489d/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/law_constrained_ndu_training_v2/COMPLETION_GEOMETRY_CLARIFICATION_V1_ZH.md)指出有限样本可补成的频率集合 D 与其连续凸包 C 的最短距离一般不同。这里直接计算离 D 的总变差极值，并给出一个达到各极值的整数向量。仅限已确认发生的 n 个抽样，每个未决结果可以任取 K 类之一，彼此没有额外限制。

## 最少补多少

假定 $n\ge1$，已知计数为 $k_i$，还缺 $m=n-\sum k_i$，预测向量 $q_i=a_i/d$，其中 $d=\sum a_i>0$。两分布总质量相同，所以总变差可用正部总和。为避免误差，把距离都乘上 $nd$。设

$$
u_i=n a_i-d k_i,\quad L=\sum_i(-u_i)_+,\quad
(u_i)_+=d f_i+r_i,\quad 0\le r_i<d .
$$

$L$ 就是连续最小距离的分子。给第 i 类追加第一个直至第 $f_i$ 个计数时，正超额不变。再加一个的代价为 $d-r_i$，此后每个代价为 d。边际代价不降，若能用更便宜的尚未取用计数替换更贵的末次计数，就严格改进。先分配不超出的份额，够用即止。若 $R=m-\sum f_i>0$，取余数最大的 R 类各一次。因为 $\sum r_i=dR+L<Kd$，必有 $R<K$。最小分子为

$$
L+dR-\sum_{i\text{ 属前 }R}r_i .
$$

$R\le0$ 时直接取 L。距离最大值在把缺失计数全部给同一类时取得。确实，每个完整计数都是这些顶点的凸组合，距离为凸函数，且各顶点自身可实现。最大分子等于 $L+\max_i(dm-(u_i)_+)_+$。若 $m=0$ 两端一致。这把[此前逐子集公式](CALIBRATION_TIGHT_ZH.md)中半径零的最远点求解降到线性，最近点最多需按余数排序。半径大于零时，如只问 q 到 D 的各个连续 TV 邻域并集的最短距离，可从最近补全沿连线移向 q，得到 $(d_{\rm TV}(q,D)-\epsilon)_+$。

## 最坏放宽误差

前 R 项均值至少为全体均值，故距离增量至多

$$
\frac{R((K-R)d-L)}{Knd}
\ \le\ \frac{\lfloor K^2/4\rfloor}{Kn}.
$$

当 $n\ge R=\lfloor K/2\rfloor$、无已知计数时，令各 $nq_i$ 的小数部分都为 $R/K$，再把 $n-R$ 全部加到第一项。所有余数相同且 L 为零，恰好取等。这个界适用于有限经验频率，不能要求未知真实分布也必须是 n 分之一的倍数。上游使用 C 的覆盖论证不受影响。若不同样本有不同的可选标签或整段必须相容，贪心结论需要重新证明。

## 可重放实验

[求解程序](completion_nearest.cjs)使用整数，[独立枚举和应用](completion_test.cjs)直接按绝对值和的一半计算所有补全。[结果](completion_test.json)共 232,093 个输入和 1,355,999 个补全。对 1 至 4 类取 n 至 6、d 至 7，对 5 类取 n 至 4、d 至 5，穷举已知计数和预测分子。20,986 组的最小距离比连续值严格大，其中 11,160 组连续值为零。2 至 64 类全部检验等号构造，另含 6 组从 32 到 2048 位样例和 10 次预期拒绝。

在[已评分数据](../blocks/WORLD_RESULT_ZH.md)上做事后遮蔽演示。按编辑相对初版的胜、平、负统计。用 TRAIN 的经验占比为 q，用 dev 为已知计数，暂遮 test，最后对照已公布合计。两种单位的连续最小值均为零。

|计数单位|TRAIN|已知|最近补全后的总计数|最小 TV|实际 TV|
|---|---|---|---|---|---|
|世界|46、122、0|7、17、0|20、52、0|48 / 12096|792 / 12096|
|单句|97、23288、0|16、3554、0|41、9889、0|4425 / 232213050|74580 / 232213050|

按世界实际为 15、57、0。按单句实际为 38、9892、0。[其余八项](completion_test.json)覆盖半径减半、正确无碰撞、落点与主体。整数下界只解释预测与实际差异的一部分。没有用留出反馈改变策略，也没有把未知标注当作损失、把这些相关句子当作独立抽样或把几何相容当作生产批准。

在本目录用 `node completion_test.cjs` 复算，并将输出与结果逐字节比较。本次在 V8 中执行同一计算和枚举主体，输入的两个聚合文件按固定 SHA256 复核。Node 文件入口另列。
