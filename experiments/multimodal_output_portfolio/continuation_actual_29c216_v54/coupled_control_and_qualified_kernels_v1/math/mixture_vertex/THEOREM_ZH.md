# 随机 kernel 混合的顶点化，与共同场景组合的严格内点区别

## 结论和本稿身份

**命题成立。** 对固定有限 continuation 向量、固定 `h>0,beta>=0`，概率约束 moment 算子 `G+_p(v)` 关于基准概率 `p` 凸。因此，若控制仅为 `p_a=Σ_m a_m K_m`、`a` 在整个单纯形内，而费用/奖励对 `a` 线性，则每个状态的 flow 备份存在一个单 modality 顶点最优。对具备矩形可行策略类、共同值盒及有限 reset rank 的 Bellman 系统，完整单纯形和仅保留全部顶点产生相同最优值；c886 的十个分母二格点也不改变该结论。

这不否定 c886 概率 law 训练、伴随或保存读回的数学工作。它明确该实验的控制含义：混合的是四个条件 kernel 的随机选择，并未实现共同噪声下四路产出的同时资源组合。十个组合的完整枚举不能据此证明 Merton 式内点分散配置。本文不修改 c886 的目标、动作、实验或接受规则，不删除混合动作、反向候选或不利结果，没有运行新数学或科学函数。

## 1. 直接核实的原实现

冻结 MF：`c8866425f2054efbffb28bf24b0323d0676179761971f218e00167802b558188`。

`source/jl_model.py::make_model` 在每个当前状态先构造四个 `kernels[s][m]`，随后逐坐标计算

\[
p_a(i\mid s,\theta)=\sum_{m=0}^3 a_m K_m(i\mid s,\theta).
\]

`PORTFOLIOS` 恰为四维 simplex 的十个分母二格点，含四个纯顶点及六个二路各半点。`FLOW_FEES` 精确等于 `Σ_m a_m(51+m)/1000`。`value_options` 对该混合概率调用 `full_value`，再以相同 `ALPHA=3/2` 除去线性费用；`h=1/2,beta=1/4` 不随动作变化。Stop、reset 目的地和 `1/25` reset 费用也不随 flow allocation 改变。

`make_model` 的四个 kernel 确实不同，并且四位 joint state 本身保留了一个有限联合分布；但这两项事实都不会把上述仿射概率混合变成同时产出的加权组合。共享 theta 在本定理中固定。证明不把 `allocation_is_actual_mixture_not_label=True` 误读为实际同时执行四路物理生成。

## 2. 概率约束算子及单调包络

在同一有限有序状态集上，令 `p` 为概率，零概率项固定不在支持内。定义

\[
D_p(q)=\sum_{i:p_i>0}\frac{(q_i-p_i)^2}{p_i},\qquad
\mathcal Q_p=\{q\ge0:\sum_iq_i=1,\ q\ll p,\ D_p(q)\le\beta^2h\},
\]
\[
G^+_p(v)=\min_{q\in\mathcal Q_p}
\left[q\cdot v+h\left(\beta-\sqrt{\beta^2-D_p(q)/h}\right)\right].
\tag{1}
\]

这是 `root_probability_constrained_ndu_v1/THEORY_ZH.md` 的新概率约束算子，不是旧 paid-cubic J。旧未约束概率符号的方差表达式为

\[
G^0_p(w)=p\cdot w+h\beta-\beta h\sqrt{1+\operatorname{Var}_p(w)/h}.
\tag{2}
\]

记 `l=min_i v_i`。所需的概率无关可行集是完整盒 `W(v)={w:l1<=w<=v}`，并有

\[
\boxed{G^+_p(v)=\max_{w\in W(v)}G^0_p(w).}
\tag{3}
\]

为避免把关键方向只当引用，给出完整核证。去掉 `q>=0` 的旧对偶在固定总质量和二次球中，令 `r_i=(q_i-p_i)/sqrt(p_i)`。其线性部分的切向向量为 `sqrt(p_i)(w_i-p·w)`；对球面下半球的严格凸最小化给出唯一旧最优点

\[
q_i^0=p_i\left(1-\frac{\beta(w_i-p\cdot w)}{\sqrt{1+\operatorname{Var}_p(w)/h}}\right)
\]

及(2)。若 `beta=0`，全部式子直接退化为期望，取 `w=v` 即可。

若 `beta>0`，(1) 的最优点不可能落在 `D=beta²h`：向 `p` 作比例 epsilon 的混合，线性项变化为 `O(epsilon)`，而惩罚下降为正的 `O(sqrt(epsilon))`。因此最优点严格在球内。设 `t=sqrt(beta²-D_p(q*)/h)>0`，KKT 给出某阈值 theta，使所有正 p 坐标满足

