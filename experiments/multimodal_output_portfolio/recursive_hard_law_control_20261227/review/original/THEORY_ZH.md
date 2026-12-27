# 硬输出概率控制与共享头投影的误差传播

## 固定目标及审查范围

本审查针对已冻结的 recursive_hard_law_control_20261227 实验，不修改候选，不搜索步长，不重新运行训练。compute_bounds.py 仅使用保存的十八节点 features、概率、风险、共享参数和原 B2 laws/fees 独立计算有限和及递归图。源码与保存结果绑定在 RESULT.json。

每个终端的有限硬 bundle 集合固定，外部质量 G_b 固定，eta>0 固定，定义 `r_b=exp(-eta*G_b)`、`M(q)=sum_b q_b r_b`、`H(q)=-log M(q)/eta`。目标是新的显式随机硬输出 CE profile。它不是旧确定 argmax decoder 的无缝可微替代，也不是大型自然生成器或自然 holdout 的结论。

根图记为 `F(H_1,...,H_18)`。本轮 encoder features、action policy、event law、C0 系数、固定 fees 均不变，只更新生成分布或十六个生成头参数。所有单调性和投影界都以这些条件为前提。

## 命题一：全联合分布的 KL proximal 步

给定旧分布 q，且其支持上 q_b>0，tau>0。定义

`q_plus_b = q_b exp(-tau*r_b) / sum_c q_c exp(-tau*r_c)`。

它唯一最小化 `sum_b p_b r_b + KL(p||q)/tau`。证明是将该目标写成 `KL(p||q_plus)/tau - log Z/tau`。把可行旧分布 q 代入即可得：

`M(q_plus) + KL(q_plus||q)/tau <= M(q)`。

所以 H(q_plus)>=H(q)，r 在旧支持不恒定时严格增加。旧分布为零的位置不能通过这个更新获得正质量；本次完整十六 bundle 支持均为正。

这里的方向来自负风险矩 `-r`。风险后验 `q_tilt=q*r/M(q)` 是求导时强调坏尾部的 credit 权重，不能直接作为生成训练的目标分布。事实上：

`M(q_tilt)=E_q[r^2]/E_q[r]=M(q)+Var_q(r)/M(q)`。

只要质量非恒定，M 增加、CE 降低。冻结研究保留了这个方向错误的完整负对照，根 NDU 下降约 0.002503840651。

## 命题二：product 族的顺序坐标更新

令四个模态 bit 的生成律为 product Bernoulli(p_0,...,p_3)。固定其他三坐标时，记 `a_1=E[r|b_m=1]`、`a_0=E[r|b_m=0]`。该坐标的风险矩是 `(1-p_m)*a_0+p_m*a_1`，而新旧联合律的 KL 正好等于该 Bernoulli 坐标的 KL。因此同样的 proximal 问题有闭式解：

`p_m_plus=sigmoid(logit(p_m)-tau*(a_1-a_0))`。

按 0,1,2,3 顺序更新，每一步都用已经更新的其他坐标重新计算 conditional risks。每一步的风险矩不增，整轮终端 CE 不降。这不是对旧 conditional risks 做并行 Jacobi 更新的定理，也不声称 product 族中的全局最优；联合 min-quality 耦合不能拆成四个独立 CE。

源码 product_sweep 的重算顺序正确，使用十六个联合 bundle 的完整风险表。联合 q_plus 一般不是 product 分布，所以前两个候选所处的可行集不同，不能直接宣称同模型容量下的算法优越。

## 命题三：固定两原子 cubic/tanh C0 的共同盒单调性

固定归一化物理概率 q,p>0、d=x_plus-x_minus>0、rho,kappa,A>=0。C0 为唯一实根 y：

`(1+rho)*y+kappa*y^3 = q*v_minus+p*v_plus-A*tanh(Z)^2`，`Z=(v_plus-v_minus)/d`。

令 `D=1+rho+3*kappa*y^2>0`。两个子值偏导为

`C_minus=(q+2*A*tanh(Z)*sech(Z)^2/d)/D`，
`C_plus=(p-2*A*tanh(Z)*sech(Z)^2/d)/D`。

若共同子值盒宽为 L，则 `|Z|<=L/d`。由 `|tanh Z|<=|Z|` 和 `sech² Z<=1`，充分条件

`min(q,p)*d^2 - 2*A*L > 0`

