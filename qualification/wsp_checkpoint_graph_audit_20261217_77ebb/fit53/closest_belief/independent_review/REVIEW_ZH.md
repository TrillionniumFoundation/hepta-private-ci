# closest-Belief QP 独立数学复核

## 结论

**通过。** 对被冻结的 5290×49 binary64 系数矩阵，将每个存储值解释为精确二进有理数，独立 Fraction checker 重新验证了最终 Belief49、父向量、全部原始 margin 约束、半平方距离、四个非零对偶乘子给出的下界，以及 primal-dual gap 的精确恒等式。没有运行 SciPy、Actor、模型 forward 或原生 utility；没有读取原 32 个 test worlds、抽 seed 或改模型。

这证明的是固定正 margin 的最小改动凸 QP，不能扩张成完整 Hepta Neuron / Q147 策略已经安全，也不是新校准、NDU 或泛化成绩。完整输入身份见 INDEPENDENT_VERIFICATION.json。

## 1. 问题与正确的对偶

设缓存 signed-hidden 矩阵为 \(A\in\mathbb R^{5290\times49}\)，原父 Belief 为 \(c\)，待检查向量为 \(b\)，冻结阈值为

\[
t=2^{-18}=4m,\qquad m=2^{-20}.
\]

被认证的凸问题是

\[
v_*=\min_{Ab\ge t\mathbf1}\frac12\|b-c\|_2^2.
\]

原脚本还检查最终向量落在半径 4 的 head trust ball 内；SLSQP 的显式约束只有线性不等式。对本次认证没有漏洞：已得到范数小于 4 的可行点，而无半径限制的最优点不会比这个点离父向量更远，所以加入半径 4 不改变该 QP 的最优点。这个半径属于声明的 196-head 编辑族；固定的上游 charge-column 删除结构不在这次 49 维改动范数内。

对任意非负 \(\lambda\)，拉格朗日函数

\[
L(b,\lambda)=\frac12\|b-c\|^2+\lambda^\top(t\mathbf1-Ab)
\]

在 \(b=c+A^\top\lambda\) 处取得无约束最小值。因此

\[
d(\lambda)=t\mathbf1^\top\lambda-c^\top A^\top\lambda
-\frac12\|A^\top\lambda\|^2
\le v_*.
\]

任何非负乘子都给有效下界，不要求 SLSQP 正确声明收敛，也不要求乘子恰好是对偶最优解。原脚本对原始 \(t\) 计算下界，未把数值求解阶段的辅助 tightening 偷换进证书。本次原始 multipliers 全部非负，只有四个非零，clipping 没有改变它们。

独立 checker 使用不同的求和分组重新计算，并精确验证

\[
f(b)-d(\lambda)=
\frac12\|(b-c)-A^\top\lambda\|^2+
\lambda^\top(Ab-t\mathbf1).
\]

右边两项均非负；第一项是 stationarity 残差，第二项是互补 slack。这既检查了对偶符号，也检查了 gap 的计算方向。

## 2. 数值结论与精确意义

| 项目 | 结果 |
|---|---:|
| 最终半平方距离 \(f(b)\) | 约 0.000131162987813100538 |
| 精确可行对偶给出的下界 \(d(\lambda)\) | 约 0.000131162984845038165 |
| 上界 \(f(b)-d(\lambda)\) | 约 \(2.9680623824745813\times10^{-12}\) |
| Belief 改动平方范数 | 约 0.000262325975626201077 |
| Belief 改动范数 | 约 0.016196480346859346 |
| 固定 margin QP 最优点的距离上界 | \(2.437\times10^{-6}\) |

表中小数用于阅读，所有有效判定使用报告中的 Fraction，而不是这些舍入小数。

由于目标 1-强凸且可行域闭凸，最优点 \(b_*\) 唯一。投影的最优性条件给出

\[
\frac12\|b-b_*\|^2\le f(b)-v_*\le f(b)-d(\lambda).
\]

checker 以 Fraction 核验了 \((2437/10^9)^2\ge2[f(b)-d(\lambda)]\)，所以最后一行是向上保守的参数距离证书。仍不应把该向量叫作“精确最优解”。

**辅助紧化约束没有全部精确满足。** 数值求解使用 \(t+2^{-32}\)，但最终解的最小精确紧化 slack 为

\[
-\frac{847047468050893781}{20769187434139310514121985316880384}
\approx-4.08\times10^{-17}.
\]

原阈值 \(t\) 的最小 slack 则严格为正。原协议的最终 Fraction 判定与对偶均使用 \(t\)，故原 QP 的证书成立；不能据此宣称辅助紧化的所有约束也被精确满足。

## 3. 5290 条约束的必要性范围