\[
q_i^*=p_i t(\theta-v_i)_+.
\]

若全部支持未截断，取 `w=v`；否则取 `w_i=min(v_i,theta)`。有 `theta>min_{p_i>0}v_i>=l`，所以该 w 属于 W(v)，零 p 坐标同样可如此取值。总质量条件给出 `1=t(theta-p·w)`，从而

\[
q_i^*/p_i=1-t(w_i-p\cdot w),\quad
D_p(q^*)=t^2\operatorname{Var}_p(w),\quad
t=\frac{\beta}{\sqrt{1+\operatorname{Var}_p(w)/h}}.
\]

这正是 w 的旧最优点；且 q* 为正处 w=v，故 `G0_p(w)=G+_p(v)`。另一方面，对任意 `w<=v`，将非负 q* 代入旧对偶即得 `G0_p(w)<=q*·w+penalty<=G+_p(v)`。于是(3)两方向都成立，包括零概率支持和阈值相等的边界。

## 3. 关于基准概率的凸性

对固定 w，`p·w` 线性，而

\[
\operatorname{Var}_p(w)=p\cdot w^2-(p\cdot w)^2
\]

在概率 simplex 上凹且非负。平方根是递增凹函数，所以 `sqrt(1+Var_p(w)/h)` 仍凹。因此(2)是关于 p 的凸函数。式(3)是在同一个、与 p 无关的 W(v) 上取上确界；凸函数族的上确界凸，得

\[
G^+_{\sum_m a_m p^{(m)}}(v)
\le\sum_m a_m G^+_{p^{(m)}}(v),\qquad a\in\Delta_m.
\tag{4}
\]

证明不要求 `beta span(v)<=1`，也不要求所有 p 严格正。在 c886 的已证完整支持盒上，亦可直接由 G+=G0 得到相同结论。**G+ 对 v 凹与对 p 凸并不矛盾；两者是不同变量。**

## 4. 单状态 flow 的顶点支配

固定状态、rank、theta、continuation v。设所有 flow allocation 共用 h、beta 和同一个严格递增函数

\[
\Phi(u)=(1+h\rho)u+h\lambda\log\cosh u,
\quad \rho>\lambda\ge0,
\]

奖励/费用为 `r_a=Σ a_m r_m`（等价地线性扣费），flow 备份为

\[
T_a(v)=\Phi^{-1}\bigl(G^+_{\sum_m a_mK_m}(v)+h r_a\bigr).
\]

由(4)，反函数内部不超过 `Σ a_m[G+_{K_m}(v)+h r_m]`，继而不超过这些顶点值的最大值。由 Phi 严格递增，

\[
\boxed{T_a(v)\le\max_m T_{e_m}(v).}
\tag{5}
\]

不需要、也不声称非线性 `Phi^{-1}` 与凸函数的复合仍凸；这里只用其保序性。因此结论同样覆盖 lambda>0 的数学定义。相同参数的顶点均合法这一前提不可省略。

某混合动作可能与最佳顶点并列，不能推出所有最优动作都是纯动作。若使用有限值区间进行 lower-greedy 选择，区间重叠也可能让程序选择一个混合动作；这既不否定(5)，也不自动证明该已部署混合动作精确最优。

## 5. 有限 rank Bellman 顶点化定理

设状态集有限，rank `k=0,...,K`；每个 rank/state 允许 Stop、有限个只降 rank 的 reset，以及上述整个 flow simplex。假设：

1. 给定共享参数 theta 后，每个 row 的 kernel、费用、h、beta、Phi 都固定；flow 的 h/beta/Phi 不随 allocation 改变。
2. Stop 和 reset 不因替换 flow allocation 而改变；reset 的目的地、费用、允许的低层 rank 明确。
3. 有共同不变值盒。G+ 全局单调、sup-norm 1-Lipschitz，且每个 flow 的 `Phi' >= 1+h(rho-lambda)`，统一逆 Lipschitz 常数 `gamma<1`。
4. 允许在每个 rank/state 独立选择合法控制，即有限 Markov 策略类矩形；没有未入状态的共用资源或跨状态动作约束。

记完整 simplex Bellman 算子为 `T^Delta_k(v;V_<k)`，顶点-only 算子为 `T^V_k`。式(5)逐 row 成立，并且全部顶点本来就在 simplex 内，所以

\[
T^\Delta_k(v;V_{<k})=T^V_k(v;V_{<k})
\quad\text{对所有允许的 }v,V_{<k}.
\tag{6}
\]

固定低层值时，Stop/reset 是关于当前 v 的常数，flow 为 gamma 压缩，有限最大值仍为 gamma 压缩。由共同盒和压缩唯一性，rank0 的最优固定点相同；再按 rank 归纳，所有最优值相同。对共同最优值逐 row 选一个达到最大值的顶点、Stop 或 reset，矩形性保证该选择组成合法策略；其固定策略备份拥有同一固定点。因此存在顶点-only 的最优策略。

