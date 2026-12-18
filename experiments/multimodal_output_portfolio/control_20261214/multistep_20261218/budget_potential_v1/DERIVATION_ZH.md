# 预算势变换：保留全局NDU目标的非扩张Bellman递推

## 1. 要解决的具体问题

此前指数critic已保留实际反例：原U递推的系数 \(D\exp(-\eta r)\) 可以大于1，因为计算费用使 \(r<0\)。不能用折扣 \(D<1\) 单独证明收缩。这里利用已经存在的真实预算状态，作精确的价值表示变换。它保持每条策略的全局回报排序，并在明确的费用下界下使新的递推系数不大于1。

这是对本项目全局折扣指数NDU子类的推导。势函数保持策略的思想已有Ng、Harada、Russell的ICML1999工作；指数总体回报及其平移性质也是已有风险敏感控制结构。本推导的具体用途是把物理预算、随机折扣、有效风险时钟、终端余额和critic误差放到同一公式，不能据此主张势函数或指数效用概念首创。一般递归NDU aggregator须另外核对其变换性质。

## 2. 状态、联合原子和假设

扩展状态为 \((s,B,\eta)\)，其中 \(s\) 包含任务可观察历史、各生成状态与交付义务；\(B\in[0,B_{\max}]\) 是唯一owner的真实剩余预算；\(\eta\in[0,\eta_{\max}]\) 是当前有效风险。

对每个合法动作，保留同一个联合转移原子 \((r,D,C,s',B')\)。假设

\[
 C\ge0,\qquad 0\le B'\le B-C,\qquad 0\le D\le1,\qquad -\lambda C\le r\le0,
\]
\[
 -L\le q(s_T)\le Q,\qquad \lambda,L,Q\ge0.
\]

