# 表示相容性命题：独立数学审阅

审阅对象：representation_compatibility_v1/BOUNDARY_COMPATIBILITY_QUOTIENT_ZH.md，SHA-256 408c290d1240b5b49a198ece9f831517311951c14766de46de4fb3c8d3b0e439。仅通读并重新推导，未执行其检验、未读取新数据或拟合。

1. 同 hidden 的条件必须含所有会改变确定性读出的状态。该条件下，每组 NLL=N_g H(r_g)+N_g KL(r_g||p_g)，因此乘积上确界和 argmax 最大正确数公式成立。有限 softmax 取等当且仅当每组计数分布全部严格正；任何零计数类都阻止有限 logits 精确取到上确界。互异有限点的连续 bump 实现只证明所述函数类中的可行性，不是任意固定规模网络的可行性。正文已作此区分。

2. merged 目标的梯度 N_g p_g−n_g、Hessian q_g^-1 I+λN_g C_g 以及去均值唯一最小能量代表均正确。能量每组计一次，是部署一个共同 cell 的所选代价；并非所有原网络参数化下天然相同的能量。似然重复权重仍为 N_g。L_inf<α<L(0) 给出严格可行；α=L_inf 的零梯度退化不能强行套有限乘子 KKT。正文范围准确。

3. 对不同标签的两点，pair probability≤σ(m_i)σ(−m_j)。log σ 凹性给出≤σ((m_i−m_j)/2)^2。逐坐标 Lipschitz 使 margin 差≤2L_inf d；向量 Euclidean Lipschitz 使该差≤sqrt(2)L_2 d，得到正文两个常数。完整轨迹概率≤任意两因子乘积，因此必要条件方向正确。有限阈值公式按 1/4<τ<1 使用；τ=1 已由有限 softmax 不可达覆盖。

4. τ>1/2 的完整路径门保证每步目标唯一 argmax；自由贪心重放还需要相同 tokenizer、位置、上下文和路由状态以及父 hidden 的逐步归纳，正文已列出这些条件。

没有发现阻止所列版本使用的数学错误。本审阅未宣称其源码执行、实际碰撞结果或不同范数的额外结论。
