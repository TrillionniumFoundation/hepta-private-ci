# 2026-12-26 13:07 UTC 主线检查与混合风险

[上次](UPDATE26.md) · [本次树](main27.json) · [主线变更](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d41e7663870ad0cdebbdacc98a1d11986b31911c) · [独立复算](wsp27_review.py) · [结果](wsp27_review.json) · [测试](test_wsp27_review.py)

Hepta 主线在 research 增加四项。按上次根树逐项更新并重建得到 20,267 个文件路径、19,312 个文件对象和 2,762 个目录（含根），与远端根树 0c1501d2a71db3732463a9ca3546c80bf6b7126c 一致。Chain 主线仍为 660e56ddb933c9a30740599d86ea932d07dc6f5e。Hepta 并行线的[无条件秩一投影预案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd3f1544f3a7737b0b9ba5deb5f37a62eb4efe92/research/cell_utility/budget159/stopping/nonlinear/folds/projection/shift/PLAN.md)要在模型内部写入，[本线动作适配器](FACE.md)由宿主启用。两者的保留条件不同。Chain 的[独立文件容量复查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/428c912e5ef95f53b3475158be56f861d7c8c4a1/qualification/trajectory-useful-learning/public_fit_next.md)在 431 个引用下仍至多 31/60。

## 原目标和另一种检查

[上游证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d41e7663870ad0cdebbdacc98a1d11986b31911c/research/wsp_continuation_20261226_e044/root_theory/SAFE_ACTION_WEIGHT_EDITING.zh.md)的 J 为平均净回报 R 减去最差 5% 的平均损失乘 1/4，再减去包括终止在内的平均动作数 N 乘 1/100。先固定整个混合基线的一个最优损失阈值 η。此时

$$F_η=E[R-5(-R-η)_+]-E[N]/100-η/4.$$

J 是 F 对 η 的上包络。基线 J 等于这条支撑函数，候选 J 至少达到候选在同一阈值的 F。只约束旧策略访问过的状态会遗漏候选新启用的子路径。

核对清单和源文件，重跑上游脚本与发布结果逐字节一致。另将每种策略展开成 40 个等概率回报，取最小两项求尾均值。按先根后孩子的次序每次替换一个动作，比较相邻混合策略的 F。两张图都是一层子节点且兄弟互斥，替换某子节点时进入概率由候选根决定，后继仍是旧策略。每次变化恰等于该节点在候选占用下的加权优势。这项检查没有调用上游的反向规划器。

| 有限图 | 策略对 | 各项非负 | 且合计严格正 | 合计正但有负项 | J 改善而支撑变化非正 |
|---|---:|---:|---:|---:|---:|
| 三选一 | 81 | 47 | 26 | 4 | 0 |
| 二选一 | 64 | 38 | 18 | 2 | 1 |

阈值支撑和逐状态非负都是充分条件，验收未通过时不能据此断言目标必定下降。另核对 80 个平分分数向量、旧占用反例和两档费用下 +0.09、−0.41 的继续优势。没有获得新模型前向或拟合证据。

## 把原来的等权例子推广到任意分配

来源 A 在旧策略以 5%、5%、90% 得到 −3、0、1，新策略以 10%、90% 得到 −2、1。来源 B 始终得到 1。每次均为一个动作。各自按旧阈值计算的支撑增益为 1/5 和 0。设 A 的任务占比为 t。平均回报变化为 −t/20。

- 当 0≤t≤1/2，最差 5% 除 A 的低回报外仍要纳入一部分 1（边界可为零）。旧、新尾均损失分别为 5t−1 和 6t−1。目标变化为 −3t/10。
- 当 1/2≤t≤1，旧分布要补入部分 0，新分布只取 −2。旧、新尾均损失分别为 3t 和 2。目标变化为 (7t−5)/10。

因此 **0<t<5/7 时合并退步**，在等权时最差，J 从 0.49 变成 0.34。对 141 个等距有理点逐个展开并排序，99 点为负，两个零点正好是 0 和 5/7。区间来自分段推导。若只把单个来源的增益凭据加在一起，端点都能通过，却会在上面的整个区间误判。

令 ROOT27 指向该提交的 research/wsp_continuation_20261226_e044/root_theory。

~~~sh
(cd "$ROOT27" && python3 -I -B verify_safe_improvement.py | cmp - EXACT_QUALIFICATION.json)
python3 -B -m unittest test_wsp27_review
python3 -B wsp27_review.py "$ROOT27" | cmp - wsp27_review.json
~~~
