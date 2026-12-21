# 条件风险 NDU：从生成树到可训练轨迹目标

## 1. 范围与参数

本文把固定风险系数的指数确定性等价作为 NDU 的一个明确可计算实例；不把它等同于任意 Duffie–Epstein driver，也不宣称指数效用或 optimized certainty equivalent（OCE）本身是新理论。
新增内容是与仓内联合生成树、共享参数路径、条件 critic 及可回读训练账本的具体连接。原 `joint_low_cost` 的仿射 NDU 是合法已声明目标，非线性风险是扩展而非原实现错误。

固定可见输入 x，设有限轨迹支持在参数邻域不变；合法轨迹概率为 p_i(θ)>0，不合法结构零在邻域始终为零。θ 在本节统指 encoder、生成器和控制器的可训练参数。
定义 R_i(θ)=G_i(θ)−λ C_i(θ)，其中 G 是完整任务包的联合质量，C 是同一轨迹逐项只付一次的费用。λ≥0、γ>0 固定，概率和奖励有限可微。

\[
Z_\theta(x)=\sum_i p_i(\theta\mid x)e^{-\gamma R_i(\theta;x)},\qquad
V_\theta(x)=-\gamma^{-1}\log Z_\theta(x),\qquad
J(\theta)=\mathbb E_x V_\theta(x).
\]

训练标签可以计算 G；不能进入部署时不可见的 encoder、belief、action feature 或 critic 输入。条件任务风险和任务间风险不是同一个目标。

## 2. 条件递归与一次性成本

对同一轨迹律和滤过 F_s⊆F_t，令 C_t(Y)=−log E[exp(−γY)|F_t]/γ。条件期望塔直接给出

\[
\mathcal C_s(\mathcal C_t(Y))=\mathcal C_s(Y).
\]

若 A_t 在 F_t 时已知，现金可加性给出 C_t(A_t+Y)=A_t+C_t(Y)。所以已知单步费用 κ_t 的递推

\[
V_T=G,\qquad V_t=-\lambda\kappa_t+\mathcal C_t(V_{t+1})
\]

严格等于 C_t(G−λΣ_{u=t}^{T−1}κ_u)。费用到下一次观察才揭示时，必须写 C_t(V_{t+1}−λκ_t)，保留费用与后继质量的联合律；不能用期望费用提前替代。
这要求同一固定 γ 和收益单位。不适用于直接更换风险系数、逐节点插入任意近似 critic、替换生成概率律，或未经检验的一般递归 driver。
恒等式若在参数邻域成立且可微，则 flat/nested 的完整参数梯度也相等；仅某个输入点的数值相等不构成这一导数结论的证明。

本实验的动态树有 STOP/T/TI/I/IT 共 320 叶；静态 T 有 100 叶。`generation_graph.py` 独立重建轨迹概率，沿真实条件分支递推；每次 encoder、controller、text/image 精修的费用各扣一次，而非只对相同 flat 数组重复调用两个函数。

## 3. 精确 VJP 和小 γ 极限

将完整合法轨迹律写成 p=softmax(z)，并暂把 z 和 R 视为独立输入。定义倾斜分布 p̃_i=p_i exp(−γR_i)/Z，则

\[
\frac{\partial V}{\partial R_i}=\widetilde p_i,\qquad
\frac{\partial V}{\partial z_i}=\frac{p_i-\widetilde p_i}{\gamma}.
\]

证明：对 −logΣp_i exp(−γR_i)/γ 直接求导，再用 ∂p_i/∂z_j=p_i(1_{i=j}−p_j)。共享 θ 时两条链式项都保留，不能只反传质量或只反传 action log probability。
对 μ=E_pR，V_γ=μ−γ Var_p(R)/2+O(γ²)。γ=0 时采用精确分支 ∂_{R_i}V=p_i、∂_{z_i}V=p_i(R_i−μ)，不作除零近似。
实现使用中心化、logsumexp/log1p/expm1 和固定支持 mask；小 γ 抵消与大指数溢出是不同问题，expm1 不保证后者安全。无声明地裁剪指数会改变目标／梯度。

## 4. OCE 变分桥梁

给定输入相关但不共享 θ 梯度路径的 critic c=c_ψ(x)，令

\[
w_i(c)=e^{-\gamma(R_i-c)},\quad M(c)=\mathbb E_p w=e^{\gamma(c-V)},\quad
L(c)=c+\frac{1-M(c)}{\gamma}.
\]

有 ∂_cL=1−M、∂²_cL=−γM<0。因此唯一最大点 c*=V，且 sup_c L(c)=V。令 δ=c−V，可得精确总体误差

\[
V-L(c)=\frac{e^{\gamma\delta}-1-\gamma\delta}{\gamma}\ge0.
\]

若逐输入 |δ|≤ε，由 Taylor 余项还得 0≤V−L≤γ exp(γε)ε²/2。这个条件需要真实校准证据，不是任何神经 critic 自动满足的性质。
γ=0 时 L_0(c)=E_pR，所有 c 都最优；不能沿用 γ>0 的唯一 critic 结论。