保证两个偏导在整个盒内严格正。冻结脚本用 binary64 输入的 exact Fraction 检查 L=27/20（子值范围 [-0.35,1]），八个 law 的条件均满足。rho/kappa/A 非负及子值盒也必须一起检查，不能只凭某一点的 child_partials>0 推及整个候选。

同时 `C_minus+C_plus=1/D<=1/(1+rho)<=1`。因此在该凸盒上 C0 是单调、sup 范数 Lipschitz 常数至多 1/(1+rho) 的映射。固定 action/context 分布的 entropic CE 单调、现金平移等变，sup 范数 Lipschitz 常数为 1。固定费用只作平移。复合可得根 F 单调且整体 sup 范数 Lipschitz 常数至多 1。

所以前两种功能空间更新若每个终端 CE 都不降、全部输入留在共同盒内，则根 NDU 不降。改变 event law、C0 目标系数、action policy 或费用的训练步骤不在这个命题内；它们需要单独分析或完整同目标重评。

## 共享十六头的投影为什么会损失单调性

十八节点各自提出四维 target logits。每个 modality 仅共享三个固定 encoder 特征系数与一个 bias，即用一个 18×4 特征矩阵 X 拟合十八个目标增量。目标通常不在 X 的列空间；ridge 进一步引入偏差。

源码用正权 `w_jm=beta_j*p_jm*(1-p_jm)/(eta*M_j)` 最小化

`sum_j w_jm*(X_j*Delta theta_m - target_delta_jm)^2 + ridge*||Delta theta_m||^2`。

beta_j 是旧图中的递归终端 credit；正权和正规最小二乘的实现没有问题。但是这只是一个局部拟合准则，不是根 NDU 的精确等价目标。其残差、参数变化小或满秩，均不能单独推出同一根目标增加。尤其本次 target 是顺序坐标 sweep 的结果，不是全部由同一个旧 gradient 生成的自然梯度。

冻结结果实证地说明这一点：十八终端中十二个投影后低于各自 product target，其中一个甚至低于原终端。其余终端的改善仍使根 NDU 增加。必须检查根目标，不能虚报逐终端单调。

## 命题四：投影误差到终端 CE 的界

设 target 分布为 q_star、投影后的分布为 q_hat，旧固定风险表的范围为 `[r_min,r_max]`，M_star=E_q_star[r]>0。令 TV=`0.5*sum_b abs(q_hat_b-q_star_b)`。有限支持上有

`abs(M_hat-M_star) <= (r_max-r_min)*TV`。

证明可将 r 减去区间中点，再用 L1 范数；常数正好是半区间宽乘两倍 TV。于是一个只控制下降的终端界为

`H_hat >= H_star - epsilon_TV`，
`epsilon_TV = log(1+(r_max-r_min)*TV/M_star)/eta`。

对 product Bernoulli，还可使用无需枚举完整联合律的耦合上界

`TV <= 1 - product_m(1-abs(p_hat_m-p_star_m))`。

每一对单坐标采用最大耦合，全部坐标匹配的概率是右侧补量，即可证明。有限十六支持可直接精确求 TV，比这个上界更紧。扩到真实序列时，若无法计算 TV 或可靠上界，不能用有限样本的估计值充当这一严格误差界。

另一个仅需要 logits 残差的界：记 e_m=l_hat_m-l_star_m、硬质量跨度 DeltaG=G_max-G_min，则

`abs(H_hat-H_star) <= tanh(eta*DeltaG/4)/eta * sum_m abs(e_m)`。

证明：某坐标的偏导是 `(p_m-p_tilt_m)/eta`，而 tilted marginal 可写成 `sigmoid(l_m+log(a_1/a_0))`。因 conditional risk 均在 `[r_min,r_max]`，log-odds 位移绝对值至多 eta*DeltaG。两个相同 sigmoid 相隔 delta 的最大概率差为 tanh(abs(delta)/4)。沿 logits 线段积分即可得界。

若只保留 weighted ridge 残差 `R_j=sum_m w_jm*e_jm²`，进一步由 Cauchy-Schwarz 得

`epsilon_j <= c_j*sqrt((sum_m 1/w_jm)*R_j)`，`c_j=tanh(eta*DeltaG_j/4)/eta`。