独立核验重新绑定了 signed matrix 与已保全的设计数据：

- 5290 个 representation groups，共覆盖 9180 个成员状态。
- 3262 组唯一共同 safe 动作为 action 4，2028 组为 action 5。
- 每组内存储的 hidden49 与 legal mask 逐字相同。
- 每个成员的 STOP 与要求的 terminal 都合法。
- 从已保全 metadata 重新求交，组内共同 safe 集确实是相应单元素。
- 每一 signed row 与第一成员 hidden 的正负版本逐字相符。

这里重新检查的是已保全 safe metadata 的一致性，没有重新运行 world 或重算两种 law 的 safe 值。缓存总计 13452 行，phase 为 old 368、train 5984、validation 7100；成员筛选没有引入原 32 个 test worlds。

在该固定图中 STOP 的分数是 0、ID 最低，两个 terminal 的分数为 \(\pm\tanh(z/2)\)。如果一个组要在所有成员状态中选择唯一共同 safe terminal，则相应 signed logit 必须严格为正，否则 STOP 会胜出或赢得平局。因为 hidden 和 mask 相同，模型不能通过这两者在组内挑选不同动作。

但必须分清：

1. **严格正符号**是这个声明的 all-state / common-safe 保障的必要条件。
2. **\(Ab\ge4m\)** 是为了给正 score margin 留余量而加强的设计条件，不是所有真实安全策略必须满足的阈值。
3. 即使所有这些符号都满足，WAIT / READ / REPAIR 的 Q 值仍可能高于 safe terminal；Q147 尚需独立验证。
4. all-state 保障覆盖未必会被新策略访问的状态；它比只要求起点 episode 安全更强。
5. 此 QP 的下界不能当作所有可能安全策略、全部 nonlinear196 编辑或所有首层表示修改的全局最小距离。

为独立核对 score margin，没有调用原 exp / tanh 编译器。用 \(x\ge0\) 时

\[
\tanh x\ge x-\frac{x^3}{3}
\]

即可证明 \(\tanh(t/2)>m\)：该不等式来自 \(\tanh x\le x\) 与导数比较，代入 \(t=4m\) 后用 Fraction 精确检查。因此当前 \(4m\) 条件确实足够产生所需的实数 terminal-vs-STOP margin，但它是保守加强。

## 4. 实数证书与浮点执行

本次所有 Fraction 判定把**已经存储的 binary64 hidden 与参数**当作精确实数。它认证的是这个明确有限矩阵问题。

没有由此证明实际运行时会逐位重现 hidden，也没有核验某个具体 BLAS / Python dot 的累计舍入、sigmoid / tanh 实现、重算后的合法 mask 或最终 argmax tie 语义。后续完整 Q 候选仍须绑定实际执行路径及数值语义；尤其不能把实数中的极小严格差自动升级为实际浮点排序证明。

下一阶段固定 Belief 后设计 Q 的证书可以复用该向量及输入 SHA，但必须保留其 norm 开销与 Q 的总预算约束。不能因为 Belief 已近最优就认定一个局部选取的 safe witness、Q147 解或共同策略已最优。

## 5. 复核文件及执行

独立脚本：check_closest_belief.py。

实际命令：

    python check_closest_belief.py \
      --input-root /workspace/scratch/77ebb15844ef/joint196_repair \
      --output /workspace/scratch/77ebb15844ef/closest_belief_independent_review/INDEPENDENT_VERIFICATION.json

本次实际退出码 0，检查结果 PASS，结果 SHA256：

    38481ae8618f3c01655cc1f3f5380168f629fe9c78cfed3a4aade5ab6c412f2a

关键输入 SHA256：

| 输入 | SHA256 |
|---|---|
| CLOSEST_BELIEF_PROTOCOL_FROZEN.json | 71315961a0d09dbb4e700d198e01eaa793d10bb182ca88950303965cd268cf6a |
| src/solve_closest_belief.py | 787762eb097101d08907fd3d8a398105fa23892f07777543c2948a1cd18a385b |
| closest_belief_v1/RESULT.json | 52f348ccfc7d5b936c95ad8d564ce0ebbac552219b956ea9b0858f1c206705a4 |
| closest_belief_v1/QP_OUTPUT.npz | b50bdf2f1c7588f30e60468a408dc7ddb6a7274e9ecdc58de9c3e55ae5f7a987 |
| SINGLETON_SAFE_SIGNED_H.npy | 227fb26fd10d3afc35dd8a841137aea398f089196ab8cf43733e2ac710f0598c |

所有来源均为当前任务已存在、按 SHA 固定的文件；没有修改原协议、优化器脚本、QP 输出或旧负结果。
