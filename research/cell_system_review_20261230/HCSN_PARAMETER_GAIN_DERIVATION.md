# 有界参数集合中的 HCSN 状态与参数耦合界

日期：2026-12-30。本文延续 [真实 flow 与堆栈推导](HCSN_FLOW_GAIN_DERIVATION.md) 第 9 节，从固定源码的实际层顺序推出统一参数域内的状态增益 q 与参数到状态增益 α。它是理想实数语义下的条件证明；没有运行模型、读取 checkpoint、训练或测量实际更新器 G。

固定源码为 main 2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b 的 Direct Stem V2，规范化是无参数 RMS。原始 model/config 字节与身份保存在 [flow_gain_validation/source_reference](flow_gain_validation/source_reference/)。本结论只编辑每层 drive、time、gate、out 的四个稠密矩阵及其 bias；外部输入投影/embedding、RMS ε、时长区间、残差尺度、层数/宽度固定。heads 不构成该次状态推进的输入反馈。

## 1. 对象、参数距离和共同域

每层沿用实际方程

\[
 n_l(x)=\frac{x}{\sqrt{\|x\|_2^2/m_l+\epsilon_l}},\qquad
 s_l^+=\Phi_l(s_l;W_{d,l}n_l(x_l)+c_{d,l},W_{t,l}n_l(x_l)+c_{t,l}),
\]
\[
 h_l=\sigma(W_{h,l}n_l(x_l)+c_{h,l}),\qquad
 x_{l+1}=x_l+\rho_l\bigl[W_{o,l}\{6(b_l^+-3/8)\odot h_l\}+c_{o,l}\bigr].
\]

这里 s=(a,b)∈[0,1]²，矩阵 ∞ 范数始终是最大绝对行和，向量 ∞ 范数是最大绝对坐标。两条轨迹每个 token 接收相同有限外部输入，因此固定 input projection/embedding 给出 δx₁=0。所有层尺寸有限，ε_l>0，ρ_l>0，0<Δ_min,l≤Δ_max,l<∞。

预先固定共同参数集合 Θ：对 j∈{d,t,h,o}，每个矩阵满足

\[
 \|W_{j,l}\|_\infty\le A_{j,l}<\infty.
\]

bias 也处于预先固定的有限域。下列增益使用通道全域界，因而不需要以 bias 最大值增加 K_l；这不免除实际机器溢出检查或部署的参数域验证。

定义两组参数的距离

\[
 d_\theta=\max_{l,j}
 \left\{\|W_{j,l}-\widetilde W_{j,l}\|_\infty,
 \|c_{j,l}-\widetilde c_{j,l}\|_\infty\right\}.
\tag{P1}
\]

这个范数包含矩阵行和，而不是逐参数最大值。若部署采用另一种参数单位、层缩放或逐元素范数，必须重新换算 α 和学习映射的 β、p，不能直接挪用数值。

共同常数取

\[
 N_l\ge\sup_x\|Dn_l(x)\|_\infty,\quad
 B_l\ge\sup_x\|n_l(x)\|_\infty+1,\quad
 q_l<1,\quad L_{d,l},L_{t,l}\ge0.
\]

其中可用已有解析界

\[
 N_l=\frac{\sqrt{m_l}}{\sqrt{\epsilon_l}},\quad
 B_l=\sqrt{m_l}+1,\quad
 q_l=e^{-\Delta_{\min,l}/2},
\]
\[
 L_{d,l}=\frac32(1-e^{-\Delta_{\max,l}/2}),\qquad
 L_{t,l}=\frac{\Delta_{\max,l}-\Delta_{\min,l}}4.
\tag{P2}
\]

B 中的 1 计入 bias 差。将其中任意常数向上放大仍保持以下结论；q_l 必须仍严格小于 1。

## 2. 单层参数扰动不能只算 drive

分解矩阵输入差为
\(W n(x)-\widetilde W n(\widetilde x)
=W[n(x)-n(\widetilde x)]+(W-\widetilde W)n(\widetilde x)\)。
由 (P1)/(P2) 得到

