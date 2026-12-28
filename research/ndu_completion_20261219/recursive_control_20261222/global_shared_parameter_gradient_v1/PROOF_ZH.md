# 同一全程 NDU 目标的训练梯度与 critic 偏差

状态：有限模型证明经独立全文复核，Root 已接合两处信息时序及终端记号的文字补全。对象为已经明确声明的有限公开历史模型；本稿自身没有执行训练或模型，也不把连续生成过程自动约化为此模型。数值参考的实际状态另见各自原件。

## 1. 参数、信息与目标

沿 output_portfolio_encoder_state_v1 的原目标，最多 N 个继续决策，完整公开历史 h∈H_k，有限合法动作集合 A_k(h) 含 stop。H、A 和每个动作的后继支持先固定；费用通过真实后态和净停止效用计一次。未知结果不能进入动作前历史。

令共同参数 θ 处于开集。对固定合法策略类，π_θ(a|h)、完整后继条件核 P_θ(h'|h,a)、停止效用 g_θ(h) 和选择前已知 λ_θ(h,a) 均 C¹，且 λ∈[0,K_k]、g∈[-4,0]。固定有限支持以外的概率及其导数为零。若需要对数分数估计器，另要求在该固定支持上概率严格为正；不满足时仍可用下文直接概率导数恒等式。

本定理始终对同一个完整可行 π_θ 求导，不把每个节点的参数独立优化再拼接。若终端 assessor 定义原科学任务，应将它冻结；保留 ∂g 项仅覆盖原声明目标真实存在的参数依赖，不能通过训练 assessor 改写任务收益。预算、时钟和停止契约也不能在求导时换掉。

\[
\Phi_\lambda(m)=\frac{4e^\lambda m}{4+(1-e^\lambda)m},\quad
Q^\theta_k(h,\mathrm{stop})=g^\theta_k(h),
\]
\[
m^\theta_k(h,a)=\sum_{h'}P^\theta_k(h'|h,a)J^\theta_{k+1}(h'),
\quad Q^\theta_k(h,a)=\Phi_{\lambda^\theta_k(h,a)}(m^\theta_k(h,a)).
\]
\[
J^\theta_N=g^\theta_N,\qquad
J^\theta_k(h)=\sum_{a\in A_k(h)}\pi^\theta_k(a|h)Q^\theta_k(h,a).
\]

这里 J_k(h) 定义在本次控制随机币揭示之前。该币不携带未知环境结果的信息；币揭示、动作公布至服务开始之间没有另一个正耗时服务、费用或效用变换，故外层是各动作 Q 的混合。若币的其他公开部分影响后续决策，完整后继历史也须保留它。不能换成 Φ 对跨动作混合 continuation 的作用。确定策略是直接公式的特例；硬 argmax 的参数可微性不能凭此假定。

## 2. 精确线性化及同一参数的全程信用

写 φ_m=∂_mΦ、φ_λ=∂_λΦ。令 D_k(h)=∇_θJ_k(h)。终端 D_N=∇g_N。逐项有限求导给
\[
D_k(h)=B_k(h)+(L_k D_{k+1})(h),
\]
其中
\[
B_k(h)=\sum_a Q_k(h,a)\nabla\pi_k(a|h)
+\pi_k(\mathrm{stop}|h)\nabla g_k(h)
\]
\[
+\sum_{a\ne\mathrm{stop}}\pi_k(a|h)
 \left[
 \phi_\lambda(h,a)\nabla\lambda_k(h,a)
 +\phi_m(h,a)\sum_{h'}J_{k+1}(h')\nabla P_k(h'|h,a)
 \right],
\]
\[
(L_k f)(h)=\sum_{a\ne\mathrm{stop}}\pi_k(a|h)
 \phi_m(h,a)\sum_{h'}P_k(h'|h,a)f(h').
\]

证明只用有限和的乘法与链式法则；全部偏导均对同一 θ，不能在 P、π 或 encoder 中另建一个不共享的参数。L 是非负的信用运输算子，通常不是概率核；不能把其行归一化后仍称原梯度。

令 μ_0 是固定、与 θ 无关的初始公开历史分布，递推 μ_{k+1}=μ_k L_k，则
\[
\nabla_\theta\sum_h\mu_0(h)J_0(h)
=\sum_{k=0}^{N-1}\sum_h\mu_k(h)B_k(h)
 +\sum_h\mu_N(h)\nabla g_N(h).
\]
若初始输入分布本身属于被训练的原模型，另加其真实导数项；固定数据集/任务输入不可假装由策略控制。

这给 encoder、actor、generator 共用参数的一种可实现信用结构。encoder e_θ(h) 进入 π/P 的计算图时，其 Jacobian 已在 ∇π/∇P 中，不能再重复加一份所谓 encoder reward。若 e 只服务一个 learned latent law，而该 law 不等于真实完整后继核，下面求得的是该冻结模型的梯度，仍需原状态充分性与规律误差接合。

## 3. 路径形式与 baseline

在严格正支持条件下，令 s_π=∇logπ、s_P=∇logP。按原 π、P 抽动作和真实后继，stop 后不再延伸。设 W_0=1，每次 continue 后
\[
W_{k+1}=W_k\phi_m(h_k,a_k).
\]
原完整梯度是以下随机量的期望：
\[
\sum_{k\le\tau}W_k\left[
 Q_k(h_k,a_k)s_\pi(h_k,a_k)
 +{\bf1}_{a_k=\mathrm{stop}}\nabla g_k(h_k)
\right.
\]
\[
\left.
+{\bf1}_{a_k\ne\mathrm{stop}}
 \bigl(\phi_\lambda(h_k,a_k)\nabla\lambda_k(h_k,a_k)
 +\phi_m(h_k,a_k)J_{k+1}(h_{k+1})s_P(h_{k+1}|h_k,a_k)\bigr)
\right].
\]
这里 τ∈{0,…,N} 是首次 stop 的决策序号，不是物理完成时间。为统一记号，在 k=N 设置唯一虚拟 stop，π_N(stop|h)=1、Q_N=g_N，策略分数为0；因而上式明确包含 W_N∇g_N，而不再产生服务边。对每项先在本次随机币揭示前的历史条件化，再对动作后的后继条件化，恰恢复 B_k 和 μ_k；有限倒推证明恒等式。无信息随机化、动作后的完整联合核、终端和时钟项均必须使用原定义。

可以将 Q 的策略分数项换为 (Q-b_k(h))s_π，并将转移分数项换为 (J_{k+1}-c_k(h,a))s_P。b、c 须在相应结果之前已知；因条件分数均值为零，不改变期望。若 baseline 本身有 θ，以上作为停止梯度的控制变量使用，不能另加其导数而改变恒等式。结果后选 baseline 不具有这个保证。

公式中 Q、m、φ_m、φ_λ 和 J 是真实条件值。把随机 critic 或样本均值塞入非线性 Φ 及其导数，一般不再无偏。特别是 Φ(E[V]) 不能用 E[Φ(V)] 替换；“使用 score function”本身不会消除这种偏差。

## 4. 信用权重与有限界

令 E=e^λ、D=4+(1-E)m。对于 m∈[-4,0]，
\[
\phi_m=\frac{16E}{D^2}\in[E^{-1},E],
\qquad |\phi_\lambda|\le1.
\]
所以路径权重 W 非负，且
\[
e^{-\sum_{i<k}K_i}\le W_k\le e^{\sum_{i<k}K_i}
\]
对尚未停止的路径成立。它是 NDU 非线性链式权重，不是可以任意替换的折扣率。时间跨度较大时的放大说明：目标定义不单独保证低方差训练。

令统一导数界
\[
A_k=\sup_h\sum_a\|\nabla\pi_k(a|h)\|,\quad
T_k=\sup_{h,a\ne stop}\sum_{h'}\|\nabla P_k(h'|h,a)\|,
\]
并令 L^\lambda_k 控制 ||∇λ||、G^g_k 控制 ||∇g||，E_k=e^{K_k}。则可取
\[
G_N=G^g_N,\quad
G_k=4A_k+G^g_k+L^\lambda_k+4E_kT_k+E_kG_{k+1},
\]
从而 sup_h||D_k(h)||≤G_k。证明分别用 |Q|,|J|≤4、φ_m≤E_k、|φ_λ|≤1 和原概率归一性。该界保留共同参数的所有依赖，不主张不同梯度方向能够相互抵消。

## 5. 可量化的 critic 偏差

这里训练 critic 评价的是当前完整策略 J^π，不是未必相同的最优 V。使用同一策略评价算子 T^π；若 critic C_k∈[-4,0] 满足
\[
\|C_N-g_N\|_\infty\le\beta_N,\quad
\|C_k-T^\pi_k C_{k+1}\|_\infty\le\beta_k,
\]
则 ξ_N=β_N、ξ_k=β_k+E_kξ_{k+1} 给 ||C_k-J_k||∞≤ξ_k。这一结论来自同一 Φ 的 Lipschitz 界，要求覆盖全部原支持和合法动作；不是 sampled minibatch residual 的自动结论。

定义近似信用递推如下：在 B、L 中，只把所有 continuation 数值 J_{k+1} 换为冻结 critic 数值 C_{k+1}，仍用原 π、P、λ 及其真实参数导数；stop 和 ∇g 不变，设
\[
\widetilde D_N=\nabla g_N,\quad
\widetilde D_k=\widehat B_k+\widehat L_k\widetilde D_{k+1}.
\]
这是一种明确的近似 adjoint，不能再加未经验证的 critic 网络 ∇C 来冒称同一算法。

同 λ 下，直接求导得到
\[
|\partial_m\phi_m|\le E_k(E_k-1)/2=:C^\phi_k,\qquad
|\partial_m\phi_\lambda|\le E_k.
\]
故
\[
\|B_k-\widehat B_k\|_\infty
\le E_k[A_k+L^\lambda_k+(2E_k-1)T_k]\xi_{k+1},
\quad \|L_k-\widehat L_k\|_{\infty\to\infty}
\le C^\phi_k\xi_{k+1}.
\]
前一式的转移项来自 E_k T_k ξ 加 4 C^φ_k T_k ξ；策略项和时钟项分别为 E_k A_k ξ、E_k L^λ_k ξ。stop 部分没有 continuation 误差。

因此 γ_N=0，并取
\[
\gamma_k=E_k\gamma_{k+1}
+\left(E_k[A_k+L^\lambda_k+(2E_k-1)T_k]
+C^\phi_kG_{k+1}\right)\xi_{k+1},
\]
则 ||D_k-\widetilde D_k||∞≤γ_k。将 D-\widetilde D 分成 B 差、(L-\widehat L)D_next、\widehat L(D_next-\widetilde D_next) 三项即可归纳。

这个结果清楚区分 value residual 与 gradient 质量：前者还须结合真实概率/时钟导数的界，才能控制全程参数梯度误差。没有这些前件，critic 值误差小不自动证明训练更新方向正确。

## 6. Hepta 接合方式和适用边界

1. 将固定终端任务、真实资源/时钟、完整联合输出/失败/停止状态与 π/P/λ 的身份写入同一 Episode；共享账户不得因梯度支路重新创建。
2. Hepta 的区间解析算子提供 Φ、φ_m、φ_λ，向后运输 continuation 信用。生成核的完整条件 score 或合法 pathwise VJP、encoder Jacobian、时间项和真实成本仍须逐项接合。
3. 共同 θ 通过全部 actor/generator/encoder 支路累加同一目标梯度。状态别名、漏掉失败或等待、只对某一个模态评分，都会改变原 B/L。
4. exact QP 或离散菜单负责声明的局部 action 问题；其选择误差使用原 rate/value 单位接合后进入推理界。它不使整个共同参数训练目标变为凸，也不证明全局最优训练收敛。
5. 固定点 RNE/clamp encoder 对权重的普通导数通常分段为零或在边界不存在。straight-through 属于另一个更新估计器；应验证它对同一真实 NDU 的效果，不能称它就是上面的精确梯度。连续参数模型、原量化 ABI 和实际输出须明确连接。
6. 对连续输出、参数改变支持的确定性变换、随机等待与脉冲边界，不能直接套有限 score 恒等式。须另给合法密度/可微控制转移，或相应 pathwise/边界导数；信息与时钟顺序保持原样。

本稿给出一种可实现且可检验的全程信用合同，以及 current-policy critic 的偏差出口。真实模型的共同参数导数、端到端数据和资源匹配实验仍是后续实现对象。
