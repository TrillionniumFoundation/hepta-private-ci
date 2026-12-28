# 四输出二次配置与非线性生成过程的连接

## 范围与口径

固定动作选择前的公开状态、同一偏好、同一费用和时钟，以及一个合法输出模式。动作 a 的原可行集 P={a:Da≤d} 非空且紧，n≤4，总不等式行数≤7。离散 stop、reset、call/put 和输出类型作为有限模式处理，不在模式边界上自动求导。

H_v(a) 表示给定光滑价值近似 v 在实际生成过程中的完整 Hamiltonian，包含真实 drift、共享噪声、完成强度和 reset gain。补偿漂移与未补偿漂移不可混用。本项目固定 κ 的 canonical NDU 子问题中 driver 不依赖动作；若后续控制 κ、Z 或 jump integrand，相关动作项也必须进入 H_v。

本稿是数学接合设计，没有新增模型、训练、QP 或 HIA 执行。

## 一、带误差的局部二次模型

假设 H_v 在包含 P 的凸邻域二次可微，其动作 Hessian 有已证明的确定 Lipschitz 界：

\[
\|\nabla_a^2H_v(a)-\nabla_a^2H_v(b)\|_{\rm op}
 \le L_2\|a-b\|_2.
\]

在 a0∈P 取真实 h0、梯度 g 和 Hessian B。实现返回 hhat、ghat、对称 Bhat，满足绝对误差 ε0、欧氏误差 ε1、算子范数误差 ε2。令 u=a−a0，

\[
Q(a)=\widehat h+\widehat g^\top u+\tfrac12u^\top\widehat B u,\qquad
E(a)=\epsilon_0+\epsilon_1\|u\|_2+
\tfrac12\epsilon_2\|u\|_2^2+\tfrac16L_2\|u\|_2^3.
\]

则对每个 a∈P，|H_v(a)−Q(a)|≤E(a)。积分余项为

\[
\int_0^1(1-t)u^\top[\nabla^2H_v(a_0+tu)-B]u\,dt,
\]

其绝对值不超过 L2||u||³∫₀¹t(1−t)dt=L2||u||³/6。三项系数误差分别由 Cauchy–Schwarz 和算子范数界控制。

若已证明 li≤ai≤ui 对 P 全体成立，取
r²=Σi max(|li−a0i|,|ui−a0i|)²，
便有统一 εQ=ε0+ε1r+ε2r²/2+L2r³/6。
有限采样的最大 Hessian 差不是这个全域 Lipschitz 前件的证明。

在原坐标中 Q=c+qᵀa−aᵀRa/2，其中
R=−Bhat，q=ghat−Bhat a0，
c=hhat−ghatᵀa0+a0ᵀBhat a0/2。
R 允许不定，直接使用已证明的固定小维度紧多面体枚举，无须添加改变目标的正则。

## 二、二次选择、量化与实际缺口

若返回可行 ahat 且 max_P Q−Q(ahat)≤δQ，则

\[
\max_PH_v-H_v(\widehat a)
 \le\delta_Q+\sup_{a\in P}E(a)+E(\widehat a)
 \le\delta_Q+2\epsilon_Q.
\]

对任意 a，先写 H_v(a)−H_v(ahat)≤Q(a)−Q(ahat)+E(a)+E(ahat)，再取上确界即得。只有完整二次枚举才能取 δQ=0。提前耗尽时保留原可行 incumbent，并由有效二次上界计算缺口；不得把未完成当最优。

若实际执行 atilde 由量化产生，先核 atilde∈P，再界实际 H_v(ahat)−H_v(atilde)。也可以直接对最终 atilde 界 max Q−Q(atilde)，然后只应用一次上式，避免重复计入同一 Taylor 误差。向下取整只在向下封闭的可行域自动合法；通用 D 应重验全部原约束。

L2、系数误差、坐标盒和动作单位必须与同一状态、模式和模型版本绑定。无法证明这些误差界时，Q 仍可生成候选，但其全局最优结论仅属于 Q。