\[
 \|\delta d_l\|_\infty\le A_{d,l}N_l\|\delta x_l\|_\infty+B_l d_\theta,
\]
\[
 \|\delta t_l\|_\infty\le A_{t,l}N_l\|\delta x_l\|_\infty+B_l d_\theta,
\]
\[
 \|\delta h_l\|_\infty\le G_l\|\delta x_l\|_\infty+V_l d_\theta,\qquad
 G_l=\tfrac14A_{h,l}N_l,\quad V_l=\tfrac14 B_l.
\tag{P3}
\]

在 renewal 合法状态盒与全部有限 drive/time_pre 上应用已有有限增量界：

\[
 \|\delta s_l^+\|_\infty
 \le q_l e_l+K_l\|\delta x_l\|_\infty+U_l d_\theta,
\]
\[
 K_l=N_l(L_{d,l}A_{d,l}+L_{t,l}A_{t,l}),\qquad
 U_l=B_l(L_{d,l}+L_{t,l}),\qquad e_l=\|\delta s_l\|_\infty.
\tag{P4}
\]

令 y_l=6(b_l^+−3/8)⊙h_l，则 \(\|y_l\|_\infty\le15/4\)，并且

\[
 \|\delta y_l\|_\infty
 \le6\|\delta s_l^+\|_\infty+\tfrac{15}4\|\delta h_l\|_\infty.
\]

残差输出还必须包括 out 矩阵与 out bias 的自身变化。因此

\[
 \|\delta x_{l+1}\|_\infty
 \le R_l\|\delta x_l\|_\infty+S_l e_l+J_l d_\theta,
\tag{P5}
\]
\[
 R_l=1+\rho_l A_{o,l}(6K_l+\tfrac{15}4G_l),\qquad
 S_l=6\rho_l A_{o,l}q_l,
\]
\[
 J_l=\rho_l\left[A_{o,l}(6U_l+\tfrac{15}4V_l)+\tfrac{19}4\right].
\tag{P6}
\]

最后的 19/4=15/4+1 分别来自 δW_o 对有界 y 的作用与 δc_o；省略它们就不能声称覆盖四类稠密参数。ρ_l 在本 profile 中固定；若它也可编辑，还需增加对应的输出幅度项。

## 3. 消去中间激活，得到统一 q 与 α

令 D₁=0，并按真实层顺序递推

\[
 D_{l+1}=R_lD_l+J_l.
\tag{P7}
\]

由 (P5) 归纳可得

\[
 \|\delta x_l\|_\infty
 \le\sum_{j<l}S_j\left(\prod_{k=j+1}^{l-1}R_k\right)e_j+D_l d_\theta.
\]

代入 (P4)，定义

\[
 T_{ll}=q_l,\qquad
 T_{lj}=K_lS_j\prod_{k=j+1}^{l-1}R_k\;(j<l),\qquad T_{lj}=0\;(j>l),
\]
\[
 A_l^{\rm par}=U_l+K_lD_l.
\tag{P8}
\]

于是完整一次状态推进满足共同非负比较

\[
 e^+\le Te+A^{\rm par}d_\theta.
\tag{P9}
\]

它同时计入所有更低层状态、drive/time/gate/out 参数，以及同 token 中这些变化向更高层的传播。A^{par}不是各层局部 U 的简单最大值。

任选 max_l q_l<r<1，并使用已证明的递归

\[
 v_l=1+\frac{\sum_{j<l}T_{lj}v_j}{r-q_l},\qquad
 \gamma=\max_l\frac{(Tv)_l}{v_l}<r.
\]

以 E=\(\max_l e_l/v_l\) 为全状态误差，则

\[
 E^+\le\gamma E+\alpha d_\theta,\qquad
 \alpha=\max_l\frac{A_l^{\rm par}}{v_l}.
\tag{P10}
\]

因此在本 profile 的共同参数域上，可以使用 q=γ（或更保守的 r）及明确的 α。仍须公开普通状态范数换算系数 C=v_max/v_min；选择很大的层权重 v 降低某些交叉项时，不能隐去单位变化或后续 β 的相应放大。

## 4. 参数随时间改变时，哪些结论仍成立