## 5. 轨迹梯度、critic 及独立性

记 s_i=∇_θ log p_i。固定支持保证 E_p s=0。固定 c 时

\[
\nabla_\theta L\big|_c
=\mathbb E_p\left[w\nabla_\theta R+\frac{1-w}{\gamma}s\right]
=M(c)\nabla_\theta V.
\]

证明：微分有限和，得到 E[w∇R−ws/γ]；用 E[s]/γ=0 中心化。直接奖励导数中也包含 −λ∇C。
因此单轨迹估计可以对 **OCE 目标无偏**，不需要估计指数归一化分母；只有 c=V 时它才是 CE 梯度的无偏估计。c 尚未准确时，每个输入有不同的正比例 M(x)，多输入平均不能解释成统一学习率缩放。
若 |c−V|≤ε，则 exp(−γε)≤M≤exp(γε)；独立 critic 下，平均梯度偏离满足

\[
\|\nabla_\theta\mathbb E_x L-\nabla_\theta J\|
\le(e^{\gamma\epsilon}-1)\,\mathbb E_x\|\nabla_\theta V(x)\|.
\]

此式是已知校准误差下的有限梯度比较，不证明非凸训练的全局收敛。若 critic 与 encoder/actor 共享参数 η，还必须加 (1−M)∇_ηc；仅分开最后一个 head 不足以消除这条路径。
独立 critic 的正确总体梯度为 ∇_ψL=(1−M)∇_ψc。pilot 让 critic 直接消费固定原始 x，并与生成器参数完全独立。

## 6. K4 LOO 的正确实现

抽样前冻结本次 θ、ψ；在相同 x 下独立有放回采 K=4 条轨迹。令 a_i=(1−w_i)/γ，b_i=(Σ_{j≠i}a_j)/(K−1)。最大化的 actor surrogate 是

\[
S_A=\frac1K\sum_i\left[\operatorname{sg}(w_i)R_i+
\operatorname{sg}(a_i-b_i)\log p_i\right].
\]

因为 b_i 仅依赖其它独立轨迹和预先固定 critic，E[b_i s_i]=E[b_i]E[s_i]=0，故 E[∇S_A]=∇_θL|_c。
LOO 只从 score 项减去，不从 w_i∇R_i 减去。detach 权重、系数和 baseline，**不 detach R_i 或 log p_i**。最小化优化器对 surrogate 取负。
critic surrogate 为 K^{-1}Σ_i[c−expm1(−γ(sg(R_i)−c))/γ]；可用同批样本计算 actor/critic 两组梯度，再一同更新。不能先用这四条重拟合 critic，再用同四条重新计算 actor 权重而仍援引上述无偏性证明。
无放回采样、跨样本奖励归一化、额外裁剪或改用 LOO 分母均需另证。此处 LOO 是加性控制变量，不是归一化器，也没有预设普遍降低方差。

## 7. 自归一化反例

取 R=(0,1)、p_1=sigmoid(θ)、θ=0、γ=log2。此时 Z=3/4，V=log(4/3)/log2，p̃=(2/3,1/3)，真实 ∂_θV=1/(6γ)。
朴素估计 −Σe^{-γR_i}s_i/(γΣe^{-γR_i}) 在 K=1 时等于 −s/γ，期望为 0，故有偏。以独立精确 critic c=V 的中心化 OCE 估计 (1−w)s/γ，两种结果都恰为 1/(6γ)。
以 c=0 则 OCE 梯度期望为 1/(8γ)，这是正确的 OCE 梯度，不是 CE 梯度。用同批经验 CE 充当 critic 会重新引入随机分母；独立的 LOO 分母也有 E[1/Ẑ]≠1/Z 的问题。

## 8. 条件风险、采样值与部署

目标为 E_x V(x) 时使用条件 critic；pooled 单 scalar critic 的最优值是 −log E_xZ(x)/γ，一般不等于 E_x[−log Z(x)/γ]，由 Jensen 前者不大于后者。
OCE 下界是总体期望结论，单个 Monte Carlo batch 可以超过真实 CE；actor surrogate 标量也不是 OCE 数值。实际比较另算完整枚举 CE 和总体 critic gap，不把 surrogate loss 当成最终效用。
改变温度、截断或 greedy 动作会改变部署律。本目录的 `greedy` 仅将 **controller 动作**确定化，token 生成仍按原有限分布积分，因此 CE 仍可依赖 γ。完全确定的一条输出轨迹，其 CE 才恒等于该轨迹 R。
新风险分数来自固定模型再评分，不是重新训练；训练 pilot 则必须另有实际更新、变更权重和终态回读。使用 selected loss 但仍计算整个 320 叶图，不构成稀疏前向执行或训练加速。

## 9. 与最优输出组合控制的关系