## 三、多模式输出的上下界比较

对每个合法模式 j，保留实际可行 aj、下界 Lj≤H_{v,j}(aj) 以及全模式上界 Uj≥max_Pj H_{v,j}。选择最大 Lj 对应的候选，即有

\[
\max_j\max_{a\in P_j}H_{v,j}(a)
 -H_{v,\widehat j}(a_{\widehat j})
 \le\max_j U_j-\max_j L_j.
\]

可以用 Lj=Qj(aj)−Ej(aj)，完整二次求解时 Uj=max Qj+εQj。预算未完成时必须改用仍有效的二次上界。未评估模式不能直接从原完整集合消失；可保留其上界，使未完成缺口明确。

常数项、post-reset value、等待和完成费用必须按同一口径比较。同模式 argmax 中抵消的常数误差，在跨模式选择时通常不能删去。模式数及每模式预算、总预算都须预先明确。

## 四、接到全局 NDU 误差与策略改进

沿现有公共策略类、随机停止比较定理，保留同一边界、UI 真鞅、确定 L≥0、τ≤T，以及全部可达历史上的统一误差前件。边界误差≤εB、HJB 残差误差≤εH、实际 Hamiltonian 选择缺口≤δsel(t) 时，

\[
V-J^{\widehat\pi}
\le2e^{LT}\epsilon_B+
\int_0^T e^{Lt}\bigl(2\epsilon_H+\delta_{\rm sel}(t)\bigr)\,dt.
\]

δsel 可以用上一节的跨模式上下界差。若实际动力学与用于构造 Q 的 Hamiltonian 还有统一误差 εlaw，每模式的上、下界分别向外扩大 εlaw；必须说明它是否已计入 εH，避免不明的重复计算。

这给出二次求解、非线性近似、执行与动态目标的误差接口。它不证明任一神经网络权重优化算法取得参数空间全局最优，价值近似、规律校准和策略表达误差仍独立存在。

严格策略改进的一个特例：v 恰为原策略价值、共同终止边界精确，新策略对 v 的完整残差 Rnew=∂tv+Lnew v+f(v) 在全部可达状态非负。正的 NDU 比较乘子 Γ 给出
Jnew−v=E[Γτ(g−vτ)]+E∫₀^τΓt Rnew dt≥0。
有限样本 proxy 变好不能替代这个全状态前件。

## 五、现有代码的实际接合点

当前已发布资格树 33253e4cf8b514ec2971be195dee1586e09a8f14 提供同一 episode 私有账户、计量、原始菜单形状和图求值。后继 89 Rust 候选增补随机 Done 估值、图/affine/Head/cohort 连续值 pullback，以及中断后的首错和已扣费保留；其资格须由自身的三 crate TEST → FIX → FMT 取得。

实际 FrozenCPUProjection 前向使用 Q24、round-to-nearest-even、bias 后 clamp；affine 候选使用不同的向零舍入口径。后者的连续扩展 VJP 不能直接冒充前者的真实离散导数。量化映射大部分点局部常数、阈值处不连续；显式平滑替代目标或离散权重候选可以用于训练，但应验证原前向与原任务表现。

高维 latent 状态不必显式存整个 Hessian。共享 r 列噪声因子给
tr(Si SjᵀHzz)=Σk s_{i,k}ᵀHzz s_{j,k}，
可通过方向导数/Hessian-vector product 构造小控制矩阵。数值或随机迹估计误差进入系数界，共享噪声的交叉项仍不可删。

HIA 可实现有界数值算子、预算扣费、位宽检查与源码至机器码身份绑定。Q56 标量参考通过不等于双导出 Core 的 lowering refinement 已获准入；原三项验证 claim 仍分别保留。语言不会补足真实 encoder、生成规律或价值评估数据。

下一份生产执行合同至少固定公开状态/偏好、动作单位、模式和完整约束、非空紧性证据、真实成本与完成时序、漂移约定、系数来源和误差域、枚举与总体预算、量化复验、执行回执，以及同任务同预算基线。