同理，任何包含全部顶点、且包含于 simplex 的有限控制格点集，Bellman 算子也与两端相同。**这直接涵盖 c886 的十动作格点；增加六个各半点不会提高该固定 theta 下的精确 Bellman 最优值。** 固定旧策略的梯度实验可以继续使用混合动作，那是该策略的导数，并不因控制最优值有顶点表示而无效。

另有逐策略改进表述：给定任一合法混合策略的完整自有值向量，在每个 flow row 选择(5)中不劣的顶点，保留原 Stop/reset。利用固定策略的单调性、同层压缩和低层 rank 归纳，新策略值逐状态不低于旧策略值。没有严格行间隔/可达通路时不能声称严格提高。

## 6. 不能推出的结论

共享 theta 不自动允许逐状态独立改变 kernel；本定理是在每个 theta 固定后比较 flow 控制。它不证明 theta 的全局最优值、学习收敛或共享神经 actor 能表示上述全部逐 row 顶点选择。若 actor 参数把多状态的动作绑在一起，条件4需重新核对，不能据(5)对一个共享参数直接做坐标取极值。

若 allocation 可行域受硬资源约束而不包含纯顶点，只能对实际多面体的极点应用相应凸性论证；其极点本身可能是混合配置。若费用非线性、allocation 改变时间/偏好参数、控制影响共同 payoff/状态转移而非只混合概率，(5)的前提已变。熵奖励可以造出内点，但那是新目标项，不等于原模型已有经济分散效应。

G+ 的十格点全值资格、两套 FD、伴随误差界和实际接受门应照旧保留。尤其不能为了隐藏此结构而删掉混合格点或改写旧实验为“联合资源分配已训练”。旧 outer initial expectation `nu·V_K` 也不由本定理变成新的初始 G+。

## 7. 同时输出耦合的严格内点例

令同一个场景变量 `eta=+1/-1` 各以1/2发生。两个产出共享该场景，

\[
X_1=\mu+\sigma\eta,\qquad X_2=\mu-\sigma\eta,
\qquad Y_a=aX_1+(1-a)X_2=\mu+(2a-1)\sigma\eta,
\quad 0\le a\le1.
\]

这次基准场景概率固定为(1/2,1/2)，allocation 改变的是**同一场景下的完整组合值**，并非随机选择 K1 或 K2。假设 `h>0,beta>0,sigma!=0,beta²h<1`。设 `z=(2a-1)sigma`，旧最优权重的偏离绝对值满足

\[
\frac{\beta|z|}{\sqrt{1+z^2/h}}<\beta\sqrt h<1.
\]

因此对所有 a，旧权重严格正、G+=G0，并有

\[
G^+(Y_a)=\mu-\beta h\bigl(\sqrt{1+\sigma^2(2a-1)^2/h}-1\bigr).
\tag{7}
\]

风险项非负且只在 `a=1/2` 为零，所以该点是唯一严格内部最大值。固定相同费用及递增 Phi 也保留这个最大点。均值没有改变，改善来自同场景的抵消，而不是重新分配发生概率或添加熵项。

完全精确的纸面实例取 `h=1,beta=1/2,mu=-1/2,sigma=1/2`，全部场景值属于[-1,0]，`beta²h=1/4`。此时

\[
G^+(Y_{1/2})=-\tfrac12,
\qquad G^+(Y_0)=G^+(Y_1)=-\tfrac{\sqrt5}{4}<-\tfrac12,
\]

最后严格不等式仅用5>4。若需要完整单步 Stop 比较，可另定义 Stop=-1、同一正单调折扣及零共同费用；仍有真实内点 flow 优于两端。该例是新模型的数学动机，**没有作为 c886 输入执行**，也不证明真实多模态 generator 的质量会线性相加。

## 8. 对真正联合 generator 的最小实现要求

后继若要研究内点分配，应明确共同场景/噪声和联合输出 `Y_a(eta)`，让 a 同时影响物理状态、资源投入或质量曲线，保存场景内全部分量与共同 payoff；风险项随后作用于完整组合的联合 law。梯度需包含 `partial_a Y_a` 及若存在的 law 改变，不能只沿当前 `partial_a p=K_m` 的 mixture 路径。

状态充分性、费用与预算闭合、共同值盒、可行控制矩形性和独立读回仍需分别证明。该新接口可以保留 c886 作为 mixture 对照，但不能用本定理或纸面例子把新接口标为已实现/已实验。本文所有新实际字段均为 null，零新 oracle、模型、codec、native 或科学调用。