**共同外生参数路径。** 若每个 token 的两条轨迹使用同一 θ_n∈Θ，可以随 n 改变，但未产生不同输入，则 d_θ,n=0。共同 T 和 v 不随 n 改变，仍有 E_n≤γⁿE₀，并保留普通范数 C。这比固定权重的结论更一般：关键是统一有限参数域和同一参数路径，不是每个时刻分别存在一个有限上界。

**不同参数路径。** 若两条轨迹各使用 θ_n、θ~_n∈Θ，得到

\[
 E_n\le\gamma^nE_0+\alpha\sum_{j=0}^{n-1}\gamma^{n-1-j}d_{\theta,j}.
\tag{P11}
\]

这证明有界参数差是有界状态误差输入。只有参数差趋零等额外条件成立时才可再推出状态差趋零；有界持续扰动不能被写成对固定极限的收敛。

**真实闭环学习。** 若一个已定义且保持 Θ 的更新映射 G，在同一域、同一单位和与 F 相同的旧快照顺序下，存在非负有限的共同上界 0≤β<∞、0≤p<1，使全部合法轨迹对满足

\[
 d_\theta^+\le\beta E+p d_\theta,
\]

则可用 (P10) 构成 \(\begin{pmatrix}\gamma&\alpha\\\beta&p\end{pmatrix}\)。
当 0≤p<1 且 \((1-\gamma)(1-p)>\alpha\beta\) 时，已有耦合收缩结论适用。β 必须使用 E 的加权单位，不能从普通状态范数的旧估计直接粘贴。

这里没有证明任何实际 Hepta 学习器满足这样的 β、p。采用器的 HOLD 分支具有 p=1；离散候选选择、reset 和迁移可能不满足全域 Lipschitz 条件。若 G 使用新状态 F(S,θ) 而不是旧状态 S，必须按真实顺序组合矩阵；本式不能直接替代那个顺序。优化器/资格迹状态也必须列入 G 的慢状态，或明确计作输入。

## 5. 便于精确审核的有理上界

为避免用未经误差资格的浮点 exp/sqrt 生成声称严格的上界，可以先采用较松但解析可证的有理包络。设 Δ_min、Δ_max、ε 及 A、ρ 已以确定的正有理数表示；浮点存储值可用其精确二进制有理值，不是十进制四舍五入。由 \(e^x\ge1+x\) 与 \(1-e^{-x}\le\min(x,1)\)，可取

\[
 q_l=\frac{1}{1+\Delta_{\min,l}/2}<1,\quad
 L_{d,l}=\frac32\min(\Delta_{\max,l}/2,1),\quad
 L_{t,l}=(\Delta_{\max,l}-\Delta_{\min,l})/4.
\tag{P12}
\]

取整数 \(N_l\ge\sqrt{m_l/\epsilon_l}\)、\(B_l=\lceil\sqrt{m_l}\rceil+1\)。其合法性可由整数平方/有理比较核验，无需浮点近似。随后 P3–P10 全部能用精确有理运算构造；例如 \(r=(1+\max q_l)/2\) 是合法选择。这是保守解析上界，不是实际 checkpoint 质量或性能测量。

若把 q、α、β、p 送入 [HIA Q24 小增益核](hia_small_gain/)，应分别向上量化，并确认参数域、共同范数、更新顺序和 HIA raw 域全部一致。α 或 β 超过该原语支持范围时应保留域外结果，而不是截断。当前没有获得真实 G 的 β、p，因此本证明没有触发模型采用。

## 6. 本轮状态与后续具体输入

本文件提供完整 block 参数扰动的条件推导，并把原报告中 α 的抽象缺口缩小为可执行的参数域/矩阵范数输入。生产使用仍需原 owner 给出的不可变 tensor 身份、允许的参数盒、形状/布局、真实存储 dtype，以及更新全过程保持该域的证据。实际舍入、溢出、读写恢复和环境反馈另有路径，不能从实数不等式推导它们已经通过。

没有把一个任意数值网格当成真实模型测量，没有读取或改写用户模型，没有调用训练、optimizer、native 或 Cell owner。本次新增的是条件理论，不增加其他报告的模型/原生运行次数。独立审阅结果另行保存；数值实现只有在固定上述输入并接受原有资格边界后才接入生产。
