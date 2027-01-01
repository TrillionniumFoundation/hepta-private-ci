# HCSN 控制残差如何转成同目标的性能界

## 1. 保留原费用和实际执行策略

本节把 Itô 验证法应用到完整 HCSN 活动／确定年龄／计数状态。费用为原模型指定的运行费用、控制能量、事件费用与终端费用，整个比较期间不更改它们。设有限窗口 [0,T]，状态 S 包含每个 cell 的活动距离或年龄及历史计数。活动部分的被动生成元为 L⁰，确定年龄以物理速度一推进。控制通过 B(S)u 进入活动漂移，能量为 ½uᵀR(S)u，其中 R 正定。

每个边界转移 e 具有确定状态映射 Γₑ 和费用 cₑ(S₋)。这里 e 同时包括触发与确定不应期释放；释放费用为零，但候选价值在释放处的跳跃仍须保留。同一物理时刻有多个转移时，执行合同预先固定其顺序，每执行一个 Γₑ 后更新前驱状态；记 Sₑ,₋ 为本次转移紧前的状态，包括同刻先前转移的结果。不得把同批所有拼接差都在同一个 S_{τ−} 上求值。按这个顺序，价值跳跃逐项望远镜相消；若实现使用一个联合映射，则必须以联合 Γ 和联合费用一次结算。终端费用为 g(S_T)，另有给定运行费用 ℓ₀(t,S)。策略只使用允许观察；所有比较策略遵守同一动作、信息与执行合同。记

\[
J(u)=E^u\!\left[g(S_T)+\int_0^T
 (\ell_0+\tfrac12u^\top Ru)dt+\sum_{\tau_e\le T}c_e(S_{e,-})\right].
\]

假设该控制过程定义良好，边界转移不会爆炸，以下 Itô 公式及期望成立。对每个比较策略，随机积分须为期望零的真鞅；例如 Eᵘ∫₀ᵀ‖σᵀ∇ṽ‖²dt<∞ 是充分条件。仅有停止后的局部鞅均值为零还不够卸去定位。

固定 hᵢ>0、控制不改变不应期时，触发数与释放数分别可用 K_H=Σᵢ(1+⌊T/hᵢ⌋)、K_R=Σᵢ(1+⌊T/hᵢ⌋) 作确定上界。同一 cell 的相邻触发、相邻释放均至少间隔 hᵢ；初始年龄可能先释放，再发生首次触发，所以不能把两类转移共同计为仅 K_H 次。

## 2. 完整恒等式

取一个在各活动／年龄域上足够光滑、在事件两侧有确定迹的候选价值 ṽ(t,S)。定义

\[
\widetilde u=-R^{-1}B^\top\nabla\widetilde v,
\qquad
r=\widetilde v_t+L^0\widetilde v+\ell_0
 -\tfrac12(B^\top\nabla\widetilde v)^\top
 R^{-1}(B^\top\nabla\widetilde v),
\]

并定义终端差 d_T=g−ṽ(T,·) 与每次边界转移的拼接差

\[
d_e(t,S)=c_e(S)+\widetilde v(t,\Gamma_e S)-\widetilde v(t,S).
\]

纯年龄域的 L⁰ 包含 ∂z；无活动控制坐标时，相应二次项为空。对任意准入策略 u，平方配方给出

\[
\widetilde v_t+L^u\widetilde v+\ell_0+\tfrac12u^\top Ru
 =r+\tfrac12(u-\widetilde u)^\top R(u-\widetilde u).
\]

对每个连续区间应用 Itô 公式，累计触发及释放处的全部价值跳跃，再加触发费用和终端差，得到

\[
\boxed{
J(u)=\widetilde v(0,S_0)+E^u\!\left[
 d_T(S_T)+\int_0^T r(t,S_t)dt
 +\sum_{\tau_e\le T}d_e(\tau_e,S_{e,-})
 +\tfrac12\int_0^T(u-\widetilde u)^\top R(u-\widetilde u)dt
\right].}
\tag{2.1}
\]

这同时保留时间域残差、触发及确定释放拼接、终端误差和实际反馈执行差。若额外严格要求释放两侧的候选价值迹相等，则释放差恰为零；一般分相位光滑性不提供这一等式。事件费用可取 C(n+eᵢ)−C(n)，由望远镜和得到真实未来增量；过去已发生费用没有再次进入 J。

## 3. 统一残差界给出同目标次优性界

设在所有准入策略可能到达的状态和时间上，以及执行合同中同刻顺序转移的全部中间迹上，有

\[
|r|\le\epsilon_r,\qquad |d_T|\le\epsilon_T,
\qquad |d_H|\le\epsilon_H,\quad |d_R|\le\epsilon_R,
\quad B_T=T\epsilon_r+\epsilon_T+K_H\epsilon_H+K_R\epsilon_R.
\]

令 V*=infᵤJ(u)，不要求最优策略已经取得。由 (2.1) 的最后一项非负，V*≥ṽ(0,S₀)−B_T。若实际执行反馈 û 与 ṽ 所导出的反馈之差满足

\[
E^{\widehat u}\tfrac12\int_0^T
 (\widehat u-\widetilde u)^\top R
 (\widehat u-\widetilde u)dt\le\epsilon_u,
\]

则同时有

\[
J(\widehat u)\le\widetilde v(0,S_0)+B_T+\epsilon_u,
\qquad
0\le J(\widehat u)-V^*\le2B_T+\epsilon_u.
\tag{3.1}
\]

若 baseline 在同一费用、初态、信息和资源合同下有独立下界 J_base≥L_base，并且 ṽ(0,S₀)+B_T+εᵤ<L_base，才由这些量推出实际候选相对 baseline 的严格期望改善。有限任务样本的统计区间须另按其抽样假设处理。

## 4. 匹配指数变换中的误差来源

若 λ>0 是常数、A=σσᵀ=λBR⁻¹Bᵀ，且 ṽ=−λlog h̃、h̃>0，则直接求导给出

\[
r=-\lambda\,
 \frac{\partial_t\widetilde h+L^0\widetilde h
       -(\ell_0/\lambda)\widetilde h}{\widetilde h},
\quad
d_e=-\lambda\log\frac{e^{-c_e/\lambda}
       \widetilde h(t,\Gamma_e S)}{\widetilde h(t,S)}.
\tag{4.1}
\]

因此仅有 h̃ 的小绝对误差不够：h̃ 接近零时，价值和反馈涉及相对误差、导数及除法放大。触发和释放两类边界比例、剩余物理时间、首达支持和当前历史费用必须一起保持。当前实现使用的 Ψ 是去掉常数终端因子的版本；终端 g 为常数时 h̃=e^{-g/λ}Ψ̃，两者反馈相同。

实际 binary64 程序并非全域光滑函数。可以用经过验证的平滑数学场定义 ṽ，并把实际舍入、分支、插值和执行延迟的影响放入 εᵤ；若另选插值场，则要证明它的残差和事件迹。任意网格点的 PDE residual 通过，不能自动提供这里覆盖可达域的 εᵣ、ε_H、ε_R、ε_T。

本稿给出性能界的推导与完整前提。已有定点数值面板继续按其原域记账；当前没有新增全可达域向外包围、完整受控轨迹性能实验或生产 owner 采用。这一定理为后续从有限正确性检查推进到同目标收益验证规定了可计算的量。