所有量均按原子逐项成立，而不是仅在期望成立。失效调用、同刻reset与终端FINISH的费用同样计入C；如有预算销毁可以取严格 \(B'<B-C\)，不能恢复已消费余额。q在真实合法交付完成后支付，FINISH的模型调用不是免费的终端边界。

动作集合取有限注册集合或满足可测选择条件的集合；以下有限深度结果直接采用有限集合。策略依当前扩展状态选择，同一真实历史的子风险为 \(\eta'=\eta D\)。策略允许的轨迹在有限次实际决策后终止；正最小计算费给出一个充分条件，连续首达模型须另外证明此性质。

令 \(d_0=1,d_{j+1}=d_jD_j\)，原路径回报

\[
 R=\sum_{j=0}^{T-1}d_jr_j+d_Tq(s_T).
\]

由于 \(\sum C_j\le B_0\)、\(r_j\ge-\lambda C_j\)，所有合法策略都有
\(-\lambda B_0-L\le R\le Q\)。终止时刻可以随机；这里的有界性足以控制相应期望与指数矩。

## 3. 逐路径等价定理

定义预算势 \(P(B)=\lambda B+L\)，新原子收益与终端收益为

\[
 \widetilde r=r+P(B)-DP(B'),\qquad
 \widetilde q=q+P(B_T).
\]

**命题1。** 每条合法轨迹均满足
\[
 \widetilde R=R+P(B_0),\qquad
 0\le\widetilde R\le P(B_0)+Q.
\]

**证明。** 将所有原子收益乘相同前缀折扣后求和。势项为
\[
 \sum_{j<T}d_j(P(B_j)-D_jP(B_{j+1}))
 =P(B_0)-d_TP(B_T).
\]
终端加项 \(d_TP(B_T)\) 正好抵消最后一项。因此等式逐路径成立；上下界来自原R的界。不能省略终端余额修正，也不能把随机D替换为均值。证毕。

**命题2。** 每个新原子与终端收益非负：
\[
 \widetilde r\ge
 \lambda B+L-\lambda C-D[\lambda(B-C)+L]
 =(1-D)[\lambda(B-C)+L]\ge0,\quad
 \widetilde q\ge\lambda B_T\ge0.
\]
这里同时使用物理余额不增、费用下界与D的原子级约束。

初始状态固定时，平移 \(P(B_0)\) 不依赖所选策略。因此无论风险中性，还是
\(\mathrm{CE}_\eta(R)=-\log\mathbb E e^{-\eta R}/\eta\)，都有
\[
 \mathrm{CE}_\eta(\widetilde R)=P(B_0)+\mathrm{CE}_\eta(R).
\]
相同初始状态下全部策略和动作的优劣顺序完全不变；这是价值表示变化，不是事后减轻计算惩罚。它不会把已冻结的常量FINISH策略变成自适应策略。

若比较不同初始预算B，应从各自变换后的CE减回P(B)，再比较原目标。不同P(B)造成的常数差不能报告为策略收益。

## 4. 风险时钟下的新Bellman公式

定义 \(g_\eta(x)=-\operatorname{expm1}(-\eta x)/\eta\)，并取 \(g_0(x)=x\)。原值 \(U_\eta=\mathbb E g_\eta(R)\)，新值
\[
 \widetilde U_\eta(s,B)
 =g_\eta(P(B))+\exp[-\eta P(B)]U_\eta(s,B).
\]
eta为0时连续延拓为 \(P(B)+U_0\)。同一状态的变换是正斜率仿射映射，因此最优动作仍相同。

对策略固定或选择最优动作，新递推分别为相应条件期望或其上确界：
\[
 (\widetilde{\mathcal T}V)(s,B,\eta)=
 \sup_{a\in\mathcal A(s,B)}
 \mathbb E_a\!\left[
 g_\eta(\widetilde r)+
 D e^{-\eta\widetilde r}
 V(s',B',\eta D)
 \right].
\]
终端值为 \(g_\eta(q+P(B))\)。该式由
\(g_\eta(x+Dy)=g_\eta(x)+D e^{-\eta x}g_{\eta D}(y)\) 逐原子得到。
D为0时第二项直接为0；仍保留该动作的真实C和合法交付条件，不访问无用子值。
eta为0时成为 \(\mathbb E[\widetilde r+DV(s',B',0)]\)。

## 5. 非扩张与严格收缩的条件

由命题2，任一原子的传播系数
\[
 0\le K=D e^{-\eta\widetilde r}\le D\le1.
\]
因此对同一可行域、同一联合kernel、相同终端边界上的有界函数V,W，
\[
 \|\widetilde{\mathcal T}V-\widetilde{\mathcal T}W\|_\infty
 \le\|V-W\|_\infty.
\]
证明使用每个动作期望的三角不等式，以及
\(|\sup_a x_a-\sup_a y_a|\le\sup_a|x_a-y_a|\)；无独立性假设。

若所有含未知子值的转移均满足 \(D\le\beta<1\)，同样得到beta收缩。一个适合已计费decoder宏动作的充分条件是每个非终端C至少delta>0，且 \(D=e^{-\kappa C}\)、kappa>0，此时 \(\beta=e^{-\kappa\delta}<1\)。该条件同时给出物理决策次数上界 \(\lfloor B_0/\delta\rfloor\)，前提是全部实际决策均受此正费用约束。

若D可以等于1，只得到非扩张；不能据此宣称无限时域唯一固定点。若随机首达间隔和费用可任意小，也不能凭预算有限推断统一正delta。连续重置模型须用已证明的终止/renewal条件，或另建有界时域解。

## 6. 误差传播与真实条件数

有限深度H、同一准确联合kernel下，若每层近似Bellman值的额外误差为delta_h，则
\[
 E_h\le\delta_h+\beta E_{h-1}.
\]
若用于选动作的每层近似Q相对真实最优Q的统一误差为epsilon_h，保留可行域并按其argmax选动作，则
\[
 0\le\widetilde V^*_H-\widetilde V^{\widehat\pi}_H
 \le2\sum_{j=0}^{H-1}\beta^j\epsilon_{H-j}.
\]
证明：本层选错动作损失不超过2epsilon_H，后续损失乘非负K后期望不超过beta倍上一层上界，再归纳。这里的epsilon是相对真实Q的假设界，不能拿训练残差直接替代。

上述近似值递推默认终端边界准确，即E_0=0。若终端另有误差E_0，应传播为E_H不超过各层delta的折扣和再加beta^H E_0；用于greedy结论的真实Q统一epsilon必须覆盖这项影响，不能遗漏，也不应重复相加。

CE的数值条件数仍存在。所有真实策略的 \(\widetilde R\in[0,M]\)，M=P(B_0)+Q；对真实策略值之间的区间，
\[
 \left|\frac{d\,[-\log(1-\eta u)/\eta]}{du}\right|
 =\frac1{1-\eta u}\le e^{\eta M}.
\]
因此对应CE损失至多 \(e^{\eta M}\) 乘上述U损失；eta0时系数为1。变换消除了Bellman传播系数大于1的问题，但不能免费消除指数风险本身的条件数；数值实现也不应在eta很小时直接计算两近似数之差。

对真实策略间 \(\Delta\widetilde U=\widetilde U^*-\widetilde U^\pi\ge0\)，还有
\[
 \Delta\mathrm{CE}\le
 \frac{\log1p(\eta e^{\eta M}\Delta\widetilde U)}{\eta},
\]
eta为0时取连续延拓。该式来自两真实矩之比；同样没有消除风险条件数。

联合law估计还需单独误差项。例如在同一受约束原子空间，若某步的两个kernel总变差（sup事件定义）不超过tau，且候选V遵守 \(0\le V(s',B',\eta')\le P(B')+Q\)，则整个单步被积函数在[0,P(B)+Q]内，kernel误差至多 \([P(B)+Q]\tau\)。连续law的原子经验分布通常不能在总变差上逼近真实连续law；不能把此条件自动归给实际有限样本。应使用任务适配的函数类误差或有依据的模型校准。

## 7. 实现和训练路线

在owner验证完成后，直接由实际B、B'、C、D和同原子r计算新收益。优先实现非负的等价式
\[
 \widetilde r=(r+\lambda C)+\lambda[(B-C)-B']+(1-D)(\lambda B'+L).
\]
三个项在假设内均非负，可减少大预算减法抵消；物理B/C是已验证整数或精确有理量。对超出假设的原子明确拒绝，不能把负值夹成0而掩盖费用错误。

新训练目标为该联合原子的
\(g_\eta(\widetilde r)+K\max_{a'}\widetilde U_\theta(s',B',\eta D,a')\)。
可以继续使用固定特征线性求解，也可以采用更丰富的critic；拟合方法的收敛、特征充分性和生成器共同更新另需证据。用
\(g_\eta(P)+e^{-\eta P}\widehat U_\theta\) 包装一个已冻结旧critic，在精确算术下严格保留其动作；若重新拟合新的函数类，则应视作新的方法阶段，完整保留原策略与已封存评价。

训练与推理应共用：实际owner预算、交付reserve、联合原子、effective eta、同一终端修正。HIA负责已验证的整数预算和动作次序；exp/expm1、质量模型与张量动力学需要对应数值实现，整数gate本身不能替代它们。

## 8. 文献位置与本轮验证状态

- Ng, Harada, Russell, Policy Invariance under Reward Transformations, ICML1999：[作者机构保存的原论文](https://people.eecs.berkeley.edu/~pabbeel/cs287-fa09/readings/NgHaradaRussell-shaping-ICML1999.pdf)。本势对应其符号约定中的负预算势，随机逐原子折扣与终端边界在上文重新逐路径推导。
- Noorani, Baras, Embracing Risk in Reinforcement Learning, ACC2022：[作者保存的正式会议版本](https://johnbaras.com/wp-content/uploads/2023/03/21-28_ACC-2022-Proc.-Vers-Embracing-Risk-2.pdf)。本文仅援引指数总体回报与平移性质的背景，不将其其他稳健性结论直接归给本项目。

这是本轮独立推导和实现合同，尚未报告该变换的数值执行结果。应先冻结独立整路径参考、随机折扣/费用耦合例、终端修正反例、D0/eta0以及原系数大于1的案例，再进行一次有资源上限的核验。不会改变已封存新8策略或其评分规则。
