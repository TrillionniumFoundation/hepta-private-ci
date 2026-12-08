# 从两步真实生成接口到有限时域动态动作：可验证的 Bellman 与梯度契约

本附录沿用既有 harmonic 递归偏好，不把有限 Bellman 方程或政策枚举当作新
成果。这里新增的可验证内容是：随机 actor 的具体信息算子、完整递归伴随、
Bellman 最优动作的 envelope 边界，以及这些条件与真实 sampled-Hepta
转移接口之间的缺口。末尾参考已经实际运行，但它是完全可穷举的有限模型，
不是新神经实验、训练结果或真实媒体质量改善。

## 1. 在原生有限动作核上定义问题

控制状态取 \(s=(z,b,t,p,o)\)：完整 native generator 状态 \(z\)、剩余预算
\(b\)、有限阶段 \(t\)、外部固定的偏好状态 \(p\) 及合法可用的观测/反馈 \(o\)。
encoder 给出初始条件，不能丢掉影响后续分布的历史后仍假定 Markov。

给定动作 \(a\)，接口返回同一条件 law 的下一状态、实际费用、所需的随机
状态及 native kernel trace。它首先是一个可执行的有限步或 semi-Markov 核
\(P_\theta(ds',dc\mid s,a)\)。不需要把它伪装成已经具有连续时间 semigroup
的 SDE；现有 dt=0.5、slot gain=0.25 与 interval-event 语义可以明确保留。

每个动作的准入必须保证 pathwise budget：已知确定成本时要求
\(c(s,a)\le b\)，然后 \(b'=b-c(s,a)\)。有随机运行成本时，需预留已知的上界，
或把受预算中止的完整 primitive law 纳入转移；仅有期望费用不够。STOP
边界和最终真实交付的保留费用必须一开始明确，不能出账后再裁掉超预算轨迹。

偏好参数、评分及成本映射由研究协议固定。策略可以选择合法动作，不能通过
修改自己接受的 utility 或目标定义来“提高全局 NDU”。

## 2. 确定性控制的正值 Bellman 方程

对有限状态、有限动作、有限时域，设 terminal/STOP utility 严格为正，
\(i_t(s,a)\ge0\)、\(\beta_t(s,a)>0\)，且转移和可行集有明确的当前信息依赖。
定义

\[
m_t^\theta(s,a;V)
=\sum_{s'}\frac{P_\theta(s'\mid s,a)}{V_{t+1}(s')},
\qquad
Q_t^\theta(s,a)
=i_t(s,a)+\frac{\beta_t(s,a)}{m_t^\theta(s,a;V)}.
\]

则

\[
V_t^\theta(s)=\max\left\{g_t(s),\
\max_{a\in\mathcal A_t(s)}Q_t^\theta(s,a)\right\},
\qquad V_T^\theta(s)=G_\theta(s).
\]

有限动作下最大值存在，正值域通过后向递推保持。在资源约束具有上述动态
可分解性、状态确实充分、控制只用当前信息时，逐步条件最优给出有限模型的
全局最优反馈策略。这是对这个给定有限模型的结论，不是对神经参数训练的
全局最优，也不是对未建模的真实语义偏好最优。

若约束是跨分支的无条件概率约束、总分布校准或其他非 rectangular 约束，
不能直接逐状态选最大值；需要额外状态、条件风险预算或另行证明对偶/外层
优化。旧有限模型的 root-coin LP 约束证明不能无条件替代这里的动作核契约。

动作价值 critic 的直接监督量是
\(1/V_{t+1}(S_{t+1})\)，其条件均值是 \(m_t(s,a)\)。
不能回归 \(\log(1/V)\) 再指数化，或把 \(E[V]\) 当成 harmonic continuation。

## 3. 随机 actor 必须固定信息算子

为了给出无歧义的 actor 梯度，下面先取与动作无关的正即时效用和折扣，
\(i_t(s),\beta_t(s)\)，并把策略 \(\pi_\psi(a\mid s)\) 与下一状态作为
同一阶段的联合转移：

\[
K_{\theta,\psi}(a,s'\mid s)=\pi_\psi(a\mid s)P_\theta(s'\mid s,a),
\]
\[
q_t^\pi(s)=\sum_{a,s'}\frac{K_{\theta,\psi}(a,s'\mid s)}
{U_{t+1}^\pi(s')},\qquad
U_t^\pi(s)=i_t(s)+\frac{\beta_t(s)}{q_t^\pi(s)}.
\]

这个定义是“联合核再做一次 harmonic backup”。若先观察动作、做动作自己的
backup，再额外对动作值做 CE，会得到另一个信息/时间算子。
如果直接平均动作 utility，又是第三个算子。

最小反例：两动作的确定 terminal payoff 分别为 1、2，动作概率各半，
\(i=\beta=1/2\)。联合核 backup 等于 \(7/6\)；先计算动作值 1、3/2 再做
额外 action-CE 等于 \(6/5\)；平均动作值为 \(5/4\)。
令第一动作概率变化，对应梯度分别为 \(-4/9,-12/25,-1/2\)。
这些差异在参考中均用 Fraction 精确验证。

因此随机 actor 不能仅用一个含糊的“portfolio mixture”接口。动作相关的
running flow、随机 STOP、额外信息到达都需要事先指定所在信息层。本参考的
随机 actor 只混合继续动作；STOP 是明确的固定边界或确定性 Bellman 选择，
没有偷偷替用户定义一个随机停止偏好。

对于上述联合核、动作无关 \(i,\beta\)，\(q_t^\pi\) 对 \(\pi\) 是仿射的；
固定 continuation 时最大化 \(U_t^\pi\) 可取纯动作。这不否定真正 nonlinear
drift/noise/cost allocation 的内点最优，后者属于不同受控转移核。两者已在
时钟/Merton 映射附录中区分。

## 4. 正确递归伴随不是普通访问概率

以下对固定反馈策略及固定停止边界求导，假定当前可行集在所考虑参数邻域
内不改变。令根为一个固定初始状态，\(\lambda_0(s_0)=1\)。
设

\[
W_t(s,a,s')
=\frac{\beta_t(s)\,K_{\theta,\psi}(a,s'\mid s)}
{q_t(s)^2\,U_{t+1}(s')^2}.
\]

这是当前 value 对下一 value 的正偏导。后向值已知后，伴随向前传播为

\[
\lambda_{t+1}(s')
=\sum_{s,a}\lambda_t(s)W_t(s,a,s').
\]

\(\sum_{a,s'}W_t\) 一般不等于 1；\(\lambda\) 不是普通 Markov 访问概率。
只把原 transition probabilities 当作梯度的未来权重，会遗漏递归边际效用。

固定当前下一层数值的局部参数贡献为

\[
L_t(s)=\nabla i_t(s)+\frac{\nabla\beta_t(s)}{q_t(s)}
-\frac{\beta_t(s)}{q_t(s)^2}
\sum_{a,s'}\frac{\nabla K_{\theta,\psi}(a,s'\mid s)}
{U_{t+1}(s')}.
\]

于是

\[
\nabla U_0(s_0)
=\sum_{\text{continue }(t,s)}\lambda_t(s)L_t(s)
+\sum_{\text{terminal/STOP }(t,s)}
\lambda_t(s)\nabla g_t(s).
\]

terminal 的 \(g_T\) 是 \(G\)。对提前停止的节点不再传播到虚构后续转移；
对 encoder 的确定初值还需相应的 \(\nabla_s U_0\,D_\theta e_\theta(x)\)。
有限离散参考的初始状态固定，不能把该有限验证冒称为所有 encoder Jacobian
已经验证；前面的两步 finite oracle 单独检查了共享连续 prefix 切向量。

证明只需对每个节点
\(U=i+\beta/q,\ q=\sum K/U'\) 作链式法则。当前 continuation 导数为 W，
剩下是 L；按图的拓扑顺序收集每个节点收到的伴随即得上式。
这是一条可以通过反向显式伴随和独立 forward Dual 两种方法精确对照的接口。

对离散随机 actor，局部 score 项特别为

\[
-\lambda_t(s)\frac{\beta_t(s)}{q_t(s)^2}
E\!\left[\frac1{U_{t+1}(S')}\nabla_\psi\log\pi_\psi(A\mid s)
\middle|s\right].
\]

可减去当前信息可测的常数 baseline；但直接用动作 utility \(Q(s,a)\)
代替 reciprocal conditional moment，通常不是该式。全图后续 actor 对
值的依赖已经由伴随传播计入，不能再遗漏或重复。

在有限状态、完整转移概率导数已知的模型里，这也展示了一个合法的
“不对 value critic 反传”政策梯度路径：准确 value 配合完整递归伴随和
局部 kernel/actor 导数。它不是说任意近似 critic 冻结后都自动正确。
对实际连续 sampled-Hepta，原生表示含 conditional-survivor transport，
局部 kernel 导数可能仍需要下一层状态导数或无偏子树估计。此前 C1 附录
指出的缺口不会因写下有限状态概率矩阵而消失。

## 5. Bellman envelope 的可证范围和反例

有限动作、各 Q 局部可微且某动作有严格正 gap 时，最优动作在足够小邻域
保持不变。因此 value 对模型参数的导数等于沿选定最优反馈策略求出的上述
完整伴随，不需要对离散 argmax 本身求导。

动作平局时一般没有普通导数；方向导数取活跃动作对应的方向导数最大值。
参考中 terminal 为 1、7/4，STOP 为 5/4，继续动作的成功概率 \(p=7/9\)，
\(i=\beta=1/2\)。两动作价值恰好相同；沿增加 p 的方向，继续值的斜率为
\(27/56\)，STOP 的斜率为 0。因此最优 value 左斜率为 0、右斜率为
\(27/56\)。任意固定 tie-break 的 AD 结果不能冒充不存在的普通导数。

如果 action-value 误差小于严格 gap 的一半，可以保持同一 greedy 动作，
但这仍然不证明该 critic 的参数/状态导数正确。inference 的动作误差证书和
generator training 的梯度证书是不同接口，需要分别保留。

## 6. 如何接到当前真实两步 candidate

当前真正两步实例已经给出固定 \(a_0,a_1\) 下的共享 prefix、条件独立 suffix、
正即时效用 reciprocal bridge、完整 prefix/leaf surrogate、独立 root A/D
及有限 J/K 的目标身份。要扩展到有限时域控制，至少需要以下具体返回值：

| 接口 | 必要内容 | 不能替代它的东西 |
|---|---|---|
| 当前状态 | 完整 native state、可见反馈、剩余预算、外部偏好身份 | 只含当前媒体或一个 loss 的摘要 |
| 动作核 | 从原状态开始的实际 P(s',cost|s,a)、RNG/trace、费用 | 用同一步 dt 跑全部 core 后仅改 action 名称 |
| continuation | 正的 V_next 或明确近似及条件 reciprocal moment | 只拟合平均 terminal reward |
| inference selector | 同一候选集合、相同实际成本和 planner 成本、STOP 边界 | 对不同预算的输出作事后选择 |
| actor/generator gradient | 对应信息算子的完整局部导数及递归伴随/子树估计 | 普通访问概率或冻结 value 的不完整 semigradient |
| 证据 | 原任务完整人口、已实现费用和媒体、失败原件、source/profile 身份 | 只看通过的样本或只有公式没有原生运行 |

若纯粹递归展开独立的精确 roulette 子树，每层平均分支数为 2，深度 H 的
叶子期望数为 \(2^H\)；capped J 的平均分支为
\(\mu=2(1-2^{-J})\)，期望规模仍按 \(\mu^H\) 增长，最坏叶子数可达 \(J^H\)。
这说明两步局部闭合不自动成为可扩展的 foundation-model 训练算法。需要
另外验证条件 continuation 缓存/critic、误差传播、路径导数与计算预算。

即使每个 action value 有无偏估计，取 noisy max 仍会带来选择偏差；不能把
“每个动作估计无偏”当作“最优 Bellman 值已无偏求出”。有限动作可用明确的
统一误差和 gap/后悔界控制；连续高维 native state 上则需要实际覆盖与校准。

## 7. 已执行的精确可证伪参考

finite_horizon_recursive_actor_adjoint_reference.py 用三步、两种质量状态、
初始预算 3、light/deep 成本 1/2 和明确 STOP 边界构造有限模型。它使用已 pin
的 Fraction/Dual 算术模块，未 import 神经库，实际完成以下独立比较：

- 随机继续策略的 forward Dual 与显式 reverse adjoint，在 controlled
  transition、actor、terminal/STOP payoff、positive flow 和 beta 五方向
  完全一致；将伴随换成普通访问概率的版本明确不一致。
- Bellman 所有候选严格唯一，沿选定反馈策略重新计算的 value 和五方向导数，
  与 Bellman envelope 一致；单独 tie 例子则展示不存在普通导数。
- 逐物理路径穷举，总概率严格为 1，每条路径不超预算，STOP 后不再推进；
  不可行动作 deep 在剩余预算 1 时被拒绝。
- 上述三种 action mixing 算子产生不同的值与梯度，阻止接口偷换。

该有限模型的固定随机 actor 根值为
751228464873329/725164643149390，最优反馈根值为 719/658。
这些是有限合成模型的精确数，不是实际媒体的策略收益结果。

source SHA256：
c1562f43b4cc944f349eca1d9e4850afa78485e3793ed30015dafd247ff2b922。
结果 finite_horizon_recursive_actor_adjoint_results.json 的 SHA256：
379824249fbe91a1434716612fe97e5284f10e0cfa916e7342b35962b8e30b21。
0 神经、0 随机、0 optimizer；没有消耗正式 TRAIN/DEV/TEST。