本次独立脚本从实际参数重算残差，与冻结 diagnostics 的四模态 weighted_residual 之和在 1e-15 内一致。但是较粗的 logit/weighted-residual 界可能无法验收一个实际上有效的候选；失败的界也必须保留。

## 命题五：终端界到整图接受规则

设每个终端都获得下界 `H_hat_j>=H_star_j-epsilon_j`，且真实值与这些下界经固定 terminal fee 平移后都留在已认证的 C0 共同盒。由命题三：

`F(H_hat) >= F(H_star-epsilon)`。

这是在每个节点保持不等式并递归传到根的有限图比较原则，不需要把旧梯度或旧 posterior 错当成新点的精确 credit。使用一次逐层下界传播，比统一的 `F(H_star)-max_j epsilon_j` 往往紧很多。

接受规则是：固定当前外部目标 J，先计算旧根值的可信上界 U_old 和投影候选的上述下界 L_new；仅当 `L_new>U_old+declared_margin`，且盒、身份、预算约束都仍成立时接受。若没有证明级数值边界，可直接完整重评固定的 J，保留拒绝候选，并把结论标为数值实验；不能给普通 binary64 输出加上严格区间结论标签。

本次节点下界使用保存的有限风险表及参数，独立递归求值如下。所有数值都是普通 binary64 的证明公式示例，不是 向外舍入的严格区间结论。

| 路径 | 根 NDU 或保守下界 | 相对旧根变化 | 是否足够给出正的解析下界示例 |
|---|---:|---:|---|
| 原图 | 0.8202384452579122 | 0 | 基线 |
| product target | 0.8202947300441440 | +0.0000562847862318 | 功能空间更新 |
| 实际共享头投影 | 0.8202774218358015 | +0.0000389765778893 | 独立复算匹配保存结果 |
| 统一 TV 的 sup 范数界 | 0.8201640588067377 | -0.0000743864511745 | 否，过松 |
| 每终端 TV 下界经整图传播 | 0.8202537136125703 | +0.0000152683546580 | 是，待数值区间化 |
| 每终端 logit 界经整图传播 | 0.8202036056127840 | -0.0000348396451282 | 否，过松 |
| weighted-residual 界经整图传播 | 0.8201899613213607 | -0.0000484839365515 | 否，过松 |
| 仅扣实际负终端误差的下包络 | 0.8202738170266816 | +0.0000353717687693 | 是，需要精确终端重评 |

投影相对 product target 的根损失约 0.0000173082083424；最大单终端损失却约 0.0000714623653960。后者大于 product 的全局收益，解释了统一 sup 界为什么无法验收。逐节点传播保留了费用、C0 衰减和 action/context CE 结构，因此给出了有用的正下界。

这些误差界针对投影步骤本身；它们没有将新的 terminal 随机性自动接成原 FBSDE filtration，也没有证明策略在看不到的自然样本上表现相同。

## 训练、费用与外部评价的分组

外部 G、eta、recursive utility 系数、event law 语义和费用表在验收时保持固定。生成/策略参数的优化与 critic 拟合分开；critic 可拟合残差/值函数，不能把自身分数提升算作外部质量提高。偏好系数若需更新，必须作为单独、可识别、独立评价的任务；不允许通过降低 rho、kappa 或 A 等惩罚来冒充生成能力提升。

当前费用保留旧 B2 放置：Stop 减 static15，terminal fee 先进入 C0 child，current 和 dynamic_root 在 C0 外，critic 在 action CE 外，最后作 context CE。独审未发现位置错误。但新采样器、KL 更新、十八终端枚举、ridge 求解、验证和训练 rollout 的真实硬件费用未被标定进这个旧表。

因此这里闭合的是“给定固定费用的有限新目标及投影误差”的数学/实现边界，不是净资源收益。若要评价一次学习更新，应另记 `J_deployed_after-J_deployed_before - training_cost - validation_cost - storage/migration_cost`，并明确部署收益的使用次数和时间窗。不能把这些离线成本塞进某个旧 terminal fee 后继续声称原费用语义完全不变，也不能把本轮 tau=1 的 KL 步与此前 size=1/16 的参数梯度步称为等成本或等步长对照。

HIA 或原生化可以降低实际求值成本，但这个结论必须由同任务、同输入、同外部目标、实际执行费用的测量支持；语法、参数规模、单步正增益都不等于全模态大模型的全局最优训练方法。