对经过验证的 Markov 联合状态、合法预算动作和固定生成核，有限 Bellman 递推比较合法 Emit 的联合质量与动作的风险续接价值；这能给出该有限模型的最优控制，不自动给出真实全模态模型的全局最优。
训练改变 encoder、生成器与控制器，从而改变生成核；推理在固定获准版本下根据实际观察重新配置动作／停止。训练网络与推理调度缺一不可，不能把本方案降格为四个外部模型的静态 router。
Merton 的二次幅度风险与计算活动时钟的线性／相关噪声结构，及产品对接位置见 `CONTROL_ARCHITECTURE_ZH.md`。本证明不给 GPU 分配比例套用 Σ^{-1} 公式，也不证明可替代 BP。

## 10. 生成核误差怎样进入风险控制

令 Cγ(p,v)=−logΣp exp(−γv)/γ。对同一结果空间上的概率律 p、q，使用 TV(p,q)=Σ|p−q|/2；设 TV≤ε，0≤ε≤1，v、w 的值都在同一长度 W 的区间内，且 ||v−w||∞≤δ。则

\[
|C_\gamma(p,v)-C_\gamma(q,w)|
\le \delta+\gamma^{-1}\log[1+\epsilon(e^{\gamma W}-1)].
\]

证明分两步。单调性与现金可加性给出 |C(p,v)−C(p,w)|≤δ。对区间 [m,m+W]，指数函数的振幅是 e^{−γm}−e^{−γ(m+W)}，所以两个指数期望之差不超过该振幅乘 TV；两者的较小值至少为 e^{−γ(m+W)}。对比最大／最小期望取对数，即得第二项。
γ=0 的连续极限为 δ+εW。该界对固定 W 是可达到的：取值 (m+W,m)，p=(1,0)，q=(1−ε,ε)，δ=0。`control_bounds.py` 用稳定形式计算，不直接求巨大指数。

有限时域、相同合法动作及 Emit 集合、同一风险参数下，max 和 CE 都对值函数的无穷范数非扩张。若下一层真实／近似值误差≤E_{t+1}，每个动作核TV误差≤ε_t、对应后继值范围≤W_t，已知即付费用的误差≤η_t，则逐步可取

\[
E_t\le E_{t+1}+\lambda\eta_t+
\gamma^{-1}\log[1+\epsilon_t(e^{\gamma W_t}-1)],
\]

并把允许 Emit 的终端评价误差纳入该层最大值。沿时间展开即为有限误差总和；γ=0 使用其连续极限。如果费用随机，需把费用和状态合在同一个结果核，W_t 应界定“续接值减实际费用”，不能只使用续接值范围。
在某状态所有动作Q误差均≤E时，最优动作与次优动作之间严格间距大于2E可保证唯一贪心动作不变；同样，已计算的近似间距大于2E也可给出该状态的判断。动作可行集合不一致、遗漏必须输出或预算准入错误不在这个界内。
这不是已经测得的真实world-model误差。分布误差项在 ε=0 的局部斜率是 (e^{γW}−1)/γ；固定 ε>0、γ趋于无穷时，该项趋于 W 而非无限增长。若要求这部分误差至多 b，0<b<W，则必须要求 ε≤(e^{γb}−1)/(e^{γW}−1)，大γ下约为 exp[−γ(W−b)]。冻结数组的机器精度一致，不意味着部署生成核已经达到这种尾部校准水平。

## 11. 单动作随机混合不等于多输出协同

若 α 只是随机选择一个完整动作／策略，其终端律为 Σ_a α_a p_a，且使用共同结果空间及同一完整收益定义，则

\[
C_\gamma\!\left(\sum_a\alpha_a p_a,R\right)
=-\gamma^{-1}\log\sum_a\alpha_a e^{-\gamma C_\gamma(p_a,R)}
\le\max_a C_\gamma(p_a,R).
\]

证明只需凸组合不小于各指数值的最小值，再用负对数的单调性；γ=0 同样成立。动作相关费用可以加入各动作的终端结果，不能丢弃后再比较。
因此，单纯为四种动作采样一组softmax概率，不会凭风险厌恶自动产生金融式分散化收益。真实同时生成互补输出、满足AND／同步约束、共享计算以及逐观察切换动作，对应不同的联合生成核和状态控制问题；这些才是本项目的“输出组合”内容。

这个结论不能扩大为“风险厌恶不可能产生内点组合”。例如两个等概率共同状态下，Y₁=(0,2)、Y₂=(2,0)，随机选任一分量的CE均为 1−log(coshγ)/γ<1；真正同时持有组合 Yα=αY₁+(1−α)Y₂ 则有 CE=1−log(cosh[γ(2α−1)])/γ，γ>0时唯一最优 α=1/2，收益恒为1。它不需要AND效用也能通过联合律分散风险。Hepta是否具有相应可组合的latent更新或收益暴露，必须由真实生成机制建立，而非因为存在四种head就假定。

独立数学核验覆盖 OCE 恒等式、梯度符号、共享参数额外项、K4 LOO 独立性、K1 反例、固定 γ 塔性质、条件/pooled 区别、TV误差界、动作间距及随机选择与同时组合的区别。数值结果另由实际根执行器产生，不把审阅者读到的数字当作独立重跑。
